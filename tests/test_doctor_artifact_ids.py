"""Behavioral tests for `aw doctor` artifact_ids.issuance_mode advisory and QUICKSTART parity.

IPD: 18roc-cif11 (Set install-id10, Order 02).
Covers:
- Non-failing `aw doctor` advisory for metadata-v2 repositories omitting `artifact_ids.issuance_mode`
  (or setting null / empty `{}`) across human, compact `--agent`, `--agent --verbose`, and `--json`.
- Suppression of the advisory for explicitly paused `"id6"`, explicit `"id10"`, and pre-v2 or
  unconfigured repositories.
- Non-failing malformed fallback advisory for non-dict `artifact_ids` or invalid `issuance_mode`,
  plus resilience when `project.json` is unreadable or invalid JSON.
- Parity between freshly generated `.aw/QUICKSTART.md` (`engine.install_into_repo`) and tracked
  `.aw/QUICKSTART.md`, with zero em or en dashes.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

import pytest

from agent_workflows import doctor, engine, versioning
from tests.conformance_matrix import run_cli_inproc

REPO_ROOT = Path(__file__).resolve().parents[1]


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=str(root), check=True, capture_output=True)


def _make_clean_doctor_repo(
    root: Path,
    project_json: Optional[Dict[str, Any]] = None,
    raw_project_text: Optional[str] = None,
) -> Path:
    """Create a clean, committed target git repository that passes `aw doctor` with 0 drift."""
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Tester")
    (root / ".aw" / "records").mkdir(parents=True, exist_ok=True)
    packaged = versioning.resolve_version(engine.resolve_source_root(None))
    (root / ".aw" / "system").mkdir(parents=True, exist_ok=True)
    (root / ".aw" / "system" / "VERSION").write_text(packaged + "\n", encoding="utf-8")
    engine.emit_layout_artifacts(root)
    if raw_project_text is not None:
        cfg_dir = root / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(raw_project_text, encoding="utf-8")
    elif project_json is not None:
        cfg_dir = root / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps(project_json, indent=2) + "\n", encoding="utf-8"
        )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "init clean repo")
    return root


def _find_env_evidence(payload: Dict[str, Any]) -> Dict[str, Any]:
    for entry in payload.get("evidence", []):
        if isinstance(entry, dict) and entry.get("key") == "env":
            val = entry.get("value")
            assert isinstance(val, dict), f"Expected dict env evidence, got {val!r}"
            return val
    raise AssertionError(f"Missing 'env' evidence in payload: {payload!r}")


def _assert_clean_and_safe_advisory(advisory: Optional[str], repo: Path) -> str:
    assert isinstance(advisory, str) and advisory.strip(), "Expected non-empty advisory"
    assert "aw migrate artifact-ids" in advisory
    assert str(repo) not in advisory
    assert str(repo.resolve()) not in advisory
    assert "/home/" not in advisory
    assert "/tmp/" not in advisory
    assert "\u2014" not in advisory, "Advisory must not contain em dashes"
    assert "\u2013" not in advisory, "Advisory must not contain en dashes"
    return advisory


@pytest.mark.parametrize(
    ("case_name", "project_cfg"),
    [
        ("omitted_artifact_ids", {"metadata_schema": 2}),
        ("null_artifact_ids", {"metadata_schema": 2, "artifact_ids": None}),
        ("empty_artifact_ids_dict", {"metadata_schema": 2, "artifact_ids": {}}),
        (
            "null_issuance_mode",
            {"metadata_schema": 2, "artifact_ids": {"issuance_mode": None}},
        ),
    ],
)
def test_doctor_v2_absent_artifact_ids_emits_non_failing_advisory(
    tmp_path: Path, case_name: str, project_cfg: Dict[str, Any]
) -> None:
    """Metadata-v2 repos omitting artifact_ids.issuance_mode emit a non-failing advisory across all surfaces."""
    repo = _make_clean_doctor_repo(tmp_path / case_name, project_json=project_cfg)

    assert doctor.run_doctor(repo) == []

    # 1. Human surface
    human_proc = run_cli_inproc(["doctor", "--no-color"], cwd=repo)
    assert human_proc.returncode == 0, human_proc.stdout + human_proc.stderr
    assert "Artifact IDs: id6 (default)" in human_proc.stdout
    assert "Advisory:" in human_proc.stdout
    assert "aw migrate artifact-ids" in human_proc.stdout
    assert "no findings (repository is healthy)." in human_proc.stdout
    assert "\u2014" not in human_proc.stdout
    assert "\u2013" not in human_proc.stdout

    # 2. Compact --agent surface
    agent_proc = run_cli_inproc(["doctor", "--agent"], cwd=repo)
    assert agent_proc.returncode == 0, agent_proc.stdout + agent_proc.stderr
    agent_data = json.loads(agent_proc.stdout)
    assert agent_data["outcome"] == "clean"
    assert agent_data["exit"] == 0
    assert agent_data["findings"] == 0
    assert "env" in agent_data["evidence"]

    # 3. Verbose --agent surface
    verbose_proc = run_cli_inproc(["doctor", "--agent", "--verbose"], cwd=repo)
    assert verbose_proc.returncode == 0, verbose_proc.stdout + verbose_proc.stderr
    verbose_data = json.loads(verbose_proc.stdout)
    assert verbose_data["outcome"] == "clean"
    assert verbose_data["exit"] == 0
    assert verbose_data["findings"] == 0
    assert verbose_data.get("diagnostics", []) == []
    verbose_env = _find_env_evidence(verbose_data)
    assert verbose_env["artifact_id_issuance_mode"] == "id6"
    assert verbose_env["artifact_id_issuance_source"] == "absent"
    _assert_clean_and_safe_advisory(verbose_env["artifact_id_advisory"], repo)

    # 4. --json surface
    json_proc = run_cli_inproc(["doctor", "--json"], cwd=repo)
    assert json_proc.returncode == 0, json_proc.stdout + json_proc.stderr
    json_data = json.loads(json_proc.stdout)
    assert json_data["status"] == "clean"
    assert json_data["exit_code"] == 0
    assert json_data["diagnostics"] == []
    json_env = _find_env_evidence(json_data)
    assert json_env["artifact_id_issuance_mode"] == "id6"
    assert json_env["artifact_id_issuance_source"] == "absent"
    _assert_clean_and_safe_advisory(json_env["artifact_id_advisory"], repo)

    report_env = json_data["data"]["report"]["env"]
    assert report_env["artifact_id_issuance_mode"] == "id6"
    assert report_env["artifact_id_issuance_source"] == "absent"
    _assert_clean_and_safe_advisory(report_env["artifact_id_advisory"], repo)


@pytest.mark.parametrize(
    ("mode", "expected_human_label"),
    [
        ("id6", "Artifact IDs: id6 (explicit/paused)"),
        ("id10", "Artifact IDs: id10 (explicit)"),
    ],
)
def test_doctor_explicit_id6_paused_and_id10_suppress_advisory(
    tmp_path: Path, mode: str, expected_human_label: str
) -> None:
    """Explicitly paused 'id6' and explicit 'id10' report explicit source and emit no advisory."""
    repo = _make_clean_doctor_repo(
        tmp_path / f"explicit_{mode}",
        project_json={"metadata_schema": 2, "artifact_ids": {"issuance_mode": mode}},
    )

    assert doctor.run_doctor(repo) == []

    human_proc = run_cli_inproc(["doctor", "--no-color"], cwd=repo)
    assert human_proc.returncode == 0
    assert expected_human_label in human_proc.stdout
    assert "Advisory:" not in human_proc.stdout
    assert "aw migrate artifact-ids" not in human_proc.stdout

    agent_proc = run_cli_inproc(["doctor", "--agent"], cwd=repo)
    assert agent_proc.returncode == 0
    agent_data = json.loads(agent_proc.stdout)
    assert agent_data["outcome"] == "clean"
    assert agent_data["exit"] == 0
    assert agent_data["findings"] == 0

    verbose_proc = run_cli_inproc(["doctor", "--agent", "--verbose"], cwd=repo)
    assert verbose_proc.returncode == 0
    verbose_data = json.loads(verbose_proc.stdout)
    assert verbose_data["outcome"] == "clean"
    assert verbose_data["exit"] == 0
    assert verbose_data["findings"] == 0
    verbose_env = _find_env_evidence(verbose_data)
    assert verbose_env["artifact_id_issuance_mode"] == mode
    assert verbose_env["artifact_id_issuance_source"] == "explicit"
    assert verbose_env["artifact_id_advisory"] is None

    json_proc = run_cli_inproc(["doctor", "--json"], cwd=repo)
    assert json_proc.returncode == 0
    json_data = json.loads(json_proc.stdout)
    assert json_data["status"] == "clean"
    assert json_data["exit_code"] == 0
    json_env = _find_env_evidence(json_data)
    assert json_env["artifact_id_issuance_mode"] == mode
    assert json_env["artifact_id_issuance_source"] == "explicit"
    assert json_env["artifact_id_advisory"] is None


@pytest.mark.parametrize(
    ("case_name", "project_cfg"),
    [
        ("non_dict_artifact_ids", {"metadata_schema": 2, "artifact_ids": "id10"}),
        (
            "invalid_issuance_mode_str",
            {"metadata_schema": 2, "artifact_ids": {"issuance_mode": "id8"}},
        ),
        (
            "invalid_issuance_mode_int",
            {"metadata_schema": 2, "artifact_ids": {"issuance_mode": 10}},
        ),
    ],
)
def test_doctor_malformed_artifact_ids_emits_non_failing_fallback_advisory(
    tmp_path: Path, case_name: str, project_cfg: Dict[str, Any]
) -> None:
    """Malformed artifact_ids reports malformed fallback to id6 without failing CI or run_doctor."""
    repo = _make_clean_doctor_repo(tmp_path / case_name, project_json=project_cfg)

    assert doctor.run_doctor(repo) == []

    human_proc = run_cli_inproc(["doctor", "--no-color"], cwd=repo)
    assert human_proc.returncode == 0
    assert "Artifact IDs: id6 (malformed fallback)" in human_proc.stdout
    assert "Advisory:" in human_proc.stdout
    assert "malformed" in human_proc.stdout.lower()
    assert "aw migrate artifact-ids" in human_proc.stdout

    agent_proc = run_cli_inproc(["doctor", "--agent"], cwd=repo)
    assert agent_proc.returncode == 0
    agent_data = json.loads(agent_proc.stdout)
    assert agent_data["outcome"] == "clean"
    assert agent_data["exit"] == 0
    assert agent_data["findings"] == 0

    verbose_proc = run_cli_inproc(["doctor", "--agent", "--verbose"], cwd=repo)
    assert verbose_proc.returncode == 0
    verbose_data = json.loads(verbose_proc.stdout)
    assert verbose_data["outcome"] == "clean"
    assert verbose_data["exit"] == 0
    assert verbose_data["findings"] == 0
    assert verbose_data.get("diagnostics", []) == []
    verbose_env = _find_env_evidence(verbose_data)
    assert verbose_env["artifact_id_issuance_mode"] == "id6"
    assert verbose_env["artifact_id_issuance_source"] == "malformed"
    advisory_v = _assert_clean_and_safe_advisory(
        verbose_env["artifact_id_advisory"], repo
    )
    assert "malformed" in advisory_v.lower()

    json_proc = run_cli_inproc(["doctor", "--json"], cwd=repo)
    assert json_proc.returncode == 0
    json_data = json.loads(json_proc.stdout)
    assert json_data["status"] == "clean"
    assert json_data["exit_code"] == 0
    assert json_data["diagnostics"] == []
    json_env = _find_env_evidence(json_data)
    assert json_env["artifact_id_issuance_mode"] == "id6"
    assert json_env["artifact_id_issuance_source"] == "malformed"
    advisory_j = _assert_clean_and_safe_advisory(json_env["artifact_id_advisory"], repo)
    assert "malformed" in advisory_j.lower()


@pytest.mark.parametrize(
    ("case_name", "project_cfg", "raw_text"),
    [
        ("no_project_json", None, None),
        ("schema_v1", {"metadata_schema": 1}, None),
        ("missing_metadata_schema", {"schema_version": 1}, None),
        ("corrupt_project_json", None, "{not-valid-json\n"),
    ],
)
def test_doctor_pre_v2_or_unconfigured_repo_suppresses_artifact_ids_output(
    tmp_path: Path,
    case_name: str,
    project_cfg: Optional[Dict[str, Any]],
    raw_text: Optional[str],
) -> None:
    """Pre-v2, unconfigured, or unreadable project.json repos report unapplicable without aborting probes."""
    repo = _make_clean_doctor_repo(
        tmp_path / case_name,
        project_json=project_cfg,
        raw_project_text=raw_text,
    )

    env = doctor.probe_environment(repo)
    assert env.layout == ".aw"
    assert env.artifact_id_issuance_source == "unapplicable"
    assert env.artifact_id_issuance_mode is None
    assert env.artifact_id_advisory is None

    human_proc = run_cli_inproc(["doctor", "--no-color"], cwd=repo)
    assert "Artifact IDs:" not in human_proc.stdout
    assert "aw migrate artifact-ids" not in human_proc.stdout

    json_proc = run_cli_inproc(["doctor", "--json"], cwd=repo)
    payload = json.loads(json_proc.stdout)
    env_ev = _find_env_evidence(payload)
    assert env_ev["artifact_id_issuance_source"] == "unapplicable"
    assert env_ev["artifact_id_issuance_mode"] is None
    assert env_ev["artifact_id_advisory"] is None


def test_fresh_install_quickstart_guide_matches_tracked_quickstart_and_describes_id10_default(
    tmp_path: Path,
) -> None:
    """Fresh engine.install_into_repo generates .aw/QUICKSTART.md matching tracked .aw/QUICKSTART.md."""
    source_root = engine.resolve_source_root(None)
    repo = tmp_path / "fresh_quickstart_repo"
    repo.mkdir()

    engine.install_into_repo(repo, source_root, yes=True, no_color=True)

    generated = (repo / ".aw" / "QUICKSTART.md").read_text(encoding="utf-8")
    tracked = (REPO_ROOT / ".aw" / "QUICKSTART.md").read_text(encoding="utf-8")

    assert generated == tracked
    assert "fresh `aw install` repositories default to `id10`" in generated
    assert '`artifact_ids.issuance_mode = "id10"`' in generated
    assert "aw migrate artifact-ids" in generated
    assert "aw migrate artifact-ids --apply --preview-token <token>" in generated
    assert "Bare `aw migrate` never enables `id10`" in generated
    assert "aw migrate artifact-ids --pause" in generated
    assert "\u2014" not in generated
    assert "\u2013" not in generated
