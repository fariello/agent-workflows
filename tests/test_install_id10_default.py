"""Behavioral tests verifying fresh installs stamp artifact_ids.issuance_mode = 'id10'."""

from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from typing import Optional

import pytest

from agent_workflows import artifact_core, config, engine, placement_switch
from agent_workflows.install_wizard import (
    ProjectPolicy,
    get_preset_defaults,
    persist_project_policy,
)
from agent_workflows.project_context import resolve_project_context
from agent_workflows.project_schema import Preset, ProjectRole
from tests.test_migrate_cli import (
    _commit_all,
    _init_git_repo,
    _run_cli_inproc,
)

REPO_SOURCE_WORKFLOWS = (
    Path(__file__).resolve().parents[1] / ".aw" / "system" / "workflows"
)


def _meta_ids(records_root: Path) -> set[str]:
    meta_dir = records_root / "meta"
    if not meta_dir.is_dir():
        return set()
    return {p.stem for p in meta_dir.glob("*.jsonl")}


def _extract_new_meta_id(records_root: Path, before: set[str]) -> str:
    created = sorted(_meta_ids(records_root) - before)
    assert len(created) == 1, f"Expected 1 newly created meta log, got {created}"
    return created[0]


def _run_engine_diff(repo: Path) -> str:
    args = engine.parse_args(["--repo", str(repo), "--diff", "--no-color"])
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = engine.run(args)
    assert rc == 0, f"engine.run --diff failed with returncode {rc}"
    return buf.getvalue()


def test_aw_install_fresh_repo_stamps_id10_and_mints_id10_artifacts(
    tmp_path: Path,
) -> None:
    """Fresh `aw install` stamps id10 and first specs/research/backlog/ipd calls mint canonical id10."""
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

    records_root = repo / ".aw" / "records"

    # 1. First aw specs new
    before = _meta_ids(records_root)
    rc_s, out_s, err_s = _run_cli_inproc(
        repo,
        [
            "specs",
            "new",
            "--title",
            "First id10 spec",
            "--slug",
            "first-id10-spec",
            "--set",
            "fresh",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_s == 0, f"specs new failed:\n{out_s}\n{err_s}"
    spec_id = _extract_new_meta_id(records_root, before)
    assert artifact_core.is_valid_id10(spec_id), f"Expected id10 spec, got {spec_id!r}"

    # 2. First aw research new
    before = _meta_ids(records_root)
    rc_r, out_r, err_r = _run_cli_inproc(
        repo,
        [
            "research",
            "new",
            "--kind",
            "survey",
            "--slug",
            "first-id10-research",
            "--set",
            "fresh",
            "--summary",
            "First id10 research survey",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_r == 0, f"research new failed:\n{out_r}\n{err_r}"
    research_id = _extract_new_meta_id(records_root, before)
    assert artifact_core.is_valid_id10(
        research_id
    ), f"Expected id10 research, got {research_id!r}"

    # 3. First aw backlog new
    before = _meta_ids(records_root)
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
            "--set",
            "fresh",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_b == 0, f"backlog new failed:\n{out_b}\n{err_b}"
    backlog_id = _extract_new_meta_id(records_root, before)
    assert artifact_core.is_valid_id10(
        backlog_id
    ), f"Expected id10 backlog, got {backlog_id!r}"

    # 4. First aw ipd scaffold
    before = _meta_ids(records_root)
    rc_p, out_p, err_p = _run_cli_inproc(
        repo,
        [
            "ipd",
            "scaffold",
            "--kind",
            "child",
            "--title",
            "First id10 child plan",
            "--set",
            "fresh",
            "--order",
            "1",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--author",
            "tester",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_p == 0, f"ipd scaffold failed:\n{out_p}\n{err_p}"
    plan_id = _extract_new_meta_id(records_root, before)
    assert artifact_core.is_valid_id10(plan_id), f"Expected id10 plan, got {plan_id!r}"


@pytest.mark.parametrize(
    ("label", "preset", "extra_flags"),
    [
        ("private-target", "private-target", []),
        (
            "public-target-private-companion",
            "public-target-private-companion",
            ["--companion-dir"],
        ),
        ("completely-clean-target", "completely-clean-target", []),
        ("local-only", "local-only", []),
        (
            "private-target-untracked",
            "private-target",
            ["--records-backend", "repository-untracked"],
        ),
    ],
)
def test_aw_install_fresh_repo_stamps_id10_across_all_presets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    label: str,
    preset: str,
    extra_flags: list[str],
) -> None:
    """Fresh `aw install` stamps artifact_ids.issuance_mode == 'id10' across every supported preset."""
    aw_home = tmp_path / f"aw_home_{label}"
    aw_home.mkdir()
    repo = tmp_path / f"repo_{label}"
    _init_git_repo(repo)
    (repo / "README.md").write_text(f"# {label}\n", encoding="utf-8")
    _commit_all(repo, "init")

    argv = [
        "install",
        str(repo),
        "--source",
        str(REPO_SOURCE_WORKFLOWS),
        "--preset",
        preset,
        "--yes",
        "--no-interactive",
    ]
    companion_dir: Optional[Path] = None
    if extra_flags == ["--companion-dir"]:
        companion_dir = tmp_path / f"companion_{label}"
        _init_git_repo(companion_dir)
        (companion_dir / ".gitkeep").write_text("", encoding="utf-8")
        _commit_all(companion_dir, "init companion")
        argv.extend(["--companion-dir", str(companion_dir)])
    else:
        argv.extend(extra_flags)

    rc, out, err = _run_cli_inproc(repo, argv, aw_home=aw_home)
    assert rc == 0, f"aw install ({label}) failed:\n{out}\n{err}"

    monkeypatch.setenv("AW_HOME", str(aw_home))
    ctx = resolve_project_context(target_repo=str(repo), aw_home=str(aw_home))
    proj_file = Path(ctx.physical_classes["config_project"])
    assert proj_file.is_file(), f"Expected project.json at {proj_file} for {label}"
    proj_data = json.loads(proj_file.read_text(encoding="utf-8"))
    assert proj_data.get("artifact_ids") == {"issuance_mode": "id10"}
    assert config.get_artifact_id_issuance_mode(repo) == "id10"


@pytest.mark.core
def test_engine_install_into_repo_stamps_id10_and_matches_preview(
    tmp_path: Path,
) -> None:
    """Direct engine.install_into_repo stamps id10 and matches plan_project_json_update byte-for-byte."""
    assert config.ARTIFACT_ID_ISSUANCE_MODE_DEFAULT == "id6"

    source_root = engine.resolve_source_root(None)
    repo = tmp_path / "direct_repo"
    repo.mkdir()

    planned = engine.plan_project_json_update(repo)
    assert ".aw/config/project.json" in planned
    planned_bytes = planned[".aw/config/project.json"]
    planned_data = json.loads(planned_bytes.decode("utf-8"))
    assert planned_data.get("artifact_ids", {}).get("issuance_mode") == "id10"

    engine.install_into_repo(repo, source_root, yes=True, no_color=True)
    disk_bytes = (repo / ".aw" / "config" / "project.json").read_bytes()
    assert disk_bytes == planned_bytes
    disk_data = json.loads(disk_bytes.decode("utf-8"))
    assert disk_data.get("artifact_ids", {}).get("issuance_mode") == "id10"
    assert config.get_artifact_id_issuance_mode(repo) == "id10"
    assert engine.plan_project_json_update(repo) == {}


def test_engine_run_diff_fresh_repo_matches_install_into_repo(tmp_path: Path) -> None:
    """engine.run --diff on a fresh repo previews id10 and becomes a no-op after install_into_repo."""
    source_root = engine.resolve_source_root(None)
    repo = tmp_path / "diff_fresh_repo"
    repo.mkdir()

    diff_out = _run_engine_diff(repo)
    assert "Diff: .aw/config/project.json" in diff_out
    assert '"issuance_mode": "id10"' in diff_out

    engine.install_into_repo(repo, source_root, yes=True, no_color=True)
    assert "No changes (everything is already current)." in _run_engine_diff(repo)


def test_engine_install_and_diff_existing_project_json_without_metadata_schema_preserves_id6(
    tmp_path: Path,
) -> None:
    """Existing project.json omitting metadata_schema and artifact_ids adds metadata_schema/cutovers without flipping to id10."""
    source_root = engine.resolve_source_root(None)
    repo = tmp_path / "existing_no_meta_repo"
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True)
    proj_file = cfg_dir / "project.json"
    proj_file.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "private-target",
                "role": "target",
                "custom_team_flag": "keep",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    planned = engine.plan_project_json_update(repo)
    assert ".aw/config/project.json" in planned
    planned_bytes = planned[".aw/config/project.json"]
    planned_data = json.loads(planned_bytes.decode("utf-8"))
    assert planned_data["metadata_schema"] == 2
    assert "cutovers" in planned_data
    assert planned_data["custom_team_flag"] == "keep"
    assert "artifact_ids" not in planned_data

    diff_out = _run_engine_diff(repo)
    assert "Diff: .aw/config/project.json" in diff_out
    assert '"metadata_schema": 2' in diff_out
    assert '"artifact_ids"' not in diff_out

    engine.install_into_repo(repo, source_root, yes=True, no_color=True)
    disk_bytes = proj_file.read_bytes()
    assert disk_bytes == planned_bytes
    disk_data = json.loads(disk_bytes.decode("utf-8"))
    assert disk_data["metadata_schema"] == 2
    assert "cutovers" in disk_data
    assert "artifact_ids" not in disk_data
    assert config.get_artifact_id_issuance_mode(repo) == "id6"
    assert engine.plan_project_json_update(repo) == {}


@pytest.mark.parametrize(
    ("name", "initial_proj", "expected_ai"),
    [
        (
            "explicit_id6",
            {
                "schema_version": 2,
                "metadata_schema": 2,
                "preset": "private-target",
                "role": "target",
                "artifact_ids": {"issuance_mode": "id6", "custom": "keep"},
            },
            {"issuance_mode": "id6", "custom": "keep"},
        ),
        (
            "absent_with_meta2",
            {
                "schema_version": 2,
                "metadata_schema": 2,
                "preset": "private-target",
                "role": "target",
            },
            None,
        ),
        (
            "absent_without_meta",
            {
                "schema_version": 2,
                "preset": "private-target",
                "role": "target",
            },
            None,
        ),
        (
            "empty_artifact_ids",
            {
                "schema_version": 2,
                "metadata_schema": 2,
                "preset": "private-target",
                "role": "target",
                "artifact_ids": {},
            },
            {},
        ),
    ],
)
def test_reinstall_preserves_explicit_id6_and_absent_or_empty_modes(
    tmp_path: Path,
    name: str,
    initial_proj: dict[str, object],
    expected_ai: Optional[dict[str, object]],
) -> None:
    """Reinstalling over existing repos (absent, empty {}, explicit id6) never flips to id10."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / f"repo_{name}"
    _init_git_repo(repo)
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(initial_proj, indent=2) + "\n",
        encoding="utf-8",
    )
    _commit_all(repo, f"seed {name}")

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
            "--no-interactive",
        ],
        aw_home=aw_home,
    )
    assert rc == 0, f"aw install ({name}) failed:\n{out}\n{err}"

    data = json.loads((cfg_dir / "project.json").read_text(encoding="utf-8"))
    if expected_ai is None:
        assert "artifact_ids" not in data, f"{name} unexpectedly stamped artifact_ids"
    else:
        assert data.get("artifact_ids") == expected_ai
    assert config.get_artifact_id_issuance_mode(repo) == "id6"


def test_reinstall_replace_config_resets_artifact_ids_to_id6_fallback(
    tmp_path: Path,
) -> None:
    """persist_project_policy(..., replace_config=True) on an existing repo resets artifact_ids to omitted (id6 fallback)."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    source_root = engine.resolve_source_root(None)
    repo_rep = tmp_path / "repo_replace_config"
    _init_git_repo(repo_rep)
    cfg_rep = repo_rep / ".aw" / "config"
    cfg_rep.mkdir(parents=True)
    (cfg_rep / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "private-target",
                "role": "target",
                "artifact_ids": {"issuance_mode": "id10"},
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
    persist_project_policy(str(repo_rep), policy, replace_config=True)
    engine.install_into_repo(repo_rep, source_root, yes=True, no_color=True)
    rep_data = json.loads((cfg_rep / "project.json").read_text(encoding="utf-8"))
    assert "artifact_ids" not in rep_data
    assert config.get_artifact_id_issuance_mode(repo_rep) == "id6"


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


def test_fresh_id10_repo_pause_reverts_to_id6_keeps_id10_readable_and_mnemonic_active(
    tmp_path: Path,
) -> None:
    """`aw migrate artifact-ids --pause` on a fresh id10 repo reverts mints to id6 while keeping id10 readable and passing aw check."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "pause_repo"
    _init_git_repo(repo)
    (repo / "README.md").write_text("# pause test\n", encoding="utf-8")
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
            "--no-interactive",
        ],
        aw_home=aw_home,
    )
    assert rc == 0, f"aw install failed:\n{out}\n{err}"

    records_root = repo / ".aw" / "records"

    # Mint initial id10 records
    before = _meta_ids(records_root)
    rc_b1, out_b1, err_b1 = _run_cli_inproc(
        repo,
        [
            "backlog",
            "new",
            "--summary",
            "Pre-pause id10 backlog item",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--set",
            "fresh",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_b1 == 0, f"pre-pause backlog new failed:\n{out_b1}\n{err_b1}"
    id10_backlog = _extract_new_meta_id(records_root, before)
    assert artifact_core.is_valid_id10(id10_backlog)

    before = _meta_ids(records_root)
    rc_s1, out_s1, err_s1 = _run_cli_inproc(
        repo,
        [
            "specs",
            "new",
            "--title",
            "Pre-pause id10 spec",
            "--slug",
            "pre-pause-id10-spec",
            "--set",
            "fresh",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_s1 == 0, f"pre-pause specs new failed:\n{out_s1}\n{err_s1}"
    id10_spec = _extract_new_meta_id(records_root, before)
    assert artifact_core.is_valid_id10(id10_spec)

    _commit_all(repo, "commit pre-pause id10 records")

    # Pause issuance back to id6
    rc_p, out_p, err_p = _run_cli_inproc(
        repo,
        ["migrate", "artifact-ids", "--pause"],
        aw_home=aw_home,
    )
    assert rc_p == 0, f"migrate artifact-ids --pause failed:\n{out_p}\n{err_p}"

    proj_data = json.loads(
        (repo / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    assert proj_data.get("artifact_ids", {}).get("issuance_mode") == "id6"
    assert config.get_artifact_id_issuance_mode(repo) == "id6"

    # Subsequent artifact creations mint id6
    before = _meta_ids(records_root)
    rc_b2, out_b2, err_b2 = _run_cli_inproc(
        repo,
        [
            "backlog",
            "new",
            "--summary",
            "Post-pause id6 backlog item",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--set",
            "paused",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_b2 == 0, f"post-pause backlog new failed:\n{out_b2}\n{err_b2}"
    id6_backlog = _extract_new_meta_id(records_root, before)
    assert artifact_core.is_valid_id6(id6_backlog)
    assert not artifact_core.is_valid_id10(id6_backlog)

    before = _meta_ids(records_root)
    rc_ipd, out_ipd, err_ipd = _run_cli_inproc(
        repo,
        [
            "ipd",
            "scaffold",
            "--kind",
            "child",
            "--title",
            "Post-pause id6 plan",
            "--set",
            "paused",
            "--order",
            "1",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--author",
            "tester",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_ipd == 0, f"post-pause ipd scaffold failed:\n{out_ipd}\n{err_ipd}"
    id6_plan = _extract_new_meta_id(records_root, before)
    assert artifact_core.is_valid_id6(id6_plan)
    assert not artifact_core.is_valid_id10(id6_plan)

    # Mnemonic <setid> enforcement stays active after pause
    rc_bad_set, out_bad_set, err_bad_set = _run_cli_inproc(
        repo,
        [
            "ipd",
            "scaffold",
            "--kind",
            "child",
            "--title",
            "Bad setid after pause",
            "--set",
            "2026bad",
            "--order",
            "2",
            "--priority",
            "medium",
            "--work-kind",
            "feature",
            "--author",
            "tester",
            "--apply",
        ],
        aw_home=aw_home,
    )
    assert rc_bad_set != 0, (
        "Expected mnemonic setid validation to refuse non-mnemonic setid after pause:\n"
        f"{out_bad_set}\n{err_bad_set}"
    )

    # Existing id10 records remain readable
    for id10_id in (id10_backlog, id10_spec):
        rc_show, out_show, err_show = _run_cli_inproc(
            repo, ["show", id10_id], aw_home=aw_home
        )
        assert rc_show == 0, f"aw show {id10_id} failed:\n{out_show}\n{err_show}"
        assert id10_id in out_show

    # Repo passes aw check
    rc_chk, out_chk, err_chk = _run_cli_inproc(
        repo, ["check", "--agent"], aw_home=aw_home
    )
    assert rc_chk == 0, f"aw check --agent failed after pause:\n{out_chk}\n{err_chk}"


def test_placement_switch_preserves_artifact_ids_and_metadata_schema(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """placement_switch.execute_placement_switch preserves both artifact_ids and metadata_schema."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "switch_repo"
    _init_git_repo(repo)
    (repo / "README.md").write_text("# switch test\n", encoding="utf-8")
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
            "--no-interactive",
        ],
        aw_home=aw_home,
    )
    assert rc == 0, f"aw install failed:\n{out}\n{err}"

    proj_file = repo / ".aw" / "config" / "project.json"
    proj_data = json.loads(proj_file.read_text(encoding="utf-8"))
    assert proj_data.get("metadata_schema") == 2
    assert proj_data.get("artifact_ids") == {"issuance_mode": "id10"}
    proj_data["artifact_ids"] = {"issuance_mode": "id10", "custom": "keep"}
    proj_file.write_text(json.dumps(proj_data, indent=2) + "\n", encoding="utf-8")
    _commit_all(repo, "add custom artifact_ids key before placement switch")

    monkeypatch.setenv("AW_HOME", str(aw_home))
    pls, gps, dm, rb, ds = get_preset_defaults(Preset.LOCAL_ONLY.value)
    target_policy = ProjectPolicy(
        preset=Preset.LOCAL_ONLY.value,
        role=ProjectRole.TARGET.value,
        delivery_mode=dm,
        records_backend=rb,
        durability_state=ds,
        placements=pls,
        git_policies=gps,
        aw_home=str(aw_home),
    )
    result = placement_switch.execute_placement_switch(
        repo, target_policy, aw_home=aw_home
    )
    assert result.to_preset == Preset.LOCAL_ONLY.value

    relocated_proj = result.to_config_dir / "project.json"
    assert relocated_proj.is_file()
    relocated_data = json.loads(relocated_proj.read_text(encoding="utf-8"))
    assert relocated_data.get("metadata_schema") == 2
    assert relocated_data.get("artifact_ids") == {
        "issuance_mode": "id10",
        "custom": "keep",
    }
    assert config.get_artifact_id_issuance_mode(repo) == "id10"
