"""Regression test for _extract_plan_id forwarding repo_root on companion repos (D-03)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_workflows import ipd_lifecycle
from agent_workflows.migrations.chain import MetadataSchemaError


def test_extract_plan_id_companion_repo_forwards_repo_root(tmp_path: Path) -> None:
    target = tmp_path / "target"
    companion = tmp_path / "target.aw"
    (target / ".aw" / "config").mkdir(parents=True)
    (target / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "public-target-private-companion",
                "role": "target",
                "records_backend": "companion",
                "metadata_schema": 2,
                "placements": {"records": "companion-tracked"},
                "git_policies": {"records": "companion-git"},
            }
        ),
        encoding="utf-8",
    )
    (companion / ".aw" / "config").mkdir(parents=True)
    (companion / ".aw" / "companion_identity.json").write_text(
        json.dumps({"role": "companion", "target_repo": str(target)}),
        encoding="utf-8",
    )
    plans_dir = companion / "records" / "plans" / "pending"
    meta_dir = companion / "records" / "meta"
    plans_dir.mkdir(parents=True)
    meta_dir.mkdir(parents=True)

    plan_id = "12bab-cac34"
    plan_path = plans_dir / f"20261223-demo-01-{plan_id}-sample.ipd.md"
    plan_path.write_text(
        f"---\nid: {plan_id}\nstatus: auto-approved\n---\n# IPD: Sample\n",
        encoding="utf-8",
    )
    (meta_dir / f"{plan_id}.jsonl").write_text(
        json.dumps(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-23T00:00:00+00:00",
                "op": "create",
                "actor": {"tool": "test"},
                "path": f"plans/pending/{plan_path.name}",
                "fields": {
                    "id": plan_id,
                    "type": "ipd",
                    "status": "auto-approved",
                    "title": "Sample",
                    "set": "demo",
                    "order": 1,
                    "plan_role": "child",
                    "priority": "high",
                    "work_kind": "feature",
                },
                "message": "created.",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    # Mirror the real-world companion case: an untracked non-mirror markdown file
    # (such as a session handoff prompt) causes repo_has_legacy_records(companion)
    # to return True when metadata_schema=2 is not read from the owning target repo.
    untracked_dir = companion / "records" / "prompts" / "untracked"
    untracked_dir.mkdir(parents=True)
    (untracked_dir / "session-handoff.md").write_text("# Handoff\n", encoding="utf-8")

    with pytest.raises(MetadataSchemaError):
        ipd_lifecycle._extract_plan_id(plan_path)

    # Forwarding repo_root resolves metadata_schema=2 from target instead of failing
    # with MetadataSchemaError against companion's empty .aw/config directory.
    assert ipd_lifecycle._extract_plan_id(plan_path, repo_root=target) == plan_id
