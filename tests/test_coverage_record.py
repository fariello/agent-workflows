"""Tests for agent_workflows/coverage_record.py (spec 76hik-sih74 2.5e, IPD 66zag-kat16 E-03, E-06)."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from agent_workflows import artifact_meta, coverage_record, runner_profiles
from agent_workflows import ipd_lifecycle as LC
from agent_workflows import ipd_lint as L
from agent_workflows import ipd_schema as S
from agent_workflows import runner_shared as rs
from tests import support
from tests.record_builder import RecordBuilder, assert_field


def _init_git(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True)
    (root / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")


def _commit_all(root: Path, message: str) -> None:
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", message], cwd=root, check=True)


class TestCoverageRecordReadWrite(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        self.plan_path = Path(
            RecordBuilder(self.root).plan(
                id6="abc123",
                title="demo",
                when="2026-10-04",
                slug="demo",
                set="demo",
                order=1,
                status="approved",
                readiness="go-pending-approval",
                approval="2026-10-04, human: approved",
                scope_paths="agent_workflows/demo.py",
                body="## Goal\n"
                + support.ready_plan_text(plan_id="abc123").split("\n## Goal\n", 1)[1],
            )
        )
        self.plan_text = self.plan_path.read_text(encoding="utf-8")
        _commit_all(self.root, "initial commit")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_read_absent(self) -> None:
        rec = coverage_record.read(
            self.plan_text, plan_path=self.plan_path, repo=self.root
        )
        self.assertEqual(rec.verdict, "absent")
        self.assertEqual(rec.fingerprint, "")
        self.assertEqual(rec.date, "")
        self.assertEqual(rec.model, "")
        self.assertEqual(rec.quotes, ())
        self.assertFalse(
            coverage_record.is_current(
                self.plan_text, plan_path=self.plan_path, repo=self.root
            )
        )

    def test_write_and_read_fail(self) -> None:
        quotes = [
            "obligation one from the orchestrator",
            "obligation two from the orchestrator",
        ]
        written = coverage_record.write(
            self.plan_path,
            "fail",
            quotes=quotes,
            model="claude-sonnet-4-6",
            tool="aw oc run",
            commit=False,
            repo=self.root,
        )
        self.assertTrue(written)

        updated_text = self.plan_path.read_text(encoding="utf-8")
        assert_field(self.plan_path, "coverage", "fail")
        st = artifact_meta.read(
            "abc123", project_context=artifact_meta.legacy_context(self.root)
        )
        self.assertTrue(st.fields.get("coverage_fingerprint"))
        self.assertIn("## Coverage findings", updated_text)
        self.assertIn('- "obligation one from the orchestrator"', updated_text)
        self.assertIn('- "obligation two from the orchestrator"', updated_text)
        log_text = (self.root / ".aw" / "records" / "meta" / "abc123.jsonl").read_text(
            encoding="utf-8"
        )
        self.assertIn("fingerprint ", log_text)
        self.assertIn("model claude-sonnet-4-6", log_text)

        # Check section ordering: ## Coverage findings must precede ## Validation and cross-check
        cov_idx = updated_text.find("## Coverage findings")
        val_idx = updated_text.find("## Validation and cross-check")
        self.assertNotEqual(cov_idx, -1)
        self.assertNotEqual(val_idx, -1)
        self.assertLess(cov_idx, val_idx)

        # Read back
        rec = coverage_record.read(
            updated_text, plan_path=self.plan_path, repo=self.root
        )
        self.assertEqual(rec.verdict, "fail")
        self.assertEqual(rec.quotes, tuple(quotes))
        self.assertEqual(rec.model, "claude-sonnet-4-6")
        self.assertTrue(rec.fingerprint)
        self.assertTrue(
            coverage_record.is_current(
                updated_text, plan_path=self.plan_path, repo=self.root
            )
        )

        # Must lint conforming
        lint_res = L.lint_file(self.plan_path, checkpoint="author")
        self.assertEqual(
            lint_res.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in lint_res.diagnostics],
        )

    def test_checklist_edit_makes_is_current_false(self) -> None:
        coverage_record.write(
            self.plan_path,
            "fail",
            quotes=["uncovered obligation"],
            model="test-model",
            tool="aw oc run",
            commit=False,
            repo=self.root,
        )
        text_after_write = self.plan_path.read_text(encoding="utf-8")
        self.assertTrue(
            coverage_record.is_current(
                text_after_write, plan_path=self.plan_path, repo=self.root
            )
        )

        # Modifying a checklist item modifies probe_cache_digest
        edited_text = text_after_write.replace("- [ ] E-01 ", "- [ ] E-01 edited ", 1)
        self.assertFalse(
            coverage_record.is_current(
                edited_text, plan_path=self.plan_path, repo=self.root
            )
        )

    def test_write_pass_removes_findings_and_lints_conforming(self) -> None:
        # First write fail with findings
        coverage_record.write(
            self.plan_path,
            "fail",
            quotes=["first obligation"],
            model="model-a",
            tool="aw oc run",
            commit=False,
            repo=self.root,
        )
        self.assertIn(
            "## Coverage findings", self.plan_path.read_text(encoding="utf-8")
        )

        # Then overwrite with pass
        coverage_record.write(
            self.plan_path,
            "pass",
            quotes=[],
            model="model-a",
            tool="aw oc run",
            commit=False,
            repo=self.root,
        )
        pass_text = self.plan_path.read_text(encoding="utf-8")
        assert_field(self.plan_path, "coverage", "pass")
        self.assertNotIn("## Coverage findings", pass_text)

        rec = coverage_record.read(pass_text, plan_path=self.plan_path, repo=self.root)
        self.assertEqual(rec.verdict, "pass")
        self.assertEqual(rec.quotes, ())
        self.assertTrue(
            coverage_record.is_current(
                pass_text, plan_path=self.plan_path, repo=self.root
            )
        )

        lint_res = L.lint_file(self.plan_path, checkpoint="author")
        self.assertEqual(
            lint_res.disposition,
            S.DISPOSITION_CONFORMING,
            [d.message for d in lint_res.diagnostics],
        )

    def test_host_default_model_token(self) -> None:
        coverage_record.write(
            self.plan_path,
            "pass",
            quotes=[],
            model="",
            tool="aw oc run",
            commit=False,
            repo=self.root,
        )
        log_text = (self.root / ".aw" / "records" / "meta" / "abc123.jsonl").read_text(
            encoding="utf-8"
        )
        self.assertIn("model by host-default", log_text)
        text = self.plan_path.read_text(encoding="utf-8")
        rec = coverage_record.read(text, plan_path=self.plan_path, repo=self.root)
        self.assertEqual(rec.model, "by host-default")

    def test_metadata_replacement_in_place(self) -> None:
        coverage_record.write(
            self.plan_path,
            "fail",
            quotes=["foo"],
            model="m1",
            tool="aw oc run",
            commit=False,
            repo=self.root,
        )
        coverage_record.write(
            self.plan_path,
            "pass",
            quotes=[],
            model="m2",
            tool="aw agy run",
            commit=False,
            repo=self.root,
        )
        assert_field(self.plan_path, "status", "approved")
        assert_field(self.plan_path, "coverage", "pass")
        text = self.plan_path.read_text(encoding="utf-8")
        rec = coverage_record.read(text, plan_path=self.plan_path, repo=self.root)
        self.assertEqual(rec.verdict, "pass")
        self.assertEqual(rec.model, "m2")
        self.assertTrue(rec.fingerprint)

    def test_coverage_record_retained_across_model_preference_change(self) -> None:
        """Spec 43hub-hab25 R-7 / A-9: changing model preference keeps a current verdict and model A attribution."""
        store_path = self.root / "runner-profiles.json"
        cfg = runner_profiles.empty_config(source=store_path, present=True)
        cfg = runner_profiles.add_profile(
            cfg,
            "prof-a",
            runner_profiles.LaunchProfile(runner="oc", model="vendor/model-a"),
        )
        cfg = runner_profiles.add_profile(
            cfg,
            "prof-b",
            runner_profiles.LaunchProfile(runner="oc", model="vendor/model-b"),
        )
        cfg = runner_profiles.set_role(cfg, "verify", "prof-a")
        runner_profiles.save(cfg, store_path)

        loaded_a = runner_profiles.load(store_path)
        resolved_a = runner_profiles.resolve(loaded_a, runner="oc")
        self.assertEqual(resolved_a.verify_with, "prof-a")
        self.assertEqual(
            resolved_a.provenance["verify_with"], runner_profiles.PROVENANCE_ROLE_MAP
        )
        verifier_a = runner_profiles.resolve(
            loaded_a, runner="oc", profile=resolved_a.verify_with
        )
        self.assertEqual(verifier_a.model, "vendor/model-a")

        # Write a current coverage verdict under model A.
        write_res = coverage_record.write(
            self.plan_path,
            coverage_record.COVERAGE_PASS,
            quotes=(),
            model=verifier_a.model,
            tool="aw oc run",
            commit=False,
            repo=self.root,
        )
        self.assertTrue(write_res.written)

        # Switch the configured model preference to model B in runner_profiles and in run state.
        cfg_b = runner_profiles.set_role(loaded_a, "verify", "prof-b")
        runner_profiles.save(cfg_b, store_path)
        loaded_b = runner_profiles.load(store_path)
        resolved_b = runner_profiles.resolve(loaded_b, runner="oc")
        self.assertEqual(resolved_b.verify_with, "prof-b")
        verifier_b = runner_profiles.resolve(
            loaded_b, runner="oc", profile=resolved_b.verify_with
        )
        self.assertEqual(verifier_b.model, "vendor/model-b")

        plan_text = self.plan_path.read_text(encoding="utf-8")
        self.assertTrue(
            coverage_record.is_current(
                plan_text, plan_path=self.plan_path, repo=self.root
            )
        )

        def fail_if_called(*args, **kwargs):
            self.fail(
                "probe_orchestrator must serve the current cached verdict without calling the model asker"
            )

        state = {
            "options": {
                "model": verifier_b.model,
                "verify_model": verifier_b.model,
            }
        }
        target = rs.ProbeTarget(
            id6="abc123",
            position=0,
            setid="demo",
            path=self.plan_path,
            text=plan_text,
        )
        outcome = rs.probe_orchestrator(
            state,
            target,
            repo=self.root,
            host="oc",
            retry_budget=0,
            asker=fail_if_called,
            commit=False,
        )

        self.assertTrue(outcome.cached)
        self.assertEqual(outcome.calls, 0)
        self.assertEqual(outcome.answer, rs.PROBE_ANSWER_NO_EXECUTIONS)
        self.assertIn("vendor/model-a", outcome.detail)
        self.assertNotIn("vendor/model-b", outcome.detail)

        rec = coverage_record.read(plan_text, plan_path=self.plan_path, repo=self.root)
        self.assertEqual(rec.verdict, coverage_record.COVERAGE_PASS)
        self.assertEqual(rec.model, "vendor/model-a")

    def test_fail_coverage_record_retained_across_model_preference_change(self) -> None:
        """Spec 43hub-hab25 R-7 / A-9: a fail coverage verdict also stays valid with model A attribution."""
        quotes = ("orchestrator obligation not covered by any child",)
        write_res = coverage_record.write(
            self.plan_path,
            coverage_record.COVERAGE_FAIL,
            quotes=quotes,
            model="vendor/model-a",
            tool="aw oc run",
            commit=False,
            repo=self.root,
        )
        self.assertTrue(write_res.written)

        plan_text = self.plan_path.read_text(encoding="utf-8")
        self.assertTrue(
            coverage_record.is_current(
                plan_text, plan_path=self.plan_path, repo=self.root
            )
        )

        def fail_if_called(*args, **kwargs):
            self.fail("cached fail verdict must not re-invoke the model asker")

        state = {"options": {"model": "vendor/model-b"}}
        target = rs.ProbeTarget(
            id6="abc123",
            position=0,
            setid="demo",
            path=self.plan_path,
            text=plan_text,
        )
        outcome = rs.probe_orchestrator(
            state,
            target,
            repo=self.root,
            host="oc",
            retry_budget=0,
            asker=fail_if_called,
            commit=False,
        )

        self.assertTrue(outcome.cached)
        self.assertEqual(outcome.calls, 0)
        self.assertEqual(outcome.answer, rs.PROBE_ANSWER_EXECUTIONS)
        self.assertEqual(outcome.quotes, quotes)
        self.assertIn("vendor/model-a", outcome.detail)
        rec = coverage_record.read(plan_text, plan_path=self.plan_path, repo=self.root)
        self.assertEqual(rec.verdict, coverage_record.COVERAGE_FAIL)
        self.assertEqual(rec.model, "vendor/model-a")
        self.assertEqual(rec.quotes, quotes)


class TestCoverageFingerprintInvariance(unittest.TestCase):
    def setUp(self) -> None:
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _init_git(self.root)
        self.plan_path = Path(
            RecordBuilder(self.root).plan(
                id6="abc123",
                title="demo",
                when="2026-10-04",
                slug="demo",
                set="demo",
                order=1,
                status="approved",
                readiness="go-pending-approval",
                approval="2026-10-04, human: approved",
                scope_paths="agent_workflows/demo.py",
                body="## Goal\n"
                + support.ready_plan_text(plan_id="abc123").split("\n## Goal\n", 1)[1],
            )
        )
        self.plan_text = self.plan_path.read_text(encoding="utf-8")
        _commit_all(self.root, "initial commit")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _state(self):
        return artifact_meta.read(
            "abc123", project_context=artifact_meta.legacy_context(self.root)
        )

    def test_fingerprints_unchanged_and_receipt_stays_current(self) -> None:
        # Begin execution to write real begin receipt
        begin_result = LC.begin(
            self.root, self.plan_path, "opencode/test", timestamp="2026-10-06T12:00:00Z"
        )
        self.assertEqual(begin_result.exit_code, LC.EXIT_OK, begin_result.message)
        receipt = begin_result.receipt
        self.assertIsNotNone(receipt)

        orig_text = self.plan_path.read_text(encoding="utf-8")
        orig_state = self._state()
        self.assertTrue(LC.receipt_is_current(receipt, orig_text, state=orig_state))

        orig_probe_digest = rs.probe_cache_digest(orig_text)
        orig_frozen_digest = LC.frozen_region_digest(orig_text, state=orig_state)

        # 1. Record fail coverage answer
        written = coverage_record.write(
            self.plan_path,
            "fail",
            quotes=["some uncovered obligation"],
            model="model-test",
            tool="aw oc run",
            commit=False,
            repo=self.root,
        )
        self.assertTrue(written)

        text_fail = self.plan_path.read_text(encoding="utf-8")
        state_fail = self._state()
        self.assertEqual(rs.probe_cache_digest(text_fail), orig_probe_digest)
        self.assertEqual(
            LC.frozen_region_digest(text_fail, state=state_fail), orig_frozen_digest
        )
        self.assertTrue(LC.receipt_is_current(receipt, text_fail, state=state_fail))

        # 2. Record pass coverage answer
        written_pass = coverage_record.write(
            self.plan_path,
            "pass",
            quotes=[],
            model="model-test",
            tool="aw oc run",
            commit=False,
            repo=self.root,
        )
        self.assertTrue(written_pass)

        text_pass = self.plan_path.read_text(encoding="utf-8")
        state_pass = self._state()
        self.assertEqual(rs.probe_cache_digest(text_pass), orig_probe_digest)
        self.assertEqual(
            LC.frozen_region_digest(text_pass, state=state_pass), orig_frozen_digest
        )
        self.assertTrue(LC.receipt_is_current(receipt, text_pass, state=state_pass))
