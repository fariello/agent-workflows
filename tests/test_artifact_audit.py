"""Focused unit tests for agent_workflows.artifact_audit engine (51hum-haw53 E-02, E-03)."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from agent_workflows import artifact_audit as _audit
from agent_workflows import runner_shared, runner_shutdown
from tests.record_builder import RecordBuilder


class TestAllowedLifecyclePairs(unittest.TestCase):
    """Test paired status and directory expectations across artifact types and actions (V-02)."""

    def test_backlog_plan_success_pairs(self) -> None:
        pairs = _audit.allowed_lifecycle_pairs("backlog", "plan", "executed")
        self.assertEqual(pairs, [("graduated", "graduated"), ("done", "done")])

    def test_backlog_execute_success_pairs(self) -> None:
        pairs = _audit.allowed_lifecycle_pairs("backlog", "execute", "executed")
        self.assertEqual(pairs, [("done", "done")])

    def test_spec_plan_success_pairs(self) -> None:
        pairs = _audit.allowed_lifecycle_pairs("specs", "plan", "executed")
        self.assertEqual(
            pairs, [("implementing", "implementing"), ("implemented", "implemented")]
        )

    def test_spec_review_success_pairs(self) -> None:
        pairs = _audit.allowed_lifecycle_pairs("specs", "review", "executed")
        self.assertEqual(pairs, [("reviewed", "reviewed"), ("approved", "approved")])

    def test_ipd_execute_success_pairs(self) -> None:
        pairs = _audit.allowed_lifecycle_pairs("plans", "execute", "executed")
        self.assertEqual(
            pairs,
            [
                ("executed", "executed"),
                ("complete", "executed"),
                ("superseded", "superseded"),
                ("not-executed", "not-executed"),
                ("reusable", "reusable"),
            ],
        )

    def test_ipd_review_success_pairs(self) -> None:
        pairs = _audit.allowed_lifecycle_pairs("plans", "review", "executed")
        self.assertEqual(pairs, [("reviewed", "pending"), ("approved", "pending")])

    def test_unstarted_typed_steps_with_initial_status(self) -> None:
        # Backlog queued with initial status open
        bk_pairs = _audit.allowed_lifecycle_pairs(
            "backlog", "plan", "queued", initial_status="open"
        )
        self.assertEqual(bk_pairs, [("open", "open")])

        # Spec queued with initial status approved (for plan)
        sp_plan_pairs = _audit.allowed_lifecycle_pairs(
            "specs", "plan", "queued", initial_status="approved"
        )
        self.assertEqual(sp_plan_pairs, [("approved", "approved")])

        # Spec queued with initial status to-review (for review)
        sp_rev_pairs = _audit.allowed_lifecycle_pairs(
            "specs", "review", "queued", initial_status="to-review"
        )
        self.assertEqual(sp_rev_pairs, [("to-review", "to-review")])

    def test_typed_steps_fallback_when_initial_status_absent(self) -> None:
        bk_pairs = _audit.allowed_lifecycle_pairs(
            "backlog", "plan", "queued", initial_status=None, is_explicit_type=True
        )
        self.assertEqual(bk_pairs, [("open", "open")])

        sp_pairs = _audit.allowed_lifecycle_pairs(
            "specs", "plan", "queued", initial_status=None, is_explicit_type=True
        )
        self.assertEqual(sp_pairs, [("approved", "approved")])

    def test_pre_terminal_plan_branches_accept_auto_approved(self) -> None:
        # Branch 1: initial_status present (both != auto-approved and == auto-approved)
        pairs_from_review = _audit.allowed_lifecycle_pairs(
            "plans",
            "execute",
            "queued",
            initial_status="to-review",
            is_explicit_type=True,
        )
        self.assertIn(("auto-approved", "pending"), pairs_from_review)
        self.assertEqual(
            pairs_from_review.index(("auto-approved", "pending")),
            pairs_from_review.index(("approved", "pending")) + 1,
        )

        pairs_from_auto = _audit.allowed_lifecycle_pairs(
            "plans",
            "execute",
            "queued",
            initial_status="auto-approved",
            is_explicit_type=True,
        )
        self.assertEqual(pairs_from_auto[0], ("auto-approved", "pending"))
        self.assertEqual(pairs_from_auto.count(("auto-approved", "pending")), 1)

        # Branch 2: explicit-type fallback (no initial_status)
        pairs_explicit_fallback = _audit.allowed_lifecycle_pairs(
            "plans", "execute", "queued", initial_status=None, is_explicit_type=True
        )
        self.assertIn(("auto-approved", "pending"), pairs_explicit_fallback)
        self.assertEqual(
            pairs_explicit_fallback.index(("auto-approved", "pending")),
            pairs_explicit_fallback.index(("approved", "pending")) + 1,
        )

        # Branch 3: legacy untyped fallback
        pairs_legacy = _audit.allowed_lifecycle_pairs(
            None, "execute", "queued", initial_status=None, is_explicit_type=False
        )
        self.assertIn(("auto-approved", "pending"), pairs_legacy)
        self.assertEqual(
            pairs_legacy.index(("auto-approved", "pending")),
            pairs_legacy.index(("approved", "pending")) + 1,
        )

        # Success branch stays unchanged: executed still requires executed/
        pairs_exec = _audit.allowed_lifecycle_pairs(
            "plans",
            "execute",
            "executed",
            initial_status="to-review",
            is_explicit_type=True,
        )
        self.assertNotIn(("auto-approved", "pending"), pairs_exec)


class TestArtifactAuditEngine(unittest.TestCase):
    """Engine tests for audit_artifact, paired placement, type conflicts, and monthly shards (V-02, V-03)."""

    def setUp(self) -> None:
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)

    def tearDown(self) -> None:
        self.td.cleanup()

    def _write_file(self, rel_path: str, content: str) -> Path:
        p = self.root / rel_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def test_backlog_plan_success_unchanged(self) -> None:
        self._write_file(
            ".aw/records/backlog/graduated/20260928-testset-01-bk0001-sample.backlog.md",
            RecordBuilder().backlog(
                id6="bk0001",
                status="graduated",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        audit = _audit.audit_artifact(
            self.root,
            "bk0001",
            "20260928-testset-01-bk0001-sample",
            status="executed",
            artifact_type="backlog",
            action="plan",
        )
        self.assertFalse(audit.missing_entirely)
        self.assertFalse(audit.location_mismatch)
        self.assertFalse(audit.status_mismatch)
        self.assertFalse(audit.has_discrepancy)
        self.assertEqual(audit.difference_class, _audit.CLASS_UNCHANGED)

    def test_backlog_done_success_unchanged(self) -> None:
        self._write_file(
            ".aw/records/backlog/done/20260928-testset-01-bk0002-sample.backlog.md",
            RecordBuilder().backlog(
                id6="bk0002",
                status="done",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        audit = _audit.audit_artifact(
            self.root,
            "bk0002",
            "20260928-testset-01-bk0002-sample",
            status="executed",
            artifact_type="backlog",
            action="plan",
        )
        self.assertFalse(audit.has_discrepancy)
        self.assertEqual(audit.difference_class, _audit.CLASS_UNCHANGED)

    def test_spec_plan_success_unchanged(self) -> None:
        self._write_file(
            ".aw/records/specs/implementing/20260928-testset-01-sp0001-sample.spec.md",
            RecordBuilder().spec(
                id6="sp0001",
                status="implementing",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        audit = _audit.audit_artifact(
            self.root,
            "sp0001",
            "20260928-testset-01-sp0001-sample",
            status="executed",
            artifact_type="specs",
            action="plan",
        )
        self.assertFalse(audit.has_discrepancy)
        self.assertEqual(audit.difference_class, _audit.CLASS_UNCHANGED)

    def test_matching_unstarted_typed_steps(self) -> None:
        self._write_file(
            ".aw/records/backlog/open/20260928-testset-01-bk0003-sample.backlog.md",
            RecordBuilder().backlog(
                id6="bk0003",
                status="open",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        audit = _audit.audit_artifact(
            self.root,
            "bk0003",
            "20260928-testset-01-bk0003-sample",
            status="queued",
            artifact_type="backlog",
            action="plan",
            initial_status="open",
        )
        self.assertFalse(audit.has_discrepancy)
        self.assertEqual(audit.difference_class, _audit.CLASS_UNCHANGED)

    def test_backlog_cross_pair_rejected(self) -> None:
        # A file in graduated/ declaring done is cross-paired and rejected
        self._write_file(
            ".aw/records/backlog/graduated/20260928-testset-01-bk0004-sample.backlog.md",
            RecordBuilder().backlog(
                id6="bk0004",
                status="done",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        audit = _audit.audit_artifact(
            self.root,
            "bk0004",
            "20260928-testset-01-bk0004-sample",
            status="executed",
            artifact_type="backlog",
            action="plan",
        )
        self.assertTrue(audit.location_mismatch)
        self.assertTrue(audit.status_mismatch)
        self.assertTrue(audit.has_discrepancy)
        self.assertEqual(audit.difference_class, _audit.CLASS_REGRESSED)

    def test_type_conflict_detected_and_reported_as_unknown(self) -> None:
        # Queue declares artifact_type="ipd", but disk file is a backlog file
        self._write_file(
            ".aw/records/backlog/open/20260928-testset-01-bk0005-sample.backlog.md",
            RecordBuilder().backlog(
                id6="bk0005",
                status="open",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        audit = _audit.audit_artifact(
            self.root,
            "bk0005",
            "20260928-testset-01-bk0005-sample",
            status="executed",
            artifact_type="ipd",
            action="execute",
        )
        self.assertTrue(audit.type_conflict)
        self.assertTrue(audit.location_mismatch)
        self.assertTrue(audit.status_mismatch)
        self.assertEqual(audit.difference_class, _audit.CLASS_UNKNOWN)
        self.assertEqual(audit.class_reason, _audit.UNKNOWN_TYPE_CONFLICT)

    def test_ipd_monthly_shard_not_location_mismatch(self) -> None:
        # IPD plan archived under monthly shard executed/202608/
        self._write_file(
            ".aw/records/plans/executed/202608/20260820-testset-01-pl0001-sample.ipd.md",
            RecordBuilder().plan(
                title="sample", id6="pl0001", status="executed", text_only=True
            ),
        )
        audit = _audit.audit_artifact(
            self.root,
            "pl0001",
            "20260820-testset-01-pl0001-sample",
            status="executed",
            artifact_type="ipd",
            action="execute",
        )
        self.assertFalse(audit.missing_entirely)
        self.assertFalse(audit.location_mismatch)
        self.assertFalse(audit.status_mismatch)
        self.assertFalse(audit.has_discrepancy)
        self.assertEqual(audit.difference_class, _audit.CLASS_UNCHANGED)

    def test_backlog_executed_without_transition_is_regressed(self) -> None:
        # Backlog item was dispatched under plan, executed, but is still in open/ reading open
        self._write_file(
            ".aw/records/backlog/open/20260928-testset-01-bk0006-sample.backlog.md",
            RecordBuilder().backlog(
                id6="bk0006",
                status="open",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        audit = _audit.audit_artifact(
            self.root,
            "bk0006",
            "20260928-testset-01-bk0006-sample",
            status="executed",
            artifact_type="backlog",
            action="plan",
        )
        self.assertTrue(audit.location_mismatch)
        self.assertTrue(audit.status_mismatch)
        self.assertTrue(audit.has_discrepancy)
        self.assertEqual(audit.difference_class, _audit.CLASS_REGRESSED)
        self.assertIn(
            "the run recorded executed (plan) but the artifact is in open/",
            audit.class_reason,
        )

    def test_spec_executed_without_transition_is_regressed(self) -> None:
        # Spec dispatched under plan, executed, but is still in approved/ reading approved
        self._write_file(
            ".aw/records/specs/approved/20260928-testset-01-sp0002-sample.spec.md",
            RecordBuilder().spec(
                id6="sp0002",
                status="approved",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        audit = _audit.audit_artifact(
            self.root,
            "sp0002",
            "20260928-testset-01-sp0002-sample",
            status="executed",
            artifact_type="specs",
            action="plan",
        )
        self.assertTrue(audit.location_mismatch)
        self.assertTrue(audit.status_mismatch)
        self.assertTrue(audit.has_discrepancy)
        self.assertEqual(audit.difference_class, _audit.CLASS_REGRESSED)

    def test_backlog_later_progress_evidenced_is_resolved(self) -> None:
        # Backlog item was queued in run, but later graduated with transition commit
        self._write_file(
            ".aw/records/backlog/graduated/20260928-testset-01-bk0007-sample.backlog.md",
            RecordBuilder().backlog(
                id6="bk0007",
                status="graduated",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        fake_idx = _audit.FinalizeEvidenceIndex(
            available=True,
            head_reachable={"head123", "commit456", "base000"},
            parents={"head123": ["commit456"], "commit456": ["base000"]},
            transition_commits={"bk0007": [("commit456", "graduated")]},
        )
        audit = _audit.audit_artifact(
            self.root,
            "bk0007",
            "20260928-testset-01-bk0007-sample",
            status="queued",
            artifact_type="backlog",
            action="plan",
            initial_status="open",
            evidence=fake_idx,
            ending_head="base000",
        )
        self.assertTrue(audit.has_discrepancy)
        self.assertEqual(audit.difference_class, _audit.CLASS_RESOLVED)
        self.assertEqual(audit.evidence_commit, "commit456")
        self.assertIn("transitioned after the run ended", audit.class_reason)

    def test_backlog_later_progress_without_evidence_is_unknown(self) -> None:
        # Backlog item was queued, now graduated, but no evidence commit found
        self._write_file(
            ".aw/records/backlog/graduated/20260928-testset-01-bk0008-sample.backlog.md",
            RecordBuilder().backlog(
                id6="bk0008",
                status="graduated",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        fake_idx = _audit.FinalizeEvidenceIndex(
            available=True,
            head_reachable={"head123", "base000"},
            parents={"head123": ["base000"]},
            transition_commits={},
        )
        audit = _audit.audit_artifact(
            self.root,
            "bk0008",
            "20260928-testset-01-bk0008-sample",
            status="queued",
            artifact_type="backlog",
            action="plan",
            initial_status="open",
            evidence=fake_idx,
            ending_head="base000",
        )
        self.assertTrue(audit.has_discrepancy)
        self.assertEqual(audit.difference_class, _audit.CLASS_UNKNOWN)
        self.assertIn(
            "no lifecycle transition commit in the after-the-run range",
            audit.class_reason,
        )

    def test_ipd_retired_with_banner_is_retired(self) -> None:
        self._write_file(
            ".aw/records/plans/superseded/20260928-testset-01-pl0002-sample.ipd.md",
            RecordBuilder().plan(
                title="sample",
                id6="pl0002",
                status="superseded",
                body="> **RETIRED**\n\n",
                text_only=True,
            ),
        )
        audit = _audit.audit_artifact(
            self.root,
            "pl0002",
            "20260928-testset-01-pl0002-sample",
            status="retired",
            artifact_type="ipd",
            action="execute",
        )
        self.assertFalse(audit.missing_entirely)
        self.assertFalse(audit.location_mismatch)
        self.assertFalse(audit.status_mismatch)
        self.assertEqual(audit.difference_class, _audit.CLASS_UNCHANGED)

    def test_audit_tracked_artifact_preserves_doctor_behavior(self) -> None:
        # Tracked only doctor audit returns None for valid terminal plan
        valid_p = self._write_file(
            ".aw/records/plans/executed/20260928-testset-01-pl0003-sample.ipd.md",
            RecordBuilder().plan(
                id6="pl0003",
                status="executed",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        self.assertIsNone(_audit.audit_tracked_artifact(self.root, valid_p))

        # Returns None for pending plan
        pending_p = self._write_file(
            ".aw/records/plans/pending/20260928-testset-01-pl0004-sample.ipd.md",
            RecordBuilder().plan(
                id6="pl0004",
                status="approved",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        self.assertIsNone(_audit.audit_tracked_artifact(self.root, pending_p))

        # Returns finding for terminal plan in executed/ declaring superseded
        drift_p = self._write_file(
            ".aw/records/plans/executed/20260928-testset-01-pl0005-sample.ipd.md",
            RecordBuilder().plan(
                id6="pl0005",
                status="superseded",
                set="testset",
                order=1,
                when="2026-09-28",
                text_only=True,
            ),
        )
        finding = _audit.audit_tracked_artifact(self.root, drift_p)
        self.assertIsNotNone(finding)
        assert finding is not None
        self.assertTrue(finding.location_mismatch)
        self.assertEqual(finding.difference_class, _audit.CLASS_UNKNOWN)
        self.assertEqual(finding.class_reason, _audit.UNKNOWN_TRACKED_ONLY)

    def test_catch_all_statuses_tolerated_unmoved_and_flagged_moved(self) -> None:
        """Characterization tests pinning both arms of 14tay-keh52 for all eight statuses (E-01).

        (a) A plan UNMOVED in pending/ reading - Status: approved must NOT be flagged
            (has_discrepancy=False, difference_class='unchanged').
        (b) A plan in executed/ reading - Status: executed must KEEP being flagged on both
            axes (location_mismatch=True, status_mismatch=True).
        """
        catch_all_statuses = (
            "failed",
            "failed-safely",
            "partial",
            "not-attempted",
            "merge-conflict",
            "integration-blocked",
            "merge-needs-human",
            "cancelled",
        )
        self._write_file(
            ".aw/records/plans/pending/20260930-testset-01-pl0010-unmoved.ipd.md",
            RecordBuilder().plan(
                title="unmoved sample", id6="pl0010", status="approved", text_only=True
            ),
        )
        self._write_file(
            ".aw/records/plans/executed/20260930-testset-01-pl0011-moved.ipd.md",
            RecordBuilder().plan(
                title="moved sample", id6="pl0011", status="executed", text_only=True
            ),
        )

        for st in catch_all_statuses:
            with self.subTest(status=st, shape="unmoved"):
                audit_unmoved = _audit.audit_artifact(
                    self.root,
                    "pl0010",
                    "20260930-testset-01-pl0010-unmoved",
                    status=st,
                    artifact_type="plans",
                    action="execute",
                )
                self.assertFalse(audit_unmoved.missing_entirely)
                self.assertFalse(audit_unmoved.location_mismatch)
                self.assertFalse(audit_unmoved.status_mismatch)
                self.assertFalse(audit_unmoved.has_discrepancy)
                self.assertEqual(audit_unmoved.difference_class, _audit.CLASS_UNCHANGED)

            with self.subTest(status=st, shape="moved"):
                audit_moved = _audit.audit_artifact(
                    self.root,
                    "pl0011",
                    "20260930-testset-01-pl0011-moved",
                    status=st,
                    artifact_type="plans",
                    action="execute",
                )
                self.assertFalse(audit_moved.missing_entirely)
                self.assertTrue(audit_moved.location_mismatch)
                self.assertTrue(audit_moved.status_mismatch)
                self.assertTrue(audit_moved.has_discrepancy)

    def test_catch_all_pre_terminal_statuses_tolerated_unmoved(self) -> None:
        """Pre-terminal statuses in pending/ are tolerated unmoved under terminal failures (E-01)."""
        for pre_st in ("to-review", "draft", "reviewed", "queued", "running"):
            stem = f"20260930-testset-01-pre{pre_st}-sample"
            self._write_file(
                f".aw/records/plans/pending/{stem}.ipd.md",
                RecordBuilder().plan(
                    title=pre_st,
                    id6="pre001",
                    when="2026-09-30",
                    set="testset",
                    order=1,
                    raw_fields={"Id": f"pre{pre_st[:3]}", "Status": pre_st},
                    text_only=True,
                ),
            )
            audit = _audit.audit_artifact(
                self.root,
                f"pre{pre_st[:3]}",
                stem,
                status="failed",
                artifact_type="plans",
                action="execute",
            )
            self.assertFalse(audit.has_discrepancy)
            self.assertEqual(audit.difference_class, _audit.CLASS_UNCHANGED)

    def test_terminal_states_tolerance_and_counterexample_trichotomy(self) -> None:
        """Closed-vocabulary pin asserting the F-05 trichotomy over runner_shared.TERMINAL_STATES (E-02).

        Every member of runner_shared.TERMINAL_STATES is swept:
          - executed: inverts both (tolerated moved, flagged unmoved)
          - retired: flagged in both shapes because expected directory is a retirement directory
          - 22 other members: derived from expected_dir_for_status ('pending') -> tolerated unmoved, flagged moved
        """
        self._write_file(
            ".aw/records/plans/pending/20260930-testset-01-ts0001-unmoved.ipd.md",
            RecordBuilder().plan(
                title="unmoved", id6="ts0001", status="approved", text_only=True
            ),
        )
        self._write_file(
            ".aw/records/plans/executed/20260930-testset-01-ts0002-moved.ipd.md",
            RecordBuilder().plan(
                title="moved", id6="ts0002", status="executed", text_only=True
            ),
        )

        swept = set()
        for st in sorted(runner_shared.TERMINAL_STATES):
            swept.add(st)
            # Anti-drift: in the style of runner_shutdown.KNOWN_ITEM_STATUSES
            self.assertIn(st, runner_shutdown.KNOWN_ITEM_STATUSES)

            exp_dir = _audit.expected_dir_for_status(st)

            if st == "executed":
                self.assertEqual(exp_dir, "executed")
                exp_unmoved_disc = True
                exp_moved_disc = False
            elif st == "retired":
                exp_unmoved_disc = True
                exp_moved_disc = True
            else:
                self.assertEqual(exp_dir, "pending")
                exp_unmoved_disc = exp_dir != "pending"  # False
                exp_moved_disc = exp_dir != "executed"  # True

            with self.subTest(status=st, shape="unmoved"):
                a_unmoved = _audit.audit_artifact(
                    self.root,
                    "ts0001",
                    "20260930-testset-01-ts0001-unmoved",
                    status=st,
                    artifact_type="plans",
                    action="execute",
                )
                self.assertEqual(a_unmoved.has_discrepancy, exp_unmoved_disc)
                self.assertEqual(a_unmoved.location_mismatch, exp_unmoved_disc)
                self.assertEqual(a_unmoved.status_mismatch, exp_unmoved_disc)
                if not exp_unmoved_disc:
                    self.assertEqual(a_unmoved.difference_class, _audit.CLASS_UNCHANGED)

            with self.subTest(status=st, shape="moved"):
                a_moved = _audit.audit_artifact(
                    self.root,
                    "ts0002",
                    "20260930-testset-01-ts0002-moved",
                    status=st,
                    artifact_type="plans",
                    action="execute",
                )
                self.assertEqual(a_moved.has_discrepancy, exp_moved_disc)
                self.assertEqual(a_moved.location_mismatch, exp_moved_disc)
                self.assertEqual(a_moved.status_mismatch, exp_moved_disc)
                if not exp_moved_disc:
                    self.assertEqual(a_moved.difference_class, _audit.CLASS_UNCHANGED)

        # Assert closed vocabulary is completely swept and equal to TERMINAL_STATES
        self.assertEqual(swept, set(runner_shared.TERMINAL_STATES))

        # F-07 pin: _RUN_SUCCESS_STATUSES is strictly {"executed"} and complete is flagged in executed/
        self.assertEqual(_audit._RUN_SUCCESS_STATUSES, frozenset({"executed"}))
        a_complete = _audit.audit_artifact(
            self.root,
            "ts0002",
            "20260930-testset-01-ts0002-moved",
            status="complete",
            artifact_type="plans",
            action="execute",
        )
        self.assertTrue(a_complete.has_discrepancy)
        self.assertTrue(a_complete.location_mismatch)
        self.assertTrue(a_complete.status_mismatch)

    def _setup_plans_lifecycle_matrix_repo(
        self,
    ) -> tuple[_audit.FinalizeEvidenceIndex, _audit.ArtifactIndex]:
        subprocess.run(
            ["git", "init"],
            cwd=self.root,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=self.root,
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test"],
            cwd=self.root,
            check=True,
        )
        subprocess.run(
            ["git", "commit", "--allow-empty", "-m", "initial"],
            cwd=self.root,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        dispositions = ("pending", "executed", "superseded", "not-executed", "reusable")
        declared_statuses = (
            "approved",
            "to-review",
            "draft",
            "reviewed",
            "executed",
            "superseded",
            "not-executed",
            "reusable",
            "complete",
        )
        for disp in dispositions:
            for ds in declared_statuses:
                stem = f"20261001-testset-01-{disp}-{ds}"
                banner = (
                    "> **RETIRED**\n\n" if disp in _audit._RETIREMENT_DIRS else None
                )
                self._write_file(
                    f".aw/records/plans/{disp}/{stem}.ipd.md",
                    RecordBuilder().plan(
                        title=stem,
                        id6="mat001",
                        when="2026-10-01",
                        set="testset",
                        order=1,
                        body=banner,
                        raw_fields={"Id": f"{disp[:3]}{ds[:3]}", "Status": ds},
                        text_only=True,
                    ),
                )
        evidence = _audit.build_finalize_evidence_index(self.root)
        artifact_index = _audit.build_index(self.root)
        return evidence, artifact_index

    def test_substantially_complete_and_complete_plans_lifecycle_symmetry(
        self,
    ) -> None:
        """Symmetry pin: substantially-complete and complete are indistinguishable (E-02).

        Sweeps the full 270-combination plans lifecycle shape matrix:
          5 dispositions x 9 declared statuses x 2 actions x 3 initial_status values.
        Asserts the full observable tuple:
          (location_mismatch, status_mismatch, has_discrepancy, difference_class, is_alarming).
        """
        evidence, artifact_index = self._setup_plans_lifecycle_matrix_repo()
        dispositions = ("pending", "executed", "superseded", "not-executed", "reusable")
        declared_statuses = (
            "approved",
            "to-review",
            "draft",
            "reviewed",
            "executed",
            "superseded",
            "not-executed",
            "reusable",
            "complete",
        )
        actions = ("execute", "review")
        initial_statuses = (None, "approved", "to-review")

        compared = 0
        differences = []
        for disp in dispositions:
            for ds in declared_statuses:
                stem = f"20261001-testset-01-{disp}-{ds}"
                id6 = f"{disp[:3]}{ds[:3]}"
                for act in actions:
                    for init_st in initial_statuses:
                        compared += 1
                        a_sc = _audit.audit_artifact(
                            self.root,
                            id6,
                            stem,
                            status="substantially-complete",
                            artifact_type="plans",
                            action=act,
                            initial_status=init_st,
                            evidence=evidence,
                            artifact_index=artifact_index,
                        )
                        a_c = _audit.audit_artifact(
                            self.root,
                            id6,
                            stem,
                            status="complete",
                            artifact_type="plans",
                            action=act,
                            initial_status=init_st,
                            evidence=evidence,
                            artifact_index=artifact_index,
                        )
                        t_sc = (
                            a_sc.location_mismatch,
                            a_sc.status_mismatch,
                            a_sc.has_discrepancy,
                            a_sc.difference_class,
                            a_sc.is_alarming,
                        )
                        t_c = (
                            a_c.location_mismatch,
                            a_c.status_mismatch,
                            a_c.has_discrepancy,
                            a_c.difference_class,
                            a_c.is_alarming,
                        )
                        if t_sc != t_c:
                            differences.append((disp, ds, act, init_st, t_sc, t_c))

        self.assertEqual(compared, 270)
        self.assertEqual(
            differences,
            [],
            f"Diverged in {len(differences)}/270 combinations; first divergence at disp={differences[0][0]} ds={differences[0][1]} act={differences[0][2]} init={differences[0][3]}: substantially-complete={differences[0][4]} != complete={differences[0][5]}"
            if differences
            else "",
        )

    def test_fail_gate_family_matches_complete_reference(self) -> None:
        """Fail-gate family members match non-success reference complete across 270 combinations (E-03).

        Derives family membership dynamically from runner_shared.TERMINAL_STATUS_ALIASES.
        Compares each member against the non-success reference complete, collecting all
        diverging members into one assertion message so the full collateral blast radius is shown.
        """
        evidence, artifact_index = self._setup_plans_lifecycle_matrix_repo()
        dispositions = ("pending", "executed", "superseded", "not-executed", "reusable")
        declared_statuses = (
            "approved",
            "to-review",
            "draft",
            "reviewed",
            "executed",
            "superseded",
            "not-executed",
            "reusable",
            "complete",
        )
        actions = ("execute", "review")
        initial_statuses = (None, "approved", "to-review")

        family = {
            k
            for k, v in runner_shared.TERMINAL_STATUS_ALIASES.items()
            if v == "fail-gate"
        } | {"fail-gate"}

        diverging_members: dict[str, int] = {}
        for member in sorted(family):
            diff_count = 0
            for disp in dispositions:
                for ds in declared_statuses:
                    stem = f"20261001-testset-01-{disp}-{ds}"
                    id6 = f"{disp[:3]}{ds[:3]}"
                    for act in actions:
                        for init_st in initial_statuses:
                            a_m = _audit.audit_artifact(
                                self.root,
                                id6,
                                stem,
                                status=member,
                                artifact_type="plans",
                                action=act,
                                initial_status=init_st,
                                evidence=evidence,
                                artifact_index=artifact_index,
                            )
                            a_c = _audit.audit_artifact(
                                self.root,
                                id6,
                                stem,
                                status="complete",
                                artifact_type="plans",
                                action=act,
                                initial_status=init_st,
                                evidence=evidence,
                                artifact_index=artifact_index,
                            )
                            t_m = (
                                a_m.location_mismatch,
                                a_m.status_mismatch,
                                a_m.has_discrepancy,
                                a_m.difference_class,
                                a_m.is_alarming,
                            )
                            t_c = (
                                a_c.location_mismatch,
                                a_c.status_mismatch,
                                a_c.has_discrepancy,
                                a_c.difference_class,
                                a_c.is_alarming,
                            )
                            if t_m != t_c:
                                diff_count += 1
            if diff_count > 0:
                diverging_members[member] = diff_count

        self.assertEqual(
            diverging_members,
            {},
            f"Fail-gate family members diverged from non-success reference 'complete': {sorted(diverging_members.keys())} (divergences per member: {diverging_members})",
        )

    def test_auto_approved_pending_plan_accepted_for_pre_terminal_and_flagged_for_executed(
        self,
    ) -> None:
        """95bof-wov89 E-04: pending auto-approved plan matches queued/interrupted/failed but mismatches executed."""
        plan_path = Path(
            RecordBuilder(self.root).plan(
                id6="aa0001",
                status="auto-approved",
                set="72qay-veg68",
                order=1,
                when="2026-11-21",
                slug="auto-approved-handoff",
            )
        )
        stem = plan_path.stem.removesuffix(".ipd")

        for run_status in ("queued", "interrupted", "failed"):
            for init_st in ("to-review", "auto-approved", None):
                for art_type in ("ipd", None):
                    with self.subTest(
                        run_status=run_status,
                        initial_status=init_st,
                        artifact_type=art_type,
                    ):
                        audit = _audit.audit_artifact(
                            self.root,
                            "aa0001",
                            stem,
                            status=run_status,
                            action="execute",
                            initial_status=init_st,
                            artifact_type=art_type,
                        )
                        self.assertFalse(audit.status_mismatch)
                        self.assertFalse(audit.has_discrepancy)
                        self.assertEqual(audit.difference_class, "unchanged")
                        self.assertEqual(audit.expected_status, "auto-approved")

        # Executed run status against a pending auto-approved plan still flags a discrepancy.
        exec_audit = _audit.audit_artifact(
            self.root,
            "aa0001",
            stem,
            status="executed",
            action="execute",
            initial_status="to-review",
            artifact_type="ipd",
        )
        self.assertTrue(exec_audit.has_discrepancy)
        self.assertTrue(exec_audit.location_mismatch)
        self.assertTrue(exec_audit.status_mismatch)
