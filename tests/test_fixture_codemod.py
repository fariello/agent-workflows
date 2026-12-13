"""Behavioral tests for ``tools/fixture_codemod.py`` (IPDs ``96joc-von20`` and ``93rer-tuc90``).

Drives ``tools/fixture_codemod.py`` on copies of fixture modules inside temporary git
repositories cloned with ``tests/support.py`` ``clone_template_git_repo``, asserting on exit
codes, stdout/stderr, JSON reports, and rewritten or untouched file contents. Most runs call
``fixture_codemod.main`` in-process; one rewrite test keeps the subprocess CLI boundary.

Tier split (IPD ``85suh-gof99``): fast in-process rewrite, dry-run, refusal, and mirror
invariants carry a per-test ``@pytest.mark.core``. The ``--apply`` equivalence tests that
spawn nested ``pytest`` runs stay in the thorough tier (``make test-all``, ``aw suite
--thorough``, or an explicit-path run of this file). No test was deleted.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import pytest

from tests import support
from tests.record_builder import RecordBuilder, assert_field
from tools import fixture_codemod

CODEMOD_PATH = Path(__file__).resolve().parent.parent / "tools" / "fixture_codemod.py"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "fixture_codemod"


def _stage_fixture_in_temp_repo(
    base: Path, fixture_name: str, dest_name: str
) -> tuple[Path, Path]:
    """Clone a temporary git repository and copy one fixture into ``tests/``."""
    repo = support.clone_template_git_repo(base / "repo", with_commit=False)
    tests_dir = repo / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    target = tests_dir / dest_name
    target.write_bytes((FIXTURES_DIR / fixture_name).read_bytes())
    return repo, target


def _run_codemod(
    repo: Path, *args: str, subprocess_boundary: bool = False
) -> tuple[subprocess.CompletedProcess[str], dict[str, Any] | None]:
    """Run ``tools/fixture_codemod.py`` inside ``repo``.

    By default this calls ``fixture_codemod.main`` in-process with ``repo`` as the working
    directory (the tool resolves relative paths against ``Path.cwd()``), capturing stdout and
    stderr and mapping ``SystemExit`` to a return code. ``subprocess_boundary=True`` spawns the
    real command line via ``sys.executable`` instead.
    """
    if subprocess_boundary:
        proc = subprocess.run(
            [sys.executable, str(CODEMOD_PATH), *args],
            cwd=str(repo),
            env=support.pinned_env(),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            check=False,
        )
    else:
        old_cwd = os.getcwd()
        out = io.StringIO()
        err = io.StringIO()
        code: Any = None
        try:
            os.chdir(repo)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    code = fixture_codemod.main(list(args))
                except SystemExit as exc:
                    code = exc.code
        finally:
            os.chdir(old_cwd)
        if code is None:
            returncode = 0
        elif isinstance(code, int):
            returncode = code
        else:
            returncode = 1
        proc = subprocess.CompletedProcess(
            args=[str(CODEMOD_PATH), *args],
            returncode=returncode,
            stdout=out.getvalue(),
            stderr=err.getvalue(),
        )
    parsed: dict[str, Any] | None = None
    if "--format" in args:
        idx = args.index("--format")
        if (
            idx + 1 < len(args)
            and args[idx + 1] == "json"
            and proc.returncode == 0
            and proc.stdout.strip()
        ):
            parsed = json.loads(proc.stdout)
    return proc, parsed


class FixtureCodemodRewriteTests(unittest.TestCase):
    """E-04: rewrite cases (a) plain constant, (b) f-string, (c) invalid-input."""

    def test_case_a_plain_constant_rewritten_to_builder_call(self) -> None:
        """Case (a): a plain constant metadata block becomes a RecordBuilder call."""
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td), "plain_constant.py.txt", "test_plain_constant.py"
            )
            rel_target = target.relative_to(repo).as_posix()

            # The one subprocess CLI smoke test: drive the real command line end to end.
            proc, report = _run_codemod(
                repo,
                "--apply",
                "--format",
                "json",
                rel_target,
                subprocess_boundary=True,
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            self.assertIsNotNone(report)
            assert report is not None
            self.assertEqual(report["mode"], "apply")
            self.assertEqual(report["totals"]["sites"], 1)
            self.assertEqual(report["totals"]["rewrites"], 1)
            self.assertEqual(report["totals"]["standard_rewrites"], 1)
            self.assertEqual(report["totals"]["invalid_input_rewrites"], 0)
            self.assertEqual(report["totals"]["refusals"], 0)

            mod = report["modules"][0]
            self.assertTrue(mod["applied"])
            self.assertTrue(mod["changed"])
            self.assertTrue(mod["proof"]["equivalent"])
            self.assertEqual(mod["proof"]["before_hash"], mod["proof"]["after_hash"])
            site = mod["sites"][0]
            self.assertEqual(site["action"], "rewrite")
            self.assertEqual(site["rewrite_class"], "standard")
            self.assertEqual(site["record_type"], "ipd")
            self.assertEqual(site["method"], "plan")

            rewritten = target.read_text(encoding="utf-8")
            self.assertIn("from tests.record_builder import RecordBuilder\n", rewritten)
            self.assertIn("RecordBuilder().plan(", rewritten)
            self.assertIn("title='Plain Constant Plan'", rewritten)
            self.assertIn("id6='pl1001'", rewritten)
            self.assertIn("status='approved'", rewritten)
            self.assertIn("set='demo'", rewritten)
            self.assertIn("order=1", rewritten)
            self.assertIn("text_only=True)", rewritten)
            self.assertNotIn("- Id: pl1001", rewritten)
            self.assertNotIn("- Status: approved", rewritten)
            self.assertIn(
                "# Preserved comment line for byte-preservation checks.", rewritten
            )
            self.assertIn('UNTOUCHED_MARKER = "keep-me-intact"', rewritten)

    def test_case_b_fstring_placeholders_become_keyword_arguments(self) -> None:
        """Case (b): an f-string with field placeholders becomes keyword arguments."""
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td), "fstring_placeholders.py.txt", "test_fstring_placeholders.py"
            )
            rel_target = target.relative_to(repo).as_posix()

            proc, report = _run_codemod(repo, "--apply", "--format", "json", rel_target)

            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            self.assertIsNotNone(report)
            assert report is not None
            self.assertEqual(report["totals"]["sites"], 1)
            self.assertEqual(report["totals"]["rewrites"], 1)
            self.assertEqual(report["totals"]["standard_rewrites"], 1)
            self.assertEqual(report["totals"]["refusals"], 0)

            mod = report["modules"][0]
            self.assertTrue(mod["changed"])
            self.assertTrue(mod["proof"]["equivalent"])
            site = mod["sites"][0]
            self.assertEqual(site["action"], "rewrite")
            self.assertEqual(site["rewrite_class"], "standard")
            self.assertEqual(site["record_type"], "spec")
            self.assertEqual(site["method"], "spec")
            self.assertEqual(site["kwargs"]["id6"], "spec_id")
            self.assertEqual(site["kwargs"]["status"], "status")
            self.assertEqual(site["kwargs"]["title"], 'f"Demo {spec_id}"')

            rewritten = target.read_text(encoding="utf-8")
            self.assertIn("from tests.record_builder import RecordBuilder\n", rewritten)
            self.assertIn(
                'RecordBuilder().spec(title=f"Demo {spec_id}", id6=spec_id, status=status, text_only=True)',
                rewritten,
            )
            self.assertNotIn("- Id: {spec_id}", rewritten)
            self.assertNotIn("- Status: {status}", rewritten)

    def test_case_c_invalid_value_uses_raw_fields_and_invalid_input_class(self) -> None:
        """Case (c): an invalid value routes through raw_fields= and is listed invalid-input."""
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td), "invalid_input.py.txt", "test_invalid_input.py"
            )
            rel_target = target.relative_to(repo).as_posix()

            proc, report = _run_codemod(repo, "--apply", "--format", "json", rel_target)

            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stderr, "")
            self.assertIsNotNone(report)
            assert report is not None
            self.assertEqual(report["totals"]["sites"], 1)
            self.assertEqual(report["totals"]["rewrites"], 1)
            self.assertEqual(report["totals"]["standard_rewrites"], 0)
            self.assertEqual(report["totals"]["invalid_input_rewrites"], 1)
            self.assertEqual(report["totals"]["refusals"], 0)

            mod = report["modules"][0]
            self.assertTrue(mod["changed"])
            self.assertTrue(mod["proof"]["equivalent"])
            site = mod["sites"][0]
            self.assertEqual(site["action"], "rewrite")
            self.assertEqual(site["rewrite_class"], "invalid-input")
            self.assertEqual(site["record_type"], "spec")
            self.assertEqual(site["raw_fields"], {"Status": "'EXECUTED'"})

            rewritten = target.read_text(encoding="utf-8")
            self.assertIn("from tests.record_builder import RecordBuilder\n", rewritten)
            self.assertIn("RecordBuilder().spec(", rewritten)
            self.assertIn("raw_fields={'Status': 'EXECUTED'}", rewritten)
            self.assertIn("text_only=True)", rewritten)
            self.assertNotIn("- Status: EXECUTED", rewritten)


class FixtureCodemodDryRunAndIdempotenceTests(unittest.TestCase):
    """E-08: cases (e) --dry-run writes nothing, (f) second --apply changes nothing."""

    @pytest.mark.core
    def test_case_e_dry_run_writes_nothing(self) -> None:
        """Case (e): --dry-run plans the rewrite and leaves the repository untouched."""
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td), "dry_run_and_idempotence.py.txt", "test_dry_run_fixture.py"
            )
            rel_target = target.relative_to(repo).as_posix()
            before_bytes = target.read_bytes()

            proc_json, report = _run_codemod(
                repo, "--dry-run", "--format", "json", rel_target
            )
            self.assertEqual(proc_json.returncode, 0, proc_json.stderr)
            self.assertEqual(proc_json.stderr, "")
            self.assertIsNotNone(report)
            assert report is not None
            self.assertEqual(report["mode"], "dry-run")
            self.assertEqual(report["totals"]["sites"], 1)
            self.assertEqual(report["totals"]["rewrites"], 1)
            self.assertFalse(report["modules"][0]["applied"])
            self.assertFalse(report["modules"][0]["changed"])
            self.assertEqual(target.read_bytes(), before_bytes)

            proc_table, _ = _run_codemod(
                repo, "--dry-run", "--format", "table", rel_target
            )
            self.assertEqual(proc_table.returncode, 0, proc_table.stderr)
            self.assertEqual(proc_table.stderr, "")
            self.assertIn("rewrite", proc_table.stdout)
            self.assertIn("release (standard)", proc_table.stdout)
            self.assertEqual(target.read_bytes(), before_bytes)

    def test_case_f_second_apply_is_idempotent_and_changes_nothing(self) -> None:
        """Case (f): a second --apply run reports zero rewrites and changes zero bytes."""
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td),
                "dry_run_and_idempotence.py.txt",
                "test_idempotence_fixture.py",
            )
            rel_target = target.relative_to(repo).as_posix()

            first_proc, first_report = _run_codemod(
                repo, "--apply", "--format", "json", rel_target
            )
            self.assertEqual(first_proc.returncode, 0, first_proc.stderr)
            self.assertEqual(first_proc.stderr, "")
            assert first_report is not None
            self.assertEqual(first_report["totals"]["rewrites"], 1, first_report)
            self.assertTrue(first_report["modules"][0]["changed"])
            after_first_bytes = target.read_bytes()

            second_proc, second_report = _run_codemod(
                repo, "--apply", "--format", "json", rel_target
            )
            self.assertEqual(second_proc.returncode, 0, second_proc.stderr)
            self.assertEqual(second_proc.stderr, "")
            assert second_report is not None
            self.assertEqual(second_report["totals"]["sites"], 0)
            self.assertEqual(second_report["totals"]["rewrites"], 0)
            self.assertFalse(second_report["modules"][0]["changed"])
            self.assertEqual(second_report["modules"][0]["proof"]["pytest_runs"], 0)
            self.assertTrue(second_report["modules"][0]["proof"]["equivalent"])
            self.assertEqual(target.read_bytes(), after_first_bytes)


class FixtureCodemodRefusalTests(unittest.TestCase):
    """E-11 and E-12: one fixture and test per static refusal reason code."""

    def _assert_static_refusal(
        self,
        fixture_name: str,
        dest_name: str,
        expected_reason: str,
        expected_disposition: str,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo, target = _stage_fixture_in_temp_repo(
                Path(td), fixture_name, dest_name
            )
            rel_target = target.relative_to(repo).as_posix()
            before_bytes = target.read_bytes()

            dry_proc, dry_report = _run_codemod(
                repo, "--dry-run", "--format", "json", rel_target
            )
            self.assertEqual(dry_proc.returncode, 0, dry_proc.stderr)
            self.assertEqual(dry_proc.stderr, "")
            self.assertIsNotNone(dry_report)
            assert dry_report is not None
            self.assertEqual(dry_report["mode"], "dry-run")
            self.assertEqual(dry_report["totals"]["sites"], 1)
            self.assertEqual(dry_report["totals"]["rewrites"], 0)
            self.assertEqual(dry_report["totals"]["refusals"], 1)
            self.assertEqual(dry_report["totals"]["by_reason"][expected_reason], 1)
            self.assertEqual(
                dry_report["totals"]["by_disposition"][expected_disposition], 1
            )
            dry_mod = dry_report["modules"][0]
            self.assertFalse(dry_mod["applied"])
            self.assertFalse(dry_mod["changed"])
            self.assertEqual(len(dry_mod["sites"]), 1)
            dry_site = dry_mod["sites"][0]
            self.assertEqual(dry_site["action"], "refuse")
            self.assertEqual(dry_site["reason"], expected_reason)
            self.assertEqual(dry_site["disposition"], expected_disposition)
            self.assertEqual(target.read_bytes(), before_bytes)

            apply_proc, apply_report = _run_codemod(
                repo, "--apply", "--format", "json", rel_target
            )
            self.assertEqual(apply_proc.returncode, 0, apply_proc.stderr)
            self.assertEqual(apply_proc.stderr, "")
            self.assertIsNotNone(apply_report)
            assert apply_report is not None
            self.assertEqual(apply_report["mode"], "apply")
            self.assertEqual(apply_report["totals"]["sites"], 1)
            self.assertEqual(apply_report["totals"]["rewrites"], 0)
            self.assertEqual(apply_report["totals"]["refusals"], 1)
            apply_mod = apply_report["modules"][0]
            self.assertTrue(apply_mod["applied"])
            self.assertFalse(apply_mod["changed"])
            self.assertEqual(len(apply_mod["sites"]), 1)
            apply_site = apply_mod["sites"][0]
            self.assertEqual(apply_site["action"], "refuse")
            self.assertEqual(apply_site["reason"], expected_reason)
            self.assertEqual(apply_site["disposition"], expected_disposition)
            self.assertEqual(target.read_bytes(), before_bytes)

    @pytest.mark.core
    def test_refuse_dynamic_construction(self) -> None:
        """E-11: dynamic-construction (hand) leaves the module byte-identical."""
        self._assert_static_refusal(
            "refuse_dynamic_construction.py.txt",
            "test_refuse_dynamic_construction.py",
            "dynamic-construction",
            "hand",
        )

    @pytest.mark.core
    def test_refuse_unsupported_shape(self) -> None:
        """E-11: unsupported-shape (hand) leaves the module byte-identical."""
        self._assert_static_refusal(
            "refuse_unsupported_shape.py.txt",
            "test_refuse_unsupported_shape.py",
            "unsupported-shape",
            "hand",
        )

    @pytest.mark.core
    def test_refuse_legacy_format_subject(self) -> None:
        """E-11: legacy-format subject (legacy-kept) leaves the module byte-identical."""
        self._assert_static_refusal(
            "refuse_legacy_format_subject.py.txt",
            "test_legacy_subject_fixture.py",
            "legacy-format subject",
            "legacy-kept",
        )

    @pytest.mark.core
    def test_refuse_displayed_output_assertion(self) -> None:
        """E-12: displayed-output assertion (legacy-kept) leaves the module byte-identical."""
        self._assert_static_refusal(
            "refuse_displayed_output_assertion.py.txt",
            "test_refuse_displayed_output_assertion.py",
            "displayed-output assertion",
            "legacy-kept",
        )

    @pytest.mark.core
    def test_refuse_setter_byte_assertion(self) -> None:
        """E-12: setter-byte assertion (legacy-kept) leaves the module byte-identical."""
        self._assert_static_refusal(
            "refuse_setter_byte_assertion.py.txt",
            "test_refuse_setter_byte_assertion.py",
            "setter-byte assertion",
            "legacy-kept",
        )

    @pytest.mark.core
    def test_refuse_body_prose(self) -> None:
        """E-12: body prose (legacy-kept) leaves the module byte-identical."""
        self._assert_static_refusal(
            "refuse_body_prose.py.txt",
            "test_refuse_body_prose.py",
            "body prose",
            "legacy-kept",
        )


class FixtureCodemodIpdConcernScopeTests(unittest.TestCase):
    """72qoh-duz54 E-02: preserve IPD Concern and Scope bullets via raw_fields in-process."""

    @pytest.mark.core
    def test_ipd_concern_and_scope_dry_run_and_rendered_sections(self) -> None:
        """Dry-run maps IPD Concern/Scope to raw_fields and RecordBuilder renders body sections."""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "test_ipd_concern_scope.py"
            before_bytes = (FIXTURES_DIR / "ipd_concern_scope.py.txt").read_bytes()
            target.write_bytes(before_bytes)

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = fixture_codemod.main(
                    ["--dry-run", "--format", "json", str(target)]
                )

            self.assertEqual(rc, 0)
            self.assertEqual(target.read_bytes(), before_bytes)

            report = json.loads(buf.getvalue())
            self.assertEqual(report["mode"], "dry-run")
            totals = report["totals"]
            self.assertEqual(totals["sites"], 4)
            self.assertEqual(totals["rewrites"], 3)
            self.assertEqual(totals["standard_rewrites"], 2)
            self.assertEqual(totals["invalid_input_rewrites"], 1)
            self.assertEqual(totals["refusals"], 1)
            self.assertEqual(totals["by_reason"]["unsupported-shape"], 1)

            mod = report["modules"][0]
            self.assertFalse(mod["applied"])
            self.assertFalse(mod["changed"])
            sites = mod["sites"]
            self.assertEqual(len(sites), 4)

            # Site (i): static IPD with Concern and Scope
            site0 = sites[0]
            self.assertEqual(site0["action"], "rewrite")
            self.assertEqual(site0["rewrite_class"], "standard")
            self.assertEqual(site0["record_type"], "ipd")
            self.assertEqual(set(site0["raw_fields"].keys()), {"Concern", "Scope"})
            self.assertEqual(
                site0["raw_fields"]["Concern"],
                "'Static IPD concern text must survive rewrite.'",
            )
            self.assertEqual(
                site0["raw_fields"]["Scope"],
                "'IN: fixture_codemod only. OUT: builder.'",
            )

            # Site (ii): lowercase mixed f-string Concern and single-placeholder Scope
            site1 = sites[1]
            self.assertEqual(site1["action"], "rewrite")
            self.assertEqual(site1["rewrite_class"], "standard")
            self.assertEqual(site1["record_type"], "ipd")
            self.assertEqual(set(site1["raw_fields"].keys()), {"Concern", "Scope"})
            self.assertEqual(
                site1["raw_fields"]["Concern"],
                'f"Lowercase concern for {tag}."',
            )
            self.assertEqual(site1["raw_fields"]["Scope"], "scope_var")

            # Site (iii): invalid sibling Status coexists with Concern
            site2 = sites[2]
            self.assertEqual(site2["action"], "rewrite")
            self.assertEqual(site2["rewrite_class"], "invalid-input")
            self.assertEqual(site2["record_type"], "ipd")
            self.assertEqual(set(site2["raw_fields"].keys()), {"Status", "Concern"})
            self.assertEqual(site2["raw_fields"]["Status"], "'EXECUTED'")
            self.assertEqual(
                site2["raw_fields"]["Concern"],
                "'Concern coexists with invalid status.'",
            )

            # Site (iv): non-IPD spec carrying Concern is refused unsupported-shape
            site3 = sites[3]
            self.assertEqual(site3["action"], "refuse")
            self.assertEqual(site3["reason"], "unsupported-shape")
            self.assertEqual(site3["disposition"], "hand")
            self.assertIn(
                "unknown field 'Concern' for record type 'spec'", site3["detail"]
            )

            # Evaluate site (i)'s static replacement in an isolated dict and verify sections.
            replacement = site0["replacement"]
            self.assertIsNotNone(replacement)
            assert isinstance(replacement, str)
            rendered = eval(
                replacement, {"__builtins__": {}, "RecordBuilder": RecordBuilder}
            )
            self.assertIsInstance(rendered, str)
            concern_section = (
                "## Concern\n\nStatic IPD concern text must survive rewrite."
            )
            scope_section = "## Scope\n\nIN: fixture_codemod only. OUT: builder."
            self.assertIn(concern_section, rendered)
            self.assertIn(scope_section, rendered)
            self.assertIn("## Goal", rendered)
            self.assertLess(rendered.index(concern_section), rendered.index("## Goal"))
            self.assertLess(rendered.index(scope_section), rendered.index("## Goal"))
            self.assertNotIn("- Concern:", rendered)
            self.assertNotIn("- Scope:", rendered)


class FixtureCodemodBacklogPromptH1TitleTests(unittest.TestCase):
    """37yov-xey14 E-05: map H1 heading titles on backlog and prompt fixtures in-process."""

    def _analyze_probe(
        self, source: str, filename: str = "test_probe.py"
    ) -> list[fixture_codemod.SiteResult]:
        with tempfile.TemporaryDirectory() as td:
            probe = Path(td) / filename
            probe.write_text(source, encoding="utf-8")
            result, _, _ = fixture_codemod.analyze_module(probe)
            return result.sites

    def _eval_replacement(
        self, replacement: str | None, extra_ns: dict[str, Any] | None = None
    ) -> str:
        self.assertIsNotNone(replacement)
        assert isinstance(replacement, str)
        ns: dict[str, Any] = {
            "__builtins__": {"str": str, "format": format},
            "RecordBuilder": RecordBuilder,
        }
        if extra_ns:
            ns.update(extra_ns)
        rendered = eval(replacement, ns)
        self.assertIsInstance(rendered, str)
        assert isinstance(rendered, str)
        return rendered

    @pytest.mark.core
    def test_backlog_h1_variants_map_to_summary_and_persist_in_log(self) -> None:
        """E-05(a): Backlog H1 prefixes map to summary and persist to meta/<id6>.jsonl."""
        source = (
            "def test_backlog_variants():\n"
            '    a = "# Backlog: Fix parser crash\\n\\n- Id: bkl101\\n- Status: open\\n"\n'
            '    b = "# Backlog Item Track cache lag\\n\\n- Id: bkl102\\n- Status: open\\n"\n'
            '    c = "# Backlog Prune stale locks\\n\\n- Id: bkl103\\n- Status: open\\n"\n'
            "    return a, b, c\n"
        )
        sites = self._analyze_probe(source)
        self.assertEqual(len(sites), 3)
        expected = [
            ("bkl101", "Fix parser crash"),
            ("bkl102", "Track cache lag"),
            ("bkl103", "Prune stale locks"),
        ]
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            for site, (id6, title) in zip(sites, expected):
                self.assertEqual(site.action, "rewrite")
                self.assertEqual(site.rewrite_class, "standard")
                self.assertEqual(site.record_type, "backlog")
                self.assertEqual(site.kwargs["summary"], repr(title))
                rendered = self._eval_replacement(site.replacement)
                self.assertIn(f"id: {id6}", rendered)
                record_path = RecordBuilder(repo).backlog(
                    id6=id6, status="open", summary=title
                )
                assert_field(record_path, "summary", title)

    @pytest.mark.core
    def test_backlog_explicit_summary_and_titleless_headings(self) -> None:
        """E-05(b)-(c): explicit - Summary: wins over H1; titleless headings leave summary unset."""
        source = (
            "def test_backlog_precedence_and_titleless():\n"
            "    explicit = (\n"
            '        "# Backlog: Heading Title\\n\\n"\n'
            '        "- Id: bkl201\\n"\n'
            '        "- Status: open\\n"\n'
            '        "- Summary: Explicit Bullet Summary\\n"\n'
            "    )\n"
            '    bare = "# Backlog\\n\\n- Id: bkl202\\n- Status: open\\n"\n'
            '    bare_item = "# Backlog item\\n\\n- Id: bkl203\\n- Status: open\\n"\n'
            "    return explicit, bare, bare_item\n"
        )
        sites = self._analyze_probe(source)
        self.assertEqual(len(sites), 3)

        self.assertEqual(sites[0].action, "rewrite")
        self.assertEqual(sites[0].rewrite_class, "standard")
        self.assertEqual(sites[0].kwargs["summary"], "'Explicit Bullet Summary'")

        for site in sites[1:]:
            self.assertEqual(site.action, "rewrite")
            self.assertEqual(site.rewrite_class, "standard")
            self.assertNotIn("summary", site.kwargs)

    @pytest.mark.core
    def test_path_inferred_arbitrary_h1_on_backlog_and_prompt(self) -> None:
        """E-05(d): path-inferred backlog and prompt H1 headings map title and preserve prompt H1."""
        source = (
            "def test_path_inferred(repo):\n"
            '    bpath = repo / ".aw" / "records" / "backlog" / "open" / "item.backlog.md"\n'
            '    bpath.write_text("# Fix login timeout\\n\\n- Id: bkl301\\n- Status: open\\n")\n'
            '    ppath = repo / ".aw" / "records" / "prompts" / "pending" / "item.prompt.md"\n'
            '    ppath.write_text("# Audit cache parity\\n\\n- Id: prm301\\n- Status: pending\\n")\n'
        )
        sites = self._analyze_probe(source)
        self.assertEqual(len(sites), 2)

        b_site, p_site = sites
        self.assertEqual(b_site.action, "rewrite")
        self.assertEqual(b_site.rewrite_class, "standard")
        self.assertEqual(b_site.record_type, "backlog")
        self.assertEqual(b_site.kwargs["summary"], "'Fix login timeout'")
        self._eval_replacement(b_site.replacement)

        self.assertEqual(p_site.action, "rewrite")
        self.assertEqual(p_site.rewrite_class, "standard")
        self.assertEqual(p_site.record_type, "prompt")
        self.assertEqual(p_site.kwargs["short_description"], "'Audit cache parity'")
        self.assertEqual(p_site.kwargs["body"], "'# Audit cache parity'")
        rendered_prompt = self._eval_replacement(p_site.replacement)
        self.assertIn("# Audit cache parity", rendered_prompt)
        self.assertNotIn("# Prompt:", rendered_prompt)
        self.assertNotIn("Prompt body.", rendered_prompt)

    @pytest.mark.core
    def test_prompt_h1_without_and_with_body_precedence_titleless_and_comment(
        self,
    ) -> None:
        """E-05(e)-(h): prompt H1 mapping, body preservation, precedence, titleless, and comment dialect."""
        source = (
            "def test_prompt_cases():\n"
            '    no_body = "# Prompt: Release Audit\\n\\n- Id: prm401\\n- Status: pending\\n"\n'
            "    with_body = (\n"
            '        "# Prompt: Security Sweep\\n\\n"\n'
            '        "- Id: prm402\\n"\n'
            '        "- Status: reviewed\\n\\n"\n'
            '        "## Prompt\\n\\nCheck egress paths.\\n"\n'
            "    )\n"
            "    explicit = (\n"
            '        "# Prompt: Heading Prompt Title\\n\\n"\n'
            '        "- Id: prm403\\n"\n'
            '        "- Status: pending\\n"\n'
            '        "- Short-Description: Explicit Short Desc\\n"\n'
            "    )\n"
            "    titleless = (\n"
            '        "# Prompt\\n\\n"\n'
            '        "- Id: prm404\\n"\n'
            '        "- Status: pending\\n\\n"\n'
            '        "## Prompt\\n\\nUnprefixed body.\\n"\n'
            "    )\n"
            "    comment = (\n"
            '        "<!-- aw-prompt: id: prm405 | status: pending -->\\n\\n"\n'
            '        "# Comment Dialect Heading\\n\\n"\n'
            '        "Body stays intact.\\n"\n'
            "    )\n"
            "    return no_body, with_body, explicit, titleless, comment\n"
        )
        sites = self._analyze_probe(source)
        self.assertEqual(len(sites), 5)

        no_body, with_body, explicit, titleless, comment = sites

        # (e) without ## section
        self.assertEqual(no_body.action, "rewrite")
        self.assertEqual(no_body.rewrite_class, "standard")
        self.assertEqual(no_body.kwargs["short_description"], "'Release Audit'")
        self.assertEqual(no_body.kwargs["body"], "'# Prompt: Release Audit'")
        rendered_no_body = self._eval_replacement(no_body.replacement)
        self.assertIn("# Prompt: Release Audit", rendered_no_body)
        self.assertNotIn("Prompt body.", rendered_no_body)

        # (e) with ## Prompt body and invalid Status: reviewed
        self.assertEqual(with_body.action, "rewrite")
        self.assertEqual(with_body.rewrite_class, "invalid-input")
        self.assertEqual(with_body.kwargs["short_description"], "'Security Sweep'")
        self.assertEqual(with_body.raw_fields, {"Status": "'reviewed'"})
        rendered_with_body = self._eval_replacement(with_body.replacement)
        self.assertIn(
            "# Prompt: Security Sweep\n\n## Prompt\n\nCheck egress paths.",
            rendered_with_body,
        )

        # (f) explicit - Short-Description: wins over H1
        self.assertEqual(explicit.action, "rewrite")
        self.assertEqual(explicit.rewrite_class, "standard")
        self.assertEqual(explicit.kwargs["short_description"], "'Explicit Short Desc'")

        # (g) titleless # Prompt leaves short_description unset and body unprefixed
        self.assertEqual(titleless.action, "rewrite")
        self.assertEqual(titleless.rewrite_class, "standard")
        self.assertNotIn("short_description", titleless.kwargs)
        rendered_titleless = self._eval_replacement(titleless.replacement)
        self.assertIn("## Prompt\n\nUnprefixed body.", rendered_titleless)
        self.assertNotIn("# Prompt\n\n## Prompt", rendered_titleless)

        # (h) comment-dialect prompt keeps post-comment H1 once in body, not short_description
        self.assertEqual(comment.action, "rewrite")
        self.assertEqual(comment.rewrite_class, "standard")
        self.assertNotIn("short_description", comment.kwargs)
        rendered_comment = self._eval_replacement(comment.replacement)
        self.assertEqual(rendered_comment.count("# Comment Dialect Heading"), 1)
        self.assertIn("Body stays intact.", rendered_comment)

    @pytest.mark.core
    def test_fstring_mixed_bare_placeholder_and_unsupported_conversion(self) -> None:
        """E-05(i)-(k): mixed f-strings, bare non-str placeholders, and unsupported conversion."""
        source = (
            "def test_fstring_titles():\n"
            '    tag = "alpha"\n'
            "    idx = 1\n"
            '    b_mixed = f"# Backlog: Fix {tag} drift\\n\\n- Id: bkl501\\n- Status: open\\n"\n'
            '    p_mixed_no_body = f"# Prompt: Check {tag}\\n\\n- Id: prm501\\n- Status: pending\\n"\n'
            "    p_mixed_body = (\n"
            '        f"# Prompt: Audit {tag}\\n\\n"\n'
            '        "- Id: prm502\\n"\n'
            '        "- Status: pending\\n\\n"\n'
            '        "## Prompt\\n\\nInspect logs.\\n"\n'
            "    )\n"
            '    b_bare = f"# Backlog Item {idx}\\n\\n- Id: bkl001\\n- Status: open\\n"\n'
            '    b_fmt = f"# Backlog Item {idx:02d}\\n\\n- Id: bkl002\\n- Status: open\\n"\n'
            '    b_bad = f"# Backlog: {tag!r}\\n\\n- Id: bkl503\\n- Status: open\\n"\n'
            "    return b_mixed, p_mixed_no_body, p_mixed_body, b_bare, b_fmt, b_bad\n"
        )
        sites = self._analyze_probe(source)
        self.assertEqual(len(sites), 6)

        b_mixed, p_mixed_no_body, p_mixed_body, b_bare, b_fmt, b_bad = sites

        # (i) mixed f-string titles on backlog and prompt (without and with ## body)
        self.assertEqual(b_mixed.action, "rewrite")
        self.assertEqual(b_mixed.kwargs["summary"], 'f"Fix {tag} drift"')
        self._eval_replacement(b_mixed.replacement, {"tag": "alpha"})

        self.assertEqual(p_mixed_no_body.action, "rewrite")
        self.assertEqual(p_mixed_no_body.kwargs["short_description"], 'f"Check {tag}"')
        self.assertEqual(p_mixed_no_body.kwargs["body"], 'f"# Prompt: Check {tag}"')
        rendered_p_no_body = self._eval_replacement(
            p_mixed_no_body.replacement, {"tag": "alpha"}
        )
        self.assertIn("# Prompt: Check alpha", rendered_p_no_body)
        self.assertNotIn("Prompt body.", rendered_p_no_body)

        self.assertEqual(p_mixed_body.action, "rewrite")
        self.assertEqual(p_mixed_body.kwargs["short_description"], 'f"Audit {tag}"')
        rendered_p_body = self._eval_replacement(
            p_mixed_body.replacement, {"tag": "alpha"}
        )
        self.assertIn(
            "# Prompt: Audit alpha\n\n## Prompt\n\nInspect logs.", rendered_p_body
        )

        # (j) bare non-str placeholders emit str(...) / format(...) and persist string summary
        self.assertEqual(b_bare.action, "rewrite")
        self.assertEqual(b_bare.kwargs["summary"], "str(idx)")
        self._eval_replacement(b_bare.replacement, {"idx": 1})

        self.assertEqual(b_fmt.action, "rewrite")
        self.assertEqual(b_fmt.kwargs["summary"], "format(idx, '02d')")
        self._eval_replacement(b_fmt.replacement, {"idx": 1})

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            p1 = RecordBuilder(repo).backlog(
                id6="bkl001", status="open", summary=str(1)
            )
            assert_field(p1, "summary", "1")
            p2 = RecordBuilder(repo).backlog(
                id6="bkl002", status="open", summary=format(1, "02d")
            )
            assert_field(p2, "summary", "01")

        # (k) unsupported conversion refuses as dynamic-construction
        self.assertEqual(b_bad.action, "refuse")
        self.assertEqual(b_bad.reason, "dynamic-construction")
        self.assertEqual(b_bad.disposition, "hand")


class FixtureCodemodBodyKwargAndAnnAssignTests(unittest.TestCase):
    """39vuq-duf77 E-02: distinguish full record literals from body prose on body= and track AnnAssign."""

    def _analyze_probe(
        self, source: str, filename: str = "test_body_kwarg_probe.py"
    ) -> tuple[fixture_codemod.ModuleResult, str, Any]:
        with tempfile.TemporaryDirectory() as td:
            probe = Path(td) / filename
            probe.write_text(source, encoding="utf-8")
            return fixture_codemod.analyze_module(probe)

    @pytest.mark.core
    def test_case_a_body_kwarg_full_record_literals_rewrite(self) -> None:
        """Full record literals passed via body= rewrite across H1, YAML, prompt, and review shapes."""
        source = (
            "import textwrap\n\n"
            "def _helper(*, body: str) -> str:\n"
            "    return body\n\n"
            "def test_body_kwarg_full_records() -> None:\n"
            '    tag = "alpha"\n'
            '    _helper(body="# IPD: Static Plan\\n\\n- Id: bk2001\\n- Status: draft\\n")\n'
            '    _helper(body=f"# IPD: Dynamic {tag}\\n\\n- Id: bk2002\\n- Status: draft\\n")\n'
            "    _helper(\n"
            '        body=textwrap.dedent("""\\\n'
            "            # IPD: Dedented Plan\n\n"
            "            - Id: bk2003\n"
            "            - Status: approved\n"
            '        """)\n'
            "    )\n"
            '    _helper(body="# IPD: Bad Status\\n\\n- Id: bk2004\\n- Status: frobnicated\\n")\n'
            '    _helper(body="# Spec: Body Spec\\n\\n- Id: sp2005\\n- Status: draft\\n")\n'
            "    _helper(\n"
            '        body="---\\nid: rs2006\\nstatus: active\\nkind: findings\\n---\\n\\n# Notes\\n"\n'
            "    )\n"
            "    _helper(\n"
            '        body="<!-- aw-prompt: id: pr2007 | status: pending -->\\n\\n# Prompt Body\\n"\n'
            "    )\n"
            "    _helper(\n"
            '        body="- Subject-Id: bk2001\\n- Subject-Type: ipd\\n- Verdict: APPROVE\\n"\n'
            "    )\n"
            "    _helper(\n"
            '        body="- Subject-Id: bk2002\\n- Verdict: APPROVE\\n"\n'
            "    )\n"
        )
        result, src, tree = self._analyze_probe(source)
        self.assertEqual(len(result.sites), 9)
        expected = [
            ("ipd", "standard"),
            ("ipd", "standard"),
            ("ipd", "standard"),
            ("ipd", "invalid-input"),
            ("spec", "standard"),
            ("research", "standard"),
            ("prompt", "standard"),
            ("review", "standard"),
            ("review", "standard"),
        ]
        for site, (rec_type, rw_class) in zip(result.sites, expected):
            self.assertEqual(site.action, "rewrite", site)
            self.assertEqual(site.record_type, rec_type, site)
            self.assertEqual(site.rewrite_class, rw_class, site)

        self.assertEqual(result.sites[3].raw_fields, {"Status": "'frobnicated'"})
        rewritten = fixture_codemod.apply_rewrites_to_source(src, tree, result.sites)
        self.assertIn("from tests.record_builder import RecordBuilder\n", rewritten)
        self.assertIn("body=RecordBuilder().plan(", rewritten)
        self.assertIn("body=RecordBuilder().spec(", rewritten)
        self.assertIn("body=RecordBuilder().research(", rewritten)
        self.assertIn("body=RecordBuilder().prompt(", rewritten)
        self.assertIn("body=RecordBuilder().review(", rewritten)
        self.assertIn("raw_fields={'Status': 'frobnicated'}", rewritten)

    @pytest.mark.core
    def test_case_b_body_kwarg_unmappable_full_records_refuse_as_hand(self) -> None:
        """Heading-less full records and unknown-field IPDs via body= refuse as unsupported-shape (hand)."""
        source = (
            "def _helper(*, body: str) -> str:\n"
            "    return body\n\n"
            "def test_body_kwarg_hand_refusals() -> None:\n"
            '    _helper(body="- Id: bk3001\\n- Status: draft\\n")\n'
            '    _helper(body="- Status: draft\\n- Priority: high\\n")\n'
            '    _helper(body="# IPD: Unknown Field\\n\\n- Id: bk3002\\n- Status: draft\\n- Mystery: yes\\n")\n'
        )
        result, _, _ = self._analyze_probe(source)
        self.assertEqual(len(result.sites), 3)
        for site in result.sites:
            self.assertEqual(site.action, "refuse", site)
            self.assertEqual(site.reason, "unsupported-shape", site)
            self.assertEqual(site.disposition, "hand", site)

    @pytest.mark.core
    def test_case_c_open_questions_and_body_prose_remain_legacy_kept(self) -> None:
        """open_questions= and non-record body= fragments stay classified as body prose (legacy-kept)."""
        source = (
            "def _helper(*, body: str = '', open_questions: str = '') -> tuple[str, str]:\n"
            "    return body, open_questions\n\n"
            "def test_kept_body_prose_cases() -> None:\n"
            '    _helper(open_questions="- Status: open\\n")\n'
            '    _helper(open_questions="# IPD: In OQ\\n\\n- Id: bk4001\\n- Status: draft\\n")\n'
            '    _helper(body="## Notes\\n\\n- Id: ext123\\n")\n'
            '    _helper(body="## Workflow history\\n\\n- 2026-01-01 draft: created\\n")\n'
            '    _helper(body="# Quoting Report\\n\\nReviewing...\\n- Id: aaaaaa\\n")\n'
            '    _helper(body="# Spec: Quoted\\n\\nProse before bullet:\\n- Id: ffffff\\n")\n'
            '    _helper(body="- Status: open\\n- Finding: F-001\\n")\n'
            '    _helper(body="Example:\\n\\n```md\\n<!-- aw-prompt: id: pr4001 | status: pending -->\\n```\\n")\n'
            '    _helper(body="```md\\n<!-- aw-prompt: id: pr4002 | status: pending -->\\n```\\n")\n'
        )
        result, _, _ = self._analyze_probe(source)
        self.assertEqual(len(result.sites), 9)
        for site in result.sites:
            self.assertEqual(site.action, "refuse", site)
            self.assertEqual(site.reason, "body prose", site)
            self.assertEqual(site.disposition, "legacy-kept", site)

    @pytest.mark.core
    def test_case_d_annassign_record_builder_calls_are_skipped(self) -> None:
        """RecordBuilder variables bound via AnnAssign are skipped even with F-01 literals inside."""
        source = (
            "from tests.record_builder import RecordBuilder\n\n"
            "def test_local_annassign_builder() -> None:\n"
            "    rb: RecordBuilder = RecordBuilder()\n"
            '    rb.plan(body="# IPD: x\\n\\n- Id: aaaaaa\\n- Status: draft\\n", text_only=True)\n\n'
            "class AttrAnnAssignHelper:\n"
            "    def run(self) -> None:\n"
            "        self.rb: RecordBuilder = RecordBuilder()\n"
            '        self.rb.plan(body="# IPD: y\\n\\n- Id: bbbbbb\\n- Status: draft\\n", text_only=True)\n'
        )
        result, _, _ = self._analyze_probe(source)
        self.assertEqual(result.totals()["sites"], 0)
        self.assertEqual(result.sites, [])

    @pytest.mark.core
    def test_dry_run_cli_json_on_body_kwarg_fixture(self) -> None:
        """In-process main(--dry-run --format json) classifies body_kwarg_full_record.py.txt cleanly."""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "test_body_kwarg_full_record.py"
            before_bytes = (FIXTURES_DIR / "body_kwarg_full_record.py.txt").read_bytes()
            target.write_bytes(before_bytes)

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = fixture_codemod.main(
                    ["--dry-run", "--format", "json", str(target)]
                )

            self.assertEqual(rc, 0)
            self.assertEqual(target.read_bytes(), before_bytes)
            report = json.loads(buf.getvalue())
            self.assertEqual(report["mode"], "dry-run")
            totals = report["totals"]
            self.assertEqual(totals["sites"], 3)
            self.assertEqual(totals["rewrites"], 2)
            self.assertEqual(totals["standard_rewrites"], 1)
            self.assertEqual(totals["invalid_input_rewrites"], 1)
            self.assertEqual(totals["refusals"], 1)
            self.assertEqual(totals["by_reason"]["body prose"], 1)
            self.assertEqual(totals["by_disposition"]["legacy-kept"], 1)


class FixtureCodemodMirrorAndLegacyRecordTests(unittest.TestCase):
    """48dah-yox82 E-02: two-key/one-key YAML mirrors stay ignored and legacy_record refuses."""

    def _run_dry_run_json(
        self, source: str, filename: str
    ) -> tuple[int, dict[str, Any], bytes, bytes]:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / filename
            target.write_text(source, encoding="utf-8")
            before_bytes = target.read_bytes()

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = fixture_codemod.main(
                    ["--dry-run", "--format", "json", str(target)]
                )

            after_bytes = target.read_bytes()
            report = json.loads(buf.getvalue())
            return rc, report, before_bytes, after_bytes

    @pytest.mark.core
    def test_two_key_and_one_key_yaml_mirrors_ignored_under_dry_run(self) -> None:
        """Two-key and one-key log-format YAML mirrors produce zero sites under --dry-run."""
        source = (
            "def test_mirror_literals() -> tuple[str, ...]:\n"
            '    id6 = "mv0001"\n'
            '    static_two_key = "---\\nid: mr0001\\nstatus: draft\\n---\\n# IPD: Static\\n"\n'
            '    fstring_two_key = f"---\\nid: {id6}\\nstatus: approved\\n---\\n# Move Plan\\n"\n'
            '    reversed_two_key = "---\\nstatus: approved\\nid: rv0001\\n---\\n# Reversed\\n"\n'
            '    one_key = "---\\nid: wk0001\\n---\\n# Walkthrough\\n"\n'
            "    body_keys_after_close = (\n"
            '        "---\\n"\n'
            '        "id: bd0001\\n"\n'
            '        "status: draft\\n"\n'
            '        "---\\n"\n'
            '        "# Body Mirror\\n\\n"\n'
            '        "kind: findings\\n"\n'
            '        "topic: [cli]\\n"\n'
            '        "---\\n"\n'
            '        "Trailing section.\\n"\n'
            "    )\n"
            "    return (\n"
            "        static_two_key,\n"
            "        fstring_two_key,\n"
            "        reversed_two_key,\n"
            "        one_key,\n"
            "        body_keys_after_close,\n"
            "    )\n"
        )
        rc, report, before_bytes, after_bytes = self._run_dry_run_json(
            source, "test_mirror_probe.py"
        )
        self.assertEqual(rc, 0)
        self.assertEqual(after_bytes, before_bytes)
        self.assertEqual(report["mode"], "dry-run")
        totals = report["totals"]
        self.assertEqual(totals["sites"], 0)
        self.assertEqual(totals["rewrites"], 0)
        self.assertEqual(totals["refusals"], 0)

    @pytest.mark.core
    def test_genuine_legacy_research_yaml_fixtures_still_plan_research_rewrites(
        self,
    ) -> None:
        """Legacy research YAML blocks with kind, outcome, topic, or consumed-by still plan research rewrites."""
        source = (
            "def test_research_yaml_literals() -> tuple[str, ...]:\n"
            '    rid = "rs1002"\n'
            '    kind_first = "---\\nkind: findings\\nid: rs1001\\n---\\n# Kind First\\n"\n'
            '    static_kind = "---\\nid: rs1002\\nstatus: active\\nkind: findings\\n---\\n# Static Kind\\n"\n'
            '    fstring_kind = f"---\\nid: {rid}\\nstatus: active\\nkind: findings\\n---\\n# Fstring Kind\\n"\n'
            '    with_outcome = "---\\nid: rs1003\\noutcome: decided\\n---\\n# With Outcome\\n"\n'
            '    with_topic = "---\\nid: rs1004\\ntopic: cli\\n---\\n# With Topic\\n"\n'
            '    with_consumed = "---\\nid: rs1005\\nconsumed-by: pl0001\\n---\\n# With Consumed\\n"\n'
            "    return (\n"
            "        kind_first,\n"
            "        static_kind,\n"
            "        fstring_kind,\n"
            "        with_outcome,\n"
            "        with_topic,\n"
            "        with_consumed,\n"
            "    )\n"
        )
        rc, report, before_bytes, after_bytes = self._run_dry_run_json(
            source, "test_research_yaml_probe.py"
        )
        self.assertEqual(rc, 0)
        self.assertEqual(after_bytes, before_bytes)
        self.assertEqual(report["mode"], "dry-run")
        totals = report["totals"]
        self.assertEqual(totals["sites"], 6)
        self.assertEqual(totals["rewrites"], 6)
        self.assertEqual(totals["refusals"], 0)
        sites = report["modules"][0]["sites"]
        self.assertEqual(len(sites), 6)
        for site in sites:
            self.assertEqual(site["action"], "rewrite", site)
            self.assertEqual(site["record_type"], "research", site)
            self.assertEqual(site["method"], "research", site)

    @pytest.mark.core
    def test_legacy_record_functions_refuse_as_legacy_format_subject(self) -> None:
        """Functions naming legacy_record or legacy_records refuse as legacy-format subject (legacy-kept)."""
        source = (
            "def test_legacy_record_refuses_with_migrate_metadata_exit_two() -> str:\n"
            '    return "# IPD: Legacy Plan\\n\\n- Id: lg0001\\n- Status: approved\\n- Set: lgset\\n- Order: 01\\n"\n\n'
            "def test_project_json_skipped_when_legacy_records_present() -> str:\n"
            '    return "# IPD: Legacy Plan\\n\\n- Id: lg0001\\n- Status: approved\\n- Set: lgset\\n- Order: 01\\n"\n'
        )
        rc, report, before_bytes, after_bytes = self._run_dry_run_json(
            source, "test_repair_cli_probe.py"
        )
        self.assertEqual(rc, 0)
        self.assertEqual(after_bytes, before_bytes)
        self.assertEqual(report["mode"], "dry-run")
        totals = report["totals"]
        self.assertEqual(totals["sites"], 2)
        self.assertEqual(totals["rewrites"], 0)
        self.assertEqual(totals["refusals"], 2)
        self.assertEqual(totals["by_reason"]["legacy-format subject"], 2)
        self.assertEqual(totals["by_disposition"]["legacy-kept"], 2)

    @pytest.mark.core
    def test_combined_meta_repair_cli_fixture_shape_under_dry_run(self) -> None:
        """Combined test_meta_repair_cli.py shape yields 1 legacy-format subject refusal and 0 rewrites."""
        source = (
            "def _build_stale_mirror_fixture() -> str:\n"
            '    id6 = "mr0001"\n'
            '    return f"---\\nid: {id6}\\nstatus: draft\\n---\\n# IPD: Mirror repair fixture\\n\\nBody text.\\n"\n\n'
            "def test_move_repair_completes_pending_move_without_new_event() -> str:\n"
            '    id6 = "mv0001"\n'
            '    return f"---\\nid: {id6}\\nstatus: approved\\n---\\n# Move Plan\\n\\nBody.\\n"\n\n'
            "def test_diverged_tail_requires_confirm_and_prints_field_changes() -> str:\n"
            '    id6 = "dv0001"\n'
            '    return f"---\\nid: {id6}\\nstatus: draft\\n---\\n# Diverged Plan\\n\\nBody.\\n"\n\n'
            "def test_legacy_record_reports_nothing_to_repair() -> str:\n"
            '    return "# IPD: Legacy Plan\\n\\n- Id: lg0001\\n- Status: approved\\n- Set: lgset\\n- Order: 01\\n"\n'
        )
        rc, report, before_bytes, after_bytes = self._run_dry_run_json(
            source, "test_combined_repair_probe.py"
        )
        self.assertEqual(rc, 0)
        self.assertEqual(after_bytes, before_bytes)
        self.assertEqual(report["mode"], "dry-run")
        totals = report["totals"]
        self.assertEqual(totals["sites"], 1)
        self.assertEqual(totals["rewrites"], 0)
        self.assertEqual(totals["refusals"], 1)
        self.assertEqual(totals["by_reason"]["legacy-format subject"], 1)
        self.assertEqual(totals["by_disposition"]["legacy-kept"], 1)


if __name__ == "__main__":
    unittest.main()
