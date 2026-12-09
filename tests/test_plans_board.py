"""Tests for the plan status board helper and the `aw plans` verb (D52 follow-on).

Covers grouping/counts by disposition + readiness, legacy free-text tolerance, deterministic
`aw ipd board` output, Set grouping and warnings, plain (NO_COLOR) output, and the
front-matter-only / read-only contract.
"""

from __future__ import annotations

import argparse
import io
import json
import unittest
import unittest.mock
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from agent_workflows import agent_schema, cli
from agent_workflows import plans as plans_mod
from agent_workflows.term import Term
from tests.record_builder import RecordBuilder


def _write(
    path: Path,
    status: str | None,
    set_id: str | None = None,
    order: str | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw_fields: dict[str, str | None] = {}
    if status is None:
        effective_status = "draft"
        raw_fields["Status"] = None
    elif status in plans_mod.RECOGNIZED:
        effective_status = status
    else:
        effective_status = "draft"
        raw_fields["Status"] = status
    if set_id is None:
        raw_fields["Set"] = None
    else:
        raw_fields["Set"] = set_id
    if order is None:
        raw_fields["Order"] = None
    else:
        raw_fields["Order"] = order
    text = RecordBuilder().plan(
        title="x",
        status=effective_status,
        body="## Goal\n\nx",
        raw_fields=raw_fields,
        text_only=True,
    )
    path.write_text(text, encoding="utf-8")


def _board(root: Path) -> tuple[int, str]:
    buf = io.StringIO()
    with unittest.mock.patch("sys.stdout", buf):
        rc = cli.main(["ipd", "board", "--dir", str(root)])
    return rc, buf.getvalue()


def _fixture(root: Path) -> None:
    plans = root / ".agents" / "plans"
    _write(plans / "pending" / "20260101-0000-01-a.md", "draft")
    _write(plans / "pending" / "20260101-0001-01-b.md", "approved")
    _write(plans / "executed" / "20260101-0002-01-c.md", "EXECUTED")  # legacy uppercase
    _write(plans / "executed" / "20260101-0003-01-d.md", "DONE")  # legacy alias
    _write(plans / "not-executed" / "20260101-0004-01-e.md", "not-executed")
    _write(
        plans / "pending" / "20260101-0005-01-f.md", "GHESTALT"
    )  # unknown -> legacy/unknown
    _write(plans / "pending" / "README.md", None)  # must be skipped
    _write(
        root / ".agents" / "prompts" / "reusable" / "p.md", None
    )  # no status tolerated


class NormalizeTests(unittest.TestCase):
    def test_legacy_and_case_mapping(self):
        self.assertEqual(plans_mod.normalize_status("EXECUTED"), "executed")
        self.assertEqual(plans_mod.normalize_status("DONE"), "executed")
        # normalize_status receives a single token (the front-matter regex captures \S+); the
        # legacy "PENDING (awaiting...)" line yields the token "PENDING" -> pending -> to-review.
        self.assertEqual(plans_mod.normalize_status("PENDING"), "to-review")
        self.assertEqual(plans_mod.normalize_status("approved"), "approved")
        self.assertEqual(plans_mod.normalize_status("bogus"), plans_mod.LEGACY_GROUP)
        self.assertIsNone(plans_mod.normalize_status(None))
        self.assertIsNone(plans_mod.normalize_status("  "))


class ScanGroupTests(unittest.TestCase):
    def test_scan_groups_and_counts(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            _fixture(root)
            records = plans_mod.scan(root)
            by = plans_mod.group(records)
            # README.md skipped; 6 plans + 1 prompt = 7 records.
            self.assertEqual(len(records), 7)
            self.assertEqual(
                sorted(by["pending"]), ["approved", "draft", plans_mod.LEGACY_GROUP]
            )
            self.assertEqual(by["executed"]["executed"].__len__(), 2)  # EXECUTED + DONE
            self.assertIn("(no status)", by["reusable"])

    def test_read_only_no_mutation(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            _fixture(root)
            before = {p: p.read_bytes() for p in (root / ".agents").rglob("*.md")}
            plans_mod.scan(root)
            after = {p: p.read_bytes() for p in (root / ".agents").rglob("*.md")}
            self.assertEqual(before, after)


class BoardDeterminismTests(unittest.TestCase):
    def test_deterministic_board(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            _fixture(root)
            rc_first, first = _board(root)
            rc_second, second = _board(root)
            self.assertEqual((rc_first, rc_second), (0, 0))
            self.assertEqual(first, second)  # byte-identical across runs
            self.assertIn("pending/ (", first)
            self.assertIn("legacy/unknown", first)
            self.assertTrue(first.endswith("\n"))


class BoardRenderTests(unittest.TestCase):
    def test_plain_output_has_no_ansi(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            _fixture(root)
            buf = io.StringIO()
            term = Term(stream=buf, color=False)
            for rec in plans_mod.scan(root):
                term.line(f"{term.colorize(rec.status or 'x', 'bold')} {rec.path.name}")
            self.assertNotIn("\033[", buf.getvalue())


class SetOrderTests(unittest.TestCase):
    def test_set_id_and_order_validation(self):
        self.assertTrue(plans_mod.is_set_id_valid("editor-workflow"))
        self.assertTrue(plans_mod.is_set_id_valid("agent-comms2"))
        self.assertFalse(
            plans_mod.is_set_id_valid("Editor_Workflow")
        )  # uppercase/underscore
        self.assertFalse(plans_mod.is_set_id_valid("-leading"))
        self.assertFalse(plans_mod.is_set_id_valid("x" * 41))
        self.assertFalse(plans_mod.is_set_id_valid(""))
        self.assertEqual(plans_mod.parse_order("2"), 2)
        self.assertIsNone(plans_mod.parse_order("0"))
        self.assertIsNone(plans_mod.parse_order("-1"))
        self.assertIsNone(plans_mod.parse_order("two"))
        self.assertIsNone(plans_mod.parse_order(None))

    def test_scan_reads_set_order_and_standalone_default(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            plans = root / ".agents" / "plans"
            _write(
                plans / "pending" / "20260101-0000-01-s1.md",
                "approved",
                "editor-workflow",
                "1",
            )
            _write(
                plans / "pending" / "20260101-0001-01-s2.md",
                "reviewed",
                "editor-workflow",
                "2",
            )
            _write(
                plans / "pending" / "20260101-0002-01-lone.md", "draft"
            )  # standalone
            _write(
                plans / "pending" / "20260101-0003-01-bad.md", "draft", "Bad_ID", "1"
            )  # invalid set id
            recs = {r.path.name: r for r in plans_mod.scan(root)}
            self.assertEqual(recs["20260101-0000-01-s1.md"].set_id, "editor-workflow")
            self.assertEqual(recs["20260101-0000-01-s1.md"].order, 1)
            self.assertIsNone(recs["20260101-0002-01-lone.md"].set_id)  # standalone
            self.assertIsNone(recs["20260101-0002-01-lone.md"].order)
            self.assertIsNone(
                recs["20260101-0003-01-bad.md"].set_id
            )  # malformed -> None

    def test_group_sets_orders_members_and_warns_on_duplicate_order(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            plans = root / ".agents" / "plans"
            _write(
                plans / "pending" / "20260101-0000-01-a.md", "approved", "myset", "2"
            )
            _write(
                plans / "pending" / "20260101-0001-01-b.md", "approved", "myset", "1"
            )
            _write(
                plans / "pending" / "20260101-0002-01-c.md", "approved", "myset", "1"
            )  # dup order
            by_set = plans_mod.group_sets(plans_mod.scan(root))
            self.assertEqual(sorted(by_set), ["myset"])
            members = by_set["myset"]
            self.assertEqual(len(members), 3)
            self.assertEqual(
                plans_mod.set_warnings("myset", members),
                ["set `myset`: duplicate Order values"],
            )
            # Order-1 members sort before the Order-2 member.
            ordered = [
                r.path.name for r in sorted(members, key=plans_mod._set_member_sort_key)
            ]
            self.assertLess(
                ordered.index("20260101-0001-01-b.md"),
                ordered.index("20260101-0000-01-a.md"),
            )

    def test_no_sets_when_no_set_declared(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            _fixture(root)  # none of these declare Set:
            self.assertEqual(plans_mod.group_sets(plans_mod.scan(root)), {})


class BoardCliFilterTests(unittest.TestCase):
    def test_ipd_board_status_not(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            plans = root / ".agents" / "plans"
            _write(plans / "pending" / "20260101-0000-01-a.md", "draft")
            _write(plans / "pending" / "20260101-0001-01-b.md", "approved")
            _write(plans / "executed" / "20260101-0002-01-c.md", "executed")

            # Run with --status-not draft --json
            buf = io.StringIO()
            with unittest.mock.patch("sys.stdout", buf):
                rc = cli.main(
                    [
                        "ipd",
                        "board",
                        "--dir",
                        str(root),
                        "--status-not",
                        "draft",
                        "--json",
                    ]
                )
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            plan_statuses = [p["status"] for p in data["data"]["plans"]]
            self.assertNotIn("draft", plan_statuses)
            self.assertIn("approved", plan_statuses)

            # Test invalid status refused with exit 2
            buf_bad = io.StringIO()
            with unittest.mock.patch("sys.stdout", buf_bad):
                rc_bad = cli.main(
                    [
                        "ipd",
                        "board",
                        "--dir",
                        str(root),
                        "--status-not",
                        "bogusvalue",
                        "--json",
                    ]
                )
            self.assertEqual(rc_bad, 2)


@pytest.mark.core
class BoardNormalizedSelectorsTests(unittest.TestCase):
    """Covers 13nor-yaz62 E-03 / V-03 for aw ipd board: -s approved, -S executed, --status bogus exit 2."""

    def test_ipd_board_normalized_selectors(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            rb = RecordBuilder(root)
            rb.plan(
                id6="bd0001",
                set_name="balpha",
                order=1,
                slug="app-high",
                status="approved",
                priority="high",
                when="2026-11-20",
            )
            rb.plan(
                id6="bd0002",
                set_name="bbeta",
                order=1,
                slug="draft-low",
                status="draft",
                priority="low",
                when="2025-10-05",
            )
            rb.plan(
                id6="bd0003",
                set_name="balpha",
                order=2,
                slug="exec-plan",
                status="executed",
                disposition="executed",
                priority="medium",
                when="2026-11-22",
            )

            def _board(*extra: str) -> tuple[int, str]:
                buf = io.StringIO()
                with unittest.mock.patch("sys.stdout", buf):
                    rc = cli.main(
                        ["ipd", "board", "--dir", str(root), "--json", *extra]
                    )
                return rc, buf.getvalue()

            # -s approved selects only bd0001
            rc, out = _board("-s", "approved")
            self.assertEqual(rc, 0)
            paths = [p["path"] for p in json.loads(out)["data"]["plans"]]
            self.assertEqual(len(paths), 1)
            self.assertIn("bd0001", paths[0])

            # -S executed excludes bd0003
            rc, out = _board("-S", "executed")
            self.assertEqual(rc, 0)
            paths = [p["path"] for p in json.loads(out)["data"]["plans"]]
            self.assertEqual(len(paths), 2)
            self.assertFalse(any("bd0003" in p for p in paths))

            # Additional selector dimension (-p high / --sid balpha / -d 2026)
            rc, out = _board("-p", "high", "--sid", "balpha", "-d", "2026")
            self.assertEqual(rc, 0)
            paths = [p["path"] for p in json.loads(out)["data"]["plans"]]
            self.assertEqual(len(paths), 1)
            self.assertIn("bd0001", paths[0])

            # --status bogus exits 2 with Unrecognized --status message
            rc_bad, out_bad = _board("--status", "bogus")
            self.assertEqual(rc_bad, 2)
            self.assertIn("Unrecognized --status", json.loads(out_bad)["summary"])

    def test_ipd_board_legacy_status_aliases_preserved(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            plans = root / ".agents" / "plans"
            _write(plans / "pending" / "20260101-0000-01-a.md", "to-review")
            _write(plans / "executed" / "20260101-0003-01-d.md", "DONE")

            def _board(*extra: str) -> tuple[int, list[str]]:
                buf = io.StringIO()
                with unittest.mock.patch("sys.stdout", buf):
                    rc = cli.main(
                        ["ipd", "board", "--dir", str(root), "--json", *extra]
                    )
                return rc, [
                    p["path"] for p in json.loads(buf.getvalue())["data"]["plans"]
                ]

            # Legacy alias 'pending' normalizes to 'to-review' and matches the to-review plan
            rc_pend, paths_pend = _board("-s", "pending")
            self.assertEqual(rc_pend, 0)
            self.assertEqual(len(paths_pend), 1)
            self.assertIn("20260101-0000-01-a.md", paths_pend[0])

            # Legacy inline 'Status: DONE' normalizes to 'executed' and matches -s executed
            rc_exec, paths_exec = _board("-s", "executed")
            self.assertEqual(rc_exec, 0)
            self.assertEqual(len(paths_exec), 1)
            self.assertIn("20260101-0003-01-d.md", paths_exec[0])

            # Attention class -s ready still matches the to-review plan
            rc_ready, paths_ready = _board("-s", "ready")
            self.assertEqual(rc_ready, 0)
            self.assertEqual(len(paths_ready), 1)
            self.assertIn("20260101-0000-01-a.md", paths_ready[0])


class BoardDecodeErrorTests(unittest.TestCase):
    """Regression tests for non-UTF-8 and corrupt-log handling in plans.scan and aw ipd board (IPD 69gic-gum68)."""

    def _run_board(self, root: Path, *extra: str) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with (
            unittest.mock.patch("sys.stdout", out_buf),
            unittest.mock.patch("sys.stderr", err_buf),
        ):
            rc = cli.main(["ipd", "board", "--dir", str(root), *extra])
        return rc, out_buf.getvalue(), err_buf.getvalue()

    def test_read_set_non_utf8_returns_none_tuple(self) -> None:
        with TemporaryDirectory() as td:
            bad = Path(td) / "bad.md"
            bad.write_bytes(b"\xff\xfe\x00\x00unparseable-record")
            self.assertEqual(plans_mod.read_set(bad), (None, None))

    def test_legacy_scan_and_board_with_unreadable_plan(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            plans = root / ".agents" / "plans" / "pending"
            _write(plans / "20260101-0000-01-good.md", "approved", "myset", "1")
            bad = plans / "20260101-0001-02-bad.md"
            bad.write_bytes(b"\xff\xfe\x00\x00unparseable-record")

            result = plans_mod.scan(root)
            self.assertIsInstance(result, list)
            self.assertEqual(
                [r.path.name for r in result], ["20260101-0000-01-good.md"]
            )
            issues = getattr(result, "invalid_records", [])
            self.assertEqual(len(issues), 1)
            self.assertEqual(issues[0].rule, "board.unreadable-record")
            self.assertEqual(issues[0].path.name, "20260101-0001-02-bad.md")

            # --agent
            rc_a, out_a, err_a = self._run_board(root, "--agent")
            self.assertEqual(rc_a, 0)
            self.assertEqual(err_a, "")
            rec_a = json.loads(out_a.strip())
            self.assertEqual(rec_a["outcome"], "partial")
            self.assertIs(rec_a["complete"], False)
            self.assertEqual(rec_a["exit"], 0)
            self.assertEqual(rec_a["next"], "aw check meta --agent")
            self.assertEqual(agent_schema.validate_agent_record(rec_a), [])
            self.assertEqual(len(rec_a.get("diagnostics", [])), 1)
            self.assertEqual(rec_a["diagnostics"][0]["rule"], "board.unreadable-record")
            self.assertIn(
                "20260101-0001-02-bad.md", rec_a["diagnostics"][0]["location"]
            )

            # --agent --verbose
            rc_v, out_v, err_v = self._run_board(root, "--agent", "--verbose")
            self.assertEqual(rc_v, 0)
            self.assertEqual(err_v, "")
            rec_v = json.loads(out_v.strip())
            self.assertEqual(agent_schema.validate_agent_record(rec_v), [])
            self.assertEqual(rec_v["diagnostics"][0]["severity"], "warning")
            self.assertIn("UTF-8", rec_v["diagnostics"][0]["detail"])
            self.assertIn("aw check meta --agent", rec_v["diagnostics"][0]["fix"])

            # --json
            rc_j, out_j, err_j = self._run_board(root, "--json")
            self.assertEqual(rc_j, 0)
            self.assertEqual(err_j, "")
            pj = json.loads(out_j)
            self.assertEqual(pj["status"], "partial")
            self.assertIs(pj["complete"], False)
            self.assertEqual(pj["exit_code"], 0)
            self.assertEqual(len(pj["data"]["plans"]), 1)
            self.assertIn("20260101-0000-01-good.md", pj["data"]["plans"][0]["path"])
            self.assertEqual(pj["next_actions"][0]["command"], "aw check meta --agent")
            self.assertEqual(len(pj["diagnostics"]), 1)
            self.assertEqual(pj["diagnostics"][0]["rule"], "board.unreadable-record")

            # human
            rc_h, out_h, err_h = self._run_board(root, "--no-color")
            self.assertEqual(rc_h, 0)
            self.assertEqual(err_h, "")
            self.assertIn("20260101-0000-01-good.md", out_h)
            self.assertNotIn("(no status)", out_h)
            self.assertIn("!  board.unreadable-record:", out_h)
            self.assertIn("Remedy:", out_h)
            self.assertGreater(
                out_h.index("board.unreadable-record"),
                out_h.index("20260101-0000-01-good.md"),
            )

    def test_legacy_board_all_plans_unreadable_surfaces_diagnostics(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            plans = root / ".agents" / "plans" / "pending"
            plans.mkdir(parents=True, exist_ok=True)
            (plans / "20260101-0001-01-onlybad.md").write_bytes(
                b"\xff\xfe\x00\x00unparseable-record"
            )

            rc_a, out_a, err_a = self._run_board(root, "--agent")
            self.assertEqual(rc_a, 0)
            self.assertEqual(err_a, "")
            rec_a = json.loads(out_a.strip())
            self.assertEqual(rec_a["outcome"], "partial")
            self.assertIs(rec_a["complete"], False)
            self.assertEqual(rec_a["exit"], 0)
            self.assertEqual(rec_a["next"], "aw check meta --agent")
            self.assertEqual(agent_schema.validate_agent_record(rec_a), [])
            self.assertEqual(rec_a["diagnostics"][0]["rule"], "board.unreadable-record")

            rc_j, out_j, err_j = self._run_board(root, "--json")
            self.assertEqual(rc_j, 0)
            self.assertEqual(err_j, "")
            pj = json.loads(out_j)
            self.assertEqual(pj["status"], "partial")
            self.assertIs(pj["complete"], False)
            self.assertEqual(pj["data"]["plans"], [])
            self.assertEqual(len(pj["diagnostics"]), 1)

            rc_h, out_h, err_h = self._run_board(root, "--no-color")
            self.assertEqual(rc_h, 0)
            self.assertEqual(err_h, "")
            self.assertIn("no matching plans", out_h)
            self.assertIn("!  board.unreadable-record:", out_h)

    def test_v2_corrupt_log_unindexed_and_pending_scoping(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td).resolve()
            cfg_dir = root / ".aw" / "config"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            (cfg_dir / "project.json").write_text(
                json.dumps({"schema_version": 2, "metadata_schema": 2}) + "\n",
                encoding="utf-8",
            )
            rb = RecordBuilder(root)
            good_p = Path(
                rb.plan(
                    id6="gd0001",
                    set="vset",
                    order=1,
                    slug="good-plan",
                    status="approved",
                    disposition="pending",
                    when="2026-11-01",
                )
            )
            corrupt_p = Path(
                rb.plan(
                    id6="cr0002",
                    set="vset",
                    order=2,
                    slug="corrupt-log-plan",
                    status="draft",
                    disposition="pending",
                    when="2026-11-01",
                )
            )
            exec_bad = (
                root
                / ".aw"
                / "records"
                / "plans"
                / "executed"
                / "20261101-vset-03-ex0003-exec-bad.ipd.md"
            )
            exec_bad.parent.mkdir(parents=True, exist_ok=True)
            exec_bad.write_bytes(b"\xff\xfe\x00\x00unreadable-executed")

            # Unindexed non-UTF-8 plan without filename id6 and prompt with filename id6
            unidx_no_id = good_p.parent / "legacy-no-id-bad.md"
            unidx_no_id.write_bytes(b"\xff\xfe\x00\x00unindexed-no-id")
            unidx_prompt = (
                root
                / ".aw"
                / "records"
                / "prompts"
                / "pending"
                / "20261101-pset-01-pr0004-bad-prompt.prompt.md"
            )
            unidx_prompt.parent.mkdir(parents=True, exist_ok=True)
            unidx_prompt.write_bytes(b"\xff\xfe\x00\x00unindexed-prompt")

            # Corrupt meta/cr0002.jsonl while keeping corrupt_p valid UTF-8 Markdown
            meta_log = root / ".aw" / "records" / "meta" / "cr0002.jsonl"
            meta_log.write_text("{corrupt json line\n", encoding="utf-8")

            rc_all, out_all, err_all = self._run_board(root, "--agent")
            self.assertEqual(rc_all, 0)
            self.assertEqual(err_all, "")
            rec_all = json.loads(out_all.strip())
            self.assertEqual(rec_all["outcome"], "partial")
            self.assertIs(rec_all["complete"], False)
            self.assertEqual(agent_schema.validate_agent_record(rec_all), [])
            diags_all = rec_all.get("diagnostics", [])
            rules_by_loc = {d["location"]: d["rule"] for d in diags_all}
            self.assertEqual(len(diags_all), 4)
            self.assertTrue(
                any(
                    "cr0002" in loc and rule == "board.incomplete-record"
                    for loc, rule in rules_by_loc.items()
                )
            )
            self.assertTrue(
                any(
                    "ex0003" in loc and rule == "board.unreadable-record"
                    for loc, rule in rules_by_loc.items()
                )
            )
            self.assertTrue(
                any(
                    "legacy-no-id-bad.md" in loc and rule == "board.unreadable-record"
                    for loc, rule in rules_by_loc.items()
                )
            )
            self.assertTrue(
                any(
                    "pr0004" in loc and rule == "board.unreadable-record"
                    for loc, rule in rules_by_loc.items()
                )
            )

            # Corrupt meta/cr0002.jsonl with non-UTF-8 Markdown -> board.unreadable-record
            corrupt_p.write_bytes(b"\xff\xfe\x00\x00non-utf8-with-corrupt-log")
            rc_u, out_u, err_u = self._run_board(root, "--agent")
            self.assertEqual(rc_u, 0)
            self.assertEqual(err_u, "")
            rec_u = json.loads(out_u.strip())
            self.assertTrue(
                any(
                    "cr0002" in d["location"] and d["rule"] == "board.unreadable-record"
                    for d in rec_u.get("diagnostics", [])
                )
            )

            # Remove pending bad files, leaving only exec_bad in executed/:
            # disposition="pending" / pending=True scoping must stay clean while full board reports exec_bad.
            corrupt_p.unlink()
            meta_log.unlink()
            unidx_no_id.unlink()
            unidx_prompt.unlink()

            pend_scan = plans_mod.scan(root, disposition="pending")
            self.assertEqual([r.path.name for r in pend_scan], [good_p.name])
            self.assertEqual(pend_scan.invalid_records, [])

            out_pend_buf = io.StringIO()
            err_pend_buf = io.StringIO()
            args_pend = argparse.Namespace(
                dir=str(root),
                pending=True,
                status_filter=None,
                status_not_filter=None,
                agent=True,
                json=False,
            )
            with (
                unittest.mock.patch("sys.stdout", out_pend_buf),
                unittest.mock.patch("sys.stderr", err_pend_buf),
            ):
                rc_pend = cli._run_plans(
                    args_pend, Term(stream=out_pend_buf, color=False)
                )
            self.assertEqual(rc_pend, 0)
            self.assertEqual(err_pend_buf.getvalue(), "")
            rec_pend = json.loads(out_pend_buf.getvalue().strip())
            self.assertEqual(rec_pend["outcome"], "clean")
            self.assertIs(rec_pend["complete"], True)
            self.assertNotIn("diagnostics", rec_pend)

            rc_full, out_full, err_full = self._run_board(root, "--agent")
            self.assertEqual(rc_full, 0)
            self.assertEqual(err_full, "")
            rec_full = json.loads(out_full.strip())
            self.assertEqual(rec_full["outcome"], "partial")
            self.assertIs(rec_full["complete"], False)
            self.assertEqual(len(rec_full.get("diagnostics", [])), 1)
            self.assertIn("ex0003", rec_full["diagnostics"][0]["location"])


if __name__ == "__main__":
    unittest.main()
