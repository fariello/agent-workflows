"""Tests for workflow history ordering and lifecycle transition validation (IPD 51fov-giy11).

Covers:
1. DerivationIsUnchangedTests: Whole-tree anti-regression guard verifying derive_plan_status
   output matches tests/fixtures/derive_plan_status_baseline.json.
2. HistoryOrderFixtureTests: Fixtures (a)-(e) validating newest-first, oldest-first, mixed,
   cross-day backward, and single-date tie history orders through both
   _plan_status_event_groups (when available) and check_lifecycle_transitions.
"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
from typing import Any, NamedTuple
import unittest
from unittest import mock

import pytest

from agent_workflows import artifact_meta
from agent_workflows import backlog
from agent_workflows import check_engine as ce
from agent_workflows import ipd_lifecycle as il
from agent_workflows import ipd_lint
from agent_workflows import releases
from agent_workflows import specs
from agent_workflows.migrations import chain as migrations_chain


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _fixture_plan_text(id6: str, history_text: str, status: str = "approved") -> str:
    # Rule 3: derive_plan_status and check_lifecycle_transitions parse legacy inline
    # ## Workflow history blocks directly, so fixtures retain literal legacy text.
    lines = [
        f"# IPD: Fixture {id6}",
        "",
        "- Date: 2026-09-01",
        "- Kind: child",
        "- Set: demo",
        "- Order: 1",
        f"- Id: {id6}",
        f"- Status: {status}",
        "- Scope-Paths: agent_workflows/ipd_lifecycle.py",
        "- Item-Dependencies: none",
        "- Priority: medium",
        "- Work-Kind: chore",
        "- Author: fixture",
    ]
    if status == "approved":
        lines.append("- Approval: 2026-09-03, recorded via aw ipd set")
    lines.extend(["", "## Workflow history", "", history_text, ""])
    return "\n".join(lines)


class DerivationComparisonResult(NamedTuple):
    live_by_id: dict[str, tuple[str, str | None]]
    found_ids: set[str]
    mismatches: list[str]
    duplicate_ids: dict[str, list[str]]
    missing_id_paths: list[str]


def _derive_plan_from_log(id6: str, ctx: object) -> str | None:
    events = artifact_meta.history(id6, project_context=ctx)
    legacy_lines = [
        str(ev["line"])
        for ev in events
        if ev.get("op") == "legacy" and ev.get("source") == "history" and ev.get("line")
    ]
    status_events = il._plan_status_events(
        "## Workflow history\n\n" + "\n".join(legacy_lines) + "\n"
    )
    for ev in events:
        if ev.get("op") == "transition":
            status_events.append(
                (
                    str(ev.get("at") or "")[:10],
                    str(ev.get("to") or ""),
                    str(ev.get("actor") or ""),
                )
            )
    return il.derive_status_from_events(status_events)


def _compare_plan_derivations(
    root: Path, baseline: dict[str, str | None]
) -> DerivationComparisonResult:
    """Compare live terminal plan derivations against an id6-keyed baseline mapping.

    Takes a repository root and an id6-keyed baseline, reads each live terminal
    plan once to extract both its declared id6 and its derived status, and
    returns the comparison data without making assertions.
    """
    live_by_id: dict[str, tuple[str, str | None]] = {}
    seen_ids: dict[str, list[str]] = {}
    missing_id_paths: list[str] = []
    is_schema2 = (migrations_chain.read_metadata_schema(root) or 1) >= 2

    def _scan(ctx: object | None) -> None:
        for bucket in ("executed", "superseded", "not-executed"):
            bucket_dir = root / ".aw" / "records" / "plans" / bucket
            if not bucket_dir.is_dir():
                continue
            for p in sorted(bucket_dir.glob("**/*.ipd.md")):
                rel_path = p.relative_to(root).as_posix()
                text = p.read_text(encoding="utf-8")
                if is_schema2:
                    id6 = (
                        artifact_meta.read_mirror_id6(text)
                        or artifact_meta.read_text(text).id6
                        or None
                    )
                    if not id6:
                        missing_id_paths.append(rel_path)
                        continue
                    derived = _derive_plan_from_log(id6, ctx)
                else:
                    id6 = artifact_meta.read_text(text).loose_id
                    derived = il.derive_plan_status(text)
                    if not id6:
                        missing_id_paths.append(rel_path)
                        continue
                if id6 in seen_ids:
                    seen_ids[id6].append(rel_path)
                else:
                    seen_ids[id6] = [rel_path]
                    live_by_id[id6] = (rel_path, derived)

    if is_schema2:
        with (
            artifact_meta.scan_once(),
            artifact_meta.ephemeral_if_uninitialized(),
        ):
            _scan(artifact_meta.legacy_context(root))
    else:
        _scan(None)

    duplicate_ids = {k: v for k, v in seen_ids.items() if len(v) > 1}
    found_ids = set(baseline.keys()) & set(live_by_id.keys())

    mismatches: list[str] = []
    for id6 in sorted(found_ids):
        rel_path, derived = live_by_id[id6]
        expected = baseline[id6]
        if derived != expected:
            mismatches.append(
                f"{id6} ({rel_path}): expected {expected!r}, got {derived!r}"
            )

    return DerivationComparisonResult(
        live_by_id=live_by_id,
        found_ids=found_ids,
        mismatches=mismatches,
        duplicate_ids=duplicate_ids,
        missing_id_paths=missing_id_paths,
    )


class DerivationIsUnchangedTests(unittest.TestCase):
    """Anti-regression guard for derive_plan_status across the whole tree."""

    def test_whole_tree_derivation_is_unchanged(self):
        root = _repo_root()
        baseline_file = root / "tests" / "fixtures" / "derive_plan_status_baseline.json"
        self.assertTrue(
            baseline_file.is_file(), f"Missing baseline fixture: {baseline_file}"
        )

        with open(baseline_file, "r", encoding="utf-8") as f:
            baseline = json.load(f)

        # The size floor is deliberately absolute and is NOT the rotting kind:
        # it bounds the fixture itself, a frozen authored artifact whose entry
        # count changes only when someone edits it, ensuring the coverage
        # fraction cannot become vacuous if the fixture is truncated or emptied.
        self.assertGreaterEqual(
            len(baseline),
            700,
            f"Baseline fixture shrank to {len(baseline)} entries; expected at least 700. "
            "The fixture itself shrank and must be re-keyed from the committed file rather than re-captured.",
        )

        result = _compare_plan_derivations(root, baseline)

        self.assertEqual(
            result.duplicate_ids,
            {},
            f"Duplicate declared id6 found in live terminal plans: {result.duplicate_ids}",
        )
        self.assertEqual(
            result.missing_id_paths,
            [],
            f"Live terminal plans missing declared - Id:: {result.missing_id_paths}",
        )

        print(f"Compared {len(result.found_ids)} plans")
        coverage_threshold = 0.95 * len(baseline)
        missing_count = len(baseline) - len(result.found_ids)
        self.assertGreaterEqual(
            len(result.found_ids),
            coverage_threshold,
            f"Coverage below threshold: found {len(result.found_ids)} of {len(baseline)} "
            f"baseline entries ({missing_count} missing, required >= {coverage_threshold:.1f}). "
            "Baseline ids are missing from the live terminal tree (a plan was deleted, moved "
            "out of a terminal directory, or had its - Id: changed), NOT that derive_plan_status "
            "regressed. A legitimate mass change requires re-keying the fixture.",
        )

        self.assertEqual(
            result.mismatches,
            [],
            f"derive_plan_status changed on {len(result.mismatches)} plans:\n"
            + "\n".join(result.mismatches[:20]),
        )

    def test_derivation_comparison_invariant_to_rename_and_sharding(self):
        """Prove id6-keyed comparison is invariant to file renaming and archive sharding."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = Path(tmpdir)
            plans_dir = tmproot / ".aw" / "records" / "plans"
            exec_dir = plans_dir / "executed"
            super_dir = plans_dir / "superseded"
            notexec_dir = plans_dir / "not-executed"
            for d in (exec_dir, super_dir, notexec_dir):
                d.mkdir(parents=True, exist_ok=True)

            plan1_file = exec_dir / "20260901-demo-01-plan01-first-plan.ipd.md"
            plan1_history = (
                "- 2026-09-03 executed (agent): done\n"
                "- 2026-09-02 approved (agent): ok\n"
                "- 2026-09-01 draft (agent): ok"
            )
            plan1_file.write_text(
                _fixture_plan_text("plan01", plan1_history, status="executed"),
                encoding="utf-8",
            )

            plan2_file = super_dir / "20260901-demo-02-plan02-second-plan.ipd.md"
            plan2_history = (
                "- 2026-09-02 approved (agent): ok\n" "- 2026-09-01 draft (agent): ok"
            )
            plan2_file.write_text(
                _fixture_plan_text("plan02", plan2_history, status="approved"),
                encoding="utf-8",
            )

            plan3_file = notexec_dir / "20260901-demo-03-plan03-third-plan.ipd.md"
            plan3_history = "- 2026-09-01 draft (agent): ok"
            plan3_file.write_text(
                _fixture_plan_text("plan03", plan3_history, status="draft"),
                encoding="utf-8",
            )

            baseline = {
                "plan01": "executed",
                "plan02": "approved",
                "plan03": "draft",
            }

            # 1. Verify baseline matches before moves
            res0 = _compare_plan_derivations(tmproot, baseline)
            self.assertEqual(res0.found_ids, {"plan01", "plan02", "plan03"})
            self.assertEqual(res0.mismatches, [])

            # 2. Physically rename every plan file and move one into a YYYYMM/ shard
            shard_dir = exec_dir / "202609"
            shard_dir.mkdir(parents=True, exist_ok=True)
            new_plan1_file = shard_dir / "20260901-renamed-01-plan01-sharded.ipd.md"
            plan1_file.rename(new_plan1_file)

            new_plan2_file = super_dir / "20260901-renamed-02-plan02-renamed.ipd.md"
            plan2_file.rename(new_plan2_file)

            new_plan3_file = notexec_dir / "20260901-renamed-03-plan03-renamed.ipd.md"
            plan3_file.rename(new_plan3_file)

            # Assert comparison still finds every entry and reports zero mismatches
            res_after_moves = _compare_plan_derivations(tmproot, baseline)
            self.assertEqual(res_after_moves.found_ids, {"plan01", "plan02", "plan03"})
            self.assertEqual(res_after_moves.mismatches, [])
            self.assertEqual(res_after_moves.duplicate_ids, {})
            self.assertEqual(res_after_moves.missing_id_paths, [])

            # 3. Discriminating negative: mutate plan history so derived status genuinely changes
            mutated_history = "- 2026-09-04 draft (agent): reopened\n" + plan1_history
            new_plan1_file.write_text(
                _fixture_plan_text("plan01", mutated_history, status="draft"),
                encoding="utf-8",
            )

            res_negative = _compare_plan_derivations(tmproot, baseline)
            self.assertEqual(len(res_negative.mismatches), 1)
            self.assertIn("plan01", res_negative.mismatches[0])
            self.assertIn(
                "expected 'executed', got 'draft'", res_negative.mismatches[0]
            )


class HistoryOrderFixtureTests(unittest.TestCase):
    """Five fixture tests (a)-(e) for lifecycle transition checking and history grouping."""

    def _run_check_on_plan(self, filename: str, content: str):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = Path(tmpdir)
            pending_dir = tmproot / ".aw" / "records" / "plans" / "pending"
            pending_dir.mkdir(parents=True, exist_ok=True)
            plan_file = pending_dir / filename
            plan_file.write_text(content, encoding="utf-8")
            return ce.check_lifecycle_transitions(tmproot, include_untracked=True)

    def test_fixture_a_newest_first(self):
        """(a) NEWEST-FIRST -> oldest-first draft, reviewed, approved (0 findings)."""
        history = (
            "- 2026-09-03 approved (agent): ok\n"
            "- 2026-09-02 reviewed (agent): ok\n"
            "- 2026-09-01 draft (agent): ok"
        )
        content = _fixture_plan_text("fix01a", history, status="approved")

        drift = self._run_check_on_plan(
            "20260901-fix01a-01-fix01a-newest-first.ipd.md", content
        )
        self.assertEqual(drift, [])

    def test_fixture_b_oldest_first(self):
        """(b) OLDEST-FIRST -> oldest-first draft, reviewed, approved (0 findings)."""
        history = (
            "- 2026-09-01 draft (agent): ok\n"
            "- 2026-09-02 reviewed (agent): ok\n"
            "- 2026-09-03 approved (agent): ok"
        )
        content = _fixture_plan_text("fix01b", history, status="approved")

        drift = self._run_check_on_plan(
            "20260901-fix01b-01-fix01b-oldest-first.ipd.md", content
        )
        self.assertEqual(drift, [])

    def test_fixture_c_mixed_blocks(self):
        """(c) MIXED -> draft, to-review, reviewed, approved (0 findings)."""
        history = (
            "- 2026-09-03 approved (agent): ok\n"
            "- 2026-09-02 reviewed (agent): ok\n"
            "\n"
            "- 2026-08-30 draft (agent): ok\n"
            "- 2026-09-01 to-review (agent): ok"
        )
        content = _fixture_plan_text("fix01c", history, status="approved")

        drift = self._run_check_on_plan(
            "20260901-fix01c-01-fix01c-mixed.ipd.md", content
        )
        self.assertEqual(drift, [])

    def test_fixture_d_negative_cross_day_backwards(self):
        """(d) Cross-day executed then draft -> exactly 1 finding naming 'executed' -> 'draft'."""
        history = (
            "- 2026-09-01 reviewed (agent): ok\n"
            "- 2026-09-02 executed (aw ipd finalize): ok\n"
            "- 2026-09-03 draft (agent): ok"
        )
        content = _fixture_plan_text("fix01d", history, status="draft")

        drift = self._run_check_on_plan(
            "20260901-fix01d-01-fix01d-cross-day.ipd.md", content
        )
        self.assertEqual(len(drift), 1)
        self.assertIn("'executed' -> 'draft'", drift[0].detail)

    def test_fixture_e_discriminating_single_date_tie(self):
        """(e) Single-date draft above approved in one block -> 0 findings (unordered)."""
        history = "- 2026-09-01 draft (agent): ok\n" "- 2026-09-01 approved (agent): ok"
        content = _fixture_plan_text("fix01e", history, status="approved")

        drift = self._run_check_on_plan(
            "20260901-fix01e-01-fix01e-single-date.ipd.md", content
        )
        self.assertEqual(drift, [])


@pytest.mark.core
class ArtifactMetaHistoryMigrationTests(unittest.TestCase):
    """Fast behavioral regression tests for artifact_meta history helpers and migrated readers."""

    def test_split_history_section_cases(self) -> None:
        # 1. Missing heading
        no_heading = "# Spec\n\n- Id: sp0001\n\n## Goal\nKeep things simple.\n"
        sec_missing = artifact_meta.split_history_section(no_heading)
        self.assertEqual(sec_missing[0], no_heading)
        self.assertEqual(sec_missing[1], artifact_meta.HistoryBlock([], [], ""))
        self.assertFalse(sec_missing[2])

        # 2. Empty heading
        empty_heading = "# Item\n\n- Id: bk0001\n\n## Workflow history\n\n"
        sec_empty = artifact_meta.split_history_section(empty_heading)
        self.assertEqual(sec_empty.before_heading, "# Item\n\n- Id: bk0001\n\n")
        self.assertEqual(sec_empty.block.records, [])
        self.assertTrue(sec_empty.has_heading)

        # 3. Heading with multiple spaces/tabs, records, and trailing body
        with_records = (
            "# Item\n\n- Id: bk0002\n\n"
            "##  \tWorkflow history  \n"
            "- 2026-11-24 open (tester): second\n"
            "- 2026-11-23 created (tester): first\n\n"
            "## Body\nTrailing prose.\n"
        )
        sec_records = artifact_meta.split_history_section(with_records)
        self.assertEqual(sec_records.before_heading, "# Item\n\n- Id: bk0002\n\n")
        self.assertTrue(sec_records.has_heading)
        self.assertEqual(
            sec_records.block.records,
            [
                "- 2026-11-24 open (tester): second",
                "- 2026-11-23 created (tester): first",
            ],
        )
        self.assertEqual(sec_records.block.body, "## Body\nTrailing prose.")

        # 4. Fenced heading only is ignored
        fenced_only = (
            "# Spec\n\n"
            "```markdown\n"
            "## Workflow history\n"
            "- 2026-11-01 fake (author): inside backtick fence\n"
            "```\n\n"
            "~~~markdown\n"
            "## Workflow history\n"
            "- 2026-11-02 fake (author): inside tilde fence\n"
            "~~~\n"
        )
        sec_fenced = artifact_meta.split_history_section(fenced_only)
        self.assertEqual(sec_fenced.before_heading, fenced_only)
        self.assertEqual(sec_fenced.block, artifact_meta.HistoryBlock([], [], ""))
        self.assertFalse(sec_fenced.has_heading)

        # 5. Fenced heading followed by real unfenced heading splits at the real one
        fenced_then_real = (
            "# Spec\n\n"
            "```markdown\n"
            "## Workflow history\n"
            "- 2026-11-01 fake (author): inside fence\n"
            "```\n\n"
            "## Workflow history\n"
            "- 2026-11-24 approved (author): real record\n"
        )
        sec_real = artifact_meta.split_history_section(fenced_then_real)
        self.assertTrue(sec_real.has_heading)
        self.assertIn("inside fence", sec_real.before_heading)
        self.assertEqual(
            sec_real.block.records,
            ["- 2026-11-24 approved (author): real record"],
        )

    def test_history_record_blocks_and_lifecycle_groups(self) -> None:
        text = (
            "# Plan\n\n"
            "```markdown\n"
            "## Workflow history\n"
            "- 2026-01-01 executed (fake): fenced heading ignored\n"
            "```\n\n"
            "## Workflow history\n\n"
            "- 2026-09-03 approved (agent): ok\n"
            "  indented continuation stays in block\n"
            "- 2026-09-02 reviewed (agent): ok\n"
            "\n"
            "- 2026-08-30 draft (agent): ok\n"
            "  another continuation line\n"
            "- 2026-09-01 to-review (agent): ok\n\n"
            "## Goal\n"
            "- 2026-09-04 executed (agent): not in history section\n"
        )
        blocks = artifact_meta.history_record_blocks(text)
        self.assertEqual(
            blocks,
            [
                [
                    "- 2026-09-03 approved (agent): ok",
                    "- 2026-09-02 reviewed (agent): ok",
                ],
                [
                    "- 2026-08-30 draft (agent): ok",
                    "- 2026-09-01 to-review (agent): ok",
                ],
            ],
        )

        # Verify _plan_status_event_groups produces oldest-first ordered date groups
        groups = il._plan_status_event_groups(text)
        dates = [g[0] for g in groups]
        statuses = [ev[0] for _d, evs, _ord in groups for ev in evs]
        self.assertEqual(
            dates, ["2026-08-30", "2026-09-01", "2026-09-02", "2026-09-03"]
        )
        self.assertEqual(statuses, ["draft", "to-review", "reviewed", "approved"])

        # End-to-end check_lifecycle_transitions with continuation lines in mixed blocks
        history_with_cont = (
            "- 2026-09-03 approved (agent): ok\n"
            "  indented continuation detail\n"
            "- 2026-09-02 reviewed (agent): ok\n"
            "\n"
            "- 2026-08-30 draft (agent): ok\n"
            "- 2026-09-01 to-review (agent): ok"
        )
        plan_text = _fixture_plan_text("mig01a", history_with_cont, status="approved")
        with tempfile.TemporaryDirectory() as tmpdir:
            tmproot = Path(tmpdir)
            pending_dir = tmproot / ".aw" / "records" / "plans" / "pending"
            pending_dir.mkdir(parents=True, exist_ok=True)
            (pending_dir / "20260901-demo-01-mig01a-cont.ipd.md").write_text(
                plan_text, encoding="utf-8"
            )
            self.assertEqual(
                ce.check_lifecycle_transitions(tmproot, include_untracked=True), []
            )

    def test_history_section_bullets_ipd_lint_and_matching_history(self) -> None:
        text = (
            "# IPD: Sample\n"  # line 1
            "\n"  # line 2
            "```markdown\n"  # line 3
            "## Workflow history\n"  # line 4
            "- 2026-01-01 approved (aw set): fenced before real\n"  # line 5
            "```\n"  # line 6
            "\n"  # line 7
            "## Workflow history\n"  # line 8
            "- 2026-11-24 approved (aw ipd set): status set to approved\n"  # line 9
            "```text\n"  # line 10
            "- 2026-11-20 fake (aw set): fenced inside history\n"  # line 11
            "## Fake heading inside fence\n"  # line 12
            "```\n"  # line 13
            "  - nested bullet\n"  # line 14
            "- 2026-11-23 draft (author): created\n"  # line 15
            "\n"  # line 16
            "## Goal\n"  # line 17
            "- goal bullet outside history\n"  # line 18
        )
        lines = artifact_meta.history_section_lines(text)
        self.assertEqual(
            lines,
            [
                (9, "- 2026-11-24 approved (aw ipd set): status set to approved"),
                (14, "  - nested bullet"),
                (15, "- 2026-11-23 draft (author): created"),
            ],
        )

        doc = ipd_lint.parse(text)
        self.assertEqual(doc.history_lines, lines)
        self.assertTrue(ce._has_matching_history_line(text, "approved"))
        self.assertFalse(ce._has_matching_history_line(text, "executed"))
        self.assertFalse(ce._has_matching_history_line(text, "fake"))

        fenced_only = (
            "# IPD: Fenced Only\n\n"
            "```markdown\n"
            "## Workflow history\n"
            "- 2026-11-24 approved (aw set): fenced example only\n"
            "```\n"
        )
        self.assertFalse(ce._has_matching_history_line(fenced_only, "approved"))
        self.assertFalse(ce._has_matching_history_line("", "approved"))
        self.assertFalse(ce._has_matching_history_line(None, "approved"))

    def test_has_matching_history_row_structured_legacy_and_edges(self) -> None:
        self.assertTrue(
            ce._has_matching_history_row(
                [{"op": "transition", "from": "reviewed", "to": "Approved"}],
                "approved",
            )
        )
        self.assertTrue(
            ce._has_matching_history_row(
                [{"op": "create", "fields": {"status": "draft"}}],
                "DRAFT",
            )
        )
        self.assertTrue(
            ce._has_matching_history_row(
                [{"op": "legacy", "line": "- 2026-11-17 draft: real-record"}],
                "draft",
            )
        )
        self.assertTrue(
            ce._has_matching_history_row(
                [{"line": "- 2026-11-24 EXECUTED (agent): completed"}],
                "executed",
            )
        )
        self.assertFalse(
            ce._has_matching_history_row(
                [
                    {"op": "note", "message": "approved"},
                    {"op": "same-status", "to": "approved"},
                    {"op": "transition", "from": "draft", "to": "to-review"},
                    {"line": "- 2026-11-24 note: approved in message only"},
                ],
                "approved",
            )
        )
        self.assertFalse(
            ce._has_matching_history_row(
                [
                    {"op": "transition", "to": ""},
                    {"op": "create", "fields": {"status": ""}},
                ],
                "",
            )
        )
        self.assertFalse(
            ce._has_matching_history_row(
                [{"op": "transition", "to": "approved"}],
                "   ",
            )
        )
        self.assertFalse(ce._has_matching_history_row([], "approved"))

    def test_ipd_lint_legacy_history_shim_retired(self) -> None:
        self.assertFalse(hasattr(ipd_lint, "_HISTORY_LINE_RE"))
        self.assertFalse(hasattr(ipd_lint, "_LegacyHistoryLineMatcher"))
        self.assertFalse(hasattr(ipd_lint, "_history_line_status_token"))

    def test_backlog_validate_item_distinct_history_empty_details(self) -> None:
        p = Path(".aw/records/backlog/open/20261124-demo-01-bk9001-sample.backlog.md")
        header = (
            "# Backlog: Sample item\n\n"
            "- Id: bk9001\n"
            "- Status: open\n"
            "- Set: demo\n"
            "- Priority: high\n"
            "- Work-Kind: feature\n"
            "- Summary: Sample item\n"
        )
        ok_text = (
            header + "\n## Workflow history\n"
            "- 2026-11-24 created (aw backlog): initial\n\n"
            "## Detail\nProse.\n"
        )
        self.assertEqual(
            [
                d
                for d in backlog.validate_item(p, ok_text)
                if d.rule == "backlog.history-empty"
            ],
            [],
        )

        empty_heading_text = (
            header + "\n## Workflow history\n"
            "  - 2026-11-24 created (aw backlog): indented only\n"
        )
        drifts_empty = [
            d
            for d in backlog.validate_item(p, empty_heading_text)
            if d.rule == "backlog.history-empty"
        ]
        self.assertEqual(len(drifts_empty), 1)
        self.assertIn("heading present but no column-zero", drifts_empty[0].detail)

        no_heading_text = (
            header
            + "\n```markdown\n## Workflow history\n- 2026-11-24 created (aw backlog): fenced\n```\n"
        )
        drifts_missing = [
            d
            for d in backlog.validate_item(p, no_heading_text)
            if d.rule == "backlog.history-empty"
        ]
        self.assertEqual(len(drifts_missing), 1)
        self.assertIn("no ## Workflow history heading", drifts_missing[0].detail)
        self.assertNotEqual(drifts_missing[0].detail, drifts_empty[0].detail)

    def test_releases_parse_release_strips_bullet_prefix(self) -> None:
        rel_text = (
            "# Release: v1.2.3\n\n"
            "- Id: rel123\n"
            "- Version: v1.2.3\n"
            "- Status: planned\n"
            "- Summary: Release summary\n\n"
            "## Workflow history\n"
            "- 2026-11-24 planned (aw releases): created\n"
            "  - nested detail\n"
            "```markdown\n"
            "- 2026-11-20 fenced (aw releases): ignored\n"
            "```\n\n"
            "## Notes\n"
            "- trailing note bullet\n"
        )
        rec = releases.parse_release(
            Path("20261124-rel-01-rel123-v1-2-3.release.md"), rel_text
        )
        self.assertEqual(
            rec.history,
            ("2026-11-24 planned (aw releases): created", "nested detail"),
        )

    def test_specs_validate_spec_history_presence(self) -> None:
        p = Path(".aw/records/specs/20261124-sp9001-01-sp9001-demo.spec.md")
        header = (
            "# Spec: Demo spec\n\n"
            "- Date: 2026-11-24\n"
            "- Id: sp9001\n"
            "- Status: draft\n"
        )
        good = (
            header + "\n## Workflow history\n"
            "- 2026-11-24 draft (aw specs): created\n"
        )
        self.assertEqual(
            [
                d
                for d in specs.validate_spec(p, good)
                if d.rule == "attention.history-missing"
            ],
            [],
        )

        empty_hist = header + "\n## Workflow history\n"
        drifts = [
            d
            for d in specs.validate_spec(p, empty_hist)
            if d.rule == "attention.history-missing"
        ]
        self.assertEqual(len(drifts), 1)

    def test_check_spec_test_citations_normative_vs_history_exemption(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            (repo / "tests").mkdir(parents=True, exist_ok=True)
            spec_path = (
                repo
                / ".aw"
                / "records"
                / "specs"
                / "20261124-sp9002-01-sp9002-cite.spec.md"
            )

            # Nonexistent citation only in Workflow history is exempt
            exempt_text = (
                "# Spec\n\n- Id: sp9002\n- Status: draft\n\n"
                "## Goal\nNo test citations here.\n\n"
                "## Workflow history\n"
                "- 2026-11-24 draft (author): verified tests/test_deleted_history_only.py\n"
            )
            self.assertEqual(
                ce.check_spec_test_citations_for_text(repo, spec_path, exempt_text), []
            )

            # Nonexistent citation in normative body after a fenced heading STILL fires
            fenced_then_body = (
                "# Spec\n\n- Id: sp9002\n- Status: draft\n\n"
                "```markdown\n"
                "## Workflow history\n"
                "- 2026-11-24 note (author): example\n"
                "```\n\n"
                "## Acceptance\nGuarded by tests/test_missing_normative_wgn3bl.py.\n\n"
                "## Workflow history\n"
                "- 2026-11-24 draft (author): created\n"
            )
            drifts = ce.check_spec_test_citations_for_text(
                repo, spec_path, fenced_then_body
            )
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.test-citation-dangling")
            self.assertIn("tests/test_missing_normative_wgn3bl.py", drifts[0].detail)

    def test_migrations_chain_repo_has_legacy_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            plans_dir = repo / ".aw" / "records" / "plans" / "pending"
            plans_dir.mkdir(parents=True, exist_ok=True)
            plan_path = plans_dir / "20261124-demo-01-mig901-v2.ipd.md"

            # Valid v2 mirror whose only Workflow history heading is inside a fence -> NOT legacy
            plan_path.write_text(
                "---\nid: mig901\nstatus: draft\n---\n\n"
                "# Plan\n\n"
                "```markdown\n"
                "## Workflow history\n"
                "- 2026-11-24 draft (author): fenced example\n"
                "```\n",
                encoding="utf-8",
            )
            self.assertFalse(migrations_chain.repo_has_legacy_records(repo))

            # Valid v2 mirror that still carries an unfenced Workflow history heading -> legacy
            plan_path.write_text(
                "---\nid: mig901\nstatus: draft\n---\n\n"
                "# Plan\n\n"
                "## Workflow history\n"
                "- 2026-11-24 draft (author): legacy inline section\n",
                encoding="utf-8",
            )
            self.assertTrue(migrations_chain.repo_has_legacy_records(repo))

    def test_plan_status_event_groups_from_history_same_day_and_clock_skew(
        self,
    ) -> None:
        events = [
            {
                "seq": 1,
                "op": "create",
                "at": "2026-12-10T09:00:00+00:00",
                "actor": {"tool": "aw ipd scaffold"},
                "fields": {"status": "draft"},
            },
            {
                "seq": 2,
                "op": "transition",
                "at": "2026-12-10T09:05:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "draft",
                "to": "to-review",
            },
            {
                "seq": 3,
                "op": "transition",
                "at": "2026-12-09T23:55:00+00:00",  # clock skew: earlier date on later seq
                "actor": {"model": "reviewer-model"},
                "from": "to-review",
                "to": "reviewed",
            },
            {
                "seq": 4,
                "op": "transition",
                "at": "2026-12-10T09:10:00+00:00",
                "actor": {"host": "agy"},
                "from": "reviewed",
                "to": "approved",
            },
        ]
        groups = il._plan_status_event_groups_from_history(events)
        self.assertEqual(
            groups,
            [
                ("2026-12-10", [("draft", "aw ipd scaffold")], True),
                ("2026-12-10", [("to-review", "aw set")], True),
                ("2026-12-09", [("reviewed", "reviewer-model")], True),
                ("2026-12-10", [("approved", "agy")], True),
            ],
        )

    def test_plan_status_event_groups_from_history_migrated_cutover_and_sidecar(
        self,
    ) -> None:
        events = [
            {
                "seq": 0,
                "op": "checkpoint",
                "at": "2026-12-03T00:00:00Z",
                "actor": {"tool": "aw migrate metadata"},
                "fields": {"status": "reviewed"},
            },
            {
                "seq": 1,
                "op": "legacy",
                "source": "history",
                "at": "2026-12-03T00:00:00Z",
                "observed_day": "2026-11-16",
                "line": "- 2026-11-16 reviewed (aw set): reviewed",
            },
            {
                "seq": 2,
                "op": "legacy",
                "source": "history",
                "at": "2026-12-03T00:00:00Z",
                "observed_day": "2026-11-14",
                "line": "- 2026-11-14 draft (author): created",
            },
            {
                "seq": 3,
                "op": "legacy",
                "source": "sidecar",
                "at": "2026-12-03T00:00:00Z",
                "line": "- 2026-11-17 executed (sidecar): must be ignored",
            },
            {
                "seq": 4,
                "op": "transition",
                "at": "2026-12-04T10:00:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "reviewed",
                "to": "approved",
            },
        ]
        groups = il._plan_status_event_groups_from_history(events)
        self.assertEqual(
            groups,
            [
                ("2026-11-14", [("draft", "author")], True),
                ("2026-11-16", [("reviewed", "aw set")], True),
                ("2026-12-04", [("approved", "aw set")], True),
            ],
        )

    def test_plan_status_event_groups_from_history_checkpoint_without_legacy(
        self,
    ) -> None:
        events = [
            {
                "seq": 0,
                "op": "checkpoint",
                "at": "2026-12-03T00:00:00Z",
                "actor": {"tool": "aw migrate metadata"},
                "fields": {"status": "reviewed"},
            },
            {
                "seq": 1,
                "op": "transition",
                "at": "2026-12-04T10:00:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "reviewed",
                "to": "approved",
            },
        ]
        groups = il._plan_status_event_groups_from_history(events)
        self.assertEqual(
            groups,
            [
                ("2026-12-03", [("reviewed", "aw migrate metadata")], True),
                ("2026-12-04", [("approved", "aw set")], True),
            ],
        )

    def test_plan_status_event_groups_from_history_payload_line_and_non_status_ops(
        self,
    ) -> None:
        events = [
            {
                "seq": 1,
                "op": "legacy",
                "at": "2026-11-01T00:00:00Z",
                "payload": {"line": "- 2026-11-01 draft (tester): created"},
            },
            {
                "seq": 2,
                "op": "note",
                "at": "2026-11-02T00:00:00Z",
                "actor": {"tool": "aw set"},
                "message": "note only",
            },
            {
                "seq": 3,
                "op": "set",
                "at": "2026-11-02T00:01:00Z",
                "actor": {"tool": "aw set"},
                "fields": {"priority": "high"},
            },
            {
                "seq": 4,
                "op": "review",
                "at": "2026-11-02T00:02:00Z",
                "actor": {"tool": "aw meta log-review"},
                "verdict": "APPROVE",
            },
            {
                "seq": 5,
                "op": "coverage",
                "at": "2026-11-02T00:03:00Z",
                "actor": {"tool": "aw oc run"},
            },
            {
                "seq": 6,
                "op": "transition",
                "observed_day": "2026-11-03",
                "actor": "manual-actor",
                "from": "draft",
                "to": "to-review",
            },
        ]
        groups = il._plan_status_event_groups_from_history(events)
        self.assertEqual(
            groups,
            [
                ("2026-11-01", [("draft", "tester")], True),
                ("2026-11-03", [("to-review", "manual-actor")], True),
            ],
        )

    def test_plan_status_event_groups_from_history_collapsed_legacy_seeds_from_status(
        self,
    ) -> None:
        collapsed_only = [
            {
                "seq": 0,
                "op": "checkpoint",
                "at": "2026-12-03T00:00:00Z",
                "actor": {"tool": "aw migrate metadata"},
                "fields": {"status": "approved"},
            },
            {
                "seq": 1,
                "op": "legacy",
                "source": "history",
                "at": "2026-12-03T00:00:00Z",
                "line": "- 2026-09-02 approved (agent): ok",
            },
            {
                "seq": 2,
                "op": "legacy",
                "source": "history",
                "at": "2026-12-03T00:00:00Z",
                "line": "- 2026-09-02 draft (agent): ok",
            },
        ]
        groups_only = il._plan_status_event_groups_from_history(collapsed_only)
        self.assertEqual(len(groups_only), 1)
        self.assertEqual(groups_only[0][0], "2026-09-02")
        self.assertFalse(groups_only[0][2])

        # Followed by a single post-cutover unauthorized terminal transition:
        # from_status ("approved") must be seeded before to_status ("executed") so
        # _walk_plan_lifecycle_history validates rather than skipping under unvalidated=True.
        with_post_cutover = list(collapsed_only) + [
            {
                "seq": 3,
                "op": "transition",
                "at": "2026-12-04T12:00:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "approved",
                "to": "executed",
            }
        ]
        groups_post = il._plan_status_event_groups_from_history(with_post_cutover)
        self.assertEqual(
            groups_post,
            [
                ("2026-09-02", [("approved", "agent"), ("draft", "agent")], False),
                ("2026-12-04", [("approved", "")], True),
                ("2026-12-04", [("executed", "aw set")], True),
            ],
        )

        # End-to-end verification that check_lifecycle_transitions catches the
        # post-cutover unauthorized terminal transition after collapsed legacy history.
        id6 = "s2c001"
        rel = f"plans/pending/20261210-demo-01-{id6}-schema2.ipd.md"
        full_events = [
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
                    "title": "Collapsed legacy plus post-cutover terminal",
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
                "line": "- 2026-09-02 draft (agent): ok",
            },
            {
                "v": 1,
                "seq": 3,
                "append": 3,
                "op": "transition",
                "at": "2026-12-04T12:00:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "approved",
                "to": "executed",
            },
            {
                "v": 1,
                "seq": 4,
                "append": 3,
                "op": "finalize",
                "at": "2026-12-04T12:00:00+00:00",
                "actor": {"tool": "aw set"},
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            self._write_schema2_pending_plan(repo, id6, "executed", full_events)
            drifts = ce.check_lifecycle_transitions(repo, include_untracked=True)
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.lifecycle-transition-invalid")
            self.assertIn("unauthorized terminal transition", drifts[0].detail)

    def _write_schema2_pending_plan(
        self,
        repo: Path,
        id6: str,
        status: str,
        events: list[dict[str, Any]],
        *,
        extra_body: str = "",
    ) -> Path:
        (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "config" / "project.json").write_text(
            '{"metadata_schema": 2}\n', encoding="utf-8"
        )
        pending_dir = repo / ".aw" / "records" / "plans" / "pending"
        pending_dir.mkdir(parents=True, exist_ok=True)
        meta_dir = repo / ".aw" / "records" / "meta"
        meta_dir.mkdir(parents=True, exist_ok=True)
        filename = f"20261210-demo-01-{id6}-schema2.ipd.md"
        plan_path = pending_dir / filename
        plan_text = (
            f"---\nid: {id6}\nstatus: {status}\n---\n\n"
            f"# IPD: Schema-2 fixture {id6}\n\n"
            "## Goal\nVerify schema-2 lifecycle history reading.\n"
            f"{extra_body}"
        )
        plan_path.write_text(plan_text, encoding="utf-8")
        meta_path = meta_dir / f"{id6}.jsonl"
        meta_path.write_text(
            "\n".join(json.dumps(ev, sort_keys=True) for ev in events) + "\n",
            encoding="utf-8",
        )
        return plan_path

    def test_schema2_check_lifecycle_transitions_same_utc_day_valid(self) -> None:
        id6 = "s2v001"
        rel = f"plans/pending/20261210-demo-01-{id6}-schema2.ipd.md"
        events = [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "op": "create",
                "at": "2026-12-10T09:00:00+00:00",
                "actor": {"tool": "aw ipd scaffold"},
                "path": rel,
                "fields": {
                    "id": id6,
                    "type": "ipd",
                    "status": "draft",
                    "title": "Valid same-day schema-2",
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
                "at": "2026-12-10T09:05:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "draft",
                "to": "to-review",
            },
            {
                "v": 1,
                "seq": 3,
                "append": 3,
                "op": "transition",
                "at": "2026-12-10T09:10:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "to-review",
                "to": "reviewed",
            },
            {
                "v": 1,
                "seq": 4,
                "append": 4,
                "op": "transition",
                "at": "2026-12-10T09:15:00+00:00",
                "actor": {"tool": "aw set"},
                "by_human": True,
                "from": "reviewed",
                "to": "approved",
            },
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            self._write_schema2_pending_plan(repo, id6, "approved", events)
            self.assertEqual(
                ce.check_lifecycle_transitions(repo, include_untracked=True), []
            )

    def test_schema2_check_lifecycle_transitions_unauthorized_terminal(self) -> None:
        id6 = "s2u001"
        rel = f"plans/pending/20261210-demo-01-{id6}-schema2.ipd.md"
        events = [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "op": "create",
                "at": "2026-12-10T09:00:00+00:00",
                "actor": {"tool": "aw ipd scaffold"},
                "path": rel,
                "fields": {
                    "id": id6,
                    "type": "ipd",
                    "status": "draft",
                    "title": "Unauthorized terminal",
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
                "at": "2026-12-10T09:05:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "draft",
                "to": "reviewed",
            },
            {
                "v": 1,
                "seq": 3,
                "append": 3,
                "op": "transition",
                "at": "2026-12-10T09:10:00+00:00",
                "actor": {"tool": "aw set"},
                "by_human": True,
                "from": "reviewed",
                "to": "approved",
            },
            {
                "v": 1,
                "seq": 4,
                "append": 4,
                "op": "transition",
                "at": "2026-12-10T09:15:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "approved",
                "to": "executed",
            },
            {
                "v": 1,
                "seq": 5,
                "append": 4,
                "op": "finalize",
                "at": "2026-12-10T09:15:00+00:00",
                "actor": {"tool": "aw set"},
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            self._write_schema2_pending_plan(repo, id6, "executed", events)
            drifts = ce.check_lifecycle_transitions(repo, include_untracked=True)
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.lifecycle-transition-invalid")
            self.assertIn("unauthorized terminal transition", drifts[0].detail)

    def test_schema2_check_lifecycle_transitions_replay_rejected_illegal_transition(
        self,
    ) -> None:
        id6 = "s2r001"
        rel = f"plans/pending/20261210-demo-01-{id6}-schema2.ipd.md"
        events = [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "op": "create",
                "at": "2026-12-10T09:00:00+00:00",
                "actor": {"tool": "aw ipd scaffold"},
                "path": rel,
                "fields": {
                    "id": id6,
                    "type": "ipd",
                    "status": "draft",
                    "title": "Tampered illegal transition",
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
                "at": "2026-12-10T09:05:00+00:00",
                "actor": {"tool": "aw ipd finalize"},
                "from": "draft",
                "to": "executed",
            },
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            self._write_schema2_pending_plan(repo, id6, "executed", events)
            drifts = ce.check_lifecycle_transitions(repo, include_untracked=True)
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.lifecycle-transition-invalid")
            self.assertIn("illegal-transition:", drifts[0].observed)

        # Also verify transition-from-mismatch replay rejection surfaces check.lifecycle-transition-invalid
        id6_m = "s2r002"
        rel_m = f"plans/pending/20261210-demo-01-{id6_m}-schema2.ipd.md"
        mismatch_events = [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "op": "create",
                "at": "2026-12-10T09:00:00+00:00",
                "actor": {"tool": "aw ipd scaffold"},
                "path": rel_m,
                "fields": {
                    "id": id6_m,
                    "type": "ipd",
                    "status": "draft",
                    "title": "Tampered from mismatch",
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
                "at": "2026-12-10T09:05:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "reviewed",
                "to": "approved",
            },
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            self._write_schema2_pending_plan(repo, id6_m, "approved", mismatch_events)
            drifts = ce.check_lifecycle_transitions(repo, include_untracked=True)
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.lifecycle-transition-invalid")
            self.assertIn("transition-from-mismatch:", drifts[0].observed)

    def test_schema2_check_lifecycle_transitions_migrated_illegal_legacy_history(
        self,
    ) -> None:
        id6 = "s2m001"
        rel = f"plans/pending/20261210-demo-01-{id6}-schema2.ipd.md"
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
                    "status": "draft",
                    "title": "Migrated illegal legacy",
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
                "observed_day": "2026-09-01",
                "at": "2026-12-03T00:00:00Z",
                "actor": {"tool": "aw migrate metadata"},
                "position": 0,
                "ordering_confidence": "unknown",
                "line": "- 2026-09-01 reviewed (agent): ok",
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
                "line": "- 2026-09-02 executed (aw ipd finalize): ok",
            },
            {
                "v": 1,
                "seq": 3,
                "append": 0,
                "op": "legacy",
                "source": "history",
                "observed_day": "2026-09-03",
                "at": "2026-12-03T00:00:00Z",
                "actor": {"tool": "aw migrate metadata"},
                "position": 2,
                "ordering_confidence": "unknown",
                "line": "- 2026-09-03 draft (agent): ok",
            },
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            self._write_schema2_pending_plan(repo, id6, "draft", events)
            drifts = ce.check_lifecycle_transitions(repo, include_untracked=True)
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.lifecycle-transition-invalid")
            self.assertIn("'executed' -> 'draft'", drifts[0].detail)

    def test_schema2_single_owner_authority_and_inline_history_ignored(self) -> None:
        id6 = "s2a001"
        rel = f"plans/pending/20261210-demo-01-{id6}-schema2.ipd.md"
        valid_events = [
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "op": "create",
                "at": "2026-12-10T09:00:00+00:00",
                "actor": {"tool": "aw ipd scaffold"},
                "path": rel,
                "fields": {
                    "id": id6,
                    "type": "ipd",
                    "status": "draft",
                    "title": "Single owner authority",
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
                "at": "2026-12-10T09:05:00+00:00",
                "actor": {"tool": "aw set"},
                "from": "draft",
                "to": "to-review",
            },
        ]
        bogus_inline = (
            "\n## Workflow history\n\n"
            "- 2026-09-01 reviewed (agent): ok\n"
            "- 2026-09-02 executed (aw ipd finalize): ok\n"
            "- 2026-09-03 draft (agent): bogus inline backward jump\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            repo = Path(tmpdir)
            self._write_schema2_pending_plan(
                repo, id6, "to-review", valid_events, extra_body=bogus_inline
            )
            # Log-backed schema-2 plan ignores bogus inline ## Workflow history
            self.assertEqual(
                ce.check_lifecycle_transitions(repo, include_untracked=True), []
            )

            # Monkeypatching artifact_meta.history governs check_lifecycle_transitions (AC-1)
            injected_events = [
                {
                    "seq": 1,
                    "op": "create",
                    "at": "2026-12-10T09:00:00+00:00",
                    "actor": {"tool": "aw ipd scaffold"},
                    "fields": {"status": "approved"},
                },
                {
                    "seq": 2,
                    "op": "transition",
                    "at": "2026-12-10T09:05:00+00:00",
                    "actor": {"tool": "aw set"},
                    "from": "approved",
                    "to": "executed",
                },
            ]
            with mock.patch.object(
                artifact_meta, "history", return_value=injected_events
            ) as patched_history:
                drifts = ce.check_lifecycle_transitions(repo, include_untracked=True)
            patched_history.assert_called()
            self.assertEqual(len(drifts), 1)
            self.assertEqual(drifts[0].rule, "check.lifecycle-transition-invalid")
            self.assertIn("unauthorized terminal transition", drifts[0].detail)


if __name__ == "__main__":
    unittest.main()
