"""Tests for awdoctorfix Order 01: the attention board's priority + release-blocker columns + legend.
render_board is pure over a list of Items, so these build Items in code (no disk fixture).

Restored under backlog 75kag-cum60, findings 30kar-dus97, from revision 19313eed^.
Adapted test_schema_version_and_json_keys (E-02) to assert JSON payload contract instead of pinning a constant.
"""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import attention
from agent_workflows import term as T
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _strip(s):
    return re.sub(r"\033\[[0-9;]*m", "", s)


def _item(path, *, priority=None, blocks_release=None, lha="2026-05-01"):
    return attention.Item(
        "aaa111",
        path,
        "backlog",
        "open",
        "ready",
        None,
        lha,
        priority=priority,
        blocks_release=blocks_release,
    )


class _IsolatedRepoMixin(unittest.TestCase):
    """Provides a shared empty temporary repo root with no `.git`, runs, or releases."""

    _empty_td: tempfile.TemporaryDirectory[str]
    _empty_repo: Path

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls._empty_td = tempfile.TemporaryDirectory()
        cls._empty_repo = Path(cls._empty_td.name)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._empty_td.cleanup()
        super().tearDownClass()


class AttentionPriorityBlockerTests(_IsolatedRepoMixin):
    def _colored(self, items):
        return _strip(
            attention.render_board(
                items,
                [],
                show_all=True,
                term=T.Term(color=True),
                repo_root=self._empty_repo,
                run_map={},
            )
        )

    def _plain(self, items):
        return attention.render_board(
            items, [], show_all=True, term=T.Term(color=False)
        )

    def test_priority_bracket_rendered(self):
        out = self._colored(
            [_item(".aw/records/backlog/open/a.backlog.md", priority="high")]
        )
        self.assertIn("high", out)
        raw = attention.render_board(
            [_item(".aw/records/backlog/open/a.backlog.md", priority="high")],
            [],
            show_all=True,
            term=T.Term(color=True),
            repo_root=self._empty_repo,
            run_map={},
        )
        self.assertIn("\033[1;38;5;196mhigh", raw)

    def test_release_blocker_marker(self):
        item = _item(".aw/records/backlog/open/a.backlog.md", blocks_release="next")
        out = self._colored([item])
        # the Blocking column renders the resolved release version or 'next'
        self.assertRegex(
            out,
            r"backlog\s+a\s+-\s+aaa111\s+\S+\s+open\s+-\s+-\s+(?:2\.0\.0|next)\s+-\s+-\s+-\s+-\s+-",
        )

        raw = attention.render_board(
            [item],
            [],
            show_all=True,
            term=T.Term(color=True),
            repo_root=self._empty_repo,
            run_map={},
        )
        # blocking release version is styled in red (256-color code 196, bold)
        self.assertIn("\033[1;38;5;196m", raw)

        out_noblock = self._colored([_item(".aw/records/backlog/open/a.backlog.md")])
        self.assertRegex(
            out_noblock,
            r"backlog\s+a\s+-\s+aaa111\s+\S+\s+open\s+-\s+-\s+-\s+-\s+-\s+-\s+-\s+-",
        )

    def test_table_header_present_colored(self):
        out = self._colored([_item(".aw/records/backlog/open/a.backlog.md")])
        self.assertIn(
            "Type     SetID N  ID       Status   Run Priority Blocks Readiness OQs Exec Valid Date     Deps",
            out,
        )
        self.assertIn("Deps", out)

    def test_plain_board_unchanged(self):
        out = self._plain(
            [
                _item(
                    ".aw/records/backlog/open/a.backlog.md",
                    priority="high",
                    blocks_release="next",
                )
            ]
        )
        self.assertNotIn("legend:", out)
        self.assertNotIn("[high]", out)
        self.assertNotIn("[blocking]", out)
        self.assertIn("- [backlog] .aw/records/backlog/open/a.backlog.md (open)", out)

    def test_schema_version_and_json_keys(self):
        obj = json.loads(
            attention.render_json(
                [_item(".aw/records/backlog/open/a.backlog.md", priority="low")], []
            )
        )
        self.assertEqual(obj["schema_version"], attention.SCHEMA_VERSION)
        for key in ("items", "valid", "violations", "stranded_lanes"):
            self.assertIn(key, obj)
        it = obj["items"][0]
        self.assertEqual(it["priority"], "low")
        self.assertIn("blocks_release", it)

    def test_render_table_repo_root_auto_discovery_fast_path(self):
        plain_item = _item(".aw/records/backlog/open/a.backlog.md")
        blocking_item = _item(
            ".aw/records/backlog/open/a.backlog.md", blocks_release="next"
        )
        with mock.patch(
            "agent_workflows.project_context.resolve_verb_repo_root",
            return_value=self._empty_repo,
        ) as resolve_mock:
            # Fast path 1: explicit run_map={} and no blocks_release skips repo discovery.
            attention.render_table(
                [plain_item],
                [],
                show_all=True,
                term=T.Term(color=True),
                repo_root=None,
                runs_mode=True,
                run_map={},
            )
            self.assertEqual(resolve_mock.call_count, 0)

            # Fast path 2: runs_mode=False and no blocks_release skips repo discovery.
            attention.render_table(
                [plain_item],
                [],
                show_all=True,
                term=T.Term(color=True),
                repo_root=None,
                runs_mode=False,
                run_map=None,
            )
            self.assertEqual(resolve_mock.call_count, 0)

            # Preserved auto-discovery 1: runs_mode=True with run_map=None probes repo root.
            attention.render_table(
                [plain_item],
                [],
                show_all=True,
                term=T.Term(color=True),
                repo_root=None,
                runs_mode=True,
                run_map=None,
            )
            self.assertEqual(resolve_mock.call_count, 1)
            resolve_mock.assert_called_with(None)

            # Preserved auto-discovery 2: blocks_release set probes repo root even with run_map={}.
            attention.render_table(
                [blocking_item],
                [],
                show_all=True,
                term=T.Term(color=True),
                repo_root=None,
                runs_mode=True,
                run_map={},
            )
            self.assertEqual(resolve_mock.call_count, 2)
            resolve_mock.assert_called_with(None)


class PlanReleaseBlockerSurfacingTests(_IsolatedRepoMixin):
    """IPD 98koc-jeh15 E-02: a plan carrying Blocks-Release surfaces in the release-blocker set AND its
    Item.blocks_release is populated by the plans reader (display parity with specs/backlog)."""

    def test_plans_reader_populates_blocks_release_and_surfaces(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            RecordBuilder(root).plan(
                id6="pl0001",
                set="demo",
                order=1,
                title="pl0001",
                when="2026-08-22",
                plan_role="child",
                status="draft",
                blocks_release="next",
                slug="x",
                history=["- 2026-08-22 draft (t): x."],
                body="## Goal\nx",
            )
            items, _drift = attention.scan(root)
            plan_items = [it for it in items if it.tree == "plans"]
            self.assertEqual(len(plan_items), 1)
            # E-02: the plans reader now populates blocks_release (was None before).
            self.assertEqual(plan_items[0].blocks_release, "next")
            # set membership: the plan appears in the release-blocker set.
            blockers = attention.release_blockers(items, root)
            self.assertTrue(
                any(it.tree == "plans" and it.id == "pl0001" for it in blockers),
                "release-blocking plan must appear in release_blockers",
            )

    def test_plan_release_blocker_renders_blocking_markers(self):
        # Display parity: an Item with blocks_release set renders in the Blocking column
        it = attention.Item(
            "pl0001",
            ".aw/records/plans/pending/20260101-demo-01-pl0001-x.ipd.md",
            "plans",
            "draft",
            "ready",
            None,
            "2026-05-01",
            blocks_release="next",
        )
        out = _strip(
            attention.render_board(
                [it],
                [],
                show_all=True,
                term=T.Term(color=True),
                repo_root=self._empty_repo,
                run_map={},
            )
        )
        self.assertRegex(
            out,
            r"plan\s+demo\s+01\s+pl0001\s+\S+\s+draft\s+-\s+-\s+(?:2\.0\.0|next)\s+-\s+-\s+-\s+-\s+20260101",
        )


class RetiredPlanIsNotAReleaseBlockerTests(unittest.TestCase):
    """A RETIRED artifact keeps its `Blocks-Release` field on purpose (the field records what the
    artifact was for, and erasing it would falsify the record), but it must NOT be counted as an
    outstanding release blocker: nobody is going to do it. `release_blockers` previously skipped only
    the DONE class, so a plan retired to `superseded/` kept appearing in the release-blocker list."""

    def _blockers(self, disposition, status):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            RecordBuilder(root).plan(
                id6="pl0002",
                set="demo",
                order=1,
                title="pl0002",
                when="2026-08-22",
                plan_role="child",
                status=status,
                disposition=disposition,
                blocks_release="next",
                slug="x",
                history=["- 2026-08-22 draft (t): x."],
                body="## Goal\nx",
            )
            items, _drift = attention.scan(root)
            return (
                [it.id for it in attention.release_blockers(items, root)],
                [it.attention_class for it in items if it.tree == "plans"],
            )

    def test_superseded_plan_is_not_an_outstanding_release_blocker(self):
        # The regression: a split/retired plan keeps Blocks-Release but cannot gate a release.
        blockers, classes = self._blockers("superseded", "superseded")
        self.assertEqual(classes, ["parked"], "superseded must map to the parked class")
        self.assertNotIn(
            "pl0002",
            blockers,
            "a superseded plan must NOT be counted as an outstanding release blocker",
        )

    def test_pending_plan_is_still_an_outstanding_release_blocker(self):
        # The guard against over-filtering: a live plan must still be counted.
        blockers, _classes = self._blockers("pending", "approved")
        self.assertIn(
            "pl0002",
            blockers,
            "a live pending plan carrying Blocks-Release must still be counted",
        )


class ReadinessReaderTests(unittest.TestCase):
    """The `- Readiness:` reader must be the schema's closed-enum reader, not a `(\\S+)` scan.

    THE REGRESSION THIS PINS: each of attention's four readers used to run its own
    `^-[ \\t]*Readiness:[ \\t]*(\\S+)` scan, which stops at the first space. The workflow documents
    multi-word spellings (`GO - PENDING HUMAN APPROVAL`), so such a value was folded to a bare `go`
    -- it then RENDERED as `go` and, worse, MATCHED `aw att --readiness go`, reporting a plan that
    still needs human approval as cleanly ready. Out-of-vocabulary input must fail closed to None.
    """

    def test_enum_values_round_trip(self):
        for value in ("go", "go-pending-approval", "no-go"):
            self.assertEqual(attention.read_readiness(f"- Readiness: {value}"), value)

    def test_value_matching_is_case_insensitive(self):
        self.assertEqual(
            attention.read_readiness("- Readiness: GO-PENDING-APPROVAL"),
            "go-pending-approval",
        )

    def test_multiword_spelling_is_not_truncated_to_go(self):
        for value in ("GO - PENDING HUMAN APPROVAL", "go (pending human approval)"):
            self.assertIsNone(
                attention.read_readiness(f"- Readiness: {value}"),
                f"{value!r} must fail closed, never collapse to a bare 'go'",
            )

    def test_absent_and_out_of_vocab_are_both_none(self):
        self.assertIsNone(attention.read_readiness("- Status: to-review\n"))
        self.assertIsNone(attention.read_readiness("- Readiness: banana"))
        # CONDITIONAL-GO is in no documented IPD vocabulary; it must not read as a value.
        self.assertIsNone(attention.read_readiness("- Readiness: CONDITIONAL-GO"))

    def test_agrees_with_the_schema_authority(self):
        from agent_workflows import ipd_schema

        for value in ("go", "no-go", "GO - PENDING HUMAN APPROVAL", "banana", ""):
            text = f"# IPD: Plan\n\n- Readiness: {value}\n"
            att_val = attention.read_readiness(text)
            schema_val = ipd_schema.read_readiness(text)
            self.assertEqual(
                att_val,
                schema_val,
                f"attention must not fork the schema reader on {value!r}",
            )
            if value in ("go", "no-go"):
                self.assertEqual(att_val, value)


class GateRefRenderingTests(_IsolatedRepoMixin):
    """The gate suffix must honor `--long`, and the header fold must actually replace it.

    TWO REGRESSIONS THIS PINS, both display-only:
      1. The gate ref ignored `--long`, so a row showing a 30-char compact identity carried a
         110-char repo-relative path for its gate -- the one column the flag did not govern.
      2. The blocked-section fold hoisted a shared ref into the header but never suppressed the
         per-row suffix, so folding ADDED a line instead of removing the repetition.
    """

    def _colored(self, items):
        return _strip(
            attention.render_board(
                items,
                [],
                show_all=True,
                term=T.Term(color=True),
                repo_root=self._empty_repo,
                run_map={},
            )
        )

    def _gated(self, ref, *, n=1, kind="artifact"):
        return [
            attention.Item(
                f"aaa11{i}",
                f".aw/records/backlog/blocked/2026090{i}-set-01-aaa11{i}-x.backlog.md",
                "backlog",
                "blocked",
                "blocked",
                {"kind": kind, "ref": ref},
                "2026-09-01",
            )
            for i in range(n)
        ]

    _DEEP = ".aw/records/plans/pending/20260903-runflags-01-59reh-rip26-wire-the-spec.ipd.md"

    def test_deep_path_ref_is_compacted_by_default(self):
        out = self._colored(self._gated(self._DEEP))
        self.assertIn("[gate artifact: 20260903-runflags-01-59reh-rip26]", out)
        self.assertNotIn(
            self._DEEP, out, "the raw deep path must not appear by default"
        )

    def test_long_restores_the_full_ref(self):
        out = _strip(
            attention.render_board(
                self._gated(self._DEEP),
                [],
                show_all=True,
                term=T.Term(color=True),
                long=True,
                repo_root=self._empty_repo,
                run_map={},
            )
        )
        self.assertIn(f"[gate artifact: {self._DEEP}]", out)

    def test_non_path_ref_is_never_compacted(self):
        # `TODO.md` has no directory separator: a stem would render a bare `TODO`, naming no file.
        out = self._colored(self._gated("TODO.md"))
        self.assertIn("[gate artifact: TODO.md]", out)

    def test_typed_non_path_refs_survive_verbatim(self):
        for kind, ref in (("issue", "GH-1234"), ("date", "2026-12-01")):
            out = self._colored(self._gated(ref, kind=kind))
            self.assertIn(f"[gate {kind}: {ref}]", out)

    def test_shared_ref_folds_into_header_and_leaves_rows(self):
        out = self._colored(self._gated("TODO.md", n=2))
        self.assertIn("TODO.md", out, "the shared ref must be stated once")
        self.assertNotIn(
            "[gate artifact:",
            out,
            "a folded ref must be REMOVED from every row, not merely echoed in the header",
        )

    def test_distinct_refs_are_not_folded_and_stay_on_rows(self):
        items = self._gated("TODO.md") + self._gated(self._DEEP)
        out = self._colored(items)
        self.assertIn("[gate artifact: TODO.md]", out)
        self.assertIn("[gate artifact: 20260903-runflags-01-59reh-rip26]", out)

    def test_mixed_gated_and_ungated_group_is_not_folded(self):
        # Hoisting into a header covering ungated rows would attribute a gate to items lacking one.
        items = self._gated("TODO.md") + [
            _item(".aw/records/backlog/open/plain.backlog.md")
        ]
        out = self._colored(items)
        self.assertIn("[gate artifact: TODO.md]", out)

    def test_uncolored_machine_form_keeps_the_full_ref(self):
        # The uncolored view is the stable agent/grep shape; compaction must not reach it.
        out = attention.render_board(
            self._gated(self._DEEP), [], show_all=True, term=T.Term(color=False)
        )
        self.assertIn(f"[gate artifact: {self._DEEP}]", out)


class QuestionCountJsonTests(unittest.TestCase):
    """oqs/rqs/readiness must be in `--format json`, not TTY-only, so agents and --check see them."""

    def test_json_carries_the_new_columns(self):
        item = attention.Item(
            "aaa111",
            ".aw/records/plans/pending/p.ipd.md",
            "plans",
            "to-review",
            "ready",
            None,
            "2026-05-01",
            readiness="go-pending-approval",
            oqs=2,
            rqs=1,
        )
        it = json.loads(attention.render_json([item], []))["items"][0]
        self.assertEqual(it["readiness"], "go-pending-approval")
        self.assertEqual(it["oqs"], 2)
        self.assertEqual(it["rqs"], 1)

    def test_deferred_question_counts_as_unresolved(self):
        # Matches plan_readiness.has_unresolved_blocking_question: "Status is not resolved".
        text = "## Open questions\n\n### OQ-01: q\n\n- Status: deferred\n"
        self.assertEqual(attention.count_question_stats(text), (1, 0))

    def test_missing_status_counts_as_unresolved(self):
        text = "## Open questions\n\n### OQ-01: q\n\n- Owner: maintainer\n"
        self.assertEqual(attention.count_question_stats(text), (1, 0))

    def test_resolved_question_counts_as_rq(self):
        text = "## Open questions\n\n### OQ-01: q\n\n- Status: resolved\n"
        self.assertEqual(attention.count_question_stats(text), (0, 1))


class SharedGateRefTests(_IsolatedRepoMixin):
    _DEEP = ".aw/records/plans/pending/20260903-runflags-01-59reh-rip26-wire-the-spec.ipd.md"

    def _gated(self, ref, *, n=1, kind="artifact", start=0):
        return [
            attention.Item(
                f"aaa11{start + i}",
                f".aw/records/backlog/blocked/2026090{start + i}-set-01-aaa11{start + i}-x.backlog.md",
                "backlog",
                "blocked",
                "blocked",
                {"kind": kind, "ref": ref},
                "2026-09-01",
            )
            for i in range(n)
        ]

    def test_shared_gate_ref_direct_branches(self):
        # two items gated by TODO.md return "TODO.md"
        self.assertEqual(
            attention._shared_gate_ref(self._gated("TODO.md", n=2), long=False),
            "TODO.md",
        )
        # ONE gated item returns "" (single items are not folded)
        self.assertEqual(
            attention._shared_gate_ref(self._gated("TODO.md", n=1), long=False),
            "",
        )
        # two items with distinct refs (TODO.md and the deep plan path) return ""
        distinct_items = self._gated("TODO.md", n=1, start=0) + self._gated(
            self._DEEP, n=1, start=1
        )
        self.assertEqual(
            attention._shared_gate_ref(distinct_items, long=False),
            "",
        )
        # two gated items plus one ungated item return "" (mixed)
        mixed_items = self._gated("TODO.md", n=2, start=0) + [
            _item(".aw/records/backlog/open/plain.backlog.md")
        ]
        self.assertEqual(
            attention._shared_gate_ref(mixed_items, long=False),
            "",
        )
        # an empty list returns ""
        self.assertEqual(
            attention._shared_gate_ref([], long=False),
            "",
        )
        # two items gated by the deep path return "20260903-runflags-01-59reh-rip26" with long=False
        self.assertEqual(
            attention._shared_gate_ref(self._gated(self._DEEP, n=2), long=False),
            "20260903-runflags-01-59reh-rip26",
        )
        # and the full path with long=True
        self.assertEqual(
            attention._shared_gate_ref(self._gated(self._DEEP, n=2), long=True),
            self._DEEP,
        )

    def test_table_level_shared_gate_fold(self):
        items_shared = self._gated("TODO.md", n=2)
        out_shared = _strip(
            attention.render_table(
                items_shared,
                [],
                show_all=True,
                legend=False,
                term=T.Term(color=True),
                repo_root=self._empty_repo,
                run_map={},
            )
        )
        lines_shared = out_shared.splitlines()
        self.assertEqual(lines_shared[0], "all 2 gated by TODO.md")
        self.assertNotIn("[gate artifact:", out_shared)

        items_distinct = self._gated("TODO.md", n=1, start=0) + self._gated(
            self._DEEP, n=1, start=1
        )
        out_distinct = _strip(
            attention.render_table(
                items_distinct,
                [],
                show_all=True,
                legend=False,
                term=T.Term(color=True),
                repo_root=self._empty_repo,
                run_map={},
            )
        )
        lines_distinct = out_distinct.splitlines()
        self.assertFalse(any(line.startswith("all ") for line in lines_distinct))
        self.assertIn("[gate artifact: TODO.md]", out_distinct)
        self.assertIn("[gate artifact: 20260903-runflags-01-59reh-rip26]", out_distinct)


if __name__ == "__main__":
    unittest.main()
