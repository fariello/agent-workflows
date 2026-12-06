"""Outcome tests for bounding check_engine identity readers to the metadata region.

Covers IPD 80zic-med94 (E-04, E-05, E-07):
- build_dependency_index gives a quoted id6 exactly ONE owner rather than two.
- check_collisions reports no spurious check.id6-collision when a document quotes
  another document's metadata block.
- _read_item_id, _read_blocks_release, and _read_plan_status read only from the
  metadata region and ignore body quotations.
"""

from pathlib import Path
import pytest

from agent_workflows import check_engine as ce
from tests.record_builder import RecordBuilder


@pytest.fixture
def fixture_dep_tree(tmp_path: Path):
    """Build an isolated fixture tree with a real plan and a quoting research doc."""
    (tmp_path / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".aw" / "config" / "project.json").write_text(
        '{"metadata_schema": 2}\n', encoding="utf-8"
    )
    rb = RecordBuilder(tmp_path)
    plan_file = rb.plan(
        id6="ddd444",
        status="approved",
        set="fxset",
        when="2026-09-01",
        slug="plan",
        title="Plan Title",
        body="Plan body.",
    )
    assert isinstance(plan_file, Path)

    research_file = rb.research(
        id6="eee555",
        status="active",
        set="fxset",
        when="2026-09-01",
        slug="report",
        body="\n# Research Report\n\nThis document quotes another plan's metadata block:\n- Id: ddd444\n- Status: approved\n- Set: fxset\n",
    )
    assert isinstance(research_file, Path)

    return tmp_path, plan_file, research_file


def test_build_dependency_index_single_owner_on_quoted_id(fixture_dep_tree):
    """build_dependency_index must record only the declaring plan as owner of ddd444,

    not the quoting research document.
    """
    repo_root, plan_file, _ = fixture_dep_tree
    idx = ce.build_dependency_index(repo_root)

    owners = idx.owners.get("ddd444", [])
    # At pre-change HEAD, owners has length 2 (plans + research).
    # After bounding status_set.read_artifact_record, owners has length 1.
    assert len(owners) == 1, f"Expected 1 owner, got {len(owners)}: {owners}"
    assert owners[0][0] == "plans"
    assert owners[0][2] == str(plan_file)


def test_check_collisions_no_spurious_collision(fixture_dep_tree):
    """check_collisions must not report check.id6-collision between real plan and quoting doc."""
    repo_root, _, _ = fixture_dep_tree
    drift = ce.check_collisions(repo_root)
    collision_findings = [d for d in drift if d.rule == "check.id6-collision"]
    assert (
        len(collision_findings) == 0
    ), f"Expected 0 id6 collisions, got {len(collision_findings)}: {collision_findings}"


def test_bounded_accessors_ignore_body_quotations():
    """Verify that _read_item_id, _read_blocks_release, and _read_plan_status

    ignore metadata-shaped lines in body text beyond the metadata region.
    """
    body_quoted_text = (
        "# IPD: Document Header\n\n"
        "- Id: real01\n"
        "- Status: draft\n\n"
        "## Body Section\n\n"
        "Here is a quoted block:\n"
        "- Id: fff666\n"
        "- Blocks-Release: next\n"
        "- Status: reviewed\n"
    )

    assert ce._read_item_id(body_quoted_text) == "real01"
    assert ce._read_blocks_release(body_quoted_text) is None
    assert ce._read_plan_status(body_quoted_text) == "draft"
