"""Behavioral regression tests for options['as_agent'] in run initialization.

Verifies that runner_shared.initialize_run_core and oc.initialize_run delegate
state['options']['as_agent'] to runner_shared.is_agent_mode(args) so string
custom agent names (--agent <name>) do not enable machine-output mode.

Backlog 15suh-cud57, IPD 81ris-rap98.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

import pytest

from agent_workflows import runner_shared
from agent_workflows.runners import oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder
from tests.repo_template import copy_template_repo

pytestmark = pytest.mark.core


def _build_approved_plan_repo(root: pathlib.Path) -> pathlib.Path:
    """Create a clean temporary git repository with one approved plan."""
    repo = copy_template_repo(root)
    RecordBuilder(repo).plan(
        id6="tst001",
        title="Sample plan",
        when="2026-12-09",
        set="test",
        order=1,
        slug="sample",
        status="approved",
        scope_paths="src/demo.txt",
        item_dependencies="none",
        priority="medium",
        work_kind="chore",
        author="test",
        approval="2026-12-09, human: approved",
        readiness="go-pending-approval",
        disposition="pending",
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add approved plan"], cwd=repo, check=True)
    return repo


def _make_core_args(
    repo: pathlib.Path,
    *,
    run_id: str,
    extra: dict[str, object] | None = None,
) -> argparse.Namespace:
    """Build a minimal argparse.Namespace accepted by initialize_run_core."""
    fields: dict[str, object] = {
        "repo": str(repo),
        "selectors": ["all"],
        "full_auto": False,
        "output_mode": "clean",
        "verbosity": 0,
        "stall_timeout": 600.0,
        "session": None,
        "self_finalize": True,
        "isolate_worktree": True,
        "max_items_per_session": 4,
        "prepare_only": True,
        "action": None,
        "run_id": run_id,
        "manifest": None,
        "runbook": None,
        "types": None,
        "allow_mixed": False,
        "allow_drafts": False,
        "allow_unverifiable": False,
        "allow_dirty_base": False,
        "allow_concurrent_driver": False,
        "allow_uncovered_orchestrator_work": False,
        "retry_budget": None,
        "integration_retry_limit": None,
        "on_integration_blocked": None,
        "on_conflict": None,
    }
    if extra:
        fields.update(extra)
    return argparse.Namespace(**fields)


def _run_initialize_core(
    args: argparse.Namespace,
    *,
    host: str = "oc",
) -> dict[str, object]:
    """Invoke initialize_run_core with lightweight stubs and return state.json."""
    run_dir = runner_shared.initialize_run_core(
        args,
        host=host,
        driver_path=pathlib.Path(__file__),
        host_options={},
        labels=runner_shared.OC_HOST_LABELS,
        expand_selectors_fn=lambda manifest, selectors, **kw: ["tst001"],
        enforce_dependency_preflight_fn=lambda *a, **kw: None,
        announce_run_order_fn=lambda rdir, st: None,
        run_order_rationale_fn=lambda queue, sel: "test rationale",
        write_report_fn=lambda rdir, st: None,
    )
    return runner_shared.load_json(run_dir / "state.json")


class TestInitializeRunCoreAsAgentMatrix(unittest.TestCase):
    """Direct initialize_run_core behavioral tests for options['as_agent']."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_string_agent_without_as_agent_records_false(self) -> None:
        """Scenario (a): agent='build', as_agent=False records options.as_agent is False."""
        with tempfile.TemporaryDirectory() as td:
            repo = _build_approved_plan_repo(pathlib.Path(td))
            args = _make_core_args(
                repo,
                run_id="run-as-agent-a",
                extra={"agent": "build", "as_agent": False},
            )
            state = _run_initialize_core(args)
            self.assertIs(state["options"]["as_agent"], False)

    def test_bare_agent_true_without_as_agent_records_true(self) -> None:
        """Scenario (b): agent=True (bare --agent), as_agent=False records True."""
        with tempfile.TemporaryDirectory() as td:
            repo = _build_approved_plan_repo(pathlib.Path(td))
            args = _make_core_args(
                repo,
                run_id="run-as-agent-b",
                extra={"agent": True, "as_agent": False},
            )
            state = _run_initialize_core(args)
            self.assertIs(state["options"]["as_agent"], True)

    def test_string_agent_with_as_agent_true_records_true(self) -> None:
        """Scenario (c): agent='custom-agent', as_agent=True records True."""
        with tempfile.TemporaryDirectory() as td:
            repo = _build_approved_plan_repo(pathlib.Path(td))
            args = _make_core_args(
                repo,
                run_id="run-as-agent-c",
                extra={"agent": "custom-agent", "as_agent": True},
            )
            state = _run_initialize_core(args)
            self.assertIs(state["options"]["as_agent"], True)

    def test_as_agent_true_with_none_or_absent_agent_records_true(self) -> None:
        """Scenario (d): agent=None or absent (agy/codex shape) with as_agent=True records True."""
        with tempfile.TemporaryDirectory() as td:
            repo = _build_approved_plan_repo(pathlib.Path(td))
            args_none = _make_core_args(
                repo,
                run_id="run-as-agent-d1",
                extra={"agent": None, "as_agent": True},
            )
            state_none = _run_initialize_core(args_none)
            self.assertIs(state_none["options"]["as_agent"], True)

            args_no_agent = _make_core_args(
                repo,
                run_id="run-as-agent-d2",
                extra={"as_agent": True},
            )
            self.assertFalse(hasattr(args_no_agent, "agent"))
            state_no_agent = _run_initialize_core(args_no_agent, host="agy")
            self.assertIs(state_no_agent["options"]["as_agent"], True)

    def test_falsey_or_absent_flags_record_false(self) -> None:
        """Scenario (e): agent=None, agent='', or both attributes absent record False."""
        with tempfile.TemporaryDirectory() as td:
            repo = _build_approved_plan_repo(pathlib.Path(td))
            cases: list[tuple[str, dict[str, object]]] = [
                ("run-as-agent-e1", {"agent": None, "as_agent": False}),
                ("run-as-agent-e2", {"agent": "", "as_agent": False}),
                ("run-as-agent-e3", {}),
            ]
            for run_id, extra in cases:
                with self.subTest(run_id=run_id, extra=extra):
                    args = _make_core_args(repo, run_id=run_id, extra=extra)
                    if not extra:
                        self.assertFalse(hasattr(args, "agent"))
                        self.assertFalse(hasattr(args, "as_agent"))
                    state = _run_initialize_core(args)
                    self.assertIs(state["options"]["as_agent"], False)


class TestOcInitializeRunAsAgentParserIntegration(unittest.TestCase):
    """End-to-end oc.build_parser -> oc.initialize_run tests for options['as_agent']."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def _run_oc_init(self, argv_template: list[str]) -> dict[str, object]:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            repo = _build_approved_plan_repo(root / "repo")
            isolated_cfg = root / "empty-config"
            isolated_cfg.mkdir(parents=True, exist_ok=True)
            argv = [
                str(repo) if token == "{REPO}" else token for token in argv_template
            ]
            parser = oc_runipd.build_parser()
            args = parser.parse_args(argv)
            env_patch = {
                "XDG_CONFIG_HOME": str(isolated_cfg),
                "AW_CONFIG_DIR": str(isolated_cfg),
            }
            with mock.patch.dict(os.environ, env_patch, clear=False):
                run_dir = oc_runipd.initialize_run(args)
            return runner_shared.load_json(run_dir / "state.json")

    def test_oc_custom_agent_only_records_as_agent_false(self) -> None:
        """Scenario (f1): --agent build records options.as_agent is False and options.agent == 'build'."""
        state = self._run_oc_init(
            ["start", "--repo", "{REPO}", "--prepare-only", "--agent", "build", "all"]
        )
        self.assertIs(state["options"]["as_agent"], False)
        self.assertEqual(state["options"]["agent"], "build")

    def test_oc_bare_agent_flag_records_as_agent_true(self) -> None:
        """Scenario (f2): bare --agent after selector records options.as_agent is True and options.agent is None."""
        state = self._run_oc_init(
            ["start", "--repo", "{REPO}", "--prepare-only", "all", "--agent"]
        )
        self.assertIs(state["options"]["as_agent"], True)
        self.assertIsNone(state["options"]["agent"])

    def test_oc_custom_agent_with_as_agent_records_as_agent_true(self) -> None:
        """Scenario (f3): --agent build --as-agent records options.as_agent is True and options.agent == 'build'."""
        state = self._run_oc_init(
            [
                "start",
                "--repo",
                "{REPO}",
                "--prepare-only",
                "--agent",
                "build",
                "--as-agent",
                "all",
            ]
        )
        self.assertIs(state["options"]["as_agent"], True)
        self.assertEqual(state["options"]["agent"], "build")

    def test_oc_as_agent_only_records_as_agent_true(self) -> None:
        """Scenario (f4): --as-agent records options.as_agent is True and options.agent is None."""
        state = self._run_oc_init(
            ["start", "--repo", "{REPO}", "--prepare-only", "--as-agent", "all"]
        )
        self.assertIs(state["options"]["as_agent"], True)
        self.assertIsNone(state["options"]["agent"])
