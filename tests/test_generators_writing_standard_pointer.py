"""Tests asserting generated plans, specs, and backlog items name the writing standard (IPD 15xad-qos36)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.support import clone_template_git_repo, coordinator_role, run_cli_inproc

pytestmark = pytest.mark.core

POINTER_SNIPPET = ".aw/system/workflows/technical-writing/technical-writing.md"


def _assert_pointer_before_history(text: str, label: str) -> None:
    """Assert the writing standard pointer appears once in the body after the YAML mirror."""
    assert (
        text.count(POINTER_SNIPPET) == 1
    ), f"Expected exactly one pointer in {label}, found {text.count(POINTER_SNIPPET)}"
    assert text.startswith("---\n"), f"Missing leading YAML mirror in {label}"
    _, rest = text.split("---\n", 1)
    assert "\n---\n" in rest, f"Unterminated YAML mirror in {label}"
    mirror, body = rest.split("\n---\n", 1)
    assert (
        POINTER_SNIPPET not in mirror
    ), f"Pointer unexpectedly inside YAML mirror in {label}"
    assert POINTER_SNIPPET in body, f"Pointer missing from body in {label}"
    for heading in ("## Goal", "## Scope"):
        if heading in body:
            pre_sec, post_sec = body.split(heading, 1)
            assert (
                POINTER_SNIPPET in pre_sec
            ), f"Pointer not before {heading!r} in {label}"
            assert (
                POINTER_SNIPPET not in post_sec
            ), f"Pointer unexpectedly found after {heading!r} in {label}"
            break


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Create a temporary git repository with standard records directories."""
    r = clone_template_git_repo(tmp_path / "repo")
    (r / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (r / ".aw" / "records" / "specs" / "draft").mkdir(parents=True)
    (r / ".aw" / "records" / "specs" / "to-review").mkdir(parents=True)
    (r / ".aw" / "records" / "backlog" / "open").mkdir(parents=True)
    (r / ".aw" / "records" / "backlog" / "parked").mkdir(parents=True)
    return r


def test_ipd_scaffold_child_writing_standard_pointer(repo: Path) -> None:
    """Assert child plan scaffold emits the writing standard pointer and retains it through to-review."""
    res = run_cli_inproc(
        "ipd",
        "scaffold",
        "--dir",
        str(repo),
        "--kind",
        "child",
        "--title",
        "Test Child Plan",
        "--set",
        "testset",
        "--order",
        "1",
        "--author",
        "testauthor",
        "--priority",
        "high",
        "--work-kind",
        "feature",
        "--apply",
        cwd=repo,
    )
    assert res.returncode == 0, f"ipd scaffold child failed: {res.stdout}\n{res.stderr}"

    child_file = next(
        (repo / ".aw" / "records" / "plans" / "pending").glob("*-01-*.ipd.md")
    )
    _assert_pointer_before_history(
        child_file.read_text(encoding="utf-8"), "scaffolded child plan"
    )

    lint = run_cli_inproc("ipd", "lint", str(child_file), "--phase", "author", cwd=repo)
    assert lint.returncode == 0, f"ipd lint author failed: {lint.stdout}\n{lint.stderr}"

    with coordinator_role():
        trans = run_cli_inproc(
            "ipd",
            "set",
            "to-review",
            str(child_file),
            "--dir",
            str(repo),
            "--scope-paths",
            "agent_workflows/example.py",
            "--dependencies",
            "none",
            "--message",
            "advancing child to review",
            "--yes",
            cwd=repo,
        )
    assert (
        trans.returncode == 0
    ), f"ipd set to-review failed: {trans.stdout}\n{trans.stderr}"

    _assert_pointer_before_history(
        child_file.read_text(encoding="utf-8"), "post-transition child plan"
    )


def test_ipd_scaffold_orchestrator_writing_standard_pointer(repo: Path) -> None:
    """Assert orchestrator plan scaffold emits the writing standard pointer and lints conforming."""
    res = run_cli_inproc(
        "ipd",
        "scaffold",
        "--dir",
        str(repo),
        "--kind",
        "orchestrator",
        "--title",
        "Test Orchestrator Plan",
        "--set",
        "testset",
        "--order",
        "0",
        "--author",
        "testauthor",
        "--priority",
        "high",
        "--work-kind",
        "feature",
        "--apply",
        cwd=repo,
    )
    assert (
        res.returncode == 0
    ), f"ipd scaffold orchestrator failed: {res.stdout}\n{res.stderr}"

    orch_file = next(
        (repo / ".aw" / "records" / "plans" / "pending").glob("*-00-*.ipd.md")
    )
    _assert_pointer_before_history(
        orch_file.read_text(encoding="utf-8"), "scaffolded orchestrator plan"
    )

    lint = run_cli_inproc("ipd", "lint", str(orch_file), "--phase", "author", cwd=repo)
    assert lint.returncode == 0, f"ipd lint author failed: {lint.stdout}\n{lint.stderr}"


def test_specs_new_writing_standard_pointer(repo: Path) -> None:
    """Assert specs new emits the writing standard pointer and retains it through to-review."""
    res = run_cli_inproc(
        "specs",
        "new",
        "--dir",
        str(repo),
        "--title",
        "Test Spec",
        "--apply",
        cwd=repo,
    )
    assert res.returncode == 0, f"specs new failed: {res.stdout}\n{res.stderr}"

    spec_file = next((repo / ".aw" / "records" / "specs").rglob("*.spec.md"))
    _assert_pointer_before_history(spec_file.read_text(encoding="utf-8"), "new spec")

    chk = run_cli_inproc("specs", "check", "--dir", str(repo), cwd=repo)
    assert chk.returncode == 0, f"specs check failed: {chk.stdout}\n{chk.stderr}"

    with coordinator_role():
        trans = run_cli_inproc(
            "specs",
            "set",
            str(spec_file),
            "--status",
            "to-review",
            "--dir",
            str(repo),
            "--message",
            "advancing spec to review",
            cwd=repo,
        )
    assert (
        trans.returncode == 0
    ), f"specs set to-review failed: {trans.stdout}\n{trans.stderr}"

    spec_after = next((repo / ".aw" / "records" / "specs").rglob("*.spec.md"))
    _assert_pointer_before_history(
        spec_after.read_text(encoding="utf-8"), "post-transition spec"
    )


def test_backlog_new_writing_standard_pointer(repo: Path) -> None:
    """Assert backlog new emits the writing standard pointer and retains it through parked."""
    res = run_cli_inproc(
        "backlog",
        "new",
        "--dir",
        str(repo),
        "--summary",
        "test backlog item",
        "--set",
        "testset",
        "--work-kind",
        "feature",
        "--priority",
        "high",
        "--apply",
        cwd=repo,
    )
    assert res.returncode == 0, f"backlog new failed: {res.stdout}\n{res.stderr}"

    backlog_file = next((repo / ".aw" / "records" / "backlog").rglob("*.backlog.md"))
    _assert_pointer_before_history(
        backlog_file.read_text(encoding="utf-8"), "new backlog item"
    )

    chk = run_cli_inproc("backlog", "check", "--dir", str(repo), cwd=repo)
    assert chk.returncode == 0, f"backlog check failed: {chk.stdout}\n{chk.stderr}"

    with coordinator_role():
        trans = run_cli_inproc(
            "backlog",
            "set",
            str(backlog_file),
            "--status",
            "parked",
            "--dir",
            str(repo),
            "--message",
            "parking backlog item",
            cwd=repo,
        )
    assert (
        trans.returncode == 0
    ), f"backlog set parked failed: {trans.stdout}\n{trans.stderr}"

    backlog_after = next((repo / ".aw" / "records" / "backlog").rglob("*.backlog.md"))
    _assert_pointer_before_history(
        backlog_after.read_text(encoding="utf-8"), "post-transition backlog item"
    )
