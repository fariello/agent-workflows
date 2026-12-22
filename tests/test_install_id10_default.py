"""Behavioral tests verifying fresh installs stamp artifact_ids.issuance_mode = 'id10'."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_workflows import artifact_core, config, engine
from agent_workflows.install_wizard import ProjectPolicy, persist_project_policy
from agent_workflows.project_schema import Preset, ProjectRole
from tests.test_migrate_cli import (
    _commit_all,
    _init_git_repo,
    _run_cli_inproc,
)

REPO_SOURCE_WORKFLOWS = (
    Path(__file__).resolve().parents[1] / ".aw" / "system" / "workflows"
)


@pytest.mark.core
def test_aw_install_fresh_repo_stamps_id10_and_mints_id10_artifacts(
    tmp_path: Path,
) -> None:
    """Fresh `aw install` stamps artifact_ids.issuance_mode = 'id10' and new artifacts use id10."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "fresh_repo"
    _init_git_repo(repo)
    (repo / "README.md").write_text("# fresh\n", encoding="utf-8")
    _commit_all(repo, "init")

    rc, out, err = _run_cli_inproc(
        repo,
        [
            "install",
            str(repo),
            "--source",
            str(REPO_SOURCE_WORKFLOWS),
            "--preset",
            "private-target",
            "--yes",
        ],
        aw_home=aw_home,
    )
    assert rc == 0, f"aw install failed:\n{out}\n{err}"

    proj_file = repo / ".aw" / "config" / "project.json"
    proj_data = json.loads(proj_file.read_text(encoding="utf-8"))
    assert proj_data.get("artifact_ids", {}).get("issuance_mode") == "id10"
    assert config.get_artifact_id_issuance_mode(repo) == "id10"

    rc_b, out_b, err_b = _run_cli_inproc(
        repo,
        [
            "backlog",
            "new",
            "--summary",
            "First id10 backlog item",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_b == 0, f"backlog new failed:\n{out_b}\n{err_b}"

    meta_ids = [p.stem for p in (repo / ".aw" / "records" / "meta").glob("*.jsonl")]
    assert len(meta_ids) == 1
    assert artifact_core.is_valid_id10(
        meta_ids[0]
    ), f"Expected id10, got {meta_ids[0]!r}"


@pytest.mark.core
def test_engine_install_into_repo_stamps_id10_and_matches_preview(
    tmp_path: Path,
) -> None:
    """Direct engine.install_into_repo stamps id10 and matches plan_project_json_update."""
    source_root = engine.resolve_source_root(None)
    repo = tmp_path / "direct_repo"
    repo.mkdir()

    planned = engine.plan_project_json_update(repo)
    assert ".aw/config/project.json" in planned
    planned_data = json.loads(planned[".aw/config/project.json"].decode("utf-8"))
    assert planned_data.get("artifact_ids", {}).get("issuance_mode") == "id10"

    engine.install_into_repo(repo, source_root, yes=True, no_color=True)
    disk_data = json.loads(
        (repo / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    assert disk_data.get("artifact_ids", {}).get("issuance_mode") == "id10"
    assert config.get_artifact_id_issuance_mode(repo) == "id10"
    assert engine.plan_project_json_update(repo) == {}


def test_reinstall_preserves_explicit_id6_mode(tmp_path: Path) -> None:
    """Reinstalling over a repo explicitly configured for id6 preserves id6."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "paused_repo"
    _init_git_repo(repo)
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "private-target",
                "role": "target",
                "artifact_ids": {"issuance_mode": "id6", "custom": "keep"},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    policy = ProjectPolicy(
        preset=Preset.PRIVATE_TARGET.value,
        role=ProjectRole.TARGET.value,
        aw_home=str(aw_home),
    )
    persist_project_policy(str(repo), policy, replace_config=False)
    engine.install_into_repo(
        repo, engine.resolve_source_root(None), yes=True, no_color=True
    )

    data = json.loads((cfg_dir / "project.json").read_text(encoding="utf-8"))
    assert data["artifact_ids"] == {"issuance_mode": "id6", "custom": "keep"}
    assert config.get_artifact_id_issuance_mode(repo) == "id6"


def test_legacy_repo_install_does_not_stamp_id10(tmp_path: Path) -> None:
    """Installing into a repo with unmigrated legacy records does not stamp id10."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "legacy_repo"
    _init_git_repo(repo)
    plan_dir = repo / ".aw" / "records" / "plans" / "pending"
    plan_dir.mkdir(parents=True)
    (plan_dir / "20261101-demo-01-ab1234-legacy-plan.ipd.md").write_text(
        "# IPD: Legacy plan\n\n- Id: ab1234\n- Status: approved\n\n## Workflow history\n\n- 2026-11-01 approved (tester): approved\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed legacy")

    rc, out, err = _run_cli_inproc(
        repo,
        [
            "install",
            str(repo),
            "--source",
            str(REPO_SOURCE_WORKFLOWS),
            "--preset",
            "private-target",
            "--yes",
        ],
        aw_home=aw_home,
    )
    assert rc == 0, f"aw install failed:\n{out}\n{err}"

    data = json.loads(
        (repo / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    assert "artifact_ids" not in data
    assert config.get_artifact_id_issuance_mode(repo) == "id6"
