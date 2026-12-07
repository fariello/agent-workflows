"""Behavioral tests for spec 50wuq-buw14 lane submission collection, idempotency, receipts, and copy preservation.

Covers specification `50wuq-buw14` acceptance criteria:
  - A3 (R2.1): closed-loop reconciliation before vs after `collect_lane_submissions` against
    current `runner_shared.reconcile_disposition` semantics (`("fail-verify", None)` fallback
    before collection; `("fail-gate", outcome)` with populated `outcome["disposition"]` after
    collection for both self-claimed `"executed"` on a pending plan and `"blocked"`), plus
    empty-submission and non-isolated (`lane_root=None`) handling.
  - A18 (R2.2): collection copies rather than moves lane submissions, preserving byte-identical
    lane sources and never overwriting the driver-owned `<run_dir>/execution-report.md`.
  - A4 (R2.3): repeated collection of the same attempt is idempotent in the run-wide decisions
    register, keeping the target attempt's delimited block once (both identical and revised) while
    preserving sibling lanes' blocks and pre-existing header text.
  - A5b (R2.5): `read_collection_receipt` distinguishes all four receipt states (`None`,
    `complete`, repeated `collection_runs == 2`, and `in-progress` on mid-collection crash),
    records source SHA-256 digests and absent reasons, records deterministic destination failures
    without root-only skips, and keys receipts per attempt without overwriting prior history.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import lane_containment, runner_shared
from tests.record_builder import RecordBuilder


def _make_repo_and_plan(
    root: Path,
    *,
    plan_id: str = "abc123",
    position: int = 1,
    set_name: str = "demo",
    slug: str = "sample-plan",
) -> tuple[Path, Path, Path, dict[str, Any], str]:
    """Create a temporary repo with a pending plan, a lane dir, a run dir, and queue item."""
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    plan_path = Path(
        RecordBuilder(repo).plan(
            id6=plan_id,
            title=f"Plan {plan_id}",
            slug=slug,
            when="2026-12-07",
            plan_role="child",
            set=set_name,
            order=position,
            status="approved",
            disposition="pending",
            scope_paths="tests/test_demo.py",
            item_dependencies="none",
            priority="medium",
            work_kind="chore",
            author="tester",
            readiness="go-pending-approval",
            approval="2026-12-07, human: approved",
        )
    )
    rel_plan = plan_path.relative_to(repo).as_posix()
    lane = root / f"lane-{plan_id}"
    lane_plan = lane / rel_plan
    lane_plan.parent.mkdir(parents=True, exist_ok=True)
    lane_plan.write_bytes(plan_path.read_bytes())

    run_id = "run-20261207T120000Z-222222"
    run_dir = repo / ".aw" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    item: dict[str, Any] = {
        "position": position,
        "id6": plan_id,
        "setid": set_name,
        "action": "execute",
        "configured_file": rel_plan,
        "attempts": [{"number": 1}],
    }
    return repo, lane, run_dir, item, run_id


def _write_lane_outcome(
    *,
    lane: Path,
    run_id: str,
    run_dir: Path,
    item: dict[str, Any],
    plan_path: Path,
    disposition: str,
) -> Path:
    paths = lane_containment.project_worker_paths(
        item=item,
        run_id=run_id,
        run_dir=run_dir,
        plan_path=plan_path,
        lane_root=lane,
    )
    lane_containment.prepare_lane_submission_dir(paths)
    assert paths.lane_outcome is not None
    payload = {
        "schema_version": 1,
        "run_id": run_id,
        "position": item["position"],
        "id6": item["id6"],
        "setid": item["setid"],
        "disposition": disposition,
        "summary": f"worker reported {disposition}",
        "pushed": False,
    }
    paths.lane_outcome.write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    return paths.lane_outcome


class ClosedLoopReconciliationTests(unittest.TestCase):
    """A3 (R2.1) closed-loop collection and disposition reconciliation tests."""

    def test_a3_reconcile_disposition_before_vs_after_collection_for_executed_and_blocked(
        self,
    ) -> None:
        """Non-tabular contrast test comparing before-collection fallback against after-collection outcomes."""
        for declared_disposition in ("executed", "blocked"):
            with tempfile.TemporaryDirectory() as tmp:
                repo, lane, run_dir, item, run_id = _make_repo_and_plan(Path(tmp))
                lane_plan = lane / item["configured_file"]
                _write_lane_outcome(
                    lane=lane,
                    run_id=run_id,
                    run_dir=run_dir,
                    item=item,
                    plan_path=lane_plan,
                    disposition=declared_disposition,
                )

                # Before collection, the driver-side outcome path is empty -> empty-outcome fallback.
                before_disp, before_outcome = runner_shared.reconcile_disposition(
                    repo, item, run_dir, exit_code=0
                )
                self.assertEqual(
                    (before_disp, before_outcome),
                    ("fail-verify", None),
                    f"Expected empty-outcome fallback before collection for {declared_disposition}",
                )

                receipt = lane_containment.collect_lane_submissions(
                    run_dir=run_dir,
                    item=item,
                    run_id=run_id,
                    lane_root=lane,
                    plan_path=lane_plan,
                )
                self.assertIsNotNone(receipt)

                expected_dest = (
                    run_dir / "outcomes" / f"{lane_containment.item_slug(item)}.json"
                )
                self.assertTrue(expected_dest.is_file())

                # After collection, reconcile_disposition reads the collected worker outcome.
                after_disp, after_outcome = runner_shared.reconcile_disposition(
                    repo, item, run_dir, exit_code=0
                )
                self.assertEqual(after_disp, "fail-gate")
                self.assertIsNotNone(after_outcome)
                assert after_outcome is not None
                self.assertEqual(after_outcome["disposition"], declared_disposition)

    def test_a3_isolated_turn_with_no_submissions_reconciles_to_fallback_without_raising(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, lane, run_dir, item, run_id = _make_repo_and_plan(Path(tmp))
            lane_plan = lane / item["configured_file"]

            receipt = lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=item,
                run_id=run_id,
                lane_root=lane,
                plan_path=lane_plan,
            )
            self.assertIsNotNone(receipt)
            assert receipt is not None
            self.assertEqual(receipt["status"], "complete")
            self.assertEqual(receipt["collected"], [])
            self.assertEqual(receipt["failed"], [])

            disp, outcome = runner_shared.reconcile_disposition(
                repo, item, run_dir, exit_code=0
            )
            self.assertEqual((disp, outcome), ("fail-verify", None))

    def test_a3_non_isolated_collection_returns_none_and_writes_no_receipt(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, lane, run_dir, item, run_id = _make_repo_and_plan(Path(tmp))
            lane_plan = lane / item["configured_file"]

            receipt = lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=item,
                run_id=run_id,
                lane_root=None,
                plan_path=lane_plan,
            )
            self.assertIsNone(receipt)
            self.assertIsNone(
                lane_containment.read_collection_receipt(run_dir, item, 1)
            )
            self.assertFalse(
                lane_containment.collection_receipt_path(run_dir, item, 1).exists()
            )


class CopyNotMovePreservationTests(unittest.TestCase):
    """A18 (R2.2) copy-not-move preservation and driver-report protection tests."""

    def test_a18_collection_copies_without_moving_and_never_overwrites_driver_report(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, lane, run_dir, item, run_id = _make_repo_and_plan(Path(tmp))
            lane_plan = lane / item["configured_file"]
            paths = lane_containment.project_worker_paths(
                item=item,
                run_id=run_id,
                run_dir=run_dir,
                plan_path=lane_plan,
                lane_root=lane,
            )
            lane_containment.prepare_lane_submission_dir(paths)
            assert paths.lane_outcome is not None
            assert paths.lane_report is not None
            assert paths.lane_decisions is not None

            outcome_bytes = b'{"disposition": "blocked", "pushed": false}\n'
            report_bytes = b"# Worker Turn Report\nFinished step 1.\n"
            decisions_bytes = b"- D-01: Chose deterministic fixture.\n"
            paths.lane_outcome.write_bytes(outcome_bytes)
            paths.lane_report.write_bytes(report_bytes)
            paths.lane_decisions.write_bytes(decisions_bytes)

            driver_report = run_dir / "execution-report.md"
            driver_report_bytes = b"# Driver Run Report\nAuthoritative run summary.\n"
            driver_report.write_bytes(driver_report_bytes)

            receipt = lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=item,
                run_id=run_id,
                lane_root=lane,
                plan_path=lane_plan,
            )
            self.assertIsNotNone(receipt)

            # Lane source files survive byte-identically (copy, never move).
            self.assertEqual(paths.lane_outcome.read_bytes(), outcome_bytes)
            self.assertEqual(paths.lane_report.read_bytes(), report_bytes)
            self.assertEqual(paths.lane_decisions.read_bytes(), decisions_bytes)

            # Driver-side destinations receive the copied bytes.
            slug = lane_containment.item_slug(item)
            self.assertEqual(
                (run_dir / "outcomes" / f"{slug}.json").read_bytes(),
                outcome_bytes,
            )
            worker_report_dest = (
                run_dir / "lane-reports" / f"{slug}-attempt-1-execution-report.md"
            )
            self.assertTrue(worker_report_dest.is_file())
            self.assertEqual(worker_report_dest.read_bytes(), report_bytes)
            self.assertIn(
                decisions_bytes.decode("utf-8").strip(),
                (run_dir / "decisions-and-questions.md").read_text(encoding="utf-8"),
            )

            # Driver-owned run-wide execution-report.md is untouched.
            self.assertEqual(driver_report.read_bytes(), driver_report_bytes)


class IdempotentDecisionsCollectionTests(unittest.TestCase):
    """A4 (R2.3) idempotent decisions register merging with sibling lane preservation."""

    def _seed_decisions(
        self,
        *,
        lane: Path,
        run_id: str,
        run_dir: Path,
        item: dict[str, Any],
        plan_path: Path,
        text: str,
    ) -> Path:
        paths = lane_containment.project_worker_paths(
            item=item,
            run_id=run_id,
            run_dir=run_dir,
            plan_path=plan_path,
            lane_root=lane,
        )
        lane_containment.prepare_lane_submission_dir(paths)
        assert paths.lane_decisions is not None
        paths.lane_decisions.write_text(text, encoding="utf-8")
        return paths.lane_decisions

    def test_a4_double_collection_is_byte_identical_and_preserves_sibling_and_header(
        self,
    ) -> None:
        """Non-tabular idempotence-pair test verifying identical re-collection and sibling preservation."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, target_lane, run_dir, target_item, run_id = _make_repo_and_plan(
                root, plan_id="tgt111", position=1, slug="target-plan"
            )
            sibling_plan = Path(
                RecordBuilder(repo).plan(
                    id6="sib222",
                    title="Sibling plan",
                    slug="sibling-plan",
                    when="2026-12-07",
                    plan_role="child",
                    set="demo",
                    order=2,
                    status="approved",
                    disposition="pending",
                    scope_paths="tests/test_sib.py",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="chore",
                    author="tester",
                    readiness="go-pending-approval",
                    approval="2026-12-07, human: approved",
                )
            )
            sibling_rel = sibling_plan.relative_to(repo).as_posix()
            sibling_lane = root / "lane-sib222"
            sibling_lane_plan = sibling_lane / sibling_rel
            sibling_lane_plan.parent.mkdir(parents=True, exist_ok=True)
            sibling_lane_plan.write_bytes(sibling_plan.read_bytes())
            sibling_item: dict[str, Any] = {
                "position": 2,
                "id6": "sib222",
                "setid": "demo",
                "action": "execute",
                "configured_file": sibling_rel,
                "attempts": [{"number": 1}],
            }

            register = run_dir / "decisions-and-questions.md"
            header = "# Run Decisions and Questions Register\n\nShared header line.\n"
            register.write_text(header, encoding="utf-8")

            self._seed_decisions(
                lane=sibling_lane,
                run_id=run_id,
                run_dir=run_dir,
                item=sibling_item,
                plan_path=sibling_lane_plan,
                text="- D-SIB-01: Sibling lane decision.",
            )
            lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=sibling_item,
                run_id=run_id,
                lane_root=sibling_lane,
                plan_path=sibling_lane_plan,
            )

            target_lane_plan = target_lane / target_item["configured_file"]
            self._seed_decisions(
                lane=target_lane,
                run_id=run_id,
                run_dir=run_dir,
                item=target_item,
                plan_path=target_lane_plan,
                text="- D-TGT-01: Target lane initial decision.",
            )
            lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=target_item,
                run_id=run_id,
                lane_root=target_lane,
                plan_path=target_lane_plan,
            )
            first_bytes = register.read_bytes()

            # Second identical collection must leave decisions-and-questions.md byte-identical.
            lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=target_item,
                run_id=run_id,
                lane_root=target_lane,
                plan_path=target_lane_plan,
            )
            second_bytes = register.read_bytes()
            self.assertEqual(second_bytes, first_bytes)

            text = second_bytes.decode("utf-8")
            target_marker = "<!-- aw:lane-decisions 01-tgt111-attempt-1 -->"
            sibling_marker = "<!-- aw:lane-decisions 02-sib222-attempt-1 -->"
            self.assertEqual(text.count(target_marker), 1)
            self.assertEqual(text.count(sibling_marker), 1)
            self.assertIn("Shared header line.", text)
            self.assertIn("- D-SIB-01: Sibling lane decision.", text)
            self.assertIn("- D-TGT-01: Target lane initial decision.", text)

    def test_a4_revised_contribution_replaces_target_block_once_and_keeps_sibling(
        self,
    ) -> None:
        """Non-tabular idempotence-pair test verifying revised re-collection replaces in place."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo, target_lane, run_dir, target_item, run_id = _make_repo_and_plan(
                root, plan_id="tgt111", position=1, slug="target-plan"
            )
            sibling_plan = Path(
                RecordBuilder(repo).plan(
                    id6="sib222",
                    title="Sibling plan",
                    slug="sibling-plan",
                    when="2026-12-07",
                    plan_role="child",
                    set="demo",
                    order=2,
                    status="approved",
                    disposition="pending",
                    scope_paths="tests/test_sib.py",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="chore",
                    author="tester",
                    readiness="go-pending-approval",
                    approval="2026-12-07, human: approved",
                )
            )
            sibling_rel = sibling_plan.relative_to(repo).as_posix()
            sibling_lane = root / "lane-sib222"
            sibling_lane_plan = sibling_lane / sibling_rel
            sibling_lane_plan.parent.mkdir(parents=True, exist_ok=True)
            sibling_lane_plan.write_bytes(sibling_plan.read_bytes())
            sibling_item: dict[str, Any] = {
                "position": 2,
                "id6": "sib222",
                "setid": "demo",
                "action": "execute",
                "configured_file": sibling_rel,
                "attempts": [{"number": 1}],
            }

            register = run_dir / "decisions-and-questions.md"
            register.write_text("# Register Header\n", encoding="utf-8")

            self._seed_decisions(
                lane=sibling_lane,
                run_id=run_id,
                run_dir=run_dir,
                item=sibling_item,
                plan_path=sibling_lane_plan,
                text="- D-SIB-01: Sibling survives revision.",
            )
            lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=sibling_item,
                run_id=run_id,
                lane_root=sibling_lane,
                plan_path=sibling_lane_plan,
            )

            target_lane_plan = target_lane / target_item["configured_file"]
            decisions_path = self._seed_decisions(
                lane=target_lane,
                run_id=run_id,
                run_dir=run_dir,
                item=target_item,
                plan_path=target_lane_plan,
                text="- D-TGT-01: Version one.",
            )
            lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=target_item,
                run_id=run_id,
                lane_root=target_lane,
                plan_path=target_lane_plan,
            )

            # Revise the target contribution and collect the same attempt again.
            decisions_path.write_text(
                "- D-TGT-01: Version two revised.", encoding="utf-8"
            )
            lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=target_item,
                run_id=run_id,
                lane_root=target_lane,
                plan_path=target_lane_plan,
            )

            text = register.read_text(encoding="utf-8")
            target_marker = "<!-- aw:lane-decisions 01-tgt111-attempt-1 -->"
            sibling_marker = "<!-- aw:lane-decisions 02-sib222-attempt-1 -->"
            self.assertEqual(text.count(target_marker), 1)
            self.assertEqual(text.count(sibling_marker), 1)
            self.assertNotIn("Version one.", text)
            self.assertIn("- D-TGT-01: Version two revised.", text)
            self.assertIn("- D-SIB-01: Sibling survives revision.", text)
            self.assertIn("# Register Header", text)


class CollectionReceiptTests(unittest.TestCase):
    """A5b (R2.5) four receipt states, recorded failure, and attempt-keyed receipts."""

    def test_a5b_four_receipt_states_are_distinguishable_from_receipt_alone(
        self,
    ) -> None:
        """Non-tabular lifecycle-state test distinguishing uncollected, complete, repeated, and in-progress."""
        with tempfile.TemporaryDirectory() as tmp:
            _, lane, run_dir, item, run_id = _make_repo_and_plan(Path(tmp))
            lane_plan = lane / item["configured_file"]

            # State 1: uncollected -> None
            self.assertIsNone(
                lane_containment.read_collection_receipt(run_dir, item, 1)
            )

            # Write only the outcome file so report and decisions exercise the "absent" state.
            lane_outcome = _write_lane_outcome(
                lane=lane,
                run_id=run_id,
                run_dir=run_dir,
                item=item,
                plan_path=lane_plan,
                disposition="blocked",
            )
            expected_sha = hashlib.sha256(lane_outcome.read_bytes()).hexdigest()

            # State 2: collected once -> complete, collection_runs == 1
            lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=item,
                run_id=run_id,
                lane_root=lane,
                plan_path=lane_plan,
            )
            receipt1 = lane_containment.read_collection_receipt(run_dir, item, 1)
            self.assertIsNotNone(receipt1)
            assert receipt1 is not None
            self.assertEqual(receipt1["status"], "complete")
            self.assertEqual(receipt1["collection_runs"], 1)
            by_name = {entry["name"]: entry for entry in receipt1["submissions"]}
            self.assertEqual(set(by_name.keys()), {"outcome", "report", "decisions"})

            outcome_entry = by_name["outcome"]
            self.assertEqual(outcome_entry["result"], "collected")
            self.assertEqual(len(outcome_entry["source_sha256"]), 64)
            self.assertEqual(outcome_entry["source_sha256"], expected_sha)
            expected_dest = str(
                run_dir / "outcomes" / f"{lane_containment.item_slug(item)}.json"
            )
            self.assertEqual(outcome_entry["destination"], expected_dest)

            for absent_name in ("report", "decisions"):
                self.assertEqual(by_name[absent_name]["result"], "absent")
                self.assertTrue(by_name[absent_name]["reason"])

            # State 3: repeated collection -> collection_runs == 2, no duplicate entries
            lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=item,
                run_id=run_id,
                lane_root=lane,
                plan_path=lane_plan,
            )
            receipt2 = lane_containment.read_collection_receipt(run_dir, item, 1)
            self.assertIsNotNone(receipt2)
            assert receipt2 is not None
            self.assertEqual(receipt2["status"], "complete")
            self.assertEqual(receipt2["collection_runs"], 2)
            self.assertEqual(len(receipt2["submissions"]), 3)
            self.assertEqual(
                [entry["name"] for entry in receipt2["submissions"]],
                ["outcome", "report", "decisions"],
            )

            # State 4: interrupted mid-collection via non-OSError crash -> in-progress on disk
            with mock.patch.object(
                lane_containment,
                "_copy_file",
                side_effect=RuntimeError("simulated mid-collection interruption"),
            ):
                with self.assertRaises(RuntimeError):
                    lane_containment.collect_lane_submissions(
                        run_dir=run_dir,
                        item=item,
                        run_id=run_id,
                        lane_root=lane,
                        plan_path=lane_plan,
                    )

            interrupted = lane_containment.read_collection_receipt(run_dir, item, 1)
            self.assertIsNotNone(interrupted)
            assert interrupted is not None
            self.assertEqual(interrupted["status"], "in-progress")
            self.assertEqual(interrupted["collection_runs"], 3)

    def test_a5b_failed_collection_is_recorded_deterministically_without_skips(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, lane, run_dir, item, run_id = _make_repo_and_plan(Path(tmp))
            lane_plan = lane / item["configured_file"]
            _write_lane_outcome(
                lane=lane,
                run_id=run_id,
                run_dir=run_dir,
                item=item,
                plan_path=lane_plan,
                disposition="blocked",
            )

            # Provoke a real OSError (IsADirectoryError) even under root by placing a directory
            # at the exact destination outcome file path.
            dest_collision = (
                run_dir / "outcomes" / f"{lane_containment.item_slug(item)}.json"
            )
            dest_collision.mkdir(parents=True, exist_ok=True)

            receipt = lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=item,
                run_id=run_id,
                lane_root=lane,
                plan_path=lane_plan,
            )
            self.assertIsNotNone(receipt)
            assert receipt is not None
            self.assertEqual(receipt["status"], "complete")
            self.assertEqual(receipt["failed"], ["outcome"])

            on_disk = lane_containment.read_collection_receipt(run_dir, item, 1)
            self.assertIsNotNone(on_disk)
            assert on_disk is not None
            outcome_entry = next(
                e for e in on_disk["submissions"] if e["name"] == "outcome"
            )
            self.assertEqual(outcome_entry["result"], "failed")
            self.assertTrue(outcome_entry["reason"])
            self.assertEqual(on_disk["failed"], ["outcome"])

    def test_a5b_attempt_keyed_receipts_preserve_prior_attempt_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, lane, run_dir, item, run_id = _make_repo_and_plan(Path(tmp))
            lane_plan = lane / item["configured_file"]

            # Attempt 1
            outcome1 = _write_lane_outcome(
                lane=lane,
                run_id=run_id,
                run_dir=run_dir,
                item=item,
                plan_path=lane_plan,
                disposition="blocked",
            )
            sha1 = hashlib.sha256(outcome1.read_bytes()).hexdigest()
            lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=item,
                run_id=run_id,
                lane_root=lane,
                plan_path=lane_plan,
                attempt=1,
            )

            # Attempt 2 with different payload
            item["attempts"].append({"number": 2})
            outcome2 = _write_lane_outcome(
                lane=lane,
                run_id=run_id,
                run_dir=run_dir,
                item=item,
                plan_path=lane_plan,
                disposition="executed",
            )
            sha2 = hashlib.sha256(outcome2.read_bytes()).hexdigest()
            self.assertNotEqual(sha1, sha2)
            lane_containment.collect_lane_submissions(
                run_dir=run_dir,
                item=item,
                run_id=run_id,
                lane_root=lane,
                plan_path=lane_plan,
                attempt=2,
            )

            p1 = lane_containment.collection_receipt_path(run_dir, item, 1)
            p2 = lane_containment.collection_receipt_path(run_dir, item, 2)
            self.assertNotEqual(p1, p2)
            self.assertTrue(p1.is_file())
            self.assertTrue(p2.is_file())

            r1 = lane_containment.read_collection_receipt(run_dir, item, 1)
            r2 = lane_containment.read_collection_receipt(run_dir, item, 2)
            self.assertIsNotNone(r1)
            self.assertIsNotNone(r2)
            assert r1 is not None and r2 is not None
            self.assertEqual(r1["attempt"], 1)
            self.assertEqual(r2["attempt"], 2)
            e1 = next(e for e in r1["submissions"] if e["name"] == "outcome")
            e2 = next(e for e in r2["submissions"] if e["name"] == "outcome")
            self.assertEqual(e1["source_sha256"], sha1)
            self.assertEqual(e2["source_sha256"], sha2)


if __name__ == "__main__":
    unittest.main()
