"""Outcome tests for bounding Blocks-Release readers and writers to the metadata region.

Covers IPD 81hoj-war85 (E-01 through E-08):
- Bounded Blocks-Release read through artifact_meta.read_text (loose value)
- Bidirectional display divergence resolved between aw set and aw attention
- Setter spellings (positional and flag) write byte-identical front matter
- Plans with body-only gate bullet excluded from releases.get_release_blockers
- The Blocks-Release write through artifact_meta bounds strip to metadata region, preserving body
- Fixture regression guard for get_release_blockers, sentinel count, check_blocks_release
- Removal with '-' strips only front-matter gate bullet, preserving body quotes
- ipd_lint board and check_engine release gate consistency bounded to metadata region

Tests behavioral outcomes and contracts only; no source inspection or AST (P16).
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from agent_workflows import (
    artifact_meta,
    attention,
    backlog,
    check_engine,
    ipd_lint,
    releases,
    status_set,
)
from tests.record_builder import RecordBuilder, assert_field, assert_no_field


def _loose_blocks_release(text: str) -> str | None:
    """The metadata-region Blocks-Release value `artifact_meta.read_text` reads, or None."""
    return artifact_meta.read_loose_blocks_release(text)


class TestBlocksReleaseReaderBounding(unittest.TestCase):
    """Behavioral outcome tests for metadata-bounded Blocks-Release readers/writers."""

    def test_loose_blocks_release_cases(self) -> None:
        """E-01 / V-01: artifact_meta.read_text's loose Blocks-Release on distinct text shapes."""
        # Case 1: Declaring in legacy bullet front matter (rule 3: subject is legacy bullet dialect)
        text_fm = (
            "# Plan Title\n\n"
            "- Id: ppp111\n"
            "- Status: draft\n"
            "- Blocks-Release: next\n\n"
            "## Description\n"
            "Body here.\n"
        )
        self.assertEqual(_loose_blocks_release(text_fm), "next")

        # Case 2: Only gate bullet sits below ## Workflow history
        text_body = (
            "# Plan Title\n\n"
            "- Id: ppp222\n"
            "- Status: draft\n\n"
            "## Workflow history\n\n"
            "- 2026-10-01 created: - Blocks-Release: next\n"
        )
        self.assertIsNone(_loose_blocks_release(text_body))

        # Case 3: YAML-fenced research doc with quoted bullet in body
        text_yaml = RecordBuilder().research(
            id6="rrr333",
            status="active",
            body="\n# Research Document\n\nHere is a quote:\n- Blocks-Release: next\n",
            text_only=True,
        )
        self.assertIsNone(_loose_blocks_release(text_yaml))

        # Anchored case from F-12: trailing content on legacy bullet gate line (rule 3)
        text_trailing = (
            "# Backlog\n\n"
            "- Id: ppp333\n"
            "- Status: open\n"
            "- Set: demo\n"
            "- Blocks-Release: next                  - Set: demo\n"
        )
        self.assertIsNone(_loose_blocks_release(text_trailing))

    def test_bidirectional_display_divergence(self) -> None:
        """E-08(a) / V-02: aw set line and aw attention agree in body-quoted and real gate cases."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            releases.create_release(root, "2.0.0", "first release")

            # Item 1: Body-quoted item
            RecordBuilder(root).backlog(
                id6="zzz999",
                status="open",
                disposition="open",
                when="2026-10-01",
                set="testset",
                priority="low",
                work_kind="bug",
                summary="Demo item",
                body="## Notes\n\n- Blocks-Release: next\n",
                history=["- 2026-10-01 created: note"],
            )

            # Item 2: Real metadata gate item
            RecordBuilder(root).backlog(
                id6="www555",
                status="open",
                disposition="open",
                when="2026-10-01",
                blocks_release="next",
                set="testset",
                priority="high",
                work_kind="bug",
                summary="Real gate item",
                history=["- 2026-10-01 created: note"],
            )

            # 1. Format status transition line for Item 1 (body-quoted)
            inv = status_set.inventory_all_artifacts(root)
            rec1 = status_set.match_selector("zzz999", inv, root)[0]
            line1 = status_set._format_status_transition_line(
                rec1, rec1.path, "graduated", status_set.Term(), dry_run=True
            )
            self.assertNotIn("[blocking]", line1)
            self.assertTrue(line1.startswith("-    ") or line1.startswith("-  "))
            self.assertFalse(line1.startswith("- >"))

            # Check aw attention --format json for Item 1
            items, drift = attention.scan(root)
            json_str = attention.render_json(items, drift)
            payload = json.loads(json_str)
            item1_data = next(it for it in payload["items"] if it["id"] == "zzz999")
            self.assertIsNone(item1_data["blocks_release"])

            # 2. Format status transition line for Item 2 (real metadata gate)
            rec2 = status_set.match_selector("www555", inv, root)[0]
            line2 = status_set._format_status_transition_line(
                rec2, rec2.path, "graduated", status_set.Term(), dry_run=True
            )
            self.assertIn("[blocking]", line2)
            self.assertIn(">", line2)

            # Check aw attention --format json for Item 2
            item2_data = next(it for it in payload["items"] if it["id"] == "www555")
            self.assertEqual(item2_data["blocks_release"], "next")

    def test_setter_spellings_byte_identical_with_body_quote(self) -> None:
        """E-08(b) / V-03: both setter spellings write identical mirror, body, and log state."""

        def make_repo():
            td = tempfile.TemporaryDirectory()
            root = Path(td.name)
            releases.create_release(root, "2.0.0", "planned release")
            RecordBuilder(root).backlog(
                id6="bbb111",
                status="open",
                disposition="open",
                when="2026-10-01",
                set="testset",
                priority="high",
                work_kind="bug",
                summary="Fix bug",
                body="## Notes\n\n- Blocks-Release: next\n",
                history=["- 2026-10-01 created (aw backlog): Fix bug"],
            )
            return td, root

        td1, root1 = make_repo()
        td2, root2 = make_repo()
        try:
            # Spelling 1: positional aw set blocked
            args1 = argparse.Namespace(
                gate_kind="decision", gate_ref="D100", dry_run=False, yes=True
            )
            ret1 = status_set.run_set_command(
                ["blocked", "bbb111"], repo_root=root1, args=args1
            )
            self.assertEqual(ret1, 0)

            # Spelling 2: flag aw backlog set --status blocked
            parser = argparse.ArgumentParser()
            parser.add_argument("--status", default=None)
            parser.add_argument("--gate-kind", default=None)
            parser.add_argument("--gate-ref", default=None)
            parser.add_argument("args", nargs="*")
            parser.add_argument("--dir", default=None)
            parser.add_argument("--message", default="")
            parser.add_argument("--allow-terminal-reopen", action="store_true")
            parser.add_argument("--blocks-release", default=None)
            parser.add_argument("--release-exempt-kind", default=None)
            parser.add_argument("--release-exempt-ref", default=None)
            parser.add_argument("--evidence", default=None)
            parser.add_argument("--graduated-to", default=None)
            parser.add_argument("--work-kind", default=None)
            parser.add_argument("--priority", default=None)
            parser.add_argument("--dry-run", action="store_true")
            parser.add_argument("--yes", "-y", action="store_true")
            parser.add_argument("--rewrite-citations", action="store_true")
            parser.add_argument("--gate-dir", default=None)
            parser.add_argument("--lane-carrier-ref", default=None)
            parser.add_argument("--lane-carrier-path", default=None)

            args2 = parser.parse_args(
                [
                    "--status",
                    "blocked",
                    "--gate-kind",
                    "decision",
                    "--gate-ref",
                    "D100",
                    "bbb111",
                ]
            )
            args2.dir = str(root2)
            args2.path = "bbb111"
            ret2 = backlog.run_set(args2)
            self.assertEqual(ret2, 0)

            # Read both relocated files and their replayed log states
            file1 = list(
                (root1 / ".aw" / "records" / "backlog" / "blocked").glob("*.backlog.md")
            )[0]
            file2 = list(
                (root2 / ".aw" / "records" / "backlog" / "blocked").glob("*.backlog.md")
            )[0]

            self.assertEqual(
                file1.read_text(encoding="utf-8"),
                file2.read_text(encoding="utf-8"),
            )
            st1 = artifact_meta.read(
                "bbb111", project_context=artifact_meta.legacy_context(root1)
            )
            st2 = artifact_meta.read(
                "bbb111", project_context=artifact_meta.legacy_context(root2)
            )
            self.assertEqual(st1.status, st2.status)
            self.assertEqual(st1.fields, st2.fields)
            self.assertEqual(st1.fields.get("blocks_release"), "next")
        finally:
            td1.cleanup()
            td2.cleanup()

    def test_plan_with_body_only_bullet_absent_from_release_blockers(self) -> None:
        """E-08(c) / V-04: body-quoted plan absent from blockers; control plan present."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            releases.create_release(root, "2.0.0", "planned release")

            # Plan with body-only bullet
            RecordBuilder(root).plan(
                id6="ppp444",
                status="to-review",
                disposition="pending",
                when="2026-10-01",
                set="testset",
                order=1,
                body="## Goal\n\nBody quote:\n- Blocks-Release: next\n",
                history=["- 2026-10-01: created"],
            )

            # Control plan with metadata gate
            RecordBuilder(root).plan(
                id6="qqq555",
                status="to-review",
                disposition="pending",
                when="2026-10-01",
                set="testset",
                order=2,
                blocks_release="next",
                history=["- 2026-10-01: created"],
            )

            blockers = releases.get_release_blockers(root, "next")
            blocker_ids = {b["id"] for b in blockers}

            self.assertNotIn("ppp444", blocker_ids)
            self.assertIn("qqq555", blocker_ids)

    def test_set_blocks_release_write_preserves_body(self) -> None:
        """E-08(d) / V-07: the artifact_meta Blocks-Release write preserves body line while setting metadata."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            item_path = RecordBuilder(root).backlog(
                id6="bbb222",
                status="open",
                disposition="open",
                set="demo",
                body=(
                    "## Description\n"
                    "Example quoted configuration:\n"
                    "- Blocks-Release: next\n"
                    "End of example.\n"
                ),
            )
            original_text = item_path.read_text(encoding="utf-8")
            ctx = artifact_meta.legacy_context(root)

            artifact_meta.append(
                "bbb222",
                [{"op": "set", "fields": {"blocks_release": "next"}}],
                actor={"tool": "aw set"},
                project_context=ctx,
            )
            assert_field(item_path, "blocks_release", "next")
            updated_text = item_path.read_text(encoding="utf-8")
            self.assertEqual(updated_text, original_text)

            # Idempotent re-write leaves body byte-identical and value intact
            artifact_meta.append(
                "bbb222",
                [{"op": "set", "fields": {"blocks_release": "next"}}],
                actor={"tool": "aw set"},
                project_context=ctx,
            )
            assert_field(item_path, "blocks_release", "next")
            self.assertEqual(item_path.read_text(encoding="utf-8"), original_text)

            body_original = original_text.partition("## Description")[2]
            body_updated = updated_text.partition("## Description")[2]
            self.assertEqual(body_original, body_updated)

    def test_regression_guard_fixture_tree(self) -> None:
        """E-08(e) / V-05: fixture tree with gated and quoting records."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            releases.create_release(root, "2.0.0", "planned release")

            # Legitimate gated plan
            RecordBuilder(root).plan(
                id6="ggg111",
                status="to-review",
                disposition="pending",
                when="2026-10-01",
                set="testset",
                order=1,
                blocks_release="next",
                history=["- 2026-10-01: created"],
            )

            # Quoting plan quoting nonexistent release in body prose
            RecordBuilder(root).plan(
                id6="qqq222",
                status="to-review",
                disposition="pending",
                when="2026-10-01",
                set="testset",
                order=2,
                body="## Goal\n\n- Blocks-Release: nonexistent999\n",
                history=["- 2026-10-01: created"],
            )

            # get_release_blockers counts gated record and NOT quoting one
            blockers = releases.get_release_blockers(root, "next")
            self.assertEqual(len(blockers), 1)
            self.assertEqual(blockers[0]["id"], "ggg111")

            # count_blocks_release_sentinel counts only gated record
            sentinel_count = releases.count_blocks_release_sentinel(root)
            self.assertEqual(sentinel_count, 1)

            # check_blocks_release raises no dangling finding for quoting record
            findings = releases.check_blocks_release(root)
            self.assertEqual(findings, [])

    def test_set_blocks_release_write_remove_front_matter_only(self) -> None:
        """E-08(f) / V-07: unsetting Blocks-Release through artifact_meta clears log field while preserving body."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            item_path = RecordBuilder(root).backlog(
                id6="bbb333",
                status="open",
                disposition="open",
                blocks_release="next",
                set="demo",
                body=("## Description\nBody quote:\n- Blocks-Release: other_val\n"),
            )
            original_text = item_path.read_text(encoding="utf-8")
            ctx = artifact_meta.legacy_context(root)

            artifact_meta.append(
                "bbb333",
                [{"op": "unset", "fields": ["blocks_release"]}],
                actor={"tool": "aw set"},
                project_context=ctx,
            )
            assert_no_field(item_path, "blocks_release")
            removed_text = item_path.read_text(encoding="utf-8")
            self.assertIn("- Blocks-Release: other_val", removed_text)

            # Body remains byte-identical
            body_orig = original_text.partition("## Description")[2]
            body_rem = removed_text.partition("## Description")[2]
            self.assertEqual(body_orig, body_rem)

    def test_ipd_lint_board_bounding(self) -> None:
        """E-06 / V-06: ipd_lint board labels [blocking] only for metadata gate."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            p_body = RecordBuilder(root).plan(
                id6="ppp111",
                status="to-review",
                disposition="pending",
                when="2026-10-01",
                set="testset",
                order=1,
                body="## Goal\n\n- Blocks-Release: next\n",
                history=["- 2026-10-01: created"],
            )

            p_ctrl = RecordBuilder(root).plan(
                id6="ppp222",
                status="to-review",
                disposition="pending",
                when="2026-10-01",
                set="testset",
                order=2,
                blocks_release="next",
                history=["- 2026-10-01: created"],
            )

            args = argparse.Namespace(
                board=True,
                paths=[str(p_body), str(p_ctrl)],
                repo_root=root,
                dir=str(root),
                color=False,
                unfiltered=False,
            )

            buf = io.StringIO()
            old_stdout = sys.stdout
            sys.stdout = buf
            try:
                ipd_lint.run_lint(args)
            finally:
                sys.stdout = old_stdout

            output = buf.getvalue()
            # Find the row for each plan in the board output
            for line in output.splitlines():
                if "ppp111" in line:
                    self.assertNotIn("[blocking]", line)
                    self.assertFalse(line.startswith("- >"))
                elif "ppp222" in line:
                    self.assertIn("[blocking]", line)
                    self.assertIn(">", line)

    def test_check_release_gates_at_rest_bounding(self) -> None:
        """E-06 / V-06: at-rest arm of check_release_gate_consistency ignores body quote."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            releases.create_release(root, "2.0.0", "planned release")

            cfg_dir = root / ".aw" / "config"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"cutovers": {"release_gate_at_rest": "2026-10-01"}}),
                encoding="utf-8",
            )

            # Done item with body-quoted gate only
            RecordBuilder(root).backlog(
                id6="done01",
                status="done",
                disposition="done",
                when="2026-10-01",
                set="testset",
                priority="high",
                work_kind="bug",
                summary="Done item with body quote",
                body="## Notes\n\n- Blocks-Release: next\n",
                history=["- 2026-10-01 done: note"],
            )

            # Done item with real metadata gate and no handoff
            RecordBuilder(root).backlog(
                id6="done02",
                status="done",
                disposition="done",
                when="2026-10-01",
                blocks_release="next",
                set="testset",
                priority="high",
                work_kind="bug",
                summary="Done item with real gate",
                history=["- 2026-10-01 done: note"],
            )

            findings = check_engine.check_release_gate_consistency(root, at_rest=True)
            finding_locs = {f.location for f in findings}

            # item_body is NOT flagged because it carries no metadata gate
            self.assertFalse(any("done01" in loc for loc in finding_locs))
            # item_ctrl IS flagged because it was closed without handoff/satisfaction
            self.assertTrue(any("done02" in loc for loc in finding_locs))
