"""Behavioral tests for read-tree-README pointers and durable citation guidance (IPD 26yaj-mek30).

Verifies:
(a) `python3 tools/regen_agents_block.py --check` exits 0;
(b) `AGENTS.md`, `engine.agents_pointer_prose` for both layouts, and `.aw/records/README.md`
    state the read-tree-README rule and reference `aw check citations`;
(c) every tracked typed-artifact tree under `.aw/records/` (excluding `.aw/records/meta/` and
    untracked local runtime directories) has a `README.md` linked from `.aw/records/README.md`,
    states its editing rule, includes durable citation pointers on technical-artifact trees,
    and contains no em or en dashes; and
(d) installing into a scratch repository via `agent_workflows/engine.py::install_into_repo`
    emits the read-tree-README pointer and durable citation guidance in `AGENTS.md` and
    templated READMEs for both `aw` and `legacy` layouts with zero dangling doc references.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import pytest

from agent_workflows import doctor, engine
from tests import support

pytestmark = pytest.mark.core

REPO_ROOT = support.REPO_ROOT

EM_DASH = "\u2014"
EN_DASH = "\u2013"

EXPECTED_TYPED_TREES = {
    "backlog",
    "comms",
    "plans",
    "prompt-library",
    "prompts",
    "releases",
    "research",
    "reviews",
    "roadmaps",
    "specs",
    "walkthroughs",
}

TECHNICAL_ARTIFACT_TREES = {
    "backlog",
    "plans",
    "prompts",
    "research",
    "reviews",
    "roadmaps",
    "specs",
    "walkthroughs",
}


def _assert_no_dashes(text: str, label: str) -> None:
    assert EM_DASH not in text, f"Unexpected em dash found in {label}"
    assert EN_DASH not in text, f"Unexpected en dash found in {label}"


def _assert_durable_citation_guidance(text: str, label: str) -> None:
    for token in (
        "path::Symbol",
        "path#Heading",
        '`path` "text"',
        "aw check citations",
    ):
        assert token in text, f"Missing {token!r} in {label}"


def test_regen_agents_block_check_exits_zero() -> None:
    """(a) `python3 tools/regen_agents_block.py --check` exits 0."""
    env = dict(os.environ)
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{REPO_ROOT}{os.pathsep}{existing_pp}" if existing_pp else str(REPO_ROOT)
    )
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "tools" / "regen_agents_block.py"),
            "--check",
            "--dir",
            str(REPO_ROOT),
        ],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, (
        f"regen_agents_block.py --check exited {proc.returncode}:\n"
        f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    assert "Up to date" in proc.stdout


def test_agents_md_and_records_root_readme_state_rule_and_citations() -> None:
    """(b) `AGENTS.md`, `agents_pointer_prose` (both layouts), and `.aw/records/README.md` carry the rule."""
    agents_text = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "### Read a records tree's README before editing" in agents_text
    assert ".aw/records/README.md" in agents_text
    _assert_durable_citation_guidance(agents_text, "AGENTS.md")

    for layout, expected_root in (
        ("aw", ".aw/records/README.md"),
        ("legacy", ".agents/README.md"),
    ):
        prose = engine.agents_pointer_prose(target_layout=layout)
        assert "### Read a records tree's README before editing" in prose
        assert expected_root in prose
        _assert_durable_citation_guidance(prose, f"agents_pointer_prose({layout!r})")
        _assert_no_dashes(prose, f"agents_pointer_prose({layout!r})")

    records_readme = (REPO_ROOT / ".aw" / "records" / "README.md").read_text(
        encoding="utf-8"
    )
    assert (
        "Read a tree's `README.md` before creating or editing any artifact in that tree."
        in records_readme
    )
    assert ".aw/records/meta/" in records_readme
    assert "aw index rebuild" in records_readme
    assert "records/plans/INDEX.*" not in records_readme
    assert "records/research/INDEX.*" not in records_readme
    assert "records/history.jsonl" not in records_readme
    _assert_durable_citation_guidance(records_readme, ".aw/records/README.md")
    _assert_no_dashes(records_readme, ".aw/records/README.md")


def test_every_tracked_typed_tree_has_linked_readme_and_rules() -> None:
    """(c) Every tracked typed-artifact tree under `.aw/records/` has a linked README with no em/en dashes."""
    proc = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", ".aw/records/"],
        capture_output=True,
        text=True,
        check=True,
    )
    tracked_trees: set[str] = set()
    for rel in proc.stdout.splitlines():
        parts = Path(rel).parts
        if len(parts) >= 4 and parts[0] == ".aw" and parts[1] == "records":
            tree = parts[2]
            if tree != "meta":
                tracked_trees.add(tree)

    assert tracked_trees == EXPECTED_TYPED_TREES, (
        f"Tracked typed-artifact trees mismatch: found {sorted(tracked_trees)}, "
        f"expected {sorted(EXPECTED_TYPED_TREES)}"
    )

    records_readme = (REPO_ROOT / ".aw" / "records" / "README.md").read_text(
        encoding="utf-8"
    )

    for tree in sorted(tracked_trees):
        readme_path = REPO_ROOT / ".aw" / "records" / tree / "README.md"
        assert readme_path.is_file(), f"Missing tree README: {readme_path}"
        assert (
            f"{tree}/README.md" in records_readme
        ), f".aw/records/README.md must link {tree}/README.md"

        text = readme_path.read_text(encoding="utf-8")
        opening = "\n".join(text.splitlines()[:25])
        assert (
            "read this README" in opening
        ), f"Opening section of .aw/records/{tree}/README.md must instruct reading the README"
        _assert_no_dashes(text, f".aw/records/{tree}/README.md")
        assert (
            "plan-review-long" not in text
        ), f"Legacy plan-review-long reference found in .aw/records/{tree}/README.md"

        if tree in TECHNICAL_ARTIFACT_TREES:
            _assert_durable_citation_guidance(text, f".aw/records/{tree}/README.md")


def test_install_into_repo_emits_read_tree_readme_pointers_and_templates() -> None:
    """(d) `install_into_repo` emits read-tree-README pointers in AGENTS.md and templated READMEs."""
    with tempfile.TemporaryDirectory() as td:
        aw_repo = support.init_repo(Path(td) / "scratch-aw")
        result_aw = engine.install_into_repo(
            aw_repo,
            support.SOURCE_WORKFLOWS,
            dry_run=False,
            backup=False,
            prune=False,
            yes=True,
            no_color=True,
            target_layout="aw",
        )
        assert not result_aw.get("errors"), result_aw

        aw_agents = (aw_repo / "AGENTS.md").read_text(encoding="utf-8")
        assert "### Read a records tree's README before editing" in aw_agents
        assert ".aw/records/README.md" in aw_agents
        _assert_durable_citation_guidance(aw_agents, "installed aw AGENTS.md")
        _assert_no_dashes(aw_agents, "installed aw AGENTS.md")

        aw_templated_readmes = [
            ".aw/records/README.md",
            ".aw/records/plans/README.md",
            ".aw/records/specs/README.md",
            ".aw/records/research/README.md",
            ".aw/records/walkthroughs/README.md",
            ".aw/records/prompt-library/README.md",
            ".aw/records/prompts/README.md",
        ]
        for rel in aw_templated_readmes:
            path = aw_repo / rel
            assert path.is_file(), f"Missing installed README: {rel}"
            text = path.read_text(encoding="utf-8")
            assert (
                "before creating or editing" in text.lower()
            ), f"Missing read-before-editing pointer in installed {rel}"
            _assert_durable_citation_guidance(text, f"installed {rel}")
            _assert_no_dashes(text, f"installed {rel}")
            assert "plan-review-long" not in text

        cfg_path = aw_repo / ".aw" / "config" / "project.json"
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "preset": "private-target",
                    "role": "target",
                    "placements": {"records": "target-tracked"},
                    "records_backend": "repository",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        dangles_aw = doctor.probe_installed_doc_references(aw_repo)
        assert dangles_aw == [], f"Unexpected dangling refs in aw install: {dangles_aw}"

        legacy_repo = support.init_repo(Path(td) / "scratch-legacy")
        wf_dir = legacy_repo / ".agents" / "workflows"
        wf_dir.mkdir(parents=True)
        (wf_dir / "index.md").write_text("# Workflows\n", encoding="utf-8")
        support.git(legacy_repo, "add", ".")
        support.git(legacy_repo, "commit", "-m", "seed legacy layout")

        result_legacy = engine.install_into_repo(
            legacy_repo,
            support.SOURCE_WORKFLOWS,
            dry_run=False,
            backup=False,
            prune=False,
            yes=True,
            no_color=True,
            target_layout="legacy",
        )
        assert not result_legacy.get("errors"), result_legacy

        legacy_agents = (legacy_repo / "AGENTS.md").read_text(encoding="utf-8")
        assert "### Read a records tree's README before editing" in legacy_agents
        assert ".agents/README.md" in legacy_agents
        _assert_durable_citation_guidance(legacy_agents, "installed legacy AGENTS.md")
        _assert_no_dashes(legacy_agents, "installed legacy AGENTS.md")

        legacy_templated_readmes = [
            ".agents/README.md",
            ".agents/docs/README.md",
            ".agents/plans/README.md",
            ".agents/docs/specs/README.md",
            ".agents/docs/research/README.md",
            ".agents/docs/walkthroughs/README.md",
            ".agents/docs/prompts/README.md",
            ".agents/prompts/README.md",
        ]
        for rel in legacy_templated_readmes:
            path = legacy_repo / rel
            assert path.is_file(), f"Missing installed legacy README: {rel}"
            text = path.read_text(encoding="utf-8")
            assert (
                "before creating or editing" in text.lower()
            ), f"Missing read-before-editing pointer in installed {rel}"
            _assert_durable_citation_guidance(text, f"installed {rel}")
            _assert_no_dashes(text, f"installed {rel}")
            assert "plan-review-long" not in text

        dangles_legacy = doctor.probe_installed_doc_references(legacy_repo)
        assert (
            dangles_legacy == []
        ), f"Unexpected dangling refs in legacy install: {dangles_legacy}"
