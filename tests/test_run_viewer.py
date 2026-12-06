"""Unit tests for `agent_workflows.run_viewer` (aw runs / run viewer).

Run records are intentionally gitignored, so tests construct the small, representative
record set they need instead of reading a developer's live repository.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest import TestCase

import pytest

from agent_workflows import agent_schema, cli, run_viewer, runner_shared
from agent_workflows.run_ledger_schema import LEDGER_SCHEMA_VERSION
from agent_workflows.run_ledger_store import RunLedgerStore
from agent_workflows.term import Term, strip_ansi
from tests.record_builder import RecordBuilder

# --------------------------------------------------------------------------------------------------
# Live-runs isolation: no test in this module may read the checkout's live runs tree.
# --------------------------------------------------------------------------------------------------
#
# WHAT IT CATCHES, AND WHY (`30cen-gat66`, `83xuk-zow83`). `.aw/records/runs/` is gitignored, box-local driver
# output. A test that reads it passes on a machine that has run the driver and fails in a fresh clone,
# in CI, and in a lane worktree. Fourteen cases did that until plan `83xuk-zow83` moved them onto
# `_build_viewer_fixture`. This guard catches regression reads under `.aw/records/runs/` (and legacy
# run roots) during test execution.
#
# AUDIT HOOK MECHANISM AND SCOPE. Python audit hooks (`sys.addaudithook`) cannot be removed once
# registered. The hook is therefore flag-gated via `_ARMED[0]` so it is active only while a test in
# this module executes, and inert for any other tests sharing the worker process.
#
# EXISTENCE PROBES VS REAL READS. `Path.is_dir()`, `exists()`, and `stat()` emit no audit event in
# Python, whereas `iterdir()` emits `os.scandir`, `os.listdir()` emits `os.listdir`, and file reading
# emits `open`. Existence probes are deliberately allowed, while directory listings and file opens
# under the guarded roots fail.
#
# HONEST REACH AND LIMITATIONS (F-5). This guard protects this module only, for in-process reads, and
# ONLY on a box where the live tree exists, since `run_viewer.discover_run_dirs` checks `r.is_dir()`
# before scanning and an absent root is never scanned past `is_dir`. On a machine with no live runs
# tree (such as a fresh clone, CI, or a lane worktree), an unisolated call to `discover_run_dirs`
# returns an empty list without emitting an audit event; the guard is inert where no live tree exists.
# CI does not enforce this guard; it is designed to catch regressions on the author's machine where
# live run records actually exist.
_REPO = Path(__file__).resolve().parents[1]
try:
    _canonical_runs = runner_shared.state_root(_REPO)
except Exception:
    _canonical_runs = _REPO / ".aw" / "records" / "runs"

_LIVE_RUN_ROOTS: list[str] = [
    os.path.realpath(str(_canonical_runs)),
    os.path.realpath(str(_REPO / ".aw" / "runs")),
    os.path.realpath(str(_REPO / ".agents" / "runs")),
]

_ARMED: list[bool] = [False]
_HITS: list[tuple[str, str]] = []


def _hook(event: str, args: tuple[Any, ...]) -> None:
    if not _ARMED[0]:
        return
    if event in ("open", "os.scandir", "os.listdir"):
        try:
            p = os.path.realpath(os.fsdecode(args[0]))
        except Exception:
            return
        for g in _LIVE_RUN_ROOTS:
            if p == g or p.startswith(g + os.sep):
                _HITS.append((event, p))
                break


sys.addaudithook(_hook)


@pytest.fixture(autouse=True)
def _forbid_live_runs_reads():
    _HITS.clear()
    _ARMED[0] = True
    try:
        yield
    finally:
        _ARMED[0] = False
    if _HITS:
        hits = list(_HITS)
        _HITS.clear()
        first_event, first_path = hits[0]
        pytest.fail(
            f"Test performed live runs read ({first_event} on {first_path!r}). "
            ".aw/records/runs/ is gitignored and box-local; "
            "use _build_viewer_fixture instead. "
            f"Total hits: {hits}"
        )


# --------------------------------------------------------------------------------------------------
# Fixture helpers for the unresolvable-target refusal (runsverify 73zub-veb62 E-05)
# --------------------------------------------------------------------------------------------------

#: A resolvable run id in the fixture below. Its trailing digits double as the substring-match case.
_FIXTURE_RUN = "run-20260901T000000Z-2367239"
#: A Set the fixture declares (two runs carry it), i.e. the legitimate setid-resolution case.
_FIXTURE_SETID = "runnernorm"


def _build_viewer_fixture(root: Path) -> Path:
    """Write four driver run records under ``root``, then return ``root``."""
    runs = root / ".aw" / "records" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    specs = [
        (_FIXTURE_RUN, _FIXTURE_SETID),
        ("run-20260901T010000Z-1111111", _FIXTURE_SETID),
        ("run-20260902T000000Z-2222222", "lanectn"),
        # The leaf-name collision the `--` escape hatch exists for.
        ("run-20260902T010000Z-3333333", "status"),
    ]
    for run_id, setid in specs:
        d = runs / run_id
        d.mkdir(exist_ok=True)
        (d / "state.json").write_text(
            json.dumps(
                {
                    "run_id": run_id,
                    "created_at": "2026-09-01T00:00:00+00:00",
                    "updated_at": "2026-09-01T01:00:00+00:00",
                    "driver": {
                        "path": "agent_workflows/oc_runipd.py",
                        "host": "opencode",
                    },
                    "options": {"base_branch": "main", "worktree": "clean"},
                    "selectors": [setid],
                    "queue": [
                        {
                            "position": 1,
                            "id6": "aaa111",
                            "setid": setid,
                            "action": "execute",
                            "status": "complete",
                            "configured_file": "",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
    return root


def _run_viewer(root: Path, argv: list[str]) -> tuple[str, str, int]:
    """Invoke `aw runs` through the REAL cli entry point. Returns ``(stdout, stderr, rc)``."""
    out, err = io.StringIO(), io.StringIO()
    try:
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(["runs", "--dir", str(root), *argv])
    except SystemExit as exc:
        rc = int(exc.code or 0)
    return out.getvalue(), err.getvalue(), rc


class RunViewerTests(TestCase):
    def setUp(self):
        self.maxDiff = None
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary_directory.name)
        self._create_run_fixtures()

    def tearDown(self):
        self._temporary_directory.cleanup()

    def _run_dir(self, run_id):
        return self.root / ".aw" / "records" / "runs" / run_id

    def _create_run_fixtures(self):
        records = (
            (
                "run-20260827T212854Z-2364829",
                "2026-08-27T12:00:00+00:00",
                [
                    {
                        "position": 1,
                        "id6": "pre001",
                        "setid": "ipddeps",
                        "action": "execute",
                        "status": "executed",
                        "verification_status": "verified",
                    }
                ],
            ),
            (
                "run-20260827T212958Z-2367239",
                "2026-08-27T13:00:00+00:00",
                [
                    {
                        "position": 1,
                        "id6": "55kaz-niv97",
                        "setid": "runnernorm",
                        "action": "execute",
                        "status": "partial",
                        "last_outcome": {
                            "disposition": "dependency-blocked",
                            "summary": "Waiting for dependency.",
                            "incomplete_requirements": ["dependency remains pending"],
                        },
                    },
                    {
                        "position": 2,
                        "id6": "39how-yos11",
                        "setid": "runnernorm",
                        "action": "execute",
                        "status": "substantially-complete",
                        "verification_status": "verified",
                    },
                    {
                        "position": 3,
                        "id6": "22kiq-nok90",
                        "setid": "runnernorm",
                        "action": "execute",
                        "status": "executed",
                        "verification_status": "verified",
                    },
                ],
            ),
            (
                "run-20260828T000000Z-999999",
                "2026-08-28T00:00:00+00:00",
                [
                    {
                        "position": 1,
                        "id6": "last01",
                        "setid": "other",
                        "action": "execute",
                        "status": "executed",
                        "verification_status": "verified",
                    }
                ],
            ),
        )
        for run_id, timestamp, queue in records:
            run_dir = self._run_dir(run_id)
            run_dir.mkdir(parents=True)
            (run_dir / "state.json").write_text(
                json.dumps(
                    {
                        "run_id": run_id,
                        "created_at": timestamp,
                        "updated_at": timestamp,
                        "driver": {"path": "agent_workflows/oc_runipd.py"},
                        "queue": queue,
                    }
                ),
                encoding="utf-8",
            )

    def _interrupted_fixture(self, root, file_status, bucket, run_status="interrupted"):
        """One synthetic plan at ``file_status`` in ``bucket``/, audited against ``run_status``."""
        d = root / ".aw" / "records" / "plans" / bucket
        d.mkdir(parents=True, exist_ok=True)
        (d / "20260908-intr-01-intr01-a-slug.ipd.md").write_text(
            RecordBuilder().plan(
                title="a slug", id6="intr01", status=file_status, text_only=True
            )
        )
        step = run_viewer.StepSummary(
            position=1,
            id6="intr01",
            setid="intr",
            action="execute",
            status=run_status,
            configured_file="",
            stem="20260908-intr-01-intr01-a-slug",
        )
        return step, run_viewer.audit_step_artifact(step, repo_root=root)

    def test_discover_and_resolve_runs(self):
        runs = run_viewer.discover_run_dirs(self.root)
        self.assertTrue(len(runs) > 0)
        self.assertTrue(all(r.is_dir() for r in runs))
        self.assertTrue(all(r.name.startswith("run-") for r in runs))

        # resolve empty matches all
        resolved = run_viewer.resolve_target_runs([], self.root)
        self.assertEqual(len(resolved), len(runs))

        # resolve by substring and setid
        resolved_sub = run_viewer.resolve_target_runs(["2367239"], self.root)
        self.assertEqual(len(resolved_sub), 1)
        self.assertIn("2367239", resolved_sub[0].name)
        resolved_set = run_viewer.resolve_target_runs(["runnernorm"], self.root)
        self.assertTrue(len(resolved_set) >= 1)

        # load summary state json
        summary = run_viewer.load_run_summary(resolved_sub[0], self.root)
        self.assertIsNotNone(summary)
        self.assertEqual(summary.run_id, "run-20260827T212958Z-2367239")
        self.assertEqual(summary.driver, "OpenCode")
        self.assertIn("runnernorm", summary.setids)
        self.assertEqual(len(summary.steps), 3)
        s1 = summary.steps[0]
        self.assertEqual(s1.id6, "55kaz-niv97")
        self.assertEqual(s1.status, "partial")
        self.assertEqual(s1.disposition, "dependency-blocked")
        self.assertTrue(len(s1.incomplete_requirements) > 0)
        s2 = summary.steps[1]
        self.assertEqual(s2.id6, "39how-yos11")
        self.assertEqual(s2.status, "substantially-complete")
        self.assertEqual(s2.verification_status, "verified")

        # fallback execution-report.md
        with tempfile.TemporaryDirectory() as td:
            run_d = Path(td) / "run-20260825T000000Z-999999"
            run_d.mkdir()
            (run_d / "execution-report.md").write_text(
                "# Execution Report: run-20260825T000000Z-999999\n\n"
                "- Created: 2026-08-25T00:00:00+00:00\n"
                "- Updated: 2026-08-25T01:00:00+00:00\n"
                "- Selectors: `testset`\n\n"
                "| # | id6 | Set | Action | Status | Verify | Attempts | Last session |\n"
                "|---:|---|---|---|---|---|---:|---|\n"
                "| 1 | `abc123` | `testset` | `execute` | executed | verified | 1 | `ses_123` |\n",
                encoding="utf-8",
            )
            fb_summary = run_viewer.load_run_summary(run_d, Path("."))
            self.assertIsNotNone(fb_summary)
            self.assertEqual(fb_summary.run_id, "run-20260825T000000Z-999999")
            self.assertEqual(len(fb_summary.steps), 1)
            self.assertEqual(fb_summary.steps[0].id6, "abc123")
            self.assertEqual(fb_summary.steps[0].status, "executed")
            self.assertEqual(fb_summary.steps[0].verification_status, "verified")

    def test_format_step_and_run_human(self):
        term = Term(color=False)
        step = run_viewer.StepSummary(
            position=1,
            id6="55kaz-niv97",
            setid="runnernorm",
            action="execute",
            status="partial",
            configured_file=".aw/records/plans/pending/20260825-runnernorm-00-55kaz-niv97-test.ipd.md",
            stem="20260825-runnernorm-00-55kaz-niv97",
            attempts_count=1,
            disposition="dependency-blocked",
            cost=12.3456,
            tokens={"total": 50000},
        )
        line = run_viewer.format_step_line(step, term)
        self.assertIn("fail-verify", line)
        self.assertIn("plan", line)
        self.assertIn("20260825-runnernorm-00-55kaz-niv97", line)
        self.assertIn("[attempts: 1]", line)
        self.assertIn("dependency-blocked", line)
        self.assertIn("[$12.35]", line)

        run_d = self._run_dir("run-20260827T212958Z-2367239")
        summary = run_viewer.load_run_summary(run_d, self.root)
        self.assertIsNotNone(summary)
        formatted = run_viewer.format_run_human(
            summary, term, detail=False, repo_root=self.root
        )
        self.assertIn("run-20260827T212958Z-2367239", formatted)
        self.assertIn("[runnernorm]", formatted)
        self.assertIn("55kaz-niv97", formatted)
        self.assertIn("39how-yos11", formatted)
        self.assertIn("22kiq-nok90", formatted)

        formatted_detail = run_viewer.format_run_human(
            summary, term, detail=True, repo_root=self.root
        )
        self.assertIn("! incomplete:", formatted_detail)
        self.assertIn("* summary:", formatted_detail)

        formatted_short = run_viewer.format_run_human(
            summary, term, short=True, repo_root=self.root
        )
        self.assertIn("Status", formatted_short)
        self.assertIn("Landed", formatted_short)
        self.assertIn("Date", formatted_short)
        self.assertIn("SetID", formatted_short)
        self.assertIn("N", formatted_short)
        self.assertIn("ID", formatted_short)
        self.assertIn("Action", formatted_short)
        self.assertIn("Verified", formatted_short)
        self.assertNotIn("Attempts", formatted_short)
        self.assertNotIn("Total Cost", formatted_short)

        # with cost and token detail
        step1 = run_viewer.StepSummary(
            position=1,
            id6="abc123",
            setid="testset",
            action="execute",
            status="executed",
            configured_file="",
            stem="testset-abc123",
            cost=10.50,
            tokens={"total": 100000, "input": 80000, "output": 20000},
        )
        step2 = run_viewer.StepSummary(
            position=2,
            id6="def456",
            setid="testset",
            action="review",
            status="reviewed",
            configured_file="",
            stem="testset-def456",
            cost=5.25,
            tokens={"total": 50000, "input": 40000, "output": 10000},
        )
        run_with_cost = run_viewer.RunSummary(
            run_id="run-20260829T000000Z-111111",
            run_dir=Path("."),
            created_at="2026-08-29T00:00:00+00:00",
            setids=["testset"],
            steps=[step1, step2],
            counts={"executed": 1, "reviewed": 1},
            total_cost=15.75,
            total_tokens={"total": 150000, "input": 120000, "output": 30000},
        )
        formatted_cost = run_viewer.format_run_human(
            run_with_cost, term, detail=True, repo_root=self.root
        )
        self.assertIn("$15.75", formatted_cost)
        self.assertIn("150.00K tok", formatted_cost)
        self.assertIn("$ cost: $10.50", formatted_cost)
        self.assertIn("* tokens: 100.00K tot", formatted_cost)

    def test_run_viewer_cli_target_human(self):
        ns = argparse.Namespace(
            dir=str(self.root),
            target=["run-20260827T212958Z-2367239"],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            detail=False,
            short=False,
            json=False,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = run_viewer.run_viewer_cli(ns)
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("run-20260827T212958Z-2367239", out)
        self.assertIn("runnernorm", out)

    def test_run_viewer_cli_flags_short_summary_latest(self):
        # short mode
        ns_short = argparse.Namespace(
            dir=str(self.root),
            target=[],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            last=2,
            since=None,
            detail=False,
            short=True,
            summary_only=False,
            latest_only=False,
            issues=False,
            json=False,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns_short), 0)
        out = buf.getvalue()
        self.assertIn("Verified", out)
        self.assertNotIn("Total Tok", out)
        self.assertNotIn("Summary across", out)

        # summary_only mode on fixture with cost
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run_dir = root / ".aw" / "records" / "runs" / "run-20260829T000000Z-222222"
            run_dir.mkdir(parents=True)
            state = {
                "run_id": "run-20260829T000000Z-222222",
                "driver": "OpenCode",
                "queue": [
                    {
                        "position": 1,
                        "id6": "item01",
                        "setid": "test",
                        "action": "execute",
                        "status": "complete",
                        "disposition": "executed",
                        "configured_file": "",
                        "stem": "20260829-test-01-item01",
                        "attempts": [
                            {
                                "attempt": 1,
                                "cost": 1.25,
                                "tokens": {
                                    "total": 1000,
                                    "input": 600,
                                    "output": 300,
                                    "cache": 100,
                                },
                            }
                        ],
                    }
                ],
            }
            (run_dir / "state.json").write_text(json.dumps(state))

            ns_sum = argparse.Namespace(
                dir=str(root),
                target=[],
                set=None,
                ipd=None,
                status=None,
                failed=False,
                active=False,
                latest=False,
                last=2,
                since=None,
                detail=False,
                short=False,
                summary_only=True,
                latest_only=False,
                issues=False,
                json=False,
                agent=False,
                no_color=True,
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(run_viewer.run_viewer_cli(ns_sum), 0)
            out = buf.getvalue()
            self.assertIn("Summary across", out)
            self.assertIn("Breakdown by Status:", out)

        # conflict between short and summary_only
        ns_conflict = argparse.Namespace(
            dir=str(self.root),
            target=[],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            last=2,
            since=None,
            detail=False,
            short=True,
            summary_only=True,
            latest_only=False,
            issues=False,
            json=False,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns_conflict), 2)
        self.assertIn("cannot be used with", buf.getvalue())

        # latest_only
        ns_latest = argparse.Namespace(
            dir=str(self.root),
            target=[],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            last=5,
            since=None,
            detail=False,
            short=False,
            summary_only=False,
            latest_only=True,
            issues=False,
            json=False,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns_latest), 0)
        out = buf.getvalue()
        self.assertIn("Data from", out)
        self.assertIn("Verified", out)
        self.assertNotIn("Summary across", out)

        # conflict between summary_only and latest_only
        ns_latest_conf = argparse.Namespace(
            dir=str(self.root),
            target=[],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            last=2,
            since=None,
            detail=False,
            short=False,
            summary_only=True,
            latest_only=True,
            issues=False,
            json=False,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns_latest_conf), 2)
        self.assertIn("cannot be used with --summary-only", buf.getvalue())

    def test_run_viewer_cli_formats_and_filters(self):
        # json mode
        ns_json = argparse.Namespace(
            dir=str(self.root),
            target=["run-20260827T212958Z-2367239"],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            last=None,
            since=None,
            detail=False,
            short=False,
            summary_only=False,
            latest_only=False,
            issues=False,
            json=True,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns_json), 0)
        data = json.loads(buf.getvalue())
        self.assertIn("runs", data)
        self.assertEqual(len(data["runs"]), 1)
        self.assertEqual(data["runs"][0]["run_id"], "run-20260827T212958Z-2367239")

        # agent mode
        ns_agent = argparse.Namespace(
            dir=str(self.root),
            target=["run-20260827T212958Z-2367239"],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            last=None,
            since=None,
            detail=False,
            short=False,
            summary_only=False,
            latest_only=False,
            issues=False,
            json=False,
            agent=True,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns_agent), 0)
        lines = [line for line in buf.getvalue().strip().splitlines() if line]
        self.assertEqual(len(lines), 2)
        rec_item = json.loads(lines[0])
        self.assertEqual(agent_schema.validate_agent_record(rec_item), [])
        self.assertEqual(rec_item["kind"], "item")
        self.assertEqual(rec_item["run_id"], "run-20260827T212958Z-2367239")
        rec_summary = json.loads(lines[1])
        self.assertEqual(agent_schema.validate_agent_record(rec_summary), [])
        self.assertEqual(rec_summary["kind"], "summary")
        self.assertEqual(rec_summary["total"], 1)
        self.assertEqual(rec_summary["emitted"], 1)
        self.assertEqual(rec_summary["omitted"], 0)
        self.assertEqual(rec_summary["outcome"], "clean")
        self.assertEqual(rec_summary["exit"], 0)

        # filters: status and set
        ns_filter = argparse.Namespace(
            dir=str(self.root),
            target=[],
            set="runnernorm",
            ipd=None,
            status="partial",
            failed=False,
            active=False,
            latest=False,
            last=None,
            since=None,
            detail=False,
            short=False,
            summary_only=False,
            latest_only=False,
            issues=False,
            json=True,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns_filter), 0)
        filt_data = json.loads(buf.getvalue())
        self.assertEqual(len(filt_data["runs"]), 1)
        self.assertEqual(filt_data["runs"][0]["run_id"], "run-20260827T212958Z-2367239")

        # aw cli entry point: aw runs
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli.main(["runs", "--dir", str(self.root), "--json", "2367239"])
        self.assertEqual(rc, 0)
        self.assertIn("2367239", buf.getvalue())

    def test_parse_since_timestamp_and_cli(self):
        fixed_now = datetime(2026, 8, 27, 19, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(
            run_viewer.parse_since_timestamp("1d", fixed_now),
            datetime(2026, 8, 26, 19, 0, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(
            run_viewer.parse_since_timestamp("2h", fixed_now),
            datetime(2026, 8, 27, 17, 0, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(
            run_viewer.parse_since_timestamp("1.5h", fixed_now),
            datetime(2026, 8, 27, 17, 30, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(
            run_viewer.parse_since_timestamp("1w", fixed_now),
            datetime(2026, 8, 20, 19, 0, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(
            run_viewer.parse_since_timestamp("2026-08-29"),
            datetime(2026, 8, 29, 0, 0, 0, tzinfo=timezone.utc),
        )
        with self.assertRaises(ValueError):
            run_viewer.parse_since_timestamp("invalid-date")
        with self.assertRaises(ValueError):
            run_viewer.parse_since_timestamp("")

        # CLI since filter
        ns = argparse.Namespace(
            dir=str(self.root),
            target=[],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            last=None,
            since="2026-08-27T12:30:00+00:00",
            detail=False,
            short=False,
            summary_only=False,
            latest_only=False,
            issues=False,
            json=True,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns), 0)
        data = json.loads(buf.getvalue())
        run_ids = [r["run_id"] for r in data["runs"]]
        self.assertIn("run-20260827T212958Z-2367239", run_ids)
        self.assertIn("run-20260828T000000Z-999999", run_ids)
        self.assertNotIn("run-20260827T212854Z-2364829", run_ids)

    def test_extract_log_metrics(self):
        with tempfile.TemporaryDirectory() as td:
            log_p = Path(td) / "session.jsonl"
            # OpenCode step format
            lines = [
                json.dumps(
                    {
                        "type": "step_finish",
                        "part": {
                            "tokens": {
                                "input": 1000,
                                "output": 200,
                                "total": 1200,
                                "cache": {"read": 50, "write": 10},
                            },
                            "cost": 0.052,
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "step_finish",
                        "part": {
                            "tokens": {
                                "input": 2000,
                                "output": 300,
                                "total": 2300,
                                "cache": {"read": 100, "write": 20},
                            },
                            "cost": 0.098,
                        },
                    }
                ),
            ]
            log_p.write_text("\n".join(lines), encoding="utf-8")
            cost, toks = run_viewer.extract_log_metrics(log_p)
            self.assertAlmostEqual(cost, 0.15)
            # Normalized to include cache (3000 + 500 + 180 = 3680)
            self.assertEqual(toks["total"], 3680)
            self.assertEqual(toks["input"], 3000)
            self.assertEqual(toks["output"], 500)
            self.assertEqual(toks["cache"], 180)

            # Antigravity format
            lines_ag = [
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 1,
                            "state": "DONE",
                            "step_type": "agent_response",
                            "usage": {
                                "input_tokens": 1000,
                                "output_tokens": 250,
                                "cache_read_tokens": 5000,
                                "thinking_tokens": 120,
                                "total_tokens": 1250,
                            },
                            "cost": 0.025,
                        },
                    }
                ),
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 2,
                            "state": "DONE",
                            "step_type": "agent_response",
                            "usage": {
                                "input_tokens": 2000,
                                "output_tokens": 300,
                                "cache_read_tokens": 4000,
                                "thinking_tokens": 80,
                                "total_tokens": 2300,
                            },
                            "cost": 0.050,
                        },
                    }
                ),
            ]
            log_p.write_text("\n".join(lines_ag), encoding="utf-8")
            cost_ag, toks_ag = run_viewer.extract_log_metrics(log_p)
            self.assertAlmostEqual(cost_ag, 0.075)
            # Antigravity emits total_tokens = input + output (excluding cache_read_tokens);
            # extract_log_metrics normalizes total to include cache so it matches OpenCode
            # rows and the run summary Total row (3000 + 550 + 9000 = 12550).
            self.assertEqual(toks_ag["total"], 12550)
            self.assertEqual(toks_ag["input"], 3000)
            self.assertEqual(toks_ag["output"], 550)
            self.assertEqual(toks_ag["cache"], 9000)
            self.assertEqual(toks_ag["reasoning"], 200)

    def test_format_run_summary_normalizes_agy_total_tokens_and_omits_unrecorded_spend(
        self,
    ):
        from agent_workflows import render_stream

        state = {
            "run_id": "run-20261129T052613Z-1471752",
            "driver": {"id": "agy_runipd"},
            "started_at": "2026-11-29T05:26:13+00:00",
            "queue": [
                {
                    "position": 1,
                    "id6": "1vjfcg",
                    "setid": "a1128-usecase",
                    "action": "review",
                    "status": "reviewed",
                    "attempts": [
                        {
                            "number": 1,
                            "started_at": "2026-11-29T05:26:13+00:00",
                            "ended_at": "2026-11-29T05:36:13+00:00",
                            "cost": 11.96,
                            "tokens": {
                                "input": 262,
                                "output": 42600,
                                "cache": 13200000,
                                "total": 13242862,
                            },
                        }
                    ],
                },
                {
                    "position": 2,
                    "id6": "6i97se",
                    "setid": "a1128-perf",
                    "action": "review",
                    "status": "reviewed",
                    "attempts": [
                        {
                            "number": 1,
                            "started_at": "2026-11-29T10:30:00+00:00",
                            "ended_at": "2026-11-29T10:42:55+00:00",
                            "cost": None,
                            # Legacy pre-fix agy attempt where stored total excluded cache
                            "tokens": {
                                "input": 348977,
                                "output": 74300,
                                "cache": 9771133,
                                "total": 423277,
                            },
                        }
                    ],
                },
            ],
        }
        out = render_stream.render_run_summary_table(
            state,
            pal=render_stream.Palette(False),
            driver_label="antigravity",
            use_unicode=True,
        )
        rows = {
            line.split("│")[3].strip(): [c.strip() for c in line.split("│")]
            for line in out.splitlines()
            if "│" in line and len(line.split("│")) >= 13
        }
        # OpenCode row keeps its recorded spend and cache-inclusive total
        oc_row = rows["1vjfcg"]
        self.assertEqual(oc_row[9], "$11.96")
        self.assertEqual(oc_row[10], "13.2m")
        # Antigravity row renders '-' for unrecorded cost (not '$0.00') and includes cache in Tok tot
        agy_row = rows["6i97se"]
        self.assertEqual(agy_row[9], "-")
        self.assertEqual(agy_row[10], "10.2m")
        self.assertEqual(agy_row[13], "9.8m")
        # Total row agrees with sum of item totals (13.24m + 10.19m = 23.4m)
        total_line = next(
            line for line in out.splitlines() if "Total (2/2 items run)" in line
        )
        self.assertIn("$11.96", total_line)
        self.assertIn("23.4m", total_line)

    def test_multi_run_summary_and_json(self):
        term = Term(color=False)
        step1 = run_viewer.StepSummary(
            position=1,
            id6="a1",
            setid="s1",
            action="execute",
            status="executed",
            configured_file="",
            stem="s1-a1",
            cost=10.00,
            tokens={"total": 100000},
            verification_status="verified",
        )
        step2 = run_viewer.StepSummary(
            position=2,
            id6="a2",
            setid="s1",
            action="execute",
            status="failed",
            configured_file="",
            stem="s1-a2",
            cost=5.00,
            tokens={"total": 50000},
            verification_status="failed",
        )
        run1 = run_viewer.RunSummary(
            run_id="run-1",
            run_dir=Path("."),
            created_at="2026-08-29T00:00:00+00:00",
            setids=["s1"],
            steps=[step1, step2],
            counts={"executed": 1, "failed": 1},
            total_cost=15.00,
            total_tokens={"total": 150000},
        )
        run2 = run_viewer.RunSummary(
            run_id="run-2",
            run_dir=Path("."),
            created_at="2026-08-29T01:00:00+00:00",
            setids=["s2"],
            steps=[],
            counts={"executed": 2},
            total_cost=20.00,
            total_tokens={"total": 200000},
        )
        multi = run_viewer.format_multi_run_summary([run1, run2], term)
        self.assertIn("Summary across 2 runs", multi)
        self.assertIn("Total Cost:   $15.00", multi)
        self.assertIn("Total Tokens: 150.00K", multi)
        self.assertIn("Breakdown by Status:", multi)
        self.assertIn("executed", multi)
        self.assertIn("failed", multi)

        # multi run cli json summary
        ns = argparse.Namespace(
            dir=str(self.root),
            target=[],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            last=2,
            since=None,
            detail=False,
            short=False,
            summary_only=True,
            latest_only=False,
            issues=False,
            json=True,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns), 0)
        parsed = json.loads(buf.getvalue())
        self.assertIn("summary", parsed)
        self.assertEqual(parsed["summary"]["runs_count"], 2)
        self.assertIn("by_status", parsed["summary"])

    def test_runtime_and_pid_inspection(self):
        self.assertEqual(run_viewer.format_duration(None), "0s")
        self.assertEqual(run_viewer.format_duration(-5), "0s")
        self.assertEqual(run_viewer.format_duration(5.4), "5.4s")
        self.assertEqual(run_viewer.format_duration(125), "2m 05s")
        self.assertEqual(run_viewer.format_duration(3665), "1h 01m 05s")

        with tempfile.TemporaryDirectory() as td:
            rd = Path(td) / "run-20260829T100000Z-99999"
            rd.mkdir()
            (rd / "driver.lock").write_text(
                "pid=99999 started=2026-08-29T10:00:00+00:00"
            )
            (rd / "state.json").write_text(
                json.dumps({"updated_at": "2026-08-29T10:05:30+00:00"})
            )

            dt = datetime(2026, 8, 29, 10, 0, 0, tzinfo=timezone.utc)
            pid, pid_state, is_live, runtime_secs, runtime_str = (
                run_viewer.inspect_run_pid_and_runtime(
                    rd, "2026-08-29T10:00:00Z", "2026-08-29T10:05:30Z", dt
                )
            )
            self.assertEqual(pid, 99999)
            self.assertEqual(runtime_secs, 330.0)
            self.assertEqual(runtime_str, "5m 30s")

        term = Term(color=False)
        run = run_viewer.RunSummary(
            run_id="run-20260829T100000Z-12345",
            run_dir=Path("."),
            created_at="2026-08-29T10:00:00+00:00",
            setids=["myset"],
            steps=[],
            counts={"executed": 2},
            total_cost=5.50,
            total_tokens={
                "total": 50000,
                "input": 40000,
                "output": 10000,
                "cache": 30000,
            },
            pid=12345,
            pid_state="exited",
            is_live=False,
            runtime_seconds=125.0,
            runtime_str="2m 05s",
        )
        out = run_viewer.format_run_human(run, term)
        lines = out.splitlines()
        self.assertIn("run-20260829T100000Z-12345", lines[0])
        self.assertNotIn("2026-08-29", lines[0])
        self.assertEqual("  pid: 12345 [exited]", lines[1])
        self.assertIn("start: 2026-08-29 10:00:00", lines[2])
        self.assertIn("end: 2026-08-29 10:02:05", lines[2])
        self.assertIn("duration: 2m 05s", lines[2])

        # Live run: end is reported as 'live'
        run_live = run_viewer.RunSummary(
            run_id="run-20260829T100000Z-12345",
            run_dir=Path("."),
            created_at="2026-08-29T10:00:00+00:00",
            pid=12345,
            pid_state="live",
            is_live=True,
            runtime_seconds=45.0,
            runtime_str="45s",
        )
        out_live = run_viewer.format_run_human(run_live, term)
        lines_live = out_live.splitlines()
        self.assertEqual("  pid: 12345 [live]", lines_live[1])
        self.assertEqual(
            "  start: 2026-08-29 10:00:00, end: live, duration: 45s",
            lines_live[2],
        )

        # Run without pid: timing line is lines[1]
        run_nopid = run_viewer.RunSummary(
            run_id="run-20260829T100000Z-12345",
            run_dir=Path("."),
            created_at="2026-08-29T10:00:00+00:00",
            updated_at="2026-08-29T10:05:00+00:00",
            runtime_seconds=300.0,
            runtime_str="5m 00s",
        )
        out_nopid = run_viewer.format_run_human(run_nopid, term)
        lines_nopid = out_nopid.splitlines()
        self.assertEqual(
            "  start: 2026-08-29 10:00:00, end: 2026-08-29 10:05:00, duration: 5m 00s",
            lines_nopid[1],
        )

    def test_audit_step_artifact_and_verdicts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pending_dir = root / ".aw" / "records" / "plans" / "pending"
            executed_dir = root / ".aw" / "records" / "plans" / "executed"
            pending_dir.mkdir(parents=True)
            executed_dir.mkdir(parents=True)

            p1 = pending_dir / "20260829-test-01-item01.ipd.md"
            p1.write_text(
                RecordBuilder().plan(id6="item01", status="approved", text_only=True)
            )
            p2 = executed_dir / "20260829-test-02-item02.ipd.md"
            p2.write_text(
                RecordBuilder().plan(id6="item02", status="executed", text_only=True)
            )

            st1 = run_viewer.StepSummary(
                position=1,
                id6="item01",
                setid="test",
                action="execute",
                status="executed",
                configured_file="",
                stem="20260829-test-01-item01",
            )
            st2 = run_viewer.StepSummary(
                position=2,
                id6="item02",
                setid="test",
                action="execute",
                status="executed",
                configured_file="",
                stem="20260829-test-02-item02",
            )
            st3 = run_viewer.StepSummary(
                position=3,
                id6="item03",
                setid="test",
                action="execute",
                status="queued",
                configured_file="",
                stem="20260829-test-03-item03",
            )

            a1 = run_viewer.audit_step_artifact(st1, repo_root=root)
            self.assertTrue(a1.location_mismatch)
            self.assertTrue(a1.status_mismatch)
            self.assertFalse(a1.missing_entirely)
            self.assertEqual(a1.actual_dir, "pending")
            self.assertEqual(a1.expected_dir, "executed")

            a2 = run_viewer.audit_step_artifact(st2, repo_root=root)
            self.assertFalse(a2.location_mismatch)
            self.assertFalse(a2.status_mismatch)
            self.assertFalse(a2.missing_entirely)

            a3 = run_viewer.audit_step_artifact(st3, repo_root=root)
            self.assertTrue(a3.missing_entirely)

            term = Term(color=False)
            sum_txt = run_viewer.format_artifact_audit_summary([a1, a2, a3], term)
            self.assertIn("Artifact & Status Differences", sum_txt)
            self.assertIn("Expected", sum_txt)
            self.assertIn("Actual", sum_txt)

            tbl = run_viewer.render_steps_table([st1, st2, st3], term, repo_root=root)
            self.assertIn("Issue", tbl)
            self.assertIn("YES", tbl)
            self.assertIn("no", tbl)

            st1_live = run_viewer.StepSummary(
                position=1,
                id6="item01",
                setid="test",
                action="execute",
                status="executed",
                configured_file="",
                stem="20260829-test-01-item01",
                is_live=True,
            )
            a1_live = run_viewer.audit_step_artifact(st1_live, repo_root=root)
            self.assertTrue(a1_live.is_live)
            sum_live_txt = run_viewer.format_artifact_audit_summary([a1_live], term)
            self.assertIn("[in flight]", sum_live_txt)
            tbl_live = run_viewer.render_steps_table([st1_live], term, repo_root=root)
            self.assertIn("YES (in flight)", tbl_live)

    def test_interrupted_discrepancy_and_sibling_statuses(self):
        # Case A: run interrupted + plan approved in pending -> no discrepancy
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            step, audit = self._interrupted_fixture(root, "approved", "pending")
            self.assertFalse(audit.missing_entirely)
            self.assertFalse(audit.location_mismatch)
            self.assertFalse(audit.status_mismatch)
            self.assertFalse(audit.has_discrepancy)
            self.assertEqual(run_viewer.step_issue_reasons(audit, step), [])
            self.assertFalse(run_viewer.step_has_issue(audit, step))

            term = Term(color=False)
            tbl = run_viewer.render_steps_table([step], term, repo_root=root)
            self.assertIn("Issue", tbl)
            self.assertNotIn("YES", tbl)

        # Case A breadth: tolerates in-flight statuses
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = root / ".aw" / "records" / "plans" / "pending"
            d.mkdir(parents=True, exist_ok=True)
            for fstatus in (
                "approved",
                "to-review",
                "draft",
                "reviewed",
                "queued",
                "running",
            ):
                is_plan_status = fstatus in (
                    "approved",
                    "to-review",
                    "draft",
                    "reviewed",
                )
                (d / "20260908-intr-02-intr02-a-slug.ipd.md").write_text(
                    str(
                        RecordBuilder().plan(
                            title="a slug",
                            id6="intr02",
                            set="intr",
                            order=2,
                            when="2026-09-08",
                            status=fstatus if is_plan_status else "draft",
                            raw_fields=None if is_plan_status else {"Status": fstatus},
                            text_only=True,
                        )
                    )
                )
                step = run_viewer.StepSummary(
                    position=1,
                    id6="intr02",
                    setid="intr",
                    action="execute",
                    status="interrupted",
                    configured_file="",
                    stem="20260908-intr-02-intr02-a-slug",
                )
                audit = run_viewer.audit_step_artifact(step, repo_root=root)
                self.assertFalse(audit.status_mismatch)
                self.assertFalse(audit.location_mismatch)

        # Case D: run interrupted + plan in executed -> flags both axes
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            step, audit = self._interrupted_fixture(root, "executed", "executed")
            self.assertFalse(audit.missing_entirely)
            self.assertTrue(audit.location_mismatch)
            self.assertTrue(audit.status_mismatch)
            self.assertTrue(audit.has_discrepancy)
            self.assertTrue(run_viewer.step_has_issue(audit, step))
            self.assertIn(
                "YES",
                run_viewer.render_steps_table(
                    [step], Term(color=False), repo_root=root
                ),
            )

        # Sibling terminal failure statuses also do not mismatch when plan is approved in pending
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for run_status in (
                "failed",
                "failed-safely",
                "partial",
                "not-attempted",
                "merge-conflict",
                "cancelled",
                "fail-gate",
                "fail-begin",
                "fail-lane",
                "fail-verify",
                "fail-depend",
                "fail-merge",
                "not-run",
                "abandoned?",
            ):
                _step, audit = self._interrupted_fixture(
                    root, "approved", "pending", run_status=run_status
                )
                self.assertFalse(audit.location_mismatch)
                self.assertFalse(audit.status_mismatch)
                self.assertFalse(audit.has_discrepancy)

        # But a failed/interrupted run whose plan is in executed/ reading executed flags both axes
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for run_status in ("fail-gate", "fail-merge", "failed", "interrupted"):
                step, audit = self._interrupted_fixture(
                    root, "executed", "executed", run_status=run_status
                )
                self.assertTrue(audit.location_mismatch)
                self.assertTrue(audit.status_mismatch)
                self.assertTrue(audit.has_discrepancy)
                self.assertTrue(run_viewer.step_has_issue(audit, step))

    def test_format_artifact_audit_summary_short_suppresses_refusals(self):
        term = Term(color=False)
        step = run_viewer.StepSummary(
            position=1,
            id6="item01",
            setid="test",
            action="execute",
            status="fail-gate",
            configured_file="",
            stem="20260829-test-01-item01",
            refusal={
                "code": "gate-refused",
                "reason": "a reason",
                "remedy": "a remedy",
            },
        )
        audit = run_viewer.StepArtifactAudit(
            id6="item01",
            stem="20260829-test-01-item01",
            run_status="fail-gate",
            missing_entirely=False,
            location_mismatch=False,
            status_mismatch=False,
        )
        # short=False includes the Refusals block
        full_out = run_viewer.format_artifact_audit_summary(
            [audit], term, steps=[step], short=False
        )
        self.assertIn("Refusals (what the run declined, and what to do):", full_out)
        self.assertIn("[gate-refused]: a reason", full_out)

        # short=True suppresses the Refusals block
        short_out = run_viewer.format_artifact_audit_summary(
            [audit], term, steps=[step], short=True
        )
        self.assertNotIn("Refusals", short_out)
        self.assertNotIn("gate-refused", short_out)

    def test_build_run_summary_undispatched_queued_gets_run_starting_head(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run_dir = root / ".aw" / "records" / "runs" / "run-20260927T000000Z-123456"
            run_dir.mkdir(parents=True)
            state = {
                "run_id": "run-20260927T000000Z-123456",
                "queue": [
                    {
                        "position": 1,
                        "id6": "step01",
                        "setid": "test",
                        "status": "executed",
                        "attempts": [
                            {
                                "starting_head": "aaaa111122223333444455556666777788889999",
                                "ending_head": "bbbb111122223333444455556666777788889999",
                            }
                        ],
                    },
                    {
                        "position": 2,
                        "id6": "step02",
                        "setid": "test",
                        "status": "queued",
                        "attempts": [],
                    },
                ],
            }
            (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
            summary = run_viewer.load_run_summary(run_dir, repo_root=root)
            self.assertIsNotNone(summary)
            self.assertEqual(len(summary.steps), 2)
            self.assertEqual(
                summary.steps[0].ending_head, "bbbb111122223333444455556666777788889999"
            )
            self.assertEqual(
                summary.steps[1].ending_head, "aaaa111122223333444455556666777788889999"
            )

    def test_run_viewer_cli_issues_flag(self):
        # 1. Populated issues case
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pending_dir = root / ".aw" / "records" / "plans" / "pending"
            pending_dir.mkdir(parents=True)
            p1 = pending_dir / "20260829-test-01-item01.ipd.md"
            p1.write_text(
                RecordBuilder().plan(id6="item01", status="approved", text_only=True)
            )

            run_dir = root / ".aw" / "records" / "runs" / "run-20260829T000000Z-111111"
            run_dir.mkdir(parents=True)
            state = {
                "run_id": "run-20260829T000000Z-111111",
                "queue": [
                    {
                        "position": 1,
                        "id6": "item01",
                        "setid": "test",
                        "action": "execute",
                        "status": "executed",
                        "configured_file": "",
                        "stem": "20260829-test-01-item01",
                    }
                ],
            }
            (run_dir / "state.json").write_text(json.dumps(state))

            ns = argparse.Namespace(
                dir=str(root),
                target=[],
                set=None,
                ipd=None,
                status=None,
                failed=False,
                active=False,
                latest=False,
                last=1,
                since=None,
                detail=False,
                short=False,
                summary_only=False,
                latest_only=False,
                issues=True,
                json=False,
                agent=False,
                no_color=True,
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(run_viewer.run_viewer_cli(ns), 0)
            out = buf.getvalue()
            self.assertIn("Artifact & Status Differences", out)
            self.assertIn("item01", out)
            self.assertIn("test", out)
            self.assertIn("20260829", out)

        # 2. Empty state (clean repo)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            executed_dir = root / ".aw" / "records" / "plans" / "executed"
            executed_dir.mkdir(parents=True)
            (executed_dir / "20260829-test-01-item01.ipd.md").write_text(
                RecordBuilder().plan(id6="item01", status="executed", text_only=True),
                encoding="utf-8",
            )

            run_dir = root / ".aw" / "records" / "runs" / "run-20260829T000000Z-111111"
            run_dir.mkdir(parents=True)
            state = {
                "run_id": "run-20260829T000000Z-111111",
                "queue": [
                    {
                        "position": 1,
                        "id6": "item01",
                        "setid": "test",
                        "action": "execute",
                        "status": "executed",
                        "configured_file": ".aw/records/plans/executed/20260829-test-01-item01.ipd.md",
                        "stem": "20260829-test-01-item01",
                    }
                ],
            }
            (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

            ns_clean = argparse.Namespace(
                dir=str(root),
                target=[],
                set=None,
                ipd=None,
                status=None,
                failed=False,
                active=False,
                latest=False,
                last=1,
                since=None,
                detail=False,
                short=False,
                summary_only=False,
                latest_only=False,
                issues=True,
                json=False,
                agent=False,
                no_color=True,
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(run_viewer.run_viewer_cli(ns_clean), 0)
            self.assertEqual(
                buf.getvalue().strip(), "no artifact or status discrepancies found"
            )

        # 3. Conflict with summary_only
        ns_conf = argparse.Namespace(
            dir=str(self.root),
            target=[],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            last=1,
            since=None,
            detail=False,
            short=False,
            summary_only=True,
            latest_only=False,
            issues=True,
            json=False,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns_conf), 2)
        self.assertIn("cannot be used with --summary-only", buf.getvalue())


class UnresolvableTargetRefusalTests(TestCase):
    def test_unresolvable_target_refusal(self):
        with tempfile.TemporaryDirectory() as td:
            root = _build_viewer_fixture(Path(td))

            # Near-miss leaf spelling
            out, err, code = _run_viewer(root, ["verify", _FIXTURE_RUN])
            self.assertEqual(code, 2, out + err)
            self.assertIn("verify", err)
            self.assertIn("verify-ledger", err)
            self.assertNotIn(_FIXTURE_RUN, out)

            # Wholly unknown token
            out, err, code = _run_viewer(root, ["totalgibberish"])
            self.assertEqual(code, 2, out + err)
            self.assertIn("totalgibberish", err)
            self.assertEqual(out, "")

            # Mixed resolvable and unresolvable
            out, err, code = _run_viewer(root, ["totalgibberish", _FIXTURE_RUN])
            self.assertEqual(code, 2, out + err)
            self.assertIn("totalgibberish", err)
            self.assertNotIn(_FIXTURE_RUN, out)

            # Escape hatch with unresolvable target
            out, err, code = _run_viewer(root, ["--", "no-such-target-xyz"])
            self.assertEqual(code, 2, out + err)
            self.assertIn("no-such-target-xyz", err)

            # Every unresolved token named
            out, err, code = _run_viewer(root, ["bogus-one", "bogus-two"])
            self.assertEqual(code, 2, out + err)
            self.assertIn("bogus-one", err)
            self.assertIn("bogus-two", err)

            # Agent renderer refusal
            out, err, code = _run_viewer(root, ["totalgibberish", "--agent"])
            self.assertEqual(code, 2, out + err)
            record = json.loads(out.strip())
            self.assertEqual(record["schema"], "aw.agent/v1")
            self.assertEqual(record["kind"], "error")
            self.assertEqual(record["exit"], code)
            self.assertEqual(record["unresolved_targets"], ["totalgibberish"])

            # JSON renderer refusal
            out, err, code = _run_viewer(root, ["totalgibberish", "--json"])
            self.assertEqual(code, 2, out + err)
            rec_json = json.loads(out)
            self.assertEqual(rec_json["kind"], "error")
            self.assertEqual(rec_json["exit"], code)
            self.assertEqual(rec_json["unresolved_targets"], ["totalgibberish"])

    def test_resolvable_targets_and_flags_exit_zero(self):
        with tempfile.TemporaryDirectory() as td:
            root = _build_viewer_fixture(Path(td))
            for argv in (
                [_FIXTURE_RUN],
                ["2367239"],
                [_FIXTURE_SETID],
                ["lanectn"],
                [str(root / ".aw" / "records" / "runs" / _FIXTURE_RUN)],
                [],
            ):
                with self.subTest(argv=argv):
                    out, err, code = _run_viewer(root, argv)
                    self.assertEqual(code, 0, out + err)

            for flag in (
                ["--last", "1"],
                ["--latest-only"],
                ["--issues"],
                ["--summary-only"],
                ["--short"],
                ["--detail"],
                ["--no-color"],
            ):
                with self.subTest(flag=flag):
                    out, err, code = _run_viewer(root, flag)
                    self.assertEqual(code, 0, out + err)

            # Empty repository is success
            with tempfile.TemporaryDirectory() as td_empty:
                out, err, code = _run_viewer(Path(td_empty), [])
                self.assertEqual(code, 0, out + err)

            # Filter excluding everything is success
            out, err, code = _run_viewer(root, ["--status", "no-such-status-xyz"])
            self.assertEqual(code, 0, out + err)

    def test_leaf_routing_and_legacy_refusals(self):
        with tempfile.TemporaryDirectory() as td:
            root = _build_viewer_fixture(Path(td))

            # Colliding leaf name with hatch routes to target
            out, err, code = _run_viewer(root, ["--", "status"])
            self.assertEqual(code, 0, out + err)
            self.assertIn("3333333", out)

            # Bare leaf name routes to leaf command
            out, err, code = _run_viewer(Path("."), ["status"])
            self.assertNotEqual(code, 0)
            self.assertIn("target", (out + err).lower())
            self.assertNotIn("no run matched target", out + err)

            # Existing argument validation refusal preserved
            out, err, code = _run_viewer(root, ["--short", "--summary-only"])
            self.assertEqual(code, 2, out + err)
            self.assertIn("cannot be used with", out + err)


class ResolverSetidNarrowingTests(TestCase):
    def test_resolver_setid_narrowing(self):
        with tempfile.TemporaryDirectory() as td:
            root = _build_viewer_fixture(Path(td))
            # JSON keys and values do not resolve
            for token in (
                "opencode",
                "driver",
                "run_id",
                "options",
                "main",
                "clean",
                "execute",
                "complete",
                "queue",
            ):
                with self.subTest(token=token):
                    self.assertEqual(run_viewer.resolve_target_runs([token], root), [])

            # Real setids and substrings resolve
            self.assertEqual(
                len(run_viewer.resolve_target_runs([_FIXTURE_SETID], root)), 2
            )
            self.assertEqual(len(run_viewer.resolve_target_runs(["lanectn"], root)), 1)
            self.assertEqual(len(run_viewer.resolve_target_runs(["status"], root)), 1)
            resolved = run_viewer.resolve_target_runs(["2367239"], root)
            self.assertEqual(len(resolved), 1)
            self.assertIn("2367239", resolved[0].name)

        # Empty queue with selectors resolves
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = root / ".aw" / "records" / "runs" / "run-20260905T000000Z-4444444"
            d.mkdir(parents=True)
            (d / "state.json").write_text(
                json.dumps({"run_id": d.name, "selectors": ["emptyset"], "queue": []}),
                encoding="utf-8",
            )
            self.assertEqual(len(run_viewer.resolve_target_runs(["emptyset"], root)), 1)

    def test_detailed_resolver_and_error_handling(self):
        with tempfile.TemporaryDirectory() as td:
            root = _build_viewer_fixture(Path(td))
            runs, unresolved = run_viewer.resolve_target_runs_detailed(
                [_FIXTURE_RUN], root
            )
            self.assertEqual(len(runs), 1)
            self.assertEqual(unresolved, [])

            runs, unresolved = run_viewer.resolve_target_runs_detailed(
                ["totalgibberish"], root
            )
            self.assertEqual(runs, [])
            self.assertEqual(unresolved, ["totalgibberish"])

            runs, unresolved = run_viewer.resolve_target_runs_detailed(
                ["totalgibberish", _FIXTURE_RUN], root
            )
            self.assertEqual(len(runs), 1)
            self.assertEqual(unresolved, ["totalgibberish"])

            runs, unresolved = run_viewer.resolve_target_runs_detailed([], root)
            self.assertEqual(len(runs), 4)
            self.assertEqual(unresolved, [])

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = root / ".aw" / "records" / "runs" / "run-20260905T000000Z-5555555"
            d.mkdir(parents=True)
            (d / "state.json").write_text("{not json at all", encoding="utf-8")
            self.assertEqual(run_viewer.resolve_target_runs(["anything"], root), [])


class RunsRepairHelpTests(TestCase):
    def test_runs_repair_cli_help_and_execution(self):
        # --help and -h
        for flag in ("--help", "-h"):
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(cli.main(["runs", "repair", flag]), 0)
            out = buf.getvalue()
            self.assertIn("usage: aw runs repair", out)
            self.assertIn("executed", out)
            self.assertIn("interrupted", out)

        # runs --help advertises repair
        buf = io.StringIO()
        with self.assertRaises(SystemExit):
            with redirect_stdout(buf):
                cli.main(["runs", "--help"])
        self.assertIn("repair", buf.getvalue())

        # repair without target errors with exit 2
        ns = argparse.Namespace(
            dir=".",
            target=["repair"],
            set=None,
            ipd=None,
            status=None,
            failed=False,
            active=False,
            latest=False,
            last=1,
            since=None,
            detail=False,
            short=False,
            summary_only=False,
            latest_only=False,
            issues=False,
            json=False,
            agent=False,
            no_color=True,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(run_viewer.run_viewer_cli(ns), 2)
        self.assertIn("needs a run id", buf.getvalue())

        # non-run dir exits 2
        with tempfile.TemporaryDirectory() as td:
            code, message = run_viewer.repair_run(Path(td), Path(td))
            self.assertEqual(code, 2)
            self.assertIn("not a run directory", message)

        # no-op when nothing running
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run_dir = root / ".aw" / "records" / "runs" / "run-20260829T000000Z-222222"
            run_dir.mkdir(parents=True)
            state = {
                "run_id": "run-20260829T000000Z-222222",
                "repo": str(root),
                "queue": [
                    {
                        "position": 1,
                        "id6": "item01",
                        "setid": "test",
                        "action": "execute",
                        "status": "complete",
                        "configured_file": "x.ipd.md",
                    }
                ],
            }
            (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
            code, message = run_viewer.repair_run(run_dir, root)
            self.assertEqual(code, 0)
            self.assertIn("nothing to repair", message)

        # refuses unresolvable target and works on resolvable target
        with tempfile.TemporaryDirectory() as td:
            root = _build_viewer_fixture(Path(td))
            out, err, code = _run_viewer(root, ["repair", "totalgibberish"])
            self.assertEqual(code, 2, out + err)
            self.assertIn("totalgibberish", out + err)

            out, err, code = _run_viewer(root, ["repair", _FIXTURE_RUN])
            self.assertEqual(code, 0, out + err)
            self.assertIn("nothing to repair", out)

    def test_step_elapsed_duration_and_rendering(self):
        # format_step_duration
        self.assertEqual(run_viewer.format_step_duration(None), "-")
        self.assertEqual(run_viewer.format_step_duration(-5.0), "-")
        self.assertEqual(run_viewer.format_step_duration(0), "00:00:00")
        self.assertEqual(run_viewer.format_step_duration(45), "00:00:45")
        self.assertEqual(run_viewer.format_step_duration(1167), "00:19:27")
        self.assertEqual(run_viewer.format_step_duration(10479), "02:54:39")
        self.assertEqual(run_viewer.format_step_duration(97676), "1d 03:07:56")

        # extract_step_elapsed
        sec, text = run_viewer.extract_step_elapsed({})
        self.assertIsNone(sec)
        self.assertIsNone(text)

        item = {
            "attempts": [
                {
                    "attempt": 1,
                    "started_at": "2026-09-05T21:10:20Z",
                    "ended_at": "2026-09-05T21:29:47Z",
                }
            ]
        }
        sec, text = run_viewer.extract_step_elapsed(item)
        self.assertEqual(sec, 1167.0)
        self.assertEqual(text, "00:19:27")

        item_multi = {
            "attempts": [
                {
                    "attempt": 1,
                    "started_at": "2026-09-05T20:00:00+00:00",
                    "interrupted_at": "2026-09-05T20:10:00+00:00",
                },
                {
                    "attempt": 2,
                    "started_at": "2026-09-05T20:15:00+00:00",
                    "ended_at": "2026-09-05T20:25:30+00:00",
                },
            ]
        }
        sec_m, text_m = run_viewer.extract_step_elapsed(item_multi)
        self.assertEqual(sec_m, 1230.0)
        self.assertEqual(text_m, "00:20:30")

        now_mock = datetime(2026, 9, 5, 21, 30, 0, tzinfo=timezone.utc)
        item_live = {"attempts": [{"attempt": 1, "started_at": "2026-09-05T21:15:41Z"}]}
        sec_live, text_live = run_viewer.extract_step_elapsed(
            item_live, is_live=True, now=now_mock
        )
        self.assertEqual(sec_live, 859.0)
        self.assertEqual(text_live, "00:14:19")

        # render steps table and details
        term = Term(color=False)
        st1 = run_viewer.StepSummary(
            position=1,
            id6="step01",
            setid="test",
            action="execute",
            status="executed",
            configured_file="",
            stem="20260905-test-01-step01",
            attempts_count=1,
            elapsed_seconds=1167.0,
            elapsed_str="00:19:27",
        )
        st2 = run_viewer.StepSummary(
            position=2,
            id6="step02",
            setid="test",
            action="execute",
            status="queued",
            configured_file="",
            stem="20260905-test-02-step02",
            attempts_count=0,
            elapsed_seconds=None,
            elapsed_str=None,
        )
        with tempfile.TemporaryDirectory() as td:
            td_root = Path(td)
            tbl = run_viewer.render_steps_table([st1, st2], term, repo_root=td_root)
            self.assertIn("Elapsed", tbl)
            self.assertIn("00:19:27", tbl)
            tbl_short = run_viewer.render_steps_table(
                [st1, st2], term, short=True, repo_root=td_root
            )
            self.assertNotIn("Elapsed", tbl_short)

        details = run_viewer.render_step_details([st1], term)
        self.assertTrue(any("elapsed: 00:19:27" in d for d in details))


class AnalyticsIsolationTests(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        # Canonical root: discover_run_dirs returns runs under the symlink-resolved records root.
        self.root = Path(self.temp_dir.name).resolve()
        self.runs_dir = self.root / ".aw" / "records" / "runs"
        self.runs_dir.mkdir(parents=True)
        self.run_1 = self.runs_dir / "run-20260901T000000Z-1"
        self.run_1.mkdir()
        (self.run_1 / "state.json").write_text(
            json.dumps({"run_id": self.run_1.name, "setid": "realset1"}),
            encoding="utf-8",
        )
        self.run_2 = self.runs_dir / "run-20260902T000000Z-2"
        self.run_2.mkdir()
        (self.run_2 / "state.json").write_text(
            json.dumps({"run_id": self.run_2.name, "setid": "realset2"}),
            encoding="utf-8",
        )

        self.analytics_dir = self.runs_dir / "analytics"
        self.snap_run = self.analytics_dir / "snapshots" / "run-20260903T000000Z-9"
        self.snap_run.mkdir(parents=True)
        (self.snap_run / "state.json").write_text(
            json.dumps({"run_id": self.snap_run.name, "setid": "analyticsset"}),
            encoding="utf-8",
        )
        (self.snap_run / "events.jsonl").write_text("{}", encoding="utf-8")
        (self.snap_run / "execution-report.md").write_text("# Report", encoding="utf-8")

        self.legacy_aw = self.root / ".aw" / "runs" / "run-20260904T000000Z-3"
        self.legacy_aw.mkdir(parents=True)
        (self.legacy_aw / "state.json").write_text(
            json.dumps({"run_id": self.legacy_aw.name}), encoding="utf-8"
        )

        self.legacy_agents = self.root / ".agents" / "runs" / "run-20260905T000000Z-4"
        self.legacy_agents.mkdir(parents=True)
        (self.legacy_agents / "state.json").write_text(
            json.dumps({"run_id": self.legacy_agents.name}), encoding="utf-8"
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_discover_run_dirs_excludes_analytics_and_preserves_order(self):
        found = run_viewer.discover_run_dirs(self.root)
        found_names = [p.name for p in found]
        self.assertIn("run-20260901T000000Z-1", found_names)
        self.assertIn("run-20260902T000000Z-2", found_names)
        self.assertIn("run-20260904T000000Z-3", found_names)
        self.assertIn("run-20260905T000000Z-4", found_names)
        self.assertNotIn("run-20260903T000000Z-9", found_names)
        self.assertNotIn("analytics", found_names)
        self.assertEqual(
            found, [self.run_1, self.run_2, self.legacy_aw, self.legacy_agents]
        )

    def test_analytics_isolation_and_rejections(self):
        # directory target
        resolved = run_viewer.resolve_target_runs([str(self.snap_run)], self.root)
        self.assertEqual(resolved, [])
        resolved_dirs, unresolved = run_viewer.resolve_target_runs_detailed(
            [str(self.snap_run)], self.root
        )
        self.assertEqual(resolved_dirs, [])
        self.assertEqual(unresolved, [str(self.snap_run)])

        # file targets
        for fname in ("state.json", "events.jsonl", "execution-report.md"):
            file_target = self.snap_run / fname
            self.assertEqual(
                run_viewer.resolve_target_runs([str(file_target)], self.root), []
            )

        # format unresolvable target message
        msg = run_viewer.format_unresolvable_target_message(
            [str(self.snap_run)], repo_root=self.root
        )
        self.assertIn("error: no run matched target", msg)
        self.assertIn("reserved analytics tree", msg)

        # resolve_ledger_path rejects analytics
        from agent_workflows.run_cli import resolve_ledger_path

        snap_ledger = self.snap_run / "ledger.jsonl"
        snap_ledger.write_text("{}", encoding="utf-8")
        self.assertIsNone(resolve_ledger_path(str(snap_ledger), self.root))


class SharedLifecycleRenderingTests(TestCase):
    @staticmethod
    def _step(status, *, action="execute", disposition=None, verification=None):
        return run_viewer.StepSummary(
            position=1,
            id6="zzz999",
            setid="demo",
            action=action,
            status=status,
            configured_file=".aw/records/plans/pending/x.ipd.md",
            stem="demo-zzz999",
            disposition=disposition,
            verification_status=verification,
        )

    @staticmethod
    def _term(color=True):
        return Term(color=color, unicode=True, depth="256" if color else None)

    def test_section_7_2_statuses_and_badges_render_proper_lifecycle(self):
        cases = (
            ("executed", "\u2713", "1;38;5;46"),
            ("verified", "\u2713", "1;38;5;46"),
            ("ran", "\u21a9\ufe0e", "1;38;5;220"),
            ("unknown_outcome", "\u2718", "1;38;5;196"),
            ("fail-verify", "\u2718", "1;38;5;196"),
            ("interrupted", "\u21af", "1;38;5;220"),
            ("fail-gate", "\u26a0\ufe0e", "1;38;5;208"),
            ("failed", "\u2718", "1;38;5;196"),
            ("queued", "\u21ea", "1;38;5;45"),
            ("needs_input", "\u2026", "1;38;5;214"),
            ("not-run", "\u2205", "38;5;244"),
        )
        term = self._term()
        for status, glyph, sgr in cases:
            with self.subTest(status=status):
                line = run_viewer.format_step_line(self._step(status), term)
                glyph_sgr = sgr.removeprefix("1;")
                self.assertIn(f"\033[{glyph_sgr}m{glyph}\033[0m", line)
                self.assertIn(f"\033[{sgr}m{status}\033[0m", line)

        # ran and unknown_outcome are never styled as success (green 46)
        for st in ("ran", "unknown_outcome"):
            line = run_viewer.format_step_line(self._step(st), term)
            self.assertNotIn("38;5;46", line)

        # review and verification badges
        review_line = run_viewer.format_step_line(
            self._step("executed", action="review"), term
        )
        self.assertIn("\033[1;38;5;220m[review]\033[0m", review_line)

        ok_badge = run_viewer.format_step_line(
            self._step("executed", verification="verified"), term
        )
        self.assertIn("\033[1;38;5;46m[verified]\033[0m", ok_badge)
        bad_badge = run_viewer.format_step_line(
            self._step("failed", verification="failed"), term
        )
        self.assertIn("\033[1;38;5;196m[verify-failed]\033[0m", bad_badge)

        # disposition sharing shared vocabulary
        disp_line = run_viewer.format_step_line(
            self._step("fail-verify", disposition="fail-depend"), term
        )
        self.assertIn("\033[1;38;5;208mfail-depend\033[0m", disp_line)

        # color off has no ANSI
        term_no_color = self._term(color=False)
        for st in ("executed", "ran", "fail-gate", "unknown_outcome"):
            line = run_viewer.format_step_line(self._step(st), term_no_color)
            self.assertNotIn("\033", line)
            self.assertIn(st, line)

        # variation selector survives rendering
        for st, gr in (("fail-gate", "\u26a0\ufe0e"), ("ran", "\u21a9\ufe0e")):
            line = run_viewer.format_step_line(self._step(st), term)
            self.assertIn(gr, line)
            self.assertNotIn("\u26a0\ufe0f", line)
            self.assertNotIn("\u21a9\ufe0f", line)

        # machine modes emit no ANSI
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _build_viewer_fixture(root)
            for flag in ("--agent", "--json"):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    cli.main(["runs", "--dir", str(root), flag])
                self.assertNotIn("\033", buf.getvalue())

    def test_running_actions_and_step_line_formatting(self):
        term = self._term()
        # action-aware activity
        rev = run_viewer.format_step_line(self._step("running", action="review"), term)
        self.assertIn("\033[38;5;220m\u25ce\033[0m", rev)
        exe = run_viewer.format_step_line(self._step("running", action="execute"), term)
        self.assertIn("\033[38;5;220m\u25b6\033[0m", exe)

        # unmapped action falls back to active
        plan_line = run_viewer.format_step_line(
            self._step("running", action="plan"), term
        )
        self.assertIn("\033[38;5;220m\u25cf\033[0m", plan_line)

        # artifact type word carries no escape
        line_type = run_viewer.format_step_line(self._step("executed"), term)
        self.assertIn("plan", line_type)
        self.assertNotIn("\033[1;38;5;33mplan", line_type)

        # cost badge stays generic
        step_cost = self._step("executed")
        step_cost.cost = 1.25
        line_cost = run_viewer.format_step_line(step_cost, term)
        self.assertIn("\033[38;5;220m[$1.25]\033[0m", line_cost)

        # glyph pads by visible width
        from agent_workflows.term import visible_width

        term_plain = self._term(color=False)
        widths = set()
        for status in ("blocked", "ran", "executed", "queued", "needs_input"):
            line = run_viewer.format_step_line(self._step(status), term_plain)
            widths.add(visible_width(line[: line.index("plan")]))
        self.assertEqual(len(widths), 1)

        # audit and analytics tables share vocabulary
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rd = root / ".aw" / "records" / "runs" / "run-20260920T120000Z-4242"
            rd.mkdir(parents=True)
            queue = [
                {
                    "position": 1,
                    "id6": "aaa111",
                    "setid": "demo",
                    "action": "execute",
                    "status": "ran",
                },
                {
                    "position": 2,
                    "id6": "bbb222",
                    "setid": "demo",
                    "action": "execute",
                    "status": "unknown_outcome",
                },
            ]
            (rd / "state.json").write_text(
                json.dumps(
                    {
                        "run_id": rd.name,
                        "created_at": "2026-09-20T12:00:00+00:00",
                        "updated_at": "2026-09-20T12:30:00+00:00",
                        "driver": {"path": "agent_workflows/oc_runipd.py"},
                        "queue": queue,
                    }
                ),
                encoding="utf-8",
            )
            summary = run_viewer.load_run_summary(rd, root)
            self.assertIsNotNone(summary)
            out = run_viewer.format_run_human(
                summary, self._term(), short=True, repo_root=root
            )
            self.assertIn("\033[1;38;5;220mran\033[0m", out)
            self.assertIn("\033[1;38;5;196munknown_outcome\033[0m", out)


# ==================================================================================================
# runrecon-02 (`45gaj-raq34`) E-04: read surface reports projected status without mutating
# ==================================================================================================


def _abandoned_run_fixture(
    root: Path, *, outcome: Any = None, action: str = "execute"
) -> Path:
    run_id = "run-20260902T013603Z-1758564"
    d = root / ".aw" / "records" / "runs" / run_id
    (d / "outcomes").mkdir(parents=True, exist_ok=True)
    if outcome is not None:
        (d / "outcomes" / "02-62haf-ser76.json").write_text(
            json.dumps(outcome), encoding="utf-8"
        )
    (d / "state.json").write_text(
        json.dumps(
            {
                "run_id": run_id,
                "repo": str(root),
                "created_at": "2026-09-02T01:36:03+00:00",
                "updated_at": "2026-09-02T01:36:03+00:00",
                "queue": [
                    {
                        "position": 2,
                        "id6": "62haf-ser76",
                        "setid": "13bit-nig43",
                        "action": action,
                        "status": "running",
                        "configured_file": ".aw/records/plans/pending/20260902-13bit-nig43-02-62haf-ser76-x.ipd.md",
                        "last_outcome": None,
                        "attempts": [{"number": 1, "log": None}],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return d


def _only_step(run_dir: Path, root: Path) -> run_viewer.StepSummary:
    summary = run_viewer.load_run_summary(run_dir, root)
    assert summary is not None
    return summary.steps[0]


_RECORDED = {
    "disposition": "substantially-complete",
    "summary": "aw ipd lint --phase pre-transition reports conforming",
    "commits": ["209227d54f1fd7e34115ee9a198c74513a99567d"],
    "pushed": False,
}


class ProjectedStatusReadsTheRecordedOutcomeTests(TestCase):
    def test_projected_status_from_outcome_read_only(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = _abandoned_run_fixture(root, outcome=_RECORDED)
            summary = run_viewer.load_run_summary(d, root)
            assert summary is not None
            step = summary.steps[0]
            self.assertEqual(step.status, "fail-gate?")
            self.assertEqual(step.persisted_status, "running")
            self.assertTrue(step.is_projected)
            self.assertTrue(step.status.endswith(run_viewer.PROJECTION_SUFFIX))
            self.assertEqual(summary.counts, {"fail-gate?": 1})

            # Read path writes nothing
            state_file = d / "state.json"
            before_bytes = state_file.read_bytes()
            before_mtime = state_file.stat().st_mtime_ns
            run_viewer.load_run_summary(d, root)
            self.assertEqual(state_file.read_bytes(), before_bytes)
            self.assertEqual(state_file.stat().st_mtime_ns, before_mtime)

        # Step with no recorded outcome reads abandoned
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = _abandoned_run_fixture(root, outcome=None)
            self.assertEqual(_only_step(d, root).status, run_viewer.ABANDONED)

        # Self-claimed executed is downgraded to fail-gate?
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = _abandoned_run_fixture(root, outcome={"disposition": "executed"})
            self.assertEqual(_only_step(d, root).status, "fail-gate?")

    def test_projected_status_action_gates(self):
        for action in ("review", "orchestrate"):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                d = _abandoned_run_fixture(root, outcome=_RECORDED, action=action)
                self.assertEqual(_only_step(d, root).status, run_viewer.ABANDONED)

    def test_dead_run_queued_and_running_steps_projected_and_flagged_as_issues(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pending = root / ".aw" / "records" / "plans" / "pending"
            pending.mkdir(parents=True)
            (pending / "20260902-13bit-nig43-01-item01-a.ipd.md").write_text(
                RecordBuilder().plan(id6="item01", status="approved", text_only=True)
            )
            (pending / "20260902-13bit-nig43-02-item02-b.ipd.md").write_text(
                RecordBuilder().plan(id6="item02", status="approved", text_only=True)
            )

            run_dir = root / ".aw" / "records" / "runs" / "run-20260902T010000Z-100000"
            run_dir.mkdir(parents=True)
            state = {
                "run_id": "run-20260902T010000Z-100000",
                "queue": [
                    {
                        "position": 1,
                        "id6": "item01",
                        "setid": "13bit-nig43",
                        "action": "execute",
                        "status": "running",
                        "configured_file": ".aw/records/plans/pending/20260902-13bit-nig43-01-item01-a.ipd.md",
                    },
                    {
                        "position": 2,
                        "id6": "item02",
                        "setid": "13bit-nig43",
                        "action": "execute",
                        "status": "queued",
                        "configured_file": ".aw/records/plans/pending/20260902-13bit-nig43-02-item02-b.ipd.md",
                    },
                ],
            }
            (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

            summary = run_viewer.load_run_summary(run_dir, root)
            self.assertIsNotNone(summary)
            self.assertEqual(summary.counts, {"abandoned?": 1, "queued?": 1})

            # Check item01 (running -> abandoned?)
            s1 = summary.steps[0]
            self.assertEqual(s1.status, "abandoned?")
            self.assertEqual(s1.persisted_status, "running")
            self.assertTrue(s1.is_projected)
            a1 = run_viewer.audit_step_artifact(s1, root)
            self.assertTrue(run_viewer.step_has_issue(a1, s1))
            self.assertIn(
                "run abandoned (driver died mid-turn)",
                run_viewer.step_issue_reasons(a1, s1),
            )

            # Check item02 (queued -> queued?)
            s2 = summary.steps[1]
            self.assertEqual(s2.status, "queued?")
            self.assertEqual(s2.persisted_status, "queued")
            self.assertTrue(s2.is_projected)
            a2 = run_viewer.audit_step_artifact(s2, root)
            self.assertTrue(run_viewer.step_has_issue(a2, s2))
            self.assertIn(
                "unreached in run (runner not live)",
                run_viewer.step_issue_reasons(a2, s2),
            )

            # Verify table renders YES in Issue column for both
            term = Term(color=False)
            tbl = run_viewer.render_steps_table(
                summary.steps, term, short=True, repo_root=root
            )
            plain = strip_ansi(tbl)
            for line in plain.splitlines():
                if "item01" in line:
                    self.assertIn("abandoned?", line)
                    self.assertTrue(line.endswith("YES"))
                elif "item02" in line:
                    self.assertIn("queued?", line)
                    self.assertTrue(line.endswith("YES"))

            # Verify detail lines
            details = run_viewer.render_step_details(summary.steps, term)
            det_str = "\n".join(details)
            self.assertIn("! abandoned: driver exited mid-turn", det_str)
            self.assertIn("! unreached: runner exited before item started", det_str)

    def test_live_run_queued_and_running_steps_not_projected_and_no_issues(self):
        from agent_workflows import platform_lock

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pending = root / ".aw" / "records" / "plans" / "pending"
            pending.mkdir(parents=True)
            (pending / "20260902-13bit-nig43-01-item01-a.ipd.md").write_text(
                RecordBuilder().plan(id6="item01", status="approved", text_only=True)
            )
            (pending / "20260902-13bit-nig43-02-item02-b.ipd.md").write_text(
                RecordBuilder().plan(id6="item02", status="approved", text_only=True)
            )

            run_dir = root / ".aw" / "records" / "runs" / "run-20260902T010000Z-100000"
            run_dir.mkdir(parents=True)
            lock_file = run_dir / "driver.lock"
            with platform_lock.held(lock_file):
                state = {
                    "run_id": "run-20260902T010000Z-100000",
                    "queue": [
                        {
                            "position": 1,
                            "id6": "item01",
                            "setid": "13bit-nig43",
                            "action": "execute",
                            "status": "running",
                            "configured_file": ".aw/records/plans/pending/20260902-13bit-nig43-01-item01-a.ipd.md",
                        },
                        {
                            "position": 2,
                            "id6": "item02",
                            "setid": "13bit-nig43",
                            "action": "execute",
                            "status": "queued",
                            "configured_file": ".aw/records/plans/pending/20260902-13bit-nig43-02-item02-b.ipd.md",
                        },
                    ],
                }
                (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

                summary = run_viewer.load_run_summary(run_dir, root)
                self.assertIsNotNone(summary)
                self.assertTrue(summary.is_live)
                self.assertEqual(summary.counts, {"running": 1, "queued": 1})

                s1 = summary.steps[0]
                self.assertEqual(s1.status, "running")
                self.assertIsNone(s1.persisted_status)
                self.assertFalse(s1.is_projected)
                self.assertTrue(s1.is_live)
                a1 = run_viewer.audit_step_artifact(s1, root)
                self.assertFalse(run_viewer.step_has_issue(a1, s1))

                s2 = summary.steps[1]
                self.assertEqual(s2.status, "queued")
                self.assertIsNone(s2.persisted_status)
                self.assertFalse(s2.is_projected)
                self.assertTrue(s2.is_live)
                a2 = run_viewer.audit_step_artifact(s2, root)
                self.assertFalse(run_viewer.step_has_issue(a2, s2))

                term = Term(color=False)
                tbl = run_viewer.render_steps_table(
                    summary.steps, term, short=True, repo_root=root
                )
                plain = strip_ansi(tbl)
                for line in plain.splitlines():
                    if "item01" in line or "item02" in line:
                        self.assertTrue(line.endswith("no"))


class RepairReportsRecoveredProvenanceTests(TestCase):
    def test_repair_reports_recovered_provenance_and_help(self):
        from agent_workflows import runner_shared

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = _abandoned_run_fixture(root, outcome=_RECORDED)
            code, message = run_viewer.repair_run(d, root)
            self.assertEqual(code, 0)
            self.assertIn("62haf-ser76 running -> fail-gate", message)
            self.assertIn(runner_shared.RECOVERED_FROM_OUTCOME, message)
            self.assertIn("209227d54f1fd7e34115ee9a198c74513a99567d", message)
            self.assertIn("unresolved here", message)

            persisted = json.loads((d / "state.json").read_text(encoding="utf-8"))
            item = persisted["queue"][0]
            self.assertEqual(item["status"], "fail-gate")
            self.assertEqual(
                item[runner_shared.RECOVERY_PROVENANCE_KEY],
                runner_shared.RECOVERED_FROM_OUTCOME,
            )

        # Repair with no outcome reconciles to interrupted
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            d = _abandoned_run_fixture(root, outcome=None)
            code, message = run_viewer.repair_run(d, root)
            self.assertEqual(code, 0)
            self.assertIn("62haf-ser76 running -> interrupted", message)
            self.assertNotIn("recovered-from-outcome", message)

        # Repair help text checks
        help_text = run_viewer.REPAIR_HELP
        self.assertNotIn("not the step's own", help_text)
        self.assertNotIn("75sov-zuf66", help_text)
        self.assertIn("outcomes/<NN>-<id6>.json", help_text)
        self.assertIn("recovered-from-outcome", help_text)
        self.assertIn("downgraded to `substantially-complete`", help_text)
        for dash in ("\u2014", "\u2013"):
            self.assertNotIn(dash, help_text)


# --------------------------------------------------------------------------------------------------
# Self-tests for the live-runs read guard (15zom-des60 E-02, E-03)
# --------------------------------------------------------------------------------------------------


class LiveRunsGuardSelfTests(TestCase):
    def test_guard_records_a_read_under_a_guarded_root(self):
        with tempfile.TemporaryDirectory() as td:
            runs_dir = Path(td) / "runs"
            (runs_dir / "run-x").mkdir(parents=True)
            guarded_path = os.path.realpath(str(runs_dir))
            _LIVE_RUN_ROOTS.append(guarded_path)
            try:
                list(Path(td, "runs").iterdir())
                self.assertEqual(len(_HITS), 1)
                # `Path.iterdir` lists via `os.listdir` before Python 3.13 and `os.scandir` from 3.13;
                # the guard wraps both, so either proves the read was caught.
                self.assertIn(_HITS[0][0], ("os.scandir", "os.listdir"))
                self.assertEqual(_HITS[0][1], guarded_path)
            finally:
                if guarded_path in _LIVE_RUN_ROOTS:
                    _LIVE_RUN_ROOTS.remove(guarded_path)
                _HITS.clear()

    def test_guard_ignores_unguarded_and_existence_probes(self):
        with tempfile.TemporaryDirectory() as td:
            # Unguarded directory listing should not record any hit.
            list(Path(td).iterdir())
            # Existence probe on a guarded root emits no audit event.
            # Deliberately robust when _LIVE_RUN_ROOTS[0] does not exist (e.g. fresh clone / lane worktree):
            # Path(absent).is_dir() returns False without emitting an event, so _HITS stays empty.
            _ = Path(_LIVE_RUN_ROOTS[0]).is_dir()
            self.assertEqual(_HITS, [])

    def test_fixture_fails_a_test_that_reads_a_guarded_root(self):
        with tempfile.TemporaryDirectory() as td:
            fake_root = Path(td) / "fake_runs"
            fake_root.mkdir()
            (fake_root / "child").mkdir()
            mod_path = Path(td) / "test_inner.py"
            mod_code = """import os
import sys
from pathlib import Path
import pytest

_FAKE_ROOT = os.path.realpath(os.environ["_GUARD_TEST_ROOT"])
_LIVE_RUN_ROOTS = [_FAKE_ROOT]
_ARMED = [False]
_HITS = []


def _hook(event, args):
    if not _ARMED[0]:
        return
    if event in ("open", "os.scandir", "os.listdir"):
        try:
            p = os.path.realpath(os.fsdecode(args[0]))
        except Exception:
            return
        for g in _LIVE_RUN_ROOTS:
            if p == g or p.startswith(g + os.sep):
                _HITS.append((event, p))
                break


sys.addaudithook(_hook)


@pytest.fixture(autouse=True)
def _forbid_live_runs_reads():
    _HITS.clear()
    _ARMED[0] = True
    try:
        yield
    finally:
        _ARMED[0] = False
    if _HITS:
        hits = list(_HITS)
        _HITS.clear()
        first_event, first_path = hits[0]
        pytest.fail(
            f"Test performed live runs read ({first_event} on {first_path!r}). "
            ".aw/records/runs/ is gitignored and box-local; "
            "use _build_viewer_fixture instead."
        )


def test_violator():
    list(Path(os.environ["_GUARD_TEST_ROOT"]).iterdir())
"""
            mod_path.write_text(mod_code, encoding="utf-8")
            env = dict(os.environ, _GUARD_TEST_ROOT=str(fake_root))
            res = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    str(mod_path),
                    "-o",
                    "addopts=",
                    "-q",
                    "-p",
                    "no:randomly",
                ],
                capture_output=True,
                text=True,
                cwd=td,
                env=env,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Test performed live runs read", res.stdout)
            self.assertIn(".aw/records/runs/ is gitignored and box-local", res.stdout)


class TestTypedQueueAuditViewer(TestCase):
    """Test StepSummary preservation of typed queue metadata and forwarding to audit (51hum-haw53 V-01)."""

    def test_step_summary_captures_and_forwards_typed_fields(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bk_dir = root / ".aw" / "records" / "backlog" / "graduated"
            bk_dir.mkdir(parents=True)
            bk_file = bk_dir / "20260928-test-01-item01.backlog.md"
            bk_file.write_text(
                RecordBuilder().backlog(
                    id6="item01", status="graduated", text_only=True
                ),
                encoding="utf-8",
            )

            step = run_viewer.StepSummary(
                position=1,
                id6="item01",
                setid="test",
                action="plan",
                status="executed",
                configured_file="",
                stem="20260928-test-01-item01",
                artifact_type="backlog",
                initial_status="open",
            )
            audit = run_viewer.audit_step_artifact(step, repo_root=root)
            self.assertEqual(audit.artifact_type, "backlog")
            self.assertEqual(audit.action, "plan")
            self.assertEqual(audit.initial_status, "open")
            self.assertFalse(audit.has_discrepancy)
            self.assertEqual(audit.difference_class, "unchanged")

    def test_from_run_dir_populates_typed_metadata_from_queue_entry(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run_dir = root / "runs" / "run-20260928T000000Z-111111"
            run_dir.mkdir(parents=True)
            state = {
                "run_id": "run-20260928T000000Z-111111",
                "queue": [
                    {
                        "position": 1,
                        "id6": "typed1",
                        "setid": "set1",
                        "action": "plan",
                        "status": "executed",
                        "artifact_type": "backlog",
                        "initial_status": "open",
                    },
                    {
                        "position": 2,
                        "id6": "untyped",
                        "setid": "set2",
                        "action": "execute",
                        "status": "executed",
                    },
                ],
            }
            (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

            summary = run_viewer.load_run_summary(run_dir, repo_root=root)
            self.assertIsNotNone(summary)
            assert summary is not None
            self.assertEqual(len(summary.steps), 2)
            self.assertEqual(summary.steps[0].artifact_type, "backlog")
            self.assertEqual(summary.steps[0].initial_status, "open")
            self.assertIsNone(summary.steps[1].artifact_type)
            self.assertIsNone(summary.steps[1].initial_status)

    def test_format_artifact_audit_summary_displays_expected_status(self) -> None:
        term = Term(color=False)
        audit = run_viewer.StepArtifactAudit(
            id6="item01",
            stem="20260928-test-01-item01",
            run_status="executed",
            expected_dir="graduated",
            actual_dir="open",
            expected_status="graduated",
            file_status="open",
            location_mismatch=True,
            status_mismatch=True,
            difference_class="regressed",
        )
        rendered = run_viewer.format_artifact_audit_summary(
            [audit], term, all_classes=True
        )
        self.assertIn("graduated", rendered)
        self.assertIn("regressed", rendered)


class TestReportTableFallbackNormalization(TestCase):
    """Test fallback report-table normalization and cross-reader equivalence (10guz-zen27)."""

    def test_fallback_report_parses_backticked_cells_identically_to_bare(self) -> None:
        """Parity test: report table with backticked cells parses field-identically to bare cells (E-02, V-02).

        Builds two run directories containing only an execution-report.md, one with the canonical
        bare row and one whose every cell is wrapped in backticks. Asserts that load_run_summary
        returns StepSummary objects that are equal on every field the table can carry:
        position, id6, setid, action, status, verification_status, attempts_count, session_id.

        Also asserts downstream rendering: the '[verified]' badge in format_step_line for both,
        'yes' in format_run_human's Verified column for both, and summary.counts keyed cleanly
        as {'executed': 1} for both without markup leakage.
        """
        bare_report = (
            "# Execution Report: run-20260928T000000Z-000001\n\n"
            "- Created: 2026-09-28T00:00:00+00:00\n"
            "- Updated: 2026-09-28T01:00:00+00:00\n"
            "- Selectors: `testset`\n\n"
            "| # | id6 | Set | Action | Status | Verify | Attempts | Last session |\n"
            "|---:|---|---|---|---|---|---:|---|\n"
            "| 3 | abc123 | testset | execute | executed | verified | 4 | ses_123 |\n"
        )
        backticked_report = (
            "# Execution Report: run-20260928T000000Z-000002\n\n"
            "- Created: 2026-09-28T00:00:00+00:00\n"
            "- Updated: 2026-09-28T01:00:00+00:00\n"
            "- Selectors: `testset`\n\n"
            "| # | id6 | Set | Action | Status | Verify | Attempts | Last session |\n"
            "|---:|---|---|---|---|---|---:|---|\n"
            "| `3` | `abc123` | `testset` | `execute` | `executed` | `verified` | `4` | `ses_123` |\n"
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bare_dir = root / "bare"
            bare_dir.mkdir()
            (bare_dir / "execution-report.md").write_text(bare_report, encoding="utf-8")

            bt_dir = root / "backticked"
            bt_dir.mkdir()
            (bt_dir / "execution-report.md").write_text(
                backticked_report, encoding="utf-8"
            )

            bare_summary = run_viewer.load_run_summary(bare_dir, root)
            bt_summary = run_viewer.load_run_summary(bt_dir, root)
            self.assertIsNotNone(bare_summary)
            self.assertIsNotNone(bt_summary)
            assert bare_summary is not None and bt_summary is not None

            self.assertEqual(len(bare_summary.steps), 1)
            self.assertEqual(len(bt_summary.steps), 1)
            b_step = bare_summary.steps[0]
            t_step = bt_summary.steps[0]

            fields = [
                "position",
                "id6",
                "setid",
                "action",
                "status",
                "verification_status",
                "attempts_count",
                "session_id",
            ]
            diffs = []
            for f in fields:
                bv = getattr(b_step, f)
                tv = getattr(t_step, f)
                if bv != tv:
                    diffs.append(f"{f}: bare={bv!r} vs backticked={tv!r}")
            self.assertEqual(diffs, [], f"Mismatched fields: {diffs}")

            # Counts must be keyed cleanly without markup for both
            self.assertEqual(bare_summary.counts, {"executed": 1})
            self.assertEqual(bt_summary.counts, {"executed": 1})

            # Rendering consequences: [verified] badge in format_step_line and yes in format_run_human
            term = Term(color=False)
            self.assertIn("[verified]", run_viewer.format_step_line(b_step, term))
            self.assertIn("[verified]", run_viewer.format_step_line(t_step, term))

            bare_human = run_viewer.format_run_human(
                bare_summary, term, detail=True, repo_root=root
            )
            bt_human = run_viewer.format_run_human(
                bt_summary, term, detail=True, repo_root=root
            )
            self.assertIn("yes", bare_human)
            self.assertIn("yes", bt_human)

    def test_cross_reader_equivalence_between_state_json_and_fallback_report(
        self,
    ) -> None:
        """Regression fence: state.json and fallback execution-report agree on all 8 fields (E-03, V-03).

        This test is a REGRESSION FENCE and not a bug reproduction: it passes at the pre-change
        HEAD for both host descriptors (OC_HOST_LABELS and AGY_HOST_LABELS). It ensures that
        a future producer change cannot move one reader without the other.

        BOUNDARY / KNOWN DIVERGENCE:
        Equivalence is asserted for a FULLY-POPULATED row (non-empty verification_status and
        at least one attempt). For an item with verification_status='' and attempts=[], the two
        readers disagree on two fields today:
          verification_status state=''   report=None  EQ=False
          session_id          state=None report=''    EQ=False
        This divergence is pre-existing, orthogonal to backtick markup, and deliberately out of
        scope for plan 10guz-zen27 (see plan Deferred / out of scope section and OQ-03). This test
        deliberately does not assert equality over that empty-cell shape.
        """
        state = {
            "run_id": "run-20260928T000000Z-999999",
            "repo": "agent-workflows",
            "created_at": "2026-09-28T00:00:00+00:00",
            "updated_at": "2026-09-28T01:00:00+00:00",
            "selectors": ["testset"],
            "queue": [
                {
                    "position": 3,
                    "id6": "abc123",
                    "setid": "testset",
                    "action": "execute",
                    "status": "executed",
                    "verification_status": "verified",
                    "attempts": [
                        {"session_id": "ses_1"},
                        {"session_id": "ses_2"},
                        {"session_id": "ses_3"},
                        {"session_id": "ses_4"},
                    ],
                }
            ],
        }

        fields = [
            "position",
            "id6",
            "setid",
            "action",
            "status",
            "verification_status",
            "attempts_count",
            "session_id",
        ]

        for host_labels in (
            runner_shared.OC_HOST_LABELS,
            runner_shared.AGY_HOST_LABELS,
        ):
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                run_dir = root / "run-20260928T000000Z-999999"
                run_dir.mkdir()
                (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
                runner_shared.write_report(run_dir, state, labels=host_labels)

                summary_state = run_viewer.load_run_summary(run_dir, root)
                (run_dir / "state.json").unlink()
                summary_report = run_viewer.load_run_summary(run_dir, root)

                self.assertIsNotNone(summary_state)
                self.assertIsNotNone(summary_report)
                assert summary_state is not None and summary_report is not None

                s_step = summary_state.steps[0]
                r_step = summary_report.steps[0]

                # Assert values expose non-trivial agreement (not accidental default agreement)
                self.assertEqual(r_step.position, 3)
                self.assertEqual(r_step.attempts_count, 4)
                self.assertEqual(r_step.session_id, "ses_4")

                diffs = []
                for f in fields:
                    sv = getattr(s_step, f)
                    rv = getattr(r_step, f)
                    if sv != rv:
                        diffs.append(f"{f}: state={sv!r} vs report={rv!r}")
                self.assertEqual(
                    diffs,
                    [],
                    f"Cross-reader divergence for {host_labels.id}: {diffs}",
                )


class FilterExclusionReportingTests(TestCase):
    """Tests for aw runs reporting of filter-excluded runs (78kiv-rap17 E-04)."""

    @staticmethod
    def _build_multi_filter_fixture(root: Path) -> Path:
        runs = root / ".aw" / "records" / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        # alpha: probe set, reviewed status
        alpha = runs / "run-20260901T000000Z-alpha"
        alpha.mkdir(exist_ok=True)
        (alpha / "state.json").write_text(
            json.dumps(
                {
                    "run_id": alpha.name,
                    "created_at": "2026-09-01T00:00:00+00:00",
                    "selectors": ["probe"],
                    "queue": [
                        {
                            "position": 1,
                            "id6": "ipd001",
                            "setid": "probe",
                            "action": "execute",
                            "status": "reviewed",
                            "configured_file": "",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        # beta: probe set, executed status
        beta = runs / "run-20260901T010000Z-beta"
        beta.mkdir(exist_ok=True)
        (beta / "state.json").write_text(
            json.dumps(
                {
                    "run_id": beta.name,
                    "created_at": "2026-09-01T01:00:00+00:00",
                    "selectors": ["probe"],
                    "queue": [
                        {
                            "position": 1,
                            "id6": "ipd002",
                            "setid": "probe",
                            "action": "execute",
                            "status": "executed",
                            "configured_file": "",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        # gamma: other set, failed status
        gamma = runs / "run-20260901T020000Z-gamma"
        gamma.mkdir(exist_ok=True)
        (gamma / "state.json").write_text(
            json.dumps(
                {
                    "run_id": gamma.name,
                    "created_at": "2026-09-01T02:00:00+00:00",
                    "selectors": ["other"],
                    "queue": [
                        {
                            "position": 1,
                            "id6": "ipd003",
                            "setid": "other",
                            "action": "execute",
                            "status": "failed",
                            "configured_file": "",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        # delta: probe set, running status
        delta = runs / "run-20260901T030000Z-delta"
        delta.mkdir(exist_ok=True)
        (delta / "state.json").write_text(
            json.dumps(
                {
                    "run_id": delta.name,
                    "created_at": "2026-09-01T03:00:00+00:00",
                    "selectors": ["probe"],
                    "queue": [
                        {
                            "position": 1,
                            "id6": "ipd004",
                            "setid": "probe",
                            "action": "execute",
                            "status": "running",
                            "configured_file": "",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        return root

    def test_partial_exclusion_names_excluded_run_and_reason(self) -> None:
        """PARTIAL exclusion names the excluded run and its reason (E-02, E-04)."""
        with tempfile.TemporaryDirectory() as td:
            root = self._build_multi_filter_fixture(Path(td))
            out, err, code = _run_viewer(
                root, ["probe", "--status", "executed", "--no-color"]
            )
            self.assertEqual(code, 0, out + err)
            self.assertIn("run-20260901T010000Z-beta", out)
            self.assertIn("run-20260901T000000Z-alpha", out)
            self.assertIn("status_filter", out)
            self.assertIn("filters excluded", out)

    def test_total_exclusion_distinguishable_from_empty_repo_across_all_surfaces(
        self,
    ) -> None:
        """TOTAL exclusion is textually and payload-distinct from run-less repo (E-02, E-03, E-04)."""
        with tempfile.TemporaryDirectory() as td:
            root = self._build_multi_filter_fixture(Path(td))
            with tempfile.TemporaryDirectory() as td_empty:
                empty_root = Path(td_empty)

                # 1. Human surface
                out_empty, _, code_empty = _run_viewer(empty_root, ["--no-color"])
                self.assertEqual(code_empty, 0)
                self.assertEqual(out_empty.strip(), "no matching runs found")

                out_total, _, code_total = _run_viewer(
                    root, ["probe", "--status", "nosuchstatus", "--no-color"]
                )
                self.assertEqual(code_total, 0)
                self.assertNotEqual(out_total.strip(), "no matching runs found")
                self.assertIn("filters excluded", out_total)
                self.assertIn("run-20260901T000000Z-alpha", out_total)
                self.assertIn("run-20260901T010000Z-beta", out_total)
                self.assertIn("status_filter", out_total)

                # 2. Agent surface
                out_ag_empty, _, code_ag_empty = _run_viewer(empty_root, ["--agent"])
                self.assertEqual(code_ag_empty, 0)
                data_ag_empty = json.loads(out_ag_empty.strip())
                self.assertEqual(data_ag_empty["kind"], "summary")
                self.assertEqual(data_ag_empty["outcome"], "clean")
                self.assertEqual(data_ag_empty["exit"], 0)
                self.assertEqual(data_ag_empty["total"], 0)
                self.assertNotIn("excluded_runs", data_ag_empty)

                out_ag_total, _, code_ag_total = _run_viewer(
                    root, ["probe", "--status", "nosuchstatus", "--agent"]
                )
                self.assertEqual(code_ag_total, 0)
                data_ag_total = json.loads(out_ag_total.strip())
                self.assertEqual(data_ag_total["kind"], "summary")
                self.assertEqual(data_ag_total["total"], 0)
                self.assertIn("excluded_runs", data_ag_total)
                self.assertEqual(len(data_ag_total["excluded_runs"]), 3)
                excluded_ids = [e["run_id"] for e in data_ag_total["excluded_runs"]]
                self.assertIn("run-20260901T000000Z-alpha", excluded_ids)
                self.assertIn("run-20260901T010000Z-beta", excluded_ids)
                self.assertIn("run-20260901T030000Z-delta", excluded_ids)

                # 3. JSON surface
                out_js_empty, _, code_js_empty = _run_viewer(empty_root, ["--json"])
                self.assertEqual(code_js_empty, 0)
                data_js_empty = json.loads(out_js_empty)
                self.assertEqual(data_js_empty, {"runs": []})

                out_js_total, _, code_js_total = _run_viewer(
                    root, ["probe", "--status", "nosuchstatus", "--json"]
                )
                self.assertEqual(code_js_total, 0)
                data_js_total = json.loads(out_js_total)
                self.assertEqual(data_js_total["runs"], [])
                self.assertIn("excluded_runs", data_js_total)
                self.assertEqual(len(data_js_total["excluded_runs"]), 3)

    def test_agent_partial_path_remains_line_oriented_jsonl(self) -> None:
        """Agent partial path stays line-oriented JSONL with discriminated record (E-03, E-04)."""
        with tempfile.TemporaryDirectory() as td:
            root = self._build_multi_filter_fixture(Path(td))
            out, err, code = _run_viewer(
                root, ["probe", "--status", "executed", "--agent"]
            )
            self.assertEqual(code, 0, out + err)
            lines = [line for line in out.strip().splitlines() if line.strip()]
            self.assertFalse(
                lines[0].startswith('{"runs":'), "Must not wrap stream in an envelope"
            )
            records = [json.loads(line) for line in lines]
            for r in records:
                self.assertEqual(agent_schema.validate_agent_record(r), [])
                self.assertNotEqual(r.get("kind"), "excluded_runs")
            for r in records[:-1]:
                self.assertEqual(r["kind"], "item")
                self.assertNotIn("excluded_runs", r)
            self.assertEqual(records[0]["run_id"], "run-20260901T010000Z-beta")
            # Last record is the terminal summary record carrying excluded_runs
            self.assertEqual(records[-1]["kind"], "summary")
            self.assertIn("excluded_runs", records[-1])
            excluded_ids = [e["run_id"] for e in records[-1]["excluded_runs"]]
            self.assertIn("run-20260901T000000Z-alpha", excluded_ids)

    def test_json_partial_path_adds_sibling_key(self) -> None:
        """JSON partial path adds excluded_runs sibling key beside runs array (E-03, E-04)."""
        with tempfile.TemporaryDirectory() as td:
            root = self._build_multi_filter_fixture(Path(td))
            out, err, code = _run_viewer(
                root, ["probe", "--status", "executed", "--json"]
            )
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            self.assertIn("runs", data)
            self.assertEqual(len(data["runs"]), 1)
            self.assertEqual(data["runs"][0]["run_id"], "run-20260901T010000Z-beta")
            self.assertIn("excluded_runs", data)
            excluded_ids = [e["run_id"] for e in data["excluded_runs"]]
            self.assertIn("run-20260901T000000Z-alpha", excluded_ids)

    def test_last_truncation_reports_as_exclusion(self) -> None:
        """--last truncation reports as last_n exclusion distinctly from filters (E-01, E-04)."""
        with tempfile.TemporaryDirectory() as td:
            root = self._build_multi_filter_fixture(Path(td))
            out, err, code = _run_viewer(root, ["probe", "--last", "1", "--json"])
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            self.assertEqual(len(data["runs"]), 1)
            # The earlier probe runs were truncated by last_n
            self.assertIn("excluded_runs", data)
            last_reasons = {e["run_id"]: e["reason"] for e in data["excluded_runs"]}
            self.assertEqual(last_reasons.get("run-20260901T000000Z-alpha"), "last_n")

    def test_unreadable_state_reports_as_exclusion(self) -> None:
        """Unreadable state reports as an unreadable_state exclusion (E-01, E-04)."""
        from unittest.mock import patch

        orig_load = run_viewer.load_run_summary
        with tempfile.TemporaryDirectory() as td:
            root = self._build_multi_filter_fixture(Path(td))
            with patch(
                "agent_workflows.run_viewer.load_run_summary",
                side_effect=lambda r, rr=Path("."): None
                if "alpha" in str(r)
                else orig_load(r, rr),
            ):
                out, err, code = _run_viewer(root, ["--json"])
                self.assertEqual(code, 0, out + err)
                data = json.loads(out)
                self.assertIn("excluded_runs", data)
                reasons = {e["run_id"]: e["reason"] for e in data["excluded_runs"]}
                self.assertEqual(
                    reasons.get("run-20260901T000000Z-alpha"), "unreadable_state"
                )

    def test_unresolvable_target_refusal_still_exits_2(self) -> None:
        """Regression fence: unresolvable target refuses at exit 2 unchanged (E-04, 73zub-veb62)."""
        with tempfile.TemporaryDirectory() as td:
            root = self._build_multi_filter_fixture(Path(td))
            out, err, code = _run_viewer(root, ["nosuchrun123"])
            self.assertEqual(code, 2)
            self.assertIn("no run matched target", err)
            self.assertEqual(out, "")

    def test_mode_branches_latest_and_issues(self) -> None:
        """--latest and --issues branch behavior with exclusions (E-03, E-04)."""
        with tempfile.TemporaryDirectory() as td:
            root = self._build_multi_filter_fixture(Path(td))
            # --latest --agent
            out, err, code = _run_viewer(root, ["probe", "--latest", "--agent"])
            self.assertEqual(code, 0, out + err)
            lines = [line for line in out.strip().splitlines() if line.strip()]
            records = [json.loads(line) for line in lines]
            for r in records:
                self.assertEqual(agent_schema.validate_agent_record(r), [])
                self.assertNotEqual(r.get("kind"), "excluded_runs")
            for r in records[:-1]:
                self.assertEqual(r["kind"], "item")
                self.assertNotIn("excluded_runs", r)
            # At least one run rendered and exclusion on summary
            self.assertEqual(records[-1]["kind"], "summary")
            self.assertIn("excluded_runs", records[-1])
            # --issues with exclusions present
            out_i, err_i, code_i = _run_viewer(
                root, ["probe", "--status", "executed", "--issues", "--no-color"]
            )
            self.assertEqual(code_i, 0, out_i + err_i)

    def test_active_filter_omits_non_active_exclusions_noise(self) -> None:
        """--active filter displays active runs without dumping inactive runs as exclusions."""
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as td:
            root = self._build_multi_filter_fixture(Path(td))
            with patch(
                "agent_workflows.run_viewer.driver_holder_state",
                side_effect=lambda r: run_viewer.HOLDER_LIVE
                if "delta" in str(r)
                else run_viewer.HOLDER_NONE,
            ):
                out, err, code = _run_viewer(root, ["--active", "--no-color"])
                self.assertEqual(code, 0, out + err)
                # Active run delta is rendered
                self.assertIn("run-20260901T030000Z-delta", out)
                # Inactive runs are NOT rendered
                self.assertNotIn("run-20260901T000000Z-alpha", out)
                self.assertNotIn("run-20260901T010000Z-beta", out)
                self.assertNotIn("run-20260901T020000Z-gamma", out)
                # Crucial: no exclusion noise whatsoever
                self.assertNotIn("filters excluded", out)
                self.assertNotIn("active_only", out)

    def test_active_filter_empty_state_prints_no_matching_runs_found(self) -> None:
        """--active filter with zero active runs outputs 'no matching runs found' without noise."""
        with tempfile.TemporaryDirectory() as td:
            root = self._build_multi_filter_fixture(Path(td))
            # By default all fixtures have HOLDER_NONE, so running steps project to abandoned? and none are active
            out, err, code = _run_viewer(root, ["--active", "--no-color"])
            self.assertEqual(code, 0, out + err)
            self.assertEqual(out.strip(), "no matching runs found")
            self.assertNotIn("filters excluded", out)
            self.assertNotIn("active_only", out)


class RunsAgentStreamAndRefusalTests(TestCase):
    """Tests for aw runs non-empty --agent streams, refusals, and E-06 path normalization (61hog-zur74)."""

    @staticmethod
    def _run_cmd(
        root: Path, spelling: list[str], argv: list[str]
    ) -> tuple[str, str, int]:
        out, err = io.StringIO(), io.StringIO()
        try:
            with redirect_stdout(out), redirect_stderr(err):
                rc = cli.main([*spelling, "--dir", str(root), *argv])
        except SystemExit as exc:
            rc = int(exc.code or 0)
        return out.getvalue(), err.getvalue(), rc

    @staticmethod
    def _build_test_fixture(
        root: Path,
        *,
        step_summary: str | None = None,
        collision: bool = False,
    ) -> Path:
        pending_dir = root / ".aw" / "records" / "plans" / "pending"
        pending_dir.mkdir(parents=True, exist_ok=True)
        p1 = pending_dir / "20260829-test-01-item01.ipd.md"
        p1.write_text(
            RecordBuilder().plan(id6="item01", status="approved", text_only=True),
            encoding="utf-8",
        )
        if collision:
            p2 = pending_dir / "20260829-test-02-item01.ipd.md"
            p2.write_text(
                RecordBuilder().plan(id6="item01", status="approved", text_only=True),
                encoding="utf-8",
            )

        runs_dir = root / ".aw" / "records" / "runs"
        r1 = runs_dir / "run-20260829T000000Z-111111"
        r1.mkdir(parents=True, exist_ok=True)
        step_entry: dict[str, Any] = {
            "position": 1,
            "id6": "item01",
            "setid": "test",
            "action": "execute",
            "status": "executed",
            "stem": "20260829-test-01-item01",
        }
        if step_summary is not None:
            step_entry["last_outcome"] = {"summary": step_summary}
        state1 = {
            "run_id": r1.name,
            "created_at": "2026-08-29T00:00:00+00:00",
            "queue": [step_entry],
        }
        (r1 / "state.json").write_text(json.dumps(state1), encoding="utf-8")

        r2 = runs_dir / "run-20260829T000001Z-222222"
        r2.mkdir(parents=True, exist_ok=True)
        p3 = pending_dir / "20260829-test-01-item02.ipd.md"
        p3.write_text(
            RecordBuilder().plan(id6="item02", status="approved", text_only=True),
            encoding="utf-8",
        )
        state2 = {
            "run_id": r2.name,
            "created_at": "2026-08-29T00:00:01+00:00",
            "queue": [
                {
                    "position": 1,
                    "id6": "item02",
                    "setid": "test",
                    "action": "execute",
                    "status": "executed",
                    "stem": "20260829-test-01-item02",
                }
            ],
        }
        (r2 / "state.json").write_text(json.dumps(state2), encoding="utf-8")
        return root

    def test_a_non_empty_agent_stream_modes_and_empty_issues(self) -> None:
        """Item (a): non-empty --agent item + summary stream across modes, and empty --issues."""
        spellings = [["runs"], ["runs", "list"]]
        for spelling in spellings:
            with tempfile.TemporaryDirectory() as td:
                root = self._build_test_fixture(Path(td))

                # Default mode
                out, err, code = self._run_cmd(root, spelling, ["--agent"])
                self.assertEqual(code, 0, out + err)
                lines = [line for line in out.strip().splitlines() if line.strip()]
                self.assertEqual(len(lines), 3)
                records = [json.loads(line) for line in lines]
                for r in records:
                    self.assertEqual(agent_schema.validate_agent_record(r), [])
                self.assertEqual(records[0]["kind"], "item")
                self.assertEqual(records[1]["kind"], "item")
                summary = records[2]
                self.assertEqual(summary["kind"], "summary")
                self.assertEqual(summary["total"], 2)
                self.assertEqual(summary["emitted"], 2)
                self.assertEqual(summary["omitted"], 0)
                self.assertEqual(summary["outcome"], "clean")
                self.assertEqual(summary["exit"], 0)
                self.assertEqual(summary["complete"], True)
                self.assertEqual(summary["verified"], True)

                # --latest-only mode
                out, err, code = self._run_cmd(
                    root, spelling, ["--latest-only", "--agent"]
                )
                self.assertEqual(code, 0, out + err)
                lines = [line for line in out.strip().splitlines() if line.strip()]
                self.assertEqual(len(lines), 3)
                records = [json.loads(line) for line in lines]
                for r in records:
                    self.assertEqual(agent_schema.validate_agent_record(r), [])
                self.assertEqual(records[0]["kind"], "item")
                self.assertEqual(records[1]["kind"], "item")
                summary = records[2]
                self.assertEqual(summary["kind"], "summary")
                self.assertEqual(summary["total"], 2)
                self.assertEqual(summary["emitted"], 2)
                self.assertEqual(summary["omitted"], 0)
                self.assertEqual(summary["filters"].get("latest_only"), True)

                # --summary-only mode
                out, err, code = self._run_cmd(
                    root, spelling, ["--summary-only", "--agent"]
                )
                self.assertEqual(code, 0, out + err)
                lines = [line for line in out.strip().splitlines() if line.strip()]
                self.assertEqual(len(lines), 2)
                records = [json.loads(line) for line in lines]
                for r in records:
                    self.assertEqual(agent_schema.validate_agent_record(r), [])
                self.assertEqual(records[0]["kind"], "item")
                summary = records[1]
                self.assertEqual(summary["kind"], "summary")
                self.assertEqual(summary["total"], 1)
                self.assertEqual(summary["emitted"], 1)
                self.assertEqual(summary["omitted"], 0)
                self.assertEqual(summary["filters"].get("summary_only"), True)

                # --issues mode (populated)
                out, err, code = self._run_cmd(root, spelling, ["--issues", "--agent"])
                self.assertEqual(code, 0, out + err)
                lines = [line for line in out.strip().splitlines() if line.strip()]
                self.assertEqual(len(lines), 3)
                records = [json.loads(line) for line in lines]
                for r in records:
                    self.assertEqual(agent_schema.validate_agent_record(r), [])
                self.assertEqual(records[0]["kind"], "item")
                self.assertEqual(records[1]["kind"], "item")
                summary = records[2]
                self.assertEqual(summary["kind"], "summary")
                self.assertEqual(summary["total"], 2)
                self.assertEqual(summary["emitted"], 2)
                self.assertEqual(summary["omitted"], 0)
                self.assertEqual(summary["findings"], 2)
                self.assertEqual(summary["filters"].get("issues"), True)

            # --issues mode on empty repo
            with tempfile.TemporaryDirectory() as td_empty:
                empty_root = Path(td_empty)
                out, err, code = self._run_cmd(
                    empty_root, spelling, ["--issues", "--agent"]
                )
                self.assertEqual(code, 0, out + err)
                lines = [line for line in out.strip().splitlines() if line.strip()]
                self.assertEqual(len(lines), 1)
                summary = json.loads(lines[0])
                self.assertEqual(agent_schema.validate_agent_record(summary), [])
                self.assertEqual(summary["kind"], "summary")
                self.assertEqual(summary["total"], 0)
                self.assertEqual(summary["emitted"], 0)
                self.assertEqual(summary["omitted"], 0)
                self.assertEqual(summary["findings"], 0)
                self.assertEqual(summary["filters"], {"issues": True})
                self.assertEqual(summary["next"], "aw runs")

    def test_b_excluded_runs_placement_on_terminal_summary(self) -> None:
        """Item (b): excluded_runs placement on the terminal kind: summary record across branches."""
        modes = [
            [],
            ["--latest-only"],
            ["--summary-only"],
            ["--issues"],
        ]
        for mode_flags in modes:
            with tempfile.TemporaryDirectory() as td:
                root = FilterExclusionReportingTests._build_multi_filter_fixture(
                    Path(td)
                )
                out, err, code = self._run_cmd(
                    root,
                    ["runs"],
                    ["probe", "--status", "executed", "--agent", *mode_flags],
                )
                self.assertEqual(code, 0, out + err)
                lines = [line for line in out.strip().splitlines() if line.strip()]
                records = [json.loads(line) for line in lines]
                for r in records:
                    self.assertEqual(agent_schema.validate_agent_record(r), [])
                    self.assertNotEqual(r.get("kind"), "excluded_runs")
                for r in records[:-1]:
                    self.assertEqual(r["kind"], "item")
                    self.assertNotIn("excluded_runs", r)
                summary = records[-1]
                self.assertEqual(summary["kind"], "summary")
                self.assertIn("excluded_runs", summary)
                excluded_ids = [e["run_id"] for e in summary["excluded_runs"]]
                self.assertIn("run-20260901T000000Z-alpha", excluded_ids)

    def test_c_flag_conflicts_and_since_refusals(self) -> None:
        """Item (c): all four flag-conflict and --since refusals under --agent and --json."""
        bad_since = str(Path.home() / "bad-spec-date")
        refusal_cases = [
            ("short_and_summary", ["--short", "--summary-only"]),
            ("latest_and_summary", ["--latest-only", "--summary-only"]),
            ("issues_and_summary", ["--issues", "--summary-only"]),
            ("invalid_since", ["--since", bad_since]),
        ]

        for name, flags in refusal_cases:
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)

                # Test --agent
                out_agent, err_agent, code_agent = self._run_cmd(
                    root, ["runs"], [*flags, "--agent"]
                )
                self.assertEqual(
                    code_agent, 2, f"Failed for {name} --agent: {out_agent}"
                )
                lines = [
                    line for line in out_agent.strip().splitlines() if line.strip()
                ]
                self.assertEqual(len(lines), 1)
                rec_agent = json.loads(lines[0])
                self.assertEqual(agent_schema.validate_agent_record(rec_agent), [])
                self.assertEqual(rec_agent["kind"], "error")
                self.assertEqual(rec_agent["cmd"], "runs")
                self.assertEqual(rec_agent["outcome"], "cannot-run")
                self.assertEqual(rec_agent["exit"], 2)
                self.assertEqual(rec_agent["verified"], False)
                self.assertEqual(rec_agent["complete"], False)
                self.assertEqual(rec_agent["next"], "aw runs --help")

                # Test --json
                out_json, err_json, code_json = self._run_cmd(
                    root, ["runs"], [*flags, "--json"]
                )
                self.assertEqual(code_json, 2, f"Failed for {name} --json: {out_json}")
                rec_json = json.loads(out_json)
                self.assertEqual(agent_schema.validate_agent_record(rec_json), [])
                self.assertEqual(rec_json["kind"], "error")
                self.assertEqual(rec_json["cmd"], "runs")
                self.assertEqual(rec_json["outcome"], "cannot-run")
                self.assertEqual(rec_json["exit"], 2)
                self.assertEqual(rec_json["verified"], False)
                self.assertEqual(rec_json["complete"], False)
                self.assertEqual(rec_json["next"], "aw runs --help")

                if name == "invalid_since":
                    self.assertNotIn(str(Path.home()), out_agent)
                    self.assertNotIn(str(Path.home()), out_json)
                    self.assertTrue(
                        "~/bad-spec-date" in rec_agent["error"]
                        or "~\\bad-spec-date" in rec_agent["error"]
                    )
                    self.assertTrue(
                        "~/bad-spec-date" in rec_json["error"]
                        or "~\\bad-spec-date" in rec_json["error"]
                    )

                # Test human mode
                out_h, err_h, code_h = self._run_cmd(
                    root, ["runs"], [*flags, "--no-color"]
                )
                self.assertEqual(code_h, 2)
                self.assertTrue("error:" in out_h or "error:" in err_h)

    def test_d_sanitization_of_step_summary_home_path_and_ansi(self) -> None:
        """Item (d): validate_agent_record validation on step summary with home path and ANSI escape."""
        with tempfile.TemporaryDirectory() as td:
            raw_summary = f"\x1b[31;1mError in {Path.home()}/secret/task.log\x1b[0m"
            root = self._build_test_fixture(Path(td), step_summary=raw_summary)

            out, err, code = self._run_cmd(root, ["runs"], ["--agent"])
            self.assertEqual(code, 0, out + err)
            lines = [line for line in out.strip().splitlines() if line.strip()]
            self.assertEqual(len(lines), 3)

            for line in lines:
                rec = json.loads(line)
                self.assertEqual(agent_schema.validate_agent_record(rec), [])

            item0 = json.loads(lines[0])
            self.assertEqual(item0["kind"], "item")
            step0 = item0["steps"][0]
            sanitized_summary = step0["summary"]
            self.assertNotIn("\x1b", sanitized_summary)
            expected_tail = (
                f"{agent_schema.redact_home_paths(str(Path.home()))}/secret/task.log"
            )
            self.assertIn(expected_tail, sanitized_summary)
            self.assertEqual(sanitized_summary, f"Error in {expected_tail}")

    def test_e_json_non_regression_across_modes(self) -> None:
        """Item (e): --json non-regression across default, latest-only, summary-only, and issues."""
        with tempfile.TemporaryDirectory() as td:
            root = self._build_test_fixture(Path(td))

            # Default
            out, err, code = self._run_cmd(root, ["runs"], ["--json"])
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertIn("runs", data)
            self.assertEqual(len(data["runs"]), 2)

            # Latest-only
            out, err, code = self._run_cmd(root, ["runs"], ["--latest-only", "--json"])
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertIn("runs", data)
            self.assertIn("steps", data)
            self.assertEqual(len(data["steps"]), 2)

            # Summary-only
            out, err, code = self._run_cmd(root, ["runs"], ["--summary-only", "--json"])
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertIn("summary", data)

            # Issues
            out, err, code = self._run_cmd(root, ["runs"], ["--issues", "--json"])
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertIn("artifact_discrepancies", data)
            self.assertEqual(len(data["artifact_discrepancies"]), 2)

    def test_f_e06_json_repo_relative_actual_path_and_collisions_serialization(
        self,
    ) -> None:
        """Item (f): repo-relative actual_path and non-empty collisions list serializing under --json."""
        with tempfile.TemporaryDirectory() as td:
            root = self._build_test_fixture(Path(td))
            out, err, code = self._run_cmd(root, ["runs"], ["--issues", "--json"])
            self.assertEqual(code, 0)
            data = json.loads(out)
            disc = data["artifact_discrepancies"][0]
            self.assertEqual(
                disc["actual_path"],
                ".aw/records/plans/pending/20260829-test-01-item01.ipd.md",
            )
            self.assertFalse(disc["actual_path"].startswith("/"))

        # Collisions case
        with tempfile.TemporaryDirectory() as td_coll:
            root_coll = self._build_test_fixture(Path(td_coll), collision=True)
            out, err, code = self._run_cmd(root_coll, ["runs"], ["--issues", "--json"])
            self.assertEqual(code, 0, out + err)
            data = json.loads(out)
            disc = data["artifact_discrepancies"][0]
            self.assertEqual(len(disc["collisions"]), 2)
            for c in disc["collisions"]:
                self.assertIsInstance(c, str)
                self.assertFalse(c.startswith("/"))
                self.assertTrue(c.startswith(".aw/records/plans/pending/"))


class DiscardedUserConfigRunViewerTests(TestCase):
    """Behavioral tests for discarded agent user-config changes in aw runs (IPD 92xam-vuc38)."""

    def setUp(self):
        self.maxDiff = None
        self._temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self._temp_dir.name)
        self.runs_dir = self.root / ".aw" / "records" / "runs"
        self.runs_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self._temp_dir.cleanup()

    def _create_run_with_events(self) -> Path:
        r_dir = self.runs_dir / "run-20261014T100000Z-1111111"
        r_dir.mkdir(exist_ok=True)
        (r_dir / "state.json").write_text(
            json.dumps(
                {
                    "run_id": "run-20261014T100000Z-1111111",
                    "created_at": "2026-10-14T10:00:00+00:00",
                    "updated_at": "2026-10-14T10:05:00+00:00",
                    "queue": [
                        {
                            "position": 1,
                            "id6": "33doc-muj44",
                            "setid": "25mor-tuc84",
                            "action": "execute",
                            "status": "executed",
                            "stem": "20261014-25mor-tuc84-01-33doc-muj44-test",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        events = [
            {
                "event": "agent-user-config-discarded",
                "id6": "33doc-muj44",
                "file": "config.json",
                "keys": ["color_depth"],
            },
            {
                "event": "agent-user-config-discarded",
                "id6": "orphan",
                "file": "extra.txt",
                "change": "added",
            },
        ]
        (r_dir / "events.jsonl").write_text(
            "".join(json.dumps(ev) + "\n" for ev in events), encoding="utf-8"
        )
        return r_dir

    def _create_clean_run(self) -> Path:
        r_dir = self.runs_dir / "run-20261014T110000Z-2222222"
        r_dir.mkdir(exist_ok=True)
        (r_dir / "state.json").write_text(
            json.dumps(
                {
                    "run_id": "run-20261014T110000Z-2222222",
                    "created_at": "2026-10-14T11:00:00+00:00",
                    "updated_at": "2026-10-14T11:05:00+00:00",
                    "queue": [
                        {
                            "position": 1,
                            "id6": "clean1",
                            "setid": "25mor-tuc84",
                            "action": "execute",
                            "status": "executed",
                            "stem": "20261014-25mor-tuc84-02-clean1-test",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        return r_dir

    def test_load_and_format_run_human_and_clean_run_equality(self):
        r1 = self._create_run_with_events()
        r2 = self._create_clean_run()

        s1 = run_viewer.load_run_summary(r1, self.root)
        self.assertIsNotNone(s1)
        self.assertEqual(s1.discarded_user_config_count, 2)
        self.assertEqual(s1.discarded_user_config_keys, ["color_depth"])
        self.assertEqual(len(s1.discarded_user_config), 2)
        step1 = s1.steps[0]
        self.assertEqual(step1.discarded_user_config_count, 1)
        self.assertEqual(step1.discarded_user_config_keys, ["color_depth"])
        self.assertEqual(len(step1.discarded_user_config), 1)

        term_plain = Term(color=False)
        term_color = Term(color=True)

        h_default = run_viewer.format_run_human(s1, term_plain, repo_root=self.root)
        self.assertIn(
            "Agent user-config changes discarded: 2 (33doc-muj44: config.json ['color_depth']; orphan: extra.txt)",
            h_default,
        )
        self.assertNotIn("! user-config discarded:", h_default)

        h_short = run_viewer.format_run_human(
            s1, term_plain, short=True, repo_root=self.root
        )
        self.assertIn("Agent user-config changes discarded: 2", h_short)

        h_detail = run_viewer.format_run_human(
            s1, term_plain, detail=True, repo_root=self.root
        )
        self.assertIn("Agent user-config changes discarded: 2", h_detail)
        self.assertIn("! user-config discarded: config.json ['color_depth']", h_detail)

        h_color = run_viewer.format_run_human(s1, term_color, repo_root=self.root)
        self.assertIn("\x1b[38;5;214m", h_color)
        self.assertEqual(strip_ansi(h_color), h_default)

        s2 = run_viewer.load_run_summary(r2, self.root)
        self.assertIsNotNone(s2)
        self.assertEqual(s2.discarded_user_config_count, 0)
        self.assertEqual(s2.discarded_user_config_keys, [])
        self.assertEqual(s2.discarded_user_config, [])
        self.assertEqual(s2.steps[0].discarded_user_config_count, 0)

        h2_plain = run_viewer.format_run_human(s2, term_plain, repo_root=self.root)
        self.assertNotIn("Agent user-config changes discarded", h2_plain)
        self.assertNotIn("user-config discarded", h2_plain)

        s2_defaults = run_viewer.RunSummary(
            run_id=s2.run_id,
            run_dir=s2.run_dir,
            created_at=s2.created_at,
            updated_at=s2.updated_at,
            driver=s2.driver,
            selectors=s2.selectors,
            setids=s2.setids,
            steps=s2.steps,
            counts=s2.counts,
            total_cost=s2.total_cost,
            total_tokens=s2.total_tokens,
            exec_cost=s2.exec_cost,
            exec_tokens=s2.exec_tokens,
            verify_cost=s2.verify_cost,
            verify_tokens=s2.verify_tokens,
            pid=s2.pid,
            pid_state=s2.pid_state,
            is_live=s2.is_live,
            runtime_seconds=s2.runtime_seconds,
            runtime_str=s2.runtime_str,
        )
        self.assertEqual(
            h2_plain,
            run_viewer.format_run_human(s2_defaults, term_plain, repo_root=self.root),
        )

    def test_multi_run_summary_aggregation_and_no_cost_runs(self):
        r1 = self._create_run_with_events()
        r2 = self._create_clean_run()

        s1 = run_viewer.load_run_summary(r1, self.root)
        s2 = run_viewer.load_run_summary(r2, self.root)

        summary_dict = run_viewer.build_multi_run_summary_dict([s1, s2])
        self.assertEqual(summary_dict["discarded_user_config_count"], 2)
        self.assertEqual(summary_dict["discarded_user_config_runs"], 1)
        self.assertEqual(summary_dict["discarded_user_config_keys"], ["color_depth"])

        term_plain = Term(color=False)
        term_color = Term(color=True)
        multi_plain = run_viewer.format_multi_run_summary([s1, s2], term_plain)
        self.assertIn(
            "Agent user-config changes discarded: 2 across 1 run(s) (['color_depth'])",
            multi_plain,
        )
        self.assertIn("No recorded cost/token data for the selected runs.", multi_plain)

        multi_color = run_viewer.format_multi_run_summary([s1, s2], term_color)
        self.assertIn("\x1b[38;5;214m", multi_color)
        self.assertEqual(strip_ansi(multi_color), multi_plain)

        clean_dict = run_viewer.build_multi_run_summary_dict([s2])
        self.assertEqual(clean_dict["discarded_user_config_count"], 0)
        self.assertEqual(clean_dict["discarded_user_config_runs"], 0)
        self.assertEqual(clean_dict["discarded_user_config_keys"], [])

        clean_multi = run_viewer.format_multi_run_summary([s2], term_plain)
        self.assertNotIn("Agent user-config changes discarded", clean_multi)

    def test_execution_report_fallback_with_events(self):
        r_dir = self.runs_dir / "run-20261014T120000Z-3333333"
        r_dir.mkdir(exist_ok=True)
        report_md = (
            "# Run execution report: run-20261014T120000Z-3333333\n\n"
            "- Created: 2026-10-14 12:00:00\n"
            "- Updated: 2026-10-14 12:05:00\n"
            "- Selectors: `25mor-tuc84`\n\n"
            "| # | ID6 | Set | Action | Status | Verify | Attempts | Session |\n"
            "|---|---|---|---|---|---|---|---|\n"
            "| 1 | 33doc-muj44 | 25mor-tuc84 | execute | executed | - | 1 | - |\n"
        )
        (r_dir / "execution-report.md").write_text(report_md, encoding="utf-8")
        (r_dir / "events.jsonl").write_text(
            json.dumps(
                {
                    "event": "agent-user-config-discarded",
                    "id6": "33doc-muj44",
                    "file": "config.json",
                    "keys": ["color_depth"],
                }
            )
            + "\n",
            encoding="utf-8",
        )

        s = run_viewer.load_run_summary(r_dir, self.root)
        self.assertIsNotNone(s)
        self.assertEqual(s.discarded_user_config_count, 1)
        self.assertEqual(s.discarded_user_config_keys, ["color_depth"])
        self.assertEqual(len(s.steps), 1)
        self.assertEqual(s.steps[0].discarded_user_config_count, 1)
        self.assertEqual(s.steps[0].discarded_user_config_keys, ["color_depth"])

    def test_run_viewer_cli_modes(self):
        self._create_run_with_events()
        self._create_clean_run()

        # 1. Human mode
        out_h, err_h, rc_h = _run_viewer(self.root, ["--no-color"])
        self.assertEqual(rc_h, 0, err_h)
        self.assertIn("Agent user-config changes discarded: 2", out_h)

        # 2. --json mode
        out_j, err_j, rc_j = _run_viewer(self.root, ["--json"])
        self.assertEqual(rc_j, 0, err_j)
        data_j = json.loads(out_j)
        runs_j = {r["run_id"]: r for r in data_j.get("runs", [])}
        self.assertEqual(
            runs_j["run-20261014T100000Z-1111111"]["discarded_user_config_count"], 2
        )
        self.assertEqual(
            runs_j["run-20261014T100000Z-1111111"]["discarded_user_config_keys"],
            ["color_depth"],
        )
        self.assertEqual(
            runs_j["run-20261014T110000Z-2222222"]["discarded_user_config_count"], 0
        )
        self.assertEqual(
            runs_j["run-20261014T110000Z-2222222"]["discarded_user_config_keys"], []
        )

        # 3. --summary-only --json
        out_s, err_s, rc_s = _run_viewer(self.root, ["--summary-only", "--json"])
        self.assertEqual(rc_s, 0, err_s)
        data_s = json.loads(out_s)
        summary = data_s.get("summary", data_s)
        self.assertEqual(summary["discarded_user_config_count"], 2)
        self.assertEqual(summary["discarded_user_config_runs"], 1)
        self.assertEqual(summary["discarded_user_config_keys"], ["color_depth"])

        # 4. --latest-only --json
        out_l, err_l, rc_l = _run_viewer(self.root, ["--latest-only", "--json"])
        self.assertEqual(rc_l, 0, err_l)
        data_l = json.loads(out_l)
        steps_l = {st["id6"]: st for st in data_l.get("steps", [])}
        self.assertEqual(steps_l["33doc-muj44"]["discarded_user_config_count"], 1)
        self.assertEqual(
            steps_l["33doc-muj44"]["discarded_user_config_keys"], ["color_depth"]
        )
        self.assertEqual(steps_l["clean1"]["discarded_user_config_count"], 0)
        self.assertEqual(steps_l["clean1"]["discarded_user_config_keys"], [])

        # 5. --agent mode
        out_a, err_a, rc_a = _run_viewer(self.root, ["--agent"])
        self.assertEqual(rc_a, 0, err_a)
        items_a = []
        for line in out_a.splitlines():
            if line.strip():
                rec = json.loads(line)
                if rec.get("kind") == "item":
                    items_a.append(rec)
        runs_a = {r["run_id"]: r for r in items_a}
        self.assertEqual(
            runs_a["run-20261014T100000Z-1111111"]["discarded_user_config_count"], 2
        )
        self.assertEqual(
            runs_a["run-20261014T100000Z-1111111"]["discarded_user_config_keys"],
            ["color_depth"],
        )
        self.assertEqual(
            runs_a["run-20261014T110000Z-2222222"]["discarded_user_config_count"], 0
        )
        self.assertEqual(
            runs_a["run-20261014T110000Z-2222222"]["discarded_user_config_keys"], []
        )


class LedgerRunViewerTests(TestCase):
    """Tests for classifying and rendering ledger-only run directories in aw runs (64rak-ziv35 E-05)."""

    def setUp(self) -> None:
        self.maxDiff = None
        self._temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self._temp_dir.name).resolve()
        (self.root / ".aw" / "records").mkdir(parents=True)
        self.state_root = runner_shared.state_root(self.root)

    def tearDown(self) -> None:
        self._temp_dir.cleanup()

    def _create_ledger_run(
        self,
        run_id: str = "run-abcdef1234",
        *,
        records: list[dict[str, Any]] | None = None,
    ) -> tuple[Path, Path]:
        run_dir = self.state_root / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        ledger_path = run_dir / "ledger.jsonl"
        store = RunLedgerStore(ledger_path)
        if records is None:
            records = [
                {
                    "schema_version": LEDGER_SCHEMA_VERSION,
                    "kind": "run",
                    "run_id": run_id,
                    "actor": "runtime",
                    "workflow_digest": "a" * 64,
                    "requirement_digest": "b" * 64,
                    "repo": "agent-workflows",
                    "head": "29176ceccbf1326a745af5c5525151b41273163d",
                    "parent": "",
                }
            ]
        for rec in records:
            store.append(rec)
        return run_dir, ledger_path

    def test_a_header_only_run_renders_ledger_model(self) -> None:
        """Header-only run renders the ledger model and does not show 0 steps: 0 steps."""
        run_dir, _ = self._create_ledger_run("run-abcdef1234")
        summary = run_viewer.load_run_summary(run_dir, self.root)
        self.assertIsNotNone(summary)
        self.assertIsNotNone(summary.ledger)
        self.assertEqual(summary.ledger["run_state"], "pending")
        self.assertEqual(summary.ledger["record_count"], 1)
        self.assertEqual(summary.ledger["steps"], {})
        self.assertIsNone(summary.pid)
        self.assertEqual(summary.steps, [])
        self.assertEqual(summary.counts, {})

        human_rendered = run_viewer.format_run_human(
            summary, Term(color=False), repo_root=self.root
        )
        self.assertIn("[ledger]", human_rendered)
        self.assertIn("ledger: state=pending, records=1", human_rendered)
        self.assertIn("ledger steps: 0 recorded", human_rendered)
        self.assertIn(
            "inspect: aw runs status run-abcdef1234 | aw runs show run-abcdef1234",
            human_rendered,
        )
        self.assertNotIn("0 steps: 0 steps", human_rendered)

        # Real CLI: bare aw runs
        out, err, code = _run_viewer(self.root, ["--no-color"])
        self.assertEqual(code, 0, out + err)
        self.assertIn("run-abcdef1234  [ledger]", out)
        self.assertIn("ledger: state=pending, records=1", out)
        self.assertIn("ledger steps: 0 recorded", out)
        self.assertIn(
            "inspect: aw runs status run-abcdef1234 | aw runs show run-abcdef1234",
            out,
        )
        self.assertNotIn("0 steps: 0 steps", out)

        # Real CLI: aw runs run-abcdef1234
        out, err, code = _run_viewer(self.root, ["run-abcdef1234", "--no-color"])
        self.assertEqual(code, 0, out + err)
        self.assertIn("run-abcdef1234  [ledger]", out)
        self.assertIn("ledger: state=pending, records=1", out)
        self.assertIn("ledger steps: 0 recorded", out)
        self.assertIn(
            "inspect: aw runs status run-abcdef1234 | aw runs show run-abcdef1234",
            out,
        )
        self.assertNotIn("0 steps: 0 steps", out)

    def test_b_progressed_run_reconstruction_and_machine_output(self) -> None:
        """Progressed run reconstructs step states and produces clean --json and --agent output."""
        records = [
            {
                "schema_version": LEDGER_SCHEMA_VERSION,
                "kind": "run",
                "run_id": "run-abcdef1234",
                "actor": "runtime",
                "workflow_digest": "a" * 64,
                "requirement_digest": "b" * 64,
                "repo": "agent-workflows",
                "head": "29176ceccbf1326a745af5c5525151b41273163d",
                "parent": "",
            },
            {
                "schema_version": LEDGER_SCHEMA_VERSION,
                "kind": "step_started",
                "run_id": "run-abcdef1234",
                "actor": "runtime",
                "step": "S-01",
                "attempt": 1,
                "parent": "",
            },
            {
                "schema_version": LEDGER_SCHEMA_VERSION,
                "kind": "step_attempt",
                "run_id": "run-abcdef1234",
                "actor": "executor",
                "step": "S-01",
                "state": "performed",
                "attempt": 1,
                "parent": "",
            },
            {
                "schema_version": LEDGER_SCHEMA_VERSION,
                "kind": "step_started",
                "run_id": "run-abcdef1234",
                "actor": "runtime",
                "step": "S-02",
                "attempt": 1,
                "parent": "",
            },
        ]
        run_dir, _ = self._create_ledger_run("run-abcdef1234", records=records)
        summary = run_viewer.load_run_summary(run_dir, self.root)
        self.assertIsNotNone(summary)
        self.assertIsNotNone(summary.ledger)
        self.assertEqual(summary.ledger["run_state"], "running")
        self.assertEqual(summary.counts, {"performed": 1, "running": 1})
        self.assertEqual(
            summary.ledger["steps"]["S-01"],
            {"state": "performed", "attempts": 1, "last_attempt_state": "performed"},
        )
        self.assertEqual(
            summary.ledger["steps"]["S-02"],
            {"state": "running", "attempts": 0, "last_attempt_state": None},
        )

        # --json
        out, err, code = _run_viewer(self.root, ["--json"])
        self.assertEqual(code, 0, out + err)
        data = json.loads(out)
        self.assertIn("runs", data)
        self.assertEqual(len(data["runs"]), 1)
        r0 = data["runs"][0]
        self.assertIsNotNone(r0.get("ledger"))
        self.assertEqual(r0["ledger"]["run_state"], "running")
        self.assertEqual(r0["counts"], {"performed": 1, "running": 1})
        self.assertNotIn("artifact_discrepancies", data)

        # --agent
        out, err, code = _run_viewer(self.root, ["--agent"])
        self.assertEqual(code, 0, out + err)
        lines = [json.loads(line) for line in out.strip().splitlines() if line.strip()]
        self.assertEqual(len(lines), 2)
        item_rec = lines[0]
        summary_rec = lines[1]
        self.assertEqual(item_rec["kind"], "item")
        self.assertIsNotNone(item_rec.get("ledger"))
        self.assertEqual(item_rec["counts"], {"performed": 1, "running": 1})
        self.assertEqual(summary_rec["kind"], "summary")
        self.assertEqual(summary_rec["total"], 1)
        self.assertEqual(summary_rec["emitted"], 1)
        self.assertEqual(summary_rec["outcome"], "clean")

    def test_c_explicit_paths_and_filter_flags(self) -> None:
        """Explicit directory and file path resolution, and filter inclusion/exclusion."""
        # Run 1: header-only run-abcdef1234 (pending, counts={})
        run1_dir, run1_ledger = self._create_ledger_run("run-abcdef1234")

        # Run 2: progressed run-0000000002 (running, counts={"performed": 1, "running": 1})
        recs2 = [
            {
                "schema_version": LEDGER_SCHEMA_VERSION,
                "kind": "run",
                "run_id": "run-0000000002",
                "actor": "runtime",
                "workflow_digest": "a" * 64,
                "requirement_digest": "b" * 64,
                "repo": "agent-workflows",
                "head": "29176ceccbf1326a745af5c5525151b41273163d",
                "parent": "",
            },
            {
                "schema_version": LEDGER_SCHEMA_VERSION,
                "kind": "step_started",
                "run_id": "run-0000000002",
                "actor": "runtime",
                "step": "S-01",
                "attempt": 1,
                "parent": "",
            },
        ]
        run2_dir, _ = self._create_ledger_run("run-0000000002", records=recs2)

        # Run 3: failed run-0000000003 (failed step attempt)
        recs3 = [
            {
                "schema_version": LEDGER_SCHEMA_VERSION,
                "kind": "run",
                "run_id": "run-0000000003",
                "actor": "runtime",
                "workflow_digest": "a" * 64,
                "requirement_digest": "b" * 64,
                "repo": "agent-workflows",
                "head": "29176ceccbf1326a745af5c5525151b41273163d",
                "parent": "",
            },
            {
                "schema_version": LEDGER_SCHEMA_VERSION,
                "kind": "step_started",
                "run_id": "run-0000000003",
                "actor": "runtime",
                "step": "S-01",
                "attempt": 1,
                "parent": "",
            },
            {
                "schema_version": LEDGER_SCHEMA_VERSION,
                "kind": "step_attempt",
                "run_id": "run-0000000003",
                "actor": "executor",
                "step": "S-01",
                "state": "failed",
                "attempt": 1,
                "parent": "",
            },
            {
                "schema_version": LEDGER_SCHEMA_VERSION,
                "kind": "terminal_transaction",
                "run_id": "run-0000000003",
                "actor": "coordinator",
                "terminal_status": "cancelled",
                "moved_to": ".aw/records/runs/run-0000000003",
                "reason": "step failed",
                "parent": "",
            },
        ]
        run3_dir, _ = self._create_ledger_run("run-0000000003", records=recs3)

        # Explicit directory target
        res, unres = run_viewer.resolve_target_runs_detailed([str(run1_dir)], self.root)
        self.assertEqual(res, [run1_dir])
        self.assertEqual(unres, [])

        # Explicit file target
        res, unres = run_viewer.resolve_target_runs_detailed(
            [str(run1_ledger)], self.root
        )
        self.assertEqual(res, [run1_dir])
        self.assertEqual(unres, [])

        # Analytics refusal
        analytics_dir = self.state_root / "analytics" / "run-0000000004"
        analytics_dir.mkdir(parents=True)
        analytics_ledger = analytics_dir / "ledger.jsonl"
        analytics_ledger.write_text("{}\n", encoding="utf-8")
        res, unres = run_viewer.resolve_target_runs_detailed(
            [str(analytics_dir)], self.root
        )
        self.assertEqual(res, [])
        self.assertEqual(unres, [str(analytics_dir)])
        res, unres = run_viewer.resolve_target_runs_detailed(
            [str(analytics_ledger)], self.root
        )
        self.assertEqual(res, [])
        self.assertEqual(unres, [str(analytics_ledger)])

        # --active filter: includes run2, excludes run1 and run3
        out, err, code = _run_viewer(self.root, ["--active", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        run_ids = [r["run_id"] for r in data["runs"]]
        self.assertIn("run-0000000002", run_ids)
        self.assertNotIn("run-abcdef1234", run_ids)
        self.assertNotIn("run-0000000003", run_ids)

        # --status running: includes run2, excludes run1 and run3
        out, err, code = _run_viewer(self.root, ["--status", "running", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        run_ids = [r["run_id"] for r in data["runs"]]
        self.assertIn("run-0000000002", run_ids)
        self.assertNotIn("run-abcdef1234", run_ids)
        self.assertNotIn("run-0000000003", run_ids)

        # --status failed: includes run3, excludes run1 and run2
        out, err, code = _run_viewer(self.root, ["--status", "failed", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        run_ids = [r["run_id"] for r in data["runs"]]
        self.assertIn("run-0000000003", run_ids)
        self.assertNotIn("run-abcdef1234", run_ids)
        self.assertNotIn("run-0000000002", run_ids)

        # --failed: includes run3, excludes run1 and run2
        out, err, code = _run_viewer(self.root, ["--failed", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        run_ids = [r["run_id"] for r in data["runs"]]
        self.assertIn("run-0000000003", run_ids)
        self.assertNotIn("run-abcdef1234", run_ids)
        self.assertNotIn("run-0000000002", run_ids)

    def test_d_corrupt_or_foreign_or_empty_ledger_fails_closed(self) -> None:
        """Invalid JSON, non-ledger JSONL, or empty ledger fails closed as unreadable_state."""
        # 1. Invalid JSON
        r1_dir = self.state_root / "run-0000000001"
        r1_dir.mkdir(parents=True)
        (r1_dir / "ledger.jsonl").write_text("{not valid json\n", encoding="utf-8")
        self.assertIsNone(run_viewer.load_run_summary(r1_dir, self.root))

        # 2. Non-ledger JSONL
        r2_dir = self.state_root / "run-0000000002"
        r2_dir.mkdir(parents=True)
        (r2_dir / "ledger.jsonl").write_text(
            '{"event": "not_a_ledger"}\n', encoding="utf-8"
        )
        self.assertIsNone(run_viewer.load_run_summary(r2_dir, self.root))

        # 3. Empty file
        r3_dir = self.state_root / "run-0000000003"
        r3_dir.mkdir(parents=True)
        (r3_dir / "ledger.jsonl").write_text("", encoding="utf-8")
        self.assertIsNone(run_viewer.load_run_summary(r3_dir, self.root))

        # CLI --json shows unreadable_state in excluded_runs, not 0 steps
        out, err, code = _run_viewer(self.root, ["--json"])
        self.assertEqual(code, 0, out + err)
        data = json.loads(out)
        self.assertEqual(data["runs"], [])
        self.assertIn("excluded_runs", data)
        excl_map = {item["run_id"]: item["reason"] for item in data["excluded_runs"]}
        self.assertEqual(excl_map.get("run-0000000001"), "unreadable_state")
        self.assertEqual(excl_map.get("run-0000000002"), "unreadable_state")
        self.assertEqual(excl_map.get("run-0000000003"), "unreadable_state")

    def test_e_no_phantom_pid_from_run_name(self) -> None:
        """A ledger run named run-12345678 reports pid as None, not 12345678."""
        run_dir, _ = self._create_ledger_run("run-12345678")
        summary = run_viewer.load_run_summary(run_dir, self.root)
        self.assertIsNotNone(summary)
        self.assertIsNone(summary.pid)
        self.assertIsNone(summary.pid_state)
        self.assertFalse(summary.is_live)

        rendered = run_viewer.format_run_human(
            summary, Term(color=False), repo_root=self.root
        )
        self.assertNotIn("pid:", rendered)

    def test_f_load_run_summary_read_only_creates_no_lock(self) -> None:
        """Loading a summary leaves the run directory listing unchanged (no lock file)."""
        run_dir, _ = self._create_ledger_run("run-abcdef1234")
        (run_dir / "ledger.jsonl.lock").unlink(missing_ok=True)
        entries_before = sorted(p.name for p in run_dir.iterdir())
        self.assertEqual(entries_before, ["ledger.jsonl"])

        summary = run_viewer.load_run_summary(run_dir, self.root)
        self.assertIsNotNone(summary)

        entries_after = sorted(p.name for p in run_dir.iterdir())
        self.assertEqual(entries_after, entries_before)
        self.assertFalse((run_dir / "ledger.jsonl.lock").exists())
