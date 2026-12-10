"""Outcome tests for lifecycle gate coverage reporting across history date collapse (IPD 62joq-pay64).

Pins the reported-not-silent property: when unified UTC history dates collapse date variation,
a plan with two or more distinct forward statuses whose transitions cannot be ordered yields
an advisory `check.lifecycle-transition-unvalidated` (info) finding rather than silently
validating nothing.

Assertions drive the checker and evaluate findings; no source inspection or regex is used.
"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from agent_workflows import artifact_core as core
from agent_workflows import check_engine as ce


def _fixture_plan_text(id6: str, history_text: str, status: str = "approved") -> str:
    # Rule 3: check_lifecycle_transition_coverage and check_lifecycle_transitions walk
    # legacy inline ## Workflow history blocks directly, so fixtures retain literal text.
    lines = [
        f"# IPD: Fixture {id6}",
        "",
        "- Date: 2026-09-01",
        "- Kind: child",
        "- Scope-Paths: agent_workflows/check_engine.py",
        "- Item-Dependencies: none",
        f"- Status: {status}",
        "- Set: demo",
        "- Order: 1",
        "- Priority: medium",
        "- Work-Kind: chore",
        "- Author: fixture",
        f"- Id: {id6}",
    ]
    if status == "approved":
        lines.append("- Approval: 2026-09-03, recorded via aw ipd set")
    lines.extend(["", "## Workflow history", "", history_text, ""])
    return "\n".join(lines)


class LifecycleGateCoverageTests(unittest.TestCase):
    """Pin the reported-not-silent property across history date collapse."""

    RULE_ID = "check.lifecycle-transition-unvalidated"

    def _setup_fixture_repo(
        self, tmpdir: str, filename: str, content: str, bucket: str = "pending"
    ) -> Path:
        tmproot = Path(tmpdir)
        target_dir = tmproot / ".aw" / "records" / "plans" / bucket
        target_dir.mkdir(parents=True, exist_ok=True)
        plan_file = target_dir / filename
        plan_file.write_text(content, encoding="utf-8")
        return tmproot

    def test_two_date_legal_lifecycle_has_no_coverage_finding(self):
        """A two-date legal lifecycle validates transitions; coverage check emits 0 findings."""
        history = (
            "- 2026-09-02 approved (agent): ok\n"
            "- 2026-09-02 reviewed (agent): ok\n"
            "- 2026-09-02 to-review (agent): ok\n"
            "- 2026-09-01 draft (agent): ok"
        )
        content = _fixture_plan_text("twod01", history, status="approved")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = self._setup_fixture_repo(
                tmpdir, "20260901-twod01-01-twod01-two-date.ipd.md", content
            )
            # Sibling coverage checker emits no findings because transitions are validated.
            coverage_drifts = ce.check_lifecycle_transition_coverage(
                tmproot, include_untracked=True
            )
            self.assertEqual(coverage_drifts, [])

            # Existing transition checker also emits no violation findings.
            invalid_drifts = ce.check_lifecycle_transitions(
                tmproot, include_untracked=True
            )
            self.assertEqual(invalid_drifts, [])

    def test_one_date_collapsed_lifecycle_reports_coverage_finding(self):
        """The same lifecycle on one date validates 0 transitions; companion emits one info finding."""
        history = (
            "- 2026-09-02 approved (agent): ok\n"
            "- 2026-09-02 reviewed (agent): ok\n"
            "- 2026-09-02 to-review (agent): ok\n"
            "- 2026-09-02 draft (agent): ok"
        )
        content = _fixture_plan_text("oned01", history, status="approved")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = self._setup_fixture_repo(
                tmpdir, "20260902-oned01-01-oned01-one-date.ipd.md", content
            )
            # Sibling coverage checker reports the coverage loss with exactly one finding.
            coverage_drifts = ce.check_lifecycle_transition_coverage(
                tmproot, include_untracked=True
            )
            self.assertEqual(len(coverage_drifts), 1)
            d = coverage_drifts[0]
            self.assertEqual(d.rule, self.RULE_ID)
            self.assertEqual(d.severity, "info")

            # Detail must name distinct statuses and unorderable group dates.
            for st in ("draft", "to-review", "reviewed", "approved"):
                self.assertIn(st, d.detail)
            self.assertIn("2026-09-02", d.detail)

            # Non-regression of existing rule: check_lifecycle_transitions still returns []
            # (the new finding is NOT appended to check_lifecycle_transitions).
            invalid_drifts = ce.check_lifecycle_transitions(
                tmproot, include_untracked=True
            )
            self.assertEqual(invalid_drifts, [])

    def test_single_status_negative_produces_no_coverage_finding(self):
        """A plan with only one distinct status in history emits no coverage finding (noise guard)."""
        history = "- 2026-09-01 draft (agent): created"
        content = _fixture_plan_text("sngl01", history, status="draft")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = self._setup_fixture_repo(
                tmpdir, "20260901-sngl01-01-sngl01-single-status.ipd.md", content
            )
            coverage_drifts = ce.check_lifecycle_transition_coverage(
                tmproot, include_untracked=True
            )
            self.assertEqual(coverage_drifts, [])

    def test_terminal_plan_scoping_produces_no_coverage_finding(self):
        """A terminal plan with collapsed history produces no coverage finding (grandfathered)."""
        history = "- 2026-09-02 approved (agent): ok\n" "- 2026-09-02 draft (agent): ok"
        content = _fixture_plan_text("term01", history, status="approved")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = self._setup_fixture_repo(
                tmpdir,
                "20260902-term01-01-term01-executed.ipd.md",
                content,
                bucket="executed",
            )
            coverage_drifts = ce.check_lifecycle_transition_coverage(
                tmproot, include_untracked=True
            )
            self.assertEqual(coverage_drifts, [])

    def test_two_limb_exit_code_proof(self):
        """Canonical two-limb severity and exit code proof: info exits 0; swapped to error exits 1."""
        # Limb 1: Registry severity is info
        spec = ce.rule_spec(self.RULE_ID)
        self.assertEqual(spec.severity, "info")

        # Limb 2: drift_exit_code over enriched findings is 0, and 1 when severity is error
        history = "- 2026-09-02 approved (agent): ok\n" "- 2026-09-02 draft (agent): ok"
        content = _fixture_plan_text("exit01", history, status="approved")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = self._setup_fixture_repo(
                tmpdir, "20260902-exit01-01-exit01-plan.ipd.md", content
            )
            coverage_drifts = ce.check_lifecycle_transition_coverage(
                tmproot, include_untracked=True
            )
            self.assertEqual(len(coverage_drifts), 1)

            # Exit code over info findings is 0
            self.assertEqual(core.drift_exit_code(coverage_drifts), 0)

            # Swapping severity to error changes exit code to 1
            as_error = [d._replace(severity="error") for d in coverage_drifts]
            self.assertEqual(core.drift_exit_code(as_error), 1)

    def test_check_type_plans_integration(self):
        """check_type(repo, 'plans') composes the coverage rule in its check_content pass."""
        history = "- 2026-09-02 approved (agent): ok\n" "- 2026-09-02 draft (agent): ok"
        content = _fixture_plan_text("integ1", history, status="approved")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = self._setup_fixture_repo(
                tmpdir, "20260902-integ1-01-integ1-plan.ipd.md", content
            )
            all_drifts = ce.check_type(tmproot, "plans", include_untracked=True)
            coverage_matches = [d for d in all_drifts if d.rule == self.RULE_ID]
            self.assertEqual(len(coverage_matches), 1)
            self.assertEqual(coverage_matches[0].severity, "info")

    def _setup_schema2_repo(
        self, tmpdir: str, id6: str, status: str, events: list[dict]
    ) -> Path:
        tmproot = Path(tmpdir)
        (tmproot / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (tmproot / ".aw" / "config" / "project.json").write_text(
            '{"metadata_schema": 2}\n', encoding="utf-8"
        )
        pending_dir = tmproot / ".aw" / "records" / "plans" / "pending"
        pending_dir.mkdir(parents=True, exist_ok=True)
        meta_dir = tmproot / ".aw" / "records" / "meta"
        meta_dir.mkdir(parents=True, exist_ok=True)
        plan_file = pending_dir / f"20260902-demo-01-{id6}-schema2.ipd.md"
        plan_file.write_text(
            f"---\nid: {id6}\nstatus: {status}\n---\n\n"
            f"# IPD: Schema-2 coverage fixture {id6}\n\n"
            "## Goal\nVerify lifecycle transition coverage on schema-2 logs.\n",
            encoding="utf-8",
        )
        meta_file = meta_dir / f"{id6}.jsonl"
        meta_file.write_text(
            "\n".join(json.dumps(ev, sort_keys=True) for ev in events) + "\n",
            encoding="utf-8",
        )
        return tmproot

    def test_schema2_same_utc_day_structured_transitions_have_no_coverage_finding(self):
        """Schema-2 same-UTC-date structured events carry per-artifact seq and validate cleanly."""
        id6 = "s2cv01"
        rel = f"plans/pending/20260902-demo-01-{id6}-schema2.ipd.md"
        events = [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "op": "create",
                "at": "2026-09-02T09:00:00+00:00",
                "actor": {"tool": "aw ipd scaffold"},
                "path": rel,
                "fields": {
                    "id": id6,
                    "type": "ipd",
                    "status": "draft",
                    "title": "Same-day schema-2",
                    "set": "demo",
                    "order": 1,
                    "plan_role": "child",
                },
            },
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "op": "transition",
                "at": "2026-09-02T09:05:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "draft",
                "to": "to-review",
            },
            {
                "v": 1,
                "seq": 3,
                "append": 3,
                "op": "transition",
                "at": "2026-09-02T09:10:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "to-review",
                "to": "reviewed",
            },
            {
                "v": 1,
                "seq": 4,
                "append": 4,
                "op": "transition",
                "at": "2026-09-02T09:15:00+00:00",
                "actor": {"tool": "aw set"},
                "by_human": True,
                "from": "reviewed",
                "to": "approved",
            },
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = self._setup_schema2_repo(tmpdir, id6, "approved", events)
            self.assertEqual(
                ce.check_lifecycle_transition_coverage(tmproot, include_untracked=True),
                [],
            )
            self.assertEqual(
                ce.check_lifecycle_transitions(tmproot, include_untracked=True), []
            )

    def test_schema2_migrated_collapsed_legacy_reports_coverage_finding(self):
        """Migrated schema-2 plan with same-date collapsed legacy history emits one info finding."""
        id6 = "s2cv02"
        rel = f"plans/pending/20260902-demo-01-{id6}-schema2.ipd.md"
        events = [
            {
                "v": 1,
                "seq": 0,
                "append": 0,
                "op": "checkpoint",
                "at": "2026-12-03T00:00:00Z",
                "actor": {"tool": "aw migrate metadata"},
                "path": rel,
                "fields": {
                    "id": id6,
                    "type": "ipd",
                    "status": "approved",
                    "title": "Migrated collapsed legacy",
                    "set": "demo",
                    "order": 1,
                    "plan_role": "child",
                },
            },
            {
                "v": 1,
                "seq": 1,
                "append": 0,
                "op": "legacy",
                "source": "history",
                "observed_day": "2026-09-02",
                "at": "2026-12-03T00:00:00Z",
                "actor": {"tool": "aw migrate metadata"},
                "position": 0,
                "ordering_confidence": "unknown",
                "line": "- 2026-09-02 approved (agent): ok",
            },
            {
                "v": 1,
                "seq": 2,
                "append": 0,
                "op": "legacy",
                "source": "history",
                "observed_day": "2026-09-02",
                "at": "2026-12-03T00:00:00Z",
                "actor": {"tool": "aw migrate metadata"},
                "position": 1,
                "ordering_confidence": "unknown",
                "line": "- 2026-09-02 reviewed (agent): ok",
            },
            {
                "v": 1,
                "seq": 3,
                "append": 0,
                "op": "legacy",
                "source": "history",
                "observed_day": "2026-09-02",
                "at": "2026-12-03T00:00:00Z",
                "actor": {"tool": "aw migrate metadata"},
                "position": 2,
                "ordering_confidence": "unknown",
                "line": "- 2026-09-02 to-review (agent): ok",
            },
            {
                "v": 1,
                "seq": 4,
                "append": 0,
                "op": "legacy",
                "source": "history",
                "observed_day": "2026-09-02",
                "at": "2026-12-03T00:00:00Z",
                "actor": {"tool": "aw migrate metadata"},
                "position": 3,
                "ordering_confidence": "unknown",
                "line": "- 2026-09-02 draft (agent): ok",
            },
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = self._setup_schema2_repo(tmpdir, id6, "approved", events)
            coverage_drifts = ce.check_lifecycle_transition_coverage(
                tmproot, include_untracked=True
            )
            self.assertEqual(len(coverage_drifts), 1)
            d = coverage_drifts[0]
            self.assertEqual(d.rule, self.RULE_ID)
            self.assertEqual(d.severity, "info")
            for st in ("draft", "to-review", "reviewed", "approved"):
                self.assertIn(st, d.detail)
            self.assertIn("2026-09-02", d.detail)
            self.assertEqual(
                ce.check_lifecycle_transitions(tmproot, include_untracked=True), []
            )


if __name__ == "__main__":
    unittest.main()
