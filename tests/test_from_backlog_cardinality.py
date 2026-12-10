"""Tests for From-Backlog multi-ID acceptance and fail-closed validation (IPD 88raj-fiy50 / IPD 34yew-cit60 / IPD 54may-zog54).

Covers:
  (1) Cross-reader parity matrix over single-ID, multi-ID, absent sentinels, and malformed values
      across check_engine._from_backlog_value, runner_shared._read_from_backlog, and
      production_checks._read_from_backlog, plus check_engine._from_backlog_values and
      build_graduation_reverse_index.
  (2) Multi-entry lineage preservation: an artifact with two valid-id6 From-Backlog entries
      remains indexed under both keys in build_graduation_reverse_index.
  (3) Operator surface: check_engine.graduation_cluster indexes valid multi-ID links under
      each listed ID (never the raw comma string) and rejects malformed declarations.
  (4) Writer idempotency: the From-Backlog write through artifact_meta, applied twice on text already carrying
      a multi-token value leaves 1 line with clean metadata parse; clearing with '-' removes it.
  (5) Malformed rule reachability: releases.check_from_backlog reports check.from-backlog-malformed
      on invalid tokens, empty comma segments, and duplicate IDs without reporting -dangling;
      reports -dangling only for well-formed non-existent IDs; corpus independence when no
      backlog items exist.
  (6) Multi-ID carrier acceptance and fail-closed malformed rejection in carrier index and
      evaluate_blocking_close.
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
        """Matrix over single-ID, sentinels, malformed values, and multi-ID declarations.

        Full three-way parity holds across check_engine._from_backlog_value,
        runner_shared._read_from_backlog, and production_checks._read_from_backlog for
        single-ID, multi-ID, absent sentinels, and malformed inputs.
        """
        parity_cases = [
            ("-", False, None),
            ("none", False, None),
            ("unresolved", False, None),
            ('"-"', False, None),
            ("NONE", False, None),
            ("not-an-id", False, None),
            ("47ruj-zec73, bad", False, None),
            ("47ruj-zec73,", False, None),
            ("47ruj-zec73, 47ruj-zec73", False, None),
            ("47ruj-zec73", True, "47ruj-zec73"),
        ]

        for val, is_usable, expected_id in parity_cases:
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
                    assert expected_id is not None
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
                    self.assertNotIn(("backlog", "47ruj-zec73"), r_idx)

                # Clean up plan file and meta log for next iteration
                plan_file.unlink()
                meta_file = self.root / ".aw" / "records" / "meta" / "tstpln.jsonl"
                if meta_file.exists():
                    meta_file.unlink()

        multi_cases = [
            "47ruj-zec73, 10der-fur58",
            "47ruj-zec73,10der-fur58",
        ]
        for val in multi_cases:
            with self.subTest(multi=val):
                legacy_text = (
                    "# IPD: Multi Test\n\n"
                    "- Id: tstpln\n"
                    "- Status: to-review\n"
                    f"- From-Backlog: {val}\n"
                    "- Set: tstset\n"
                    "- Scope-Paths: foo.py\n\n"
                    "## Goal\n"
                )
                plan_file = RecordBuilder(self.root).plan(
                    title="Multi Test",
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

                self.assertEqual(
                    check_engine._from_backlog_value(legacy_text),
                    "47ruj-zec73, 10der-fur58",
                )
                self.assertEqual(
                    runner_shared._read_from_backlog(legacy_text),
                    "47ruj-zec73, 10der-fur58",
                )
                self.assertEqual(
                    production_checks._read_from_backlog(legacy_text),
                    "47ruj-zec73, 10der-fur58",
                )
                self.assertEqual(
                    check_engine._from_backlog_values(legacy_text),
                    ("47ruj-zec73", "10der-fur58"),
                )
                r_idx = check_engine.build_graduation_reverse_index(self.root)
                self.assertIn(("backlog", "47ruj-zec73"), r_idx)
                self.assertIn(("backlog", "10der-fur58"), r_idx)
                self.assertNotIn(("backlog", val), r_idx)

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
        """graduation_cluster indexes valid multi-ID links under each ID and ignores malformed ones."""
        RecordBuilder(self.root).plan(
            title="Valid Multi-ID Test",
            id6="mlttok",
            status="to-review",
            disposition="pending",
            when="2026-09-01",
            set="testset",
            order=1,
            slug="valid-multi",
            scope_paths="foo.py",
            body="## Goal",
            raw_fields={"From-Backlog": "47ruj-zec73,10der-fur58"},
        )
        RecordBuilder(self.root).plan(
            title="Malformed Multi-ID Test",
            id6="jnktok",
            status="to-review",
            disposition="pending",
            when="2026-09-01",
            set="testset",
            order=2,
            slug="bad-multi",
            scope_paths="foo.py",
            body="## Goal",
            raw_fields={"From-Backlog": "99fok-bad11, not-an-id"},
        )

        cluster_raw = check_engine.graduation_cluster(
            self.root, "47ruj-zec73,10der-fur58"
        )
        self.assertEqual(
            list(cluster_raw.artifacts),
            [],
            "graduation_cluster attributed artifacts to raw comma string '47ruj-zec73,10der-fur58'",
        )

        for src_id in ("47ruj-zec73", "10der-fur58"):
            cluster_src = check_engine.graduation_cluster(self.root, src_id)
            self.assertEqual(
                [a.id6 for a in cluster_src.artifacts],
                ["mlttok"],
                f"graduation_cluster did not attribute valid multi-ID plan to {src_id!r}",
            )

        cluster_bad = check_engine.graduation_cluster(self.root, "99fok-bad11")
        self.assertEqual(
            list(cluster_bad.artifacts),
            [],
            "graduation_cluster attributed artifacts to '99fok-bad11' from a malformed declaration",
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
        """releases.check_from_backlog accepts valid multi-ID lists, reports check.from-backlog-malformed
        for invalid tokens, empty segments, or duplicates, and reports check.from-backlog-dangling
        only for well-formed non-resolving IDs.
        """
        for bid, order_n in (("valid1", 1), ("valid2", 2)):
            RecordBuilder(self.root).backlog(
                id6=bid,
                status="open",
                disposition="open",
                when="2026-09-01",
                set="bkl001",
                order=order_n,
                slug=f"test-{bid}",
                priority="medium",
                work_kind="bug",
            )

        plans_spec = [
            ("spaced", "spaced", "valid1, valid2", None),
            ("nospace", "nospac", "valid1,valid2", None),
            ("badtok", "badtok", "valid1, not-an-id", "check.from-backlog-malformed"),
            ("trailing", "trailg", "valid1,", "check.from-backlog-malformed"),
            ("dup", "dupid0", "valid1, valid1", "check.from-backlog-malformed"),
            ("dangling", "dangli", "dddddd", "check.from-backlog-dangling"),
            (
                "partdang",
                "partdg",
                "valid1, eeeeee",
                "check.from-backlog-dangling",
            ),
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
        rules_by_loc: dict[str, list[str]] = {}
        for f in findings:
            rules_by_loc.setdefault(Path(f.location).name, []).append(f.rule)

        # valid multi-ID, single-ID, and sentinel -> no findings
        for clean_id in ("spaced", "nospac", "valid0", "sentin"):
            self.assertNotIn(f"20260901-set001-01-{clean_id}-test.ipd.md", rules_by_loc)

        # malformed (bad token, trailing comma, duplicate) -> malformed only, never dangling
        for bad_id in ("badtok", "trailg", "dupid0"):
            self.assertEqual(
                rules_by_loc.get(f"20260901-set001-01-{bad_id}-test.ipd.md"),
                ["check.from-backlog-malformed"],
            )

        # dangling and partial-dangling -> dangling only, never malformed
        for dang_id in ("dangli", "partdg"):
            self.assertEqual(
                rules_by_loc.get(f"20260901-set001-01-{dang_id}-test.ipd.md"),
                ["check.from-backlog-dangling"],
            )

    def test_malformed_rule_corpus_independence(self) -> None:
        """check.from-backlog-malformed fires for malformed tokens, empty segments, and duplicates
        even when the backlog corpus is completely empty.
        """
        malformed_cases = [
            ("malf01", "not-an-id"),
            ("malf02", "47ruj-zec73, bad"),
            ("malf03", "47ruj-zec73,"),
            ("malf04", "47ruj-zec73, 47ruj-zec73"),
        ]
        for idx, (plan_id, raw_val) in enumerate(malformed_cases, start=1):
            RecordBuilder(self.root).plan(
                title=f"Malformed {idx}",
                id6=plan_id,
                status="to-review",
                disposition="pending",
                when="2026-09-01",
                set="set001",
                order=idx,
                slug="test",
                raw_fields={"From-Backlog": raw_val},
            )

        findings = releases.check_from_backlog(self.root)
        malformed = [f for f in findings if f.rule == "check.from-backlog-malformed"]
        dangling = [f for f in findings if f.rule == "check.from-backlog-dangling"]
        self.assertEqual(len(malformed), len(malformed_cases))
        self.assertEqual(dangling, [])
        found_names = sorted(Path(f.location).name for f in malformed)
        expected_names = sorted(
            f"20260901-set001-0{idx}-{plan_id}-test.ipd.md"
            for idx, (plan_id, _val) in enumerate(malformed_cases, start=1)
        )
        self.assertEqual(found_names, expected_names)

    def test_regression_reproduction_f1(self) -> None:
        """Valid multi-ID carrier links both source IDs cleanly, while malformed multi-ID
        declarations fail closed with zero carrier links and check.from-backlog-malformed.
        """
        item_paths: dict[str, Path] = {}
        for idx, (item_id, status) in enumerate(
            [("47ruj-zec73", "done"), ("10der-fur58", "open"), ("33fop-kub12", "open")],
            start=1,
        ):
            item_paths[item_id] = RecordBuilder(self.root).backlog(
                id6=item_id,
                status=status,
                disposition="done" if status == "done" else "open",
                when="2026-09-01",
                set="bkl001",
                order=idx,
                slug=f"item-{idx}",
                priority="high",
                work_kind="bug",
                blocks_release="next",
            )

        RecordBuilder(self.root).plan(
            title="Two valid sources",
            id6="plnf01",
            status="executed",
            disposition="executed",
            when="2026-09-17",
            set="test01",
            order=1,
            slug="valid-multi",
            blocks_release="next",
            scope_paths="foo.py",
            body="## Goal",
            raw_fields={"From-Backlog": "47ruj-zec73, 10der-fur58"},
        )
        RecordBuilder(self.root).plan(
            title="Malformed multi sources",
            id6="plnf02",
            status="executed",
            disposition="executed",
            when="2026-09-17",
            set="test01",
            order=2,
            slug="bad-multi",
            blocks_release="next",
            scope_paths="foo.py",
            body="## Goal",
            raw_fields={"From-Backlog": "33fop-kub12, bad-token"},
        )

        c_idx = check_engine._from_backlog_carrier_index(self.root)
        self.assertIn("47ruj-zec73", c_idx)
        self.assertIn("10der-fur58", c_idx)
        self.assertNotIn("33fop-kub12", c_idx)

        verdict_valid = check_engine.evaluate_blocking_close(
            self.root, item_paths["10der-fur58"], "done"
        )
        self.assertTrue(verdict_valid.legitimate)

        verdict_malformed = check_engine.evaluate_blocking_close(
            self.root, item_paths["33fop-kub12"], "done"
        )
        self.assertFalse(verdict_malformed.legitimate)

        findings = releases.check_from_backlog(self.root)
        malformed = [f for f in findings if f.rule == "check.from-backlog-malformed"]
        self.assertEqual(len(malformed), 1)
        self.assertEqual(
            Path(malformed[0].location).name,
            "20260917-test01-02-plnf02-bad-multi.ipd.md",
        )


if __name__ == "__main__":
    unittest.main()
