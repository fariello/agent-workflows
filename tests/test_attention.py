"""Tests for the read-only `aw attention` scanner (Set attnview, Order 03).

Stdlib unittest, zero deps. Verifies scan/classification, mapping, byte-determinism under varied
env, fail-closed --check with named violations, output safety, no-write invariant, and that the
existing per-tree checks are unaffected.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock
from typing import Any

import pytest

from agent_workflows import artifact_meta as _meta
from agent_workflows import attention as att
from agent_workflows import attention_contract as A
from agent_workflows import agent_schema
from agent_workflows import backlog as backlog_mod
from agent_workflows.artifact_core import Drift as core_Drift
from agent_workflows.migrations import chain as _chain
from tests.record_builder import RecordBuilder

# This repository's own root, for the few cases that legitimately measure the REAL corpus (the E-08
# parity assertion). Derived from this file's location so it is correct in a worktree/lane too.
REPO_ROOT = Path(__file__).resolve().parent.parent


def _mk_repo(tmp: Path):
    """Build a tiny tracked-tree repo: one clean spec, one plan, one research doc."""

    _chain.write_metadata_schema(tmp, 2)
    rb = RecordBuilder(tmp)
    rb.spec(
        id6="spc001",
        title="s",
        when="2026-08-08",
        set="s",
        order=1,
        slug="s",
        status="approved",
        author="t",
        history=["- 2026-08-08 draft (t): created."],
        body="## Body\n\nx",
    )
    rb.plan(
        title="p",
        when="2026-08-08",
        set="x",
        order=1,
        slug="p",
        status="draft",
        id6="abc123",
        history=["- 2026-08-08 draft (t): created."],
    )
    rb.research(
        id6="def456",
        when="2026-08-08",
        set="rset",
        order=0,
        slug="r",
        status="active",
        research_kind="survey",
        body="\n# r\n\n## Workflow history\n- 2026-08-08 draft (t): x.\n",
    )
    return tmp


class ScanTests(unittest.TestCase):
    def test_scan_classification_and_immutability(self):
        with tempfile.TemporaryDirectory() as d:
            root = _mk_repo(Path(d))
            items, drift = att.scan(root)
            self.assertEqual(drift, [], f"expected clean, got {drift}")
            by_tree = {it.tree: it for it in items}
            self.assertEqual(by_tree["specs"].attention_class, "ready")
            self.assertEqual(by_tree["plans"].attention_class, "ready")
            self.assertEqual(by_tree["research"].attention_class, "active")

            # setup_needed derives read-only, scan does not stamp .aw/
            fresh = Path(d) / "fresh"
            fresh.mkdir(parents=True, exist_ok=True)
            items_f, _ = att.scan(fresh)
            self.assertFalse((fresh / ".aw").exists(), "scan must not stamp .aw/")
            self.assertFalse(att.setup_needed(fresh))
            from agent_workflows import engine

            engine.write_setup_marker(fresh)
            self.assertTrue(att.setup_needed(fresh))

            # determinism across env
            out1 = att.render_json(items, drift)
            with mock.patch.dict(
                os.environ,
                {"TZ": "Asia/Kolkata", "LANG": "de_DE.UTF-8", "LC_ALL": "de_DE.UTF-8"},
            ):
                items2, drift2 = att.scan(root)
                out2 = att.render_json(items2, drift2)
            self.assertEqual(out1, out2)

            # writes nothing invariant
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            att.scan(root)
            att.run(
                argparse.Namespace(
                    dir=str(root), check=False, agent=False, format="json", all=False
                )
            )
            after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertEqual(set(before), set(after))

            # unclassified and violations
            RecordBuilder(root).spec(
                id6="bad001",
                title="bad",
                when="2026-08-08",
                set="bad001",
                order=1,
                slug="bad",
                history=["- 2026-08-08 x (t): y."],
                raw_fields={"Status": "frobnicated"},
            )
            odd = root / ".agents" / "docs" / "weird"
            odd.mkdir(parents=True)
            (odd / "z.md").write_text("hello\n", encoding="utf-8")
            items_v, drift_v = att.scan(root)
            rules = {x.rule for x in drift_v}
            self.assertIn("attention.unknown-status", rules)
            self.assertIn("attention.unclassified-tree", rules)

    def test_rendering_formats_and_check_gate(self):
        with tempfile.TemporaryDirectory() as d:
            root = _mk_repo(Path(d))
            items, drift = att.scan(root)
            obj = json.loads(att.render_json(items, drift))
            self.assertEqual(obj["schema_version"], att.SCHEMA_VERSION)
            self.assertEqual(obj["stranded_lanes"], [])
            self.assertTrue(obj["valid"])
            self.assertTrue(all("attention_class" in it for it in obj["items"]))

            # check fail closed on missing gate
            args = argparse.Namespace(
                dir=str(root), check=True, agent=False, format=None, all=False
            )
            with redirect_stdout(io.StringIO()):
                self.assertEqual(att.run(args), 0)

            RecordBuilder(root).spec(
                id6="bad002",
                title="bad",
                when="2026-08-08",
                set="bad002",
                order=1,
                slug="bad",
                status="deferred",
                history=["- 2026-08-08 x (t): y."],
            )
            args_bad = argparse.Namespace(
                dir=str(root), check=True, agent=True, format=None, all=False
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(att.run(args_bad), 1)
            self.assertIn("attention.gate-missing", buf.getvalue())

            # board hides done/parked by default
            RecordBuilder(root).spec(
                id6="don001",
                title="done",
                when="2026-08-08",
                set="don001",
                order=1,
                slug="done",
                status="implemented",
                history=["- 2026-08-08 x (t): y."],
            )
            items_d, drift_d = att.scan(root)
            self.assertIn(
                "hidden; use --all", att.render_board(items_d, drift_d, show_all=False)
            )
            self.assertNotIn(
                "hidden; use --all", att.render_board(items_d, drift_d, show_all=True)
            )

            # plain vs colored render
            from agent_workflows import term as T

            sample_items = [
                att.Item(
                    "i1",
                    ".agents/docs/research/r.md",
                    "research",
                    "active",
                    A.ACTIVE,
                    None,
                    None,
                ),
                att.Item(
                    "i2",
                    ".agents/docs/specs/s.md",
                    "specs",
                    "deferred",
                    A.BLOCKED,
                    {"kind": "artifact", "ref": "TODO.md"},
                    None,
                ),
            ]
            plain = att.render_board(sample_items, [], term=T.Term(color=False))
            self.assertIn("- [research] .agents/docs/research/r.md (active)", plain)
            self.assertNotIn("\033[", plain)

            colored = att.render_board(sample_items, [], term=T.Term(color=True))
            self.assertIn("\033[1;38;5;220mactive\033[0m", colored)
            self.assertIn("\033[38;5;208m\u26a0\ufe0e\033[0m", colored)
            self.assertNotIn("\u26a0\ufe0f", colored)


class StaleResearchReclassifyTests(unittest.TestCase):
    """IPD 80tig-rad41 E-02: attention no longer files finished/cited intake research under `ready`."""

    def test_stale_research_reclassification_and_class_of(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            builder = RecordBuilder(root)
            # RUN prompt-set: intake report in synthesized set -> stale/parked
            builder.research(
                set="runset",
                order=0,
                id6="prmpt2",
                slug="ask",
                status="reference",
                research_kind="research-prompt",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
            )
            builder.research(
                set="runset",
                order=1,
                id6="rcn001",
                slug="recon",
                status="reference",
                research_kind="reconciliation-report",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
            )
            builder.research(
                set="runset",
                order=2,
                id6="rprt01",
                slug="ans",
                status="todo",
                research_kind="research-report",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
                raw_fields={"status": "intake"},
            )
            # UNRUN prompt: statusless prompt -> ready
            builder.research(
                set="unrunset",
                order=0,
                id6="prmpt9",
                slug="ask",
                status=None,
                research_kind="research-prompt",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
            )
            # active doc -> active
            builder.research(
                set="liveset",
                order=0,
                id6="live01",
                slug="w",
                status="active",
                research_kind="notes",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
            )
            # cited by executed plan -> parked
            builder.research(
                set="solo",
                order=0,
                id6="solo11",
                slug="s",
                status="todo",
                research_kind="notes",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
                raw_fields={"status": "intake"},
            )
            builder.plan(
                id6="plnexe",
                set="set",
                order=1,
                title="Plan",
                when="2026-08-01",
                status="executed",
                disposition="executed",
                slug="x",
                body="Adopts RSCH-solo11.",
            )

            # legacy intake vs todo
            builder.research(
                set="s1",
                order=0,
                id6="todo01",
                slug="a",
                status="todo",
                research_kind="notes",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
            )
            builder.research(
                set="s2",
                order=0,
                id6="oldik0",
                slug="b",
                status="todo",
                research_kind="notes",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
                raw_fields={"status": "intake"},
            )

            items, drift = att.scan(root)
            self.assertFalse(
                [dd for dd in drift if dd.rule == "attention.unknown-status"]
            )
            by_id = {it.id: it for it in items if it.tree == "research"}
            self.assertEqual(by_id["rprt01"].attention_class, "parked")
            self.assertEqual(by_id["prmpt9"].attention_class, "ready")
            self.assertEqual(by_id["live01"].attention_class, "active")
            self.assertEqual(by_id["solo11"].attention_class, "parked")
            self.assertEqual(by_id["todo01"].attention_class, "ready")
            self.assertEqual(by_id["oldik0"].attention_class, "ready")
            self.assertEqual(by_id["oldik0"].native_status, "todo")

            self.assertEqual(A.class_of("research", "todo"), "ready")
            self.assertEqual(A.class_of("research", "active"), "active")
            self.assertEqual(A.class_of("research", "reference"), "done")
            self.assertEqual(A.class_of("research", "archive"), "parked")

    def test_prompt_pipeline_position_reclassification_and_shelf_precedence(self):
        """IPD 62pin-xan53 E-08: unrun statusless -> READY, partial statusless -> ACTIVE, archive in partial set -> PARKED."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            builder = RecordBuilder(root)
            # 1. Unrun statusless prompt -> READY
            builder.research(
                set="unrunset",
                order=0,
                id6="prm001",
                slug="ask-unrun",
                status=None,
                research_kind="research-prompt",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
            )

            # 2. Partial statusless prompt -> ACTIVE
            builder.research(
                set="partset",
                order=0,
                id6="prm002",
                slug="ask-partial",
                status=None,
                research_kind="research-prompt",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
            )
            builder.research(
                set="partset",
                order=1,
                id6="rpt002",
                slug="ans-partial",
                status="todo",
                research_kind="research-report",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
            )

            # 3. Archive prompt in a partial set -> PARKED (shelf outranks position, regression guard for F-9)
            builder.research(
                set="archset",
                order=0,
                id6="prm003",
                slug="ask-archive",
                status="archive",
                research_kind="research-prompt",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
            )
            builder.research(
                set="archset",
                order=1,
                id6="rpt003",
                slug="ans-archive",
                status="todo",
                research_kind="research-report",
                outcome="none-yet",
                when="2026-08-01",
                topic=["t"],
                summary="s",
            )

            items, drift = att.scan(root)
            self.assertFalse(
                [dd for dd in drift if dd.rule == "attention.unknown-status"]
            )
            by_id = {it.id: it for it in items if it.tree == "research"}
            self.assertEqual(by_id["prm001"].attention_class, "ready")
            self.assertEqual(by_id["prm002"].attention_class, "active")
            self.assertEqual(by_id["prm003"].attention_class, "parked")

    def test_selectors_filtering_and_run(self):
        with tempfile.TemporaryDirectory() as td:
            root = _mk_repo(Path(td))
            items, _drift = att.scan(root)
            self.assertEqual(len(items), 3)

            # Filter by id6, setid, tree, status, union, substring
            self.assertEqual(
                len(att.filter_items_by_selectors(items, ["abc123"], root)), 1
            )
            self.assertEqual(
                len(att.filter_items_by_selectors(items, ["rset"], root)), 1
            )
            self.assertEqual(
                len(att.filter_items_by_selectors(items, ["specs"], root)), 1
            )
            self.assertEqual(
                len(att.filter_items_by_selectors(items, ["active"], root)), 1
            )
            self.assertEqual(
                len(att.filter_items_by_selectors(items, ["abc123", "def456"], root)), 2
            )
            self.assertEqual(
                len(att.filter_items_by_selectors(items, ["spc001"], root)), 1
            )

            # run with selectors
            args = argparse.Namespace(
                dir=str(root),
                format="json",
                check=False,
                selectors=["abc123"],
                no_color=True,
                all=False,
                long=False,
            )
            buf = io.StringIO()
            with mock.patch("sys.stdout", buf):
                self.assertEqual(att.run(args), 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(len(data["items"]), 1)
            self.assertEqual(data["items"][0]["id"], "abc123")

    def test_detail_cascade_and_rendering(self):
        # Detail extraction cascade
        txt1 = "# IPD: My Title\n\n- Summary: Top summary\n- Scope: Sub scope\n"
        self.assertEqual(att._extract_detail(txt1), ("summary", "Top summary"))
        txt2 = "# IPD: My Title\n\n- Scope: Plan scope line\n- Concern: Plan concern\n"
        self.assertEqual(att._extract_detail(txt2), ("scope", "Plan scope line"))
        txt3 = (
            "# Backlog: Bug\n\n- Concern: Memory leak in worker\n- Title: Bug Title\n"
        )
        self.assertEqual(
            att._extract_detail(txt3), ("concern", "Memory leak in worker")
        )
        txt4 = "# Research: Survey\n\n- Question: What is the optimal batch size?\n"
        self.assertEqual(
            att._extract_detail(txt4), ("question", "What is the optimal batch size?")
        )
        txt5 = "# Doc\n\n- Title: Explicit doc title\n"
        self.assertEqual(att._extract_detail(txt5), ("title", "Explicit doc title"))
        txt6 = RecordBuilder().spec(
            title="Fallback Specification Header", status="draft", text_only=True
        )
        self.assertEqual(
            att._extract_detail(txt6), ("title", "Fallback Specification Header")
        )

        # Render board with details (plain and colored)
        item1 = att.Item(
            "abc123",
            ".aw/records/plans/pending/p.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
            detail_kind="scope",
            detail_text="Implement feature X.",
        )
        board_plain = att.render_board(
            [item1], drift=[], show_all=True, term=att.T.Term(color=False), details=True
        )
        self.assertIn("scope: Implement feature X.", board_plain)
        board_color = att.render_board(
            [item1], drift=[], show_all=True, term=att.T.Term(color=True), details=True
        )
        self.assertIn("scope:", board_color)

        # JSON with details
        obj = json.loads(att.render_json([item1], drift=[]))
        self.assertEqual(obj["items"][0]["detail_kind"], "scope")

        # run with --details
        with tempfile.TemporaryDirectory() as td:
            root = _mk_repo(Path(td))
            _meta.append(
                "abc123",
                [
                    {
                        "op": "set",
                        "fields": {"short_description": "Build test subsystem."},
                    }
                ],
                project_context=_meta.legacy_context(root),
                actor={"tool": "test"},
                dry_run=False,
            )
            args = argparse.Namespace(
                dir=str(root),
                format=None,
                check=False,
                selectors=["abc123"],
                no_color=True,
                all=False,
                long=False,
                details=True,
            )
            buf = io.StringIO()
            with mock.patch("sys.stdout", buf):
                self.assertEqual(att.run(args), 0)
            self.assertIn("summary: Build test subsystem.", buf.getvalue())

    def test_type_filters_parsing_and_execution(self):
        self.assertEqual(att.parse_type_filters(None), set())
        self.assertEqual(att.parse_type_filters(["plans"]), {"plans"})
        self.assertEqual(
            att.parse_type_filters(["plans,specs,backlog"]),
            {"plans", "specs", "backlog"},
        )
        self.assertEqual(
            att.parse_type_filters(["ipd", "survey", "walkthr"]),
            {"plans", "research", "walkthroughs"},
        )

        with tempfile.TemporaryDirectory() as td:
            root = _mk_repo(Path(td))
            args = argparse.Namespace(
                dir=str(root),
                format="json",
                check=False,
                selectors=[],
                types=["specs"],
                no_color=True,
                all=False,
                long=False,
                details=False,
            )
            buf = io.StringIO()
            with mock.patch("sys.stdout", buf):
                self.assertEqual(att.run(args), 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(len(data["items"]), 1)
            self.assertEqual(data["items"][0]["tree"], "specs")

            args2 = argparse.Namespace(
                dir=str(root),
                format="json",
                check=False,
                selectors=[],
                types=["specs,plans"],
                no_color=True,
                all=False,
                long=False,
                details=False,
            )
            buf2 = io.StringIO()
            with mock.patch("sys.stdout", buf2):
                self.assertEqual(att.run(args2), 0)
            data2 = json.loads(buf2.getvalue())
            self.assertEqual({it["tree"] for it in data2["items"]}, {"specs", "plans"})

    def test_release_blockers_and_interactive_headers(self):
        with tempfile.TemporaryDirectory() as td:
            root = _mk_repo(Path(td))
            RecordBuilder(root).release(
                version="1.0.0",
                id6="rel001",
                when="2026-08-30",
                set="rel001",
                order=1,
                slug="release",
                status="planned",
                summary="Test",
            )
            _meta.append(
                "spc001",
                [{"op": "set", "fields": {"blocks_release": "next"}}],
                project_context=_meta.legacy_context(root),
                actor={"tool": "test"},
                dry_run=False,
            )
            args = argparse.Namespace(
                dir=str(root),
                format=None,
                check=False,
                selectors=[],
                types=["specs"],
                no_color=True,
                all=False,
                long=False,
                details=False,
            )
            buf = io.StringIO()
            with mock.patch("sys.stdout", buf):
                self.assertEqual(att.run(args), 0)
            output = buf.getvalue()
            self.assertIn("## release-blockers", output)
            self.assertIn("spc001", output)
            self.assertNotIn("## ready", output)

            from agent_workflows import engine

            engine.write_setup_marker(root)
            args_col = argparse.Namespace(
                dir=str(root),
                format=None,
                check=False,
                selectors=[],
                types=[],
                no_color=False,
                all=False,
                long=False,
                details=False,
            )
            buf_col = io.StringIO()
            term = att.T.Term(stream=buf_col, color=True)
            with (
                mock.patch("sys.stdout", buf_col),
                mock.patch("agent_workflows.attention.T.Term", return_value=term),
            ):
                self.assertEqual(att.run(args_col), 0)
            stripped = re.sub(r"\033\[[0-9;]*m", "", buf_col.getvalue())
            self.assertIn(
                "Type     SetID  N  ID       Status   Run Priority Blocks Readiness OQs Exec Valid Date     Deps",
                stripped,
            )
            self.assertTrue(
                stripped.endswith(
                    'TODO: Run `/aw-setup-repo` (or ask your agent to "run setup-repo") to set up this repo.\n'
                )
            )


class AttentionTableFormattingAndSortingTests(unittest.TestCase):
    def test_table_formatting_and_sorting(self):
        items = [
            att.Item(
                "62zek-fof27",
                ".aw/records/specs/20260829-62zek-fof27-01-62zek-fof27.spec.md",
                "specs",
                "implementing",
                A.ACTIVE,
                None,
                None,
                blocks_release="2.0.0",
            ),
            att.Item(
                "83goj-huj21",
                ".aw/records/plans/pending/20260829-runprofile-02-83goj-huj21.ipd.md",
                "plans",
                "reviewed",
                A.READY,
                None,
                None,
            ),
            att.Item(
                "34saw-rug18",
                ".aw/records/backlog/open/20260903-runnerlayer-01-34saw-rug18.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
                priority="medium",
                blocks_release="2.0.0",
            ),
            att.Item(
                "17jif-paj90",
                ".aw/records/backlog/open/20260904-rununbound-01-17jif-paj90.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
                priority="medium",
                blocks_release="2.0.0",
            ),
            att.Item(
                "25fuk-xir76",
                ".aw/records/plans/pending/20260829-rununify-00-25fuk-xir76.ipd.md",
                "plans",
                "approved",
                A.READY,
                None,
                None,
                blocks_release="2.0.0",
            ),
            att.Item(
                "68nec-ber27",
                ".aw/records/plans/pending/20260830-runcodes-01-68nec-ber27.ipd.md",
                "plans",
                "reviewed",
                A.READY,
                None,
                None,
                blocks_release="2.0.0",
                readiness="go-pending-approval",
            ),
            att.Item(
                "91kat-jer88",
                ".aw/records/plans/pending/20260904-revsweep-01-91kat-jer88.ipd.md",
                "plans",
                "to-review",
                A.READY,
                None,
                None,
                blocks_release="2.0.0",
            ),
        ]

        # Colored output
        term = att.T.Term(color=True)
        colored_out = att.render_board(items, [], show_all=True, term=term)
        stripped = re.sub(r"\033\[[0-9;]*m", "", colored_out)
        self.assertIn("\033[1;38;5;45m20260903\033[0m", colored_out)
        self.assertIn("\033[1;38;5;45mrunnerlayer\033[0m", colored_out)
        self.assertIn("\033[1;38;5;45m34saw-rug18\033[0m", colored_out)
        self.assertIn("\033[38;5;45m◕\033[0m \033[1;38;5;45mopen\033[0m", colored_out)
        self.assertIn("backlog  \033[1;38;5;45mrunnerlayer\033[0m", colored_out)
        self.assertNotIn("\033[1;38;5;33m", colored_out)

        # Plain output (default includes compact Run column matching colored render_board)
        plain_out = att.render_table(
            items, [], show_all=True, term=att.T.Term(color=False), run_map={}
        )
        self.assertEqual(stripped, plain_out)

        lines = [line for line in stripped.splitlines() if line.strip()]
        self.assertEqual(
            lines[0],
            "Type     SetID       N  ID            Status       Run Priority Blocks Readiness OQs Exec Valid Date     Deps",
        )
        self.assertEqual(
            lines[1],
            "backlog  runnerlayer 01 34saw-rug18 ◕ open         -   medium    2.0.0 -           -    -     - 20260903 -",
        )
        self.assertEqual(
            lines[2],
            "backlog  rununbound  01 17jif-paj90 ◕ open         -   medium    2.0.0 -           -    -     - 20260904 -",
        )
        self.assertEqual(
            lines[3],
            "plan     runprofile  02 83goj-huj21 ◑ reviewed     -   -             - -           -    -     - 20260829 -",
        )
        self.assertEqual(
            lines[4],
            "plan     rununify    00 25fuk-xir76 ◕ approved     -   -         2.0.0 -           -    -     - 20260829 -",
        )
        self.assertEqual(
            lines[5],
            "plan     runcodes    01 68nec-ber27 ◑ reviewed     -   -         2.0.0 go-pend?    -    -     - 20260830 -",
        )
        self.assertEqual(
            lines[6],
            "plan     revsweep    01 91kat-jer88 ◔ to-review    -   -         2.0.0 -           -    -     - 20260904 -",
        )
        self.assertEqual(
            lines[7],
            "spec     62zek-fof27 01 62zek-fof27 ▶ implementing -   -         2.0.0 -           -    -     - 20260829 -",
        )
        self.assertEqual(
            lines[8],
            "Run = Active runner state, OQs = Open Questions (open/total), Exec = Executed items, Valid = Validated items, Deps = Dependencies",
        )

        # OQ counting and rendering in table
        text_with_oqs = RecordBuilder().plan(
            title="test",
            status="to-review",
            open_questions="### OQ-01: First\n- Status: open\n- Blocking: yes\n\n### OQ-02: Second\n- Status: resolved\n- Blocking: no\n\n### OQ-03: Third\n- Status: deferred\n- Blocking: no",
            text_only=True,
        )
        self.assertEqual(att.count_unresolved_open_questions(text_with_oqs), 2)
        self.assertEqual(att.count_resolved_questions(text_with_oqs), 1)
        self.assertEqual(att.count_question_stats(text_with_oqs), (2, 1))

        item_oq = att.Item(
            "1",
            ".aw/records/plans/pending/p.ipd.md",
            "plans",
            "to-review",
            A.READY,
            None,
            None,
            oqs=2,
            rqs=1,
        )
        out_oq = att.render_table(
            [item_oq], [], show_all=True, term=att.T.Term(color=False), run_map={}
        )
        lines_oq = [line for line in out_oq.splitlines() if line.strip()]
        self.assertEqual(
            lines_oq[0],
            "Type     SetID N  ID       Status    Run Priority Blocks Readiness OQs Exec Valid Date     Deps",
        )
        self.assertIn(
            "plan     p     -  1      ◔ to-review -   -             - -         2/3    -     - -        -",
            lines_oq[1],
        )

        # Priority sorting
        items_prio = [
            att.Item(
                "1",
                ".aw/records/backlog/open/a.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
                priority="high",
            ),
            att.Item(
                "2",
                ".aw/records/backlog/open/b.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
                priority="low",
            ),
            att.Item(
                "3",
                ".aw/records/backlog/open/c.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
                priority=None,
            ),
            att.Item(
                "4",
                ".aw/records/backlog/open/d.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
                priority="medium",
            ),
        ]
        out_prio = att.render_table(
            items_prio, [], show_all=True, term=att.T.Term(color=False), run_map={}
        )
        lines_prio = [line for line in out_prio.splitlines() if line.strip()][1:]
        self.assertEqual(lines_prio[0].split()[1], "c")
        self.assertEqual(lines_prio[1].split()[1], "b")
        self.assertEqual(lines_prio[2].split()[1], "d")
        self.assertEqual(lines_prio[3].split()[1], "a")

        # Name sorting
        items_names = [
            att.Item(
                "1",
                ".aw/records/backlog/open/z-item.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
            ),
            att.Item(
                "2",
                ".aw/records/backlog/open/m-item.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
            ),
            att.Item(
                "3",
                ".aw/records/backlog/open/a-item.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
            ),
        ]
        out_names = att.render_table(
            items_names, [], show_all=True, term=att.T.Term(color=False), run_map={}
        )
        lines_names = [line for line in out_names.splitlines() if line.strip()][1:]
        self.assertEqual(lines_names[0].split()[1], "a-item")
        self.assertEqual(lines_names[1].split()[1], "m-item")
        self.assertEqual(lines_names[2].split()[1], "z-item")

        # Numbered items sort by N before ID6
        items_num = [
            att.Item(
                "64yor-yes38",
                ".aw/records/plans/pending/20260913-dirtygates-04-64yor-yes38.ipd.md",
                "plans",
                "reviewed",
                A.READY,
                None,
                None,
                priority="medium",
            ),
            att.Item(
                "22quq-giw62",
                ".aw/records/plans/pending/20260913-dirtygates-00-22quq-giw62.ipd.md",
                "plans",
                "reviewed",
                A.READY,
                None,
                None,
                priority="high",
            ),
            att.Item(
                "34roz-bib41",
                ".aw/records/plans/pending/20260913-dirtygates-06-34roz-bib41.ipd.md",
                "plans",
                "to-review",
                A.READY,
                None,
                None,
                priority="medium",
            ),
            att.Item(
                "37god-baq45",
                ".aw/records/plans/pending/20260913-dirtygates-01-37god-baq45.ipd.md",
                "plans",
                "reviewed",
                A.READY,
                None,
                None,
                priority="high",
            ),
        ]
        out_num = att.render_table(
            items_num, [], show_all=True, term=att.T.Term(color=False), run_map={}
        )
        lines_num = [line for line in out_num.splitlines() if line.strip()][1:]
        self.assertEqual(lines_num[0].split()[2], "00")
        self.assertEqual(lines_num[1].split()[2], "01")
        self.assertEqual(lines_num[2].split()[2], "04")
        self.assertEqual(lines_num[3].split()[2], "06")
        self.assertEqual(lines_num[0].split()[3], "22quq-giw62")
        self.assertEqual(lines_num[1].split()[3], "37god-baq45")
        self.assertEqual(lines_num[2].split()[3], "64yor-yes38")
        self.assertEqual(lines_num[3].split()[3], "34roz-bib41")


class AttentionFilteringTests(unittest.TestCase):
    def test_token_parsing_and_item_filtering(self):
        # Tokens parsing
        self.assertEqual(att.parse_filter_tokens(None), set())
        self.assertEqual(att.parse_filter_tokens([]), set())
        self.assertEqual(
            att.parse_filter_tokens(["to-review", "draft"]),
            {"to-review", "draft"},
        )
        self.assertEqual(
            att.parse_filter_tokens(["to-review,draft"]),
            {"to-review", "draft"},
        )
        self.assertEqual(
            att.parse_filter_tokens(["to-review, draft", "open"]),
            {"to-review", "draft", "open"},
        )

        # Status filtering
        item_rev = att.Item("1", "p1.md", "plans", "to-review", A.READY, None, None)
        item_dft = att.Item("2", "p2.md", "plans", "draft", A.READY, None, None)
        item_opn = att.Item("3", "b1.md", "backlog", "open", A.READY, None, None)

        filters = att.parse_status_filters(["to-review", "draft"])
        self.assertTrue(att.matches_status(item_rev, filters))
        self.assertTrue(att.matches_status(item_dft, filters))
        self.assertFalse(att.matches_status(item_opn, filters))

        filters_comma = att.parse_status_filters(["to-review,draft"])
        self.assertTrue(att.matches_status(item_rev, filters_comma))
        self.assertTrue(att.matches_status(item_dft, filters_comma))
        self.assertFalse(att.matches_status(item_opn, filters_comma))

        # Priority filtering
        item_high = att.Item(
            "1", "b1.md", "backlog", "open", A.READY, None, None, priority="high"
        )
        item_med = att.Item(
            "2", "b2.md", "backlog", "open", A.READY, None, None, priority="medium"
        )
        item_none = att.Item(
            "3", "b3.md", "backlog", "open", A.READY, None, None, priority=None
        )

        filters_prio = att.parse_priority_filters(["high", "medium"])
        self.assertTrue(att.matches_priority(item_high, filters_prio))
        self.assertTrue(att.matches_priority(item_med, filters_prio))
        self.assertFalse(att.matches_priority(item_none, filters_prio))

        filters_none = att.parse_priority_filters(["-"])
        self.assertFalse(att.matches_priority(item_high, filters_none))
        self.assertTrue(att.matches_priority(item_none, filters_none))

        # Blocking filtering
        item_blk = att.Item(
            "1",
            "p1.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
            blocks_release="2.0.0",
        )
        item_nonblk = att.Item("2", "p2.md", "plans", "approved", A.READY, None, None)

        filters_ver = att.parse_blocking_filters(["2.0.0"])
        self.assertTrue(att.matches_blocking(item_blk, filters_ver))
        self.assertFalse(att.matches_blocking(item_nonblk, filters_ver))

        filters_tag = att.parse_blocking_filters(["v2.0.0"])
        self.assertTrue(att.matches_blocking(item_blk, filters_tag))
        item_blk_tag = att.Item(
            "3",
            "p3.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
            blocks_release="v2.0.0",
        )
        self.assertTrue(att.matches_blocking(item_blk_tag, filters_ver))
        self.assertTrue(att.matches_blocking(item_blk_tag, filters_tag))

        filters_next = att.parse_blocking_filters(["next"])
        self.assertFalse(att.matches_blocking(item_blk, filters_next))
        self.assertFalse(att.matches_blocking(item_blk_tag, filters_next))

        item_dash = att.Item(
            "6", "p6.md", "plans", "approved", A.READY, None, None, blocks_release="-"
        )
        self.assertFalse(att.matches_blocking(item_dash, filters_next))

        filters_any = att.parse_blocking_filters(["any"])
        self.assertTrue(att.matches_blocking(item_blk, filters_any))
        self.assertFalse(att.matches_blocking(item_dash, filters_any))
        self.assertFalse(att.matches_blocking(item_nonblk, filters_any))

        filters_bool_true = att.parse_blocking_filters(["true"])
        self.assertTrue(att.matches_blocking(item_blk, filters_bool_true))
        self.assertFalse(att.matches_blocking(item_nonblk, filters_bool_true))

        filters_bool_false = att.parse_blocking_filters(["-"])
        self.assertFalse(att.matches_blocking(item_blk, filters_bool_false))
        self.assertTrue(att.matches_blocking(item_nonblk, filters_bool_false))

        # Readiness filtering
        item_ready = att.Item(
            "1",
            "p1.md",
            "plans",
            "reviewed",
            A.READY,
            None,
            None,
            readiness="go-pending-approval",
        )
        item_noready = att.Item("2", "p2.md", "plans", "reviewed", A.READY, None, None)

        filters_r = att.parse_readiness_filters(["go-pending-approval"])
        self.assertTrue(att.matches_readiness(item_ready, filters_r))
        self.assertFalse(att.matches_readiness(item_noready, filters_r))

        filters_r_none = att.parse_readiness_filters(["-"])
        self.assertFalse(att.matches_readiness(item_ready, filters_r_none))
        self.assertTrue(att.matches_readiness(item_noready, filters_r_none))

    def test_cli_filtering_and_open_questions(self):
        from agent_workflows import cli

        parser = cli._build_parser()
        args = parser.parse_args(
            ["attention", "--status", "to-review", "--status", "draft"]
        )
        self.assertEqual(args.status, ["to-review", "draft"])

        args2 = parser.parse_args(
            [
                "att",
                "--status",
                "to-review,draft",
                "-p",
                "high,medium",
                "-b",
                "2.0.0",
                "-r",
                "go-pending-approval",
            ]
        )
        self.assertEqual(args2.status, ["to-review,draft"])
        self.assertEqual(args2.priority, ["high,medium"])
        self.assertEqual(args2.blocking, ["2.0.0"])
        self.assertEqual(args2.readiness, ["go-pending-approval"])
        self.assertTrue(parser.parse_args(["att", "--open-questions"]).open_questions)
        self.assertTrue(parser.parse_args(["att", "--oqs"]).open_questions)

        args_not = parser.parse_args(
            ["attention", "--status-not", "graduated", "--status-not", "done"]
        )
        self.assertEqual(args_not.not_status, ["graduated", "done"])

        args_short = parser.parse_args(["att", "-S", "graduated,done"])
        self.assertEqual(args_short.not_status, ["graduated,done"])

        with tempfile.TemporaryDirectory() as td:
            root = _mk_repo(Path(td))
            args_run = argparse.Namespace(
                dir=str(root),
                format="json",
                check=False,
                selectors=[],
                types=[],
                status=["to-review", "draft"],
                priority=[],
                blocking=[],
                readiness=[],
                no_color=True,
                all=False,
                long=False,
                details=False,
            )
            buf = io.StringIO()
            with mock.patch("sys.stdout", buf):
                rc = att.run(args_run)
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            for item in data["items"]:
                self.assertIn(item["native_status"], ("to-review", "draft"))

            # Test --status-not filtering
            args_run_not = argparse.Namespace(
                dir=str(root),
                format="json",
                check=False,
                selectors=[],
                types=[],
                status=[],
                status_not=["draft"],
                priority=[],
                blocking=[],
                readiness=[],
                no_color=True,
                all=False,
                long=False,
                details=False,
            )
            buf_not = io.StringIO()
            with mock.patch("sys.stdout", buf_not):
                rc_not = att.run(args_run_not)
            self.assertEqual(rc_not, 0)
            data_not = json.loads(buf_not.getvalue())
            statuses_seen = [item["native_status"] for item in data_not["items"]]
            self.assertNotIn("draft", statuses_seen)
            self.assertIn("approved", statuses_seen)

        # Open questions filter and research blocks release frontmatter vs body
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rb = RecordBuilder(root)

            rb.plan(
                title="has oq",
                when="2026-09-01",
                status="to-review",
                set="test",
                order=1,
                slug="has-oq",
                id6="aaaaaa",
                open_questions="### OQ-01: Open\n- Status: open",
            )
            rb.plan(
                title="resolved oq",
                when="2026-09-01",
                status="to-review",
                set="test",
                order=2,
                slug="resolved-oq",
                id6="bbbbbb",
                open_questions="### OQ-01: Resolved\n- Status: resolved",
            )
            rb.plan(
                title="executed with oq",
                when="2026-09-01",
                status="executed",
                disposition="executed",
                set="test",
                order=3,
                slug="executed-with-oq",
                id6="cccccc",
                open_questions="### OQ-01: Still open in old plan\n- Status: open",
            )

            args_oq = argparse.Namespace(
                dir=str(root),
                format="json",
                check=False,
                selectors=[],
                types=[],
                status=[],
                priority=[],
                blocking=[],
                readiness=[],
                open_questions=True,
                no_color=True,
                all=False,
                long=False,
                details=False,
            )
            buf = io.StringIO()
            with mock.patch("sys.stdout", buf):
                rc = att.run(args_oq)
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            self.assertEqual({it["id"] for it in data["items"]}, {"aaaaaa", "cccccc"})

            # Default human board hides terminal items
            args_human = argparse.Namespace(
                dir=str(root),
                format=None,
                check=False,
                selectors=[],
                types=[],
                status=[],
                priority=[],
                blocking=[],
                readiness=[],
                open_questions=True,
                no_color=True,
                all=False,
                long=False,
                details=False,
            )
            buf_human = io.StringIO()
            with mock.patch("sys.stdout", buf_human):
                rc_human = att.run(args_human)
            self.assertEqual(rc_human, 0)
            human_out = buf_human.getvalue()
            self.assertIn("aaaaaa", human_out)
            self.assertNotIn("cccccc", human_out)
            self.assertIn("hidden; use --all", human_out)

            # Research doc metadata vs quoted body
            rb.release(
                version="1.0.0",
                id6="rel001",
                when="2026-09-01",
                set="rel001",
                order=1,
                slug="1-0-0",
                status="planned",
                body="# Release: 1.0.0\n\n## Summary\n\nfixture release.",
            )
            rb.research(
                id6="res001",
                when="2026-09-01",
                set="test",
                order=1,
                slug="real",
                status="todo",
                blocks_release="next",
                body="\n# Real research blocker\n",
            )
            rb.research(
                id6="res002",
                when="2026-09-01",
                set="test",
                order=2,
                slug="quote",
                status="todo",
                body="\n# Prompt quoting an IPD\n\n```markdown\n- Blocks-Release: next\n```\n",
            )

            items, _drift = att.scan(root)
            item_map = {it.id: it for it in items}
            self.assertEqual(item_map["res001"].blocks_release, "next")
            self.assertIsNone(item_map["res002"].blocks_release)

            blockers = att.release_blockers(items, root)
            blocker_ids = {it.id for it in blockers}
            self.assertIn("res001", blocker_ids)
            self.assertNotIn("res002", blocker_ids)
            filters_b = att.parse_blocking_filters(["next"])
            self.assertTrue(att.matches_blocking(item_map["res001"], filters_b, root))
            self.assertFalse(att.matches_blocking(item_map["res002"], filters_b, root))


class ExecValidAndDepsColumnsTests(unittest.TestCase):
    """Pin checklist progress extraction and rendering for Exec, Valid, and Deps columns."""

    def test_checklist_progress_and_dependencies(self):
        # Progress extraction
        self.assertEqual(att._extract_checklist_progress(""), (None, None))
        self.assertEqual(att._extract_checklist_progress("Just text"), (None, None))

        text_unchecked = """
- [ ] E-01 First task
- [ ] E-02 Second task
- [ ] V-01 Validates E-01
- [ ] V-02 Validates E-02
"""
        self.assertEqual(
            att._extract_checklist_progress(text_unchecked), ((0, 2), (0, 2))
        )

        text_partial = """
- [x] E-01 First task
- [ ] E-02 Second task
- [ ] E-03 Third task
- [X] V-01 Validates E-01
- [x] V-02 Validates E-02
- [ ] V-03 Validates E-03
"""
        self.assertEqual(
            att._extract_checklist_progress(text_partial), ((1, 3), (2, 3))
        )

        text_full = """
- [x] E-01 First task
- [X] E-02 Second task
- [x] V-01 Validates E-01
- [x] V-02 Validates E-02
"""
        self.assertEqual(att._extract_checklist_progress(text_full), ((2, 2), (2, 2)))

        # Dependencies extraction
        it1 = att.Item(
            "p1",
            "p1.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
            item_dependencies=(
                "executed:78yow-woc65",
                "exists:spec:56pah-vup83",
                "state:ipd:reviewed:44wux-qiz50",
            ),
        )
        self.assertEqual(
            att._extract_dependency_id6s(it1),
            ["78yow-woc65", "56pah-vup83", "44wux-qiz50"],
        )

        it2 = att.Item(
            "b1",
            "b1.md",
            "backlog",
            "blocked",
            A.BLOCKED,
            {"kind": "artifact", "ref": "86fok-het89"},
            None,
        )
        self.assertEqual(att._extract_dependency_id6s(it2), ["86fok-het89"])

        it3 = att.Item(
            "b2",
            "b2.md",
            "backlog",
            "blocked",
            A.BLOCKED,
            {
                "kind": "artifact",
                "ref": ".aw/records/research/20260905-awmetastore-00-81guv-kiq29-where.md",
            },
            None,
        )
        self.assertEqual(att._extract_dependency_id6s(it3), ["81guv-kiq29"])

        it4 = att.Item(
            "s1",
            "s1.md",
            "specs",
            "deferred",
            A.BLOCKED,
            {"kind": "artifact", "ref": "TODO.md"},
            None,
        )
        self.assertEqual(att._extract_dependency_id6s(it4), [])

        it5 = att.Item("p2", "p2.ipd.md", "plans", "approved", A.READY, None, None)
        self.assertEqual(att._extract_dependency_id6s(it5), [])

    def test_render_table_colors_and_runs_mode(self):
        it_none = att.Item(
            "p0",
            ".aw/records/plans/pending/p0.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
        )
        it_zero = att.Item(
            "p1",
            ".aw/records/plans/pending/p1.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
            exec_progress=(0, 2),
            valid_progress=(0, 2),
        )
        it_partial = att.Item(
            "p2",
            ".aw/records/plans/pending/p2.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
            exec_progress=(1, 2),
            valid_progress=(0, 2),
            item_dependencies=("executed:78yow-woc65", "executed:23cok-mih99"),
        )
        it_full = att.Item(
            "p3",
            ".aw/records/plans/pending/p3.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
            exec_progress=(2, 2),
            valid_progress=(2, 2),
            item_dependencies=("executed:56pah-vup83",),
        )
        dep_exec = att.Item(
            "78yow-woc65",
            ".aw/records/plans/executed/20260906-integpath-01-78yow-woc65.ipd.md",
            "plans",
            "executed",
            A.DONE,
            None,
            None,
        )
        dep_appr = att.Item(
            "23cok-mih99",
            ".aw/records/plans/pending/20260906-integpath-02-23cok-mih99.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
        )
        dep_draft = att.Item(
            "56pah-vup83",
            ".aw/records/plans/pending/20260906-integpath-03-56pah-vup83.ipd.md",
            "plans",
            "to-review",
            A.READY,
            None,
            None,
        )
        dep_bk = att.Item(
            "bk1111",
            ".aw/records/backlog/open/bk1111.backlog.md",
            "backlog",
            "open",
            A.READY,
            None,
            None,
        )
        it_bk_dep = att.Item(
            "p4",
            ".aw/records/plans/pending/p4.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
            item_dependencies=("exists:backlog:bk1111",),
        )
        id_map = {it.id: it for it in [dep_exec, dep_appr, dep_draft, dep_bk]}
        items = [it_none, it_zero, it_partial, it_full, it_bk_dep]

        plain = att.render_table(
            items, [], show_all=True, term=att.T.Term(color=False), id_map=id_map
        )
        lines = [line for line in plain.splitlines() if line.strip()][1:]
        self.assertIn("plan     p0", lines[0])
        self.assertIn("   -    -     - -        -", lines[0])
        self.assertTrue(lines[0].endswith("-"))
        self.assertIn("plan     p1", lines[1])
        self.assertIn(" 0/2   0/2 -        -", lines[1])
        self.assertTrue(lines[1].endswith("-"))
        self.assertIn("plan     p2", lines[2])
        self.assertIn(" 1/2   0/2 -        78yow-woc65, 23cok-mih99", lines[2])
        self.assertIn("plan     p3", lines[3])
        self.assertIn(" 2/2   2/2 -        56pah-vup83", lines[3])

        colored = att.render_table(
            items, [], show_all=True, term=att.T.Term(color=True), id_map=id_map
        )
        self.assertIn("\033[38;5;244m0/2\033[0m", colored)
        self.assertIn("\033[1;38;5;214m1/2\033[0m", colored)
        self.assertIn("\033[1;38;5;40m2/2\033[0m", colored)
        self.assertIn("\033[1;38;5;46m78yow-woc65\033[0m", colored)
        self.assertIn("\033[1;38;5;45m23cok-mih99\033[0m", colored)
        self.assertIn("\033[38;5;39m56pah-vup83\033[0m", colored)
        self.assertIn("\033[1;38;5;45mbk1111\033[0m", colored)
        self.assertIn("\033[1mOQs\033[0m = Open Questions", colored)

        # Runs mode
        it_r1 = att.Item(
            "111111",
            ".aw/records/plans/p1.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
        )
        it_r2 = att.Item(
            "222222",
            ".aw/records/plans/p2.ipd.md",
            "plans",
            "to-review",
            A.READY,
            None,
            None,
        )
        it_r3 = att.Item(
            "333333",
            ".aw/records/plans/p3.ipd.md",
            "plans",
            "draft",
            A.READY,
            None,
            None,
        )
        it_r4 = att.Item(
            "444444",
            ".aw/records/plans/p4.ipd.md",
            "plans",
            "draft",
            A.READY,
            None,
            None,
        )
        r_items = [it_r1, it_r2, it_r3, it_r4]
        run_map = {"111111": "running", "222222": "queued", "333333": "executed"}

        plain_off = att.render_table(
            r_items, [], show_all=True, term=att.T.Term(color=False), runs_mode=False
        )
        self.assertNotIn("Run", plain_off.splitlines()[0])

        plain_on = att.render_table(
            r_items,
            [],
            show_all=True,
            term=att.T.Term(color=False),
            runs_mode=True,
            run_map=run_map,
        )
        lines_on = plain_on.splitlines()
        # Run column sizes dynamically to the widest visible run state ('executed' = 8 chars + 2-char glyph gutter)
        # Status column sizes dynamically to 'to-review' (9 chars + 2-char glyph gutter)
        self.assertTrue(
            lines_on[0].startswith(
                "Type     SetID N  ID       Status      Run      Priority"
            )
        )
        self.assertIn("Run = Active runner state", plain_on)
        row1 = [ln for ln in lines_on if "111111" in ln][0]
        self.assertIn("111111 ◕ approved  ● running  -", row1)
        row2 = [ln for ln in lines_on if "222222" in ln][0]
        self.assertIn("222222 ◔ to-review ⇪ queued   -", row2)
        row3 = [ln for ln in lines_on if "333333" in ln][0]
        self.assertIn("333333 ○ draft     ✓ executed -", row3)
        row4 = [ln for ln in lines_on if "444444" in ln][0]
        self.assertIn("444444 ○ draft       -        -", row4)

        colored_r = att.render_table(
            r_items,
            [],
            show_all=True,
            term=att.T.Term(color=True),
            runs_mode=True,
            run_map=run_map,
        )
        self.assertIn("\033[1;38;5;220mrunning\033[0m", colored_r)
        self.assertIn("\033[1;38;5;45mqueued\033[0m", colored_r)
        self.assertIn("\033[1;38;5;46mexecuted\033[0m", colored_r)
        self.assertIn("\033[38;5;244m-\033[0m", colored_r)

    def test_active_runs_map_and_run_status_filtering(self):
        from agent_workflows import cli

        # Logic test for active runs map
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            runs_dir = repo / ".aw" / "records" / "runs"
            runs_dir.mkdir(parents=True)

            live_dir = runs_dir / "run-20260908T000000Z-100"
            live_dir.mkdir()
            (live_dir / "driver.lock").write_text("pid=100\n", encoding="utf-8")
            (live_dir / "state.json").write_text(
                json.dumps(
                    {
                        "queue": [
                            {"id6": "run001", "status": "running"},
                            {"id6": "que002", "status": "queued"},
                            {"id6": "exe003", "status": "executed"},
                            {"id6": "mrg004", "status": "merge-retry"},
                            {"id6": "fld005", "status": "failed-safely"},
                            {"id6": "blk006", "status": "dependency-blocked"},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            dead_dir = runs_dir / "run-20260908T000000Z-200"
            dead_dir.mkdir()
            (dead_dir / "driver.lock").write_text("pid=200\n", encoding="utf-8")
            (dead_dir / "state.json").write_text(
                json.dumps({"queue": [{"id6": "dead01", "status": "running"}]}),
                encoding="utf-8",
            )

            def mock_holder(r_dir):
                if "100" in str(r_dir):
                    return "live"
                return "none"

            with mock.patch(
                "agent_workflows.run_viewer.driver_holder_state",
                side_effect=mock_holder,
            ):
                rmap = att.get_active_runs_map(repo)

            self.assertEqual(rmap.get("run001"), "running")
            self.assertEqual(rmap.get("que002"), "queued")
            self.assertEqual(rmap.get("exe003"), "executed")
            self.assertEqual(rmap.get("mrg004"), "merge-retry")
            self.assertEqual(rmap.get("fld005"), "fail-gate")
            self.assertEqual(rmap.get("blk006"), "fail-depend")
            self.assertNotIn("dead01", rmap)

        # CLI args
        parser = cli._build_parser()
        self.assertFalse(getattr(parser.parse_args(["att"]), "runs", False))
        self.assertTrue(getattr(parser.parse_args(["att", "--runs"]), "runs", False))
        self.assertEqual(
            parser.parse_args(["att", "--run-status", "running"]).run_status,
            ["running"],
        )
        self.assertEqual(
            parser.parse_args(["att", "--runs-status", "done"]).run_status, ["done"]
        )
        self.assertEqual(
            parser.parse_args(
                ["att", "--run-status", "running,queued", "--runs-status", "blocked"]
            ).run_status,
            ["running,queued", "blocked"],
        )

        # parse_run_status_filters & matches_run_status
        filters = att.parse_run_status_filters(
            ["running,queued", "dependency-blocked", "failed_safely"]
        )
        self.assertIn("running", filters)
        self.assertIn("queued", filters)
        self.assertIn("dependency-blocked", filters)
        self.assertIn("fail-depend", filters)
        self.assertIn("failed-safely", filters)
        self.assertIn("fail-gate", filters)

        run_map = {"run001": "running", "done01": "executed", "blk001": "fail-gate"}
        it_running = att.Item(
            "run001", "p/run001.md", "plans", "draft", A.READY, None, None
        )
        it_done = att.Item(
            "done01", "p/done01.md", "plans", "draft", A.READY, None, None
        )
        it_none = att.Item(
            "none01", "p/none01.md", "plans", "draft", A.READY, None, None
        )

        self.assertTrue(att.matches_run_status(it_running, {"running"}, run_map))
        self.assertFalse(att.matches_run_status(it_done, {"running"}, run_map))
        self.assertTrue(att.matches_run_status(it_done, {"executed"}, run_map))
        self.assertTrue(
            att.matches_run_status(
                it_done, att.parse_run_status_filters(["done"]), run_map
            )
        )
        self.assertTrue(att.matches_run_status(it_running, {"any"}, run_map))
        self.assertFalse(att.matches_run_status(it_none, {"any"}, run_map))
        self.assertTrue(att.matches_run_status(it_none, {"-"}, run_map))
        self.assertTrue(att.matches_run_status(it_none, {"none"}, run_map))
        self.assertFalse(att.matches_run_status(it_running, {"-"}, run_map))

        # att.run status filtering
        it_que = att.Item(
            "que002", "p/que002.md", "plans", "draft", A.READY, None, None
        )
        it_other = att.Item(
            "oth003", "p/oth003.md", "plans", "draft", A.READY, None, None
        )
        with (
            mock.patch.object(
                att, "scan", return_value=([it_running, it_que, it_other], [])
            ),
            mock.patch.object(
                att,
                "get_active_runs_map",
                return_value={"run001": "running", "que002": "queued"},
            ),
            mock.patch.object(att, "stranded_lane_drift", return_value=[]),
        ):
            buf = io.StringIO()
            with redirect_stdout(buf):
                args = argparse.Namespace(
                    dir=None,
                    check=False,
                    format=None,
                    order_by=A.ORDER_CLASS,
                    agent=False,
                    json=False,
                    no_color=True,
                    all=True,
                    types=[],
                    status=[],
                    priority=[],
                    blocking=[],
                    readiness=[],
                    open_questions=False,
                    run_status=["running"],
                    runs=False,
                    selectors=[],
                    long=False,
                    details=False,
                )
                rc = att.run(args)
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn("run001", out)
            self.assertNotIn("que002", out)
            self.assertNotIn("oth003", out)
            self.assertIn("[run: running]", out)

    def test_cli_output_modes_and_active_filters(self):
        from agent_workflows import cli

        parser = cli._build_parser()
        args_default = parser.parse_args(["att"])
        self.assertFalse(getattr(args_default, "id6_only", False))
        self.assertFalse(getattr(args_default, "paths", False))
        self.assertFalse(getattr(args_default, "filenames", False))
        self.assertFalse(getattr(args_default, "long", False))

        self.assertTrue(parser.parse_args(["att", "--id6-only"]).id6_only)
        self.assertTrue(parser.parse_args(["att", "-id"]).id6_only)
        self.assertTrue(parser.parse_args(["att", "--paths"]).paths)
        self.assertTrue(parser.parse_args(["att", "--filenames"]).filenames)

        # Mutually exclusive output format pairs
        for bad in (
            ["att", "-id", "--paths"],
            ["att", "-id", "--filenames"],
            ["att", "-id", "--long"],
            ["att", "--paths", "--filenames"],
            ["att", "--paths", "--long"],
            ["att", "--filenames", "--long"],
        ):
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                parser.parse_args(bad)

        # Active / not-active flags
        args_active = parser.parse_args(["att", "--active"])
        self.assertTrue(args_active.active)
        self.assertFalse(args_active.not_active)

        for flag in ("-a", "-ac", "-act"):
            self.assertTrue(parser.parse_args(["att", flag]).active)

        args_not_active = parser.parse_args(["att", "--not-active"])
        self.assertTrue(args_not_active.not_active)
        self.assertFalse(args_not_active.active)

        for flag in ("-na", "-nac", "-not"):
            self.assertTrue(parser.parse_args(["att", flag]).not_active)

        args_arcive = parser.parse_args(["att", "--arcive-state", "running"])
        self.assertEqual(args_arcive.run_status, ["running"])

        args_active_state = parser.parse_args(
            ["att", "--active-state", "running,queued"]
        )
        self.assertEqual(args_active_state.run_status, ["running,queued"])

        args_multi = parser.parse_args(["att", "-as", "running", "-ars", "queued"])
        self.assertEqual(args_multi.run_status, ["running", "queued"])

        # Mutually exclusive active/not-active pairs
        for bad in (
            ["att", "--active", "--not-active"],
            ["att", "-a", "-na"],
            ["att", "--arcive-state", "running", "--active"],
            ["att", "--arcive-state", "running", "--not-active"],
            ["att", "-as", "running", "-a"],
            ["att", "-ars", "running", "-nac"],
        ):
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                parser.parse_args(bad)

        # att.run output modes
        it1 = att.Item(
            "id0001",
            ".aw/records/plans/pending/20260901-test-01-id0001-slug.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
        )
        it2 = att.Item(
            "id0002",
            ".aw/records/plans/pending/20260901-test-02-id0002-slug.ipd.md",
            "plans",
            "open",
            A.READY,
            None,
            None,
        )
        it_done = att.Item(
            "id0003",
            ".aw/records/plans/executed/20260901-test-03-id0003-slug.ipd.md",
            "plans",
            "executed",
            A.DONE,
            None,
            None,
        )

        with (
            mock.patch.object(att, "scan", return_value=([it1, it2, it_done], [])),
            mock.patch.object(att, "stranded_lane_drift", return_value=[]),
        ):
            buf = io.StringIO()
            with redirect_stdout(buf):
                args = argparse.Namespace(
                    dir=None,
                    check=False,
                    format=None,
                    order_by=A.ORDER_CLASS,
                    agent=False,
                    json=False,
                    no_color=True,
                    all=False,
                    types=[],
                    status=[],
                    priority=[],
                    blocking=[],
                    readiness=[],
                    open_questions=False,
                    run_status=[],
                    runs=False,
                    selectors=[],
                    long=False,
                    details=False,
                    id6_only=True,
                    paths=False,
                    filenames=False,
                    active=False,
                    not_active=False,
                )
                rc = att.run(args)
            self.assertEqual(rc, 0)
            self.assertEqual(
                [line.strip() for line in buf.getvalue().splitlines() if line.strip()],
                ["id0001", "id0002"],
            )

            # With --all
            buf_all = io.StringIO()
            with redirect_stdout(buf_all):
                args.all = True
                rc = att.run(args)
            self.assertEqual(rc, 0)
            self.assertEqual(
                [
                    line.strip()
                    for line in buf_all.getvalue().splitlines()
                    if line.strip()
                ],
                ["id0001", "id0002", "id0003"],
            )

            # paths & filenames
            args.id6_only = False
            args.paths = True
            buf_p = io.StringIO()
            with redirect_stdout(buf_p):
                rc = att.run(args)
            self.assertEqual(rc, 0)
            self.assertIn(
                ".aw/records/plans/pending/20260901-test-01-id0001-slug.ipd.md",
                buf_p.getvalue(),
            )

            args.paths = False
            args.filenames = True
            buf_fn = io.StringIO()
            with redirect_stdout(buf_fn):
                rc = att.run(args)
            self.assertEqual(rc, 0)
            self.assertIn("20260901-test-01-id0001-slug.ipd.md", buf_fn.getvalue())

        # active / not_active filtering in att.run
        it_run = att.Item(
            "run001", "p/run001.md", "plans", "approved", A.READY, None, None
        )
        it_idle = att.Item(
            "idl002", "p/idl002.md", "plans", "approved", A.READY, None, None
        )
        run_map = {"run001": "running"}

        with (
            mock.patch.object(att, "scan", return_value=([it_run, it_idle], [])),
            mock.patch.object(att, "get_active_runs_map", return_value=run_map),
            mock.patch.object(att, "stranded_lane_drift", return_value=[]),
        ):
            buf_act = io.StringIO()
            with redirect_stdout(buf_act):
                args_act = argparse.Namespace(
                    dir=None,
                    check=False,
                    format=None,
                    order_by=A.ORDER_CLASS,
                    agent=False,
                    json=False,
                    no_color=True,
                    all=False,
                    types=[],
                    status=[],
                    priority=[],
                    blocking=[],
                    readiness=[],
                    open_questions=False,
                    run_status=[],
                    runs=False,
                    selectors=[],
                    long=False,
                    details=False,
                    id6_only=True,
                    paths=False,
                    filenames=False,
                    active=True,
                    not_active=False,
                )
                rc = att.run(args_act)
            self.assertEqual(rc, 0)
            self.assertEqual(buf_act.getvalue().strip().splitlines(), ["run001"])

            buf_idle = io.StringIO()
            with redirect_stdout(buf_idle):
                args_idle = argparse.Namespace(
                    dir=None,
                    check=False,
                    format=None,
                    order_by=A.ORDER_CLASS,
                    agent=False,
                    json=False,
                    no_color=True,
                    all=False,
                    types=[],
                    status=[],
                    priority=[],
                    blocking=[],
                    readiness=[],
                    open_questions=False,
                    run_status=[],
                    runs=False,
                    selectors=[],
                    long=False,
                    details=False,
                    id6_only=True,
                    paths=False,
                    filenames=False,
                    active=False,
                    not_active=True,
                )
                rc = att.run(args_idle)
            self.assertEqual(rc, 0)
            self.assertEqual(buf_idle.getvalue().strip().splitlines(), ["idl002"])


# --------------------------------------------------------------------------------------------------
# lanestrand-01 (`28har-haj56`) E-07: the view reports stranded lanes and `--check` fails closed on them
# --------------------------------------------------------------------------------------------------


def _lane_args(root: Path, **over):
    """A full `aw attention` namespace, defaulted the way the CLI parser defaults it."""
    ns = dict(
        dir=str(root),
        format=None,
        check=False,
        selectors=[],
        types=[],
        status=[],
        priority=[],
        blocking=[],
        readiness=[],
        open_questions=False,
        run_status=[],
        runs=False,
        order_by=A.ORDER_CLASS,
        agent=False,
        json=False,
        no_color=True,
        all=False,
        long=False,
        details=False,
        id6_only=False,
        paths=False,
        filenames=False,
        active=False,
        not_active=False,
    )
    ns.update(over)
    return argparse.Namespace(**ns)


class StrandedLaneViewTests(unittest.TestCase):
    """FIXTURES ONLY. This repository holds dozens of live `aw/lane/*` branches and several in-repo lane
    worktrees, and a test that touched one could destroy the very unintegrated work this surface exists
    to protect. Every lane below is built in a throwaway repo."""

    # THE FIXTURE'S ABSOLUTE PATH IS COMPOSED, NOT WRITTEN AS A LITERAL. The shape being guarded
    # against is a home path, and the deterministic leak-sanitizer (`aw sanitize`) correctly FAILS a
    # tracked file containing one even inside a test fixture, so spelling it out would trade one
    # enforced rule for another. The assembled value is byte-identical to what a recorded
    # `preserved_worktree` looks like, which is all the guard needs.
    ABSOLUTE_WORKTREE = "/" + "home" + "/someone/VC/proj/.aw/worktrees/lane01"

    def _fixture(
        self,
        td: Path,
        *,
        merged: bool = False,
        live: bool = False,
        reclaimed: bool = False,
    ):
        """A tracked-tree repo plus ONE recorded lane, built the way the runner builds a lane."""
        import subprocess

        root = _mk_repo(td)
        for cmd in (
            ["git", "init", "-q", "-b", "main"],
            ["git", "config", "user.email", "test@example.invalid"],
            ["git", "config", "user.name", "Test"],
        ):
            subprocess.run(cmd, cwd=root, check=True)
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True)
        base = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            check=True,
            text=True,
            capture_output=True,
        ).stdout.strip()

        # The CANONICAL lane location, so the rendered worktree is the real `.aw/worktrees/<lane>`
        # shape an operator sees. NOTE `describe_lane` prefers the REGISTERED worktree over the
        # recorded `preserved_worktree`, so the absolute recorded value below is what the leak guard
        # exercises through the record, while this is what the display renders.
        lane_dir = root / ".aw" / "worktrees" / "lane01"
        lane_dir.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "git",
                "worktree",
                "add",
                "-q",
                "-b",
                "aw/lane/lane01",
                str(lane_dir),
                base,
            ],
            cwd=root,
            check=True,
        )
        (lane_dir / "work.txt").write_text("work\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=lane_dir, check=True)
        subprocess.run(["git", "commit", "-qm", "lane work"], cwd=lane_dir, check=True)
        if reclaimed:
            subprocess.run(
                ["git", "worktree", "remove", "--force", str(lane_dir)],
                cwd=root,
                check=True,
            )
        if merged:
            subprocess.run(
                [
                    "git",
                    "merge",
                    "--no-ff",
                    "--no-edit",
                    "-m",
                    "integrate lane01",
                    "aw/lane/lane01",
                ],
                cwd=root,
                check=True,
                capture_output=True,
            )

        run_dir = root / ".aw" / "records" / "runs" / "run-20260917T000000Z-1"
        run_dir.mkdir(parents=True)
        if live:
            (run_dir / "driver.lock").write_text("pid=1\n", encoding="utf-8")
        (run_dir / "state.json").write_text(
            json.dumps(
                {
                    "run_id": "run-20260917T000000Z-1",
                    "repo": str(root),
                    "queue": [
                        {
                            "id6": "lane01",
                            "position": 1,
                            "status": "substantially-complete",
                            # THE REAL SHAPE: an ABSOLUTE home path, which is what 71 of the 140
                            # recorded run items carry. This is the fixture the leak guard needs.
                            "preserved_worktree": self.ABSOLUTE_WORKTREE,
                            "preserved_branch": "aw/lane/lane01",
                            "preserved_lane_id": "lane01",
                            "preserved_base": base,
                            "preserved_disposition": "created",
                            "preserved_reason": "the run ended without integrating this lane",
                            "integration_signal": "suite-failed",
                            "attempts": [
                                {
                                    "worktree": self.ABSOLUTE_WORKTREE,
                                    "worktree_branch": "aw/lane/lane01",
                                    "worktree_lane_id": "lane01",
                                    "worktree_base": base,
                                    "integration_detail": "gate refused in {0}".format(
                                        root
                                    ),
                                }
                            ],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        return root

    def _holder(self, live: bool):
        return mock.patch(
            "agent_workflows.run_viewer.driver_holder_state",
            return_value="live" if live else "none",
        )

    def test_stranded_lane_detection_and_surfaces(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._fixture(Path(td))

            # Human board output and leak guard
            buf = io.StringIO()
            with self._holder(False), mock.patch("sys.stdout", buf):
                rc = att.run(_lane_args(root))
            out = buf.getvalue()
            self.assertEqual(rc, 1, out)
            self.assertIn("STRANDED LANES", out)
            self.assertIn("aw/lane/lane01", out)
            self.assertIn("attention.lane-stranded", out)
            self.assertIn("plan lane01", out)
            self.assertIn("integration_signal=suite-failed", out)
            self.assertIn("Recover it", out)
            self.assertNotIn(self.ABSOLUTE_WORKTREE, out)
            self.assertNotIn("/home/", out)
            self.assertIn(".aw/worktrees/lane01", out)

            # JSON payload
            buf_json = io.StringIO()
            with self._holder(False), mock.patch("sys.stdout", buf_json):
                rc_json = att.run(_lane_args(root, format="json"))
            self.assertEqual(rc_json, 1)
            json_text = buf_json.getvalue()
            self.assertNotIn(self.ABSOLUTE_WORKTREE, json_text)
            self.assertNotIn("/home/", json_text)
            obj = json.loads(json_text)
            self.assertEqual(obj["schema_version"], att.SCHEMA_VERSION)
            self.assertEqual(obj["mapping_version"], 1)
            self.assertFalse(obj["valid"])
            self.assertEqual(len(obj["stranded_lanes"]), 1)
            self.assertEqual(obj["stranded_lanes"][0]["branch"], "aw/lane/lane01")
            self.assertEqual(obj["stranded_lanes"][0]["rule"], att.LANE_STRANDED_RULE)
            self.assertIn(
                att.LANE_STRANDED_RULE, [v["rule"] for v in obj["violations"]]
            )

            # Agent payload
            agent = io.StringIO()
            with self._holder(False), redirect_stdout(agent):
                rc_agent = att.run(_lane_args(root, agent=True))
            self.assertEqual(rc_agent, 1)
            self.assertIn("attention.lane-stranded", agent.getvalue())
            self.assertIn("aw/lane/lane01", agent.getvalue())

            # Check exits nonzero with stranded lane
            buf_chk = io.StringIO()
            with self._holder(False), redirect_stdout(buf_chk):
                rc_chk = att.run(_lane_args(root, check=True))
            self.assertEqual(rc_chk, 1, buf_chk.getvalue())
            self.assertIn("attention.lane-stranded", buf_chk.getvalue())

        # Clean repo without stranded lane
        with tempfile.TemporaryDirectory() as td:
            root_clean = _mk_repo(Path(td))
            buf_clean = io.StringIO()
            with redirect_stdout(buf_clean):
                rc_clean = att.run(_lane_args(root_clean, check=True))
            self.assertEqual(rc_clean, 0, buf_clean.getvalue())
            self.assertIn("the view is valid", buf_clean.getvalue())

        # Merged lane does not fail check
        with tempfile.TemporaryDirectory() as td:
            root_m = self._fixture(Path(td), merged=True)
            buf_m = io.StringIO()
            with self._holder(False), redirect_stdout(buf_m):
                rc_m = att.run(_lane_args(root_m, check=True))
            self.assertEqual(rc_m, 0, buf_m.getvalue())
            self.assertNotIn("lane-stranded", buf_m.getvalue())

        # Live run lane does not fail check
        with tempfile.TemporaryDirectory() as td:
            root_l = self._fixture(Path(td), live=True)
            buf_l = io.StringIO()
            with self._holder(True), redirect_stdout(buf_l):
                rc_l = att.run(_lane_args(root_l, check=True))
            self.assertEqual(rc_l, 0, buf_l.getvalue())
            self.assertNotIn("lane-stranded", buf_l.getvalue())

    def _never_had_one_fixture(self, td: Path) -> Path:
        import subprocess
        from agent_workflows import runner_shared as rs

        root = _mk_repo(td)
        for cmd in (
            ["git", "init", "-q", "-b", "main"],
            ["git", "config", "user.email", "test@example.invalid"],
            ["git", "config", "user.name", "Test"],
        ):
            subprocess.run(cmd, cwd=root, check=True)
        subprocess.run(["git", "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True)
        base = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            check=True,
            text=True,
            capture_output=True,
        ).stdout.strip()

        # Create a branch with a commit beyond base for the sweep lane
        subprocess.run(["git", "branch", "aw/lane/sweep01", base], cwd=root, check=True)
        subprocess.run(
            ["git", "checkout", "-q", "aw/lane/sweep01"], cwd=root, check=True
        )
        (root / "sweep.txt").write_text("sweep work\n", encoding="utf-8")
        subprocess.run(["git", "add", "sweep.txt"], cwd=root, check=True)
        subprocess.run(["git", "commit", "-qm", "sweep commit"], cwd=root, check=True)
        subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True)

        run_dir = root / ".aw" / "records" / "runs" / "run-20260917T000000Z-1"
        run_dir.mkdir(parents=True)
        (run_dir / "state.json").write_text(
            json.dumps(
                {
                    "run_id": "run-20260917T000000Z-1",
                    "repo": str(root),
                    "queue": [],
                    rs.REVIEW_SWEEP_LANE_KEY: {
                        "branch": "aw/lane/sweep01",
                        "lane_id": "sweep01",
                        "base_commit": base,
                    },
                }
            ),
            encoding="utf-8",
        )
        return root

    def test_stranded_lane_worktree_marker_rendering(self):
        # 1. Reclaimed fixture: worktree committed and then removed
        with tempfile.TemporaryDirectory() as td:
            root_reclaimed = self._fixture(Path(td), reclaimed=True)
            with self._holder(False):
                drifts_reclaimed = att.stranded_lane_drift(root_reclaimed)
            self.assertEqual(len(drifts_reclaimed), 1)
            detail_reclaimed = drifts_reclaimed[0].detail
            self.assertIn("no worktree remains", detail_reclaimed)
            self.assertNotIn("worktree .aw/worktrees/", detail_reclaimed)
            self.assertNotIn(self.ABSOLUTE_WORKTREE, detail_reclaimed)
            self.assertNotIn("/home/", detail_reclaimed)

        # 2. Present fixture: worktree exists
        with tempfile.TemporaryDirectory() as td:
            root_present = self._fixture(Path(td))
            with self._holder(False):
                drifts_present = att.stranded_lane_drift(root_present)
            self.assertEqual(len(drifts_present), 1)
            detail_present = drifts_present[0].detail
            self.assertIn("worktree .aw/worktrees/lane01", detail_present)
            self.assertNotIn("no worktree remains", detail_present)
            self.assertNotIn(self.ABSOLUTE_WORKTREE, detail_present)
            self.assertNotIn("/home/", detail_present)

        # 3. Never-had-one fixture: no worktree key
        with tempfile.TemporaryDirectory() as td:
            root_never = self._never_had_one_fixture(Path(td))
            with self._holder(False):
                drifts_never = att.stranded_lane_drift(root_never)
            self.assertEqual(len(drifts_never), 1)
            detail_never = drifts_never[0].detail
            self.assertNotIn("no worktree remains", detail_never)
            self.assertNotIn("worktree .aw/worktrees/", detail_never)
            self.assertNotIn("/home/", detail_never)

    def test_stranded_lane_mappings_and_pruning(self):
        from agent_workflows import runner_shared as rs
        from agent_workflows import worktree_lease

        # Derived from drift
        drift = [
            core_Drift(
                "aw/lane/zzz999", att.LANE_STRANDED_RULE, "STRANDED", severity="error"
            )
        ]
        obj = json.loads(att.render_json([], drift))
        self.assertFalse(obj["valid"])
        self.assertEqual(
            obj["stranded_lanes"],
            [
                {
                    "branch": "aw/lane/zzz999",
                    "rule": att.LANE_STRANDED_RULE,
                    "detail": "STRANDED",
                }
            ],
        )
        clean = json.loads(att.render_json([], []))
        self.assertTrue(clean["valid"])
        self.assertEqual(clean["stranded_lanes"], [])

        # Class mapping
        self.assertEqual(A.class_of("lanes", rs.LANE_STRANDED), A.BLOCKED)
        self.assertEqual(A.class_of("lanes", rs.LANE_UNKNOWN), A.BLOCKED)
        self.assertEqual(A.class_of("lanes", rs.LANE_LIVE), A.ACTIVE)
        self.assertEqual(A.class_of("lanes", rs.LANE_LANDED), A.DONE)
        self.assertEqual(A.class_of("lanes", rs.LANE_EMPTY_OF_WORK), A.DONE)
        with self.assertRaises(A.UnknownNativeStatus):
            A.class_of("lanes", "FROBNICATED")

        # Terminal pruning: cleanly terminal runs with no preserved worktrees bypass inspect_lane
        state = {
            "run_id": "run-clean-terminal-test",
            "queue": [
                {
                    "id6": "cln001",
                    "status": "executed",
                    "preserved_worktree": None,
                    "attempts": [
                        {
                            "worktree": "/tmp/nonexistent/lane",
                            "worktree_branch": "aw/lane/cln001",
                        }
                    ],
                }
            ],
        }
        with (
            tempfile.TemporaryDirectory() as td,
            mock.patch.object(worktree_lease, "inspect_lane") as mock_inspect,
        ):
            repo = Path(td)
            with worktree_lease.memoize_worktrees(repo):
                records = rs.stranded_lane_records(repo, [state], attention_only=True)
                self.assertEqual(records, [])
                self.assertEqual(mock_inspect.call_count, 0)

    def test_count_question_stats(self):
        doc = RecordBuilder().plan(
            title="Test IPD",
            status="approved",
            body=(
                "## 1. Context\nSome content\n\n"
                "## Open questions\n\n"
                "### OQ-01 First question\n- Status: open\n- Blocking: yes\n\n"
                "### RQ-02 Resolved question\n- Status: resolved\n\n"
                "### OQ-03 Closed by rationale\n- Status: closed\n\n"
                "## Next Section\n### OQ-99 Not in open questions\n- Status: open\n"
            ),
            text_only=True,
        )
        unresolved, resolved = att.count_question_stats(doc)
        self.assertEqual(unresolved, 1)
        self.assertEqual(resolved, 2)
        self.assertEqual(att.count_question_stats(""), (0, 0))
        self.assertEqual(
            att.count_question_stats("# Just a doc\nNo questions here"), (0, 0)
        )


class LaneRemedyHintTests(unittest.TestCase):
    def test_lane_remedy_hints_and_degradation(self):
        hint = att.lane_remedy_hint()
        self.assertIn("aw oc integrate", hint)
        self.assertNotIn("no `aw integrate` verb exists yet", hint)
        self.assertIn("aw oc integrate abc123", att.lane_remedy_hint("abc123"))
        self.assertIn("<id6>", att.lane_remedy_hint())

        with mock.patch.object(att, "LANE_INTEGRATE_PROBE_SYMBOL", "no_such_symbol"):
            hint_deg = att.lane_remedy_hint()
        self.assertIn("no `aw integrate` verb exists yet", hint_deg)
        self.assertNotIn("aw oc integrate", hint_deg)

        with tempfile.TemporaryDirectory() as td:
            root = StrandedLaneViewTests()._fixture(Path(td))
            with mock.patch(
                "agent_workflows.run_viewer.driver_holder_state", return_value="none"
            ):
                drift = att.stranded_lane_drift(root)
            self.assertEqual(len(drift), 1)
            self.assertIn("aw oc integrate lane01", drift[0].detail)


class SharedLifecycleResolverTests(unittest.TestCase):
    from agent_workflows import lifecycle_style as _LS
    from agent_workflows import term as _T

    def _row(self, item, *, colored=True):
        out = att.render_board(
            [item],
            [],
            show_all=True,
            term=self._T.Term(stream=io.StringIO(), color=colored),
        )
        return [ln for ln in out.splitlines() if item.id in ln][0]

    def _item(self, tree, status, path, *, id6="aaa111"):
        return att.Item(
            id6, path, tree, status, A.class_of(tree, status), None, "2026-05-01"
        )

    def test_lifecycle_resolution_and_escapes(self):
        item = self._item("plans", "approved", ".aw/records/plans/pending/p.ipd.md")
        row = self._row(item)
        resolved = self._LS.resolve(self._LS.FAMILY_PLANS, "approved")
        code = resolved.style.color
        prefix = f"\033[1;38;5;{code}m"
        glyph_prefix = f"\033[38;5;{code}m"
        glyph = self._LS.style_for(resolved.stage).unicode
        self.assertIn(f"{glyph_prefix}{glyph}\033[0m", row)
        self.assertIn(f"{prefix}approved\033[0m", row)
        self.assertIn(f"{prefix}aaa111\033[0m", row)
        self.assertTrue(row.startswith("plan     "))
        self.assertNotIn(f"\033[1;38;5;{att._TREE_COLOR_256}mplan", row)

        expected = {
            ("plans", "auto-approved"): self._LS.READY,
            ("backlog", "graduated"): self._LS.ACTIVE,
            ("research", "archive"): self._LS.PARKED,
        }
        for (tree, status), stage in expected.items():
            resolved = self._LS.resolve(att._LIFECYCLE_FAMILY_BY_TREE[tree], status)
            self.assertEqual(resolved.stage, stage)
            item = self._item(tree, status, f".aw/records/{tree}/x.md")
            row = self._row(item)
            style = resolved.style
            self.assertIn(f"\033[38;5;{style.color}m{style.unicode}\033[0m", row)

        with self.assertRaises(A.UnknownNativeStatus):
            A.class_of("plans", "bogus-status")

    def test_glyph_rendering_and_ansi_free_machine_output(self):
        blocked = self._item(
            "specs", "deferred", ".aw/records/specs/s.spec.md", id6="bbb222"
        )
        ready = self._item(
            "plans", "approved", ".aw/records/plans/pending/p.ipd.md", id6="ccc333"
        )
        blocked_glyph = self._LS.style_for(self._LS.BLOCKED).unicode
        ready_glyph = self._LS.style_for(self._LS.READY).unicode
        self.assertEqual(len(blocked_glyph), 2)
        self.assertEqual(self._T.visible_width(blocked_glyph), 1)
        self.assertEqual(len(ready_glyph), 1)

        plain = att.render_table(
            [blocked, ready], [], show_all=True, term=self._T.Term(color=False)
        )
        rows = {
            "deferred": [ln for ln in plain.splitlines() if "bbb222" in ln][0],
            "approved": [ln for ln in plain.splitlines() if "ccc333" in ln][0],
        }
        self.assertEqual(
            self._T.visible_width(rows["deferred"].split("deferred")[0]),
            self._T.visible_width(rows["approved"].split("approved")[0]),
        )
        self.assertIn(blocked_glyph, rows["deferred"])
        self.assertNotIn("\u26a0\ufe0f", plain)

        payload = att.render_json([ready], [])
        self.assertNotIn("\033", payload)
        board = att.render_board(
            [ready], [], show_all=True, term=self._T.Term(color=False)
        )
        self.assertNotIn("\033", board)
        self.assertIn("- [plans] .aw/records/plans/pending/p.ipd.md (approved)", board)


# ======================================================================================
# attcor `83tuz-din21`: the attention-view correctness and drift-audit fixes.
#
# One class per execution item, so a failure names the fix it belongs to. Each class states the
# DEFECT it pins, because several of these conditions are invisible on the live repository tree and a
# test written against that tree would pass with the bug intact.
# ======================================================================================


def _mk_plan(
    dirpath: Path, *, setid: str, order: str, id6: str, slug: str, body: str
) -> Path:
    """Write a clustered-name plan file and return its path."""

    dirpath.mkdir(parents=True, exist_ok=True)
    p = dirpath / f"20260101-{setid}-{order}-{id6}-{slug}.ipd.md"
    p.write_text(body, encoding="utf-8")
    return p


def _check_args(root: Path, **kw):
    """An argparse Namespace for a `--check` run, with every filter defaulted off."""

    base = dict(
        dir=str(root),
        check=True,
        format=None,
        agent=False,
        json=False,
        no_color=True,
        all=False,
        types=[],
        status=[],
        priority=[],
        blocking=[],
        readiness=[],
        open_questions=False,
        selectors=[],
        long=False,
        details=False,
    )
    base.update(kw)
    return argparse.Namespace(**base)


class DriftSurvivesEveryNarrowingTests(unittest.TestCase):
    """E-01: `--check` must FAIL CLOSED under every narrowing, not just the bare invocation.

    THE DEFECT: each filter pruned `drift` down to the paths of the SURVIVING ITEMS. An artifact that
    fails to parse yields drift and NO item (`_plans_record` returns `(None, drift)`; `scan` skips the
    `None` record AFTER extending drift), so its violation matched no surviving path and was silently
    DELETED. Measured before the fix with one unparseable plan present: bare `--check` exited 1,
    `-t plans --check` exited 0, and a selector narrowing exited 0. The spec's Section 8.6 requires
    `--check` to "never silently skip a malformed included artifact".

    THE PRUNE EXISTED AT THREE SITES (types, selectors, and the combined status/priority/blocking/
    readiness/open-questions/run-status site), so this class exercises all three: fixing one would
    have left two live, which is how the bug hid.
    """

    def _fixture(self, tmp: Path) -> Path:
        _chain.write_metadata_schema(tmp, 2)
        rb = RecordBuilder(tmp)
        # A GOOD plan, so the plans tree has a surviving item and the narrowing is not vacuous.
        rb.plan(
            title="good",
            when="2026-01-01",
            set="fix",
            order=1,
            id6="aaaaaa",
            slug="good",
            status="to-review",
            history=["- 2026-01-01 draft (t): created."],
        )
        # The UNPARSEABLE plan: an unknown status yields drift and a degraded item.
        rb.plan(
            title="bad",
            when="2026-01-01",
            set="fix",
            order=2,
            id6="bbbbbb",
            slug="bad",
            status="to-review",
            history=["- 2026-01-01 draft (t): created."],
            raw_fields={"Status": "frobnicated"},
        )
        rb.spec(
            title="s",
            when="2026-01-01",
            set="cccccc",
            order=1,
            slug="s",
            status="approved",
            id6="cccccc",
            history=["- 2026-01-01 draft (t): created."],
            body="## Body\n\nx",
        )
        return tmp

    def _run_check(self, root: Path, **kw):
        buf = io.StringIO()
        with mock.patch.object(att, "stranded_lane_drift", return_value=[]):
            with redirect_stdout(buf):
                rc = att.run(_check_args(root, **kw))
        return rc, buf.getvalue()

    def test_drift_survives_narrowings_and_pruning(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._fixture(Path(td))

            for label, kw in (
                ("bare", {}),
                ("--types plans", dict(types=["plans"])),
                ("a selector", dict(selectors=["aaaaaa"])),
                ("--status to-review", dict(status=["to-review"])),
            ):
                rc, out = self._run_check(root, **kw)
                self.assertEqual(
                    rc,
                    1,
                    f"--check must FAIL CLOSED under {label}; got exit {rc}. Output:\n{out}",
                )
                self.assertIn("attention.unknown-status", out)
                self.assertIn("bbbbbb", out)

            # Drift from unselected tree pruned
            RecordBuilder(root).spec(
                title="bad",
                when="2026-01-01",
                set="dddddd",
                order=1,
                slug="bad",
                id6="dddddd",
                history=["- 2026-01-01 draft (t): created."],
                raw_fields={"Status": "frobnicated"},
            )
            rc_p, out_p = self._run_check(root, types=["plans"])
            self.assertEqual(rc_p, 1, out_p)
            self.assertIn("bbbbbb", out_p)
            self.assertNotIn("dddddd", out_p)

            # Stranded lane drift suppressed under explicit narrowing
            lane = core_Drift("aw/lane/lane01", "attention.lane-stranded", "stranded")
            with mock.patch.object(att, "stranded_lane_drift", return_value=[lane]):
                buf_bare = io.StringIO()
                with redirect_stdout(buf_bare):
                    att.run(_check_args(root))
                buf_narrow = io.StringIO()
                with redirect_stdout(buf_narrow):
                    att.run(_check_args(root, types=["plans"]))
            self.assertIn("attention.lane-stranded", buf_bare.getvalue())
            self.assertNotIn("attention.lane-stranded", buf_narrow.getvalue())


class SpecDriftLocationIsRepoRelativeTests(unittest.TestCase):
    _SPEC_BODY = RecordBuilder().spec(
        title="bad",
        id6="aaaaaa",
        history=["- 2026-01-01 draft (t): created."],
        raw_fields={"Status": "frobnicated"},
        text_only=True,
    )

    def test_spec_drift_location_is_repo_relative(self):
        from agent_workflows import specs as specs_mod

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rel = ".aw/records/specs/20260101-aaaaaa-01-aaaaaa-bad.spec.md"
            p = root / rel
            p.parent.mkdir(parents=True)
            p.write_text(self._SPEC_BODY, encoding="utf-8")

            drift = specs_mod.validate_spec(p, self._SPEC_BODY)
            self.assertTrue(drift)
            for d in drift:
                self.assertEqual(d.location, rel)
                self.assertNotIn(str(root), d.location)

            # Legacy layout
            rel_leg = ".agents/docs/specs/bad.md"
            p_leg = root / rel_leg
            p_leg.parent.mkdir(parents=True)
            p_leg.write_text(self._SPEC_BODY, encoding="utf-8")
            drift_leg = specs_mod.validate_spec(p_leg, self._SPEC_BODY)
            self.assertTrue(drift_leg)
            self.assertEqual(drift_leg[0].location, rel_leg)

            # Already relative path
            drift_rel = specs_mod.validate_spec(Path("s.md"), self._SPEC_BODY)
            self.assertTrue(drift_rel)
            self.assertEqual(drift_rel[0].location, "s.md")

            # Human and JSON surfaces
            _chain.write_metadata_schema(root, 2)
            human = io.StringIO()
            with mock.patch.object(att, "stranded_lane_drift", return_value=[]):
                with redirect_stdout(human):
                    rc = att.run(_check_args(root, types=["specs"]))
            self.assertEqual(rc, 1, human.getvalue())
            self.assertIn(rel, human.getvalue())
            self.assertNotIn(str(root), human.getvalue())

            payload = io.StringIO()
            with mock.patch.object(att, "stranded_lane_drift", return_value=[]):
                with mock.patch("sys.stdout", payload):
                    att.run(
                        _check_args(root, check=False, format="json", types=["specs"])
                    )
            obj = json.loads(payload.getvalue())
            self.assertIn(rel, [v["location"] for v in obj["violations"]])
            self.assertNotIn(str(root), payload.getvalue())


class BlockingNextResolvesAgainstThePlannedReleaseTests(unittest.TestCase):
    def _fixture(self, tmp: Path, *, planned: bool = True) -> Path:
        rb = RecordBuilder(tmp)
        rb.release(
            version="1.0.0",
            id6="pppppp",
            when="2026-01-01",
            set="pppppp",
            order=1,
            slug="1-0-0",
            status="planned" if planned else "shipped",
            body="# Release: 1.0.0\n\n## Summary\n\nx.",
        )
        rb.release(
            version="0.9.0",
            id6="ssssss",
            when="2025-12-01",
            set="ssssss",
            order=1,
            slug="0-9-0",
            status="shipped",
            body="# Release: 0.9.0\n\n## Summary\n\nx.",
        )
        for order, id6, gate in (
            (1, "aaaaaa", "next"),
            (2, "bbbbbb", "ssssss"),
            (3, "cccccc", "pppppp"),
        ):
            rb.backlog(
                id6=id6,
                when="2026-01-01",
                status="open",
                set="b",
                order=order,
                slug="gate",
                priority="high",
                work_kind="chore",
                blocks_release=gate,
                summary="fixture",
                history=["- 2026-01-01 created (aw backlog): fixture"],
            )
        return tmp

    def test_blocking_next_resolves_against_planned_release(self):
        with tempfile.TemporaryDirectory() as td:
            root = self._fixture(Path(td), planned=True)
            items, drift = att.scan(root)
            self.assertEqual(drift, [])
            filters = att.parse_blocking_filters(["next"])
            matched = {it.id for it in items if att.matches_blocking(it, filters, root)}
            self.assertEqual(matched, {"aaaaaa", "cccccc"})

        # With no planned release
        with tempfile.TemporaryDirectory() as td:
            root_no_plan = self._fixture(Path(td), planned=False)
            items_np, _ = att.scan(root_no_plan)
            next_filters = att.parse_blocking_filters(["next"])
            self.assertEqual(
                [
                    it.id
                    for it in items_np
                    if att.matches_blocking(it, next_filters, root_no_plan)
                ],
                [],
            )
            any_filters = att.parse_blocking_filters(["any"])
            self.assertEqual(
                {
                    it.id
                    for it in items_np
                    if att.matches_blocking(it, any_filters, root_no_plan)
                },
                {"aaaaaa", "bbbbbb", "cccccc"},
            )


class DispositionMismatchFiresUnderTheModernLayoutTests(unittest.TestCase):
    def _rules_for(self, root: Path):
        items, drift = att.scan(root)
        return [(d.location, d.rule) for d in drift]

    def test_disposition_mismatch_fires_under_modern_layout(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _chain.write_metadata_schema(root, 2)
            rb = RecordBuilder(root)
            rb.plan(
                title="mismatch",
                when="2026-01-01",
                set="d",
                order=1,
                id6="aaaaaa",
                slug="mismatch",
                status="superseded",
                disposition="executed",
                history=["- 2026-01-01 draft (t): created."],
            )
            found = self._rules_for(root)
            self.assertIn(
                (
                    ".aw/records/plans/executed/20260101-d-01-aaaaaa-mismatch.ipd.md",
                    "attention.disposition-mismatch",
                ),
                found,
            )

            # Archive sharded plan
            ctx = _meta.legacy_context(root)
            _meta.create(
                "bbbbbb",
                "ipd",
                {
                    "title": "mismatch",
                    "plan_role": "child",
                    "status": "superseded",
                    "set": "d",
                    "order": 2,
                },
                "# IPD: mismatch\n",
                destination="plans/executed/202609/20260101-d-02-bbbbbb-shard.ipd.md",
                project_context=ctx,
                dry_run=False,
            )
            found_shard = self._rules_for(root)
            self.assertIn(
                (
                    ".aw/records/plans/executed/202609/20260101-d-02-bbbbbb-shard.ipd.md",
                    "attention.disposition-mismatch",
                ),
                found_shard,
            )

            # Matching status and non-terminal status emit nothing
            rb.plan(
                title="ok",
                when="2026-01-01",
                set="d",
                order=3,
                id6="cccccc",
                slug="ok",
                status="superseded",
                disposition="superseded",
                history=["- 2026-01-01 draft (t): created."],
            )
            rb.plan(
                title="draft",
                when="2026-01-01",
                set="d",
                order=4,
                id6="dddddd",
                slug="draft-in-executed",
                status="draft",
                disposition="executed",
                history=["- 2026-01-01 draft (t): created."],
            )
            mismatches = [
                loc
                for loc, r in self._rules_for(root)
                if r == "attention.disposition-mismatch"
            ]
            self.assertEqual(len(mismatches), 2)


class PriorityMedAliasTests(unittest.TestCase):
    def test_priority_med_alias(self):
        from agent_workflows import cli

        self.assertEqual(
            att.parse_priority_filters(["med"]), att.parse_priority_filters(["medium"])
        )
        item_med = att.Item(
            "aaaaaa", "p.md", "backlog", "open", A.READY, None, None, priority="medium"
        )
        item_high = att.Item(
            "bbbbbb", "q.md", "backlog", "open", A.READY, None, None, priority="high"
        )
        for token in ("med", "medium"):
            filters = att.parse_priority_filters([token])
            self.assertTrue(att.matches_priority(item_med, filters), token)
            self.assertFalse(att.matches_priority(item_high, filters), token)

        self.assertEqual(A.PRIORITY_ORDER, ("high", "medium", "low"))
        self.assertEqual(att._PRIORITY_SORT_RANK, {"high": 0, "medium": 1, "low": 2})

        parser = cli._build_parser()
        for argv in (
            ["backlog", "set", "done", "aaaaaa", "--priority", "med"],
            ["specs", "set", "x.md", "--priority", "med"],
        ):
            with self.assertRaises(SystemExit):
                with redirect_stderr(io.StringIO()):
                    parser.parse_args(argv)


class NameGrammarAgreesWithTheNamingAuthorityTests(unittest.TestCase):
    def test_name_grammar_agrees_with_naming_authority(self):
        from agent_workflows import artifact_naming as an

        items, _drift = att.scan(REPO_ROOT)
        conformant = 0
        mismatches = []
        for it in items:
            name = Path(it.path).name
            m = an.parse_clustered(name)
            if m is None:
                continue
            conformant += 1
            expected = (m.group("set"), int(m.group("nn")))
            got = att._name_grammar_fields(it.path)
            if got != expected:
                mismatches.append((name, got, expected))
        self.assertGreater(conformant, 100)
        self.assertEqual(mismatches, [])

        self.assertEqual(
            att._name_grammar_fields(
                ".aw/records/plans/pending/20260917-gate-contract-01-66kib-qek79-some-slug.ipd.md"
            ),
            ("gate-contract", 1),
        )

        stem = "20260101-foo-12-abc123-bar-01-def456-slug.ipd.md"
        m = an.parse_clustered(stem)
        assert m is not None
        self.assertEqual((m.group("set"), int(m.group("nn"))), ("foo", 12))
        self.assertEqual(att._name_grammar_fields(stem), ("foo", 12))

        self.assertEqual(
            att._name_grammar_fields(
                ".aw/records/specs/20260808-1945-01-attention-registry.spec.md"
            ),
            (None, None),
        )
        self.assertEqual(
            att._name_grammar_fields(
                ".aw/records/research/20260826-awclia-03-55has-nik40-aw-cli-naming-ia.gemini31pro.research-report.md"
            ),
            ("awclia", 3),
        )


class BlocksReleaseDashSortsAsAbsentTests(unittest.TestCase):
    def test_blocks_release_dash_sorts_as_absent(self):
        def mk(i, br):
            return att.Item(
                i, f"p/{i}.md", "plans", "draft", A.READY, None, None, blocks_release=br
            )

        items = [mk("dashes", "-"), mk("real01", "next"), mk("none01", None)]
        ordered, _notices = att.sort_items_with_notices(
            items, "blocking", repo_root=REPO_ROOT
        )
        self.assertEqual([it.id for it in ordered][0], "real01")
        self.assertEqual({it.id for it in ordered[1:]}, {"dashes", "none01"})

        dash = att.Item(
            "aaaaaa", "p.md", "plans", "draft", A.READY, None, None, blocks_release="-"
        )
        absent = att.Item("bbbbbb", "q.md", "plans", "draft", A.READY, None, None)
        self.assertEqual(
            att._order_key(dash, "blocking", None),
            att._order_key(absent, "blocking", None),
        )


class UnbulletedFrontmatterDetailTests(unittest.TestCase):
    def test_unbulleted_frontmatter_detail(self):
        # Legacy frontmatter and bullet parsing is the subject of _extract_detail.
        text = "---\nid: aaaaaa\nstatus: todo\nsummary: The real summary.\n---\n\n# Research: a title\n"
        self.assertEqual(att._extract_detail(text), ("summary", "The real summary."))

        text_noh1 = "---\nid: aaaaaa\nstatus: todo\nsummary: Only the summary exists.\n---\n\nbody text\n"
        self.assertEqual(
            att._extract_detail(text_noh1), ("summary", "Only the summary exists.")
        )

        text_body = "---\nid: aaaaaa\nstatus: todo\n---\n\n# Real Title\n\n```yaml\nsummary: THIS IS QUOTED PROSE\n```\n"
        kind, val = att._extract_detail(text_body)
        self.assertEqual((kind, val), ("title", "Real Title"))
        self.assertNotIn("QUOTED PROSE", val or "")

        plan = "# IPD: p\n\n- Status: to-review\n- Id: aaaaaa\n- Scope: the declared scope\n"
        self.assertEqual(att._extract_detail(plan), ("scope", "the declared scope"))
        both = "---\nid: aaaaaa\nsummary: the frontmatter one\n---\n\n# T\n\n- Summary: the bulleted one\n"
        self.assertEqual(att._extract_detail(both), ("summary", "the bulleted one"))

        self.assertEqual(
            att._extract_detail("# Just A Title\n\nbody\n"), ("title", "Just A Title")
        )


class StatusAndReadinessColumnCollisionTests(unittest.TestCase):
    def _item(self, id6, status, readiness=None):
        return att.Item(
            id6,
            f".aw/records/plans/pending/20260101-t-01-{id6}-x.ipd.md",
            "plans",
            status,
            A.ACTIVE,
            None,
            None,
            readiness=readiness,
        )

    def test_status_and_readiness_column_collisions(self):
        rows = att.render_table(
            [self._item("aaaaaa", "implementing"), self._item("bbbbbb", "implemented")],
            [],
            show_all=True,
            term=att.T.Term(color=False),
        )
        line_ing = [ln for ln in rows.splitlines() if "aaaaaa" in ln][0]
        line_ed = [ln for ln in rows.splitlines() if "bbbbbb" in ln][0]
        # Status word follows Type, SetID, N, ID, glyph (token index 5)
        self.assertNotEqual(line_ing.split()[5], line_ed.split()[5])
        self.assertNotIn("implemen ", line_ing)

        rows_r = att.render_table(
            [
                self._item("cccccc", "approved", "go"),
                self._item("dddddd", "reviewed", "go-pending-approval"),
            ],
            [],
            show_all=True,
            term=att.T.Term(color=False),
        )
        self.assertIn("go-pend?", rows_r)
        self.assertNotIn("go-pendin", rows_r)

        colored = att.render_table(
            [
                self._item("cccccc", "approved", "go"),
                self._item("dddddd", "reviewed", "go-pending-approval"),
                self._item("eeeeee", "draft", "no-go"),
            ],
            [],
            show_all=True,
            term=att.T.Term(color=True),
        )
        codes = {}
        for token in ("go", "go-pend?", "no-go"):
            m = re.search(r"\033\[([0-9;]*)m" + re.escape(token) + r"\033\[0m", colored)
            self.assertIsNotNone(m)
            assert m is not None
            codes[token] = m.group(1)
        self.assertEqual(len(set(codes.values())), 3)

        statuses = (
            "not-executed",
            "superseded",
            "to-review",
            "reviewed",
            "approved",
            "auto-approved",
            "executed",
            "implementing",
            "implemented",
        )
        items = [self._item(f"id{i:04d}", s) for i, s in enumerate(statuses)]
        plain = att.render_table(items, [], show_all=True, term=att.T.Term(color=False))
        body = [ln for ln in plain.splitlines() if re.search(r"\bid\d{4}\b", ln)]
        self.assertEqual(len(body), len(statuses))
        widths = {att.T.visible_width(ln) for ln in body}
        self.assertEqual(len(widths), 1)

        for status in (
            "implementing",
            "implemented",
            "to-review",
            "superseded",
            "not-executed",
            "auto-approved",
        ):
            self.assertEqual(att._abbrev_status(status), status)
            self.assertIn(status, plain)
        self.assertLessEqual(len(att._abbrev_readiness("go-pending-approval")), 9)


class NoProjectAgentEnvelopeTests(unittest.TestCase):
    def _run_from_nowhere(self, **kw):
        base = dict(
            dir=None,
            check=False,
            format=None,
            agent=False,
            json=False,
            no_color=True,
            all=False,
            types=[],
            status=[],
            priority=[],
            blocking=[],
            readiness=[],
            open_questions=False,
            selectors=[],
            long=False,
            details=False,
        )
        base.update(kw)
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as td:
            os.chdir(td)
            try:
                out, err = io.StringIO(), io.StringIO()
                old_out, old_err = sys.stdout, sys.stderr
                sys.stdout, sys.stderr = out, err
                try:
                    rc = att.run(argparse.Namespace(**base))
                finally:
                    sys.stdout, sys.stderr = old_out, old_err
                return rc, out.getvalue(), err.getvalue(), td
            finally:
                os.chdir(cwd)

    def test_no_project_agent_envelope(self):
        from agent_workflows import agent_schema, cli

        rc, out, err, td = self._run_from_nowhere(agent=True)
        self.assertEqual(rc, 2)
        self.assertTrue(out.strip())
        rec = json.loads(out.splitlines()[0])
        self.assertEqual(rec["schema"], "aw.agent/v1")
        self.assertEqual(rec["outcome"], "cannot-run")
        self.assertEqual(rec["exit"], 2)
        self.assertEqual(agent_schema.validate_agent_record(rec), [])

        rc_j, out_j, _, _ = self._run_from_nowhere(format="json")
        self.assertEqual(rc_j, 2)
        obj = json.loads(out_j)
        self.assertEqual(obj["status"], "cannot-run")
        self.assertEqual(obj["exit_code"], 2)

        self.assertNotIn(td, out)
        self.assertNotIn("/home/", out)
        self.assertNotIn(td, out_j)
        self.assertNotIn("/home/", out_j)

        rc_h, out_h, err_h, _ = self._run_from_nowhere()
        # Human exit 3 was retired to 2 by backlog 79cen-yus24 (IPD 68nix-tir73); full matrix owned by
        # tests/test_no_project_exit_is_cannot_run.py.
        self.assertEqual(rc_h, 2)
        self.assertEqual(out_h, "")
        self.assertIn("no AW project found", err_h)

        parser = cli._build_parser()
        args = parser.parse_args(["att", "--arcive-state", "running"])
        self.assertEqual(args.run_status, ["running"])
        self.assertEqual(args.arcive_state, ["running"])


def _attsel_repo(tmp: Path) -> Path:
    _chain.write_metadata_schema(tmp, 2)
    rb = RecordBuilder(tmp)
    rb.spec(
        title="s",
        when="2026-08-08",
        set="s",
        order=1,
        slug="s",
        status="approved",
        id6="spc001",
        author="t",
        history=["- 2026-08-08 draft (t): created."],
        body="## Body\n\nx",
    )
    rb.plan(
        title="p",
        when="2026-08-08",
        set="x",
        order=1,
        slug="p",
        status="draft",
        id6="abc123",
        history=["- 2026-08-08 draft (t): created."],
    )
    rb.research(
        id6="def456",
        when="2026-08-08",
        set="rset",
        order=0,
        slug="r",
        status="active",
        research_kind="survey",
        body="\n# r\n\n## Workflow history\n- 2026-08-08 draft (t): x.\n",
    )
    rb.backlog(
        id6="prk001",
        when="2026-08-08",
        status="parked",
        set="b",
        order=1,
        slug="b",
        priority="medium",
        work_kind="chore",
        summary="a parked maybe",
        history=["- 2026-08-08 parked (t): created."],
    )
    return tmp


def _attsel_args(root: Path, **kw) -> argparse.Namespace:
    base = dict(
        dir=str(root),
        format=None,
        check=False,
        selectors=[],
        no_color=True,
        all=False,
        long=False,
        types=[],
        status=[],
        priority=[],
        blocking=[],
        readiness=[],
        open_questions=False,
        agent=False,
        json=False,
        id6_only=False,
        paths=False,
        filenames=False,
        details=False,
        order_by=None,
        runs=False,
        active=False,
        not_active=False,
        run_status=[],
        arcive_state=[],
        active_state=[],
    )
    base.update(kw)
    return argparse.Namespace(**base)


def _attsel_run(root: Path, **kw):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = att.run(_attsel_args(root, **kw))
    return rc, out.getvalue(), err.getvalue()


class SelectorNoMatchIsReportedTests(unittest.TestCase):
    def test_selector_no_match_is_reported(self):
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))

            rc, out, err = _attsel_run(root, selectors=["zzzzzz"])
            self.assertEqual(rc, att.EXIT_UNRESOLVED_SELECTOR)
            self.assertEqual(rc, 2)
            self.assertEqual(out, "")
            self.assertIn("zzzzzz", err)

            rc_b, out_b, err_b = _attsel_run(
                root, selectors=["def456"], types=["plans"]
            )
            self.assertEqual(rc_b, 0)
            self.assertEqual(err_b, "")

            rc_c, out_c, err_c = _attsel_run(root, selectors=["abc123"])
            self.assertEqual(rc_c, 0)
            self.assertIn("abc123", out_c)
            self.assertEqual(err_c, "")

            rc_sub, _, err_sub = _attsel_run(root, selectors=[".aw"])
            self.assertEqual(rc_sub, 0)
            self.assertEqual(err_sub, "")

            rc_j, out_j, _ = _attsel_run(root, selectors=["zzzzzz"], format="json")
            self.assertEqual(rc_j, att.EXIT_UNRESOLVED_SELECTOR)
            payload = json.loads(out_j)
            self.assertEqual(payload["outcome"], "cannot-run")
            self.assertEqual(payload["unresolved_selectors"], ["zzzzzz"])

            rc_bare, _, err_bare = _attsel_run(root, selectors=[])
            self.assertEqual(rc_bare, 0)
            self.assertEqual(err_bare, "")

    def test_surface_agent_no_match(self):
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            rc, out, err = _attsel_run(root, selectors=["zzzzzz"], agent=True)
            self.assertEqual(rc, att.EXIT_UNRESOLVED_SELECTOR)
            self.assertEqual(err, "")
            payload = json.loads(out)
            agent_schema.assert_valid_agent_record(payload)
            self.assertEqual(payload["outcome"], "cannot-run")
            self.assertEqual(payload["unresolved_selectors"], ["zzzzzz"])

    def test_surface_json_no_match(self):
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            rc, out, err = _attsel_run(root, selectors=["zzzzzz"], json=True)
            self.assertEqual(rc, att.EXIT_UNRESOLVED_SELECTOR)
            self.assertEqual(err, "")
            payload = json.loads(out)
            agent_schema.assert_valid_agent_record(payload)
            self.assertEqual(payload["outcome"], "cannot-run")
            self.assertEqual(payload["unresolved_selectors"], ["zzzzzz"])

    def test_surface_check_no_match(self):
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            rc, out, err = _attsel_run(root, selectors=["zzzzzz"], check=True)
            self.assertEqual(rc, att.EXIT_UNRESOLVED_SELECTOR)
            self.assertEqual(out, "")
            self.assertIn("zzzzzz", err)
            self.assertNotIn("aw attention --check: the view is valid.", err)
            self.assertNotIn("aw attention --check: the view is valid.", out)
            # Refusal is separate from drift: no drift or contract violations appended
            self.assertNotIn("drift", err.lower())

    def test_surface_check_agent_no_match(self):
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            rc, out, err = _attsel_run(
                root, selectors=["zzzzzz"], check=True, agent=True
            )
            self.assertEqual(rc, att.EXIT_UNRESOLVED_SELECTOR)
            self.assertEqual(err, "")
            payload = json.loads(out)
            agent_schema.assert_valid_agent_record(payload)
            self.assertEqual(payload["outcome"], "cannot-run")
            self.assertIs(payload["verified"], False)
            self.assertIs(payload["complete"], False)
            self.assertEqual(payload["unresolved_selectors"], ["zzzzzz"])
            self.assertNotIn("the view is valid.", out)
            self.assertNotIn("diagnostics", payload)

    def test_surface_id_list_mode_no_match(self):
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            rc, out, err = _attsel_run(root, selectors=["zzzzzz"], id6_only=True)
            self.assertEqual(rc, att.EXIT_UNRESOLVED_SELECTOR)
            self.assertEqual(out, "")
            self.assertIn("zzzzzz", err)

    def test_surface_paths_list_mode_no_match(self):
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            rc, out, err = _attsel_run(root, selectors=["zzzzzz"], paths=True)
            self.assertEqual(rc, att.EXIT_UNRESOLVED_SELECTOR)
            self.assertEqual(out, "")
            self.assertIn("zzzzzz", err)

    def test_surface_filenames_list_mode_no_match(self):
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            rc, out, err = _attsel_run(root, selectors=["zzzzzz"], filenames=True)
            self.assertEqual(rc, att.EXIT_UNRESOLVED_SELECTOR)
            self.assertEqual(out, "")
            self.assertIn("zzzzzz", err)

    def test_surface_mixed_matched_and_unmatched(self):
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            rc, out, err = _attsel_run(root, selectors=["abc123", "zzzzzz"], agent=True)
            self.assertEqual(rc, att.EXIT_UNRESOLVED_SELECTOR)
            payload = json.loads(out)
            agent_schema.assert_valid_agent_record(payload)
            self.assertEqual(payload["outcome"], "cannot-run")
            self.assertEqual(payload["matched_selectors"], ["abc123"])
            self.assertEqual(payload["unresolved_selectors"], ["zzzzzz"])

    def test_downstream_filter_emptied_match_exits_clean(self):
        # F-09 control: matched token filtered to empty by --status exits 0 with clean empty message
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            rc, out, err = _attsel_run(root, selectors=["abc123"], status=["done"])
            self.assertEqual(rc, 0)
            self.assertIn("0 artifacts shown", out)
            self.assertEqual(err, "")


class SelectorVocabularyExemptionTests(unittest.TestCase):
    """Pin the derived vocabulary exemption over all six derivation sources, type aliases,
    drift-free exit 0, refusable predicate, and case-insensitivity (IPD 82qoq-zim38 E-03)."""

    def test_vocabulary_derives_from_all_six_sources(self):
        # Snapshot the contract sources before deriving vocabulary so that an in-memory patch bites
        tracked_trees = tuple(A.TRACKED_TREES)
        attention_classes = tuple(A.ATTENTION_CLASSES)
        class_maps = {t: dict(m) for t, m in A.CLASS_MAPS.items()}
        priorities = tuple(backlog_mod.PRIORITIES)
        run_status_aliases = dict(att._RUN_STATUS_ALIASES)
        try:
            from agent_workflows import run_viewer

            abandoned_token = str(run_viewer.ABANDONED).lower().rstrip("?")
        except Exception as exc:
            self.fail(f"run_viewer.ABANDONED required for vocabulary derivation: {exc}")

        vocab = att.selector_vocabulary()

        # (1) A.TRACKED_TREES (coverage assertion: fully redundant with TYPE_ALIASES)
        for tree in tracked_trees:
            self.assertIn(
                str(tree).lower(),
                vocab,
                f"TRACKED_TREES token {tree} missing from vocabulary",
            )

        # (2) A.ATTENTION_CLASSES (bite test: ready is unique to it)
        for cls in attention_classes:
            self.assertIn(
                str(cls).lower(),
                vocab,
                f"ATTENTION_CLASSES token {cls} missing from vocabulary",
            )

        # (3) A.CLASS_MAPS native statuses across all trees (bite test: 22 tokens unique)
        for _tree, class_map in class_maps.items():
            for st in class_map.keys():
                self.assertIn(
                    str(st).lower(),
                    vocab,
                    f"CLASS_MAPS token {st} missing from vocabulary",
                )

        # (4) backlog.PRIORITIES (bite test: 3 tokens unique)
        for p in priorities:
            self.assertIn(
                str(p).lower(),
                vocab,
                f"PRIORITIES token {p} missing from vocabulary",
            )

        # (5) att._RUN_STATUS_ALIASES keys and values (bite test: 18 tokens unique)
        for k, v in run_status_aliases.items():
            self.assertIn(
                str(k).lower(),
                vocab,
                f"_RUN_STATUS_ALIASES key {k} missing from vocabulary",
            )
            self.assertIn(
                str(v).lower(),
                vocab,
                f"_RUN_STATUS_ALIASES value {v} missing from vocabulary",
            )

        # (6) run_viewer.ABANDONED (bite test: 1 token unique)
        self.assertIn(
            abandoned_token,
            vocab,
            f"run_viewer.ABANDONED token {abandoned_token} missing from vocabulary",
        )

    def test_vocabulary_includes_type_aliases(self):
        # Type aliases, including type names accepted by CLI but not scanned (e.g. roadmaps, walkthroughs)
        type_aliases = dict(att.TYPE_ALIASES)
        vocab = att.selector_vocabulary()
        for k, v in type_aliases.items():
            self.assertIn(
                str(k).lower(),
                vocab,
                f"TYPE_ALIASES key {k} missing from vocabulary",
            )
            self.assertIn(
                str(v).lower(),
                vocab,
                f"TYPE_ALIASES value {v} missing from vocabulary",
            )

    def test_unmatched_vocabulary_token_exits_clean_in_drift_free_repo(self):
        # A vocabulary token matching nothing in a drift-free repo exits 0
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            # Human surface
            rc, out, err = _attsel_run(root, selectors=["reusable"])
            self.assertEqual(rc, 0)
            self.assertIn("0 artifacts shown", out)
            self.assertEqual(err, "")

            # Machine surface
            rc_m, out_m, err_m = _attsel_run(root, selectors=["reusable"], agent=True)
            self.assertEqual(rc_m, 0)
            payload = json.loads(out_m)
            self.assertEqual(payload["outcome"], "clean")
            self.assertNotIn("unresolved_selectors", payload)

    def test_selector_match_facts_refusable(self):
        vocab = att.selector_vocabulary()
        smf = att.SelectorMatchFacts(
            matched=(),
            unmatched=("reusable", "zzzzzz"),
            invalid=(),
            vocabulary=tuple(vocab),
        )
        self.assertNotIn("reusable", smf.refusable)
        self.assertIn("zzzzzz", smf.refusable)

    def test_case_insensitivity_via_call_path(self):
        # Case-insensitivity: set holds lowercase only, but uppercase selector is exempt when driven
        vocab = att.selector_vocabulary()
        self.assertNotIn("REUSABLE", vocab)
        with tempfile.TemporaryDirectory() as td:
            root = _attsel_repo(Path(td))
            rc, out, err = _attsel_run(root, selectors=["REUSABLE"])
            self.assertEqual(rc, 0)
            self.assertEqual(err, "")


class AttentionMatchingArtifactsCountTests(unittest.TestCase):
    """The board ends with how many artifacts matched, and how many are hidden without --all."""

    def _run(self, root, selectors=(), show_all=False):
        args = argparse.Namespace(
            dir=str(root),
            format=None,
            check=False,
            selectors=list(selectors),
            types=[],
            no_color=True,
            all=show_all,
            long=False,
            details=False,
        )
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            rc = att.run(args)
        return rc, buf.getvalue()

    def _add_done_spec(self, root):
        RecordBuilder(root).spec(
            id6="don002",
            title="done",
            when="2026-08-08",
            set="don002",
            order=1,
            slug="done",
            status="implemented",
            author="t",
            history=["- 2026-08-08 draft (t): created."],
            body="## Body\n\nx",
        )

    def test_count_all_visible(self):
        with tempfile.TemporaryDirectory() as td:
            rc, out = self._run(_mk_repo(Path(td)))
            self.assertEqual(rc, 0)
            self.assertIn("3 artifacts shown\n", out)
            self.assertNotIn("hidden", out)

    def test_count_singular(self):
        with tempfile.TemporaryDirectory() as td:
            rc, out = self._run(_mk_repo(Path(td)), selectors=["abc123"])
            self.assertEqual(rc, 0)
            self.assertIn("1 artifact shown\n", out)
            self.assertNotIn("artifacts shown", out)

    def test_count_names_hidden_terminal_items(self):
        with tempfile.TemporaryDirectory() as td:
            root = _mk_repo(Path(td))
            self._add_done_spec(root)
            _, out = self._run(root)
            self.assertIn(
                "3 artifacts shown (1 done or parked hidden; 4 total matched; use --all)\n",
                out,
            )
            self.assertNotIn("see old stuff", out)

    def test_count_with_all_hides_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            root = _mk_repo(Path(td))
            self._add_done_spec(root)
            _, out = self._run(root, show_all=True)
            self.assertIn("4 artifacts shown\n", out)
            self.assertNotIn("hidden", out)


class PlansIdWindowTests(unittest.TestCase):
    """`_plans_id` must not truncate an id whose `- Id:` line straddles the fast-path window.

    Measured 2026-09-25: with a 2048-char window, plan `28qaq-fex42` (its `- Id:` line at offset 2039)
    rendered on the attention board as `je7`, and executed plan `60dub-wiq60` (offset 2040) as `ud`.
    """

    def _text_with_id_at(self, offset: int, id6: str) -> str:
        # Legacy bullet parsing is the subject of _plans_id window tests.
        prefix = "# IPD: p\n\n- Concern: "
        suffix = f"\n- Id: {id6}\n"
        pad = "x" * (offset - len(prefix) - 1)
        text = f"{prefix}{pad}{suffix}"
        self.assertEqual(text.index(f"- Id: {id6}"), offset)
        return text

    def test_id_straddling_2048_is_read_whole(self):
        for offset in (2039, 2040, 2044, 2047):
            with self.subTest(offset=offset):
                self.assertEqual(
                    att._plans_id(self._text_with_id_at(offset, "28qaq-fex42")),
                    "28qaq-fex42",
                )

    def test_id_straddling_4096_is_read_whole(self):
        # The window edge moved, it did not vanish: a line CUT by the 4096 slice must fall through to
        # the full scan rather than return a fragment. 4086..4089 are the offsets that truncate
        # (the line `- Id: 28qaq-fex42` is 12 chars, so it straddles 4096 when it starts at 4085..4095).
        for offset in range(4084, 4097):
            with self.subTest(offset=offset):
                self.assertEqual(
                    att._plans_id(self._text_with_id_at(offset, "28qaq-fex42")),
                    "28qaq-fex42",
                )


class InboxWaitingCountTests(unittest.TestCase):
    """awinbox Order 03 (`34zac-dux11`, recovering `13not-xay60`): the waiting-`.aw/inbox/`-drops count.

    Every case is built in a TEMPORARY repo. No test here may read the real `.aw/inbox/`: it is
    gitignored, per-checkout, absent in some worktrees, and empties as drops are adopted, so a test
    pinned to it passes on one machine and fails on another.
    """

    def _inbox(self, root: Path) -> Path:
        d = root / ".aw" / "inbox"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def test_missing_directory_counts_zero_and_creates_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.assertEqual(att.inbox_waiting(root), 0)
            # The probe must not create `.aw/` or `.aw/inbox/` by looking for them (write-on-read).
            self.assertFalse((root / ".aw").exists())
            self.assertEqual(sorted(p.name for p in root.iterdir()), [])

    def test_counts_plain_hidden_nonmd_and_nested_entries(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            box = self._inbox(root)
            (box / "a.md").write_text("x", encoding="utf-8")
            (box / "b.md").write_text("x", encoding="utf-8")
            self.assertEqual(att.inbox_waiting(root), 2)
            # A hidden file counts: a genuine hidden drop must not be missed.
            (box / ".hidden-report.md").write_text("x", encoding="utf-8")
            self.assertEqual(att.inbox_waiting(root), 3)
            (box / "notes.txt").write_text("x", encoding="utf-8")  # non-.md counts
            self.assertEqual(att.inbox_waiting(root), 4)
            nested = box / "extracted"  # OQ-02: ONE entry, not walked
            nested.mkdir()
            for i in range(5):
                (nested / f"f{i}.md").write_text("x", encoding="utf-8")
            self.assertEqual(att.inbox_waiting(root), 5)

    def test_bookkeeping_only_inbox_counts_zero(self):
        """F-11: the tree's own `README.md`/`.gitkeep` are scaffolding, not waiting work. Counting
        them would make the nudge permanent on a fully drained inbox on every machine."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            box = self._inbox(root)
            (box / "README.md").write_text("what this lane is", encoding="utf-8")
            (box / ".gitkeep").write_text("", encoding="utf-8")
            self.assertEqual(att.inbox_waiting(root), 0)
            (box / "drop.md").write_text("x", encoding="utf-8")
            self.assertEqual(att.inbox_waiting(root), 1)

    def test_counts_without_opening_any_file(self):
        """THE CENTRAL SAFETY PROOF. A correct count does NOT establish that nothing was read: an
        implementation parsing every drop would also count correctly. So make opening RAISE and
        require the count to succeed anyway. Parsing a drop would let that drop's CONTENT assert an
        identity (`selectors._ID_RE` is position-unanchored and harvests a body-QUOTED `- Id:`)."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            box = self._inbox(root)
            (box / "a.md").write_text(
                RecordBuilder().plan(id6="abc123", text_only=True), encoding="utf-8"
            )
            (box / "b.txt").write_text("x", encoding="utf-8")
            (box / ".c.md").write_text("x", encoding="utf-8")

            def _boom(*a, **kw):
                raise AssertionError("the inbox counter must never OPEN a file")

            with ExitStack() as stack:
                stack.enter_context(mock.patch("builtins.open", _boom))
                for attr in ("open", "read_text", "read_bytes"):
                    stack.enter_context(mock.patch.object(Path, attr, _boom))
                self.assertEqual(att.inbox_waiting(root), 3)

    def test_counter_never_resolves_a_nested_inbox_by_name(self):
        """F-8: `.aw/records/comms/shared/inbox/` is a TRACKED, unrelated comms lane. The counter
        resolves ONE anchored path and must never search for directories called `inbox`."""
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            comms = root / ".aw" / "records" / "comms" / "shared" / "inbox"
            comms.mkdir(parents=True)
            for i in range(4):
                (comms / f"msg{i}.md").write_text("x", encoding="utf-8")
            self.assertEqual(att.inbox_waiting(root), 0)


class InboxFooterNudgeTests(unittest.TestCase):
    """awinbox Order 03 (`34zac-dux11`, recovering `13not-xay60`): the footer line, driven through the HUMAN path deliberately."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = _mk_repo(Path(self._tmp.name))
        (self.root / ".aw" / "records").mkdir(parents=True, exist_ok=True)
        # Isolate global config exactly as tests/test_attention_notices.py does, so `setup_needed`
        # reflects the fixture rather than ambient machine state (test-order independence).
        from agent_workflows import config as _config

        self._orig_is_configured = _config.is_configured
        _config.is_configured = lambda: False

    def tearDown(self) -> None:
        from agent_workflows import config as _config

        _config.is_configured = self._orig_is_configured
        self._tmp.cleanup()

    def _inbox(self) -> Path:
        d = self.root / ".aw" / "inbox"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _human(self, extra=None) -> str:
        """Drive the HUMAN board. `--no-color` keeps the text stable across environments."""
        from agent_workflows import cli

        out = io.StringIO()
        argv = ["attention", "--dir", str(self.root), "--no-color"] + (extra or [])
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            try:
                cli.main(argv)
            except SystemExit:
                pass
        return out.getvalue()

    def _agent(self, extra=None) -> str:
        from agent_workflows import cli

        out = io.StringIO()
        argv = ["attention", "--dir", str(self.root), "--agent"] + (extra or [])
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            try:
                cli.main(argv)
            except SystemExit:
                pass
        return out.getvalue()

    def test_no_line_when_inbox_absent_or_drained(self):
        self.assertNotIn(".aw/inbox/", self._human())
        box = self._inbox()
        self.assertNotIn(".aw/inbox/", self._human())  # present but empty
        (box / "README.md").write_text("x", encoding="utf-8")
        (box / ".gitkeep").write_text("", encoding="utf-8")
        self.assertNotIn(".aw/inbox/", self._human())  # drained, bookkeeping only

    def test_line_shows_count_and_singularizes(self):
        box = self._inbox()
        (box / "one.md").write_text("x", encoding="utf-8")
        self.assertIn("1 file waiting in `.aw/inbox/`", self._human())
        (box / "two.md").write_text("x", encoding="utf-8")
        board = self._human()
        self.assertIn("2 files waiting in `.aw/inbox/`", board)
        self.assertIn("aw adopt", board)  # OQ-03: the verb exists, so name the remedy

    def test_line_composes_with_the_setup_notice_rather_than_replacing_it(self):
        """The nudge composes with the setup notice under an independent if, so both render
        when a repo both needs setup and has waiting drops."""
        from agent_workflows import engine

        engine.write_setup_marker(self.root)
        (self._inbox() / "drop.md").write_text("x", encoding="utf-8")
        board = self._human()
        self.assertIn("TODO: Run `/aw-setup-repo`", board)
        self.assertIn("1 file waiting in `.aw/inbox/`", board)

    def test_no_item_is_created_and_the_class_tally_is_unchanged(self):
        before_items, before_drift = att.scan(self.root)
        before = sorted((it.path, it.attention_class) for it in before_items)
        (self._inbox() / "drop.md").write_text("x", encoding="utf-8")
        after_items, after_drift = att.scan(self.root)
        after = sorted((it.path, it.attention_class) for it in after_items)
        self.assertEqual(before, after)
        self.assertEqual(before_drift, after_drift)

    def test_exit_codes_are_unchanged_by_a_waiting_drop(self):
        """E-03: a gitignored box-local file must never fail `--check`; the exit code stays owned by
        the drift set alone."""
        plain = argparse.Namespace(
            dir=str(self.root), check=False, agent=False, format=None, all=False
        )
        checked = argparse.Namespace(
            dir=str(self.root), check=True, agent=False, format=None, all=False
        )
        with redirect_stdout(io.StringIO()):
            empty_plain, empty_check = att.run(plain), att.run(checked)
        (self._inbox() / "drop.md").write_text("x", encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            full_plain, full_check = att.run(plain), att.run(checked)
        self.assertEqual((empty_plain, empty_check), (0, 0))
        self.assertEqual((full_plain, full_check), (empty_plain, empty_check))

    def test_check_and_json_and_agent_stay_silent(self):
        """The line is a HUMAN-board advisory: `--check` is a validity gate, `--format json` is a
        versioned consumer contract (OQ-01 keeps the count out of it), and `--check --agent` is JSONL."""
        (self._inbox() / "drop.md").write_text("x", encoding="utf-8")
        self.assertNotIn("waiting in `.aw/inbox/`", self._human(["--check"]))
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            att.run(
                argparse.Namespace(
                    dir=str(self.root),
                    check=False,
                    agent=False,
                    format="json",
                    all=False,
                )
            )
        payload = out.getvalue()
        self.assertNotIn("inbox", payload)
        obj = json.loads(payload)
        self.assertEqual(
            list(obj.keys()),
            [
                "schema_version",
                "mapping_version",
                "valid",
                "items",
                "violations",
                "stranded_lanes",
                "parked_questions",
            ],
        )
        self.assertEqual(obj["schema_version"], att.SCHEMA_VERSION)
        self.assertNotIn("inbox", self._agent(["--check"]))

    def test_rendering_the_board_creates_nothing(self):
        (self._inbox() / "drop.md").write_text("x", encoding="utf-8")
        att.scan(self.root)
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self._human()
        after = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(set(before), set(after))
        for p, b in before.items():
            self.assertEqual(after[p], b, f"{p} changed")


class AttentionRunColumnLifecycleTests(unittest.TestCase):
    """Tests for IPD 45fez-mer31: attention Run column shared lifecycle resolver and canonical vocabulary."""

    def test_active_runs_map_totality_over_known_and_legacy_statuses(self):
        from agent_workflows import (
            lifecycle_style as LS,
            platform_lock,
            runner_shared,
            runner_shutdown,
        )

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            runs_dir = repo / ".aw" / "records" / "runs"
            runs_dir.mkdir(parents=True)
            live_dir = runs_dir / "run-20261001T000000Z-100"
            live_dir.mkdir()
            lock_file = live_dir / "driver.lock"
            with platform_lock.held(lock_file):
                all_statuses = sorted(
                    set(runner_shutdown.KNOWN_ITEM_STATUSES)
                    | set(runner_shared.LEGACY_INTEGRATION_STATUS_ALIASES.keys())
                    | set(runner_shared.TERMINAL_STATUS_ALIASES.keys())
                )
                queue = [
                    {"id6": f"t{i:05d}", "status": st}
                    for i, st in enumerate(all_statuses)
                ]
                (live_dir / "state.json").write_text(
                    json.dumps({"queue": queue}), encoding="utf-8"
                )

                rmap = att.get_active_runs_map(repo)
                self.assertEqual(len(rmap), len(all_statuses))
                for i, st in enumerate(all_statuses):
                    val = rmap[f"t{i:05d}"]
                    expected = runner_shared.canonical_run_status(st)
                    self.assertEqual(val, expected, f"{st} -> {val} != {expected}")
                    self.assertNotIn(":", val)
                    self.assertGreaterEqual(len(val), 1)
                    resolved = LS.resolve(LS.FAMILY_RUNNER_ITEM, val)
                    self.assertNotEqual(
                        resolved.stage, LS.UNKNOWN, f"{val} resolved unknown"
                    )
                    self.assertIsNone(
                        resolved.diagnostic, f"{val} diagnostic {resolved.diagnostic}"
                    )

    def test_active_runs_map_multi_run_priority_collapse(self):
        from agent_workflows import platform_lock, runner_shared, runner_shutdown

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            runs_dir = repo / ".aw" / "records" / "runs"
            runs_dir.mkdir(parents=True)

            r1 = runs_dir / "run-20261001T000000Z-100"
            r1.mkdir()
            l1 = r1 / "driver.lock"

            r2 = runs_dir / "run-20261001T000000Z-200"
            r2.mkdir()
            l2 = r2 / "driver.lock"

            with platform_lock.held(l1), platform_lock.held(l2):
                pairs = [
                    ("pair01", "running", "executed", "running"),
                    ("pair02", "queued", "running", "running"),
                    ("pair03", "executed", "fail-gate", "executed"),
                    ("pair04", "fail-gate", "failed", "fail-gate"),
                ]

                (r1 / "state.json").write_text(
                    json.dumps(
                        {"queue": [{"id6": p[0], "status": p[1]} for p in pairs]}
                    ),
                    encoding="utf-8",
                )
                (r2 / "state.json").write_text(
                    json.dumps(
                        {"queue": [{"id6": p[0], "status": p[2]} for p in pairs]}
                    ),
                    encoding="utf-8",
                )

                rmap = att.get_active_runs_map(repo)
                for id6, st1, st2, expected in pairs:
                    actual = rmap[id6]
                    self.assertEqual(
                        actual,
                        expected,
                        f"Priority collapse failed for {id6}: {st1} vs {st2} yielded {actual}, expected {expected}",
                    )

        all_canonical = {
            runner_shared.canonical_run_status(st)
            for st in runner_shutdown.KNOWN_ITEM_STATUSES
        }
        missing = all_canonical - set(att._RUN_PRIORITY_ORDER.keys())
        self.assertEqual(
            missing, set(), f"Statuses missing from priority_order: {missing}"
        )

    def test_render_item_row_shared_resolver_styling(self):
        import re
        from agent_workflows import lifecycle_style as LS, term as T

        term_c = T.Term(color=True)
        item = att.Item(
            "aaa111",
            ".aw/records/plans/p.ipd.md",
            "plans",
            "approved",
            A.READY,
            None,
            None,
        )

        states = ["running", "queued", "executed", "fail-gate", "merging"]
        retired_escapes = {
            "running": "\033[1;38;5;51m",
            "queued": "\033[38;5;220m",
            "done": "\033[1;38;5;40m",
            "merging": "\033[1;38;5;201m",
            "blocked": "\033[38;5;214m",
        }

        cell_re = re.compile(r"(\x1b\[[0-9;]+m\[run:[^\]]+\]\x1b\[0m)")

        for st in states:
            row = att._render_item_row(
                item,
                A.READY,
                term_c,
                colored=True,
                long=False,
                runs_mode=True,
                run_state=st,
            )
            m = cell_re.search(row)
            self.assertTrue(m, f"Run cell not found in row for {st}")
            cell = m.group(1)

            resolved = att._resolve_run_lifecycle(st)
            expected_color = f"38;5;{resolved.style.color}m"
            self.assertIn(expected_color, cell)

            for ret_name, ret_esc in retired_escapes.items():
                self.assertNotIn(
                    ret_esc,
                    cell,
                    f"Retired escape {ret_esc} ({ret_name}) found in run cell: {cell}",
                )

        res_merging = att._resolve_run_lifecycle("merging")
        self.assertEqual(res_merging.stage, LS.INTEGRATING)
        self.assertIsNone(res_merging.diagnostic)

    def test_render_table_row_shared_resolver_and_visible_width(self):
        from agent_workflows import term as T

        stages = ["running", "queued", "executed", "fail-gate", "merge-retry", "failed"]
        items = [
            att.Item(
                f"id{i:04d}",
                f".aw/records/plans/p{i}.ipd.md",
                "plans",
                "draft",
                A.READY,
                None,
                None,
            )
            for i, _ in enumerate(stages, 1)
        ]
        run_map = {f"id{i:04d}": st for i, st in enumerate(stages, 1)}

        table_c = att.render_table(
            items,
            [],
            show_all=True,
            term=T.Term(color=True),
            runs_mode=True,
            run_map=run_map,
        )
        table_nc = att.render_table(
            items,
            [],
            show_all=True,
            term=T.Term(color=False),
            runs_mode=True,
            run_map=run_map,
        )

        self.assertEqual(T.strip_ansi(table_c), table_nc)

        row_vs_gate = att._render_table_row(
            items[3],
            T.Term(color=True),
            colored=True,
            long=False,
            runs_mode=True,
            run_state="fail-gate",
        )
        row_vs_retry = att._render_table_row(
            items[4],
            T.Term(color=True),
            colored=True,
            long=False,
            runs_mode=True,
            run_state="merge-retry",
        )
        row_single = att._render_table_row(
            items[0],
            T.Term(color=True),
            colored=True,
            long=False,
            runs_mode=True,
            run_state="running",
        )
        self.assertEqual(T.visible_width(row_vs_gate), T.visible_width(row_single))
        self.assertEqual(T.visible_width(row_vs_retry), T.visible_width(row_single))

    def test_filter_round_trip_canonical_and_legacy_statuses(self):
        from agent_workflows import runner_shared, runner_shutdown

        all_canonical = sorted(
            {
                runner_shared.canonical_run_status(st)
                for st in runner_shutdown.KNOWN_ITEM_STATUSES
            }
        )
        legacy_integration = sorted(
            runner_shared.LEGACY_INTEGRATION_STATUS_ALIASES.keys()
        )
        legacy_terminal = sorted(runner_shared.TERMINAL_STATUS_ALIASES.keys())
        all_tokens = sorted(
            set(all_canonical) | set(legacy_integration) | set(legacy_terminal)
        )

        for tok in all_tokens:
            canonical = runner_shared.canonical_run_status(tok)
            filters = att.parse_run_status_filters([tok])

            it_match = att.Item(
                "m00001", "p/m.md", "plans", "draft", A.READY, None, None
            )
            rmap_match = {"m00001": canonical}
            self.assertTrue(
                att.matches_run_status(it_match, filters, rmap_match),
                f"Token {tok} failed to match canonical {canonical}",
            )

            other_canonical = "running" if canonical != "running" else "executed"
            it_other = att.Item(
                "o00002", "p/o.md", "plans", "draft", A.READY, None, None
            )
            rmap_other = {"o00002": other_canonical}
            self.assertFalse(
                att.matches_run_status(it_other, filters, rmap_other),
                f"Token {tok} unexpectedly matched complement {other_canonical}",
            )

    def test_order_by_runs_sort_order(self):
        stage_classes = [
            ("in-flight", "run01", "running"),
            ("queued", "que02", "queued"),
            ("settled-done", "exe03", "executed"),
            ("settled-blocked", "blk04", "fail-gate"),
            ("settled-failed", "fld05", "failed"),
            ("settled-retired", "ret06", "retired"),
        ]
        items = [
            att.Item(
                id6,
                f".aw/records/plans/{id6}.ipd.md",
                "plans",
                "draft",
                A.READY,
                None,
                None,
            )
            for _, id6, _ in stage_classes
        ]
        run_map = {id6: st for _, id6, st in stage_classes}
        shuffled = [items[3], items[0], items[5], items[2], items[1], items[4]]

        sorted_items = att.sort_items(shuffled, "runs", run_map=run_map)
        self.assertEqual(
            [it.id for it in sorted_items],
            ["run01", "que02", "exe03", "blk04", "fld05", "ret06"],
        )


class InboxAgentEvidenceTests(unittest.TestCase):
    """awinbox Order 04 (`50fes-jad28`): explicit `--agent` consumers receive the inbox waiting-drops count.

    Every case is built in a TEMPORARY repo via `_mk_repo`. No test reads the real `.aw/inbox/`:
    it is gitignored, per-checkout, and empties as drops are adopted.
    """

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = _mk_repo(Path(self._tmp.name))
        (self.root / ".aw" / "records").mkdir(parents=True, exist_ok=True)
        from agent_workflows import config as _config

        self._orig_is_configured = _config.is_configured
        _config.is_configured = lambda: False

    def tearDown(self) -> None:
        from agent_workflows import config as _config

        _config.is_configured = self._orig_is_configured
        self._tmp.cleanup()

    def _inbox(self) -> Path:
        d = self.root / ".aw" / "inbox"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _run_agent(self, extra_args=None) -> dict[str, Any]:
        from agent_workflows import cli

        out = io.StringIO()
        argv = ["attention", "--dir", str(self.root), "--agent"] + (extra_args or [])
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            try:
                cli.main(argv)
            except SystemExit:
                pass
        line = out.getvalue().strip()
        self.assertTrue(line, "expected JSONL output on stdout")
        return json.loads(line)

    def test_compact_agent_record_contains_inbox_waiting_count(self):
        """Case 1: N>0 drops: the compact `--agent` record's `evidence` list CONTAINS `inbox-waiting:N`."""
        box = self._inbox()
        (box / "drop1.md").write_text("x", encoding="utf-8")
        (box / "drop2.md").write_text("x", encoding="utf-8")
        rec = self._run_agent()
        self.assertIn("inbox-waiting:2", rec.get("evidence", []))

    def test_drained_inbox_omits_inbox_waiting_key(self):
        """Case 2: DRAINED (bookkeeping-only `README.md` plus `.gitkeep`): the key is ABSENT."""
        box = self._inbox()
        (box / "README.md").write_text("what this lane is", encoding="utf-8")
        (box / ".gitkeep").write_text("", encoding="utf-8")
        rec = self._run_agent()
        evidence_keys = [
            e.split(":")[0] if isinstance(e, str) else e.get("key")
            for e in rec.get("evidence", [])
        ]
        self.assertNotIn("inbox-waiting", evidence_keys)
        self.assertEqual(rec.get("evidence"), ["attention"])

    def test_findings_equal_between_populated_and_drained_records(self):
        """Case 3: THE CONTRACT CASE: `findings` is EQUAL between the drops-present and drained records.

        This is the assertion that would fail had route (b) been taken, where a warning Diagnostic
        inflates findings on a clean repo.
        """
        box = self._inbox()
        (box / "README.md").write_text("what this lane is", encoding="utf-8")
        (box / ".gitkeep").write_text("", encoding="utf-8")
        drained_rec = self._run_agent()

        (box / "drop1.md").write_text("x", encoding="utf-8")
        (box / "drop2.md").write_text("x", encoding="utf-8")
        populated_rec = self._run_agent()

        self.assertEqual(
            populated_rec.get("findings"),
            drained_rec.get("findings"),
            "findings must be equal between populated and drained inboxes",
        )
        self.assertEqual(populated_rec.get("outcome"), drained_rec.get("outcome"))
        self.assertEqual(populated_rec.get("exit"), drained_rec.get("exit"))
        self.assertEqual(populated_rec.get("verified"), drained_rec.get("verified"))
        self.assertEqual(populated_rec.get("complete"), drained_rec.get("complete"))
        self.assertEqual(populated_rec.get("cmd"), drained_rec.get("cmd"))
        self.assertEqual(populated_rec.get("schema"), drained_rec.get("schema"))

    def test_verbose_agent_record_contains_inbox_waiting_number(self):
        """Case 4: `--verbose` carries the number too in the expanded evidence dict."""
        box = self._inbox()
        (box / "drop.md").write_text("x", encoding="utf-8")
        rec = self._run_agent(["--verbose"])
        evidence_entries = rec.get("evidence", [])
        inbox_entry = next(
            (
                e
                for e in evidence_entries
                if isinstance(e, dict) and e.get("key") == "inbox-waiting"
            ),
            None,
        )
        self.assertIsNotNone(
            inbox_entry, "inbox-waiting entry not found in verbose evidence"
        )
        self.assertEqual(inbox_entry.get("value"), 1)
        self.assertEqual(inbox_entry.get("status"), "verified")

    def test_check_agent_stays_silent_with_waiting_drops(self):
        """Case 5: THE `--check --agent` ARM IS UNAFFECTED: its record carries no inbox key,
        pinning that a local gitignored drop never reaches the validity surface.
        """
        box = self._inbox()
        (box / "drop.md").write_text("x", encoding="utf-8")
        rec = self._run_agent(["--check"])
        evidence_keys = [
            e.split(":")[0] if isinstance(e, str) else e.get("key")
            for e in rec.get("evidence", [])
        ]
        self.assertNotIn("inbox-waiting", evidence_keys)
        self.assertEqual(rec.get("findings"), 0)
        self.assertEqual(rec.get("exit"), 0)
        self.assertEqual(rec.get("outcome"), "clean")


class SelectorDirectIdentityVisibilityTests(unittest.TestCase):
    """Option 4 visibility: sets hide done/parked without --all; directly named IDs/paths always show."""

    def _build_fixture_repo(self, root: Path) -> dict[str, Path]:
        _chain.write_metadata_schema(root, 2)
        rb = RecordBuilder(root)
        p_open = rb.plan(
            title="Open work",
            id6="aaa111",
            status="approved",
            set_name="demo",
            order=1,
            slug="open-work",
            when="2026-11-20",
        )
        p_exec = rb.plan(
            title="Done work",
            id6="bbb222",
            status="executed",
            disposition="executed",
            set_name="demo",
            order=2,
            slug="done-work",
            when="2026-11-20",
        )
        p_sup = rb.plan(
            title="Parked work",
            id6="ccc333",
            status="superseded",
            disposition="superseded",
            set_name="demo",
            order=3,
            slug="parked-work",
            when="2026-11-20",
        )
        # 6-char setid that collides with a done spec's own id6 ("spc999")
        s_done = rb.spec(
            title="Legacy spec",
            id6="spc999",
            set="spc999",
            order=1,
            slug="legacy-spec",
            status="implemented",
            when="2026-11-20",
            history=["- 2026-11-20 implemented (t): done."],
            body="## Body\n\nok",
        )
        p_child_exec = rb.plan(
            title="Spec child done",
            id6="ddd444",
            status="executed",
            disposition="executed",
            set_name="spc999",
            order=1,
            slug="spec-child-done",
            when="2026-11-20",
        )
        p_child_open = rb.plan(
            title="Spec child open",
            id6="eee555",
            status="approved",
            set_name="spc999",
            order=2,
            slug="spec-child-open",
            when="2026-11-20",
        )
        # Completed-only 6-char setid ("attcor") with zero open items
        p_attcor_done = rb.plan(
            title="Finished set item",
            id6="fff666",
            status="executed",
            disposition="executed",
            set_name="attcor",
            order=1,
            slug="finished-set",
            when="2026-11-20",
        )
        assert (
            isinstance(p_open, Path)
            and isinstance(p_exec, Path)
            and isinstance(p_sup, Path)
            and isinstance(s_done, Path)
            and isinstance(p_child_exec, Path)
            and isinstance(p_child_open, Path)
            and isinstance(p_attcor_done, Path)
        )
        return {
            "open": p_open,
            "exec": p_exec,
            "sup": p_sup,
            "spec_done": s_done,
            "child_exec": p_child_exec,
            "child_open": p_child_open,
            "attcor_done": p_attcor_done,
        }

    def _run(
        self,
        root: Path,
        selectors: tuple[str, ...] | list[str] = (),
        *,
        show_all: bool = False,
        id6_only: bool = False,
        no_color: bool = True,
        types: tuple[str, ...] | list[str] = (),
        status: tuple[str, ...] | list[str] = (),
    ) -> tuple[int, str]:
        args = argparse.Namespace(
            dir=str(root),
            format=None,
            check=False,
            selectors=list(selectors),
            types=list(types),
            status=list(status),
            no_color=no_color,
            all=show_all,
            long=False,
            details=False,
            id6_only=id6_only,
        )
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            rc = att.run(args)
        return rc, buf.getvalue()

    def test_set_selector_hides_done_and_parked_without_all(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture_repo(root)

            rc, out = self._run(root, selectors=["demo"], types=["plans"])
            self.assertEqual(rc, 0)
            self.assertIn("aaa111", out)
            self.assertNotIn("bbb222", out)
            self.assertNotIn("ccc333", out)
            self.assertIn(
                "1 artifact shown (2 done or parked hidden; 3 total matched; use --all)",
                out,
            )

            rc_id, out_id = self._run(
                root, selectors=["demo"], types=["plans"], id6_only=True
            )
            self.assertEqual(rc_id, 0)
            self.assertEqual(out_id.splitlines(), ["aaa111"])

            rc_all, out_all = self._run(
                root, selectors=["demo"], types=["plans"], show_all=True
            )
            self.assertEqual(rc_all, 0)
            self.assertIn("aaa111", out_all)
            self.assertIn("bbb222", out_all)
            self.assertIn("ccc333", out_all)
            self.assertIn("3 artifacts shown\n", out_all)

    def test_completed_six_char_setid_hides_executed_items(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture_repo(root)

            rc, out = self._run(root, selectors=["attcor"])
            self.assertEqual(rc, 0)
            self.assertNotIn("fff666", out)
            self.assertIn(
                "0 artifacts shown (1 done or parked hidden; 1 total matched; use --all)",
                out,
            )

    def test_direct_id6_and_path_always_show_even_when_terminal(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            paths = self._build_fixture_repo(root)

            rc_exec, out_exec = self._run(root, selectors=["bbb222"])
            self.assertEqual(rc_exec, 0)
            self.assertIn("bbb222", out_exec)
            self.assertIn("1 artifact shown\n", out_exec)
            self.assertNotIn("hidden", out_exec)

            rc_sup, out_sup = self._run(root, selectors=["ccc333"])
            self.assertEqual(rc_sup, 0)
            self.assertIn("ccc333", out_sup)
            self.assertIn("1 artifact shown\n", out_sup)

            rc_id, out_id = self._run(root, selectors=["bbb222"], id6_only=True)
            self.assertEqual(rc_id, 0)
            self.assertEqual(out_id.splitlines(), ["bbb222"])

            rel_path = paths["exec"].relative_to(root).as_posix()
            rc_path, out_path = self._run(root, selectors=[rel_path])
            self.assertEqual(rc_path, 0)
            self.assertIn("bbb222", out_path)
            self.assertIn("1 artifact shown\n", out_path)

    def test_legacy_spec_id6_shared_as_child_setid_shows_spec_but_hides_done_children(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture_repo(root)

            rc, out = self._run(root, selectors=["spc999"])
            self.assertEqual(rc, 0)
            self.assertIn("spc999-legacy-spec.spec.md", out)
            self.assertIn("eee555", out)
            self.assertNotIn("ddd444", out)
            self.assertIn(
                "2 artifacts shown (1 done or parked hidden; 3 total matched; use --all)",
                out,
            )

    def test_mixed_set_and_direct_executed_id6_shows_open_set_plus_direct_id6_only(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture_repo(root)

            rc, out = self._run(root, selectors=["demo", "bbb222"])
            self.assertEqual(rc, 0)
            self.assertIn("aaa111", out)
            self.assertIn("bbb222", out)
            self.assertNotIn("ccc333", out)
            self.assertIn(
                "2 artifacts shown (1 done or parked hidden; 3 total matched; use --all)",
                out,
            )

    def test_positional_terminal_status_selector_and_status_flag_reveal_terminal_items(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture_repo(root)

            rc_pos, out_pos = self._run(root, selectors=["executed"])
            self.assertEqual(rc_pos, 0)
            self.assertIn("bbb222", out_pos)
            self.assertIn("ddd444", out_pos)
            self.assertIn("fff666", out_pos)

            rc_flag, out_flag = self._run(root, selectors=["demo"], status=["executed"])
            self.assertEqual(rc_flag, 0)
            self.assertIn("bbb222", out_flag)
            self.assertNotIn("hidden", out_flag)

    def test_colored_table_respects_direct_identity_bypass(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture_repo(root)
            items, drift = att.scan(root)
            demo_items = att.filter_items_by_selectors(items, ["demo", "bbb222"], root)
            direct = att.directly_named_item_paths(demo_items, ["demo", "bbb222"], root)

            table = att.render_table(
                demo_items,
                drift,
                show_all=False,
                term=att.T.Term(color=False),
                directly_named=direct,
            )
            self.assertIn("aaa111", table)
            self.assertIn("bbb222", table)
            self.assertNotIn("ccc333", table)


@pytest.mark.core
class AttentionOrderByGitAndStatTimestampsTests(unittest.TestCase):
    """Covers 97dup-pot89 E-03/E-04: attention.sort_items(..., order_by='mtime'|'ctime') uses
    selectors.batched_artifact_timestamps, sorts missing paths last, handles non-git stat
    fallback, and resolves cleanly when repo_root=None."""

    def _git(
        self, repo: Path, args: list[str], *, env_extra: dict[str, str] | None = None
    ) -> None:
        from tests.support import clean_git_env

        env = clean_git_env()
        for key in (
            "GIT_AUTHOR_DATE",
            "GIT_COMMITTER_DATE",
            "GIT_AUTHOR_NAME",
            "GIT_AUTHOR_EMAIL",
            "GIT_COMMITTER_NAME",
            "GIT_COMMITTER_EMAIL",
        ):
            env.pop(key, None)
        if env_extra:
            env.update(env_extra)
        subprocess.run(
            ["git", *args],
            cwd=str(repo),
            env=env,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

    def _commit_at(self, repo: Path, iso_utc: str, message: str) -> None:
        self._git(
            repo,
            ["commit", "-m", message],
            env_extra={"GIT_AUTHOR_DATE": iso_utc, "GIT_COMMITTER_DATE": iso_utc},
        )

    def test_sort_by_mtime_and_ctime_matches_batched_artifact_timestamps(self) -> None:
        from agent_workflows import selectors as sel

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            self._git(repo, ["init"])
            self._git(repo, ["config", "user.email", "test@example.com"])
            self._git(repo, ["config", "user.name", "Test User"])
            self._git(repo, ["config", "commit.gpgsign", "false"])
            self._git(repo, ["config", "core.autocrlf", "false"])

            pending = repo / ".aw" / "records" / "plans" / "pending"
            executed = repo / ".aw" / "records" / "plans" / "executed"
            pending.mkdir(parents=True)
            executed.mkdir(parents=True)

            # Plan A: created earliest (Jan), renamed via git mv latest (Mar).
            a_p = pending / "20260101-s-01-aaa111-a.ipd.md"
            a_e = executed / "20260101-s-01-aaa111-a.ipd.md"
            a_p.write_text(
                "# IPD: Plan A\n\nContent for git rename detection.\n", encoding="utf-8"
            )
            self._git(repo, ["add", str(a_p.relative_to(repo))])
            self._commit_at(repo, "2026-01-01T12:00:00Z", "add A")

            # Plan B: created middle (Feb), untouched after.
            b_p = pending / "20260201-s-02-bbb222-b.ipd.md"
            b_p.write_text("# IPD: Plan B\n", encoding="utf-8")
            self._git(repo, ["add", str(b_p.relative_to(repo))])
            self._commit_at(repo, "2026-02-01T12:00:00Z", "add B")

            # Rename Plan A in Mar -> A has oldest ctime (Jan) and newest mtime (Mar).
            self._git(
                repo, ["mv", str(a_p.relative_to(repo)), str(a_e.relative_to(repo))]
            )
            self._commit_at(repo, "2026-03-01T12:00:00Z", "mv A")

            # Invert filesystem mtimes to prove git history timestamps govern sort order.
            os.utime(a_e, (1600000000, 1600000000))
            os.utime(b_p, (1750000000, 1750000000))

            rel_a = a_e.relative_to(repo).as_posix()
            rel_b = b_p.relative_to(repo).as_posix()
            rel_missing = (
                ".aw/records/plans/pending/20260101-s-03-ccc333-missing.ipd.md"
            )

            items = [
                att.Item("ccc333", rel_missing, "plans", "draft", A.READY, None, None),
                att.Item("bbb222", rel_b, "plans", "draft", A.READY, None, None),
                att.Item("aaa111", rel_a, "plans", "executed", A.DONE, None, None),
            ]

            times = sel.batched_artifact_timestamps(repo, [it.path for it in items])
            self.assertGreater(times[rel_a].modified, times[rel_b].modified)
            self.assertGreater(times[rel_b].created, times[rel_a].created)
            self.assertNotIn(rel_missing, times)

            by_mtime = att.sort_items(items, order_by="mtime", repo_root=repo)
            self.assertEqual([it.id for it in by_mtime], ["aaa111", "bbb222", "ccc333"])

            by_ctime = att.sort_items(items, order_by="ctime", repo_root=repo)
            self.assertEqual([it.id for it in by_ctime], ["bbb222", "aaa111", "ccc333"])

            # Verify repo_root=None resolves cleanly from cwd inside the repo.
            old_cwd = Path.cwd()
            try:
                os.chdir(repo)
                by_mtime_none = att.sort_items(items, order_by="mtime", repo_root=None)
                self.assertEqual(
                    [it.id for it in by_mtime_none], ["aaa111", "bbb222", "ccc333"]
                )
            finally:
                os.chdir(old_cwd)

    def test_sort_by_mtime_in_non_git_dir_uses_stat_and_puts_missing_last(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plans = root / ".aw" / "records" / "plans" / "pending"
            plans.mkdir(parents=True)
            older = plans / "20260101-s-01-aaa111-older.ipd.md"
            newer = plans / "20260101-s-02-bbb222-newer.ipd.md"
            older.write_text("# older\n", encoding="utf-8")
            newer.write_text("# newer\n", encoding="utf-8")
            os.utime(older, (1700000000, 1700000000))
            os.utime(newer, (1710000000, 1710000000))

            items = [
                att.Item(
                    "ccc333",
                    ".aw/records/plans/pending/missing.ipd.md",
                    "plans",
                    "draft",
                    A.READY,
                    None,
                    None,
                ),
                att.Item(
                    "aaa111",
                    older.relative_to(root).as_posix(),
                    "plans",
                    "draft",
                    A.READY,
                    None,
                    None,
                ),
                att.Item(
                    "bbb222",
                    newer.relative_to(root).as_posix(),
                    "plans",
                    "draft",
                    A.READY,
                    None,
                    None,
                ),
            ]
            ordered = att.sort_items(items, order_by="mtime", repo_root=root)
            self.assertEqual([it.id for it in ordered], ["bbb222", "aaa111", "ccc333"])


@pytest.mark.core
class AttentionNormalizedSelectorsTests(unittest.TestCase):
    """Covers 13nor-yaz62 E-01 / V-01: normalized selectors on aw att/next, --desc/-desc,
    hidden --arcive-state, and exit-2 invalid date/time expressions."""

    def _run_att_json(self, root: Path, extra_args: list[str]) -> tuple[int, str, str]:
        from agent_workflows import cli

        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with mock.patch("sys.stdout", out_buf), mock.patch("sys.stderr", err_buf):
            rc = cli.main(
                [
                    "att",
                    "--dir",
                    str(root),
                    "--format",
                    "json",
                    "--no-color",
                    *extra_args,
                ]
            )
        return rc, out_buf.getvalue(), err_buf.getvalue()

    def _build_fixture(self, root: Path) -> None:
        rb = RecordBuilder(root)
        p1 = rb.plan(
            id6="aaa111",
            set_name="alpha",
            order=1,
            slug="high-plan",
            status="reviewed",
            priority="high",
            readiness="go-pending-approval",
            when="2026-11-20",
            short_description="High plan summary details",
        )
        p2 = rb.plan(
            id6="bbb222",
            set_name="beta",
            order=1,
            slug="low-plan",
            status="approved",
            priority="low",
            readiness="go",
            when="2025-10-05",
            short_description="Low plan summary details",
        )
        b1 = rb.backlog(
            id6="ccc333",
            slug="open-bk",
            status="open",
            priority="medium",
            when="2026-11-22",
        )
        # Set mtime: p1 and b1 recent, p2 very old (year 2020)
        import time

        now_ts = time.time()
        os.utime(p1, (now_ts - 3600, now_ts - 3600))
        os.utime(b1, (now_ts - 1800, now_ts - 1800))
        os.utime(p2, (1580000000, 1580000000))

    def test_selector_dimensions_narrow_output(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture(root)

            # -T excludes tree
            rc, out, _ = self._run_att_json(root, ["-T", "backlog"])
            self.assertEqual(rc, 0)
            ids = {it["id"] for it in json.loads(out)["items"]}
            self.assertEqual(ids, {"aaa111", "bbb222"})

            # -P excludes priority
            rc, out, _ = self._run_att_json(root, ["-P", "low"])
            self.assertEqual(rc, 0)
            ids = {it["id"] for it in json.loads(out)["items"]}
            self.assertEqual(ids, {"aaa111", "ccc333"})

            # -R excludes readiness
            rc, out, _ = self._run_att_json(root, ["-t", "plans", "-R", "go"])
            self.assertEqual(rc, 0)
            ids = {it["id"] for it in json.loads(out)["items"]}
            self.assertEqual(ids, {"aaa111"})

            # --sid and -sid filter set id
            for flag in ("--sid", "-sid"):
                rc, out, _ = self._run_att_json(root, [flag, "alpha"])
                self.assertEqual(rc, 0)
                ids = {it["id"] for it in json.loads(out)["items"]}
                self.assertEqual(ids, {"aaa111"}, flag)

            # --nsid and -nsid exclude set id
            for flag in ("--nsid", "-nsid"):
                rc, out, _ = self._run_att_json(root, ["-t", "plans", flag, "alpha"])
                self.assertEqual(rc, 0)
                ids = {it["id"] for it in json.loads(out)["items"]}
                self.assertEqual(ids, {"bbb222"}, flag)

            # -d 2026 and -D 2026
            rc, out, _ = self._run_att_json(root, ["-d", "2026"])
            self.assertEqual(rc, 0)
            ids = {it["id"] for it in json.loads(out)["items"]}
            self.assertEqual(ids, {"aaa111", "ccc333"})

            rc, out, _ = self._run_att_json(root, ["-D", "2026"])
            self.assertEqual(rc, 0)
            ids = {it["id"] for it in json.loads(out)["items"]}
            self.assertEqual(ids, {"bbb222"})

            # --mtime 7d keeps recent files and drops old p2
            rc, out, _ = self._run_att_json(root, ["--mtime", "7d"])
            self.assertEqual(rc, 0)
            ids = {it["id"] for it in json.loads(out)["items"]}
            self.assertEqual(ids, {"aaa111", "ccc333"})

    def test_desc_and_single_dash_desc_show_details_and_d_is_date(self) -> None:
        from agent_workflows import cli

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture(root)

            for flag in ("--details", "--desc", "-desc"):
                out_buf = io.StringIO()
                with mock.patch("sys.stdout", out_buf):
                    rc = cli.main(
                        [
                            "att",
                            "--dir",
                            str(root),
                            "--no-color",
                            flag,
                            "--sid",
                            "alpha",
                        ]
                    )
                self.assertEqual(rc, 0, flag)
                self.assertIn("High plan summary details", out_buf.getvalue(), flag)

            # Bare -d requires a date expression argument (no longer a boolean details flag).
            parser = cli._build_parser()
            with mock.patch("sys.stderr", io.StringIO()):
                with self.assertRaises(SystemExit) as ctx_err:
                    parser.parse_args(["att", "-d"])
            self.assertEqual(ctx_err.exception.code, 2)

            parsed_d = parser.parse_args(["att", "-d", "2026"])
            self.assertFalse(parsed_d.details)
            self.assertEqual(parsed_d.date, ["2026"])

    def test_arcive_state_hidden_from_help_but_still_parses(self) -> None:
        from agent_workflows import cli

        parser = cli._build_parser()
        parsed = parser.parse_args(["att", "--arcive-state", "running"])
        self.assertEqual(parsed.run_status, ["running"])
        self.assertEqual(parsed.arcive_state, ["running"])
        self.assertEqual(parsed.active_state, ["running"])

        # Help text must hide --arcive-state while showing --active-state and git/stat mtime note.
        sub_actions = [
            a for a in parser._actions if isinstance(a, argparse._SubParsersAction)
        ]
        att_parser = sub_actions[0].choices["att"]
        help_txt = att_parser.format_help()
        self.assertNotIn("--arcive-state", help_txt)
        self.assertIn("--active-state", help_txt)
        self.assertIn("git history", help_txt)
        self.assertIn("MINUTES", help_txt)

    def test_invalid_date_expression_exits_2_naming_token(self) -> None:
        from agent_workflows import cli

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._build_fixture(root)

            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with mock.patch("sys.stdout", out_buf), mock.patch("sys.stderr", err_buf):
                rc = cli.main(
                    ["att", "--dir", str(root), "--no-color", "-d", "2026-13-40"]
                )
            self.assertEqual(rc, 2)
            self.assertIn("2026-13-40", err_buf.getvalue())

            rc_json, out_json, _ = self._run_att_json(root, ["-d", "2026-13-40"])
            self.assertEqual(rc_json, 2)
            payload = json.loads(out_json)
            self.assertEqual(payload["status"], "cannot-run")
            self.assertEqual(payload["exit_code"], 2)
            self.assertIn("2026-13-40", payload["summary"])


class TestRenderTableId10Width(unittest.TestCase):
    def test_render_table_widens_id_column_for_id10_without_truncation(self) -> None:
        items = [
            att.Item(
                "71cus-hom80",
                ".aw/records/backlog/open/20261205-denypush-01-71cus-hom80-demo.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
                priority="low",
            ),
            att.Item(
                "abc123",
                ".aw/records/backlog/open/20261205-denypush-02-abc123-legacy.backlog.md",
                "backlog",
                "open",
                A.READY,
                None,
                None,
                priority="low",
            ),
        ]
        out = att.render_table(items, [], show_all=True, term=att.T.Term(color=False))
        lines = [line for line in out.splitlines() if line.strip()]
        self.assertIn("71cus-hom80", lines[1])
        self.assertIn("abc123     ", lines[2])
        # Header and rows keep the Deps column aligned at the exact same column index.
        self.assertEqual(lines[0].index("Deps"), lines[1].rindex("-"))
        self.assertEqual(lines[0].index("Deps"), lines[2].rindex("-"))


class TestAttentionDefaultRunColumnAndColsFlag(unittest.TestCase):
    """Default compact Run column, --no-runs opt-out, and --cols/--columns selection."""

    def test_parse_table_columns_explicit_aliases_relative_and_errors(self) -> None:
        self.assertIsNone(att.parse_table_columns(None))
        self.assertIsNone(att.parse_table_columns([]))
        self.assertEqual(
            att.parse_table_columns(["status,runner,type,id6"]),
            ("status", "run", "type", "id"),
        )
        self.assertEqual(
            att.parse_table_columns(["status", "set,path"]),
            ("status", "setid", "path"),
        )
        # Relative removal with '-' or '~'
        reduced_dash = att.parse_table_columns(["-oqs,-exec,-valid"])
        assert reduced_dash is not None
        self.assertIn("status", reduced_dash)
        self.assertIn("run", reduced_dash)
        self.assertNotIn("oqs", reduced_dash)
        self.assertNotIn("exec", reduced_dash)
        self.assertNotIn("valid", reduced_dash)

        reduced_tilde = att.parse_table_columns(["~run,~deps"])
        assert reduced_tilde is not None
        self.assertNotIn("run", reduced_tilde)
        self.assertNotIn("deps", reduced_tilde)

        self.assertEqual(att.parse_table_columns(["default"]), att.TABLE_COLUMNS)
        self.assertEqual(att.parse_table_columns(["all"]), att.TABLE_COLUMNS)
        self.assertEqual(
            att.parse_table_columns(["default"], long=True), att.TABLE_COLUMNS_LONG
        )
        reduced_long = att.parse_table_columns(["-oqs"], long=True)
        assert reduced_long is not None
        self.assertNotIn("oqs", reduced_long)
        self.assertEqual(reduced_long[-2:], ("path", "deps"))

        with self.assertRaises(ValueError) as ctx:
            att.parse_table_columns(["status,boguscol"])
        self.assertIn("boguscol", str(ctx.exception))
        self.assertIn("valid columns", str(ctx.exception))

    def test_run_column_dynamic_width_idle_vs_active(self) -> None:
        items = [
            att.Item(
                "111111",
                ".aw/records/plans/pending/20261206-demo-01-111111-one.ipd.md",
                "plans",
                "approved",
                A.READY,
                None,
                None,
            ),
            att.Item(
                "222222",
                ".aw/records/plans/pending/20261206-demo-02-222222-two.ipd.md",
                "plans",
                "draft",
                A.READY,
                None,
                None,
            ),
        ]
        # Idle: Run column is only 3 chars wide ("Run" / "-  ")
        idle_out = att.render_table(
            items, [], show_all=True, term=att.T.Term(color=False), run_map={}
        )
        idle_lines = idle_out.splitlines()
        self.assertTrue(
            idle_lines[0].startswith("Type     SetID N  ID       Status   Run Priority")
        )
        self.assertIn("111111 ◕ approved -   -", idle_lines[1])

        # Active with 'running' (7 chars): Run column expands only to fit 'running' (9 chars total with glyph)
        active_out = att.render_table(
            items,
            [],
            show_all=True,
            term=att.T.Term(color=False),
            run_map={"111111": "running"},
        )
        active_lines = active_out.splitlines()
        self.assertTrue(
            active_lines[0].startswith(
                "Type     SetID N  ID       Status     Run     Priority"
            )
        )
        self.assertIn("111111 ◕ approved ● running -", active_lines[1])
        self.assertIn("222222 ○ draft      -       -", active_lines[2])

        # Under --long, Path moves right before Deps so Status and Run stay near the left edge
        long_out = att.render_table(
            items,
            [],
            show_all=True,
            long=True,
            term=att.T.Term(color=False),
            run_map={"111111": "running"},
        )
        long_hdr = long_out.splitlines()[0]
        self.assertTrue(long_hdr.startswith("Type     N  ID       Status     Run"))
        self.assertLess(long_hdr.index("Status"), long_hdr.index("Path"))
        self.assertLess(long_hdr.index("Path"), long_hdr.index("Deps"))

    def test_cli_cols_flag_no_runs_and_unknown_column_exit_2(self) -> None:
        from agent_workflows import cli

        with tempfile.TemporaryDirectory() as td:
            root = _mk_repo(Path(td))
            parser = cli._build_parser()

            # Explicit --cols works even in non-TTY (no_color) mode and supports 'runner' alias
            args_cols = parser.parse_args(
                [
                    "att",
                    "--dir",
                    str(root),
                    "--no-color",
                    "--cols",
                    "status,runner,id,path",
                ]
            )
            buf = io.StringIO()
            with mock.patch("sys.stdout", buf), mock.patch.object(
                att, "get_active_runs_map", return_value={"abc123": "running"}
            ):
                rc = att.run(args_cols)
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            lines = out.splitlines()
            self.assertTrue(lines[0].startswith("  Status     Run     ID     Path"))
            self.assertIn("● running abc123", out)
            self.assertNotIn("Priority", lines[0])
            self.assertNotIn("OQs", lines[0])

            # --no-runs hides the Run column and skips scanning live runs
            args_no_runs = parser.parse_args(["att", "--dir", str(root), "--no-runs"])
            buf2 = io.StringIO()
            term_col = att.T.Term(stream=buf2, color=True)
            with (
                mock.patch("sys.stdout", buf2),
                mock.patch("agent_workflows.attention.T.Term", return_value=term_col),
                mock.patch.object(att, "get_active_runs_map") as mock_runs_map,
            ):
                rc2 = att.run(args_no_runs)
            self.assertEqual(rc2, 0)
            mock_runs_map.assert_not_called()
            stripped2 = re.sub(r"\033\[[0-9;]*m", "", buf2.getvalue())
            self.assertNotIn("Run", stripped2.splitlines()[0])

            # Unknown column fails closed with exit 2
            args_bad = parser.parse_args(
                ["att", "--dir", str(root), "--columns", "status,notacol"]
            )
            err_buf = io.StringIO()
            with mock.patch("sys.stderr", err_buf):
                rc_bad = att.run(args_bad)
            self.assertEqual(rc_bad, 2)
            self.assertIn("notacol", err_buf.getvalue())


class TestEnrichBodyMetricsV2OpenQuestionsFallback(unittest.TestCase):
    """Verify `_enrich_body_metrics` merges v2 over legacy OQs on cache miss without double-counting."""

    def test_cache_miss_deduplicates_shadowed_v2_qid_matching_warm_cache(self) -> None:
        from agent_workflows import artifact_meta as meta
        from agent_workflows import open_questions as oq
        from agent_workflows import question_schema as qschema

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td).resolve()
            recs = repo / ".aw" / "records"
            (recs / "meta").mkdir(parents=True, exist_ok=True)
            (recs / "plans" / "pending").mkdir(parents=True, exist_ok=True)
            cfg = repo / ".aw" / "config"
            cfg.mkdir(parents=True, exist_ok=True)
            (cfg / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "metadata_schema": 2,
                        "preset": "private-target",
                        "role": "target",
                        "placements": {
                            "system": "target-tracked",
                            "config_project": "target-tracked",
                            "config_local": "target-ignored",
                            "state_durable": "target-tracked",
                            "state_runtime": "target-ignored",
                            "records": "target-tracked",
                        },
                        "records_backend": "repository",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            ctx = meta.legacy_context(repo)

            plan_rel = "plans/pending/20261206-demo-01-pln099-fallback.ipd.md"
            mirror = meta.render_in_file_mirror("pln099", "ipd", "draft")
            (recs / plan_rel).write_text(
                f"{mirror}\n# IPD: Fallback\n\n## Open questions\n\n"
                "### OQ-01: Shadowed legacy open\n- Blocking: yes\n- Status: open\n- Owner: a\n\n"
                "### OQ-02: Legacy open\n- Blocking: no\n- Status: open\n- Owner: b\n",
                encoding="utf-8",
            )
            ev = {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-06T12:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": plan_rel,
                "fields": {
                    "id": "pln099",
                    "type": "ipd",
                    "status": "draft",
                    "title": "Fallback",
                    "set": "demo",
                    "order": 1,
                },
            }
            (recs / "meta" / "pln099.jsonl").write_bytes(
                meta.encode_event(ev).encode("utf-8")
            )
            oq.add_question(
                repo,
                "pln099",
                {
                    "schema": qschema.QUESTION_SCHEMA_V2,
                    "qid": "OQ-01",
                    "artifact_id": "pln099",
                    "set_id": "demo",
                    "question_kind": "choice",
                    "subject_and_purpose": "Choose retry policy for fallback test.",
                    "evidence": ["Measured 3 retries suffice."],
                    "options": [
                        {"label": "Three retries", "description": "Fast fail."},
                        {"label": "Five retries", "description": "Slower fail."},
                    ],
                    "recommendation": {
                        "option": 1,
                        "reason": "Three retries suffice.",
                        "strength": "strong",
                    },
                    "uncertainty": None,
                    "blocking": True,
                    "allow_free_text": True,
                    "owner": "plan author",
                },
                actor="test",
                project_context=ctx,
            )
            oq.resolve_question(
                repo,
                "pln099",
                "OQ-01",
                answer="Three retries",
                resolved_by="user",
                resolution_source="cli",
                actor="test",
                project_context=ctx,
            )

            items, _drift, state_by_rel = att._scan_db_first(repo)
            warm = att._enrich_body_metrics(repo, items, state_by_rel, ctx)
            warm_by_id = {it.id: (it.oqs, it.rqs) for it in warm}
            self.assertEqual(warm_by_id["pln099"], (1, 1))

            # Force cache-miss path in _enrich_body_metrics
            with mock.patch.object(meta, "body_metrics_batch", return_value={}):
                cold = att._enrich_body_metrics(repo, items, state_by_rel, ctx)
            cold_by_id = {it.id: (it.oqs, it.rqs) for it in cold}
            self.assertEqual(cold_by_id["pln099"], (1, 1))
            self.assertEqual(cold_by_id, warm_by_id)


class AttentionStatusValidationDisplayAndApprovedTests(unittest.TestCase):
    """Behavioral tests for IPD 52peq-maz16: fail-closed status validation, full status display,
    and approved/auto-approved plan filtering."""

    @classmethod
    def setUpClass(cls) -> None:
        from tests.repo_template import copy_template_repo

        cls._td = tempfile.TemporaryDirectory(prefix="aw_att_52peq_")
        repo = copy_template_repo(Path(cls._td.name) / "repo")
        cfg_dir = repo / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"metadata_schema": 2}, indent=2) + "\n", encoding="utf-8"
        )
        rb = RecordBuilder(repo)
        rb.plan(
            id6="plap01",
            title="Human Approved Plan",
            when="2026-12-01",
            set_name="attfix",
            order=1,
            status="approved",
            priority="high",
            approval='2026-12-01, human ("approved"): approved for test',
        )
        rb.plan(
            id6="plau02",
            title="Auto Approved Plan",
            when="2026-12-02",
            set_name="attfix",
            order=2,
            status="auto-approved",
            priority="medium",
        )
        rb.plan(
            id6="plrv03",
            title="To Review Plan",
            when="2026-12-03",
            set_name="attfix",
            order=3,
            status="to-review",
            priority="low",
        )
        rb.plan(
            id6="plsu04",
            title="Superseded Plan",
            when="2026-12-04",
            set_name="attfix",
            order=4,
            status="superseded",
            disposition="superseded",
        )
        rb.plan(
            id6="plne05",
            title="Not Executed Plan",
            when="2026-12-05",
            set_name="attfix",
            order=5,
            status="not-executed",
            disposition="not-executed",
        )
        rb.spec(
            id6="spim06",
            title="Implementing Spec",
            when="2026-12-06",
            set_name="attfix",
            order=1,
            status="implementing",
        )
        rb.spec(
            id6="spdn07",
            title="Implemented Spec",
            when="2026-12-07",
            set_name="attfix",
            order=2,
            status="implemented",
        )
        rb.spec(
            id6="spap08",
            title="Approved Spec",
            when="2026-12-08",
            set_name="attfix",
            order=3,
            status="approved",
        )
        cls._repo = repo

    @classmethod
    def tearDownClass(cls) -> None:
        cls._td.cleanup()

    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        import contextlib

        from agent_workflows import cli

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 1
        return rc, out.getvalue(), err.getvalue()

    def test_status_filter_validation_fail_closed_across_modes(self) -> None:
        repo_str = str(self._repo)

        # Human mode: unrecognized -s bogus
        rc, out, err = self._run_cli(["attention", "--dir", repo_str, "-s", "bogus"])
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("--status", err)
        self.assertIn("'bogus'", err)
        self.assertIn("Valid statuses:", err)

        # Human mode: truncated -S supersed produces close-match suggestion 'superseded'
        rc, out, err = self._run_cli(["att", "--dir", repo_str, "-S", "supersed"])
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("--not-status", err)
        self.assertIn("'supersed'", err)
        self.assertIn("Did you mean 'superseded'?", err)
        self.assertIn("Valid statuses:", err)

        # List mode (--id6-only): truncated -s to-revie keeps stdout empty and suggests 'to-review'
        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "-s", "to-revie", "--id6-only"]
        )
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("'to-revie'", err)
        self.assertIn("Did you mean 'to-review'?", err)

        # Tree-scoped validation: 'open' is valid for backlog, not for plans
        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "-t", "plan", "-s", "open"]
        )
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("'open'", err)
        self.assertIn("approved", err)
        self.assertIn("auto-approved", err)

        # --agent mode emits valid aw.agent/v1 cannot-run error record at exit 2
        from agent_workflows import agent_schema

        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "-S", "supersed", "--agent"]
        )
        self.assertEqual(rc, 2)
        rec = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(agent_schema.validate_agent_record(rec), [])
        self.assertEqual(rec["kind"], "error")
        self.assertEqual(rec["cmd"], "attention")
        self.assertEqual(rec["outcome"], "cannot-run")
        self.assertEqual(rec["exit"], 2)

        # --json mode emits cannot-run CommandResult with message, suggestion, and valid statuses
        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "-S", "supersed", "--json"]
        )
        self.assertEqual(rc, 2)
        payload = json.loads(out)
        self.assertEqual(payload["status"], "cannot-run")
        self.assertEqual(payload["exit_code"], 2)
        self.assertIn("'supersed'", payload["summary"])
        self.assertIn("Did you mean 'superseded'?", payload["summary"])
        self.assertIn("Valid statuses:", payload["summary"])

        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "-s", "bogus", "--json"]
        )
        self.assertEqual(rc, 2)
        payload = json.loads(out)
        self.assertEqual(payload["status"], "cannot-run")
        self.assertEqual(payload["exit_code"], 2)
        self.assertIn("'bogus'", payload["summary"])
        self.assertIn("Valid statuses:", payload["summary"])

        # Unit checks: parse_status_filters validates fail-closed in deterministic order
        with self.assertRaises(ValueError) as cm:
            att.parse_status_filters(["firstbad,secondbad"])
        self.assertIn("'firstbad'", str(cm.exception))

        with self.assertRaises(ValueError):
            att.parse_status_filters(["open"], trees=["plan"])
        self.assertIn(
            "to-review", att.parse_status_filters(["to_review"], trees=["plan"])
        )

    def test_table_renders_full_statuses_and_round_trips_into_filters(self) -> None:
        repo_str = str(self._repo)
        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "--all", "--no-color"]
        )
        self.assertEqual(rc, 0, err)

        expected_by_status = {
            "to-review": {"plrv03"},
            "auto-approved": {"plau02"},
            "superseded": {"plsu04"},
            "not-executed": {"plne05"},
            "implementing": {"spim06"},
            "implemented": {"spdn07"},
        }
        all_ids = {
            "plap01",
            "plau02",
            "plrv03",
            "plsu04",
            "plne05",
            "spim06",
            "spdn07",
            "spap08",
        }

        for status_word in expected_by_status:
            self.assertIn(status_word, out)

        for truncated in (
            "to-revie ",
            "auto-app ",
            "supersed ",
            "not-exec ",
            "implmntg",
            "implmntd",
        ):
            self.assertNotIn(truncated, out)

        for status_word, expected_ids in expected_by_status.items():
            rc_in, out_in, err_in = self._run_cli(
                [
                    "attention",
                    "--dir",
                    repo_str,
                    "--all",
                    "-s",
                    status_word,
                    "--id6-only",
                ]
            )
            self.assertEqual(rc_in, 0, f"-s {status_word}: {err_in}")
            got_in = {ln.strip() for ln in out_in.splitlines() if ln.strip()}
            self.assertEqual(got_in, expected_ids, f"-s {status_word}")

            rc_ex, out_ex, err_ex = self._run_cli(
                [
                    "attention",
                    "--dir",
                    repo_str,
                    "--all",
                    "-S",
                    status_word,
                    "--id6-only",
                ]
            )
            self.assertEqual(rc_ex, 0, f"-S {status_word}: {err_ex}")
            got_ex = {ln.strip() for ln in out_ex.splitlines() if ln.strip()}
            self.assertEqual(got_ex, all_ids - expected_ids, f"-S {status_word}")

    def test_approved_and_auto_approved_plan_cli_filtering(self) -> None:
        repo_str = str(self._repo)

        rc, out, err = self._run_cli(
            [
                "attention",
                "--dir",
                repo_str,
                "-s",
                "approved",
                "-t",
                "plan",
                "--id6-only",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            {ln.strip() for ln in out.splitlines() if ln.strip()},
            {"plap01", "plau02"},
        )

        rc, out, err = self._run_cli(
            [
                "attention",
                "--dir",
                repo_str,
                "-s",
                "auto-approved",
                "-t",
                "plan",
                "--id6-only",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            {ln.strip() for ln in out.splitlines() if ln.strip()},
            {"plau02"},
        )

        rc, out, err = self._run_cli(
            [
                "attention",
                "--dir",
                repo_str,
                "-s",
                "approved",
                "-S",
                "auto-approved",
                "-t",
                "plan",
                "--id6-only",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            {ln.strip() for ln in out.splitlines() if ln.strip()},
            {"plap01"},
        )

        rc, out, err = self._run_cli(
            [
                "attention",
                "--dir",
                repo_str,
                "-S",
                "approved",
                "-t",
                "plan",
                "--id6-only",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            {ln.strip() for ln in out.splitlines() if ln.strip()},
            {"plrv03"},
        )


class AttentionPlanRoleAndKindFilterTests(unittest.TestCase):
    """Behavioral tests for IPD 42zug-gey60: Item.plan_role (SCHEMA_VERSION = 7) and
    fail-closed --kind/--plan-role and --not-kind/--not-plan-role filtering."""

    @classmethod
    def setUpClass(cls) -> None:
        from tests.repo_template import copy_template_repo

        cls._td = tempfile.TemporaryDirectory(prefix="aw_att_42zug_")
        repo = copy_template_repo(Path(cls._td.name) / "repo")
        cfg_dir = repo / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"metadata_schema": 2}, indent=2) + "\n", encoding="utf-8"
        )
        rb = RecordBuilder(repo)
        rb.plan(
            id6="orc000",
            title="Set Orchestrator Plan",
            when="2026-12-01",
            set_name="rolefx",
            order=0,
            plan_role="orchestrator",
            status="approved",
            priority="high",
            approval='2026-12-01, human ("approved"): approved for test',
        )
        rb.plan(
            id6="chd001",
            title="First Child Plan",
            when="2026-12-01",
            set_name="rolefx",
            order=1,
            plan_role="child",
            status="approved",
            priority="high",
            approval='2026-12-01, human ("approved"): approved for test',
        )
        rb.plan(
            id6="chd002",
            title="Second Child Plan",
            when="2026-12-02",
            set_name="rolefx",
            order=2,
            plan_role="child",
            status="approved",
            priority="medium",
            approval='2026-12-02, human ("approved"): approved for test',
        )
        rb.spec(
            id6="spc001",
            title="Approved Feature Spec",
            when="2026-12-01",
            set_name="rolefx",
            order=1,
            status="approved",
        )
        cls._repo = repo

    @classmethod
    def tearDownClass(cls) -> None:
        cls._td.cleanup()

    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        import contextlib

        from agent_workflows import cli

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(argv)
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 1
        return rc, out.getvalue(), err.getvalue()

    def test_plan_kind_and_not_kind_cli_filtering_and_aliases(self) -> None:
        repo_str = str(self._repo)

        # (a) --kind child returns only the two child plan IDs (excludes orchestrator and spec)
        rc, out, err = self._run_cli(
            [
                "attention",
                "--dir",
                repo_str,
                "-s",
                "approved",
                "--kind",
                "child",
                "--id6-only",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            {ln.strip() for ln in out.splitlines() if ln.strip()},
            {"chd001", "chd002"},
        )

        # (b) --kind orchestrator returns only the orchestrator ID
        rc, out, err = self._run_cli(
            [
                "attention",
                "--dir",
                repo_str,
                "-s",
                "approved",
                "--kind",
                "orchestrator",
                "--id6-only",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            {ln.strip() for ln in out.splitlines() if ln.strip()},
            {"orc000"},
        )

        # (c) --not-kind orchestrator excludes the orchestrator while keeping children and spec
        rc, out, err = self._run_cli(
            [
                "attention",
                "--dir",
                repo_str,
                "-s",
                "approved",
                "--not-kind",
                "orchestrator",
                "--id6-only",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            {ln.strip() for ln in out.splitlines() if ln.strip()},
            {"chd001", "chd002", "spc001"},
        )

        # (d) --plan-role and --not-plan-role aliases match --kind and --not-kind
        rc, out, err = self._run_cli(
            [
                "next",
                "--dir",
                repo_str,
                "-s",
                "approved",
                "--plan-role",
                "child",
                "--id6-only",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            {ln.strip() for ln in out.splitlines() if ln.strip()},
            {"chd001", "chd002"},
        )

        rc, out, err = self._run_cli(
            [
                "next",
                "--dir",
                repo_str,
                "-s",
                "approved",
                "--not-plan-role",
                "orchestrator",
                "--id6-only",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            {ln.strip() for ln in out.splitlines() if ln.strip()},
            {"chd001", "chd002", "spc001"},
        )

        # Comma-separated/repeatable kinds select both plan roles while excluding non-plans
        rc, out, err = self._run_cli(
            [
                "attention",
                "--dir",
                repo_str,
                "-s",
                "approved",
                "--kind",
                "child,orchestrator",
                "--id6-only",
            ]
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            {ln.strip() for ln in out.splitlines() if ln.strip()},
            {"orc000", "chd001", "chd002"},
        )

    def test_plan_role_in_json_and_agent_outputs_and_schema_version_7(self) -> None:
        from agent_workflows import agent_schema

        repo_str = str(self._repo)
        expected_roles = {
            "orc000": "orchestrator",
            "chd001": "child",
            "chd002": "child",
            "spc001": None,
        }

        # --format json
        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "--format", "json"]
        )
        self.assertEqual(rc, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["schema_version"], att.SCHEMA_VERSION)
        self.assertEqual(
            {it["id"]: it["plan_role"] for it in payload["items"]},
            expected_roles,
        )

        # --json
        rc, out, err = self._run_cli(["attention", "--dir", repo_str, "--json"])
        self.assertEqual(rc, 0, err)
        payload_json = json.loads(out)
        self.assertEqual(payload_json["schema_version"], att.SCHEMA_VERSION)
        self.assertEqual(
            {it["id"]: it["plan_role"] for it in payload_json["items"]},
            expected_roles,
        )

        # --all --format json --kind child (bypasses unfiltered full-JSON audit shortcut)
        rc, out, err = self._run_cli(
            [
                "attention",
                "--dir",
                repo_str,
                "--all",
                "--format",
                "json",
                "--kind",
                "child",
            ]
        )
        self.assertEqual(rc, 0, err)
        payload_filtered = json.loads(out)
        self.assertEqual(payload_filtered["schema_version"], att.SCHEMA_VERSION)
        self.assertEqual(
            {it["id"]: it["plan_role"] for it in payload_filtered["items"]},
            {"chd001": "child", "chd002": "child"},
        )

        # --check --json emits CommandResult.to_dict() with data["items"][*]["plan_role"] via _item_dict
        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "--check", "--json"]
        )
        self.assertEqual(rc, 0, err)
        chk_payload = json.loads(out)
        self.assertEqual(
            {it["id"]: it["plan_role"] for it in chk_payload["data"]["items"]},
            expected_roles,
        )

        # --check --json --kind child filters data["items"] to child plans only
        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "--check", "--json", "--kind", "child"]
        )
        self.assertEqual(rc, 0, err)
        chk_child_payload = json.loads(out)
        self.assertEqual(
            {it["id"]: it["plan_role"] for it in chk_child_payload["data"]["items"]},
            {"chd001": "child", "chd002": "child"},
        )

        # --agent --verbose emits aw.agent/v1 with expanded evidence reflecting filtered item counts
        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "--agent", "--verbose"]
        )
        self.assertEqual(rc, 0, err)
        rec = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(agent_schema.validate_agent_record(rec), [])
        self.assertEqual(rec["schema"], "aw.agent/v1")
        att_ev = next(
            (e for e in rec.get("evidence", []) if e.get("key") == "attention"),
            None,
        )
        self.assertIsNotNone(att_ev)
        assert att_ev is not None
        self.assertEqual(att_ev["value"]["items"], 4)

        rc, out, err = self._run_cli(
            ["attention", "--dir", repo_str, "--agent", "--verbose", "--kind", "child"]
        )
        self.assertEqual(rc, 0, err)
        rec_child = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(agent_schema.validate_agent_record(rec_child), [])
        self.assertEqual(rec_child["schema"], "aw.agent/v1")
        att_ev_child = next(
            (e for e in rec_child.get("evidence", []) if e.get("key") == "attention"),
            None,
        )
        self.assertIsNotNone(att_ev_child)
        assert att_ev_child is not None
        self.assertEqual(att_ev_child["value"]["items"], 2)

        # _item_dict directly exposes plan_role for all scanned items
        scanned_items, _ = att.scan(self._repo)
        self.assertEqual(
            {
                att._item_dict(it)["id"]: att._item_dict(it)["plan_role"]
                for it in scanned_items
            },
            expected_roles,
        )

    def test_plan_kind_validation_fail_closed_across_modes_and_direct_scan_once(
        self,
    ) -> None:
        from agent_workflows import agent_schema
        from agent_workflows import selectors as _sel
        from agent_workflows.result_types import select_output

        repo_str = str(self._repo)

        # Unit checks on parse_plan_kind_filters
        self.assertEqual(att.parse_plan_kind_filters(None), frozenset())
        self.assertEqual(att.parse_plan_kind_filters([]), frozenset())
        self.assertEqual(
            att.parse_plan_kind_filters("child"),
            frozenset({"child"}),
        )
        self.assertEqual(
            att.parse_plan_kind_filters(["child, ORCHESTRATOR"]),
            frozenset({"child", "orchestrator"}),
        )
        with self.assertRaises(ValueError) as cm_bad:
            att.parse_plan_kind_filters(["bogus"], flag="--kind")
        self.assertIn("bogus", str(cm_bad.exception))
        with self.assertRaises(ValueError) as cm_empty:
            att.parse_plan_kind_filters([""], flag="--kind")
        self.assertIn("empty", str(cm_empty.exception).lower())
        with self.assertRaises(ValueError):
            att.parse_plan_kind_filters([","], flag="--kind")

        bad_arg_sets = [
            ["--kind", "bogus"],
            ["--not-kind", "invalid"],
            ["--kind", ""],
        ]
        for bad_args in bad_arg_sets:
            # Human mode
            rc, out, err = self._run_cli(["attention", "--dir", repo_str, *bad_args])
            self.assertEqual(rc, 2, f"{bad_args} human: {err}")
            self.assertEqual(out, "", f"{bad_args} human stdout must be empty")
            self.assertIn("Valid kinds: child, orchestrator.", err)

            # --id6-only list mode
            rc, out, err = self._run_cli(
                ["attention", "--dir", repo_str, *bad_args, "--id6-only"]
            )
            self.assertEqual(rc, 2, f"{bad_args} list: {err}")
            self.assertEqual(out, "", f"{bad_args} list stdout must be empty")
            self.assertIn("Valid kinds: child, orchestrator.", err)

            # --agent mode
            rc, out, err = self._run_cli(
                ["attention", "--dir", repo_str, *bad_args, "--agent"]
            )
            self.assertEqual(rc, 2, f"{bad_args} agent: {err}")
            rec = json.loads(out.strip().splitlines()[-1])
            self.assertEqual(agent_schema.validate_agent_record(rec), [])
            self.assertEqual(rec["outcome"], "cannot-run")
            self.assertEqual(rec["exit"], 2)

            # --json mode
            rc, out, err = self._run_cli(
                ["attention", "--dir", repo_str, *bad_args, "--json"]
            )
            self.assertEqual(rc, 2, f"{bad_args} json: {err}")
            payload = json.loads(out)
            self.assertEqual(payload["status"], "cannot-run")
            self.assertEqual(payload["exit_code"], 2)

        # Direct _run_with_scan_once calls with pre-built selector_spec (must still fail closed)
        pre_spec = _sel.SelectorSpec()

        def _direct(
            *,
            plan_kind: list[str] | None = None,
            not_plan_kind: list[str] | None = None,
            agent: bool = False,
            json_mode: bool = False,
        ) -> tuple[int, str, str]:
            ns = argparse.Namespace(
                dir=repo_str,
                check=False,
                agent=agent,
                json=json_mode,
                format=None,
                all=False,
                plan_kind=plan_kind or [],
                not_plan_kind=not_plan_kind or [],
            )
            out_buf, err_buf = io.StringIO(), io.StringIO()
            with redirect_stdout(out_buf), redirect_stderr(err_buf):
                ctx = select_output(ns)
                code = att._run_with_scan_once(
                    ns, self._repo, False, ctx, set(), selector_spec=pre_spec
                )
            return code, out_buf.getvalue(), err_buf.getvalue()

        rc, out, err = _direct(plan_kind=["bogus"])
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("bogus", err)

        rc, out, err = _direct(not_plan_kind=["invalid"], agent=True)
        self.assertEqual(rc, 2)
        rec_dir = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(rec_dir["outcome"], "cannot-run")
        self.assertEqual(rec_dir["exit"], 2)

        rc, out, err = _direct(plan_kind=[""], json_mode=True)
        self.assertEqual(rc, 2)
        pay_dir = json.loads(out)
        self.assertEqual(pay_dir["status"], "cannot-run")
        self.assertEqual(pay_dir["exit_code"], 2)

    def test_plan_role_db_first_disk_scan_parity_and_legacy_fallback(self) -> None:
        # DB-first and disk-scan (scan()) paths yield identical plan_role values
        db_items, _db_drift, _state_map = att._scan_db_first(self._repo)
        disk_items, _disk_drift = att.scan(self._repo)
        db_roles = {it.id: it.plan_role for it in db_items}
        disk_roles = {it.id: it.plan_role for it in disk_items}
        expected = {
            "orc000": "orchestrator",
            "chd001": "child",
            "chd002": "child",
            "spc001": None,
        }
        self.assertEqual(db_roles, expected)
        self.assertEqual(disk_roles, expected)

        # CLI filtering produces identical results on DB-first vs forced disk-scan
        repo_str = str(self._repo)
        for flags in (
            ["-s", "approved", "--kind", "child", "--id6-only"],
            ["-s", "approved", "--kind", "orchestrator", "--id6-only"],
            ["-s", "approved", "--not-kind", "orchestrator", "--id6-only"],
        ):
            rc_db, out_db, err_db = self._run_cli(
                ["attention", "--dir", repo_str, *flags]
            )
            self.assertEqual(rc_db, 0, err_db)
            with mock.patch.object(att, "_is_metadata_v2_repo", return_value=False):
                rc_disk, out_disk, err_disk = self._run_cli(
                    ["attention", "--dir", repo_str, *flags]
                )
            self.assertEqual(rc_disk, 0, err_disk)
            self.assertEqual(out_db, out_disk, f"DB-first vs disk mismatch for {flags}")

        # Legacy fallback when plan_role field is absent: order 00 -> orchestrator, >=01 -> child
        from tests.repo_template import copy_template_repo

        with tempfile.TemporaryDirectory(prefix="aw_att_42zug_legacy_") as td:
            legacy_repo = copy_template_repo(Path(td) / "repo")
            cfg_dir = legacy_repo / ".aw" / "config"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"metadata_schema": 2}, indent=2) + "\n", encoding="utf-8"
            )
            rb_leg = RecordBuilder(legacy_repo)
            orch_path = rb_leg.plan(
                id6="leg000",
                title="Legacy Orchestrator",
                when="2026-08-08",
                set_name="legset",
                order=0,
                plan_role="orchestrator",
                status="approved",
                approval='2026-08-08, human ("approved"): legacy test',
            )
            child_path = rb_leg.plan(
                id6="leg001",
                title="Legacy Child",
                when="2026-08-08",
                set_name="legset",
                order=1,
                plan_role="child",
                status="approved",
                approval='2026-08-08, human ("approved"): legacy test',
            )
            assert isinstance(orch_path, Path) and isinstance(child_path, Path)
            # Strip `plan_role` from the metadata logs to simulate legacy records lacking plan_role
            meta_dir = legacy_repo / ".aw" / "records" / "meta"
            for leg_id in ("leg000", "leg001"):
                log_p = meta_dir / f"{leg_id}.jsonl"
                updated_lines = []
                for ln in log_p.read_text(encoding="utf-8").splitlines():
                    if not ln.strip():
                        continue
                    ev = json.loads(ln)
                    if isinstance(ev.get("fields"), dict):
                        ev["fields"].pop("plan_role", None)
                    updated_lines.append(json.dumps(ev, sort_keys=True))
                log_p.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")
            rc_rb, _out_rb, err_rb = self._run_cli(
                ["index", "rebuild", "--dir", str(legacy_repo)]
            )
            self.assertEqual(rc_rb, 0, err_rb)

            # Verify fallback in DB-first (_item_from_state), disk-scan (scan), and _plans_record directly
            leg_db_items, _, leg_state_by_rel = att._scan_db_first(legacy_repo)
            for st in leg_state_by_rel.values():
                self.assertIsNone((getattr(st, "fields", {}) or {}).get("plan_role"))
            leg_disk_items, _ = att.scan(legacy_repo)
            self.assertEqual(
                {it.id: it.plan_role for it in leg_db_items},
                {"leg000": "orchestrator", "leg001": "child"},
            )
            self.assertEqual(
                {it.id: it.plan_role for it in leg_disk_items},
                {"leg000": "orchestrator", "leg001": "child"},
            )
            orch_rel = orch_path.relative_to(legacy_repo).as_posix()
            child_rel = child_path.relative_to(legacy_repo).as_posix()
            rec_o, _ = att._plans_record(
                orch_rel, orch_path, "- Id: leg000\n- Status: approved\n"
            )
            rec_c, _ = att._plans_record(
                child_rel, child_path, "- Id: leg001\n- Status: approved\n"
            )
            assert rec_o is not None and rec_c is not None
            self.assertEqual(rec_o.plan_role, "orchestrator")
            self.assertEqual(rec_c.plan_role, "child")

            rc_l, out_l, err_l = self._run_cli(
                [
                    "attention",
                    "--dir",
                    str(legacy_repo),
                    "-s",
                    "approved",
                    "--kind",
                    "child",
                    "--id6-only",
                ]
            )
            self.assertEqual(rc_l, 0, err_l)
            self.assertEqual(
                {ln.strip() for ln in out_l.splitlines() if ln.strip()},
                {"leg001"},
            )


class PreCutoverTerminalPlanAttentionTests(unittest.TestCase):
    """Pre-cutover terminal-disposition rule across legacy Markdown and metadata-v2 scans."""

    @staticmethod
    def _stamp_plan_cutover(root: Path, *, schema: int | None = None) -> None:
        cfg = root / ".aw" / "config" / "project.json"
        cfg.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = {
            "schema_version": 1,
            "cutovers": {"ipd_plan_format": "2026-10-08"},
        }
        if schema is not None:
            payload["metadata_schema"] = schema
        cfg.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    def test_legacy_markdown_and_direct_plans_record_pre_vs_post_cutover(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._stamp_plan_cutover(root)
            plans = root / ".aw" / "records" / "plans"
            (plans / "executed").mkdir(parents=True, exist_ok=True)
            (plans / "done").mkdir(parents=True, exist_ok=True)
            (plans / "superseded").mkdir(parents=True, exist_ok=True)
            (plans / "pending").mkdir(parents=True, exist_ok=True)

            # Pre-cutover terminal plans that must resolve cleanly to terminal status / done
            p_missing_exec = plans / "executed" / "20260701-0900-01-missing-status.md"
            p_missing_exec.write_text("# Legacy Executed\n\nBody.\n", encoding="utf-8")

            p_missing_done = plans / "done" / "20260702-0900-01-done-missing.md"
            p_missing_done.write_text("# Legacy Done\n\nBody.\n", encoding="utf-8")

            p_yaml_exec = plans / "executed" / "20260703-0900-01-yaml-status.md"
            p_yaml_exec.write_text(
                "---\nStatus: executed\nTitle: YAML Plan\n---\n\n# YAML Plan\n",
                encoding="utf-8",
            )

            p_impl_exec = plans / "executed" / "20260704-0900-01-implemented.md"
            p_impl_exec.write_text(
                "# Implemented Plan\n\n- Status: implemented (2026-07-01)\n",
                encoding="utf-8",
            )

            p_stale_sup = plans / "superseded" / "20260705-0900-01-stale-draft.md"
            p_stale_sup.write_text(
                "# Retired Draft\n\n- Status: draft\n",
                encoding="utf-8",
            )

            with mock.patch.object(_chain, "CURRENT_METADATA_SCHEMA", 1):
                items, drift = att.scan(root)

            self.assertEqual(drift, [], f"expected zero drift, got {drift}")
            by_name = {Path(it.path).name: it for it in items}
            self.assertEqual(by_name[p_missing_exec.name].native_status, "executed")
            self.assertEqual(by_name[p_missing_exec.name].attention_class, A.DONE)
            self.assertEqual(by_name[p_missing_done.name].native_status, "executed")
            self.assertEqual(by_name[p_missing_done.name].attention_class, A.DONE)
            self.assertEqual(by_name[p_yaml_exec.name].native_status, "executed")
            self.assertEqual(by_name[p_yaml_exec.name].attention_class, A.DONE)
            self.assertEqual(by_name[p_impl_exec.name].native_status, "executed")
            self.assertEqual(by_name[p_impl_exec.name].attention_class, A.DONE)
            self.assertEqual(by_name[p_stale_sup.name].native_status, "superseded")
            self.assertEqual(by_name[p_stale_sup.name].attention_class, A.PARKED)
            self.assertNotEqual(by_name[p_stale_sup.name].attention_class, A.READY)

            # Direct _plans_record with repo_root=None fails closed (3-arg backward compat)
            rel_missing = p_missing_exec.relative_to(root).as_posix()
            rec_no_root, drift_no_root = att._plans_record(
                rel_missing, p_missing_exec, p_missing_exec.read_text(encoding="utf-8")
            )
            self.assertIsNone(rec_no_root)
            self.assertEqual(
                [dr.rule for dr in drift_no_root], ["attention.missing-status"]
            )

            # Direct _plans_record with explicit repo_root applies pre-cutover rule
            rec_with_root, drift_with_root = att._plans_record(
                rel_missing,
                p_missing_exec,
                p_missing_exec.read_text(encoding="utf-8"),
                repo_root=root,
            )
            self.assertIsNotNone(rec_with_root)
            assert rec_with_root is not None
            self.assertEqual(rec_with_root.native_status, "executed")
            self.assertEqual(rec_with_root.attention_class, A.DONE)
            self.assertEqual(drift_with_root, [])

            # Strict cases that must still emit drift:
            # 1) Pre-cutover executed/ and done/ with conflicting terminal status
            p_conflict_exec = plans / "executed" / "20260706-0900-01-conflict.md"
            p_conflict_exec.write_text(
                "# Conflict\n\n- Status: superseded\n", encoding="utf-8"
            )
            p_conflict_done = plans / "done" / "20260707-0900-01-done-conflict.md"
            p_conflict_done.write_text(
                "# Done Conflict\n\n- Status: superseded\n", encoding="utf-8"
            )
            # 2) Post-cutover executed/ with missing status and unknown status
            p_post_missing = plans / "executed" / "20261101-0900-01-post-missing.md"
            p_post_missing.write_text("# Post Missing\n\nBody.\n", encoding="utf-8")
            p_post_unknown = plans / "executed" / "20261102-0900-01-post-unknown.md"
            p_post_unknown.write_text(
                "# Post Unknown\n\n- Status: implemented (2026-11-02)\n",
                encoding="utf-8",
            )
            # 3) Pre-cutover pending/ with missing status
            p_pending_missing = (
                plans / "pending" / "20260708-0900-01-pending-missing.md"
            )
            p_pending_missing.write_text(
                "# Pending Missing\n\nBody.\n", encoding="utf-8"
            )

            with mock.patch.object(_chain, "CURRENT_METADATA_SCHEMA", 1):
                _, strict_drift = att.scan(root)

            rules_by_name = {Path(dr.location).name: dr.rule for dr in strict_drift}
            self.assertEqual(
                rules_by_name.get(p_conflict_exec.name),
                "attention.disposition-mismatch",
            )
            self.assertEqual(
                rules_by_name.get(p_conflict_done.name),
                "attention.disposition-mismatch",
            )
            self.assertEqual(
                rules_by_name.get(p_post_missing.name),
                "attention.missing-status",
            )
            self.assertEqual(
                rules_by_name.get(p_post_unknown.name),
                "attention.unknown-status",
            )
            self.assertEqual(
                rules_by_name.get(p_pending_missing.name),
                "attention.missing-status",
            )

    def test_metadata_v2_item_from_state_and_scan_pre_vs_post_cutover(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._stamp_plan_cutover(root, schema=2)
            rb = RecordBuilder(root)

            # Pre-cutover terminal plans stored in metadata-v2 logs
            # 1) executed/ with legacy 'implemented' status (simulated m0001 checkpoint)
            rb.plan(
                id6="pre001",
                title="Pre Implemented",
                when="2026-07-01",
                set="preterm",
                order=1,
                slug="pre-impl",
                status="executed",
                disposition="executed",
                history=["- 2026-07-01 executed (t): done."],
            )
            pre001_log = root / ".aw" / "records" / "meta" / "pre001.jsonl"
            pre001_events = [
                json.loads(ln)
                for ln in pre001_log.read_text(encoding="utf-8").splitlines()
                if ln.strip()
            ]
            chk_ev = dict(pre001_events[0])
            chk_ev["op"] = "checkpoint"
            chk_ev["seq"] = 0
            chk_ev["append"] = 0
            chk_fields = dict(chk_ev.get("fields") or {})
            chk_fields["status"] = "implemented"
            chk_ev["fields"] = chk_fields
            pre001_log.write_text(
                json.dumps(chk_ev, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            # 2) superseded/ with stale 'draft' status
            rb.plan(
                id6="pre002",
                title="Pre Stale Draft",
                when="2026-07-02",
                set="preterm",
                order=2,
                slug="pre-stale",
                status="draft",
                disposition="superseded",
                history=["- 2026-07-02 draft (t): drafted."],
            )
            # 3) done/ alias with empty/missing status via direct _item_from_state
            done_rel = (
                ".aw/records/plans/done/20260703-preterm-03-pre003-done-missing.ipd.md"
            )
            done_state = _meta.State(
                id6="pre003",
                type="ipd",
                status=None,
                legacy_raw_status=None,
                filename_date="20260703",
                fields={},
            )
            done_item, done_drift = att._item_from_state(
                "plans", done_rel, done_state, repo_root=root, is_log_backed=True
            )
            self.assertIsNotNone(done_item)
            assert done_item is not None
            self.assertEqual(done_item.native_status, "executed")
            self.assertEqual(done_item.attention_class, A.DONE)
            self.assertEqual(done_drift, [])

            # 4) executed/ with YAML case-folded fields["status"] = "executed"
            yaml_rel = (
                ".aw/records/plans/executed/20260704-preterm-04-pre004-yaml.ipd.md"
            )
            yaml_state = _meta.State(
                id6="pre004",
                type="ipd",
                status=None,
                legacy_raw_status=None,
                filename_date="20260704",
                fields={"status": "executed"},
            )
            yaml_item, yaml_drift = att._item_from_state(
                "plans", yaml_rel, yaml_state, repo_root=root, is_log_backed=True
            )
            self.assertIsNotNone(yaml_item)
            assert yaml_item is not None
            self.assertEqual(yaml_item.native_status, "executed")
            self.assertEqual(yaml_item.attention_class, A.DONE)
            self.assertEqual(yaml_drift, [])

            items, drift = att.scan(root)
            self.assertEqual(drift, [], f"expected zero v2 drift, got {drift}")
            by_id = {it.id: it for it in items}
            self.assertEqual(by_id["pre001"].native_status, "executed")
            self.assertEqual(by_id["pre001"].attention_class, A.DONE)
            self.assertEqual(by_id["pre002"].native_status, "superseded")
            self.assertEqual(by_id["pre002"].attention_class, A.PARKED)
            self.assertNotEqual(by_id["pre002"].attention_class, A.READY)

            # Strict checks in metadata-v2 path:
            # Conflicting terminal status on pre-cutover executed/
            conf_rel = (
                ".aw/records/plans/executed/20260705-preterm-05-pre005-conf.ipd.md"
            )
            conf_state = _meta.State(
                id6="pre005",
                type="ipd",
                status="superseded",
                filename_date="20260705",
                fields={},
            )
            _, conf_drift = att._item_from_state(
                "plans", conf_rel, conf_state, repo_root=root, is_log_backed=True
            )
            self.assertEqual(
                [dr.rule for dr in conf_drift], ["attention.disposition-mismatch"]
            )

            # Post-cutover executed/ missing and unknown statuses still rejected
            post_rel = (
                ".aw/records/plans/executed/20261101-postterm-01-pos001-post.ipd.md"
            )
            post_missing_state = _meta.State(
                id6="pos001",
                type="ipd",
                status=None,
                filename_date="20261101",
                fields={},
            )
            post_item, post_drift = att._item_from_state(
                "plans",
                post_rel,
                post_missing_state,
                repo_root=root,
                is_log_backed=True,
            )
            self.assertIsNone(post_item)
            self.assertEqual(
                [dr.rule for dr in post_drift], ["attention.missing-status"]
            )

            post_unk_state = _meta.State(
                id6="pos002",
                type="ipd",
                status="implemented",
                filename_date="20261101",
                fields={},
            )
            post_u_item, post_u_drift = att._item_from_state(
                "plans", post_rel, post_unk_state, repo_root=root, is_log_backed=True
            )
            self.assertIsNone(post_u_item)
            self.assertEqual(
                [dr.rule for dr in post_u_drift], ["attention.unknown-status"]
            )

            # Pre-cutover pending/ missing status still rejected
            pend_rel = (
                ".aw/records/plans/pending/20260705-preterm-06-pre006-pend.ipd.md"
            )
            pend_state = _meta.State(
                id6="pre006",
                type="ipd",
                status=None,
                filename_date="20260705",
                fields={},
            )
            pend_item, pend_drift = att._item_from_state(
                "plans", pend_rel, pend_state, repo_root=root, is_log_backed=True
            )
            self.assertIsNone(pend_item)
            self.assertEqual(
                [dr.rule for dr in pend_drift], ["attention.missing-status"]
            )
