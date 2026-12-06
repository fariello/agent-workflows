"""Behavioral regression tests for `aw doctor` companion-mode record paths and remedies.

Covers IPD 98xev-jot55 (Set dogfood-bugs, Order 05; backlog 85baj-jac23):
- Companion record findings resolve to logical `.aw/records/<type>/...` paths and
  group under their logical parent directory, never under `- .` or absolute companion paths.
- Neither human nor `--agent` `aw doctor` output emits `check.stale-index-*` diagnostics
  or the invalid bare command `aw index`.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from agent_workflows import artifact_core as core
from agent_workflows import doctor, project_context
from tests import support
from tests.test_companion_doctor_and_carriers import (
    _install_companion_repo,
    _patched_env,
    _run_aw_inproc,
)


def _parse_agent_result(stdout: str) -> dict[str, Any]:
    """Parse the final `aw.agent/v1` result payload from `--agent` stdout."""
    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    if not lines:
        raise AssertionError(
            "Expected JSON output from `aw doctor --agent`, got empty stdout"
        )
    records = [json.loads(line) for line in lines]
    for rec in reversed(records):
        if isinstance(rec, dict) and "diagnostics" in rec:
            return rec
    return records[-1]


def _assert_no_quoted_bare_aw_index_in_payload(
    case: unittest.TestCase, payload: dict[str, Any]
) -> None:
    """Assert decoded JSON fields do not contain quoted bare `aw index` or command `'aw index'`."""
    for diag in payload.get("diagnostics", []):
        for key in ("detail", "fix", "message", "summary"):
            val = diag.get(key)
            if isinstance(val, str):
                case.assertNotIn("'aw index'", val)
                case.assertNotIn('"aw index"', val)
    for action in payload.get("next_actions", []):
        cmd = action.get("command")
        case.assertNotEqual(cmd, "aw index")
        for key in ("command", "label", "summary", "reason"):
            val = action.get(key)
            if isinstance(val, str):
                case.assertNotIn("'aw index'", val)
                case.assertNotIn('"aw index"', val)


class TestDoctorCompanionPathHelpers(unittest.TestCase):
    """E-01/V-01: Function-level regression tests for companion path normalization,
    artifact-type inference, drift grouping, and stale-index remediation text."""

    _tmp: tempfile.TemporaryDirectory[str]
    target: Path
    companion: Path
    env: dict[str, str]

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        with support.execution_role(None):
            cls.target, cls.companion, cls.env = _install_companion_repo(
                Path(cls._tmp.name), commit_project_json=True
            )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_case_a_normalize_rel_path_maps_companion_index_paths(self) -> None:
        """Case (a): `_normalize_rel_path` maps companion plans and research INDEX.json paths
        to logical `.aw/records/...` POSIX paths."""
        target, companion, env = self.target, self.companion, self.env
        with _patched_env(env):
            rec = project_context.project_records_dir(target)
            self.assertTrue(
                rec.resolve().is_relative_to(companion.resolve()),
                f"Expected records dir {rec} inside companion {companion}",
            )
            plans_norm = doctor._normalize_rel_path(
                str(rec / "plans" / "INDEX.json"), target
            )
            research_norm = doctor._normalize_rel_path(
                str(rec / "research" / "INDEX.json"), target
            )
            self.assertEqual(plans_norm, ".aw/records/plans/INDEX.json")
            self.assertEqual(research_norm, ".aw/records/research/INDEX.json")

    def test_case_b_infer_artifact_type_on_normalized_companion_paths(self) -> None:
        """Case (b): `_infer_artifact_type` returns `'plans'` and `'research'` for the
        normalized companion INDEX.json locations."""
        target, companion, env = self.target, self.companion, self.env
        with _patched_env(env):
            rec = project_context.project_records_dir(target)
            self.assertTrue(
                rec.resolve().is_relative_to(companion.resolve()),
                f"Expected records dir {rec} inside companion {companion}",
            )
            plans_norm = doctor._normalize_rel_path(
                str(rec / "plans" / "INDEX.json"), target
            )
            research_norm = doctor._normalize_rel_path(
                str(rec / "research" / "INDEX.json"), target
            )
            self.assertEqual(plans_norm, ".aw/records/plans/INDEX.json")
            self.assertEqual(research_norm, ".aw/records/research/INDEX.json")
            self.assertEqual(doctor._infer_artifact_type(plans_norm), "plans")
            self.assertEqual(doctor._infer_artifact_type(research_norm), "research")

    def test_case_c_categorize_drift_preserves_logical_directories(self) -> None:
        """Case (c): `_categorize_drift` groups normalized companion findings under
        `.aw/records/plans` and `.aw/records/research`, never `.`."""
        target, companion, env = self.target, self.companion, self.env
        with _patched_env(env):
            rec = project_context.project_records_dir(target)
            self.assertTrue(
                rec.resolve().is_relative_to(companion.resolve()),
                f"Expected records dir {rec} inside companion {companion}",
            )
            plans_norm = doctor._normalize_rel_path(
                str(rec / "plans" / "INDEX.json"), target
            )
            research_norm = doctor._normalize_rel_path(
                str(rec / "research" / "INDEX.json"), target
            )
            self.assertEqual(plans_norm, ".aw/records/plans/INDEX.json")
            self.assertEqual(research_norm, ".aw/records/research/INDEX.json")

            _, plans_dir, _, _, _ = doctor._categorize_drift(
                core.Drift(plans_norm, "check.stale-index-missing", "x"), target
            )
            _, research_dir, _, _, _ = doctor._categorize_drift(
                core.Drift(research_norm, "check.stale-index-missing", "x"), target
            )
            self.assertEqual(plans_dir, ".aw/records/plans")
            self.assertNotEqual(plans_dir, ".")
            self.assertEqual(research_dir, ".aw/records/research")
            self.assertNotEqual(research_dir, ".")

    def test_case_d_build_remediation_never_emits_bare_aw_index(self) -> None:
        """Case (d): `build_remediation` on `check.stale-index-missing` does not emit
        command `'aw index'` or the quoted bare command `'aw index'`."""
        target, companion, env = self.target, self.companion, self.env
        with _patched_env(env):
            rec = project_context.project_records_dir(target)
            self.assertTrue(
                rec.resolve().is_relative_to(companion.resolve()),
                f"Expected records dir {rec} inside companion {companion}",
            )
            rem = doctor.build_remediation(
                core.Drift(
                    ".aw/records/plans/INDEX.json",
                    "check.stale-index-missing",
                    "x",
                ),
                target,
            )
            self.assertNotEqual(rem.command, "aw index")
            self.assertNotIn("'aw index'", rem.summary_fix)
            self.assertNotIn("'aw index'", rem.detailed_fix)


class TestDoctorCompanionEndToEnd(unittest.TestCase):
    """E-02/V-02: End-to-end `aw doctor` CLI regression tests on a real companion install."""

    _tmp: tempfile.TemporaryDirectory[str]
    target: Path
    companion: Path
    env: dict[str, str]

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        with support.execution_role(None):
            cls.target, cls.companion, cls.env = _install_companion_repo(
                Path(cls._tmp.name), commit_project_json=True
            )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_case_e_fresh_companion_install_has_no_stale_index_dot_group_or_bare_aw_index(
        self,
    ) -> None:
        """Case (e): Fresh companion install emits no `check.stale-index-*` diagnostic,
        no `- .` group line, and no quoted bare `aw index` command in human or `--agent` output."""
        target, companion, env = self.target, self.companion, self.env
        with _patched_env(env):
            rec = project_context.project_records_dir(target)
            self.assertTrue(
                rec.resolve().is_relative_to(companion.resolve()),
                f"Expected records dir {rec} inside companion {companion}",
            )

        _rc_human, human_out, _human_err = _run_aw_inproc(
            ["doctor", "--dir", str(target)], env=env
        )
        _rc_agent, agent_out, _agent_err = _run_aw_inproc(
            ["doctor", "--dir", str(target), "--agent"], env=env
        )
        payload = _parse_agent_result(agent_out)

        # No check.stale-index-* rule in human or --agent output
        self.assertNotIn("check.stale-index-", human_out)
        self.assertNotIn("check.stale-index-", agent_out)
        stale_rules = [
            d.get("rule")
            for d in payload.get("diagnostics", [])
            if str(d.get("rule", "")).startswith("check.stale-index-")
        ]
        self.assertEqual(stale_rules, [])

        # No stripped line equal to '- .'
        self.assertNotIn("- .", [line.strip() for line in human_out.splitlines()])
        self.assertNotIn("- .", [line.strip() for line in agent_out.splitlines()])

        # No quoted bare 'aw index' or "aw index"
        self.assertNotIn("'aw index'", human_out)
        self.assertNotIn('"aw index"', human_out)
        self.assertNotIn("'aw index'", agent_out)
        self.assertNotIn('"aw index"', agent_out)
        _assert_no_quoted_bare_aw_index_in_payload(self, payload)

    def test_case_f_malformed_companion_plan_reports_logical_pending_path_without_abs_leak(
        self,
    ) -> None:
        """Case (f): Malformed plan under companion `plans/pending` groups under
        `.aw/records/plans/pending`, reports logical location in `--agent`, and leaks no companion path."""
        target, companion, env = self.target, self.companion, self.env
        with _patched_env(env):
            rec = project_context.project_records_dir(target)
            self.assertTrue(
                rec.resolve().is_relative_to(companion.resolve()),
                f"Expected records dir {rec} inside companion {companion}",
            )
            plan_path = (
                rec / "plans" / "pending" / "20261121-zzprobe-01-q9q9q9-probe.ipd.md"
            )
            plan_path.parent.mkdir(parents=True, exist_ok=True)
            plan_path.write_text(
                "# Malformed Probe Plan\n\n- Status: bogus\n- Id: q9q9q9\n",
                encoding="utf-8",
            )

        try:
            _rc_human, human_out, _human_err = _run_aw_inproc(
                ["doctor", "--dir", str(target)], env=env
            )
            _rc_agent, agent_out, _agent_err = _run_aw_inproc(
                ["doctor", "--dir", str(target), "--agent"], env=env
            )
        finally:
            plan_path.unlink(missing_ok=True)

        payload = _parse_agent_result(agent_out)

        self.assertIn(".aw/records/plans/pending", human_out)
        self.assertNotIn("- .", [line.strip() for line in human_out.splitlines()])
        locations = [d.get("location") for d in payload.get("diagnostics", [])]
        self.assertIn(
            ".aw/records/plans/pending/20261121-zzprobe-01-q9q9q9-probe.ipd.md",
            locations,
        )
        self.assertNotIn(str(companion), human_out)
        self.assertNotIn(str(companion), agent_out)

    def test_case_g_badname_companion_research_reports_logical_path_without_abs_leak(
        self,
    ) -> None:
        """Case (g): Nonconformant `badname.md` under companion `research/` is reported as
        `.aw/records/research/badname.md` in both human and `--agent` output without companion path leaks."""
        target, companion, env = self.target, self.companion, self.env
        with _patched_env(env):
            rec = project_context.project_records_dir(target)
            self.assertTrue(
                rec.resolve().is_relative_to(companion.resolve()),
                f"Expected records dir {rec} inside companion {companion}",
            )
            bad_research = rec / "research" / "badname.md"
            bad_research.parent.mkdir(parents=True, exist_ok=True)
            bad_research.write_text(
                "# Malformed research file with no front matter\n",
                encoding="utf-8",
            )

        try:
            _rc_human, human_out, _human_err = _run_aw_inproc(
                ["doctor", "--dir", str(target)], env=env
            )
            _rc_agent, agent_out, _agent_err = _run_aw_inproc(
                ["doctor", "--dir", str(target), "--agent"], env=env
            )
        finally:
            bad_research.unlink(missing_ok=True)

        payload = _parse_agent_result(agent_out)

        self.assertIn(".aw/records/research/badname.md", human_out)
        locations = [d.get("location") for d in payload.get("diagnostics", [])]
        self.assertIn(".aw/records/research/badname.md", locations)
        self.assertNotIn(str(companion), human_out)
        self.assertNotIn(str(companion), agent_out)


if __name__ == "__main__":
    unittest.main()
