"""Tests for plan findings severity gating in `aw commit` and `aw work begin` (IPD 73qiz-wuy53).

Covers:
  E-03 / V-03: `aw commit` passes with non-blocking advisory on `warning` findings, refuses on
               `error` findings and unregistered rules (default error), and names both in mixed cases.
  E-04 / V-04: `aw work begin` allocates with non-blocking advisory on `warning` findings, refuses
               without lease on `error` findings, and end-to-end unpatched misnamed plan refuses on
               error without warning-tier findings.
"""

from __future__ import annotations

import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from agent_workflows import artifact_core, check_engine, cli
from tests import support
from tests.record_builder import RecordBuilder

_PLAN = RecordBuilder().plan(
    title="Demo work plan",
    when="2026-08-28",
    plan_role="child",
    scope_paths="src/, tests/",
    item_dependencies="none",
    status="approved",
    priority="medium",
    work_kind="chore",
    set="wk",
    order=1,
    highest_e_allocated="01",
    author="tester",
    id6="wk0001",
    history=["- 2026-08-28 approved (aw set): approved"],
    body="## Goal\nA real goal statement.\n\n## Detailed Implementation Checklist (TODO)\n\n### Task group 1: work\n- [ ] E-01 Do a real observable thing.\n  - Depends on: none\n  - Expected outcome: a real observable result.\n  - Execution state: pending\n\n## Validation and cross-check (verify before reporting done)\n- [ ] V-01 validates E-01\n  - Required evidence: a real falsifiable evidence statement.\n  - Observed evidence:\n  - Result: pending\n\n## Approval and execution gate\n- Size assessment: standard\n- Cohesion rationale: not required",
    text_only=True,
)

_BAD_PLAN = RecordBuilder().plan(
    title="Bad name plan",
    when="2026-08-28",
    plan_role="child",
    scope_paths="src/, tests/",
    item_dependencies="none",
    status="approved",
    priority="medium",
    work_kind="chore",
    set="wk",
    order=2,
    highest_e_allocated="01",
    author="tester",
    id6="bad001",
    history=["- 2026-08-28 approved (aw set): approved"],
    body="## Goal\nA real goal statement.\n\n## Detailed Implementation Checklist (TODO)\n\n### Task group 1: work\n- [ ] E-01 Do something.\n  - Depends on: none\n  - Expected outcome: done.\n  - Execution state: pending\n\n## Validation and cross-check (verify before reporting done)\n- [ ] V-01 validates E-01\n  - Required evidence: evidence.\n  - Observed evidence:\n  - Result: pending\n\n## Approval and execution gate\n- Size assessment: standard\n- Cohesion rationale: not required",
    text_only=True,
)


class WorkGateSeverityTest(unittest.TestCase):
    def setUp(self):
        support.declare_execution_role(self)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(
            ["git", "config", "user.email", "t@e.com"], cwd=self.root, check=True
        )
        subprocess.run(["git", "config", "user.name", "T"], cwd=self.root, check=True)
        self.plans = self.root / ".aw" / "records" / "plans" / "pending"
        self.plans.mkdir(parents=True)
        self.plan_path = RecordBuilder(self.root).plan(
            title="Demo work plan",
            slug="demo",
            when="2026-08-28",
            plan_role="child",
            scope_paths="src/, tests/",
            item_dependencies="none",
            status="approved",
            priority="medium",
            work_kind="chore",
            set="wk",
            order=1,
            highest_e_allocated="01",
            author="tester",
            id6="wk0001",
            history=["- 2026-08-28 approved (aw set): approved"],
            body="## Goal\nA real goal statement.\n\n## Detailed Implementation Checklist (TODO)\n\n### Task group 1: work\n- [ ] E-01 Do a real observable thing.\n  - Depends on: none\n  - Expected outcome: a real observable result.\n  - Execution state: pending\n\n## Validation and cross-check (verify before reporting done)\n- [ ] V-01 validates E-01\n  - Required evidence: a real falsifiable evidence statement.\n  - Observed evidence:\n  - Result: pending\n\n## Approval and execution gate\n- Size assessment: standard\n- Cohesion rationale: not required",
        )
        (self.root / "src").mkdir()
        (self.root / "tests").mkdir()
        (self.root / "src" / "f.py").write_text("print('hello')\n", encoding="utf-8")
        # gitignore the worktrees + state so the throwaway repo does not embed them
        (self.root / ".gitignore").write_text(
            ".aw/worktrees/\n.aw/state/\n", encoding="utf-8"
        )
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=self.root, check=True)

    def _run(self, argv: list[str]) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = cli.main(argv)
            except SystemExit as e:
                rc = e.code if isinstance(e.code, int) else 1
        output = out.getvalue() + err.getvalue()
        return rc, output

    # ----------------------------------------------------------------------------------
    # Baseline check
    # ----------------------------------------------------------------------------------

    def test_fixture_baseline_clean_of_warnings_and_errors(self):
        """Confirm the unpatched fixture plan produces no warning or error findings."""
        drifts = check_engine.check_type(self.root, "plans")
        target = str(self.plan_path.resolve())
        plan_drifts = [
            check_engine.enrich_drift(d)
            for d in drifts
            if str(Path(d.location).resolve()) == target
        ]
        blocking_or_advisory = [
            ed for ed in plan_drifts if ed.severity in ("warning", "error")
        ]
        self.assertEqual(
            blocking_or_advisory,
            [],
            f"Fixture must be clean of warning/error findings; got: {[(ed.severity, ed.rule) for ed in plan_drifts]}",
        )

    # ----------------------------------------------------------------------------------
    # aw commit cases (E-03)
    # ----------------------------------------------------------------------------------

    def test_commit_warning_drift_commits_with_advisory(self):
        """(a) warning-severity finding prints advisory notice and permits commit."""
        (self.root / "src" / "f.py").write_text("print('modified')\n", encoding="utf-8")
        drift = artifact_core.Drift(
            str(self.plan_path),
            "check.review-decision-unescalated",
            "probe unescalated",
        )
        with mock.patch.object(check_engine, "check_type", return_value=[drift]):
            rc, out = self._run(
                [
                    "commit",
                    "wk0001",
                    "--dir",
                    str(self.root),
                    "-m",
                    "update f",
                    "--",
                    "src/f.py",
                ]
            )
        self.assertEqual(rc, 0, f"Expected rc 0, got {rc}. Output:\n{out}")
        self.assertIn("advisory", out)
        self.assertIn("check.review-decision-unescalated", out)
        # Verify commit succeeded
        show = subprocess.check_output(
            ["git", "show", "--stat", "HEAD"], cwd=self.root, text=True
        )
        self.assertIn("src/f.py", show)

    def test_commit_error_drift_refuses_without_committing(self):
        """(b) error-severity finding refuses commit with rc 1 and leaves HEAD unchanged."""
        (self.root / "src" / "f.py").write_text("print('modified')\n", encoding="utf-8")
        head_before = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=self.root, text=True
        ).strip()
        drift = artifact_core.Drift(
            str(self.plan_path), "check.name-nonconformant", "probe bad name"
        )
        with mock.patch.object(check_engine, "check_type", return_value=[drift]):
            rc, out = self._run(
                [
                    "commit",
                    "wk0001",
                    "--dir",
                    str(self.root),
                    "-m",
                    "update f",
                    "--",
                    "src/f.py",
                ]
            )
        self.assertEqual(rc, 1, f"Expected rc 1, got {rc}. Output:\n{out}")
        self.assertIn("refusing", out)
        self.assertIn("check.name-nonconformant", out)
        head_after = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=self.root, text=True
        ).strip()
        self.assertEqual(head_before, head_after)

    def test_commit_unregistered_rule_refuses_fail_closed(self):
        """(c) unregistered rule id defaults to error severity and refuses commit."""
        (self.root / "src" / "f.py").write_text("print('modified')\n", encoding="utf-8")
        head_before = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=self.root, text=True
        ).strip()
        drift = artifact_core.Drift(
            str(self.plan_path),
            "check.gatesev-probe-unregistered",
            "probe unregistered",
        )
        with mock.patch.object(check_engine, "check_type", return_value=[drift]):
            rc, out = self._run(
                [
                    "commit",
                    "wk0001",
                    "--dir",
                    str(self.root),
                    "-m",
                    "update f",
                    "--",
                    "src/f.py",
                ]
            )
        self.assertEqual(rc, 1, f"Expected rc 1, got {rc}. Output:\n{out}")
        self.assertIn("refusing", out)
        self.assertIn("check.gatesev-probe-unregistered", out)
        head_after = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=self.root, text=True
        ).strip()
        self.assertEqual(head_before, head_after)

    def test_commit_mixed_warning_and_error_refuses_and_names_both(self):
        """(d) one warning plus one error refuses commit and names both rules."""
        (self.root / "src" / "f.py").write_text("print('modified')\n", encoding="utf-8")
        head_before = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=self.root, text=True
        ).strip()
        drifts = [
            artifact_core.Drift(
                str(self.plan_path),
                "check.review-decision-unescalated",
                "probe unescalated",
            ),
            artifact_core.Drift(
                str(self.plan_path), "check.name-nonconformant", "probe bad name"
            ),
        ]
        with mock.patch.object(check_engine, "check_type", return_value=drifts):
            rc, out = self._run(
                [
                    "commit",
                    "wk0001",
                    "--dir",
                    str(self.root),
                    "-m",
                    "update f",
                    "--",
                    "src/f.py",
                ]
            )
        self.assertEqual(rc, 1, f"Expected rc 1, got {rc}. Output:\n{out}")
        self.assertIn("check.review-decision-unescalated", out)
        self.assertIn("check.name-nonconformant", out)
        head_after = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=self.root, text=True
        ).strip()
        self.assertEqual(head_before, head_after)

    def test_commit_scope_drift_commits_with_advisory(self):
        """IPD 43dug-beg77 E-03: check.scope-drift finding prints advisory notice and permits commit."""
        (self.root / "src" / "f.py").write_text(
            "print('modified scope')\n", encoding="utf-8"
        )
        drift = artifact_core.Drift(
            str(self.plan_path),
            "check.scope-drift",
            "probe scope drift",
        )
        with mock.patch.object(check_engine, "check_type", return_value=[drift]):
            rc, out = self._run(
                [
                    "commit",
                    "wk0001",
                    "--dir",
                    str(self.root),
                    "-m",
                    "update f with scope drift",
                    "--",
                    "src/f.py",
                ]
            )
        self.assertEqual(rc, 0, f"Expected rc 0, got {rc}. Output:\n{out}")
        self.assertIn("advisory", out)
        self.assertIn("check.scope-drift", out)
        # Verify commit succeeded
        show = subprocess.check_output(
            ["git", "show", "--stat", "HEAD"], cwd=self.root, text=True
        )
        self.assertIn("src/f.py", show)

    def test_scope_drift_registered_severity_is_error(self):
        """IPD 43dug-beg77 E-05: check.scope-drift registered severity must be error.

        Honest blast radius: lowering error -> warning moves the aw commit / aw work begin
        lifecycle partition ONLY. aw check, CI, aw doctor, and the opt-in pre-commit hook
        all still fail closed at warning because drift_exit_code exempts only info and the
        hook is severity-blind; only a lowering to info would retire them. The registry
        assertion pins the declared contract and catches any lowering to info outright,
        without relying on vacuous assertions on severity-blind consumers.
        """
        self.assertEqual(
            check_engine.rule_spec("check.scope-drift").severity,
            "error",
        )

    # ----------------------------------------------------------------------------------
    # aw work begin cases (E-04)
    # ----------------------------------------------------------------------------------

    def test_work_begin_scope_drift_allocates_with_advisory(self):
        """IPD 43dug-beg77 E-06: check.scope-drift finding prints advisory notice and allocates worktree."""
        drift = artifact_core.Drift(
            str(self.plan_path),
            "check.scope-drift",
            "probe scope drift",
        )
        with mock.patch.object(check_engine, "check_type", return_value=[drift]):
            rc, out = self._run(["work", "begin", "wk0001", "--dir", str(self.root)])
        self.assertEqual(rc, 0, f"Expected rc 0, got {rc}. Output:\n{out}")
        self.assertIn("allocated worktree", out)
        self.assertIn("advisory", out)
        self.assertIn("check.scope-drift", out)
        lease_file = self.root / ".aw" / "state" / "work" / "wk0001" / "work-lease.json"
        self.assertTrue(lease_file.is_file(), "Lease file must exist after allocation")

    def test_work_begin_warning_drift_allocates_with_advisory(self):
        """(a) warning-severity finding prints advisory notice and allocates worktree."""
        drift = artifact_core.Drift(
            str(self.plan_path),
            "check.review-decision-unescalated",
            "probe unescalated",
        )
        with mock.patch.object(check_engine, "check_type", return_value=[drift]):
            rc, out = self._run(["work", "begin", "wk0001", "--dir", str(self.root)])
        self.assertEqual(rc, 0, f"Expected rc 0, got {rc}. Output:\n{out}")
        self.assertIn("allocated worktree", out)
        self.assertIn("advisory", out)
        self.assertIn("check.review-decision-unescalated", out)
        lease_file = self.root / ".aw" / "state" / "work" / "wk0001" / "work-lease.json"
        self.assertTrue(lease_file.is_file(), "Lease file must exist after allocation")

    def test_work_begin_error_drift_refuses_without_lease(self):
        """(b) error-severity finding refuses work begin with rc 1 and allocates no lease."""
        drift = artifact_core.Drift(
            str(self.plan_path), "check.name-nonconformant", "probe bad name"
        )
        with mock.patch.object(check_engine, "check_type", return_value=[drift]):
            rc, out = self._run(["work", "begin", "wk0001", "--dir", str(self.root)])
        self.assertEqual(rc, 1, f"Expected rc 1, got {rc}. Output:\n{out}")
        self.assertIn("refusing to start", out)
        self.assertIn("check.name-nonconformant", out)
        lease_file = self.root / ".aw" / "state" / "work" / "wk0001" / "work-lease.json"
        self.assertFalse(lease_file.exists(), "Lease file must not exist on refusal")

    def test_work_begin_unpatched_misnamed_plan_refuses_on_error_without_warnings(self):
        """(c) UNPATCHED end-to-end: misnamed plan trips check.name-nonconformant, refuses without warnings."""
        # Note: check_engine.check_type is deliberately UNPATCHED here to test real engine reach.
        bad_plan_path = self.plans / "badname.ipd.md"
        RecordBuilder(self.root).materialize(
            "ipd",
            id6="bad001",
            fields={
                "title": "Bad name plan",
                "plan_role": "child",
                "scope_paths": "src/, tests/",
                "dependency_declaration": "none",
                "status": "approved",
                "priority": "medium",
                "work_kind": "chore",
                "set": "wk",
                "order": 2,
                "highest_e_allocated": "01",
                "author": "tester",
            },
            body=(
                "# IPD: Bad name plan\n\n"
                "## Goal\nA real goal statement.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "### Task group 1: work\n"
                "- [ ] E-01 Do something.\n"
                "  - Depends on: none\n"
                "  - Expected outcome: done.\n"
                "  - Execution state: pending\n\n"
                "## Validation and cross-check (verify before reporting done)\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: evidence.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n"
            ),
            destination=bad_plan_path,
        )
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "add bad plan"], cwd=self.root, check=True
        )

        rc, out = self._run(["work", "begin", "bad001", "--dir", str(self.root)])
        self.assertEqual(rc, 1, f"Expected rc 1, got {rc}. Output:\n{out}")
        self.assertIn("refusing to start", out)
        self.assertIn("check.name-nonconformant", out)

        # Assert that no warning-tier rule id appears in the refusal output
        warning_rules = [
            k for k, v in check_engine.RULE_REGISTRY.items() if v.severity == "warning"
        ]
        for w_rule in warning_rules:
            self.assertNotIn(
                w_rule,
                out,
                f"Warning rule {w_rule} should not appear in refusing output",
            )

        lease_file = self.root / ".aw" / "state" / "work" / "bad001" / "work-lease.json"
        self.assertFalse(lease_file.exists(), "Lease file must not exist on refusal")

    # ----------------------------------------------------------------------------------
    # Advisory heading and per-finding severity reporting (IPD 85seq-vez94)
    # ----------------------------------------------------------------------------------

    def test_commit_scope_drift_reports_error_severity_per_line_and_no_warning_literal(
        self,
    ):
        """IPD 85seq-vez94 E-03: aw commit on error-registered advisory finding reports error per-line.

        Probe detail deliberately avoids tier words (error, warning, info) so assertions
        cannot pass vacuously (PR-103). Assertions verify the tier appears on the finding's
        own line and the literal '(warning)' is absent from the output.
        """
        (self.root / "src" / "f.py").write_text(
            "print('modified scope')\n", encoding="utf-8"
        )
        drift = artifact_core.Drift(
            str(self.plan_path),
            "check.scope-drift",
            "probe scope drift detail without tier words",
        )
        with mock.patch.object(check_engine, "check_type", return_value=[drift]):
            rc, out = self._run(
                [
                    "commit",
                    "wk0001",
                    "--dir",
                    str(self.root),
                    "-m",
                    "update f with scope drift",
                    "--",
                    "src/f.py",
                ]
            )
        self.assertEqual(rc, 0, f"Expected rc 0, got {rc}. Output:\n{out}")
        self.assertIn("advisory", out)
        self.assertNotIn(
            "(warning)", out, "Advisory heading must not contain '(warning)' literal"
        )
        finding_lines = [
            line for line in out.splitlines() if "check.scope-drift" in line
        ]
        self.assertEqual(
            len(finding_lines),
            1,
            f"Expected exactly 1 line for check.scope-drift, got: {finding_lines}",
        )
        self.assertIn(
            "error",
            finding_lines[0],
            f"Finding line for check.scope-drift must carry registered severity 'error', got line: {finding_lines[0]!r}",
        )
        # Verify commit succeeded
        show = subprocess.check_output(
            ["git", "show", "--stat", "HEAD"], cwd=self.root, text=True
        )
        self.assertIn("src/f.py", show)

    def test_work_begin_scope_drift_reports_error_severity_per_line_and_no_warning_literal(
        self,
    ):
        """IPD 85seq-vez94 E-03: aw work begin on error-registered advisory finding reports error per-line.

        Probe detail deliberately avoids tier words (error, warning, info) so assertions
        cannot pass vacuously (PR-103). Assertions verify the tier appears on the finding's
        own line and the literal '(warning)' is absent from the output.
        """
        drift = artifact_core.Drift(
            str(self.plan_path),
            "check.scope-drift",
            "probe scope drift detail without tier words",
        )
        with mock.patch.object(check_engine, "check_type", return_value=[drift]):
            rc, out = self._run(["work", "begin", "wk0001", "--dir", str(self.root)])
        self.assertEqual(rc, 0, f"Expected rc 0, got {rc}. Output:\n{out}")
        self.assertIn("allocated worktree", out)
        self.assertIn("advisory", out)
        finding_lines = [
            line for line in out.splitlines() if "check.scope-drift" in line
        ]
        self.assertEqual(
            len(finding_lines),
            1,
            f"Expected exactly 1 line for check.scope-drift, got: {finding_lines}",
        )
        self.assertIn(
            "error",
            finding_lines[0],
            f"Finding line for check.scope-drift must carry registered severity 'error', got line: {finding_lines[0]!r}",
        )
        self.assertNotIn(
            "(warning)", out, "Advisory heading must not contain '(warning)' literal"
        )
        lease_file = self.root / ".aw" / "state" / "work" / "wk0001" / "work-lease.json"
        self.assertTrue(lease_file.is_file(), "Lease file must exist after allocation")

    def test_commit_mixed_advisory_reports_distinct_per_line_severities(self):
        """IPD 85seq-vez94 E-03: mixed advisory batch reports distinct per-line severities.

        Two advisory findings of different registered severities (check.scope-drift: error,
        check.review-decision-unescalated: warning) must each render their own tier on their
        own line, and the heading must not assert a single batch-level parenthetical.
        Probe details deliberately avoid tier words (error, warning, info) (PR-103).
        """
        (self.root / "src" / "f.py").write_text(
            "print('modified mixed')\n", encoding="utf-8"
        )
        drifts = [
            artifact_core.Drift(
                str(self.plan_path),
                "check.scope-drift",
                "probe scope drift detail without tier words",
            ),
            artifact_core.Drift(
                str(self.plan_path),
                "check.review-decision-unescalated",
                "probe unescalated detail without tier words",
            ),
        ]
        with mock.patch.object(check_engine, "check_type", return_value=drifts):
            rc, out = self._run(
                [
                    "commit",
                    "wk0001",
                    "--dir",
                    str(self.root),
                    "-m",
                    "update f mixed advisory",
                    "--",
                    "src/f.py",
                ]
            )
        self.assertEqual(rc, 0, f"Expected rc 0, got {rc}. Output:\n{out}")
        self.assertIn("advisory", out)
        self.assertIn("2 advisory finding(s)", out)
        heading_line = next(
            line for line in out.splitlines() if "advisory finding(s)" in line
        )
        self.assertNotIn(
            "(warning)",
            heading_line,
            "Heading must not contain hardcoded '(warning)'",
        )
        drift_line = next(
            line for line in out.splitlines() if "check.scope-drift" in line
        )
        unescalated_line = next(
            line
            for line in out.splitlines()
            if "check.review-decision-unescalated" in line
        )
        self.assertIn(
            "error",
            drift_line,
            f"Finding line for check.scope-drift must carry 'error': {drift_line!r}",
        )
        self.assertIn(
            "warning",
            unescalated_line,
            f"Finding line for check.review-decision-unescalated must carry 'warning': {unescalated_line!r}",
        )
        # Verify commit succeeded
        show = subprocess.check_output(
            ["git", "show", "--stat", "HEAD"], cwd=self.root, text=True
        )
        self.assertIn("src/f.py", show)
