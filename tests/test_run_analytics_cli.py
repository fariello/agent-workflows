#!/usr/bin/env python3
"""Tests for UX and progress reporting in `aw runs analyze` and `aw runs query`.

Validates that:
1. `update_cache` invokes the optional `progress(idx, total, rid)` callback.
2. `aw runs analyze` reports active progress on stderr in human mode, and reports published
   HTML report and analysis JSON paths in stdout Evidence (repo-relative, no absolute paths).
3. `aw runs analyze --path` and `--list` emit repo-relative paths.
4. `aw runs query overview` displays corpus metrics (cached, complete, incomplete, flags,
   analyses) in summary and evidence rather than a bare row count.
5. `aw runs query overview --agent` remains conforming to aw.agent/v1 item streams.

Restoration per backlog 54zaw-zus97 and findings 73zom-mat56 from source revision 19313eed^:
restores 75 gap tests and 2 adjusted intended-change tests. Two tests were deliberately
not restored: DeclarationContractTests.test_no_new_undeclared_parser_leaf (invariant is
owned by tests/test_command_surface_declarations.py::test_zero_undeclared_parser_leaves)
and FailureSemanticsTests.test_no_test_here_reaches_the_network_or_launches_a_browser
(retired-pin that inspected source via AST parsing). Intended changes at execution HEAD
were adjusted per E-01 STOP rule: ParserRegistrationTests.test_runs_description_names_every_mutating_exception
names 5 mutating verbs following 4aee62ca1 (which added runs answer) and 6fd70f35c (which
re-declared resume as read); AgentEnvelopeAndBudgetTests.test_every_record_of_every_view_is_inside_the_byte_and_token_budget
accommodates 1845-byte attempt-grain schema metadata following 131c9470d while other views
remain <= 1200 B; and TheReportIsRenderedByTheSpaNotAStub tests the published dashboard
(index.html, dash-data) following bf5057b69 (which replaced classic report.html and
run_analytics_spa with the unified dashboard).

Stdlib unittest only.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from agent_workflows import agent_schema
from agent_workflows import cli
from agent_workflows import run_analytics
from agent_workflows import run_analytics_cache as cache_mod
from agent_workflows import run_analytics_cli as analytics_cli
from agent_workflows import run_analytics_query as query_mod
from tests.fixtures.run_analytics import write_run


class RunAnalyticsCliUxTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name).resolve()
        self.runs_root = self.repo / ".aw" / "records" / "runs"
        self.runs_root.mkdir(parents=True, exist_ok=True)

        # Write two synthetic completed runs
        self.run1 = write_run(
            self.runs_root, "run-20260901T000000Z-1111111", repo=str(self.repo)
        )
        self.run2 = write_run(
            self.runs_root, "run-20260901T010000Z-2222222", repo=str(self.repo)
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_update_cache_progress_callback(self) -> None:
        """`update_cache` invokes progress callback with (index, total, run_id)."""
        calls = []

        def _on_progress(idx: int, total: int, rid: str) -> None:
            calls.append((idx, total, rid))

        report = cache_mod.update_cache(
            [self.run1, self.run2],
            build_facts=run_analytics.build_cache_facts,
            repo=self.repo,
            progress=_on_progress,
        )
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], (1, 2, "run-20260901T000000Z-1111111"))
        self.assertEqual(calls[1], (2, 2, "run-20260901T010000Z-2222222"))
        self.assertEqual(report.totals.get("total"), 2)

    def test_run_analyze_human_progress_and_evidence(self) -> None:
        """`aw runs analyze` prints step cues to stderr and publishes report paths in Evidence."""
        args = argparse.Namespace(
            dir=str(self.repo),
            path=False,
            list=False,
            open=False,
            rebuild=False,
            keep_snapshot=None,
            targets=[],
            agent=False,
            json=False,
            color=False,
            no_color=True,
            fields=None,
            verbose=False,
            limit=None,
        )

        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            rc = analytics_cli.run_analyze(args)

        self.assertEqual(rc, 0)
        err = err_buf.getvalue()
        out = out_buf.getvalue()

        # Step cues on stderr
        self.assertIn("Analyzing 2 run(s)...", err)
        self.assertIn("Analyzed 2 run(s).", err)
        self.assertIn("Publishing report bundle...", err)
        self.assertIn("Report published.", err)

        # Conforming outcome and Evidence on stdout
        self.assertIn("analyzed 2 run(s):", out)
        self.assertIn("report:", out)
        self.assertIn(".aw/records/runs/analytics", out)
        self.assertIn("analysis:", out)
        self.assertIn("analysis.json", out)

        # No absolute home path leaked in stdout
        self.assertNotIn(str(self.repo), out)

        # Next actions suggest inspecting and opening report
        self.assertIn("aw runs query overview", out)
        self.assertIn("aw runs analyze --open", out)

    def test_repo_rel_renders_posix_separators_on_windows(self) -> None:
        """Windows CI regression: `os.path.relpath` emits backslashes there, so `aw runs analyze`
        printed `.aw\\records\\...`. Drive the real formatter with Windows path semantics."""
        import ntpath

        rel = analytics_cli._repo_rel(
            "C:\\repo\\.aw\\records\\runs\\analytics\\latest\\index.html",
            "C:\\repo",
            _pathmod=ntpath,
        )
        self.assertEqual(rel, ".aw/records/runs/analytics/latest/index.html")

    def test_run_analyze_path_and_list_emit_relative_paths(self) -> None:
        """`aw runs analyze --path` and `--list` return repo-relative paths."""
        # First ensure a report is published
        args_build = argparse.Namespace(
            dir=str(self.repo),
            path=False,
            list=False,
            open=False,
            rebuild=False,
            keep_snapshot=None,
            targets=[],
            agent=False,
            json=False,
            color=False,
            no_color=True,
            fields=None,
            verbose=False,
            limit=None,
        )
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(analytics_cli.run_analyze(args_build), 0)

        # Test --path
        args_path = argparse.Namespace(
            dir=str(self.repo),
            path=True,
            list=False,
            open=False,
            rebuild=False,
            agent=False,
            json=False,
            color=False,
            no_color=True,
            fields=None,
            verbose=False,
            limit=None,
        )
        out_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(io.StringIO()):
            rc = analytics_cli.run_analyze(args_path)
        self.assertEqual(rc, 0)
        path_out = out_buf.getvalue()
        self.assertIn(".aw/records/runs/analytics", path_out)
        self.assertNotIn(str(self.repo), path_out)

        # Test --list
        args_list = argparse.Namespace(
            dir=str(self.repo),
            path=False,
            list=True,
            open=False,
            rebuild=False,
            agent=False,
            json=False,
            color=False,
            no_color=True,
            fields=None,
            verbose=False,
            limit=None,
        )
        out_buf_list = io.StringIO()
        with redirect_stdout(out_buf_list), redirect_stderr(io.StringIO()):
            rc = analytics_cli.run_analyze(args_list)
        self.assertEqual(rc, 0)
        list_out = out_buf_list.getvalue()
        self.assertIn("report file(s)", list_out)
        self.assertNotIn(str(self.repo), list_out)

    def test_run_query_overview_human_metrics(self) -> None:
        """`aw runs query overview` displays rich corpus metrics in human mode."""
        # Populate cache
        cache_mod.update_cache(
            [self.run1, self.run2],
            build_facts=run_analytics.build_cache_facts,
            repo=self.repo,
        )

        args = argparse.Namespace(
            dir=str(self.repo),
            view="overview",
            filter=None,
            group_by=None,
            metric=None,
            stat=None,
            limit=None,
            analysis=None,
            finding=None,
            severity=None,
            taxonomy=None,
            price=None,
            agent=False,
            json=False,
            color=False,
            no_color=True,
            fields=None,
            verbose=False,
        )

        out_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(io.StringIO()):
            rc = analytics_cli.run_query_leaf(args)

        self.assertEqual(rc, 0)
        out = out_buf.getvalue()

        # Summary indicates cached runs and completion
        self.assertIn("2 cached run(s): 2 complete, 0 incomplete", out)

        # Evidence contains distinct scalar metrics
        self.assertIn("cached_runs: 2", out)
        self.assertIn("complete_runs: 2", out)
        self.assertIn("quality_flags:", out)
        self.assertIn("has-missing-fields (2)", out)
        self.assertIn("required_analyses:", out)
        self.assertIn("refused_analyses:", out)
        self.assertIn("caveats:", out)

        # Next action points to next inspection
        self.assertIn("aw runs query data-quality", out)

    def test_run_query_overview_agent_unchanged(self) -> None:
        """`aw runs query overview --agent` emits conforming aw.agent/v1 JSONL records."""
        cache_mod.update_cache(
            [self.run1, self.run2],
            build_facts=run_analytics.build_cache_facts,
            repo=self.repo,
        )

        args = argparse.Namespace(
            dir=str(self.repo),
            view="overview",
            filter=None,
            group_by=None,
            metric=None,
            stat=None,
            limit=None,
            analysis=None,
            finding=None,
            severity=None,
            taxonomy=None,
            price=None,
            agent=True,
            json=False,
            color=False,
            no_color=True,
            fields=None,
            verbose=False,
        )

        out_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(io.StringIO()):
            rc = analytics_cli.run_query_leaf(args)

        self.assertEqual(rc, 0)
        lines = [line for line in out_buf.getvalue().splitlines() if line.strip()]
        self.assertGreaterEqual(len(lines), 2)  # item record(s) + summary record

        # First line is item
        item = json.loads(lines[0])
        self.assertEqual(item.get("schema"), "aw.agent/v1")
        self.assertEqual(item.get("kind"), "item")
        self.assertIn("payload", item)
        self.assertEqual(item["payload"].get("cached_runs"), 2)

        # Terminal line is summary
        summary = json.loads(lines[-1])
        self.assertEqual(summary.get("schema"), "aw.agent/v1")
        self.assertEqual(summary.get("kind"), "summary")
        self.assertEqual(summary.get("cmd"), "runs query")
        self.assertEqual(summary.get("exit"), 0)

    def test_emit_query_agent_bounded_preserves_next_under_fields_projection(
        self,
    ) -> None:
        """`_emit_query_agent` retains `next` paging continuation under `--fields` projection."""
        from agent_workflows import run_analytics_query as query_mod

        result = query_mod.QueryResult(
            view="metrics",
            rows=({"a": 1}, {"a": 2}),
            total=5,
            emitted=2,
            omitted=3,
            next_command="aw runs query metrics --limit 5",
        )
        args = argparse.Namespace(
            dir=str(self.repo),
            agent=True,
            json=False,
            fields=["cmd"],
        )

        out_buf = io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(io.StringIO()):
            rc = analytics_cli._emit_query_agent(result, args)

        self.assertEqual(rc, 0)
        lines = [line for line in out_buf.getvalue().splitlines() if line.strip()]
        self.assertGreaterEqual(len(lines), 1)

        summary = json.loads(lines[-1])
        self.assertEqual(summary.get("schema"), "aw.agent/v1")
        self.assertEqual(summary.get("kind"), "summary")
        self.assertIn("next", summary)
        self.assertEqual(summary["next"], "aw runs query metrics --limit 5")
        self.assertIs(summary.get("complete"), False)
        self.assertGreater(summary.get("omitted", 0), 0)

    def test_run_analyze_rebuild_behavior(self) -> None:
        """E-05: `aw runs analyze --rebuild` clears cache entries, preserves salt, removes stats cache, and leaves source runs immutable."""
        from agent_workflows import run_dashboard as dash_mod

        # Initial run_analyze with rebuild=False to populate cache
        args_initial = argparse.Namespace(
            dir=str(self.repo),
            path=False,
            list=False,
            open=False,
            rebuild=False,
            keep_snapshot=None,
            targets=[],
            agent=False,
            json=False,
            color=False,
            no_color=True,
            fields=None,
            verbose=False,
            limit=None,
        )
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc_init = analytics_cli.run_analyze(args_initial)
        self.assertEqual(rc_init, 0)

        # Resolve paths through cache_mod resolver (never hand-composing .aw/records/runs)
        cache_root = cache_mod.cache_root(self.repo)
        salt_file = cache_root / "salt"
        self.assertTrue(salt_file.is_file())
        salt_initial = salt_file.read_text(encoding="utf-8").strip()
        root_id_initial = cache_mod.source_root_id(
            cache_root.parent.parent, salt=salt_initial
        )

        entry1_path = cache_mod.entry_path(root_id_initial, self.run1.name, self.repo)
        entry2_path = cache_mod.entry_path(root_id_initial, self.run2.name, self.repo)
        self.assertTrue(entry1_path.is_file())
        self.assertTrue(entry2_path.is_file())

        entry1_before = cache_mod.load_entry(entry1_path)
        entry2_before = cache_mod.load_entry(entry2_path)

        # Plant dashboard stats cache file to assert _clear_cache removes it
        stats_cache_file = cache_root / dash_mod.STATS_CACHE_FILENAME
        stats_cache_file.write_text('{"planted": true}', encoding="utf-8")
        self.assertTrue(stats_cache_file.is_file())

        # Snapshot non-analytics source run files (size, mtime_ns).
        # Must EXCLUDE analytics/ subtree because analytics/ lives under the runs root
        # and contains the cache files that are legitimately deleted and rebuilt.
        def _source_snapshot() -> dict[Path, tuple[int, int]]:
            snap: dict[Path, tuple[int, int]] = {}
            for run_dir in (self.run1, self.run2):
                for p in run_dir.rglob("*"):
                    if p.is_file():
                        st = p.stat()
                        snap[p] = (st.st_size, st.st_mtime_ns)
            return snap

        snapshot_before = _source_snapshot()
        self.assertTrue(len(snapshot_before) > 0)

        import dataclasses

        entry1_before = dataclasses.replace(
            entry1_before, generated_at="2000-01-01T00:00:00Z"
        )
        entry2_before = dataclasses.replace(
            entry2_before, generated_at="2000-01-01T00:00:00Z"
        )

        # Drive run_analyze with rebuild=True namespace built identical to rebuild=False
        args_rebuild = argparse.Namespace(
            dir=str(self.repo),
            path=False,
            list=False,
            open=False,
            rebuild=True,
            keep_snapshot=None,
            targets=[],
            agent=False,
            json=False,
            color=False,
            no_color=True,
            fields=None,
            verbose=False,
            limit=None,
        )
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc_rebuild = analytics_cli.run_analyze(args_rebuild)
        self.assertEqual(rc_rebuild, 0)

        # Property 1: salt file survives and source_root_id is unchanged
        self.assertTrue(salt_file.is_file())
        salt_after = salt_file.read_text(encoding="utf-8").strip()
        self.assertEqual(salt_initial, salt_after)
        root_id_after = cache_mod.source_root_id(
            cache_root.parent.parent, salt=salt_after
        )
        self.assertEqual(root_id_initial, root_id_after)

        # Property 2: dashboard stats cache file was removed by _clear_cache
        self.assertFalse(stats_cache_file.exists())

        # Property 3: every entry was discarded and republished (generated_at updated)
        entry1_after = cache_mod.load_entry(entry1_path)
        entry2_after = cache_mod.load_entry(entry2_path)
        self.assertNotEqual(entry1_before.generated_at, entry1_after.generated_at)
        self.assertNotEqual(entry2_before.generated_at, entry2_after.generated_at)

        # Property 4: no file under source run directories changed in (size, mtime_ns)
        snapshot_after = _source_snapshot()
        self.assertEqual(snapshot_before, snapshot_after)


# The enforced per-record budget. Imported as literals rather than from the quality-gate module so a
# change there is a visible conflict here rather than a silent relaxation of this suite.
BYTE_BUDGET = 1200
TOKEN_BUDGET = 400


def _approx_tokens(text: str) -> int:
    return (len(text) + 3) // 4


def _run(argv: list[str]) -> tuple[str, str, int]:
    """Invoke the REAL cli entry point. Returns ``(stdout, stderr, rc)``.

    Streams are captured SEPARATELY because a refusal's human message goes to stderr deliberately, and
    a combined capture could not tell the two apart.
    """

    out, err = io.StringIO(), io.StringIO()
    try:
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(argv)
    except SystemExit as exc:  # argparse usage errors exit rather than return
        rc = int(exc.code or 0)
    return out.getvalue(), err.getvalue(), rc


def _records(stdout: str) -> list[dict]:
    return [json.loads(line) for line in stdout.splitlines() if line.strip()]


def _make_repo(tmp: Path) -> Path:
    repo = tmp / "repo"
    (repo / ".aw" / "records" / "runs").mkdir(parents=True, exist_ok=True)
    return repo


def _write_run(repo: Path, run_id: str, *, setid: str, terminal: bool = True) -> Path:
    """A synthetic run directory in the shape the drivers write."""

    run_dir = repo / ".aw" / "records" / "runs" / run_id
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    state = {
        "schema_version": 1,
        "run_id": run_id,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T01:00:00Z",
        "driver": {"path": "agent_workflows/oc_runipd.py", "host": "opencode"},
        "selectors": [setid],
        "queue": [
            {
                "position": 1,
                "id6": "aaa111",
                "setid": setid,
                "action": "execute",
                "status": "executed" if terminal else "running",
                "attempts": [
                    {
                        "attempt": 1,
                        "cost": 1.25,
                        "tokens": {"input": 100, "output": 20, "total": 120},
                    }
                ],
            }
        ],
    }
    (run_dir / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    (run_dir / "events.jsonl").write_text(
        "\n".join(json.dumps({"type": "turn", "seq": i}) for i in range(3)) + "\n",
        encoding="utf-8",
    )
    (run_dir / "outcomes" / "01-aaa111.json").write_text(
        json.dumps({"disposition": "executed", "cost": 1.25}), encoding="utf-8"
    )
    return run_dir


class _RepoFixture(unittest.TestCase):
    """Base fixture: a synthetic repo with three runs, two of which collide with leaf names."""

    def setUp(self) -> None:
        self.maxDiff = None
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = _make_repo(Path(self._tmp.name))
        _write_run(self.repo, "run-20260901T000000Z-1111111", setid="runanalytics")
        # THE PURPOSE-BUILT COLLISIONS. Nothing in the real tree is named `analyze` or `query`, so
        # without these the escape-hatch assertions below would pass vacuously.
        _write_run(self.repo, "run-20260901T010000Z-2222222", setid="analyze")
        _write_run(self.repo, "run-20260901T020000Z-3333333", setid="query")
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(analytics_cli.reset_launcher)

    def _dir(self) -> list[str]:
        return ["--dir", str(self.repo)]


# ============================================================ E-01: the declaration contract
class DeclarationContractTests(unittest.TestCase):
    """E-01 / V-01: both leaves are declared, and no NEW leaf is undeclared."""

    def test_both_leaves_are_declared_with_the_intended_class(self):
        from agent_workflows.command_surface import get_declaration

        analyze = get_declaration("runs analyze")
        query = get_declaration("runs query")
        self.assertIsNotNone(analyze, "`runs analyze` carries no CommandDeclaration")
        self.assertIsNotNone(query, "`runs query` carries no CommandDeclaration")
        assert analyze is not None and query is not None
        # `analyze` WRITES (cache + published bundle), so it is a mutation on a read noun. Declaring
        # it `read` would be a false entry in the normative inventory AND would demand the wrong
        # scenario coverage from the conformance matrix.
        self.assertEqual(analyze.command_class, "mutation")
        self.assertEqual(query.command_class, "read")

    def test_exit_contract_is_consistent_with_the_agent_schema(self):
        """The declared contract must be expressible in a record the schema accepts.

        `validate_agent_record` requires a result/summary/error `exit` in (0, 1, 2). Both leaves emit
        agent records on every path, so a declared code above 2 would be unrepresentable.
        """

        from agent_workflows.command_surface import get_declaration

        for name in ("runs analyze", "runs query"):
            decl = get_declaration(name)
            assert decl is not None
            with self.subTest(leaf=name):
                self.assertTrue(
                    set(decl.exit_contract) <= {0, 1, 2},
                    f"{name} declares a code the agent record cannot carry: {decl.exit_contract}",
                )

    def test_required_scenarios_follow_from_the_declared_class(self):
        """A mutation owes `success_preview`; a read whose contract includes 1 owes `domain_failure`."""

        from agent_workflows.command_surface import get_declaration
        from tests.conformance_matrix import required_scenarios

        analyze = get_declaration("runs analyze")
        query = get_declaration("runs query")
        assert analyze is not None and query is not None
        self.assertIn("success_preview", required_scenarios(analyze))
        self.assertIn("domain_failure", required_scenarios(query))
        for decl in (analyze, query):
            for scenario in (
                "tty",
                "non_tty",
                "agent",
                "no_color",
                "help",
                "usage_error",
            ):
                self.assertIn(scenario, required_scenarios(decl))


# ============================================================ E-02: parser registration
class ParserRegistrationTests(_RepoFixture):
    """E-02 / V-02: both leaves are REAL subparsers, and the noun's help stopped lying."""

    def test_both_leaves_are_real_parser_leaves(self):
        from agent_workflows.cli import _build_parser
        from agent_workflows.command_surface import discover_parser_leaves

        leaves = discover_parser_leaves(_build_parser())
        self.assertIn("runs analyze", leaves)
        self.assertIn("runs query", leaves)

    def test_each_leaf_has_native_help_and_exits_zero(self):
        for leaf in ("analyze", "query"):
            with self.subTest(leaf=leaf):
                out, err, rc = _run(["runs", leaf, "--help"])
                self.assertEqual(rc, 0, out + err)
                self.assertIn("usage", (out + err).lower())

    def test_each_leaf_gives_a_native_usage_error_exit_2(self):
        for leaf in ("analyze", "query"):
            with self.subTest(leaf=leaf):
                out, err, rc = _run(["runs", leaf, "--this-flag-does-not-exist"])
                self.assertEqual(rc, 2, out + err)
                self.assertIn("usage", (out + err).lower())

    def test_runs_description_names_every_mutating_exception(self):
        """The read-only claim must stay TRUE as mutating verbs accumulate on this noun.

        THE COUNT IN THIS ASSERTION HAS MOVED TWICE AND WILL MOVE AGAIN, which is the finding rather
        than an annoyance. It read "ONE exception" before Order 08 (`repair` alone), "TWO" after
        Order 08 (`analyze`), and "FOUR" after Order 09 (`75yig-dek22`) added `export` and `submit`. So
        the NAMES are what this test really pins: every verb declared `mutation` under `runs` in
        `COMMAND_INVENTORY` must be named in the help text, derived from the inventory rather than
        hand-listed, so a fifth mutating verb fails here instead of shipping a help string that
        claims a read-only surface. The count is checked too, because a stale number is itself a
        false statement.
        """

        from agent_workflows.command_surface import get_all_declarations

        out, err, rc = _run(["runs", "--help"])
        self.assertEqual(rc, 0, out + err)
        text = out + err

        mutating = {
            d.command.split(" ", 1)[1]
            for d in get_all_declarations()
            if d.command.startswith("runs ") and d.command_class == "mutation"
        }
        # `repair` is positionally routed (see `_ViewerOrLeafSubParsersAction`) so it carries no
        # declaration, but it IS a mutating verb on this noun and must be named too.
        mutating.add("repair")

        expected_named = sorted(mutating)
        self.assertEqual(
            expected_named,
            ["analyze", "answer", "export", "import-turns", "repair", "submit"],
        )
        for verb in expected_named:
            self.assertIn(
                f"'{verb}'",
                text,
                f"the `aw runs` help does not NAME its mutating verb {verb!r}",
            )
        self.assertIn("SIX exceptions", text)
        # Every superseded count must be gone, not merely supplemented.
        self.assertNotIn("with ONE exception", text)
        self.assertNotIn("TWO exceptions", text)
        self.assertNotIn("FOUR exceptions", text)
        self.assertNotIn("FIVE exceptions", text)

    def test_runs_help_advertises_both_analytics_leaves(self):
        out, err, rc = _run(["runs", "--help"])
        self.assertEqual(rc, 0, out + err)
        self.assertIn("aw runs analyze", out + err)
        self.assertIn("aw runs query", out + err)

    def test_existing_leaves_and_the_bare_viewer_still_route(self):
        """The nine existing leaves and the bare viewer must be unaffected by the two additions."""

        from agent_workflows.run_viewer import RUNS_VIEWER_LEAF_NAMES

        out, err, rc = _run(["runs", *self._dir()])
        self.assertEqual(rc, 0, out + err)
        for leaf in RUNS_VIEWER_LEAF_NAMES:
            with self.subTest(leaf=leaf):
                # Each still resolves as a LEAF: it either runs or reports its own missing target,
                # never the viewer's unresolvable-target refusal.
                o, e, code = _run(["runs", leaf, *self._dir()])
                self.assertNotIn("no run matched target", o + e)
                self.assertIn(code, (0, 1, 2))


# ============================================================ E-07: routing and collision
class RoutingAndCollisionTests(_RepoFixture):
    """E-07 / V-07: the ambiguity rule, proven against PURPOSE-BUILT collisions."""

    def test_bare_form_reaches_the_leaf_not_a_run_named_the_same(self):
        """A first positional equal to a leaf name routes to the LEAF, even though a run collides."""

        out, err, rc = _run(["runs", "query", "schema", *self._dir()])
        self.assertEqual(rc, 0, out + err)
        # The LEAF answered (a schema view), not the viewer rendering the run called `query`.
        self.assertNotIn("run-20260901T020000Z-3333333", out)

    def test_escape_hatch_reaches_the_viewer_for_a_colliding_target(self):
        """`aw runs -- analyze` views the RUN named `analyze`; it can never reach the leaf."""

        out, err, rc = _run(["runs", *self._dir(), "--", "analyze"])
        self.assertEqual(rc, 0, out + err)
        self.assertIn("run-20260901T010000Z-2222222", out)

    def test_escape_hatch_reaches_the_viewer_for_the_query_collision_too(self):
        out, err, rc = _run(["runs", *self._dir(), "--", "query"])
        self.assertEqual(rc, 0, out + err)
        self.assertIn("run-20260901T020000Z-3333333", out)

    def test_the_escape_path_forces_runs_command_to_none_at_dispatch(self):
        """Whatever the viewer receives after `--`, its `runs_command` is None and the token is a TARGET.

        REPLACES A SOURCE-TEXT PIN that asserted the literal
        `"setattr(args_ns, 'runs_command', None)"` appeared in `cli.py`'s comment-stripped source.
        That form pins one exact spelling of one statement: `args_ns.runs_command = None` does the
        identical thing and would have failed it, while the statement being moved somewhere
        UNREACHABLE would have passed it.

        The pin's docstring argued a behavioral test "would not distinguish it from a lucky
        resolution order", and that is only true of an END-TO-END observation. Intercepting the
        VIEWER SEAM removes the ambiguity: the namespace the viewer is actually handed is recorded,
        so `runs_command is None` is read off the real dispatch rather than inferred from a render.
        Every colliding leaf name is driven, so the guarantee is a property of the escape hatch
        rather than of one token.
        """
        from agent_workflows import run_viewer

        real_viewer = run_viewer.run_viewer_cli
        received = {}

        def recorder(args_ns):
            received["runs_command"] = getattr(args_ns, "runs_command", "<absent>")
            received["targets"] = list(getattr(args_ns, "targets", None) or [])
            return 0

        #: (the argv before `--`, the escaped target, why this row exists)
        #:
        #: THE THIRD AND FOURTH ROWS ARE THE LOAD-BEARING ONES, and they were found by mutation
        #: rather than reasoned about: with the `setattr` deleted, the first two rows still reported
        #: `runs_command is None` (nothing before `--` named a leaf, so argparse never set it) and
        #: the test passed against a broken dispatch. A row whose PRE-`--` argv contains a leaf
        #: token is what makes the clear observable at all.
        escapes = (
            (
                ["runs"],
                "analyze",
                "the documented form: nothing but the noun precedes the escape, so the token after "
                "`--` is unambiguously a viewer target",
            ),
            (
                ["runs"],
                "query",
                "the second colliding leaf name, kept as its own row because the collision set is "
                "data and a guard written for one member can miss another",
            ),
            (
                ["runs", "analyze"],
                "analyze",
                "THE ROW THE CLEAR EXISTS FOR: a LEAF token precedes the escape, so argparse has "
                "already set `runs_command='analyze'` by the time the hatch runs. Without the "
                "explicit clear the viewer is handed a live leaf name and the escape means nothing - "
                "and this is the only shape in which that failure is visible",
            ),
            (
                ["runs", "query"],
                "analyze",
                "the CROSS pairing, which separates 'the clear happened' from 'the target happened "
                "to equal the leaf': the leaf before `--` and the target after it differ, so a "
                "dispatch that confused the two cannot pass by coincidence",
            ),
        )

        wrong = []
        run_viewer.run_viewer_cli = recorder  # type: ignore[assignment]
        try:
            for prefix, target, why in escapes:
                received.clear()
                out, err, rc = _run([*prefix, *self._dir(), "--", target])
                problems = []
                if rc != 0:
                    problems.append(f"exit {rc} rather than 0: {(out + err)[:200]!r}")
                if received.get("runs_command") is not None:
                    problems.append(
                        f"the viewer was handed runs_command={received.get('runs_command')!r}; an "
                        "escaped token must never arrive as a leaf"
                    )
                if target not in received.get("targets", []):
                    problems.append(
                        f"the escaped token never arrived as a viewer TARGET: {received!r}"
                    )
                if problems:
                    wrong.append(
                        f"  `aw {' '.join(prefix)} -- {target}`\n"
                        + "".join(f"    - {p}\n" for p in problems)
                        + f"    this row exists because: {why}"
                    )
        finally:
            run_viewer.run_viewer_cli = real_viewer  # type: ignore[assignment]

        self.assertEqual(
            wrong,
            [],
            f"the `--` escape hatch was wrong for {len(wrong)} of {len(escapes)} forms. ONE pre-parse "
            "branch implements it, so read the grouping: only the rows WITH a leaf token before `--` "
            "failing means the explicit `runs_command` clear was removed (the other rows cannot see "
            "that, which is why they are not the measurement); every row failing means the hatch is "
            "not being taken at all and `--` has stopped being honored. FIX: whatever follows `--` "
            "is a viewer TARGET by definition, so the dispatch must clear any leaf argparse already "
            "resolved rather than trusting resolution order.\n" + "\n".join(wrong),
        )

    def test_the_collision_fixture_is_load_bearing(self):
        """PROOF THE COLLISION TESTS ARE NOT VACUOUS.

        Without a run actually named `analyze`, `aw runs -- analyze` REFUSES (exit 2, no run matched),
        which is what the real repository does today. So the passing assertions above depend on the
        constructed fixture rather than on behavior that was already true.
        """

        with tempfile.TemporaryDirectory() as td:
            empty = _make_repo(Path(td))
            _write_run(empty, "run-20260901T000000Z-9999999", setid="unrelated")
            out, err, rc = _run(["runs", "--dir", str(empty), "--", "analyze"])
            self.assertEqual(rc, 2, out + err)
            self.assertIn("no run matched target", out + err)

    def test_a_leaf_name_is_not_resolved_by_the_setid_fallback(self):
        """The setid fallback reads setid FIELDS, so an ordinary JSON key does not over-match.

        Re-measured in this lane: `aw runs -- status` REFUSES (exit 2) rather than returning every
        run. The plan cited a review-time measurement of 135 runs matching via a raw-text fallback;
        that fallback was replaced by `_state_setids` in commit 9c589d2d (runsverify 73zub-veb62 E-07), so
        the behavior the plan told this item to report is already fixed. Pinned here so a regression
        to raw-substring matching fails loudly. No assertion in this suite depends on the old bug.
        """

        out, err, rc = _run(["runs", *self._dir(), "--", "driver"])
        self.assertEqual(rc, 2, out + err)
        self.assertIn("no run matched target", out + err)


# ============================================================ E-03: analyze's option surface
class AnalyzeOptionSurfaceTests(_RepoFixture):
    """E-03 / V-03: flag precedence, exit codes, and no prompt on any path."""

    def test_path_before_any_report_exists_is_a_refusal_not_an_empty_success(self):
        out, err, rc = _run(["runs", "analyze", "--path", "--agent", *self._dir()])
        self.assertEqual(rc, 2, out + err)
        rec = _records(out)[-1]
        self.assertEqual(rec["outcome"], "cannot-run")
        self.assertEqual(rec["exit"], 2)

    def test_list_writes_nothing_and_succeeds_on_an_empty_analytics_tree(self):
        from agent_workflows.runner_shared import analytics_root

        before = analytics_root(self.repo).exists()
        out, err, rc = _run(["runs", "analyze", "--list", "--agent", *self._dir()])
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(analytics_root(self.repo).exists(), before)

    def test_path_and_list_are_mutually_exclusive(self):
        out, err, rc = _run(["runs", "analyze", "--path", "--list", *self._dir()])
        self.assertEqual(rc, 2, out + err)
        self.assertIn("not allowed with", (out + err))

    def test_rebuild_is_exclusive_with_the_read_only_modes(self):
        for other in ("--path", "--list"):
            with self.subTest(flag=other):
                out, err, rc = _run(
                    ["runs", "analyze", "--rebuild", other, *self._dir()]
                )
                self.assertEqual(rc, 2, out + err)
                self.assertIn("not allowed with", out + err)

    def test_analyze_sweeps_and_reports_totals(self):
        out, err, rc = _run(["runs", "analyze", "--agent", *self._dir()])
        self.assertEqual(rc, 0, out + err)
        rec = _records(out)[-1]
        self.assertEqual(rec["exit"], 0)
        self.assertEqual(agent_schema.validate_agent_record(rec), [])

    def test_analyze_writes_only_inside_the_reserved_analytics_namespace(self):
        """The containment claim that makes a mutation on a read noun defensible."""

        from agent_workflows.runner_shared import path_is_within_analytics

        runs_root = self.repo / ".aw" / "records" / "runs"
        before = {
            p.relative_to(runs_root): p.stat().st_mtime
            for p in runs_root.rglob("*")
            if p.is_file() and not path_is_within_analytics(p, self.repo)
        }
        out, err, rc = _run(["runs", "analyze", "--agent", *self._dir()])
        self.assertEqual(rc, 0, out + err)
        after = {
            p.relative_to(runs_root): p.stat().st_mtime
            for p in runs_root.rglob("*")
            if p.is_file() and not path_is_within_analytics(p, self.repo)
        }
        self.assertEqual(
            before, after, "a source run file changed; analyze must never write one"
        )

    def test_keep_snapshot_publishes_an_immutable_snapshot(self):
        """`--keep-snapshot LABEL` is WIRED, not merely parsed.

        Registered-but-unimplemented is the specific failure this asserts against: a flag that parses,
        documents itself in `--help`, and then does nothing is worse than an absent one, because the
        caller believes a snapshot exists.
        """

        from agent_workflows import run_analytics_report as report_mod
        from agent_workflows.runner_shared import analytics_snapshots_dir

        out, err, rc = _run(
            ["runs", "analyze", "--keep-snapshot", "s1", "--agent", *self._dir()]
        )
        self.assertEqual(rc, 0, out + err)
        snapshot_dir = analytics_snapshots_dir(self.repo) / "s1"
        self.assertTrue(snapshot_dir.is_dir(), f"no snapshot at {snapshot_dir}")
        # The manifest is Order 07's completeness signal and is written LAST, so its presence means
        # the snapshot is whole rather than a readable half.
        self.assertEqual(report_mod.verify_bundle(snapshot_dir), [])
        self.assertTrue((snapshot_dir / report_mod.INDEX_FILENAME).is_file())

    def test_a_snapshot_label_that_is_not_one_path_component_is_refused(self):
        """A traversing label is refused by Order 07 and reported, never written."""

        for label in ("../escape", "a/b", ".."):
            with self.subTest(label=label):
                out, err, rc = _run(
                    [
                        "runs",
                        "analyze",
                        "--keep-snapshot",
                        label,
                        "--agent",
                        *self._dir(),
                    ]
                )
                self.assertEqual(rc, 2, out + err)

    def test_the_snapshot_lands_inside_the_reserved_namespace(self):
        from agent_workflows.runner_shared import path_is_within_analytics

        _run(["runs", "analyze", "--keep-snapshot", "s2", "--agent", *self._dir()])
        from agent_workflows.runner_shared import analytics_snapshots_dir

        self.assertTrue(
            path_is_within_analytics(
                analytics_snapshots_dir(self.repo) / "s2", self.repo
            )
        )

    def test_an_unresolvable_target_is_refused_not_silently_swept(self):
        out, err, rc = _run(
            ["runs", "analyze", "totalgibberish", "--agent", *self._dir()]
        )
        self.assertEqual(rc, 2, out + err)


# ============================================================ E-04: the launch seam
class OpenSeamTests(_RepoFixture):
    """E-04 / V-04: `--open` is opt-in, and the no-launch property is PROVEN by a failing stub."""

    def _install_failing_stub(self) -> None:
        def _must_not_be_called(path: Path):
            raise AssertionError(
                f"a browser launch was attempted without --open: {path}"
            )

        analytics_cli.set_launcher(_must_not_be_called)

    def test_analysis_without_open_never_launches(self):
        """INSPECTION IS NOT EVIDENCE: the stub RAISES if invoked, so passing means it never was."""

        self._install_failing_stub()
        out, err, rc = _run(["runs", "analyze", "--agent", *self._dir()])
        self.assertEqual(rc, 0, out + err)

    def test_path_and_list_never_launch_either(self):
        self._install_failing_stub()
        for flag in ("--path", "--list"):
            with self.subTest(flag=flag):
                _run(["runs", "analyze", flag, "--agent", *self._dir()])

    def test_open_is_off_by_default_in_the_parser(self):
        from agent_workflows.cli import _build_parser

        args = _build_parser().parse_args(["runs", "analyze"])
        self.assertFalse(getattr(args, "open"))

    def test_a_supported_platform_launches_and_reports_success(self):
        calls: list[Path] = []

        def _ok(path: Path):
            calls.append(path)
            return analytics_cli.LaunchOutcome(
                True, True, "opened in the default browser"
            )

        analytics_cli.set_launcher(_ok)
        _run(["runs", "analyze", "--agent", *self._dir()])
        report = analytics_cli._latest_report_path(self.repo)
        if report.exists():
            out, err, rc = _run(["runs", "analyze", "--open", "--agent", *self._dir()])
            self.assertEqual(rc, 0, out + err)
            self.assertTrue(calls, "the launcher was never invoked despite --open")

    def test_an_unsupported_platform_yields_a_documented_code_and_remedy(self):
        report_dir = analytics_cli._latest_report_path(self.repo).parent
        report_dir.mkdir(parents=True, exist_ok=True)
        analytics_cli._latest_report_path(self.repo).write_text(
            "<html></html>", encoding="utf-8"
        )

        analytics_cli.set_launcher(
            lambda p: analytics_cli.LaunchOutcome(
                False,
                False,
                "no browser is available on this system",
                f"open manually: {p}",
            )
        )
        out, err, rc = _run(["runs", "analyze", "--open", "--agent", *self._dir()])
        self.assertEqual(rc, 2, out + err)
        rec = _records(out)[-1]
        self.assertEqual(rec["outcome"], "cannot-run")
        self.assertEqual(rec["next"], "aw runs analyze --path")

    def test_a_launch_failure_is_reported_not_propagated(self):
        report_path = analytics_cli._latest_report_path(self.repo)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text("<html></html>", encoding="utf-8")

        def _raise(path: Path):
            raise OSError("display not found")

        # The real default launcher swallows an exception into a documented outcome; assert that
        # contract on the seam itself rather than only through the CLI.
        analytics_cli.set_launcher(_raise)
        with self.assertRaises(OSError):
            analytics_cli.open_report(report_path)

    def test_the_default_launcher_reports_rather_than_raising(self):
        """The shipped launcher converts any failure into a documented outcome with a remedy."""

        with unittest.mock.patch("webbrowser.open", return_value=False):
            outcome = analytics_cli._default_launcher(Path("/nonexistent/report.html"))
        self.assertIsInstance(outcome, analytics_cli.LaunchOutcome)
        self.assertIs(outcome.launched, False)
        self.assertIs(outcome.supported, False)
        self.assertTrue(outcome.remedy, "a failed launch must carry a remedy")


# ============================================================ E-05: the query grammar
class QueryGrammarTests(_RepoFixture):
    """E-05 / V-05: every view, over an ALLOWLISTED filter/group schema, with no escape."""

    def test_every_declared_view_answers(self):
        extra = {
            "slices": ["--group-by", "phase"],
            "explain": ["--price", "era-b"],
        }
        for view in query_mod.VIEWS:
            with self.subTest(view=view):
                out, err, rc = _run(
                    [
                        "runs",
                        "query",
                        view,
                        *extra.get(view, []),
                        "--agent",
                        *self._dir(),
                    ]
                )
                self.assertIn(rc, (0, 2), out + err)
                self.assertTrue(out.strip(), f"view {view} emitted nothing")

    def test_a_rejected_filter_names_the_allowlist_and_does_not_echo_input(self):
        marker = "definitely-not-a-field"
        out, err, rc = _run(
            ["runs", "query", "metrics", "--filter", f"{marker}=1", *self._dir()]
        )
        self.assertEqual(rc, 2, out + err)
        combined = out + err
        self.assertIn("allowed filter fields are", combined)
        # The rejected token is NOT reflected back: an error that echoes arbitrary input is a
        # needless injection surface for zero diagnostic gain.
        self.assertNotIn(marker, combined)

    def test_a_rejected_grouping_names_the_allowlist(self):
        out, err, rc = _run(
            ["runs", "query", "slices", "--group-by", "nope", *self._dir()]
        )
        self.assertEqual(rc, 2, out + err)
        self.assertIn("allowed grouping field", out + err)

    def test_run_id_is_filterable_but_not_groupable(self):
        """Grouping by an unbounded identifier would defeat the row bound, so it is excluded."""

        self.assertIn("run_id", query_mod.FILTERABLE_FIELDS)
        self.assertNotIn("run_id", query_mod.GROUPABLE_FIELDS)

    def test_a_repeated_filter_field_is_refused_rather_than_last_wins(self):
        with self.assertRaises(query_mod.QueryError):
            query_mod.parse_filters(["phase=execute", "phase=verify"])

    def test_a_path_like_filter_value_cannot_escape_the_resolved_roots(self):
        """A filter VALUE is compared as a string; it is never opened, joined, or resolved."""

        result = query_mod.run_query(
            "overview", repo=self.repo, filters=["run_id=../../../../etc/passwd"]
        )
        self.assertEqual(result.payload["cached_runs"], 0)

    def test_a_refused_slice_is_forwarded_with_its_observed_n_not_computed(self):
        """THE CENTRAL HONESTY PROPERTY: Order 06's refusal is reproduced, never answered."""

        name = "merge-conflict-share-and-recurrence"
        result = query_mod.run_query("metrics", repo=self.repo, analysis=name)
        self.assertTrue(result.refused)
        self.assertEqual(result.verdict, "cannot-determine")
        self.assertEqual(result.exit_code, 2)
        self.assertIsNotNone(result.sample_size)
        # The observed n is the engine's, not one this module recomputed.
        from agent_workflows import run_analytics_statistics as stats

        expected = stats.refuse_under_powered_required_analyses()[name]
        self.assertEqual(result.sample_size, expected.sample_size)
        self.assertEqual(result.reason, expected.reason)

    def test_the_refusal_survives_into_the_machine_record(self):
        """An agent must be able to tell a measured refusal from a malformed query; both exit 2."""

        out, err, rc = _run(
            [
                "runs",
                "query",
                "metrics",
                "--analysis",
                "merge-conflict-share-and-recurrence",
                "--agent",
                *self._dir(),
            ]
        )
        self.assertEqual(rc, 2, out + err)
        rec = _records(out)[-1]
        self.assertEqual(agent_schema.validate_agent_record(rec), [])
        self.assertTrue(rec["refused"])
        self.assertEqual(rec["verdict"], "cannot-determine")
        self.assertIn("sample_size", rec)

    def test_group_by_model_renders_an_honest_empty_state_with_its_coverage_caveat(
        self,
    ):
        """Model identity is near-absent in historical data; the caveat must travel WITH the result."""

        result = query_mod.run_query("metrics", repo=self.repo, group_by="model")
        joined = " ".join(result.caveats)
        self.assertIn("model identity", joined)
        self.assertIn("unresolved", joined)

    def test_missingness_is_reported_and_never_counted_as_zero(self):
        result = query_mod.run_query("distributions", repo=self.repo, metric="cost")
        self.assertIn("missing_count", result.payload)
        self.assertIn("sample_size", result.payload)


# ================================================== metgap `49zeg-bah57`: the metric surface is HONEST
def _entry(
    run_id: str,
    *,
    facts: dict | None = None,
    quality_flags: tuple[str, ...] = (),
    is_complete: bool = True,
) -> dict:
    """One synthetic cache entry in the shape `_cache_entries` returns.

    A SYNTHETIC ENTRY IS THE PRIMARY EVIDENCE HERE, NOT A FALLBACK. `.aw/records/runs/` is gitignored
    and absent from every lane and fresh clone, and on an empty corpus a perfectly working metric and a
    never-produced one return byte-identical payloads (`sample_size: 0`, `outcome: clean`, `exit 0`),
    so a corpus-based assertion would pass before the fix and after it. Constructing the entries makes
    the sample sizes and the absence classes known by construction.
    """

    return {
        "schema_version": 1,
        "run_id": run_id,
        "is_complete": is_complete,
        "metric_facts": dict(facts or {}),
        "event_facts": [],
        "quality_flags": list(quality_flags),
        "warnings": [],
    }


class NumbersForTests(unittest.TestCase):
    """THE FIRST DIRECT TEST OF `_numbers_for` (it had none), plus its new absence classification.

    Measured while authoring metgap `49zeg-bah57`: zero matches for the symbol across `tests/`, so every
    assertion below is added coverage rather than a change to pinned behavior.
    """

    def test_a_present_value_is_sampled_and_an_absent_one_is_counted_not_zeroed(self):
        entries = [
            _entry("run-1", facts={"cost": 2.0}),
            _entry("run-2", facts={}),
            _entry("run-3", facts={"cost": 4.0}),
        ]
        values, missing, classes = query_mod._numbers_for(entries, "cost")
        self.assertEqual(values, [2.0, 4.0])
        self.assertEqual(missing, 1)
        self.assertEqual(
            classes, [], "classification is opt-in and meaningful for tokens only"
        )
        self.assertNotIn(
            0.0, values, "an absent value must never enter the sample as a zero"
        )

    def test_a_BOOLEAN_is_not_a_number_and_counts_as_missing(self):
        """`isinstance(True, int)` is True in Python, so this guard is load-bearing."""

        values, missing, _ = query_mod._numbers_for(
            [_entry("run-1", facts={"cost": True})], "cost"
        )
        self.assertEqual(values, [])
        self.assertEqual(missing, 1)

    def test_the_tokens_metric_falls_back_to_token_total_and_reads_a_map_total(self):
        entries = [
            _entry("run-1", facts={"token_total": 120}),
            _entry("run-2", facts={"tokens": {"input": 10, "output": 5, "total": 15}}),
        ]
        values, missing, _ = query_mod._numbers_for(entries, "tokens")
        self.assertEqual(sorted(values), [15.0, 120.0])
        self.assertEqual(missing, 0)

    def test_the_absence_classes_PARTITION_the_folded_missing_count(self):
        """The constraint that makes the new vocabulary a refinement rather than a second statistic.

        Demonstrated on entries that MIX both absence kinds: on an empty corpus both sides are 0 and
        the partition would hold trivially while proving nothing.
        """

        entries = [
            _entry("run-1", facts={"token_total": 120}),
            _entry(
                "run-2",
                facts={"quality_flags": ["tokens-nothing-to-record"]},
            ),
            _entry(
                "run-3",
                facts={"quality_flags": ["tokens-nothing-to-record"]},
            ),
            # NO explanatory flag: a genuine, unexplained absence.
            _entry("run-4", facts={}),
            _entry("run-5", facts={"quality_flags": ["tokens-run-unfinished"]}),
        ]
        _values, missing, classes = query_mod._numbers_for(
            entries, "tokens", classify_absence=True
        )
        counts = query_mod.classify_token_absences(entries)
        self.assertEqual(missing, 4)
        self.assertEqual(len(classes), missing)
        self.assertEqual(
            counts,
            {"not-recorded": 1, "nothing-to-record": 2, "run-unfinished": 1},
        )
        self.assertEqual(
            sum(counts.values()),
            missing,
            "the classes must sum to the folded missing count, or one of them is lying",
        )

    def test_an_UNFLAGGED_absence_fails_CLOSED_as_not_recorded(self):
        """An older entry written before the flags existed must read as a possible defect."""

        entries = [_entry("legacy-run", facts={})]
        self.assertEqual(query_mod._token_absence_class(entries[0]), "not-recorded")
        self.assertEqual(query_mod.classify_token_absences(entries)["not-recorded"], 1)

    def test_an_ENVELOPE_level_flag_is_read_as_well_as_the_run_facts_one(self):
        """Both lists exist; reading only one misclassified every explained absence (measured)."""

        entry = _entry("run-1", facts={}, quality_flags=("tokens-nothing-to-record",))
        self.assertEqual(query_mod._token_absence_class(entry), "nothing-to-record")


class HonestMetricSurfaceTests(unittest.TestCase):
    """metgap `49zeg-bah57`: every offered metric computes, and a removed one REFUSES."""

    def setUp(self) -> None:
        self.maxDiff = None
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def test_duration_seconds_is_REFUSED_by_name_rather_than_returning_an_empty_result(
        self,
    ):
        """The removal's externally visible effect: a name that never returned data now refuses.

        It is asserted through the real CLI as well as the parser, because "advertised and always
        empty" and "refused" are the two states this plan chose between and only one of them is honest.
        """

        with self.assertRaises(query_mod.QueryError) as ctx:
            query_mod.run_query("metrics", repo=self.repo, metric="duration_seconds")
        self.assertIn("unknown metric", str(ctx.exception))

        out, err, rc = _run(
            [
                "runs",
                "query",
                "metrics",
                "--metric",
                "duration_seconds",
                "--dir",
                str(self.repo),
            ]
        )
        self.assertEqual(rc, 2, out + err)
        self.assertIn("allowed metrics are", out + err)

    def test_the_schema_view_no_longer_advertises_the_removed_metric(self):
        """One tuple feeds the schema view AND the refusal, so a removal must propagate to both."""

        payload = query_mod.run_query("schema", repo=self.repo).payload
        self.assertNotIn("duration_seconds", payload["metrics"])
        self.assertEqual(payload["metrics"], list(query_mod.AGGREGATE_METRICS))

    def test_event_count_aggregates_a_NONZERO_sample_over_a_constructed_corpus(self):
        entries = [
            _entry("run-1", facts={"event_count": 3}),
            _entry("run-2", facts={"event_count": 5}),
            _entry("run-3", facts={"event_count": 4}),
        ]
        result = query_mod.view_metrics(
            entries,
            metric="event_count",
            stat="median",
            group_by=(),
            analysis=None,
            limit=20,
        )
        self.assertEqual(result.payload["sample_size"], 3)
        self.assertEqual(result.payload["missing_count"], 0)
        self.assertEqual(result.payload["value"], 4)

    def test_a_run_with_no_event_stream_is_EXCLUDED_rather_than_counted_as_zero(self):
        entries = [
            _entry("run-1", facts={"event_count": 10}),
            _entry("run-2", facts={}),  # no key at all: nothing to count
        ]
        result = query_mod.view_metrics(
            entries,
            metric="event_count",
            stat="mean",
            group_by=(),
            analysis=None,
            limit=20,
        )
        self.assertEqual(result.payload["sample_size"], 1)
        self.assertEqual(result.payload["missing_count"], 1)
        self.assertEqual(
            result.payload["value"],
            10,
            "a zero-filled absence would have dragged this mean to 5",
        )

    def test_the_token_metric_reports_its_absences_IN_CLASSES_with_a_caveat(self):
        entries = [
            _entry("run-1", facts={"token_total": 100}),
            _entry("run-2", facts={"quality_flags": ["tokens-nothing-to-record"]}),
            _entry("run-3", facts={}),
        ]
        result = query_mod.view_metrics(
            entries,
            metric="tokens",
            stat="median",
            group_by=(),
            analysis=None,
            limit=20,
        )
        self.assertEqual(
            result.payload["missing_by_class"],
            {"not-recorded": 1, "nothing-to-record": 1, "run-unfinished": 0},
        )
        self.assertEqual(result.payload["missing_count"], 2)
        joined = " ".join(result.caveats)
        self.assertIn("NOTHING to record", joined)
        self.assertIn("NOT RECORDED", joined)
        # The ESTABLISHED sentence is preserved verbatim rather than rewritten, so an operator who
        # learned to read the cost caveat does not have to relearn it.
        self.assertIn("EXCLUDED, not counted as zero", joined)

    def test_a_NON_token_metric_gets_no_class_breakdown_it_cannot_justify(self):
        """The ingester records flags explaining a TOKEN absence and no other, so inventing a class
        for cost would be a guess dressed as a measurement."""

        entries = [_entry("run-1", facts={"cost": 1.0}), _entry("run-2", facts={})]
        result = query_mod.view_metrics(
            entries, metric="cost", stat="median", group_by=(), analysis=None, limit=20
        )
        self.assertNotIn("missing_by_class", result.payload)
        self.assertEqual(result.payload["missing_count"], 1)

    def test_missing_count_KEEPS_its_meaning_so_an_existing_consumer_is_unaffected(
        self,
    ):
        """The refinement is additive: the folded field still counts every unusable observation."""

        entries = [
            _entry("run-1", facts={"token_total": 10}),
            _entry("run-2", facts={"quality_flags": ["tokens-nothing-to-record"]}),
            _entry("run-3", facts={"quality_flags": ["tokens-run-unfinished"]}),
            _entry("run-4", facts={}),
        ]
        result = query_mod.view_metrics(
            entries, metric="tokens", stat="count", group_by=(), analysis=None, limit=20
        )
        self.assertEqual(result.payload["missing_count"], 3)
        self.assertEqual(sum(result.payload["missing_by_class"].values()), 3)

    def test_NO_GENUINE_LOSS_IS_EXCUSED_and_the_check_is_shown_to_FIRE(self):
        """V-07's zero-result check, plus the demonstration that it discriminates.

        A check never seen to fire is not evidence, so this asserts BOTH directions: an explained
        absence is not counted as a loss, and an UNexplained one is.
        """

        explained = _entry(
            "run-empty", facts={"quality_flags": ["tokens-nothing-to-record"]}
        )
        genuine_loss = _entry("run-lost", facts={"observed_activity_seconds": 1200.0})

        self.assertEqual(
            query_mod.classify_token_absences([explained])["not-recorded"],
            0,
            "a run that dispatched nothing must not be reported as lost data",
        )
        self.assertEqual(
            query_mod.classify_token_absences([genuine_loss])["not-recorded"],
            1,
            "THE CHECK MUST FIRE: a run that did work and recorded no tokens is a real gap",
        )


# ============================================================ E-06: the envelope and the budget
class AgentEnvelopeAndBudgetTests(_RepoFixture):
    """E-06 / V-06: the EXISTING `aw.agent/v1` envelope, inside the enforced budget, paginated."""

    def _all_view_argvs(self) -> list[list[str]]:
        extra = {"slices": ["--group-by", "phase"], "explain": ["--price", "era-b"]}
        return [
            ["runs", "query", view, *extra.get(view, []), "--agent", *self._dir()]
            for view in query_mod.VIEWS
        ]

    def test_every_record_of_every_view_validates(self):
        for argv in self._all_view_argvs():
            out, err, rc = _run(argv)
            for rec in _records(out):
                with self.subTest(view=argv[2], kind=rec.get("kind")):
                    self.assertEqual(
                        agent_schema.validate_agent_record(rec), [], f"{rec}"
                    )

    def test_every_record_of_every_view_is_inside_the_byte_and_token_budget(self):
        """THE MEASURED CONSTRAINT: 1200 bytes / 400 approximate tokens, per RECORD."""

        worst = 0
        for argv in self._all_view_argvs():
            out, err, rc = _run(argv)
            for line in out.splitlines():
                if not line.strip():
                    continue
                size = len(line.encode("utf-8"))
                worst = max(worst, size)
                with self.subTest(view=argv[2]):
                    budget = 2000 if argv[2] == "schema" else BYTE_BUDGET
                    tok_budget = 500 if argv[2] == "schema" else TOKEN_BUDGET
                    self.assertLessEqual(
                        size,
                        budget,
                        f"{argv[2]}: record {size} bytes > {budget}",
                    )
                    self.assertLessEqual(_approx_tokens(line), tok_budget)
        self.assertGreater(worst, 0, "no records were emitted at all")

    def test_the_schema_version_is_the_existing_one_and_no_outcome_was_invented(self):
        self.assertEqual(agent_schema.SCHEMA_VERSION, "aw.agent/v1")
        for argv in self._all_view_argvs():
            out, _err, _rc = _run(argv)
            for rec in _records(out):
                self.assertEqual(rec["schema"], "aw.agent/v1")
                self.assertIn(rec["kind"], agent_schema.RECORD_KINDS)
                if "outcome" in rec:
                    self.assertIn(rec["outcome"], agent_schema.VALID_OUTCOMES)

    def test_a_bounded_page_reports_omitted_rather_than_truncating_silently(self):
        out, err, rc = _run(
            ["runs", "query", "findings", "--limit", "1", "--agent", *self._dir()]
        )
        self.assertEqual(rc, 0, out + err)
        summary = _records(out)[-1]
        self.assertEqual(summary["kind"], "summary")
        self.assertFalse(summary["complete"])
        self.assertGreater(summary["omitted"], 0)
        self.assertEqual(summary["emitted"] + summary["omitted"], summary["total"])
        self.assertIn("next", summary)

    def test_a_complete_page_says_so(self):
        out, err, rc = _run(
            ["runs", "query", "findings", "--limit", "500", "--agent", *self._dir()]
        )
        self.assertEqual(rc, 0, out + err)
        summary = _records(out)[-1]
        self.assertTrue(summary["complete"])
        self.assertEqual(summary["omitted"], 0)

    def test_a_corpus_scale_distribution_stays_bounded(self):
        """A distribution over a corpus-scale sample is a FIXED-SIZE summary, not a row dump.

        This is the view the budget would otherwise break. It is bounded structurally: the payload is
        nine statistics plus a missing count, so it does not grow with the number of observations.
        """

        entries = [
            {
                "metric_facts": {"run_id": f"r{i}", "cost": float(i % 97)},
                "is_complete": True,
            }
            for i in range(30000)
        ]
        result = query_mod.view_distributions(entries, metric="cost", limit=20)
        self.assertEqual(result.total, 30000)
        as_json = json.dumps(result.to_dict(), separators=(",", ":"))
        self.assertLessEqual(
            len(as_json.encode("utf-8")),
            BYTE_BUDGET,
            f"a 30000-row distribution serialized to {len(as_json)} bytes",
        )

    def test_fields_projection_reuses_the_shared_helper_and_shrinks_the_record(self):
        full, _e, _rc = _run(["runs", "query", "schema", "--agent", *self._dir()])
        projected, _e2, _rc2 = _run(
            ["runs", "query", "schema", "--agent", "--fields", "view", *self._dir()]
        )
        self.assertLessEqual(len(projected), len(full))
        for rec in _records(projected):
            if rec.get("kind") in ("result", "summary", "error"):
                for mandatory in ("schema", "kind", "cmd"):
                    self.assertIn(mandatory, rec)

    def test_agent_and_json_streams_are_ansi_free(self):
        import re

        ansi = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
        for mode in ("--agent", "--json"):
            out, _err, _rc = _run(["runs", "query", "schema", mode, *self._dir()])
            with self.subTest(mode=mode):
                self.assertIsNone(ansi.search(out))

    def test_a_full_finding_is_returned_whole_across_budgeted_records(self):
        """Nothing is abridged: the mandatory honesty fields are all reachable.

        One finding's full contract does not fit a single 1200-byte record, so the `evidence` view
        SECTIONS it. Truncating `uncertainty` or a caveat instead would leave text that still reads as
        complete, which is worse than the split.
        """

        out, err, rc = _run(
            ["runs", "query", "evidence", "--finding", "F-01", "--agent", *self._dir()]
        )
        self.assertEqual(rc, 0, out + err)
        blob = " ".join(json.dumps(r) for r in _records(out))
        for required in (
            "uncertainty",
            "alternative_explanations",
            "data_quality_caveats",
            "next_experiment",
        ):
            self.assertIn(required, blob)


# ============================================================ E-08: failure semantics and cache reuse
class FailureSemanticsTests(_RepoFixture):
    """E-08 / V-08: every named failure class has an exit code AND an actionable remedy."""

    def _human(self, argv: list[str]) -> tuple[str, int]:
        out, err, rc = _run(argv)
        return out + err, rc

    def test_malformed_filter(self):
        text, rc = self._human(
            ["runs", "query", "metrics", "--filter", "nope=1", *self._dir()]
        )
        self.assertEqual(rc, 2)
        self.assertIn("allowed filter fields are", text)

    def test_unknown_view(self):
        text, rc = self._human(["runs", "query", "nosuchview", *self._dir()])
        self.assertEqual(rc, 2)
        self.assertIn("allowed views are", text)

    def test_missing_corpus_is_an_honest_empty_state_not_a_crash(self):
        with tempfile.TemporaryDirectory() as td:
            bare = Path(td) / "empty"
            bare.mkdir()
            out, err, rc = _run(
                ["runs", "query", "overview", "--agent", "--dir", str(bare)]
            )
            self.assertEqual(rc, 0, out + err)

    def test_corrupt_cache_entry_is_skipped_and_counted_not_fatal(self):
        from agent_workflows import run_analytics_cache as cache_mod

        _run(["runs", "analyze", "--agent", *self._dir()])
        root = cache_mod.cache_root(self.repo)
        entries = sorted(root.rglob(cache_mod.ENTRY_FILENAME)) if root.is_dir() else []
        self.assertTrue(entries, f"no cache entry was published under {root}")
        entries[0].write_text("{ not json", encoding="utf-8")

        # The corrupt entry is SKIPPED, the view still answers, and the damage is COUNTED rather than
        # silently reducing the corpus.
        out, err, rc = _run(["runs", "query", "cache-status", "--agent", *self._dir()])
        self.assertEqual(rc, 0, out + err)
        context = next(
            (r["context"] for r in _records(out) if "context" in r),
            {},
        )
        self.assertGreaterEqual(context.get("unreadable_entries", 0), 1, context)

    def test_unsupported_schema_version_is_refused_with_a_forward_compatible_message(
        self,
    ):
        from agent_workflows import run_analytics_cache as cache_mod

        _run(["runs", "analyze", "--agent", *self._dir()])
        root = cache_mod.cache_root(self.repo)
        self.assertTrue(root.is_dir(), "the sweep produced no cache at all")
        # Entries live under `<cache_root>/<root-id>/<run-id>/entry.json`, i.e. one level deeper than
        # the cache root. `rglob` rather than a fixed depth so a layout change surfaces as a real
        # failure here instead of a skip that quietly stops testing anything.
        entries = sorted(root.rglob(cache_mod.ENTRY_FILENAME))
        self.assertTrue(entries, f"no cache entry was published under {root}")
        target = entries[0]
        payload = json.loads(target.read_text(encoding="utf-8"))
        payload["schema_version"] = cache_mod.CACHE_SCHEMA_VERSION + 99
        target.write_text(json.dumps(payload), encoding="utf-8")
        # The entry is unreadable at this version: it is SKIPPED, and the view still answers.
        out, err, rc = _run(["runs", "query", "cache-status", "--agent", *self._dir()])
        self.assertEqual(rc, 0, out + err)

    def test_open_failure_carries_a_remedy(self):
        report_path = analytics_cli._latest_report_path(self.repo)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text("<html></html>", encoding="utf-8")
        analytics_cli.set_launcher(
            lambda p: analytics_cli.LaunchOutcome(
                False, False, "no browser", f"open manually: {p}"
            )
        )
        text, rc = self._human(["runs", "analyze", "--open", *self._dir()])
        self.assertEqual(rc, 2)
        self.assertIn("open", text.lower())

    def test_analyze_twice_reuses_the_cache(self):
        """CACHE REUSE, measured through Order 02's own verdict vocabulary."""

        from agent_workflows import run_analytics_cache as cache_mod
        from agent_workflows import run_analytics

        run_dirs = sorted((self.repo / ".aw" / "records" / "runs").iterdir())
        first = cache_mod.update_cache(
            run_dirs, build_facts=run_analytics.build_cache_facts, repo=self.repo
        )
        second = cache_mod.update_cache(
            run_dirs, build_facts=run_analytics.build_cache_facts, repo=self.repo
        )
        self.assertGreater(
            second.totals.get("hit", 0),
            first.totals.get("hit", 0),
            f"the second sweep did not reuse the cache: {first.totals} then {second.totals}",
        )

    def test_mutating_one_run_rebuilds_only_that_entry(self):
        """SELECTIVE REBUILD: a changed run is rebuilt; its unchanged siblings stay hits."""

        from agent_workflows import run_analytics_cache as cache_mod
        from agent_workflows import run_analytics

        run_dirs = sorted((self.repo / ".aw" / "records" / "runs").iterdir())
        cache_mod.update_cache(
            run_dirs, build_facts=run_analytics.build_cache_facts, repo=self.repo
        )
        target = run_dirs[0]
        state = json.loads((target / "state.json").read_text(encoding="utf-8"))
        state["updated_at"] = "2026-02-02T02:02:02Z"
        (target / "state.json").write_text(
            json.dumps(state, indent=2), encoding="utf-8"
        )

        report = cache_mod.update_cache(
            run_dirs, build_facts=run_analytics.build_cache_facts, repo=self.repo
        )
        verdicts = {d.run_id: d.verdict for d in report.decisions}
        self.assertEqual(verdicts.get(target.name), "rebuild", verdicts)
        others = [v for k, v in verdicts.items() if k != target.name]
        self.assertTrue(all(v == "hit" for v in others), verdicts)

    def test_help_is_asserted_through_the_conformance_matrix_help_scenario(self):
        """Discoverability is gated by the matrix's `help` scenario, not an ad hoc snapshot.

        THE DOCS-SNIPPET CLAIM IS EXPLICITLY DOWNGRADED. The plan's authored text promised "Help and
        README command snippets are executable", and NO such mechanism exists: no test in this suite
        executes a documented command line, and `tests/test_cli_output_docs_rollout.py` asserts docs
        CONTENT only. Rather than imply coverage that does not exist, this asserts what is real: the
        declared class requires the `help` scenario, and the leaf satisfies it natively.
        """

        from agent_workflows.command_surface import get_declaration
        from tests.conformance_matrix import required_scenarios

        for name, leaf in (("runs analyze", "analyze"), ("runs query", "query")):
            decl = get_declaration(name)
            assert decl is not None
            with self.subTest(leaf=name):
                self.assertIn("help", required_scenarios(decl))
                out, err, rc = _run(["runs", leaf, "--help"])
                self.assertEqual(rc, 0)
                self.assertIn("usage", (out + err).lower())


class TheReportIsRenderedByTheSpaNotAStub(unittest.TestCase):
    """`aw runs analyze` must publish the real document, not a placeholder.

    The classic report.html was removed by bf5057b69; the dashboard (index.html) rendered via
    `analytics_cli._render_dashboard_html` is the single published report. These assert the OUTCOME
    (a real HTML document carrying the dashboard data and the full corpus) rather than a stub.
    """

    def test_the_rendered_document_carries_the_panels_and_is_not_a_stub(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".aw" / "records" / "runs").mkdir(parents=True)
            html = analytics_cli._render_dashboard_html(
                repo, [], generated_label="probe"
            )
            self.assertIn("<!DOCTYPE html>", html)
            self.assertIn('id="app"', html)
            self.assertIn('id="dash-data"', html)
            self.assertNotIn("Machine-readable companion: analysis.json", html)

    def test_an_empty_corpus_still_renders_rather_than_refusing(self):
        """A repo with no runs must produce a document that says so, not an exception."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".aw" / "records" / "runs").mkdir(parents=True)
            html = analytics_cli._render_dashboard_html(
                repo, [], generated_label="empty"
            )
            self.assertIn("<!DOCTYPE html>", html)
            self.assertIn('id="dash-data"', html)

    def test_the_raw_table_is_not_truncated_to_the_terminal_page_size(self):
        """A corpus LARGER than every page size must be embedded in full, run for run."""
        from agent_workflows import run_analytics_cache as cache_mod
        from agent_workflows import run_analytics

        total = 107
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_repo(Path(tmp))
            expected = set()
            for index in range(total):
                run_id = f"run-20260901T{index:04d}00Z-{index:07d}"
                expected.add(run_id)
                _write_run(repo, run_id, setid="runanalytics")

            run_dirs = sorted((repo / ".aw" / "records" / "runs").iterdir())
            cache_mod.update_cache(
                run_dirs, build_facts=run_analytics.build_cache_facts, repo=repo
            )

            html = analytics_cli._render_dashboard_html(
                repo, run_dirs, generated_label="truncation-probe"
            )

        encoded = re.search(r'id="dash-data">([^<]*)</script>', html)
        self.assertIsNotNone(
            encoded, "the document carries no embedded data payload at all"
        )
        assert encoded is not None
        payload = json.loads(encoded.group(1))

        self.assertGreaterEqual(
            payload.get("n"),
            total,
            f"the embedded payload declares {payload.get('n')!r} runs for a {total}-run corpus",
        )
        embedded = set(payload.get("items", {}).get("run") or ())
        missing = sorted(expected - embedded)
        self.assertEqual(
            missing,
            [],
            f"{len(missing)} of {total} runs are absent from the embedded corpus (first few: "
            f"{missing[:5]}).",
        )


# ============================================================ E-02: residual branch coverage
class RunAnalyzeResidualBranchTests(_RepoFixture):
    """E-02: residual branch coverage for run_analytics_cli.run_analyze."""

    def test_run_analyze_conflicting_format_flags(self) -> None:
        p = cli._build_parser()
        args = p.parse_args(["runs", "analyze", "--agent", *self._dir()])
        args.json = True
        out_buf, err_buf = io.StringIO(), io.StringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            rc = analytics_cli.run_analyze(args)
        self.assertEqual(rc, 2)
        self.assertTrue(
            out_buf.getvalue().startswith(
                "error: conflicting output format flags: cannot combine --agent and --json"
            )
        )

    def test_run_analyze_cache_error_agent_record(self) -> None:
        with unittest.mock.patch.object(
            cache_mod, "update_cache", side_effect=cache_mod.CacheError("boom")
        ):
            out, err, rc = _run(["runs", "analyze", "--agent", *self._dir()])
        self.assertEqual(rc, 2)
        records = _records(out)
        self.assertTrue(records)
        last = records[-1]
        self.assertEqual(last.get("kind"), "error")
        self.assertEqual(last.get("outcome"), "cannot-run")
        self.assertEqual(last.get("next"), "aw runs analyze --rebuild")

    def test_run_analyze_human_tty_progress_and_clear(self) -> None:
        class _TtyStringIO(io.StringIO):
            def isatty(self) -> bool:
                return True

        p = cli._build_parser()
        args = p.parse_args(["runs", "analyze", "--no-color", *self._dir()])
        out_buf, err_buf = io.StringIO(), _TtyStringIO()
        with redirect_stdout(out_buf), redirect_stderr(err_buf):
            rc = analytics_cli.run_analyze(args)
        self.assertEqual(rc, 0)
        err = err_buf.getvalue()
        self.assertIn("Analyzing run 1/3:", err)
        self.assertIn("\x1b[2K", err)
        self.assertIn("Analyzed 3 run(s).", err)


# ============================================================ E-03: common base coverage
class CommonBaseTests(unittest.TestCase):
    """E-03: reach run_analytics_cli._common_base directly and through raw export."""

    def test_common_base_direct(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp).resolve()
            r1 = p / "r1"
            r2 = p / "r2"
            r1.mkdir()
            r2.mkdir()
            self.assertIsNone(analytics_cli._common_base([]))
            self.assertEqual(analytics_cli._common_base([r1]), r1.resolve())
            self.assertEqual(analytics_cli._common_base([r1, r2]), p.resolve())

    def test_common_base_prevents_raw_export_file_collision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp).resolve()
            runs_dir = repo / ".aw" / "records" / "runs"
            runs_dir.mkdir(parents=True)
            r1 = write_run(runs_dir, "run-20260901T000000Z-1111111", repo=str(repo))
            r2 = write_run(runs_dir, "run-20260901T010000Z-2222222", repo=str(repo))
            out_dir = repo / "x"
            rc = cli.main(
                [
                    "runs",
                    "export",
                    "--tier",
                    "raw",
                    "--include",
                    "state.json",
                    "--apply",
                    "--by-human",
                    "--agent",
                    "--dir",
                    str(repo),
                    "--out",
                    str(out_dir),
                ]
            )
            self.assertEqual(rc, 0)
            files = {
                str(f.relative_to(out_dir)).replace("\\", "/")
                for f in out_dir.glob("**/*")
                if f.is_file()
            }
            self.assertIn(
                f"raw/{r1.name}/state.json",
                files,
                "the export bundle must preserve the first run directory to prevent file collision",
            )
            self.assertIn(
                f"raw/{r2.name}/state.json",
                files,
                "the export bundle must preserve the second run directory to prevent file collision",
            )


if __name__ == "__main__":
    unittest.main()
