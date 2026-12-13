"""Tests for the recorded-decisions audit trail (revgate Order 04, `68sif-zek41` E-06).

Covers the `aw show review-decisions` verb (migrated from `aw reviews decisions` in `15vom-fum68`), the `Reversible` classification (E-03), and the
advisory `check.review-decision-unescalated` rule (E-07), including the adversarial guard OBSERVED
BOTH WAYS: firing on an unescalated irreversible decision AND staying quiet on an escalated one. A
guard never seen to fire is not evidence, and a guard never seen to stay quiet is not evidence either.

EVERY test builds its own ISOLATED FIXTURE REPO under a tmpdir. None reads this checkout's live
`.aw/records/`. That is deliberate: a rule test that scanned the real tree would be order-dependent on
whatever other agents have committed and would break the moment a real review record lands (the
live-state-asserting test defect class that pending plan `22pex-wap59` exists to fix).

Restored under backlog 22xem-raq70, findings 73zom-mat56, from revision 19313eed^.
Nothing deliberately excluded (all tests restored).
"""

from __future__ import annotations

import io
import json
import re
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import pytest

from agent_workflows import artifact_core, check_engine, review_findings as rf, reviews
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core

ANSI_RE = re.compile(r"\x1b\[")

_BLOCKING_OQ = (
    "### OQ-01: is the irreversible choice acceptable?\n\n"
    "- Blocking: yes\n"
    "- Status: open\n"
    "- Owner: maintainer\n"
    "- Resolution or deferral rationale: pending a maintainer decision\n"
)


def _decision(
    *,
    did: str = "D-1",
    question: str = "which resolver should the verb use?",
    chosen: str = "the shared selectors.resolve",
    alternatives: str = "a hand-rolled id6 matcher",
    basis: str = "selectors.py:347",
    reversible: str = "yes",
) -> rf.Decision:
    return rf.Decision(
        id=did,
        question=question,
        chosen=chosen,
        alternatives=alternatives,
        basis=basis,
        reversible=reversible,
    )


def _finding(
    *, fid: str = "F-1", severity: str = "low", decision: str = "fixed"
) -> rf.Finding:
    return rf.Finding(
        id=fid,
        severity=severity,
        scope="in-scope",
        area="rubric",
        evidence="foo.py:1",
        finding="a thing",
        remediation_risk="low",
        decision=decision,
        resolution="done",
    )


class _Repo:
    """An isolated fixture repo: a plans tree, a reviews tree, and nothing else."""

    def __init__(self, root: Path):
        self.root = root
        self.plans = root / ".aw" / "records" / "plans" / "pending"
        self.reviews = root / ".aw" / "records" / "reviews"
        self.plans.mkdir(parents=True, exist_ok=True)
        self.reviews.mkdir(parents=True, exist_ok=True)
        self.builder = RecordBuilder(root)


class ReversibleClassificationTests(unittest.TestCase):
    """E-03: the `Reversible` cell is a three-way judgement, and a blank is not 'reversible'."""

    def test_reversible_values(self):
        for token in ("yes", "YES", " Yes ", "y", "true", "reversible", "yes."):
            self.assertEqual(
                reviews.classify_reversible(token),
                "yes",
                f"{token!r} should be reversible",
            )

    def test_irreversible_values(self):
        for token in ("no", "NO", " No ", "n", "false", "irreversible", "no."):
            self.assertEqual(
                reviews.classify_reversible(token),
                "no",
                f"{token!r} should be irreversible",
            )

    def test_blank_and_typo_are_unknown_not_reversible(self):
        """The load-bearing case: a blank must NOT read as safely reversible."""
        for token in ("", "   ", "maybe", "Reversibel", "sort of"):
            self.assertEqual(
                reviews.classify_reversible(token),
                "unknown",
                f"{token!r} must be unknown, never silently 'yes'",
            )


class DecisionRoundTripTests(unittest.TestCase):
    """A decisions row survives write -> parse -> collect with every cell intact."""

    def test_decision_row_round_trips(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[rf.Round(1, (_finding(),), (_decision(),))],
            )

            rows, diags = reviews.collect_decisions(repo.root)
            self.assertEqual(
                diags, [], "a well-formed review must yield no diagnostics"
            )
            self.assertEqual(len(rows), 1)
            r = rows[0]
            self.assertEqual(r.id, "D-1")
            self.assertEqual(r.subject_id, "abc123")
            self.assertEqual(r.subject_type, "ipd")
            self.assertEqual(r.question, "which resolver should the verb use?")
            self.assertEqual(r.chosen, "the shared selectors.resolve")
            self.assertEqual(r.alternatives, "a hand-rolled id6 matcher")
            self.assertEqual(r.basis, "selectors.py:347")
            self.assertEqual(r.reversible, "yes")
            self.assertFalse(r.is_irreversible)
            self.assertEqual(r.round_number, 1)
            self.assertTrue(r.is_current_round)

    def test_audit_includes_every_round_unlike_the_gate(self):
        """The audit reports ALL rounds; the check reads only the current one. Both on purpose."""
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(1, (_finding(),), (_decision(did="D-1"),)),
                    rf.Round(2, (_finding(),), (_decision(did="D-2"),)),
                ],
            )

            all_rounds, _ = reviews.collect_decisions(repo.root)
            self.assertEqual([r.id for r in all_rounds], ["D-1", "D-2"])

            current, _ = reviews.collect_decisions(repo.root, current_round_only=True)
            self.assertEqual([r.id for r in current], ["D-2"])


class ReviewsDecisionsVerbTests(unittest.TestCase):
    """E-04: the read-only verb, its filter, its machine mode, and its empty state."""

    def _args(self, root: Path, **kw):
        base = dict(
            dir=str(root),
            selector=None,
            irreversible=False,
            agent=False,
            json=False,
            no_color=True,
        )
        base.update(kw)
        return SimpleNamespace(**base)

    def _run(self, root: Path, **kw):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = reviews.run_decisions(self._args(root, **kw))
        return rc, buf.getvalue()

    def test_prints_a_recorded_decision_and_exits_zero(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[rf.Round(1, (_finding(),), (_decision(),))],
            )

            rc, out = self._run(repo.root)
            self.assertEqual(rc, 0)
            self.assertIn("D-1", out)
            self.assertIn("which resolver should the verb use?", out)
            self.assertIn("the shared selectors.resolve", out)
            self.assertIn("a hand-rolled id6 matcher", out)
            self.assertIn("selectors.py:347", out)

    def test_irreversible_filter(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(
                        1,
                        (_finding(),),
                        (
                            _decision(
                                did="D-1",
                                reversible="yes",
                                question="the undoable question",
                            ),
                            _decision(
                                did="D-2",
                                reversible="no",
                                question="the permanent question",
                            ),
                        ),
                    )
                ],
            )

            rc, out = self._run(repo.root)
            self.assertEqual(rc, 0)
            self.assertIn("D-1", out)
            self.assertIn("D-2", out)

            rc, out = self._run(repo.root, irreversible=True)
            self.assertEqual(rc, 0)
            self.assertIn("D-2", out)
            self.assertIn("the permanent question", out)
            self.assertNotIn("D-1", out)
            self.assertNotIn("the undoable question", out)
            self.assertIn("IRREVERSIBLE", out)

    def test_unknown_reversible_is_not_in_the_irreversible_filter_but_is_counted(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(1, (_finding(),), (_decision(did="D-9", reversible=""),))
                ],
            )

            rc, out = self._run(repo.root)
            self.assertEqual(rc, 0)
            self.assertIn("UNJUDGED", out)
            self.assertIn("no Reversible judgement", out)

            rc, out = self._run(repo.root, irreversible=True)
            self.assertEqual(rc, 0)
            self.assertIn("no irreversible recorded decisions", out)

    def test_agent_mode_is_ansi_free_and_parses_as_json(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(
                        1,
                        (_finding(),),
                        (
                            _decision(did="D-1", reversible="yes"),
                            _decision(did="D-2", reversible="no"),
                        ),
                    )
                ],
            )

            rc, out = self._run(repo.root, agent=True)
            self.assertEqual(rc, 0)
            self.assertNotRegex(out, ANSI_RE.pattern)
            payload = json.loads(out.strip().splitlines()[0])
            self.assertEqual(payload["cmd"], "show review-decisions")
            self.assertEqual(payload["exit"], 0)

            rc, out = self._run(repo.root, json=True)
            self.assertEqual(rc, 0)
            self.assertNotRegex(out, ANSI_RE.pattern)
            full = json.loads(out)
            data = full.get("data", full)
            self.assertEqual(data["total"], 2)
            self.assertEqual(data["irreversible"], 1)
            ids = [d["id"] for d in data["decisions"]]
            self.assertEqual(ids, ["D-1", "D-2"])

    def test_empty_tree_is_a_clean_empty_state_at_exit_zero(self):
        """E-04's pre-dependency case: no `reviews/` tree must not crash and must not exit 1."""
        with TemporaryDirectory() as td:
            root = Path(td)
            (root / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
            self.assertFalse((root / ".aw" / "records" / "reviews").exists())

            rc, out = self._run(root)
            self.assertEqual(rc, 0, "an absent reviews tree must exit 0, not 1")
            self.assertIn("aw show review-decisions:", out)
            self.assertIn("no decisions recorded", out)

            rc, out = self._run(root, agent=True)
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out.strip().splitlines()[0])["exit"], 0)

    def test_selector_resolves_through_the_shared_resolver(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[rf.Round(1, (_finding(),), (_decision(did="D-1"),))],
            )
            repo.builder.plan(
                id6="def456",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "def456",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[rf.Round(1, (_finding(),), (_decision(did="D-7"),))],
            )

            rc, out = self._run(repo.root, selector="abc123")
            self.assertEqual(rc, 0)
            self.assertIn("D-1", out)
            self.assertNotIn("D-7", out)

    def test_unmatched_selector_is_refused_with_exit_two(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[rf.Round(1, (_finding(),), (_decision(),))],
            )

            rc, out = self._run(repo.root, selector="zzzzzz")
            self.assertEqual(rc, 2)

    def test_top_level_reviews_is_retired_while_meta_log_review_is_registered(self):
        """15vom-fum68 E-03 / 66kos-fij26 E-04: every top-level `aw reviews` spelling exits 2, and the
        review-event writer it used to host is reachable as `aw meta log-review`."""
        from contextlib import redirect_stderr
        from agent_workflows import cli

        for argv in (["reviews"], ["reviews", "decisions"], ["reviews", "record"]):
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                try:
                    rc = cli.main(argv)
                except SystemExit as exc:
                    rc = int(exc.code) if isinstance(exc.code, int) else 2
            self.assertEqual(rc, 2, argv)
            self.assertIn("invalid choice: 'reviews'", err_buf.getvalue(), argv)

        out_help = io.StringIO()
        err_help = io.StringIO()
        with redirect_stdout(out_help), redirect_stderr(err_help):
            try:
                rc_help = cli.main(["meta", "log-review", "--help"])
            except SystemExit as exc:
                rc_help = int(exc.code) if isinstance(exc.code, int) else 0
        self.assertEqual(rc_help, 0)
        self.assertIn("--round", out_help.getvalue())
        self.assertIn("--verdict", out_help.getvalue())


class ReviewDecisionCheckRuleTests(unittest.TestCase):
    """E-07: the advisory rule, observed FIRING and observed STAYING QUIET."""

    def _sweep(self, repo: _Repo):
        return check_engine.check_review_decision_unescalated(repo.root)

    def test_fires_on_unescalated_irreversible_decision(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(1, (_finding(),), (_decision(did="D-2", reversible="no"),))
                ],
            )

            drift = self._sweep(repo)
            self.assertEqual(
                len(drift), 1, f"expected exactly one finding, got {drift}"
            )
            d = drift[0]
            self.assertEqual(d.rule, "check.review-decision-unescalated")
            self.assertIn("D-2", d.detail)
            self.assertIn("irreversible", d.detail)

    def test_quiet_when_escalated_via_blocking_open_question(self):
        """The other half of the guard: an ESCALATED irreversible decision must not fire."""
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                open_questions=_BLOCKING_OQ,
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(1, (_finding(),), (_decision(did="D-2", reversible="no"),))
                ],
            )

            self.assertEqual(self._sweep(repo), [])

    def test_quiet_when_maintainer_was_told(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(
                        1,
                        (_finding(),),
                        (
                            _decision(
                                did="D-3",
                                reversible="no",
                                basis="selectors.py:347; maintainer told 2026-08-30",
                            ),
                        ),
                    )
                ],
            )

            self.assertEqual(self._sweep(repo), [])

    def test_quiet_on_reversible_decision(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(
                        1, (_finding(),), (_decision(did="D-1", reversible="yes"),)
                    )
                ],
            )

            self.assertEqual(self._sweep(repo), [])

    def test_reports_a_decision_with_no_reversible_judgement(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(1, (_finding(),), (_decision(did="D-4", reversible=""),))
                ],
            )

            drift = self._sweep(repo)
            self.assertEqual(len(drift), 1)
            self.assertIn("no `Reversible` judgement", drift[0].detail)

    def test_absent_artifact_is_silent(self):
        """MANDATORY: no `.review.md` must produce NOTHING, or the whole corpus would be reported."""
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            # No review written at all.
            self.assertEqual(self._sweep(repo), [])

    def test_malformed_artifact_is_reported_and_does_not_raise(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            review_path = repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[rf.Round(1, (_finding(severity="low", decision="open"),), ())],
            )
            review_path.write_text(
                review_path.read_text(encoding="utf-8").replace(
                    "| low |", "| HGIH |", 1
                ),
                encoding="utf-8",
            )

            drift = self._sweep(repo)
            self.assertTrue(drift, "a malformed review must be reported, not skipped")
            self.assertTrue(
                any("malformed" in d.detail for d in drift),
                f"expected a malformed-artifact finding, got {[d.detail for d in drift]}",
            )

    def test_only_the_current_round_carries_an_obligation(self):
        """A round-1 irreversible decision superseded by round 2 no longer fires."""
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(
                        1, (_finding(),), (_decision(did="D-1", reversible="no"),)
                    ),
                    rf.Round(
                        2, (_finding(),), (_decision(did="D-2", reversible="yes"),)
                    ),
                ],
            )

            self.assertEqual(self._sweep(repo), [])

    def test_terminal_lane_plans_are_grandfathered(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                disposition="executed",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(1, (_finding(),), (_decision(did="D-2", reversible="no"),))
                ],
            )

            self.assertEqual(
                self._sweep(repo),
                [],
                "a terminal-lane plan must not be retroactively litigated",
            )

    def test_registered_as_an_advisory_warning_not_an_error(self):
        """Registration is behavioral: an unregistered id defaults to ERROR severity."""
        spec = check_engine.RULE_REGISTRY["check.review-decision-unescalated"]
        self.assertEqual(spec.severity, "warning")
        self.assertNotEqual(spec, check_engine._DEFAULT_RULESPEC)

    def test_the_finding_carries_the_registered_warning_severity(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(1, (_finding(),), (_decision(did="D-2", reversible="no"),))
                ],
            )

            drift = self._sweep(repo)
            self.assertEqual(len(drift), 1)
            self.assertEqual(drift[0].severity, "warning")
            self.assertEqual(
                check_engine.finding_dict(drift[0])["severity"],
                "warning",
                "the serialized finding must carry the registered severity",
            )

    def test_warning_severity_still_drives_a_nonzero_findings_exit(self):
        """PINS THE MEASURED TRUTH so no future reader overreads 'advisory'.

        `artifact_core.drift_exit_code` exempts only `info`, so this `warning` DOES produce exit 1.
        What the severity buys is the absence of a LIFECYCLE gate, not immunity from the exit code. If
        someone later 'clarifies' the docs to claim a warning cannot fail a check, this test fails.
        """
        from agent_workflows.artifact_core import drift_exit_code

        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(1, (_finding(),), (_decision(did="D-2", reversible="no"),))
                ],
            )

            drift = self._sweep(repo)
            self.assertEqual(
                drift_exit_code(drift),
                1,
                "a warning-severity finding contributes to the findings exit; only info is exempt",
            )

    def test_reached_by_both_check_plans_and_check_all(self):
        """The plans-type content path is shared, so one wiring serves both entry points."""
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            repo.builder.plan(
                id6="abc123",
                title="fixture plan",
                when="2026-08-30",
                status="to-review",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
            )
            repo.builder.review(
                "abc123",
                when="2026-08-30",
                set="fixture",
                order=1,
                slug="a-fixture-plan",
                reviewer="opencode test",
                verdict="APPROVE",
                rounds=[
                    rf.Round(1, (_finding(),), (_decision(did="D-2", reversible="no"),))
                ],
            )

            for target in (["plans"], ["all"]):
                drift = check_engine.check_types(repo.root, target)
                hits = [
                    d for d in drift if d.rule == "check.review-decision-unescalated"
                ]
                self.assertEqual(
                    len(hits),
                    1,
                    f"`aw check {target[0]}` must reach the rule exactly once, got {hits}",
                )


class DecisionsPlaceholderTests(unittest.TestCase):
    """58soy-neq22 (E-03): empty `(none)` placeholder rows under `### Decisions` are ignored."""

    def _write_plan_and_review(
        self, repo: _Repo, decision_rows: list[str], *, id6: str = "abc123"
    ) -> Path:
        repo.builder.plan(
            id6=id6,
            title="fixture plan",
            when="2026-12-10",
            status="to-review",
            set="fixture",
            order=1,
            slug="a-fixture-plan",
        )
        review_path = repo.builder.review(
            id6,
            when="2026-12-10",
            set="fixture",
            order=1,
            slug="a-fixture-plan",
            reviewer="opencode test",
            verdict="APPROVE",
            rounds=[rf.Round(1, (_finding(),), ())],
        )
        assert isinstance(review_path, Path)
        decisions_block = "\n".join(
            [
                "",
                "### Decisions",
                "",
                "| ID | Question | Chosen | Alternatives considered | Basis | Reversible |",
                "| --- | --- | --- | --- | --- | --- |",
                *decision_rows,
                "",
            ]
        )
        review_path.write_text(
            review_path.read_text(encoding="utf-8").rstrip("\n")
            + "\n"
            + decisions_block,
            encoding="utf-8",
        )
        return review_path

    def test_empty_decisions_placeholder_helper_predicate(self):
        self.assertTrue(
            rf._is_empty_decisions_placeholder(["(none)", "", "", "", "", ""])
        )
        self.assertTrue(
            rf._is_empty_decisions_placeholder([" (None) ", "   ", "\t", "", " ", ""])
        )
        self.assertFalse(rf._is_empty_decisions_placeholder(["(none)", ""]))
        self.assertFalse(rf._is_empty_decisions_placeholder([]))
        self.assertFalse(
            rf._is_empty_decisions_placeholder(
                ["(none)", "real question", "", "", "", ""]
            )
        )
        self.assertFalse(
            rf._is_empty_decisions_placeholder(["(none)", "", "", "", "", "yes"])
        )
        self.assertFalse(
            rf._is_empty_decisions_placeholder(["D-4", "", "", "", "", ""])
        )
        self.assertFalse(
            rf._is_empty_decisions_placeholder(["none", "", "", "", "", ""])
        )

    def test_empty_none_placeholder_ignored_on_parse(self):
        for row in (
            "| (none) | | | | | |",
            "| (None) |   |   |   |   |   |",
        ):
            with self.subTest(row=row), TemporaryDirectory() as td:
                repo = _Repo(Path(td))
                review_path = self._write_plan_and_review(repo, [row])
                text = review_path.read_text(encoding="utf-8")

                doc_from_text = rf.parse_review_text(text, path=review_path)
                self.assertEqual(doc_from_text.current_decisions(), ())
                self.assertEqual(doc_from_text.diagnostics, ())

                doc_from_file = rf.parse_review_file(review_path)
                self.assertEqual(doc_from_file.current_decisions(), ())
                self.assertEqual(doc_from_file.diagnostics, ())

    def test_mixed_decisions_table_preserves_real_decisions(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            review_path = self._write_plan_and_review(
                repo,
                [
                    "| (none) | | | | | |",
                    "| D-1 | which resolver? | selectors.resolve | hand-rolled | selectors.py:347 | yes |",
                ],
            )
            text = review_path.read_text(encoding="utf-8")

            for doc in (
                rf.parse_review_text(text, path=review_path),
                rf.parse_review_file(review_path),
            ):
                self.assertEqual(doc.diagnostics, ())
                self.assertEqual(len(doc.current_decisions()), 1)
                self.assertEqual(doc.current_decisions()[0].id, "D-1")
                self.assertEqual(doc.current_decisions()[0].reversible, "yes")

    def test_populated_none_row_preserved_and_checked_for_escalation(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            review_path = self._write_plan_and_review(
                repo,
                [
                    "| (none) | Escalated PR-006 instead of deciding unilaterally. | Escalated to maintainer. | Re-chain sibling plans unilaterally. | steps/s5-questions.md | yes |"
                ],
            )
            doc = rf.parse_review_file(review_path)
            self.assertEqual(doc.diagnostics, ())
            self.assertEqual(len(doc.current_decisions()), 1)
            self.assertEqual(doc.current_decisions()[0].id, "(none)")
            self.assertEqual(doc.current_decisions()[0].reversible, "yes")
            self.assertEqual(
                check_engine.check_review_decision_unescalated(repo.root), []
            )

        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            review_path = self._write_plan_and_review(
                repo,
                [
                    "| (none) | Escalated PR-006 instead of deciding unilaterally. | Escalated to maintainer. | Re-chain sibling plans unilaterally. | steps/s5-questions.md | |"
                ],
            )
            doc = rf.parse_review_file(review_path)
            self.assertEqual(doc.diagnostics, ())
            self.assertEqual(len(doc.current_decisions()), 1)
            self.assertEqual(doc.current_decisions()[0].id, "(none)")
            self.assertEqual(doc.current_decisions()[0].reversible, "")

            drift = check_engine.check_review_decision_unescalated(repo.root)
            self.assertEqual(len(drift), 1)
            self.assertEqual(drift[0].rule, "check.review-decision-unescalated")
            self.assertIn("no `Reversible` judgement", drift[0].detail)

    def test_non_none_blank_row_is_preserved_and_flagged(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            review_path = self._write_plan_and_review(repo, ["| D-4 | | | | | |"])

            doc = rf.parse_review_file(review_path)
            self.assertEqual(doc.diagnostics, ())
            self.assertEqual(len(doc.current_decisions()), 1)
            self.assertEqual(doc.current_decisions()[0].id, "D-4")

            drift = check_engine.check_review_decision_unescalated(repo.root)
            self.assertEqual(len(drift), 1)
            self.assertEqual(drift[0].rule, "check.review-decision-unescalated")
            self.assertIn("no `Reversible` judgement", drift[0].detail)

    def test_malformed_none_row_still_emits_rev_p001_and_triggers_check(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            review_path = self._write_plan_and_review(repo, ["| (none) | |"])
            text = review_path.read_text(encoding="utf-8")

            for doc in (
                rf.parse_review_text(text, path=review_path),
                rf.parse_review_file(review_path),
            ):
                self.assertEqual(doc.current_decisions(), ())
                self.assertEqual(len(doc.diagnostics), 1)
                self.assertEqual(doc.diagnostics[0].code, rf.D_MALFORMED_ROW)

            drift = check_engine.check_review_decision_unescalated(repo.root)
            self.assertEqual(len(drift), 1)
            self.assertEqual(drift[0].rule, "check.review-decision-unescalated")
            self.assertIn("malformed", drift[0].detail)
            self.assertIn(rf.D_MALFORMED_ROW, drift[0].detail)

    def test_pending_plan_with_empty_none_placeholder_passes_check_and_audit_verb(self):
        with TemporaryDirectory() as td:
            repo = _Repo(Path(td))
            self._write_plan_and_review(repo, ["| (none) | | | | | |"])

            drift = check_engine.check_review_decision_unescalated(repo.root)
            self.assertEqual(drift, [])
            self.assertEqual(artifact_core.drift_exit_code(drift), 0)

            rows, diags = reviews.collect_decisions(repo.root)
            self.assertEqual((rows, diags), ([], []))

            buf = io.StringIO()
            args = SimpleNamespace(
                dir=str(repo.root),
                selector=None,
                irreversible=False,
                agent=False,
                json=False,
                no_color=True,
            )
            with redirect_stdout(buf):
                rc = reviews.run_decisions(args)
            out = buf.getvalue()
            self.assertEqual(rc, 0)
            self.assertIn("no decisions recorded", out)
            self.assertNotIn("UNJUDGED", out)


class ResidualKeyTests(unittest.TestCase):
    def test_blocking_escalated_finding_ids(self):
        self.assertEqual(
            check_engine._blocking_escalated_finding_ids(
                [
                    {"Blocking": "yes", "Finding": "F-3, f-5."},
                    {"Blocking": "no", "Finding": "F-9"},
                    {"Blocking": "yes"},
                    {"Blocking": "YES", "Finding": "`F-7`;F-8"},
                ]
            ),
            {"F-3", "F-5", "F-7", "F-8"},
        )
        self.assertEqual(check_engine._blocking_escalated_finding_ids(None), set())


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
