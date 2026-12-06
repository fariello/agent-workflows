"""Behavioral tests for companion-mode stale Scope-Paths detection and portable paths.

Covers IPD 20hes-yep53 (Set dogfood-bugs, Order 04; backlog 42fod-maf68).
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from agent_workflows import check_engine
from agent_workflows.project_context import project_records_dir
from tests import support
from tests.record_builder import RecordBuilder
from tests.test_companion_doctor_and_carriers import (
    _patched_env,
    _provision_lightweight_companion_repo,
    _run_aw_inproc,
)


def _create_companion_pair(
    target: Path,
    *,
    subject_scope_paths: str | None = None,
) -> tuple[Path, Path]:
    """Create two pending companion plans and return (subject_path, other_path)."""
    other_path = Path(
        RecordBuilder(target).plan(
            title="Other Companion Plan",
            when="2026-11-21",
            set="comp",
            order=1,
            slug="other",
            status="draft",
            id6="oth001",
            scope_paths="agent_workflows/demo.py",
        )
    )
    subj_name = "20261121-comp-02-sub001-subject.ipd.md"
    effective_scope = (
        subject_scope_paths
        if subject_scope_paths is not None
        else (
            f".aw/records/plans/pending/{subj_name}, "
            f".aw/records/plans/pending/{other_path.name}"
        )
    )
    subj_path = Path(
        RecordBuilder(target).plan(
            title="Subject Companion Plan",
            when="2026-11-21",
            set="comp",
            order=2,
            slug="subject",
            status="draft",
            id6="sub001",
            scope_paths=effective_scope,
        )
    )
    assert subj_path.name == subj_name
    return subj_path, other_path


class ScopePathStaleCompanionTests(unittest.TestCase):
    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_a_existing_companion_scope_paths_are_not_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target, _companion, env = _provision_lightweight_companion_repo(Path(tmp))
            with _patched_env(env):
                subj_path, _other_path = _create_companion_pair(target)
                subj_text = subj_path.read_text(encoding="utf-8")
                self.assertEqual(
                    check_engine.stale_record_scope_paths(target, subj_text), []
                )
                self.assertEqual(check_engine.check_scope_path_target_stale(target), [])

    def test_b_moved_companion_plan_reports_logical_relative_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            target, companion, env = _provision_lightweight_companion_repo(tmp_path)
            with _patched_env(env):
                subj_path, other_path = _create_companion_pair(target)
                moved_dest = (
                    companion / "records" / "plans" / "executed" / other_path.name
                )
                other_path.rename(moved_dest)

                expected_rel = f".aw/records/plans/executed/{other_path.name}"
                subj_text = subj_path.read_text(encoding="utf-8")
                stale = check_engine.stale_record_scope_paths(target, subj_text)
                self.assertEqual(len(stale), 1)
                self.assertEqual(
                    stale[0].path, f".aw/records/plans/pending/{other_path.name}"
                )
                self.assertEqual(
                    stale[0].classification, check_engine.SCOPE_STALE_MOVED_TERMINAL
                )
                self.assertEqual(stale[0].resolved, (expected_rel,))

                findings = check_engine.check_scope_path_target_stale(target)
                self.assertEqual(len(findings), 1)
                finding = findings[0]
                self.assertEqual(finding.rule, "check.scope-path-target-stale")
                self.assertIn(expected_rel, finding.detail)
                self.assertIn(expected_rel, finding.recovery)
                forbidden = {
                    str(companion),
                    str(companion.resolve()),
                    str(target),
                    str(target.resolve()),
                    str(tmp_path),
                    str(tmp_path.resolve()),
                }
                for leaked in forbidden:
                    self.assertNotIn(leaked, finding.detail)
                    self.assertNotIn(leaked, finding.recovery)

    def test_c_declared_move_pair_in_companion_is_not_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target, companion, env = _provision_lightweight_companion_repo(Path(tmp))
            with _patched_env(env):
                other_path = Path(
                    RecordBuilder(target).plan(
                        title="Other Companion Plan",
                        when="2026-11-21",
                        set="comp",
                        order=1,
                        slug="other",
                        status="draft",
                        id6="oth001",
                        scope_paths="agent_workflows/demo.py",
                    )
                )
                moved_dest = (
                    companion / "records" / "plans" / "executed" / other_path.name
                )
                other_path.rename(moved_dest)

                scope_paths = (
                    f".aw/records/plans/pending/{other_path.name}, "
                    f".aw/records/plans/executed/{other_path.name}"
                )
                subj_path = Path(
                    RecordBuilder(target).plan(
                        title="Subject Companion Plan",
                        when="2026-11-21",
                        set="comp",
                        order=2,
                        slug="subject",
                        status="draft",
                        id6="sub001",
                        scope_paths=scope_paths,
                    )
                )
                self.assertEqual(
                    check_engine.stale_record_scope_paths(
                        target, subj_path.read_text(encoding="utf-8")
                    ),
                    [],
                )

    def test_d_end_to_end_aw_check_agent_reports_portable_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            target, companion, env = _provision_lightweight_companion_repo(tmp_path)
            with _patched_env(env):
                _subj_path, other_path = _create_companion_pair(target)
                moved_dest = (
                    companion / "records" / "plans" / "executed" / other_path.name
                )
                other_path.rename(moved_dest)

            expected_rel = f".aw/records/plans/executed/{other_path.name}"

            rc, out, _err = _run_aw_inproc(
                ["check", "--dir", str(target), "--agent"], env=env
            )
            self.assertEqual(rc, 1)
            self.assertIn("check.scope-path-target-stale", out)
            self.assertNotIn(str(tmp_path), out)
            self.assertNotIn(str(tmp_path.resolve()), out)

            rc_v, out_v, _err_v = _run_aw_inproc(
                ["check", "--dir", str(target), "--agent", "--verbose"], env=env
            )
            self.assertEqual(rc_v, 1)
            self.assertNotIn(str(tmp_path), out_v)
            self.assertNotIn(str(tmp_path.resolve()), out_v)
            payload = json.loads(out_v)
            stale_diags = [
                d
                for d in payload.get("diagnostics", [])
                if d.get("rule") == "check.scope-path-target-stale"
            ]
            self.assertEqual(len(stale_diags), 1)
            self.assertIn(expected_rel, stale_diags[0]["detail"])
            self.assertIn(expected_rel, stale_diags[0]["fix"])

    def test_e_logical_scope_rel_outside_both_roots_never_absolute(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            target, _companion, env = _provision_lightweight_companion_repo(tmp_path)
            outside = tmp_path / "external_dir" / "orphan-plan.ipd.md"
            outside.parent.mkdir(parents=True, exist_ok=True)
            outside.write_text("# orphan\n", encoding="utf-8")

            with _patched_env(env):
                records_dir = project_records_dir(target)
                rendered = check_engine._logical_scope_rel(outside, target, records_dir)

            self.assertFalse(Path(rendered).is_absolute())
            self.assertNotIn(str(tmp_path), rendered)
            self.assertNotIn(str(tmp_path.resolve()), rendered)
            self.assertEqual(rendered, "orphan-plan.ipd.md")


if __name__ == "__main__":
    unittest.main()
