"""Tests for gate findings_summary display and Phase 1A authoring intros (research 32sum-ken83)."""

from __future__ import annotations

import unittest

from agent_workflows import ipd_authoring, meta_cli, plan_readiness


class GateFindingsSummaryDisplayTests(unittest.TestCase):
    def test_latest_gate_findings_summary_uses_newest_gate_only(self) -> None:
        events = [
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE WITH REVISIONS APPLIED",
                "readiness": "go-pending-approval",
                "findings_summary": "Optional split preferred for parallel delivery.",
            },
            {
                "op": "review",
                "round": 2,
                "review_kind": "refinement",
                "verdict": "REFINED",
                "findings_summary": "Refinement note must be ignored.",
            },
        ]
        got = plan_readiness.latest_gate_findings_summary(events)
        self.assertIsNotNone(got)
        assert got is not None
        self.assertEqual(got["round"], 1)
        self.assertEqual(
            got["findings_summary"],
            "Optional split preferred for parallel delivery.",
        )
        self.assertEqual(
            plan_readiness.format_gate_findings_summary(got),
            "review summary (round 1, APPROVE WITH REVISIONS APPLIED): Optional split preferred for parallel delivery.",
        )
        self.assertEqual(
            plan_readiness.format_gate_findings_summary(got, stale=True),
            "review summary (round 1, APPROVE WITH REVISIONS APPLIED, STALE): Optional split preferred for parallel delivery.",
        )

    def test_latest_gate_findings_summary_never_reuses_older_round(self) -> None:
        events = [
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "findings_summary": "Old round summary.",
            },
            {
                "op": "review",
                "round": 2,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
            },
        ]
        self.assertIsNone(plan_readiness.latest_gate_findings_summary(events))
        self.assertEqual(plan_readiness.format_gate_findings_summary(None), "")

    def test_meta_cli_history_row_includes_findings_summary(self) -> None:
        ev = {
            "seq": 4,
            "at": "2026-12-31T20:00:00Z",
            "op": "review",
            "review_kind": "gate",
            "round": 1,
            "verdict": "APPROVE WITH REVISIONS APPLIED",
            "findings_summary": "Optional split if two teams are available.",
            "actor": {"tool": "aw meta log-review"},
        }
        row = meta_cli._fmt_event_row(ev)
        self.assertIn("summary: Optional split if two teams are available.", row)


class AuthoringIntroPhase1ATests(unittest.TestCase):
    def test_child_and_orchestrator_intros_distinguish_action_and_plan_splits(
        self,
    ) -> None:
        child = ipd_authoring.build_skeleton(
            kind="child",
            title="Child plan",
            author="test",
            when="2026-12-31",
            set_name="demoset",
            order=1,
            plan_id="12bab-cac34",
        )
        orch = ipd_authoring.build_skeleton(
            kind="orchestrator",
            title="Coordinator",
            author="test",
            when="2026-12-31",
            set_name="demoset",
            order=0,
            plan_id="12bab-cac35",
        )
        self.assertNotIn("else split it into more child plans", child)
        self.assertIn("split the E-item inside this plan first", child)
        self.assertNotIn("about 5 E-items", orch)
        self.assertIn("one `CONFIRM` check per child plan", orch)
        self.assertIn("no `IPD-Z603` implementation sizing targets", orch)


if __name__ == "__main__":
    unittest.main()
