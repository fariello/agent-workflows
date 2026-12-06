"""Core behavioral regression tests for the four cutover code-patch defects (70fod-bef11).

Covers backlog items:
- 22puz-gub26: artifact_meta.append dry_run preview and live write paths
- 15yix-rat90: runner_shared.declared_spec_paths and spec_impacts_for_queue log-backed reads
- 55vob-tos68: doctor._map_aw_to_legacy and _extract_dangling_references for prompts/pending/
- 39nig-buv76: placement_switch.retire_footprint(side="target") quickstart retirement
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from agent_workflows import (
    artifact_meta as meta,
    doctor,
    engine,
    placement_switch,
    runner_shared,
)
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_log_repo(
    tmp_path: Path, *, name: str = "repo", with_git: bool = False
) -> Path:
    repo = tmp_path / name
    for sub in (
        ".aw/config",
        ".aw/state",
        ".aw/records/meta",
        ".aw/records/plans/pending",
        ".aw/records/plans/executed",
        ".aw/records/specs/approved",
    ):
        (repo / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "metadata_schema": 2,
                "records_backend": "repository",
                "placements": {"records": "target-tracked"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    if with_git:
        _git(repo, "init", "-q", "-b", "main")
        _git(repo, "config", "user.name", "Test User")
        _git(repo, "config", "user.email", "test@example.invalid")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "init")
    return repo


def _init_git_repo_with_quickstarts(
    tmp_path: Path,
    *,
    name: str = "qs_repo",
    agent_bytes: bytes | None = None,
    user_bytes: bytes | None = None,
) -> Path:
    repo = tmp_path / name
    (repo / ".aw").mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    (repo / engine.AGENT_QUICKSTART_PATH).write_bytes(
        engine._AGENT_QUICKSTART_TEMPLATE.encode("utf-8")
        if agent_bytes is None
        else agent_bytes
    )
    (repo / engine.QUICKSTART_PATH).write_bytes(
        engine._QUICKSTART_TEMPLATE.encode("utf-8")
        if user_bytes is None
        else user_bytes
    )
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seed quickstarts")
    return repo


def test_artifact_meta_append_dry_run_preview_and_live_write(tmp_path: Path) -> None:
    """22puz-gub26: dry_run previews updated mirror without mutating disk; live append persists both."""
    repo = _init_log_repo(tmp_path, name="append_repo")
    plan_path = RecordBuilder(repo).plan(
        id6="ys1001",
        set="demo",
        order=1,
        title="Dry run and live append",
        status="draft",
    )
    log_path = repo / ".aw" / "records" / "meta" / "ys1001.jsonl"
    ctx = meta.legacy_context(repo)

    before_plan_text = plan_path.read_text(encoding="utf-8")
    before_log_text = log_path.read_text(encoding="utf-8")
    before_history = meta.history("ys1001", project_context=ctx)

    preview = meta.append(
        "ys1001",
        [
            {
                "op": "transition",
                "from": "draft",
                "to": "to-review",
                "message": "ready for review",
            }
        ],
        actor={"tool": "test"},
        project_context=ctx,
        dry_run=True,
    )
    assert preview["committed"] is False
    assert preview["dry_run"] is True
    assert preview["status"] == "to-review"
    assert isinstance(preview["text"], str)
    assert "status: to-review" in preview["text"]
    assert plan_path.read_text(encoding="utf-8") == before_plan_text
    assert log_path.read_text(encoding="utf-8") == before_log_text
    assert meta.read("ys1001", project_context=ctx).status == "draft"

    live = meta.append(
        "ys1001",
        [
            {
                "op": "transition",
                "from": "draft",
                "to": "to-review",
                "message": "ready for review",
            }
        ],
        actor={"tool": "test"},
        project_context=ctx,
        dry_run=False,
    )
    assert live["committed"] is True
    assert live["status"] == "to-review"
    assert "status: to-review" in plan_path.read_text(encoding="utf-8")
    assert log_path.read_text(encoding="utf-8") != before_log_text
    after_state = meta.read("ys1001", project_context=ctx)
    assert after_state.status == "to-review"
    after_history = meta.history("ys1001", project_context=ctx)
    assert len(after_history) == len(before_history) + 1
    assert after_history[-1]["op"] == "transition"
    assert after_history[-1]["to"] == "to-review"


def test_spec_impacts_for_queue_reads_log_backed_scope_paths_and_skips_bad_items(
    tmp_path: Path,
) -> None:
    """15yix-rat90: log-backed plans yield declared .spec.md impacts across relative/absolute paths."""
    repo = _init_log_repo(tmp_path, name="impacts_repo")
    builder = RecordBuilder(repo)

    spec_in_tree = ".aw/records/specs/approved/20260824-demo-01-sp1001-contract.spec.md"
    spec_alt_dir = "x/one.spec.md"

    plan_specs = builder.plan(
        id6="xo1001",
        set="demo",
        order=1,
        title="Touches two specs",
        status="approved",
        scope_paths=f"{spec_in_tree}, agent_workflows/cli.py, {spec_alt_dir}",
    )
    plan_code_only = builder.plan(
        id6="xo1002",
        set="demo",
        order=2,
        title="Touches code only",
        status="approved",
        scope_paths="agent_workflows/runner_shared.py",
    )
    plan_rel = builder.plan(
        id6="xo1003",
        set="demo",
        order=3,
        title="Relative queue path",
        status="approved",
        scope_paths=spec_alt_dir,
    )

    # Confirm post-cutover mirror does not carry Scope-Paths inline, so text-only reads miss it.
    assert "- Scope-Paths:" not in plan_specs.read_text(encoding="utf-8")
    assert (
        runner_shared.declared_spec_paths(plan_specs.read_text(encoding="utf-8")) == []
    )

    rel_path = plan_rel.relative_to(repo).as_posix()
    queue = [
        {"id6": "xo1001", "setid": "demo", "path": str(plan_specs)},
        {"id6": "xo1002", "setid": "demo", "path": str(plan_code_only)},
        {"id6": "xo1003", "setid": "demo", "path": rel_path},
        {"id6": "xo1004", "setid": "demo", "path": "does/not/exist.ipd.md"},
        {"id6": "xo1005", "setid": "demo"},
    ]

    got = runner_shared.spec_impacts_for_queue(repo, queue)
    assert got == [
        {
            "id6": "xo1001",
            "setid": "demo",
            "specs": [spec_in_tree, spec_alt_dir],
        },
        {
            "id6": "xo1003",
            "setid": "demo",
            "specs": [spec_alt_dir],
        },
    ]

    # Direct declared_spec_paths(..., state=...) contract matches the same State.
    ctx = meta.legacy_context(repo)
    st = meta.read("xo1001", project_context=ctx)
    assert runner_shared.declared_spec_paths("", state=st) == [
        spec_in_tree,
        spec_alt_dir,
    ]


def test_spec_impacts_for_queue_uninitialized_repo_does_not_create_index_db(
    tmp_path: Path,
) -> None:
    """15yix-rat90: uninitialized repos fall back to legacy text without creating .aw/state/index.db."""
    repo = tmp_path / "uninit_repo"
    repo.mkdir(parents=True)
    legacy_plan = repo / "20260824-demo-01-xo2001-legacy.ipd.md"
    legacy_plan.write_text(
        "# IPD: Legacy plan\n\n"
        "- Id: xo2001\n"
        "- Status: approved\n"
        "- Scope-Paths: x/one.spec.md, agent_workflows/cli.py\n",
        encoding="utf-8",
    )

    got = runner_shared.spec_impacts_for_queue(
        repo,
        [
            {"id6": "xo2001", "setid": "demo", "path": legacy_plan.name},
            {"id6": "xo2002", "setid": "demo", "path": "missing.ipd.md"},
            {"id6": "xo2003", "setid": "demo"},
        ],
    )
    assert got == [{"id6": "xo2001", "setid": "demo", "specs": ["x/one.spec.md"]}]
    assert not (repo / ".aw" / "state" / "index.db").exists()
    assert not (repo / ".aw").exists()


def test_doctor_maps_aw_prompts_pending_to_legacy_with_zero_dangling_refs(
    tmp_path: Path,
) -> None:
    """55vob-tos68: .aw/records/prompts/pending/ maps to .agents/prompts/pending/ on legacy installs."""
    assert (
        doctor._map_aw_to_legacy(".aw/records/prompts/pending/")
        == ".agents/prompts/pending/"
    )

    repo = tmp_path / "legacy_repo"
    (repo / ".agents" / "prompts" / "pending").mkdir(parents=True)
    doc = repo / ".agents" / "prompts" / "README.md"
    content = (
        "# Prompts\n\n" "Pending prompts live in `.aw/records/prompts/pending/`.\n"
    )
    doc.write_text(content, encoding="utf-8")

    findings = doctor._extract_dangling_references(
        repo,
        doc,
        content,
        layout="legacy",
    )
    dangling = [f for f in findings if f.code == "doctor.dangling-doc-reference"]
    assert dangling == []


def test_retire_footprint_target_removes_unedited_tracked_quickstarts(
    tmp_path: Path,
) -> None:
    """39nig-buv76: unmodified tracked quickstarts are removed from disk and git index."""
    repo = _init_git_repo_with_quickstarts(tmp_path, name="retire_unedited")
    changed: list[str] = []

    actions = placement_switch.retire_footprint(
        repo,
        side="target",
        use_git=True,
        changed_out=changed,
    )

    assert not (repo / engine.AGENT_QUICKSTART_PATH).exists()
    assert not (repo / engine.QUICKSTART_PATH).exists()
    assert _git(repo, "ls-files", ".aw") == ""
    assert engine.AGENT_QUICKSTART_PATH in changed
    assert engine.QUICKSTART_PATH in changed
    assert f"removed {engine.AGENT_QUICKSTART_PATH}" in actions
    assert f"removed {engine.QUICKSTART_PATH}" in actions


def test_retire_footprint_target_preserves_edited_and_explicitly_preserved_quickstarts(
    tmp_path: Path,
) -> None:
    """39nig-buv76: user-edited quickstarts are preserved with PRESERVED action; preserve_set is honored."""
    edited_bytes = b"# Custom user quickstart\nDo not delete.\n"
    repo_edited = _init_git_repo_with_quickstarts(
        tmp_path,
        name="retire_edited",
        user_bytes=edited_bytes,
    )
    changed_edited: list[str] = []

    actions_edited = placement_switch.retire_footprint(
        repo_edited,
        side="target",
        use_git=True,
        changed_out=changed_edited,
    )

    assert not (repo_edited / engine.AGENT_QUICKSTART_PATH).exists()
    assert (repo_edited / engine.QUICKSTART_PATH).read_bytes() == edited_bytes
    assert _git(repo_edited, "ls-files", ".aw") == engine.QUICKSTART_PATH
    assert engine.AGENT_QUICKSTART_PATH in changed_edited
    assert engine.QUICKSTART_PATH not in changed_edited
    assert f"removed {engine.AGENT_QUICKSTART_PATH}" in actions_edited
    assert (
        f"PRESERVED {engine.QUICKSTART_PATH} (you edited it; left in place)"
        in actions_edited
    )

    repo_preserve = _init_git_repo_with_quickstarts(tmp_path, name="retire_preserve")
    changed_preserve: list[str] = []

    actions_preserve = placement_switch.retire_footprint(
        repo_preserve,
        side="target",
        use_git=True,
        preserve=(engine.AGENT_QUICKSTART_PATH,),
        changed_out=changed_preserve,
    )

    assert (repo_preserve / engine.AGENT_QUICKSTART_PATH).is_file()
    assert not (repo_preserve / engine.QUICKSTART_PATH).exists()
    assert _git(repo_preserve, "ls-files", ".aw") == engine.AGENT_QUICKSTART_PATH
    assert engine.AGENT_QUICKSTART_PATH not in changed_preserve
    assert engine.QUICKSTART_PATH in changed_preserve
    assert f"removed {engine.AGENT_QUICKSTART_PATH}" not in actions_preserve
    assert f"removed {engine.QUICKSTART_PATH}" in actions_preserve
