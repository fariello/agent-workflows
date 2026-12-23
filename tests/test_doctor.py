"""Tests for awdoctor Order 03: `aw doctor` deep repo inspector (composes existing signals)."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import types
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_core as core
from agent_workflows import check_engine
from agent_workflows import cli
from agent_workflows import completion
from agent_workflows import doctor
from agent_workflows import engine, versioning
from tests.record_builder import RecordBuilder


def _git(root, *args):
    subprocess.run(["git", *args], cwd=str(root), check=True, capture_output=True)


class DoctorTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _git(self.root, "init", "-q")
        _git(self.root, "config", "user.email", "t@e.com")
        _git(self.root, "config", "user.name", "T")
        (self.root / ".aw" / "records").mkdir(parents=True)
        # Seed an installed VERSION matching the packaged/source version so version-drift is clean.
        # 21fur-xuc18: the marker goes at `.aw/system/VERSION`, the location `engine.read_installed_version`
        # actually probes and every install writes. This fixture previously wrote `.aw/VERSION`, a path
        # NO layout creates; it only read back as "installed" because doctor's probe was reading the
        # same fictional path. With both sides corrected the fixture is genuinely installed, so the
        # emitted layout document must be present too or `check.system-layout-missing` fires (which is
        # correct behavior for an installed workspace, see check_engine.check_system_layout).
        packaged = versioning.resolve_version(engine.resolve_source_root(None))
        (self.root / ".aw" / "system").mkdir(parents=True)
        (self.root / ".aw" / "system" / "VERSION").write_text(
            packaged + "\n", encoding="utf-8"
        )
        engine.emit_layout_artifacts(self.root)
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-qm", "init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_clean_repo_no_findings(self) -> None:
        drift = doctor.run_doctor(self.root)
        self.assertEqual(
            drift, [], [f"{d.location}:{d.rule}:{d.detail}" for d in drift]
        )

    def test_dirty_repo_flagged(self) -> None:
        (self.root / "newfile.txt").write_text("x", encoding="utf-8")
        drift = doctor.run_doctor(self.root)
        self.assertTrue(any(d.rule == "doctor.git-untracked" for d in drift))

    def test_run_no_findings_exit0(self) -> None:
        from agent_workflows import term as T

        out = io.StringIO()
        term = T.Term(stream=out, color=False)
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            rc = doctor.run(
                types.SimpleNamespace(dir=str(self.root), as_agent=False), term=term
            )
        self.assertEqual(rc, 0)
        self.assertIn("no findings", out.getvalue())

    def test_run_agent_output(self) -> None:
        import json

        (self.root / "x.txt").write_text("x", encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            rc = doctor.run(types.SimpleNamespace(dir=str(self.root), as_agent=True))
        self.assertEqual(rc, 1)
        data = json.loads(out.getvalue().strip())
        self.assertEqual(data.get("schema"), "aw.agent/v1")
        self.assertEqual(data.get("cmd"), "doctor")
        self.assertEqual(data.get("outcome"), "findings")
        self.assertEqual(data.get("exit"), 1)

    def test_untracked_dir_excluded_by_default(self) -> None:
        (self.root / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (self.root / ".aw" / "config" / "project.json").write_text(
            '{"metadata_schema": 2}\n', encoding="utf-8"
        )
        pdir = self.root / ".aw" / "records" / "prompts" / "untracked"
        pdir.mkdir(parents=True)
        (pdir / "bad-name.md").write_text("# Bad\n", encoding="utf-8")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-qm", "add untracked prompt")

        # Default excludes untracked/ directory artifacts
        drift_default = doctor.run_doctor(self.root, include_untracked=False)
        self.assertEqual(drift_default, [])

        # include_untracked=True includes them and flags grammar issue
        drift_all = doctor.run_doctor(self.root, include_untracked=True)
        self.assertTrue(any(d.rule == "check.name-nonconformant" for d in drift_all))

    def test_executed_dir_warns_by_default(self) -> None:
        pdir = self.root / ".aw" / "records" / "plans" / "executed"
        pdir.mkdir(parents=True)
        (pdir / "bad-plan-name.md").write_text(
            RecordBuilder().plan(id6="ppp111", status="executed", text_only=True),
            encoding="utf-8",
        )
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-qm", "add executed plan")

        report = doctor.collect_doctor_report(self.root, include_executed=False)
        # Treated as executed warning, not in all_drift as name-nonconformant
        self.assertFalse(
            any(d.rule == "check.name-nonconformant" for d in report.all_drift)
        )
        self.assertTrue(
            any(
                d.rule == "check.name-nonconformant"
                for d in report.artifacts.executed_warnings
            )
        )

        # include_executed=True treats it as error
        report_strict = doctor.collect_doctor_report(self.root, include_executed=True)
        self.assertTrue(
            any(d.rule == "check.name-nonconformant" for d in report_strict.all_drift)
        )

    def test_split_brain_layout_detected(self) -> None:
        """A GENUINE split-brain is reported: LIVE `.agents/workflows` content beside `.aw/system`.

        26fit-coj80 E-06 updated this fixture. It previously created two BARE EMPTY directories
        (`.agents/` and `.aw/`) and asserted split-brain, which encoded the very false positive
        that defect fixed: `.agents/skills` is the intended skills location for BOTH layouts, so
        `.agents/` exists PERMANENTLY on a correctly migrated repo, and an existence test called
        every such repo split-brain forever while the shared `engine.detect_split_brain_layout`
        said otherwise. The claim under test is unchanged (a real split-brain IS detected); only
        the fixture now creates a real one, namely a non-empty file under `.agents/workflows`.
        The residue-only converse is asserted in
        `DoctorLayoutClassificationIsContentAwareTests`.
        """
        (self.root / ".agents" / "workflows" / "assess").mkdir(
            parents=True, exist_ok=True
        )
        (self.root / ".agents" / "workflows" / "assess" / "assess.md").write_text(
            "# assess\nLIVE legacy workflow body\n", encoding="utf-8"
        )
        self.assertTrue(engine.detect_split_brain_layout(self.root))
        report = doctor.collect_doctor_report(self.root)
        self.assertIn("split-brain", report.env.layout)
        self.assertTrue(
            any(d.rule == "doctor.layout-split-brain" for d in report.env.drift)
        )

    def test_render_groups_artifact_issues_by_type_and_dir_with_fixes(self) -> None:
        from agent_workflows import term as T

        bdir = self.root / ".aw" / "records" / "backlog" / "open"
        bdir.mkdir(parents=True, exist_ok=True)
        (bdir / "bad-backlog.backlog.md").write_text(
            RecordBuilder().backlog(
                status="open",
                raw_fields={"Id": "bk1", "Summary": "multi\nline"},
                text_only=True,
            ),
            encoding="utf-8",
        )
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-qm", "add bad backlog")

        report = doctor.collect_doctor_report(self.root)
        term = T.Term(color=False)
        rendered = doctor.render_human_report(report, term)

        self.assertIn(
            "Issue: Filename does not match artifact naming grammar", rendered
        )
        self.assertIn("- .aw/records/backlog/open", rendered)
        self.assertIn("1. bad-backlog.backlog.md", rendered)
        self.assertIn("Fix:", rendered)
        self.assertIn("Summary of issues and proposed fixes:", rendered)

    def test_render_git_modified_warns_without_error_block_prefix(self) -> None:
        from agent_workflows import term as T

        (self.root / "README.md").write_text("Hello", encoding="utf-8")
        _git(self.root, "add", "README.md")
        _git(self.root, "commit", "-qm", "add readme")
        (self.root / "README.md").write_text("Modified", encoding="utf-8")

        report = doctor.collect_doctor_report(self.root)
        term = T.Term(color=False)
        rendered = doctor.render_human_report(report, term)

        self.assertIn("Git Working Tree", rendered)
        self.assertNotIn("[ERROR] Git Working Tree", rendered)
        self.assertIn("Unstaged modifications (1):", rendered)

    def test_immediate_startup_announcement(self) -> None:
        from agent_workflows import term as T

        out = io.StringIO()
        term = T.Term(stream=out, color=False)
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            doctor.run(
                types.SimpleNamespace(dir=str(self.root), as_agent=False), term=term
            )
        self.assertIn("Starting aw doctor repository health check...", out.getvalue())

    def test_probe_sanitizer_reports_leak_and_remediation(self) -> None:
        """E-02/V-02: probe_sanitizer reports doctor.leak-<rule> Drift and recovered remediation."""
        planted = "/home/" + "someuser" + "/x"
        (self.root / "leaking_file.txt").write_text(planted + "\n", encoding="utf-8")
        _git(self.root, "add", "leaking_file.txt")
        _git(self.root, "commit", "-qm", "add leak")

        res = doctor.probe_sanitizer(self.root)
        self.assertFalse(
            any(d.rule == "doctor.probe-failed" for d in res.drift),
            f"probe_sanitizer unexpectedly failed: {[d.detail for d in res.drift if d.rule == 'doctor.probe-failed']}",
        )
        leak_drifts = [d for d in res.drift if d.rule == "doctor.leak-home-path"]
        self.assertEqual(len(leak_drifts), 1)

        # Assert recovered remediation command and next actions (F-3)
        rem = doctor.build_remediation(leak_drifts[0], self.root)
        self.assertEqual(rem.command, "aw sanitize --fix")
        primary, actions = doctor.resolve_next_actions(res.drift, self.root)
        self.assertEqual(primary, "aw sanitize --fix")
        self.assertTrue(len(actions) > 0)
        self.assertTrue(any(a.command == "aw sanitize --fix" for a in actions))

    def test_probe_sanitizer_scanned_files_count_and_failure_pin(self) -> None:
        """E-03/E-04: probe_sanitizer reports scanned_files count and failure pin."""
        with tempfile.TemporaryDirectory() as tmp_git:
            repo = Path(tmp_git)
            _git(repo, "init", "-q")
            _git(repo, "config", "user.email", "t@e.com")
            _git(repo, "config", "user.name", "T")
            (repo / "clean.txt").write_text("clean\n", encoding="utf-8")
            planted = "/home/" + "someuser" + "/x"
            (repo / "leak.txt").write_text(planted + "\n", encoding="utf-8")
            _git(repo, "add", "clean.txt", "leak.txt")
            _git(repo, "commit", "-qm", "add two files")

            res = doctor.probe_sanitizer(repo)
            self.assertEqual(res.scanned_files, 2)
            self.assertEqual(len(res.findings), 1)

        with tempfile.TemporaryDirectory() as tmp_not_git:
            not_git = Path(tmp_not_git)
            res_fail = doctor.probe_sanitizer(not_git)
            self.assertEqual(res_fail.scanned_files, 0)
            self.assertTrue(
                any(d.rule == "doctor.probe-failed" for d in res_fail.drift)
            )

    def test_probe_sanitizer_honors_mute_local_leaks(self) -> None:
        """Private repos opting into mute_local_leaks = true report muted and exit clean."""
        from agent_workflows import term as T

        planted = "/" + "home/" + "someuser" + "/x"
        (self.root / "leaking_file.txt").write_text(planted + "\n", encoding="utf-8")
        cfg = self.root / ".aw" / "config" / "local-leaks-allowlist.toml"
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text("mute_local_leaks = true\n", encoding="utf-8")
        _git(
            self.root,
            "add",
            "leaking_file.txt",
            ".aw/config/local-leaks-allowlist.toml",
        )
        _git(self.root, "commit", "-qm", "mute local leaks for private repo")

        res = doctor.probe_sanitizer(self.root)
        self.assertTrue(res.muted)
        self.assertEqual(res.findings, [])
        self.assertEqual(res.drift, [])
        self.assertTrue(res.to_dict().get("muted"))

        out = io.StringIO()
        term = T.Term(stream=out, color=False)
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            doctor.run(
                types.SimpleNamespace(dir=str(self.root), as_agent=False), term=term
            )
        self.assertIn(
            "Muted via .aw/config/local-leaks-allowlist.toml (private repo)",
            out.getvalue(),
        )


class DoctorEnvironmentProbeReadsCanonicalPathsTests(unittest.TestCase):
    """21fur-xuc18: doctor's environment probe must read the paths a real install actually writes.

    Before the fix, `probe_environment` resolved the installed VERSION from `.aw/VERSION` and
    `.agents/VERSION`, and the preset/backend from `.aw/config.json` / `.agents/config.json`.
    NONE of those four paths is created by either supported layout, so a correctly installed
    target read back as `not installed` with a blank preset and backend.
    """

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _install_marker(self, rel: str, value: str) -> None:
        marker = self.root / rel
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(value + "\n", encoding="utf-8")

    def test_probe_agrees_with_engine_on_aw_system_version(self) -> None:
        """E-03/V-01: the probe must return what the single version authority returns.

        Binds doctor's answer to `engine.read_installed_version` rather than to a literal path,
        so a future change to the probe order cannot silently desynchronize the two again.
        """
        self._install_marker(".aw/system/VERSION", "1.2.1")

        expected = engine.read_installed_version(self.root)
        self.assertEqual(expected, "1.2.1")
        self.assertEqual(
            doctor.probe_environment(self.root).installed_version, expected
        )

    def test_probe_agrees_with_engine_on_legacy_workflows_version(self) -> None:
        """V-01 (second half): the legacy `.agents/workflows/VERSION` location resolves too."""
        self._install_marker(".agents/workflows/VERSION", "1.1.0")

        expected = engine.read_installed_version(self.root)
        self.assertEqual(expected, "1.1.0")
        self.assertEqual(
            doctor.probe_environment(self.root).installed_version, expected
        )

    def test_probe_reads_preset_and_backend_from_canonical_project_config(self) -> None:
        """E-02/V-02: preset and backend come from `.aw/config/project.json`."""
        cfg = self.root / ".aw" / "config"
        cfg.mkdir(parents=True)
        (cfg / "project.json").write_text(
            '{"schema_version": 2, "preset": "private-target",'
            ' "records_backend": "repository"}\n',
            encoding="utf-8",
        )

        res = doctor.probe_environment(self.root)
        self.assertEqual(res.preset, "private-target")
        self.assertEqual(res.backend, "repository")

    def test_healthy_installed_target_emits_no_version_not_installed_finding(
        self,
    ) -> None:
        """E-04/V-04: the user-visible symptom - a healthy NON-SOURCE target must not be
        reported as `not installed`.

        Distinct surface from the read tests above: this asserts on the drift entry the read
        DRIVES. It must be a non-source repo, because the finding is gated on
        `not res.is_source_repo`, which is exactly why the framework's own checkout never
        showed the bug.
        """
        packaged = versioning.resolve_version(engine.resolve_source_root(None))
        self._install_marker(".aw/system/VERSION", packaged)
        (self.root / ".aw" / "records").mkdir(parents=True, exist_ok=True)

        res = doctor.probe_environment(self.root)
        self.assertFalse(res.is_source_repo)
        self.assertEqual(res.installed_version, packaged)
        self.assertNotIn(
            "doctor.version-not-installed",
            [d.rule for d in res.drift],
            [f"{d.rule}:{d.detail}" for d in res.drift],
        )

    def test_status_and_doctor_report_the_same_preset_and_backend(self) -> None:
        """E-05/V-05: `aw status` and `aw doctor` share ONE reader, so they cannot diverge."""
        from agent_workflows import cli

        cfg = self.root / ".aw" / "config"
        cfg.mkdir(parents=True)
        (cfg / "project.json").write_text(
            '{"schema_version": 2, "preset": "public-target-private-companion",'
            ' "records_backend": "companion"}\n',
            encoding="utf-8",
        )
        self._install_marker(".aw/system/VERSION", "1.2.1")

        env = doctor.probe_environment(self.root)
        status = cli._collect_repo_status_details(self.root, "1.3.0")

        self.assertEqual(env.preset, "public-target-private-companion")
        self.assertEqual(env.backend, "companion")
        self.assertEqual(status["preset"], env.preset)
        self.assertEqual(status["backend"], env.backend)


class DoctorLayoutClassificationIsContentAwareTests(unittest.TestCase):
    """migleftover Order 01 (26fit-coj80) E-06: doctor's layout verdict must match the shared detector.

    Before the fix, `probe_environment` computed the layout from bare `.is_dir()` existence
    tests, while `engine.detect_split_brain_layout` (the detector `cli._split_brain_guard`
    consumes) walks `.agents/workflows` for a non-empty, non-cruft FILE. The two therefore
    DISAGREED on a migrated repo: engine said False, doctor said
    `.aw + .agents (dual layout / split-brain)` and advised running a migration that had
    already run.

    Cleanup alone can never fix that, because `.agents/skills` is the intended skills location
    for BOTH layouts, so `.agents/` is a PERMANENT resident of a fully migrated repo.
    """

    def setUp(self) -> None:
        self._orig_no_color = os.environ.get("NO_COLOR")
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        # A migrated repo: populated `.aw/system` ...
        (self.root / ".aw" / "system" / "workflows").mkdir(parents=True)
        (self.root / ".aw" / "system" / "VERSION").write_text(
            "1.3.0\n", encoding="utf-8"
        )
        # ... plus the residue shape: EMPTY legacy tool dirs and a leftover README ...
        for wf in ("assess", "verify", "benchmark", "setup-repo"):
            (self.root / ".agents" / "workflows" / wf / "tools").mkdir(parents=True)
        (self.root / ".agents" / "README.md").write_text(
            "# .agents\n", encoding="utf-8"
        )
        # ... plus the PERMANENT shared skills directory, which is not residue at all.
        skill = self.root / ".agents" / "skills" / "assess" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("# assess skill\n", encoding="utf-8")

    def tearDown(self) -> None:
        if self._orig_no_color is None:
            os.environ.pop("NO_COLOR", None)
        else:
            os.environ["NO_COLOR"] = self._orig_no_color
        self._tmp.cleanup()

    def _render_status(self, repo: Path) -> str:
        os.environ["NO_COLOR"] = "1"
        buf = io.StringIO()
        with mock.patch.object(cli, "_repos_for_report", return_value=[repo]):
            with redirect_stdout(buf):
                cli.main(["status"])
        out = buf.getvalue()
        return re.sub(r"\033\[[0-9;]*m", "", out)

    def test_status_collector_residue_is_not_split_brain(self) -> None:
        """(1) RESIDUE: collector split_brain is False and layout == '.aw'."""
        details = cli._collect_repo_status_details(self.root, "1.3.0")
        self.assertEqual(details["layout"], ".aw")
        self.assertFalse(details["split_brain"])

    def test_status_collector_clean_is_not_split_brain(self) -> None:
        """(2) CLEAN (RESIDUE minus empty tool dirs and README): layout == '.aw', split_brain is False."""
        shutil.rmtree(self.root / ".agents" / "workflows")
        (self.root / ".agents" / "README.md").unlink()
        details = cli._collect_repo_status_details(self.root, "1.3.0")
        self.assertEqual(details["layout"], ".aw")
        self.assertFalse(details["split_brain"])

    def test_status_collector_genuine_split_brain_is_detected(self) -> None:
        """(3) GENUINE: collector split_brain is True."""
        (self.root / ".agents" / "workflows" / "assess" / "assess.md").write_text(
            "# assess\nLIVE legacy body\n", encoding="utf-8"
        )
        details = cli._collect_repo_status_details(self.root, "1.3.0")
        self.assertTrue(details["split_brain"])
        self.assertEqual(details["layout"], ".aw + .agents")

    def test_collector_engine_and_doctor_agree_on_all_three_shapes(self) -> None:
        """(4) Three-way agreement across CLEAN, RESIDUE, and GENUINE shapes."""
        # 1. RESIDUE
        det_res = cli._collect_repo_status_details(self.root, "1.3.0")
        eng_res = engine.detect_split_brain_layout(self.root)
        doc_res = "split-brain" in doctor.probe_environment(self.root).layout
        self.assertEqual(det_res["split_brain"], eng_res)
        self.assertEqual(eng_res, doc_res)

        # 2. CLEAN
        shutil.rmtree(self.root / ".agents" / "workflows")
        (self.root / ".agents" / "README.md").unlink()
        det_clean = cli._collect_repo_status_details(self.root, "1.3.0")
        eng_clean = engine.detect_split_brain_layout(self.root)
        doc_clean = "split-brain" in doctor.probe_environment(self.root).layout
        self.assertEqual(det_clean["split_brain"], eng_clean)
        self.assertEqual(eng_clean, doc_clean)

        # 3. GENUINE
        (self.root / ".agents" / "workflows" / "assess").mkdir(parents=True)
        (self.root / ".agents" / "workflows" / "assess" / "assess.md").write_text(
            "# assess\nLIVE\n", encoding="utf-8"
        )
        det_gen = cli._collect_repo_status_details(self.root, "1.3.0")
        eng_gen = engine.detect_split_brain_layout(self.root)
        doc_gen = "split-brain" in doctor.probe_environment(self.root).layout
        self.assertEqual(det_gen["split_brain"], eng_gen)
        self.assertEqual(eng_gen, doc_gen)

    def test_status_collector_legacy_only_reports_agents_layout(self) -> None:
        """(5) legacy-only (.aw removed): collector layout == '.agents', split_brain False."""
        shutil.rmtree(self.root / ".aw")
        (self.root / ".agents" / "workflows" / "assess" / "assess.md").write_text(
            "# assess\n", encoding="utf-8"
        )
        details = cli._collect_repo_status_details(self.root, "1.3.0")
        self.assertEqual(details["layout"], ".agents")
        self.assertFalse(details["split_brain"])

    def test_status_rendered_output_residue_does_not_warn_split_brain(self) -> None:
        """Assert the text 'dual layout / split-brain' does NOT appear for RESIDUE."""
        out = self._render_status(self.root)
        self.assertNotIn("dual layout / split-brain", out)

    def test_status_rendered_output_genuine_warns_split_brain(self) -> None:
        """Assert the text 'dual layout / split-brain' DOES appear for GENUINE."""
        (self.root / ".agents" / "workflows" / "assess" / "assess.md").write_text(
            "# assess\nLIVE\n", encoding="utf-8"
        )
        out = self._render_status(self.root)
        self.assertIn("dual layout / split-brain", out)

    def test_residue_only_repo_is_not_reported_split_brain(self) -> None:
        """A migrated repo holding only residue reports a plain `.aw` layout."""
        self.assertFalse(engine.detect_split_brain_layout(self.root))
        res = doctor.probe_environment(self.root)
        self.assertEqual(res.layout, ".aw")
        self.assertNotIn(
            "doctor.layout-split-brain",
            [d.rule for d in res.drift],
            [f"{d.rule}:{d.detail}" for d in res.drift],
        )

    def test_genuine_split_brain_is_still_detected(self) -> None:
        """True-positive detection is NOT lost: a non-empty file under .agents/workflows counts."""
        (self.root / ".agents" / "workflows" / "assess" / "assess.md").write_text(
            "# assess\nLIVE legacy body\n", encoding="utf-8"
        )
        self.assertTrue(engine.detect_split_brain_layout(self.root))
        res = doctor.probe_environment(self.root)
        self.assertIn("split-brain", res.layout)
        self.assertIn("doctor.layout-split-brain", [d.rule for d in res.drift])

    def test_doctor_and_engine_agree_on_both_shapes(self) -> None:
        """Bind doctor's verdict to the SHARED detector rather than to a literal path test."""
        for genuine in (False, True):
            with self.subTest(genuine=genuine):
                live = self.root / ".agents" / "workflows" / "assess" / "assess.md"
                if genuine:
                    live.write_text("# assess\nLIVE\n", encoding="utf-8")
                elif live.exists():
                    live.unlink()
                self.assertEqual(
                    engine.detect_split_brain_layout(self.root),
                    "split-brain" in doctor.probe_environment(self.root).layout,
                    "doctor and engine disagree about split-brain",
                )

    def test_legacy_only_repo_still_reports_agents_layout(self) -> None:
        """No regression for a repo that has NOT migrated: it is `.agents`, not split-brain."""
        import shutil as _shutil

        _shutil.rmtree(self.root / ".aw")
        (self.root / ".agents" / "workflows" / "assess" / "assess.md").write_text(
            "# assess\n", encoding="utf-8"
        )
        res = doctor.probe_environment(self.root)
        self.assertEqual(res.layout, ".agents")


class DoctorRemediationTests(unittest.TestCase):
    """Regression tests for IPD 34fih-nuw12: honest and runnable aw doctor remediations."""

    # Rule table representing every branch build_remediation handles (E-06 / V-06)
    REPRESENTATIVE_DRIFTS = [
        core.Drift(
            ".aw/records/backlog/open/20260908-demo-01-aaa111-a-truncated-slug-.backlog.md",
            "check.name-nonconformant",
            "nonconformant name",
        ),
        core.Drift(
            ".aw/records/plans/pending/20260925-doctorhint-01-34fih-nuw12-test.ipd.md",
            "check.setid-collision",
            "setid collision with other",
        ),
        core.Drift(
            ".aw/records/specs/draft/20260925-1111-01-test.spec.md",
            "check.blocks-release-dangling",
            "dangling release gate",
        ),
        core.Drift(
            ".aw/records/plans/pending/20260925-doctorhint-01-34fih-nuw12-test.ipd.md",
            "check.status-untooled",
            "status changed to 'approved'",
        ),
        core.Drift("some/file.py", "doctor.git-dirty", "uncommitted modification"),
        core.Drift("<git>", "doctor.git-dirty", "uncommitted modification"),
        core.Drift("some/file.py", "doctor.git-staged", "staged change"),
        core.Drift("<git>", "doctor.git-staged", "staged change"),
        core.Drift(
            ".aw/records/plans/pending/20260925-doctorhint-01-aaa111-test.ipd.md",
            "check.id6-identity-slot",
            "identity slot does not match",
        ),
        core.Drift(
            ".aw/records/plans/pending/20260925-doctorhint-01-aaa111-test.ipd.md",
            "check.summary-unsafe",
            "multiline summary",
        ),
        core.Drift(".aw/setup-repo-needed.md", "doctor.setup-needed", "setup needed"),
        core.Drift(
            ".agents/workflows/assess", "doctor.layout-split-brain", "split brain"
        ),
        core.Drift("<pypi>", "doctor.pypi-update-available", "update available"),
        core.Drift(
            ".aw/system/VERSION", "doctor.version-not-installed", "version mismatch"
        ),
        core.Drift("some/secret.py", "doctor.leak-detected", "sensitive token"),
        core.Drift("some/untracked.txt", "doctor.git-untracked", "untracked file"),
        core.Drift("some/conflict.txt", "doctor.git-conflict", "unmerged conflict"),
        core.Drift(
            "some/artifact.md", "check.generic-fallback", "unknown check finding"
        ),
    ]

    def test_remediation_family_guard(self) -> None:
        """E-06/V-06: Every emitted command must be runnable as printed: no <...> placeholders,
        never starts with 'git commit', and contains '--apply' for 'aw rename' and 'aw group'."""
        root = Path(".")
        for d in self.REPRESENTATIVE_DRIFTS:
            with self.subTest(rule=d.rule, loc=d.location):
                rem = doctor.build_remediation(d, root)
                if rem.command is not None:
                    cmd = rem.command
                    self.assertNotIn("<", cmd, f"Command contains placeholder: {cmd}")
                    self.assertNotIn(">", cmd, f"Command contains placeholder: {cmd}")
                    self.assertFalse(
                        cmd.startswith("git commit"),
                        f"Command must not start with git commit: {cmd}",
                    )
                    if cmd.startswith(("aw rename", "aw group")):
                        self.assertIn(
                            "--apply",
                            cmd,
                            f"Rename/group mutation must contain --apply: {cmd}",
                        )

    def test_setup_needed_names_aw_setup_repo_as_the_primary_action(self) -> None:
        """Set `awnamespace` (D178): the setup reminder points at the `/aw-setup-repo` command.

        The split-brain drift sorts first in the input so the result shows setup still wins the
        primary slot by priority, not by position.
        """
        setup = core.Drift(
            ".aw/setup-repo-needed.md", "doctor.setup-needed", "setup needed"
        )
        rem = doctor.build_remediation(setup, Path("."))
        self.assertEqual(rem.command, "/aw-setup-repo")
        self.assertEqual(rem.summary_fix, "/aw-setup-repo")
        self.assertIn("run the /aw-setup-repo workflow in this repo", rem.detailed_fix)
        primary, actions = doctor.resolve_next_actions(
            [
                core.Drift(
                    ".agents/workflows/assess", "doctor.layout-split-brain", "x"
                ),
                setup,
            ],
            Path("."),
        )
        self.assertEqual(primary, "/aw-setup-repo")
        self.assertEqual(
            [a.command for a in actions], ["/aw-setup-repo", "aw migrate-layout"]
        )

    def test_resolve_next_actions_advisory_rules_return_no_action(self) -> None:
        """E-06: resolve_next_actions returns no action for a drift set made only of the five
        rules made advisory by E-01..E-05."""
        advisory_drifts = [
            core.Drift(
                ".aw/records/backlog/open/20260908-demo-01-aaa111-a-truncated-slug-.backlog.md",
                "check.name-nonconformant",
                "bad name",
            ),
            core.Drift(
                ".aw/records/plans/pending/20260925-doctorhint-01-34fih-nuw12-test.ipd.md",
                "check.setid-collision",
                "collision",
            ),
            core.Drift(
                ".aw/records/specs/draft/20260925-1111-01-test.spec.md",
                "check.blocks-release-dangling",
                "dangling",
            ),
            core.Drift(
                ".aw/records/plans/pending/20260925-doctorhint-01-34fih-nuw12-test.ipd.md",
                "check.status-untooled",
                "changed to 'approved'",
            ),
            core.Drift("some/file.py", "doctor.git-dirty", "dirty"),
            core.Drift("some/file.py", "doctor.git-staged", "staged"),
        ]
        primary, actions = doctor.resolve_next_actions(advisory_drifts, Path("."))
        self.assertIsNone(primary)
        self.assertEqual(actions, [])

    def test_remediation_name_nonconformant_clustered_and_freeform(self) -> None:
        """E-01/V-01: name-nonconformant is advisory; clustered location names id6 selector (not path)
        plus --slug and --apply; free-form location names --to-id6; plans location never names path."""
        root = Path(".")
        # Clustered backlog location
        d_clustered_backlog = core.Drift(
            ".aw/records/backlog/open/20260908-demo-01-aaa111-a-truncated-slug-.backlog.md",
            "check.name-nonconformant",
            "bad name",
        )
        rem_cb = doctor.build_remediation(d_clustered_backlog, root)
        self.assertIsNone(rem_cb.command)
        self.assertIn("aaa111", rem_cb.detailed_fix)
        self.assertIn("--slug <corrected-slug>", rem_cb.detailed_fix)
        self.assertIn("--apply", rem_cb.detailed_fix)
        self.assertIn("human decision", rem_cb.detailed_fix)

        # Clustered plans location: must select by id6, never by path
        d_clustered_plans = core.Drift(
            ".aw/records/plans/pending/20260925-doctorhint-01-34fih-nuw12-test.ipd.md",
            "check.name-nonconformant",
            "bad name",
        )
        rem_cp = doctor.build_remediation(d_clustered_plans, root)
        self.assertIsNone(rem_cp.command)
        self.assertIn("34fih-nuw12", rem_cp.detailed_fix)
        self.assertIn("--slug <corrected-slug>", rem_cp.detailed_fix)
        self.assertIn("--apply", rem_cp.detailed_fix)
        self.assertNotIn(
            "aw rename plans .aw/records/plans/pending",
            rem_cp.detailed_fix,
        )

        # Free-form location (e.g. weird.ipd.md)
        d_freeform = core.Drift("weird.ipd.md", "check.name-nonconformant", "bad name")
        rem_ff = doctor.build_remediation(d_freeform, root)
        self.assertIsNone(rem_ff.command)
        self.assertIn("--to-id6", rem_ff.detailed_fix)
        self.assertIn("--apply", rem_ff.detailed_fix)

    def test_remediation_setid_collision(self) -> None:
        """E-02/V-02: setid-collision is advisory; detailed_fix contains --set, --rename, --apply,
        and uses id6 selector for plans."""
        root = Path(".")
        d_backlog = core.Drift(
            ".aw/records/backlog/open/20260908-demo-01-aaa111-item.backlog.md",
            "check.setid-collision",
            "collision",
        )
        rem_b = doctor.build_remediation(d_backlog, root)
        self.assertIsNone(rem_b.command)
        self.assertIn("--set <new-set-id>", rem_b.detailed_fix)
        self.assertIn("--rename", rem_b.detailed_fix)
        self.assertIn("--apply", rem_b.detailed_fix)

        d_plans = core.Drift(
            ".aw/records/plans/pending/20260925-doctorhint-01-34fih-nuw12-test.ipd.md",
            "check.setid-collision",
            "collision",
        )
        rem_p = doctor.build_remediation(d_plans, root)
        self.assertIsNone(rem_p.command)
        self.assertIn("aw group plans 34fih-nuw12", rem_p.detailed_fix)
        self.assertIn("--set <new-set-id>", rem_p.detailed_fix)
        self.assertIn("--rename", rem_p.detailed_fix)
        self.assertIn("--apply", rem_p.detailed_fix)

    def test_remediation_blocks_release_dangling(self) -> None:
        """E-03/V-03: blocks-release-dangling is advisory; names --status for backlog/specs,
        names aw ipd set (never aw plans set) for plans, and names no aw <type> set for types with no set verb."""
        root = Path(".")
        # backlog
        d_b = core.Drift(
            ".aw/records/backlog/open/item.backlog.md",
            "check.blocks-release-dangling",
            "dangling",
        )
        rem_b = doctor.build_remediation(d_b, root)
        self.assertIsNone(rem_b.command)
        self.assertIn("--blocks-release next", rem_b.detailed_fix)
        self.assertIn("--status <current-status>", rem_b.detailed_fix)

        # specs
        d_s = core.Drift(
            ".aw/records/specs/draft/item.spec.md",
            "check.blocks-release-dangling",
            "dangling",
        )
        rem_s = doctor.build_remediation(d_s, root)
        self.assertIsNone(rem_s.command)
        self.assertIn("--blocks-release next", rem_s.detailed_fix)
        self.assertIn("--status <current-status>", rem_s.detailed_fix)

        # plans: must name aw ipd set, never aw plans set
        d_p = core.Drift(
            ".aw/records/plans/pending/20260925-doctorhint-01-34fih-nuw12-test.ipd.md",
            "check.blocks-release-dangling",
            "dangling",
        )
        rem_p = doctor.build_remediation(d_p, root)
        self.assertIsNone(rem_p.command)
        self.assertIn("aw ipd set", rem_p.detailed_fix)
        self.assertNotIn("aw plans set", rem_p.detailed_fix)
        self.assertIn("--blocks-release next", rem_p.detailed_fix)

        # releases / other types without a set verb
        d_r = core.Drift(
            ".aw/records/releases/planned/rel.release.md",
            "check.blocks-release-dangling",
            "dangling",
        )
        rem_r = doctor.build_remediation(d_r, root)
        self.assertIsNone(rem_r.command)
        self.assertNotIn("aw releases set", rem_r.detailed_fix)
        self.assertIn("'- Blocks-Release:'", rem_r.detailed_fix)

    def test_remediation_status_untooled(self) -> None:
        """E-03/V-03: status-untooled is advisory; detailed_fix names aw ipd set directly without requiring revert."""
        root = Path(".")
        d = core.Drift(
            ".aw/records/plans/pending/20260925-doctorhint-01-34fih-nuw12-test.ipd.md",
            "check.status-untooled",
            "status changed to 'approved' without history",
        )
        rem = doctor.build_remediation(d, root)
        self.assertIsNone(rem.command)
        self.assertNotIn("revert the hand edit", rem.detailed_fix)
        self.assertIn("aw ipd set", rem.detailed_fix)

    def test_remediation_git_dirty_and_staged(self) -> None:
        """E-05/V-05: git-dirty and git-staged are advisory for real paths and for <git> sentinel,
        naming aw commit and never emitting git commit."""
        root = Path(".")
        for rule in ("doctor.git-dirty", "doctor.git-staged"):
            for loc in ("src/foo.py", "<git>"):
                with self.subTest(rule=rule, loc=loc):
                    d = core.Drift(loc, rule, "uncommitted changes")
                    rem = doctor.build_remediation(d, root)
                    self.assertIsNone(rem.command)
                    self.assertIn("aw commit", rem.detailed_fix)
                    self.assertNotIn("git commit -m", rem.detailed_fix)

    def test_remediation_fallback_prefers_recovery_when_populated(self) -> None:
        """E-02/V-02: Terminal fallback in build_remediation prefers d.recovery for summary_fix
        and detailed_fix when populated, but preserves the generic inspect strings when empty.
        command remains None, and title is identical across both cases."""
        root = Path(".")
        rule_id = "check.live-bug-ungated"
        loc = ".aw/records/backlog/open/20260928-test-01-aaa111-demo.backlog.md"
        detail = "live bug is ungated"
        rec = "aw backlog set open aaa111 --blocks-release next"

        base_drift = core.Drift(loc, rule_id, detail)

        # (a), (c): populated recovery
        enriched_with_rec = check_engine.enrich_drift(base_drift, recovery=rec)
        rem_with_rec = doctor.build_remediation(enriched_with_rec, root)
        self.assertEqual(rem_with_rec.summary_fix, rec)
        self.assertEqual(rem_with_rec.detailed_fix, rec)
        self.assertIsNone(rem_with_rec.command)

        # (b): empty recovery
        enriched_empty = check_engine.enrich_drift(base_drift, recovery="")
        rem_empty = doctor.build_remediation(enriched_empty, root)
        self.assertEqual(
            rem_empty.summary_fix,
            "inspect artifact frontmatter and schema conformity.",
        )
        self.assertEqual(
            rem_empty.detailed_fix,
            f"inspect {loc} frontmatter and schema conformity.",
        )
        self.assertIsNone(rem_empty.command)

        # (d): title is identical between the two cases
        self.assertEqual(rem_with_rec.title, rem_empty.title)

    def test_remediation_fallback_prefers_recovery_non_regressive_over_representative_drifts(
        self,
    ) -> None:
        """E-03/V-03: Enriching REPRESENTATIVE_DRIFTS with a sentinel recovery proves the fallback
        is an override: branch-owning rows keep their own remediations, and only the fallback row
        consumes the sentinel recovery."""
        root = Path(".")
        sentinel = "SENTINEL-RECOVERY"
        fallback_rows = []
        branch_rows = []

        for d in self.REPRESENTATIVE_DRIFTS:
            baseline_rem = doctor.build_remediation(d, root)
            if (
                baseline_rem.summary_fix
                == "inspect artifact frontmatter and schema conformity."
            ):
                fallback_rows.append((d, baseline_rem))
            else:
                branch_rows.append((d, baseline_rem))

        # Assert fallback partition is exactly the check.generic-fallback row
        self.assertEqual([d.rule for d, _ in fallback_rows], ["check.generic-fallback"])
        self.assertTrue(len(branch_rows) > 0)

        # Assert fallback row returns the sentinel recovery
        for d, _ in fallback_rows:
            d_enriched = check_engine.enrich_drift(d, recovery=sentinel)
            rem = doctor.build_remediation(d_enriched, root)
            self.assertEqual(rem.summary_fix, sentinel)
            self.assertEqual(rem.detailed_fix, sentinel)

        # Assert every branch-owning row does NOT return sentinel and matches its own remediation
        for d, baseline_rem in branch_rows:
            with self.subTest(rule=d.rule, loc=d.location):
                d_enriched = check_engine.enrich_drift(d, recovery=sentinel)
                rem = doctor.build_remediation(d_enriched, root)
                self.assertNotEqual(rem.summary_fix, sentinel)
                self.assertNotEqual(rem.detailed_fix, sentinel)
                self.assertEqual(rem.summary_fix, baseline_rem.summary_fix)
                self.assertEqual(rem.detailed_fix, baseline_rem.detailed_fix)
                self.assertEqual(rem.command, baseline_rem.command)
                self.assertEqual(rem.title, baseline_rem.title)

    def test_remediation_fallback_sentinel_vs_real_path(self) -> None:
        """E-02/V-02: Fallback distinguishes sentinel locations from real-path locations."""
        root = Path(".")
        rule_id = "check.generic-fallback"
        detail = "unknown check finding"
        real_path = "some/artifact.md"
        sentinel_loc = "<sanitizer>"

        # Branchless assertion: prove rule reaches generic fallback for real path
        d_real = core.Drift(real_path, rule_id, detail)
        rem_real = doctor.build_remediation(d_real, root)
        self.assertEqual(
            rem_real.summary_fix,
            "inspect artifact frontmatter and schema conformity.",
            f"Rule {rule_id} is not branchless; it must reach the generic fallback",
        )
        self.assertEqual(
            rem_real.detailed_fix,
            f"inspect {real_path} frontmatter and schema conformity.",
        )
        self.assertEqual(rem_real.file_path, real_path)

        # Sentinel-located drift on the SAME branchless rule id
        d_sentinel = core.Drift(sentinel_loc, rule_id, detail)
        rem_sentinel = doctor.build_remediation(d_sentinel, root)

        # (a) sentinel assertions: no 'frontmatter' in either string, rule and sentinel in detailed_fix, file_path is None
        self.assertNotIn("frontmatter", rem_sentinel.summary_fix.lower())
        self.assertNotIn("frontmatter", rem_sentinel.detailed_fix.lower())
        self.assertIn(rule_id, rem_sentinel.detailed_fix)
        self.assertIn(sentinel_loc, rem_sentinel.detailed_fix)
        self.assertIsNone(rem_sentinel.file_path)

        # (c) title is unchanged between the two cases
        self.assertEqual(rem_sentinel.title, rem_real.title)

        # (d) command is None in both
        self.assertIsNone(rem_sentinel.command)
        self.assertIsNone(rem_real.command)


class DoctorCompletionLoaderTests(unittest.TestCase):
    """E-03/E-04: aw doctor completion-loader health check, remediation, and surface parity."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_root = Path(self._tmp.name)
        self.home = self.tmp_root / "home"
        self.home.mkdir()
        self.xdg_data = self.tmp_root / "xdg-data"
        self.xdg_config = self.tmp_root / "xdg-config"
        self._env = mock.patch.dict(
            os.environ,
            {
                "HOME": str(self.home),
                "XDG_DATA_HOME": str(self.xdg_data),
                "XDG_CONFIG_HOME": str(self.xdg_config),
            },
        )
        self._env.start()
        os.environ.pop("ZDOTDIR", None)
        self.addCleanup(self._env.stop)
        self.addCleanup(self._tmp.cleanup)

        # Build a clean installed git repository fixture for doctor inspections.
        self.repo = self.tmp_root / "repo"
        self.repo.mkdir()
        _git(self.repo, "init", "-q")
        _git(self.repo, "config", "user.email", "t@e.com")
        _git(self.repo, "config", "user.name", "T")
        (self.repo / ".aw" / "records").mkdir(parents=True)
        (self.repo / ".aw" / "system").mkdir(parents=True)
        packaged = versioning.resolve_version(engine.resolve_source_root(None))
        (self.repo / ".aw" / "system" / "VERSION").write_text(
            packaged + "\n", encoding="utf-8"
        )
        engine.emit_layout_artifacts(self.repo)
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-qm", "init")

    def test_rule_registered_with_warning_severity(self) -> None:
        spec = check_engine.RULE_REGISTRY.get("doctor.completion-loader-inactive")
        self.assertIsNotNone(spec)
        assert spec is not None
        self.assertEqual(spec.severity, "warning")

    def test_probe_completion_loaders_states_and_zero_overhead(self) -> None:
        # No drop-in installed -> zero probes called, zero findings
        called = []

        def fail_if_called(shell: str):
            called.append(shell)
            raise AssertionError("status_fn must not run when no drop-in is installed")

        checks, drifts = doctor.probe_completion_loaders(
            is_installed_fn=lambda _sh: False,
            status_fn=fail_if_called,
        )
        self.assertEqual(checks, [])
        self.assertEqual(drifts, [])
        self.assertEqual(called, [])

        # Mixed states across bash (active), zsh (inactive), fish (unknown)
        statuses = {
            "bash": completion.FrameworkStatus(
                shell="bash",
                present=True,
                reachable=completion.REACHABLE_YES,
                detail="BASH_COMPLETION_VERSINFO=2",
            ),
            "zsh": completion.FrameworkStatus(
                shell="zsh",
                present=True,
                reachable=completion.REACHABLE_NO,
                detail="compinit is not loaded in an interactive zsh shell",
            ),
            "fish": completion.FrameworkStatus(
                shell="fish",
                present=True,
                reachable=completion.REACHABLE_UNKNOWN,
                detail="no `fish` on PATH to probe",
            ),
        }
        checks, drifts = doctor.probe_completion_loaders(
            is_installed_fn=lambda _sh: True,
            status_fn=lambda sh: statuses[sh],
        )
        self.assertEqual([c["shell"] for c in checks], ["bash", "zsh", "fish"])
        for entry in checks:
            self.assertEqual(
                set(entry.keys()),
                {"shell", "dropin_dir", "present", "reachable", "detail"},
            )
        self.assertEqual(len(drifts), 1)
        d = drifts[0]
        self.assertEqual(d.location, "<completion>")
        self.assertEqual(d.rule, "doctor.completion-loader-inactive")
        self.assertEqual(d.severity, "warning")
        self.assertEqual(d.recovery, "aw completion install --shell zsh")
        self.assertIn("zsh", d.detail)
        self.assertIn("compinit is not loaded", d.detail)

    def test_probe_environment_zero_subprocesses_and_error_isolation(self) -> None:
        # When no drop-in is installed, probe_environment does not spawn shell completion probes.
        with mock.patch.object(
            completion,
            "completion_framework_status",
            side_effect=AssertionError("must not probe when nothing is installed"),
        ):
            env = doctor.probe_environment(self.repo)
        self.assertEqual(env.completion_checks, [])
        self.assertEqual(env.to_dict()["completion_checks"], [])
        self.assertFalse(
            any(d.rule == "doctor.completion-loader-inactive" for d in env.drift)
        )

        # Exceptions inside probe_completion_loaders never break other environment checks.
        with mock.patch.object(
            doctor, "probe_completion_loaders", side_effect=RuntimeError("probe boom")
        ):
            env_err = doctor.probe_environment(self.repo)
        self.assertEqual(env_err.layout, ".aw")
        self.assertEqual(env_err.completion_checks, [])

    def test_build_remediation_placeholder_free_runnable_command(self) -> None:
        d_with_rec = core.Drift(
            location="<completion>",
            rule="doctor.completion-loader-inactive",
            detail="zsh completion drop-in cannot load",
            severity="warning",
            recovery="aw completion install --shell zsh",
        )
        rem = doctor.build_remediation(d_with_rec, self.repo)
        self.assertEqual(rem.command, "aw completion install --shell zsh")
        self.assertIsNone(rem.file_path)
        self.assertNotIn("<", rem.command)
        self.assertNotIn(">", rem.command)
        self.assertIn("--enable-loader", rem.detailed_fix)

        for bad_rec in ("", "aw completion install --shell <shell>"):
            d_fallback = core.Drift(
                location="<completion>",
                rule="doctor.completion-loader-inactive",
                detail="completion drop-in cannot load",
                severity="warning",
                recovery=bad_rec,
            )
            rem_fb = doctor.build_remediation(d_fallback, self.repo)
            self.assertEqual(rem_fb.command, "aw completion install")
            self.assertIsNone(rem_fb.file_path)
            self.assertNotIn("<", rem_fb.command)
            self.assertNotIn(">", rem_fb.command)

    def test_render_human_report_completion_summary_and_env_count(self) -> None:
        from agent_workflows import term as T

        # Empty completion_checks omits Completion: line
        report_empty = doctor.DoctorReport(
            repo_root=self.repo,
            git=doctor.GitProbeResult(available=True, branch="main"),
            env=doctor.EnvironmentProbeResult(layout=".aw"),
            attention=doctor.AttentionProbeResult(),
            artifacts=doctor.ArtifactsProbeResult(),
            sanitizer=doctor.SanitizerProbeResult(),
            all_drift=[],
        )
        rendered_empty = doctor.render_human_report(report_empty, T.Term(color=False))
        self.assertNotIn("Completion:", rendered_empty)

        # Populated completion_checks renders active/inactive/unknown and counts finding under env
        inactive_drift = core.Drift(
            location="<completion>",
            rule="doctor.completion-loader-inactive",
            detail="zsh completion drop-in cannot load",
            severity="warning",
            recovery="aw completion install --shell zsh",
        )
        env = doctor.EnvironmentProbeResult(
            layout=".aw",
            completion_checks=[
                {
                    "shell": "bash",
                    "dropin_dir": "/tmp/bash",
                    "present": True,
                    "reachable": completion.REACHABLE_YES,
                    "detail": "ok",
                },
                {
                    "shell": "zsh",
                    "dropin_dir": "/tmp/zsh",
                    "present": True,
                    "reachable": completion.REACHABLE_NO,
                    "detail": "missing compinit",
                },
                {
                    "shell": "fish",
                    "dropin_dir": "/tmp/fish",
                    "present": True,
                    "reachable": completion.REACHABLE_UNKNOWN,
                    "detail": "no fish",
                },
            ],
            drift=[inactive_drift],
        )
        report = doctor.DoctorReport(
            repo_root=self.repo,
            git=doctor.GitProbeResult(available=True, branch="main"),
            env=env,
            attention=doctor.AttentionProbeResult(),
            artifacts=doctor.ArtifactsProbeResult(),
            sanitizer=doctor.SanitizerProbeResult(),
            all_drift=[inactive_drift],
        )
        rendered = doctor.render_human_report(report, T.Term(color=False))
        self.assertIn("Environment & Framework (1 finding(s))", rendered)
        self.assertIn(
            "Completion:  bash: active, zsh: inactive, fish: unknown", rendered
        )

    def test_inspect_repo_and_cli_parity_across_states(self) -> None:
        # 1. No drop-in installed -> clean exit 0, empty completion_checks
        res_none = doctor.inspect_repo(self.repo)
        self.assertEqual(res_none.exit_code, 0)
        env_ev = next(e for e in res_none.evidence if e.key == "env")
        self.assertEqual(env_ev.value["completion_checks"], [])

        # Install a real zsh drop-in inside the isolated fixture XDG_DATA_HOME
        completion.install_shell_completion("zsh")
        self.assertTrue(completion.is_completion_installed("zsh"))

        # 2. Installed + REACHABLE_YES -> exit 0, 0 completion findings
        with mock.patch.object(
            completion,
            "completion_framework_status",
            return_value=completion.FrameworkStatus(
                shell="zsh",
                present=True,
                reachable=completion.REACHABLE_YES,
                detail="in $fpath and compinit loaded",
            ),
        ):
            res_yes = doctor.inspect_repo(self.repo)
        self.assertEqual(res_yes.exit_code, 0)
        env_yes = next(e for e in res_yes.evidence if e.key == "env")
        self.assertEqual(len(env_yes.value["completion_checks"]), 1)
        self.assertEqual(env_yes.value["completion_checks"][0]["reachable"], "yes")

        # 3. Installed + REACHABLE_UNKNOWN -> exit 0, 0 completion findings
        with mock.patch.object(
            completion,
            "completion_framework_status",
            return_value=completion.FrameworkStatus(
                shell="zsh",
                present=True,
                reachable=completion.REACHABLE_UNKNOWN,
                detail="no `zsh` on PATH to probe",
            ),
        ):
            res_unk = doctor.inspect_repo(self.repo)
        self.assertEqual(res_unk.exit_code, 0)
        env_unk = next(e for e in res_unk.evidence if e.key == "env")
        self.assertEqual(env_unk.value["completion_checks"][0]["reachable"], "unknown")

        # 4. Installed + REACHABLE_NO -> exit 1, warning diagnostic across inspect_repo, --json, --agent --verbose, and human output
        inactive_status = completion.FrameworkStatus(
            shell="zsh",
            present=True,
            reachable=completion.REACHABLE_NO,
            detail="compinit is not loaded in an interactive zsh shell",
        )
        with mock.patch.object(
            completion, "completion_framework_status", return_value=inactive_status
        ):
            res_no = doctor.inspect_repo(self.repo)
            self.assertEqual(res_no.exit_code, 1)
            comp_diags = [
                d
                for d in res_no.diagnostics
                if d.rule == "doctor.completion-loader-inactive"
            ]
            self.assertEqual(len(comp_diags), 1)
            self.assertEqual(comp_diags[0].severity, "warning")
            self.assertIn("Completion:  zsh: inactive", res_no.data["human_rendered"])

            # CLI --json surface
            buf_json = io.StringIO()
            with redirect_stdout(buf_json):
                rc_json = cli.main(["doctor", "--json", "--dir", str(self.repo)])
            self.assertEqual(rc_json, 1)
            data_json = json.loads(buf_json.getvalue())

            # CLI --agent --verbose surface
            buf_agent = io.StringIO()
            with redirect_stdout(buf_agent):
                rc_agent = cli.main(
                    ["doctor", "--agent", "--verbose", "--dir", str(self.repo)]
                )
            self.assertEqual(rc_agent, 1)
            data_agent = json.loads(buf_agent.getvalue())

            for surface, payload in (("json", data_json), ("agent", data_agent)):
                diags = [
                    d
                    for d in payload.get("diagnostics", [])
                    if d.get("rule") == "doctor.completion-loader-inactive"
                ]
                self.assertEqual(len(diags), 1, surface)
                self.assertEqual(diags[0]["severity"], "warning", surface)
                ev_map = {e["key"]: e["value"] for e in payload.get("evidence", [])}
                self.assertEqual(
                    ev_map["env"]["completion_checks"][0]["shell"], "zsh", surface
                )
                self.assertEqual(
                    ev_map["env"]["completion_checks"][0]["reachable"], "no", surface
                )


class InlineCodeSpanExtractionAndDocReferenceTests(unittest.TestCase):
    """Behavioral regression tests for CommonMark 0.31.2 inline code spans in doctor."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _make_installed_aw_repo(self) -> Path:
        repo = self.root / "repo"
        (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "config" / "project.json").write_text(
            '{"schema_version": 2, "preset": "private-target",'
            ' "records_backend": "repository"}\n',
            encoding="utf-8",
        )
        (repo / ".aw" / "system" / "workflows").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "system" / "workflows" / "index.md").write_text(
            "# Index\n", encoding="utf-8"
        )
        (repo / ".aw" / "records" / "plans").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "records" / "plans" / "README.md").write_text(
            "# Plans\n", encoding="utf-8"
        )
        (repo / ".aw" / "records" / "specs").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "records" / "specs" / "README.md").write_text(
            "# Specs\n", encoding="utf-8"
        )
        return repo

    def test_single_double_and_triple_backtick_spans_including_line_start_triple(
        self,
    ) -> None:
        """Case 1: single-, double-, and triple-backtick spans including quoted citation and line-start triple."""
        md = (
            'Cite as `` `path` "text" `` or `plans/README.md`.\n'
            "``` ``inner`` `more` ``` followed by `specs/README.md`.\n"
        )
        spans = doctor.extract_inline_code_spans(md)
        self.assertEqual(
            spans,
            [
                '`path` "text"',
                "plans/README.md",
                "``inner`` `more`",
                "specs/README.md",
            ],
        )

    def test_double_backtick_with_inner_backticks_preserves_following_doc_references(
        self,
    ) -> None:
        """Case 2: valid and dangling paths on same and later lines after double-backtick span."""
        repo = self._make_installed_aw_repo()
        readme = repo / ".aw" / "records" / "README.md"
        readme_text = (
            'Use `` `path` "text" `` then see `plans/README.md` and `missing/same-line.md`.\n'
            "Also see `specs/README.md` and `missing/later-line.md`.\n"
        )
        readme.write_text(readme_text, encoding="utf-8")

        direct_findings = doctor._extract_dangling_references(
            repo,
            readme,
            readme_text,
            layout="aw",
            records_root=repo / ".aw" / "records",
        )
        self.assertEqual(
            [d.detail for d in direct_findings],
            ["missing/same-line.md", "missing/later-line.md"],
        )

        # End-to-end probe_installed_doc_references across AGENTS.md managed block and records README
        agents = repo / "AGENTS.md"
        agents.write_text(
            "<!-- aw:block -->\n"
            'Citation form: `` `path` "text" ``; see `.aw/system/workflows/index.md` and `.aw/records/missing-agents.md`.\n'
            "Next line: `.aw/records/plans/README.md`.\n"
            "<!-- /aw:block -->\n",
            encoding="utf-8",
        )
        probe_findings = doctor.probe_installed_doc_references(repo)
        self.assertEqual(
            [(d.location, d.rule, d.detail) for d in probe_findings],
            [
                (
                    ".aw/records/README.md",
                    "doctor.dangling-doc-reference",
                    "missing/later-line.md",
                ),
                (
                    ".aw/records/README.md",
                    "doctor.dangling-doc-reference",
                    "missing/same-line.md",
                ),
                (
                    "AGENTS.md",
                    "doctor.dangling-doc-reference",
                    ".aw/records/missing-agents.md",
                ),
            ],
        )

        # Removing the dangling tokens leaves zero findings despite double-backtick inner backticks
        readme.write_text(
            'Use `` `path` "text" `` then see `plans/README.md`.\n'
            "Also see `specs/README.md`.\n",
            encoding="utf-8",
        )
        agents.write_text(
            "<!-- aw:block -->\n"
            'Citation form: `` `path` "text" ``; see `.aw/system/workflows/index.md`.\n'
            "Next line: `.aw/records/plans/README.md`.\n"
            "<!-- /aw:block -->\n",
            encoding="utf-8",
        )
        self.assertEqual(doctor.probe_installed_doc_references(repo), [])

    def test_commonmark_section_6_1_space_stripping(self) -> None:
        """Case 3: single padding stripped, double reduced by one per side, all-spaces and single-sided preserved."""
        md = (
            "`` foo `` "
            "``  foo  `` "
            "` ` "
            "`  ` "
            "``   `` "
            "` foo` "
            "`foo ` "
            "`` foo`` "
            "``foo ``"
        )
        self.assertEqual(
            doctor.extract_inline_code_spans(md),
            [
                "foo",
                " foo ",
                " ",
                "  ",
                "   ",
                " foo",
                "foo ",
                " foo",
                "foo ",
            ],
        )

    def test_multiline_soft_wrapped_span_and_blank_line_paragraph_isolation(
        self,
    ) -> None:
        """Case 4: soft-wrapped multi-line double-backtick span in one paragraph and blank-line isolation."""
        md = (
            "Wrapped `` `path`\r\n"
            '"text" `` and ``\n'
            "plans/README.md\n"
            "`` end.\n"
            "\n"
            "Unmatched `backtick in paragraph two.\n"
            "\n"
            "Paragraph three has `specs/README.md` cleanly.\n"
        )
        self.assertEqual(
            doctor.extract_inline_code_spans(md),
            [
                '`path` "text"',
                "plans/README.md",
                "specs/README.md",
            ],
        )

    def test_unmatched_multi_backtick_openers_leave_single_backtick_spans_intact(
        self,
    ) -> None:
        """Case 5: unmatched multi-backtick openers remain literal and do not break later single-backtick spans."""
        md = (
            "An unmatched `` opener before `plans/README.md` "
            "and an unmatched ``` opener before `specs/README.md`.\n"
        )
        self.assertEqual(
            doctor.extract_inline_code_spans(md),
            ["plans/README.md", "specs/README.md"],
        )

        # Repeated unmatched backtick runs in one paragraph stay linear and preserve later single spans
        repeated_md = (
            "Matched ``first`` then trailing unmatched `` before `plans/README.md` "
            "and stray ```` before `specs/README.md`.\n"
        )
        self.assertEqual(
            doctor.extract_inline_code_spans(repeated_md),
            ["first", "plans/README.md", "specs/README.md"],
        )

        repo = self._make_installed_aw_repo()
        readme = repo / ".aw" / "records" / "README.md"
        findings = doctor._extract_dangling_references(
            repo,
            readme,
            "Stray `` before `plans/README.md` and `missing/after-stray.md`.\n",
            layout="aw",
            records_root=repo / ".aw" / "records",
        )
        self.assertEqual([d.detail for d in findings], ["missing/after-stray.md"])

    def test_fenced_code_blocks_skipped_including_tilde_and_list_indented(
        self,
    ) -> None:
        """Case 6: backtick and tilde fenced code blocks (including list-indented fences) are skipped."""
        md = (
            "Before `plans/README.md`.\n"
            "```markdown\n"
            "Inside backtick fence `missing/in-backtick-fence.md`\n"
            "~~~\n"
            "Still inside backtick fence `missing/still-in-backtick.md`\n"
            "````\n"
            "- List item:\n"
            "  ~~~text\n"
            "  Inside indented tilde fence `missing/in-tilde-fence.md`\n"
            "  ```\n"
            "  Still inside tilde fence `missing/still-in-tilde.md`\n"
            "  ~~~\n"
            "After `missing/outside-fence.md` and `specs/README.md`.\n"
        )
        self.assertEqual(
            doctor.extract_inline_code_spans(md),
            [
                "plans/README.md",
                "missing/outside-fence.md",
                "specs/README.md",
            ],
        )

        repo = self._make_installed_aw_repo()
        readme = repo / ".aw" / "records" / "README.md"
        readme.write_text(md, encoding="utf-8")
        probe_findings = doctor.probe_installed_doc_references(repo)
        self.assertEqual(
            [(d.location, d.detail) for d in probe_findings],
            [(".aw/records/README.md", "missing/outside-fence.md")],
        )

    def test_backslash_escapes_outside_vs_literal_backslashes_inside_spans(
        self,
    ) -> None:
        """Case 7: backslash-escaped backticks outside spans vs literal backslashes inside spans."""
        md = (
            r"Escaped \`not/a/span.md\` and escaped backslash \\`plans/README.md` "
            r"and triple \\\`still/not.md\` "
            r"and literal inside `foo\` plus ``bar\`baz``."
        )
        self.assertEqual(
            doctor.extract_inline_code_spans(md),
            [
                "plans/README.md",
                "foo\\",
                "bar\\`baz",
            ],
        )

    def test_gitignored_runtime_paths_not_flagged_in_clean_worktree(self) -> None:
        """Gitignored runtime paths do not false-positive in clean worktrees, while real missing docs still flag."""
        repo = self._make_installed_aw_repo()
        readme = repo / ".aw" / "records" / "README.md"
        readme.write_text(
            "Runtime paths: `.aw/state/`, `.aw/workflow-artifacts/`, "
            "`.aw/records/prompts/untracked/`, `.aw/records/comms/untracked/inbox/`, "
            "and a broken link `missing/really-broken.md`.\n",
            encoding="utf-8",
        )
        probe_findings = doctor.probe_installed_doc_references(repo)
        self.assertEqual(
            [(d.location, d.detail) for d in probe_findings],
            [(".aw/records/README.md", "missing/really-broken.md")],
        )


if __name__ == "__main__":
    unittest.main()
