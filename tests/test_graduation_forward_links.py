"""Tests for forward graduation links in aw graduation (IPD 14meq-mok87 E-08).

Covers:
  (1) Forward-only fixture: backlog item with Graduated-To and plans with no From-Backlog.
  (2) Reverse-only fixture: plan with From-Backlog and no Graduated-To on the item.
  (3) Agreement in both directions: source with Graduated-To and plan with From-Backlog in that Set.
  (4) Disagreement visible: Graduated-To naming non-existent Set -> forward_unresolved and check findings agree.
  (5) Sweep identity: all plan setids indexed (including executed/), terminal Set resolves clean.
  (6) No source at all: affirmative zero answer ("Proceed.") preserved.
  (7) --agent evidence value: string scalar survives compaction as graduation-forward:<...>.
  (8) Spec source: spec record with Graduated-To resolves with source_kind=None and source_kind="spec".
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from agent_workflows import check_engine, cli, releases
from tests.record_builder import RecordBuilder


def _capture_cli(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(list(args))
    return rc, out.getvalue(), err.getvalue()


class GraduationForwardLinksTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".aw" / "records" / "backlog" / "graduated").mkdir(parents=True)
        (self.root / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
        (self.root / ".aw" / "records" / "plans" / "executed").mkdir(parents=True)
        (self.root / ".aw" / "records" / "specs" / "approved").mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_case_1_forward_only(self) -> None:
        """(1) FORWARD-ONLY FIXTURE: graduated backlog item with Graduated-To: fwdset and

        two plans in Set fwdset with no From-Backlog. Assert graduation_cluster reports both
        plans as forward artifacts, and human output does NOT contain 'Proceed' and DOES
        name 'fwdset'.
        """
        rb = RecordBuilder(self.root)
        rb.backlog(
            id6="fwd001",
            set="fwdonly",
            order=1,
            when="2026-09-27",
            slug="item",
            status="graduated",
            graduated_to="fwdset",
        )
        rb.plan(
            title="First",
            id6="plan01",
            set="fwdset",
            order=1,
            when="2026-09-27",
            slug="first",
            status="draft",
            disposition="pending",
        )
        rb.plan(
            title="Second",
            id6="plan02",
            set="fwdset",
            order=2,
            when="2026-09-27",
            slug="second",
            status="draft",
            disposition="pending",
        )

        cluster = check_engine.graduation_cluster(self.root, "fwd001")
        self.assertEqual(cluster.artifact_count, 0)
        self.assertEqual(cluster.forward_setids, ("fwdset",))
        self.assertEqual(cluster.forward_count, 2)
        self.assertTrue(cluster.has_any_link)
        self.assertEqual(
            [a.id6 for a in cluster.forward_artifacts], ["plan01", "plan02"]
        )

        rc, out, _ = _capture_cli("graduation", "fwd001", "--dir", str(self.root))
        self.assertEqual(rc, 0)
        self.assertNotIn("Proceed", out)
        self.assertIn("fwdset", out)
        self.assertIn("Forward links (this source's Graduated-To)", out)

    def test_case_2_reverse_only(self) -> None:
        """(2) REVERSE-ONLY: a plan with From-Backlog: <item> and no Graduated-To on the item.

        Reverse artifacts as before, forward empty, output unchanged in shape.
        """
        rb = RecordBuilder(self.root)
        rb.backlog(
            id6="rev001",
            set="revonly",
            order=1,
            when="2026-09-27",
            slug="item",
            status="graduated",
        )
        rb.plan(
            title="Rev",
            id6="plan03",
            set="revset",
            order=1,
            when="2026-09-27",
            slug="rev",
            status="draft",
            disposition="pending",
            from_backlog="rev001",
        )

        cluster = check_engine.graduation_cluster(self.root, "rev001")
        self.assertEqual(cluster.artifact_count, 1)
        self.assertEqual(cluster.setids, ("revset",))
        if hasattr(cluster, "forward_setids"):
            self.assertEqual(cluster.forward_setids, ())
            self.assertEqual(cluster.forward_artifacts, ())
            self.assertEqual(cluster.forward_count, 0)
            self.assertTrue(cluster.has_any_link)

        rc, out, _ = _capture_cli("graduation", "rev001", "--dir", str(self.root))
        self.assertEqual(rc, 0)
        self.assertIn("Existing artifacts for source rev001", out)
        self.assertNotIn("Forward links (this source's Graduated-To)", out)
        self.assertIn("revset", out)

    def test_case_3_agreement_both_directions(self) -> None:
        """(3) AGREEMENT BOTH DIRECTIONS: a source with Graduated-To: bothset and a plan in

        bothset carrying From-Backlog: <source>. The plan appears in BOTH artifacts and
        forward_artifacts, and set(cluster.setids) == set(cluster.forward_setids).
        """
        rb = RecordBuilder(self.root)
        rb.backlog(
            id6="bth001",
            set="both",
            order=1,
            when="2026-09-27",
            slug="item",
            status="graduated",
            graduated_to="bothset",
        )
        rb.plan(
            title="Both",
            id6="plan04",
            set="bothset",
            order=1,
            when="2026-09-27",
            slug="both",
            status="draft",
            disposition="pending",
            from_backlog="bth001",
        )

        cluster = check_engine.graduation_cluster(self.root, "bth001")
        self.assertEqual(len(cluster.artifacts), 1)
        self.assertEqual(len(cluster.forward_artifacts), 1)
        self.assertEqual(cluster.artifacts[0].id6, "plan04")
        self.assertEqual(cluster.forward_artifacts[0].id6, "plan04")
        self.assertEqual(set(cluster.setids), set(cluster.forward_setids))
        self.assertEqual(set(cluster.setids), {"bothset"})

    def test_case_4_disagreement_visible(self) -> None:
        """(4) DISAGREEMENT VISIBLE: Graduated-To: nosuchset -> listed in forward_unresolved

        and printed as naming no plan Set, and check_graduated_to on the same fixture reports
        check.graduated-to-dangling.
        """
        rb = RecordBuilder(self.root)
        rb.backlog(
            id6="dng001",
            set="dangle",
            order=1,
            when="2026-09-27",
            slug="item",
            status="graduated",
            graduated_to="nosuchset",
        )
        # Create at least one valid plan so the corpus is not considered empty by check_graduated_to
        rb.plan(
            title="Other",
            id6="plan05",
            set="realset",
            order=1,
            when="2026-09-27",
            slug="other",
            status="draft",
            disposition="pending",
        )

        cluster = check_engine.graduation_cluster(self.root, "dng001")
        self.assertEqual(cluster.forward_unresolved, ("nosuchset",))

        rc, out, _ = _capture_cli("graduation", "dng001", "--dir", str(self.root))
        self.assertEqual(rc, 0)
        self.assertIn("names no plan Set", out)
        self.assertIn("nosuchset", out)

        findings = releases.check_graduated_to(self.root)
        self.assertTrue(
            any(f.rule == "check.graduated-to-dangling" for f in findings),
            f"Expected check.graduated-to-dangling in {findings}",
        )

    def test_case_5_sweep_identity(self) -> None:
        """(5) SWEEP IDENTITY: set(build_plan_setid_index(tmp)) equals every setid on the fixture's

        plans, including one in executed/, and check_graduated_to does NOT flag a link to a Set
        whose only plan is executed.
        """
        rb = RecordBuilder(self.root)
        rb.plan(
            title="Live",
            id6="plan10",
            set="setone",
            order=1,
            when="2026-09-27",
            slug="live",
            status="draft",
            disposition="pending",
        )
        rb.plan(
            title="Exec",
            id6="plan11",
            status="executed",
            disposition="executed",
            set="execset",
            order=1,
            when="2026-09-27",
            slug="done",
            approval="2026-09-27, human: approved",
            readiness="go-pending-approval",
        )
        rb.backlog(
            id6="swp001",
            set="swp",
            order=1,
            when="2026-09-27",
            slug="item",
            status="graduated",
            graduated_to="execset",
        )

        index = check_engine.build_plan_setid_index(self.root)
        self.assertEqual(set(index.keys()), {"setone", "execset"})

        findings = releases.check_graduated_to(self.root)
        self.assertEqual(findings, [])

    def test_case_6_no_source_at_all(self) -> None:
        """(6) No source at all: 'nothing yet ... Proceed.' still printed (affirmative zero answer)."""
        RecordBuilder(self.root).backlog(
            id6="none01",
            set="none",
            order=1,
            when="2026-09-27",
            slug="item",
            status="graduated",
        )

        cluster = check_engine.graduation_cluster(self.root, "none01")
        if hasattr(cluster, "has_any_link"):
            self.assertFalse(cluster.has_any_link)
            self.assertEqual(cluster.forward_setids, ())
            self.assertEqual(cluster.forward_artifacts, ())
        self.assertEqual(cluster.artifact_count, 0)

        rc, out, _ = _capture_cli("graduation", "none01", "--dir", str(self.root))
        self.assertEqual(rc, 0)
        self.assertIn(
            "nothing yet: no plan or spec links to source none01. Proceed.", out
        )

    def test_case_7_agent_evidence_value(self) -> None:
        """(7) --agent output contains the graduation-forward evidence key for case (1),

        and the compacted item startswith 'graduation-forward:' AND contains the setid.
        """
        rb = RecordBuilder(self.root)
        rb.backlog(
            id6="agnt01",
            set="agnt",
            order=1,
            when="2026-09-27",
            slug="item",
            status="graduated",
            graduated_to="fwdset",
        )
        rb.plan(
            title="P",
            id6="plan20",
            set="fwdset",
            order=1,
            when="2026-09-27",
            slug="p",
            status="draft",
            disposition="pending",
        )

        rc, out, _ = _capture_cli(
            "graduation", "agnt01", "--dir", str(self.root), "--agent"
        )
        self.assertEqual(rc, 0)
        data = json.loads(out)
        evidence = data.get("evidence", [])
        forward_items = [
            e
            for e in evidence
            if e == "graduation-forward" or e.startswith("graduation-forward:")
        ]
        self.assertTrue(
            forward_items,
            f"Expected graduation-forward item in evidence: {evidence}",
        )
        # CASE (7) REQUIREMENT: assert the compacted item equals/startswith 'graduation-forward:'
        # AND contains the setid (must fail if value is a dict, which compacts to bare 'graduation-forward').
        item = forward_items[0]
        self.assertTrue(
            item.startswith("graduation-forward:"),
            f"Compacted evidence item must carry scalar string value with ':', got: {item!r}",
        )
        self.assertIn("fwdset", item)

    def test_case_8_spec_source(self) -> None:
        """(8) THE SPEC SOURCE: a spec record declaring - Id: and - Graduated-To: specset plus

        a plan in specset, asserting its forward links resolve. Driven BOTH with
        source_kind=None and with source_kind="spec".
        """
        rb = RecordBuilder(self.root)
        spec_path = rb.spec(
            title="Spec",
            id6="spec01",
            set="spec01",
            order=1,
            when="2026-09-27",
            slug="universal",
            status="approved",
            graduated_to="specset",
        )
        assert isinstance(spec_path, Path)
        rb.plan(
            title="Specplan",
            id6="plan30",
            set="specset",
            order=1,
            when="2026-09-27",
            slug="specplan",
            status="draft",
            disposition="pending",
        )

        # Drive with source_kind=None
        cluster_none = check_engine.graduation_cluster(
            self.root, "spec01", source_kind=None
        )
        self.assertEqual(cluster_none.forward_setids, ("specset",))
        self.assertEqual(cluster_none.forward_count, 1)
        self.assertEqual(cluster_none.forward_artifacts[0].id6, "plan30")

        # Drive with source_kind="spec" (exercises the spec -> specs mapping)
        cluster_spec = check_engine.graduation_cluster(
            self.root, "spec01", source_kind="spec"
        )
        self.assertEqual(cluster_spec.forward_setids, ("specset",))
        self.assertEqual(cluster_spec.forward_count, 1)
        self.assertEqual(cluster_spec.forward_artifacts[0].id6, "plan30")

    def test_parse_graduated_to_ignores_body_and_code_fence(self) -> None:
        """parse_graduated_to bounds search to metadata_region so code fence examples in plan bodies are ignored."""
        text = RecordBuilder().plan(
            title="Example Plan",
            id6="plan99",
            status="executed",
            set="realset",
            body="## Description\n\nHere is an example in a code block:\n\n```markdown\n- Graduated-To: set401\n```",
            text_only=True,
        )
        self.assertEqual(releases.parse_graduated_to(text), [])

        text_with_header = RecordBuilder().plan(
            title="Example Plan",
            id6="plan99",
            status="executed",
            set="realset",
            body="## Description\n\n```markdown\n- Graduated-To: set401\n```",
            raw_fields={"Graduated-To": "realset"},
            text_only=True,
        )
        self.assertEqual(releases.parse_graduated_to(text_with_header), ["realset"])


if __name__ == "__main__":
    unittest.main()
