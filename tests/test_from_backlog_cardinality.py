"""Tests for From-Backlog single-valued cardinality enforcement (IPD 88raj-fiy50 E-06).

Covers:
  (1) Cross-reader parity matrix over real inputs:
      '47ruj-zec73, 10der-fur58', '47ruj-zec73,10der-fur58', sentinels ('-', 'none', 'unresolved', '"-"', 'NONE'),
      and a valid id6 ('47ruj-zec73'). Asserts check_engine._from_backlog_value,
      runner_shared._read_from_backlog, production_checks._read_from_backlog, and
      check_engine.build_graduation_reverse_index all agree.
  (2) Multi-bullet preservation: an artifact with two valid-id6 From-Backlog bullets
      remains indexed under both keys in build_graduation_reverse_index.
  (3) Operator surface: check_engine.graduation_cluster attributes no artifact to the junk token.
  (4) Writer idempotency: the From-Backlog write through artifact_meta, applied twice on text already carrying
      a multi-token value leaves 1 line with clean metadata parse; clearing with '-' removes it.
  (5) Malformed rule reachability: releases.check_from_backlog reports check.from-backlog-malformed
      on spaced and no-space multi-token values and does not report -dangling for them;
      reports -dangling only for well-formed non-existent id6; corpus independence when no
      backlog items exist.
  (6) Regression reproduction of F-1: fixture plan carrying two source ids does not pass
      silently clean; carrier index does not link it and check_from_backlog flags it.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agent_workflows import (
    artifact_meta,
    check_engine,
    production_checks,
    releases,
    runner_shared,
)
from tests.record_builder import RecordBuilder, assert_field, assert_no_field


def _set_from_backlog_log(repo: Path, id6: str, value: str) -> None:
    """Apply a From-Backlog set (or, for '-', an unset) on a log-backed plan."""
    event = (
        {"op": "unset", "fields": ["from_backlog"]}
        if value == "-"
        else {"op": "set", "fields": {"from_backlog": value}}
    )
    artifact_meta.append(
        id6,
        [event],
        actor={"tool": "aw set"},
        project_context=artifact_meta.legacy_context(repo),
    )


def _create_minimal_repo(root: Path) -> Path:
    """Create a minimal conformant repository structure."""
    for p in (
        root / ".aw" / "records" / "releases",
        root / ".aw" / "records" / "backlog" / "open",
        root / ".aw" / "records" / "backlog" / "done",
        root / ".aw" / "records" / "backlog" / "graduated",
        root / ".aw" / "records" / "plans" / "pending",
        root / ".aw" / "records" / "plans" / "executed",
        root / ".aw" / "records" / "specs" / "approved",
    ):
        p.mkdir(parents=True, exist_ok=True)
    return root


class TestFromBacklogCardinality(unittest.TestCase):
    """Behavioral parity and cardinality tests for From-Backlog readers and checkers."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = _create_minimal_repo(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_cross_reader_parity_matrix(self) -> None:
        """Matrix over spaced multi-token, no-space multi-token, sentinels, and valid id6.

        All readers must agree on whether a usable link exists, and build_graduation_reverse_index
        must never index a junk token key.
        """
        cases = [
            ("47ruj-zec73, 10der-fur58", False, None),
            ("47ruj-zec73,10der-fur58", False, None),
            ("-", False, None),
            ("none", False, None),
            ("unresolved", False, None),
            ('"-"', False, None),
            ("NONE", False, None),
            ("47ruj-zec73", True, "47ruj-zec73"),
        ]

        for val, is_usable, expected_id in cases:
            with self.subTest(val=val):
                # Rule 3: explicit legacy bullet input for the three pure-text legacy readers
                legacy_text = (
                    "# IPD: Test\n\n"
                    "- Id: tstpln\n"
                    "- Status: to-review\n"
                    f"- From-Backlog: {val}\n"
                    "- Set: tstset\n"
                    "- Scope-Paths: foo.py\n\n"
                    "## Goal\n"
                )
                # Materialize log-format plan for build_graduation_reverse_index
                plan_file = RecordBuilder(self.root).plan(
                    title="Test",
                    id6="tstpln",
                    status="to-review",
                    disposition="pending",
                    when="2026-09-01",
                    set="tstset",
                    order=1,
                    slug="test",
                    scope_paths="foo.py",
                    body="## Goal",
                    raw_fields={"From-Backlog": val},
                )

                # Reader 1: check_engine._from_backlog_value
                ce_val = check_engine._from_backlog_value(legacy_text)
                self.assertEqual(
                    ce_val,
                    expected_id,
                    f"check_engine._from_backlog_value({val!r}) expected {expected_id!r}, got {ce_val!r}",
                )

                # Reader 2: runner_shared._read_from_backlog
                rs_val = runner_shared._read_from_backlog(legacy_text)
                self.assertEqual(
                    rs_val,
                    expected_id,
                    f"runner_shared._read_from_backlog({val!r}) expected {expected_id!r}, got {rs_val!r}",
                )

                # Reader 3: production_checks._read_from_backlog
                pc_val = production_checks._read_from_backlog(legacy_text)
                self.assertEqual(
                    pc_val,
                    expected_id,
                    f"production_checks._read_from_backlog({val!r}) expected {expected_id!r}, got {pc_val!r}",
                )

                # Reader 4: check_engine.build_graduation_reverse_index
                r_idx = check_engine.build_graduation_reverse_index(self.root)
                if is_usable:
                    self.assertIn(
                        ("backlog", expected_id),
                        r_idx,
                        f"build_graduation_reverse_index missing ('backlog', {expected_id!r})",
                    )
                else:
                    self.assertNotIn(
                        ("backlog", val),
                        r_idx,
                        f"build_graduation_reverse_index indexed junk key ('backlog', {val!r})",
                    )
                    # Specifically ensure comma tokens are not keys
                    self.assertNotIn(("backlog", "47ruj-zec73,10der-fur58"), r_idx)
                    self.assertNotIn(("backlog", "47ruj-zec73, 10der-fur58"), r_idx)

                # Clean up plan file and meta log for next iteration
                plan_file.unlink()
                meta_file = self.root / ".aw" / "records" / "meta" / "tstpln.jsonl"
                if meta_file.exists():
                    meta_file.unlink()

    def test_multi_entry_lineage_preservation(self) -> None:
        """Multi-entry from_backlog and from_spec lists project all four lineage rows and index under all four keys."""
        plan_id = "mltlin"
        RecordBuilder(self.root).plan(
            title="Multi Entry Lineage",
            id6=plan_id,
            status="to-review",
            disposition="pending",
            when="2026-09-01",
            set="mltset",
            order=1,
            slug="multi-lineage",
            scope_paths="foo.py",
            body="## Goal",
        )
        ctx = artifact_meta.legacy_context(self.root)
        artifact_meta.append(
            plan_id,
            [
                {
                    "op": "set",
                    "fields": {
                        "from_backlog": ["47ruj-zec73", "10der-fur58"],
                        "from_spec": ["10pev-diw99", "45xew-rij49"],
                    },
                }
            ],
            actor={"tool": "test"},
            project_context=ctx,
        )

        expected_lineage = [
            {
                "child_id6": plan_id,
                "relation": "from_backlog",
                "parent_raw": "10der-fur58",
                "parent_id6": "10der-fur58",
            },
            {
                "child_id6": plan_id,
                "relation": "from_backlog",
                "parent_raw": "47ruj-zec73",
                "parent_id6": "47ruj-zec73",
            },
            {
                "child_id6": plan_id,
                "relation": "from_spec",
                "parent_raw": "10pev-diw99",
                "parent_id6": "10pev-diw99",
            },
            {
                "child_id6": plan_id,
                "relation": "from_spec",
                "parent_raw": "45xew-rij49",
                "parent_id6": "45xew-rij49",
            },
        ]

        # SQLite lineage table via query_lineage
        q_rows = [
            {
                "child_id6": r["child_id6"],
                "relation": r["relation"],
                "parent_raw": r["parent_raw"],
                "parent_id6": r["parent_id6"],
            }
            for r in artifact_meta.query_lineage(project_context=ctx)
            if r["child_id6"] == plan_id
        ]
        self.assertEqual(q_rows, expected_lineage)

        # artifact_meta.read(id6).lineage exposes all four rows
        st = artifact_meta.read(plan_id, project_context=ctx)
        self.assertEqual(st.lineage, expected_lineage)

        # artifact_meta.query(from_backlog_ids=...) matches both backlog IDs
        for b_id in ("47ruj-zec73", "10der-fur58"):
            res = artifact_meta.query(from_backlog_ids=[b_id], project_context=ctx)
            self.assertEqual([r.id6 for r in res], [plan_id])

        # check_engine.build_graduation_reverse_index indexes the plan under all four keys
        r_idx = check_engine.build_graduation_reverse_index(self.root)
        for key in (
            ("backlog", "47ruj-zec73"),
            ("backlog", "10der-fur58"),
            ("spec", "10pev-diw99"),
            ("spec", "45xew-rij49"),
        ):
            self.assertIn(key, r_idx)
            self.assertEqual([a.id6 for a in r_idx[key]], [plan_id])

    def test_operator_surface_graduation_cluster(self) -> None:
        """graduation_cluster attributes no artifact to a junk token on the no-space form."""
        RecordBuilder(self.root).plan(
            title="Junk Token Test",
            id6="jnktok",
            status="to-review",
            disposition="pending",
            when="2026-09-01",
            set="testset",
            order=1,
            slug="test",
            scope_paths="foo.py",
            body="## Goal",
            raw_fields={"From-Backlog": "47ruj-zec73,10der-fur58"},
        )

        cluster_junk = check_engine.graduation_cluster(
            self.root, "47ruj-zec73,10der-fur58"
        )
        self.assertEqual(
            list(cluster_junk.artifacts),
            [],
            "graduation_cluster attributed artifacts to junk token '47ruj-zec73,10der-fur58'",
        )

        cluster_src = check_engine.graduation_cluster(self.root, "47ruj-zec73")
        self.assertEqual(
            list(cluster_src.artifacts),
            [],
            "graduation_cluster attributed artifacts to '47ruj-zec73' when link was malformed",
        )

    def test_writer_idempotency_and_metadata_parse(self) -> None:
        """The artifact_meta From-Backlog write replaces multi-token values, is idempotent, and clears with '-'."""
        plan_path = RecordBuilder(self.root).plan(
            title="Writer Test",
            id6="wrtpln",
            status="to-review",
            disposition="pending",
            when="2026-09-01",
            set="testset",
            order=1,
            slug="test",
            scope_paths="foo.py",
            body="## Goal",
            raw_fields={"From-Backlog": "aaaaaa, bbbbbb"},
        )
        # First write: overwrite multi-token value with single token
        _set_from_backlog_log(self.root, "wrtpln", "cccccc")
        assert_field(plan_path, "from_backlog", "cccccc")

        # Second write: overwrite single token with another single token
        _set_from_backlog_log(self.root, "wrtpln", "dddddd")
        assert_field(plan_path, "from_backlog", "dddddd")

        # Verify clearing with '-'
        _set_from_backlog_log(self.root, "wrtpln", "-")
        assert_no_field(plan_path, "from_backlog")

    def test_malformed_rule_reachability_and_separation(self) -> None:
        """releases.check_from_backlog reports check.from-backlog-malformed for spaced and no-space

        multi-token values and check.from-backlog-dangling only for valid non-resolving id6.
        """
        # Create one valid backlog item so known corpus is non-empty
        RecordBuilder(self.root).backlog(
            id6="valid1",
            status="open",
            disposition="open",
            when="2026-09-01",
            set="bkl001",
            order=1,
            slug="test",
            priority="medium",
            work_kind="bug",
        )

        plans_spec = [
            ("spaced", "spaced", "aaaaaa, bbbbbb", "check.from-backlog-malformed"),
            ("nospace", "nospac", "aaaaaa,bbbbbb", "check.from-backlog-malformed"),
            ("dangling", "dangli", "dddddd", "check.from-backlog-dangling"),
            ("valid", "valid0", "valid1", None),
            ("sentinel", "sentin", "-", None),
        ]

        for name, plan_id, val, _expected_rule in plans_spec:
            RecordBuilder(self.root).plan(
                title=name,
                id6=plan_id,
                status="to-review",
                disposition="pending",
                when="2026-09-01",
                set="set001",
                order=1,
                slug="test",
                raw_fields={"From-Backlog": val},
            )

        findings = releases.check_from_backlog(self.root)
        rules_by_loc = {Path(f.location).name: f.rule for f in findings}

        # spaced -> malformed, not dangling
        self.assertEqual(
            rules_by_loc.get("20260901-set001-01-spaced-test.ipd.md"),
            "check.from-backlog-malformed",
        )
        # nospace -> malformed, not dangling
        self.assertEqual(
            rules_by_loc.get("20260901-set001-01-nospac-test.ipd.md"),
            "check.from-backlog-malformed",
        )
        # dangling -> dangling, not malformed
        self.assertEqual(
            rules_by_loc.get("20260901-set001-01-dangli-test.ipd.md"),
            "check.from-backlog-dangling",
        )
        # valid and sentinel -> no findings
        self.assertNotIn("20260901-set001-01-valid0-test.ipd.md", rules_by_loc)
        self.assertNotIn("20260901-set001-01-sentin-test.ipd.md", rules_by_loc)

    def test_malformed_rule_corpus_independence(self) -> None:
        """check.from-backlog-malformed fires even when the backlog corpus is completely empty."""
        RecordBuilder(self.root).plan(
            title="Malformed",
            id6="malf01",
            status="to-review",
            disposition="pending",
            when="2026-09-01",
            set="set001",
            order=1,
            slug="test",
            raw_fields={"From-Backlog": "aaaaaa, bbbbbb"},
        )

        findings = releases.check_from_backlog(self.root)
        malformed = [f for f in findings if f.rule == "check.from-backlog-malformed"]
        self.assertEqual(len(malformed), 1)
        self.assertEqual(
            Path(malformed[0].location).name, "20260901-set001-01-malf01-test.ipd.md"
        )

    def test_regression_reproduction_f1(self) -> None:
        """F-1 reproduction: plan carrying two source ids is not silently ignored.

        _from_backlog_carrier_index does not index it as a carrier, and check_from_backlog
        flags it as check.from-backlog-malformed.
        """
        # Create two source items
        item_paths: dict[str, Path] = {}
        for item_id, status in [("47ruj-zec73", "done"), ("10der-fur58", "open")]:
            item_paths[item_id] = RecordBuilder(self.root).backlog(
                id6=item_id,
                status=status,
                disposition="done" if status == "done" else "open",
                when="2026-09-01",
                set="bkl001",
                order=1,
                slug="item",
                priority="high",
                work_kind="bug",
                blocks_release="next",
            )

        RecordBuilder(self.root).plan(
            title="Two sources",
            id6="plnf01",
            status="to-review",
            disposition="pending",
            when="2026-09-17",
            set="test01",
            order=1,
            slug="test",
            blocks_release="next",
            scope_paths="foo.py",
            body="## Goal",
            raw_fields={"From-Backlog": "47ruj-zec73, 10der-fur58"},
        )

        # Carrier index does NOT map 47ruj-zec73 or 10der-fur58 to this plan
        c_idx = check_engine._from_backlog_carrier_index(self.root)
        self.assertNotIn("47ruj-zec73", c_idx)
        self.assertNotIn("10der-fur58", c_idx)

        # Evaluating close legitimacy on 10der-fur58 fails (not closed by carrier)
        item_path = item_paths["10der-fur58"]
        verdict = check_engine.evaluate_blocking_close(self.root, item_path, "done")
        self.assertFalse(verdict.legitimate)

        # But crucially: check_from_backlog does NOT remain silent
        findings = releases.check_from_backlog(self.root)
        malformed = [f for f in findings if f.rule == "check.from-backlog-malformed"]
        self.assertEqual(len(malformed), 1)
        self.assertEqual(
            Path(malformed[0].location).name, "20260917-test01-01-plnf01-test.ipd.md"
        )


if __name__ == "__main__":
    unittest.main()
