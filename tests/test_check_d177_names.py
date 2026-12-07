"""Behavioral tests for D177 attribution facets in check_engine.check_names."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from agent_workflows import artifact_meta, check_engine
from tests import support

pytestmark = pytest.mark.core


def _init_v2_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    support.clone_template_git_repo(repo)
    cfg = repo / ".aw" / "config"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "project.json").write_text(
        json.dumps({"metadata_schema": 2, "records_backend": "repository"}) + "\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", ".aw/config/project.json"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "v2 config"], cwd=repo, check=True)
    return repo


def test_check_names_accepts_d177_attributed_spec_and_rejects_unattributed_dots(
    tmp_path: Path,
) -> None:
    repo = _init_v2_repo(tmp_path)

    # 1. Valid D177-attributed spec whose metadata log declares matching ace + model
    d177_rel = "specs/draft/20261025-specflow-02-72das-vif83-candidate.codex.gpt-6-astra-medium.spec.md"
    d177_path = repo / ".aw" / "records" / d177_rel
    d177_path.parent.mkdir(parents=True, exist_ok=True)
    d177_path.write_text(
        artifact_meta.render_in_file_mirror("72das-vif83", "spec", "draft")
        + "# Spec: Candidate\n",
        encoding="utf-8",
    )
    meta_dir = repo / ".aw" / "records" / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / "72das-vif83.jsonl").write_bytes(
        artifact_meta.encode_event(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-10-25T00:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": d177_rel,
                "fields": {
                    "id": "72das-vif83",
                    "type": "spec",
                    "status": "draft",
                    "set": "specflow",
                    "order": 2,
                    "ace": "codex",
                    "model": "gpt-6-astra-medium",
                },
            }
        ).encode("utf-8")
    )

    # 2. Spec with stray dots in slug and NO ace/model in metadata log must still fail
    bad_rel = "specs/draft/20261025-specflow-03-88bad-dot11-bad.stray.dots.spec.md"
    bad_path = repo / ".aw" / "records" / bad_rel
    bad_path.write_text(
        artifact_meta.render_in_file_mirror("88bad-dot11", "spec", "draft")
        + "# Spec: Bad\n",
        encoding="utf-8",
    )
    (meta_dir / "88bad-dot11.jsonl").write_bytes(
        artifact_meta.encode_event(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-10-25T00:00:00Z",
                "actor": {"tool": "test"},
                "op": "create",
                "path": bad_rel,
                "fields": {
                    "id": "88bad-dot11",
                    "type": "spec",
                    "status": "draft",
                    "set": "specflow",
                    "order": 3,
                },
            }
        ).encode("utf-8")
    )

    findings = check_engine.check_names(repo, "specs")
    bad_locs = [
        Path(d.location).name for d in findings if d.rule == "check.name-nonconformant"
    ]
    assert d177_path.name not in bad_locs
    assert bad_path.name in bad_locs
