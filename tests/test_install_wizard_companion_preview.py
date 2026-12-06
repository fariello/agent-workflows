"""Behavioral regression tests for Companion Delta in render_pre_write_plan (IPD 83wec-zaf58)."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import pytest

from agent_workflows import install_wizard
from agent_workflows.install_wizard import ProjectPolicy, render_pre_write_plan
from agent_workflows.term import Term

pytestmark = pytest.mark.core


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)


def _policy_for_preset(
    preset: str, *, companion_dir: Optional[str] = None
) -> ProjectPolicy:
    placements, git_policies, delivery_mode, records_backend, durability_state = (
        install_wizard.get_preset_defaults(preset)
    )
    return ProjectPolicy(
        preset=preset,
        placements=placements,
        git_policies=git_policies,
        delivery_mode=delivery_mode,
        records_backend=records_backend,
        durability_state=durability_state,
        companion_dir=companion_dir,
    )


def _extract_records_row_path(plan: str) -> str:
    for line in plan.splitlines():
        stripped = line.strip()
        if stripped.startswith("- records"):
            return stripped.split()[3]
    raise AssertionError(f"Expected a '- records' row in rendered plan:\n{plan}")


def _extract_companion_delta_line(plan: str) -> str:
    for line in plan.splitlines():
        if line.strip().startswith("Companion Delta:"):
            return line
    raise AssertionError(
        f"Expected a 'Companion Delta:' line in rendered plan:\n{plan}"
    )


def test_companion_delta_explicit_companion_dir() -> None:
    """Explicit companion_dir renders the resolved companion records/ path without /.aw/records."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        repo = tmp / "target"
        _init_git_repo(repo)
        priv = tmp / "priv"

        policy = _policy_for_preset(
            "public-target-private-companion", companion_dir=str(priv)
        )
        plan = render_pre_write_plan(policy, str(repo), Term(color=False))

        records_path = _extract_records_row_path(plan)
        delta_line = _extract_companion_delta_line(plan)

        assert "/.aw/records" not in delta_line
        assert delta_line.endswith("/records/ created/updated.")
        assert records_path in delta_line


def test_companion_delta_default_companion_dir() -> None:
    """Default sibling companion (<repo>.aw) renders <repo>.aw/records/ without .aw/.aw/records."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        repo = tmp / "target"
        _init_git_repo(repo)

        policy = _policy_for_preset("public-target-private-companion")
        plan = render_pre_write_plan(policy, str(repo), Term(color=False))

        records_path = _extract_records_row_path(plan)
        delta_line = _extract_companion_delta_line(plan)

        assert records_path.endswith(f"{repo.name}.aw/records/")
        assert "/.aw/records" not in delta_line
        assert ".aw/.aw/records" not in delta_line
        assert records_path in delta_line
        assert delta_line.endswith("/records/ created/updated.")


def test_companion_delta_non_companion_preset() -> None:
    """Non-companion preset keeps '  Companion Delta:  None.' unchanged."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        repo = tmp / "target"
        _init_git_repo(repo)

        policy = _policy_for_preset("private-target")
        plan = render_pre_write_plan(policy, str(repo), Term(color=False))

        assert "  Companion Delta:  None." in plan.splitlines()
