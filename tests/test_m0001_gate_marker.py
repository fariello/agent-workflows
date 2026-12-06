"""Outcome tests for m0001 step-4a terminal-commit marker, hook acceptance, and step-5 cleanup.

IPD 19bix-maw70 (E-01..E-04 / V-01..V-04). Spec 45xew-rij49 Sections 5.2 steps 4a and 5.
"""

from __future__ import annotations

import json
import stat
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import pytest

from agent_workflows import artifact_meta
from tools.migrations import layout_migration
from agent_workflows.hooks import (
    executed_transition_gate,
    status_untooled_gate,
)
from agent_workflows.migrations import chain
from tools.migrations import m0001_metadata_v2
from tests import support
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=check,
        capture_output=True,
        text=True,
    )


def _init_git_repo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    name: str = "repo",
    metadata_schema: int | None = None,
) -> Path:
    aw_home = tmp_path / f"aw_home_{name}"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = support.clone_template_git_repo(tmp_path / name, with_commit=False)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    proj_cfg: dict[str, object] = {
        "schema_version": 2,
        "cutovers": {"release_gate_at_rest": "2026-10-01"},
    }
    if metadata_schema is not None:
        proj_cfg["metadata_schema"] = metadata_schema
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(proj_cfg) + "\n",
        encoding="utf-8",
    )
    (repo / ".aw" / ".gitignore").write_text(
        "/state/\n/config/local.json\nrecords/runs/\n",
        encoding="utf-8",
    )
    return repo


def _stage_plan_executed_transition(
    repo: Path, *, legacy: bool = False
) -> Tuple[Path, Path]:
    """Commit a pending plan, then stage its raw move into executed/."""
    pending_dir = repo / ".aw" / "records" / "plans" / "pending"
    executed_dir = repo / ".aw" / "records" / "plans" / "executed"
    pending_dir.mkdir(parents=True, exist_ok=True)
    executed_dir.mkdir(parents=True, exist_ok=True)

    if legacy:
        pending_plan = pending_dir / "20261101-demo-01-pl0001-sample.ipd.md"
        pending_plan.write_text(
            "# IPD: Sample\n\n- Id: pl0001\n- Status: approved\n- Set: demo\n- Order: 1\n",
            encoding="utf-8",
        )
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "seed pending plan")

        executed_plan = executed_dir / pending_plan.name
        _git(
            repo,
            "mv",
            pending_plan.relative_to(repo).as_posix(),
            executed_plan.relative_to(repo).as_posix(),
        )
        executed_plan.write_text(
            "# IPD: Sample\n\n- Id: pl0001\n- Status: executed\n- Set: demo\n- Order: 1\n",
            encoding="utf-8",
        )
        _git(repo, "add", executed_plan.relative_to(repo).as_posix())
    else:
        chain.write_metadata_schema(repo, 2)
        pending_plan = Path(
            RecordBuilder(repo).plan(
                id6="pl0001",
                title="Sample",
                when="2026-11-01",
                set="demo",
                order=1,
                slug="sample",
                status="approved",
                approval="2026-11-01, human: approved",
                readiness="go-pending-approval",
            )
        )
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "seed pending plan")

        executed_plan = executed_dir / pending_plan.name
        _git(
            repo,
            "mv",
            pending_plan.relative_to(repo).as_posix(),
            executed_plan.relative_to(repo).as_posix(),
        )
        executed_plan.write_text(
            executed_plan.read_text(encoding="utf-8").replace(
                "status: approved", "status: executed", 1
            ),
            encoding="utf-8",
        )
        _git(repo, "add", executed_plan.relative_to(repo).as_posix())
    journal_dir = repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
    return executed_plan, journal_dir


def _stage_release_blocking_backlog_close(
    repo: Path, *, legacy: bool = False
) -> Tuple[Path, Path]:
    """Commit an open release-blocking backlog item, then stage its raw close to done/."""
    releases_dir = repo / ".aw" / "records" / "releases"
    open_dir = repo / ".aw" / "records" / "backlog" / "open"
    done_dir = repo / ".aw" / "records" / "backlog" / "done"
    releases_dir.mkdir(parents=True, exist_ok=True)
    open_dir.mkdir(parents=True, exist_ok=True)
    done_dir.mkdir(parents=True, exist_ok=True)

    if legacy:
        (releases_dir / "20260901-rel001-01-rel001-v1.release.md").write_text(
            "# Release: 1.0.0\n\n- Id: rel001\n- Status: planned\n- Version: 1.0.0\n",
            encoding="utf-8",
        )
        open_item = open_dir / "20261101-bk0001-01-bk0001-gate-item.backlog.md"
        open_item.write_text(
            "- Id: bk0001\n"
            "- Status: open\n"
            "- Blocks-Release: next\n"
            "- Set: bk0001\n"
            "- Priority: high\n"
            "- Work-Kind: feature\n"
            "- Summary: Release blocking item\n",
            encoding="utf-8",
        )
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "seed release and open backlog item")

        done_item = done_dir / open_item.name
        _git(
            repo,
            "mv",
            open_item.relative_to(repo).as_posix(),
            done_item.relative_to(repo).as_posix(),
        )
        done_item.write_text(
            "- Id: bk0001\n"
            "- Status: done\n"
            "- Blocks-Release: next\n"
            "- Set: bk0001\n"
            "- Priority: high\n"
            "- Work-Kind: feature\n"
            "- Summary: Release blocking item\n",
            encoding="utf-8",
        )
        _git(repo, "add", done_item.relative_to(repo).as_posix())
    else:
        chain.write_metadata_schema(repo, 2)
        rb = RecordBuilder(repo)
        rb.release(
            id6="rel001",
            version="1.0.0",
            status="planned",
            when="2026-09-01",
            slug="v1",
        )
        open_item = Path(
            rb.backlog(
                id6="bk0001",
                status="open",
                set="bk0001",
                priority="high",
                work_kind="feature",
                summary="Release blocking item",
                blocks_release="next",
                when="2026-11-01",
                slug="gate-item",
            )
        )
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "seed release and open backlog item")

        done_item = done_dir / open_item.name
        _git(
            repo,
            "mv",
            open_item.relative_to(repo).as_posix(),
            done_item.relative_to(repo).as_posix(),
        )
        done_rel = done_item.relative_to(repo / ".aw" / "records").as_posix()
        ctx = artifact_meta.legacy_context(repo)
        artifact_meta.append(
            "bk0001",
            [{"op": "transition", "from": "open", "to": "done", "path": done_rel}],
            project_context=ctx,
            actor={"tool": "test"},
        )
        _git(
            repo,
            "add",
            done_item.relative_to(repo).as_posix(),
            ".aw/records/meta/bk0001.jsonl",
        )
    journal_dir = repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
    return done_item, journal_dir


# --------------------------------------------------------------------------------------
# Executed transition gate marker acceptance
# --------------------------------------------------------------------------------------


# --------------------------------------------------------------------------------------
# Backlog blocking-close gate marker acceptance
# --------------------------------------------------------------------------------------


# --------------------------------------------------------------------------------------
# Step 5 cleanup and rollback
# --------------------------------------------------------------------------------------


class TestStep5Cleanup:
    """Behavior of ``m0001_metadata_v2._step_5_cleanup`` and ``rollback``."""

    def _seed_cleanup_targets(self, repo: Path) -> dict[Path, bytes]:
        rec = repo / ".aw" / "records"
        targets = {
            rec / "plans" / "STATUS.md": b"# STATUS\n\nGenerated status.\n",
            rec / "plans" / "INDEX.json": b'{"plans": []}\n',
            rec / "plans" / "INDEX.md": b"# Plans Index\n",
            rec / "research" / "INDEX.json": b'{"research": []}\n',
            rec / "research" / "INDEX.md": b"# Research Index\n",
            rec / "prompts" / "INDEX.json": b'{"prompts": []}\n',
            rec / "prompts" / "INDEX.md": b"# Prompts Index\n",
            repo / ".aw" / ".gitignore": (
                b"/state/\n"
                b"/config/local.json\n"
                b"records/runs/\n"
                b"records/plans/INDEX.json\n"
                b"records/plans/INDEX.md\n"
                b"records/research/INDEX.json\n"
                b"records/research/INDEX.md\n"
                b"records/prompts/INDEX.json\n"
                b"records/prompts/INDEX.md\n"
                b"/worktrees/\n"
            ),
        }
        for path, raw in targets.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        return targets

    def test_step_5_idempotent_on_missing_files(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _init_git_repo(tmp_path, monkeypatch, name="step5_idempotent")
        orig_gi = (repo / ".aw" / ".gitignore").read_bytes()

        res1 = m0001_metadata_v2._step_5_cleanup(repo, apply=True)
        assert res1["deleted_files"] == []
        assert res1["gitignore_lines_removed"] == []
        assert (repo / ".aw" / ".gitignore").read_bytes() == orig_gi

        # Second call after already-clean state is a clean no-op.
        self._seed_cleanup_targets(repo)
        m0001_metadata_v2._step_5_cleanup(repo, apply=True)
        res2 = m0001_metadata_v2._step_5_cleanup(repo, apply=True)
        assert res2["deleted_files"] == []
        assert res2["gitignore_lines_removed"] == []

    def test_step_5_rollback_restores_files(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _init_git_repo(tmp_path, monkeypatch, name="step5_rollback")
        targets = self._seed_cleanup_targets(repo)
        # Seed one tracked plan so full run(apply=True) also has a record to migrate.
        plan = (
            repo
            / ".aw"
            / "records"
            / "plans"
            / "pending"
            / "20261101-demo-01-pl0002-plan.ipd.md"
        )
        plan.parent.mkdir(parents=True, exist_ok=True)
        plan.write_text(
            "# IPD: Plan\n\n- Id: pl0002\n- Status: approved\n- Set: demo\n- Order: 1\n- Short-Description: Rollback fixture plan\n",
            encoding="utf-8",
        )
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "seed step5 rollback fixture")

        dry = m0001_metadata_v2.run(repo, apply=False)
        assert len(dry["cleanup"]["deleted_files"]) == 7

        applied = m0001_metadata_v2.run(repo, apply=True, commit=False)
        assert applied["status"] == "applied"
        for path in targets:
            if path.name != ".gitignore":
                assert not path.exists()
        assert (repo / ".aw" / ".gitignore").read_text(encoding="utf-8") == (
            "/state/\n/config/local.json\nrecords/runs/\n/worktrees/\n"
        )
        assert applied["terminal_commit_marker"] is not None

        rb = m0001_metadata_v2.rollback(repo)
        assert rb["status"] == "rolled_back"
        for path, raw in targets.items():
            assert path.read_bytes() == raw
        journal_dir = repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
        assert not (journal_dir / "terminal_commit_marker.json").exists()
        assert _git(repo, "status", "--porcelain").stdout.strip() == ""


# --------------------------------------------------------------------------------------
# Status-untooled gate marker acceptance
# --------------------------------------------------------------------------------------


def _stage_plan_untooled_status_change(repo: Path) -> Tuple[Path, Path]:
    """Commit a draft plan, then stage a hand-edited status flip with no log transition."""
    chain.write_metadata_schema(repo, 2)
    plan_path = Path(
        RecordBuilder(repo).plan(
            id6="pl0004",
            title="Untooled",
            when="2026-11-01",
            set="demo",
            order=1,
            slug="untooled",
            status="draft",
        )
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seed draft plan")

    plan_path.write_text(
        plan_path.read_text(encoding="utf-8").replace(
            "status: draft", "status: approved", 1
        ),
        encoding="utf-8",
    )
    _git(repo, "add", plan_path.relative_to(repo).as_posix())
    journal_dir = repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
    return plan_path, journal_dir


class TestStatusUntooledGateMarker:
    """Marker validation behavior for ``status_untooled_gate.check``."""

    def test_accepted_with_matching_marker(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _init_git_repo(tmp_path, monkeypatch, name="su_match")
        plan_path, journal_dir = _stage_plan_untooled_status_change(repo)

        marker_path = m0001_metadata_v2._step_4a_write_marker(repo, journal_dir)
        assert marker_path.is_file()
        marker_data = json.loads(marker_path.read_text(encoding="utf-8"))
        assert marker_data["migration_id"] == "m0001"
        assert marker_data["tree_id"] == _git(repo, "write-tree").stdout.strip()

        rc, msgs = status_untooled_gate.check(repo)
        assert rc == 0
        assert msgs == []

        # Also verify checkout_control_root fallback from a detached linked worktree
        # (matching commit_lock.commit_isolated's detached .aw-isocommit-* worktree).
        wt = tmp_path / "su_linked_wt"
        head_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
        _git(repo, "worktree", "add", "--detach", str(wt), head_sha)
        try:
            wt_plan = wt / plan_path.relative_to(repo)
            wt_plan.write_text(plan_path.read_text(encoding="utf-8"), encoding="utf-8")
            _git(wt, "add", wt_plan.relative_to(wt).as_posix())
            assert _git(wt, "write-tree").stdout.strip() == marker_data["tree_id"]
            wt_rc, wt_msgs = status_untooled_gate.check(wt)
            assert wt_rc == 0
            assert wt_msgs == []
        finally:
            _git(repo, "worktree", "remove", "--force", str(wt), check=False)

        # Also verify journal.json fallback when standalone marker file is absent.
        marker_path.unlink()
        rc_j, msgs_j = status_untooled_gate.check(repo)
        assert rc_j == 0
        assert msgs_j == []


# --------------------------------------------------------------------------------------
# Marker error handling
# --------------------------------------------------------------------------------------


class TestMarkerErrorHandling:
    """Fail-closed behavior on corrupt markers, wrong migration ids, and unmerged indexes."""

    def test_unmerged_index_falls_back_to_refusal(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _init_git_repo(
            tmp_path, monkeypatch, name="err_unmerged", metadata_schema=2
        )
        journal_dir = repo / ".aw" / "state" / "durable" / "migrations" / "m0001"

        # Build a real merge conflict so git write-tree exits non-zero.
        conflict_file = repo / "conflict.txt"
        conflict_file.write_text("base\n", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "base conflict file")

        _git(repo, "checkout", "-q", "-b", "side_branch")
        conflict_file.write_text("side\n", encoding="utf-8")
        _git(repo, "add", "conflict.txt")
        _git(repo, "commit", "-q", "-m", "side edit")

        _git(repo, "checkout", "-q", "-")
        conflict_file.write_text("main\n", encoding="utf-8")
        _git(repo, "add", "conflict.txt")
        _git(repo, "commit", "-q", "-m", "main edit")

        merge_proc = _git(repo, "merge", "side_branch", check=False)
        assert merge_proc.returncode != 0

        # _step_4a_write_marker refuses an unmerged index via PreflightGateError.
        with pytest.raises(layout_migration.PreflightGateError, match="write-tree"):
            m0001_metadata_v2._step_4a_write_marker(repo, journal_dir)

        # Stage a raw executed plan transition alongside the unmerged index and a marker;
        # the hook fails closed without crashing when git write-tree fails.
        raw_plan = Path(
            RecordBuilder(repo).plan(
                id6="pl0003",
                title="Unmerged",
                when="2026-11-02",
                set="demo",
                order=1,
                slug="unmerged",
                status="executed",
                disposition="executed",
            )
        )
        _git(
            repo,
            "add",
            raw_plan.relative_to(repo).as_posix(),
            ".aw/records/meta/pl0003.jsonl",
        )
        journal_dir.mkdir(parents=True, exist_ok=True)
        (journal_dir / "terminal_commit_marker.json").write_text(
            json.dumps({"migration_id": "m0001", "tree_id": "0" * 40}),
            encoding="utf-8",
        )

        rc, msgs = executed_transition_gate.check(repo)
        assert rc == 1
        assert msgs


# --------------------------------------------------------------------------------------
# Consolidated --include-paths & hook tests (from test_m0001_extra_paths)
# --------------------------------------------------------------------------------------

_EXTRA_GITIGNORE = (
    "/state/\n"
    "/config/local.json\n"
    "records/history.jsonl\n"
    "records/plans/INDEX.json\n"
    "records/runs/\n"
)
_CODE_REL = "src/feature.py"
_TEST_REL = "tests/test_feature.py"
_DOC_REL = "docs/guide.md"


def _install_extra_paths_hooks(repo: Path) -> None:
    hook = repo / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(parents=True, exist_ok=True)
    pkg_root = Path(__file__).resolve().parent.parent
    hook.write_text(
        "#!/usr/bin/env sh\n"
        "set -eu\n"
        f'export PYTHONPATH="{pkg_root}${{PYTHONPATH:+:$PYTHONPATH}}"\n'
        f'"{sys.executable}" -c "'
        "import sys; from agent_workflows import cli; "
        "rc = cli.main(['ipd-executed-gate']); "
        "sys.exit(rc) if rc else sys.exit(cli.main(['backlog-blocking-close-gate']))"
        '"\n',
        encoding="utf-8",
    )
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _extra_paths_legacy_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> Path:
    aw_home = tmp_path / f"aw_home_{name}"
    aw_home.mkdir(parents=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("HOME", str(aw_home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(aw_home / "xdg"))

    repo = support.clone_template_git_repo(tmp_path / name, with_commit=False)
    rec = repo / ".aw" / "records"
    (rec / "plans" / "executed").mkdir(parents=True)
    (rec / "backlog" / "done").mkdir(parents=True)
    (repo / ".aw" / ".gitignore").write_text(_EXTRA_GITIGNORE, encoding="utf-8")
    (repo / ".aw" / "config").mkdir(parents=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"schema_version": 2, "preset": "private-target"}, indent=2) + "\n",
        encoding="utf-8",
    )
    (rec / "plans" / "executed" / "20261101-0900-01-legacy-exec.ipd.md").write_text(
        "# IPD: Legacy Executed\n\n"
        "- Id: pl9001\n"
        "- Status: executed\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Short-Description: Executed legacy plan\n\n"
        "## Workflow history\n\n"
        "- 2026-11-01 executed (tester): done\n",
        encoding="utf-8",
    )
    (
        rec / "backlog" / "done" / "20261101-demo-01-bk9001-blocking.backlog.md"
    ).write_text(
        "- Id: bk9001\n"
        "- Status: done\n"
        "- Set: demo\n"
        "- Blocks-Release: next\n"
        "- Summary: Release-blocking item\n"
        "- Short-Description: Blocking done item\n",
        encoding="utf-8",
    )
    (repo / "src").mkdir()
    (repo / "src" / "feature.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "docs").mkdir()
    (repo / "docs" / "guide.md").write_text("# Guide\n\nOld text.\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "seed legacy repository")
    _install_extra_paths_hooks(repo)
    return repo


def _make_uncommitted_cutover_changes(repo: Path) -> Dict[str, bytes]:
    (repo / "src" / "feature.py").write_text("VALUE = 2\n", encoding="utf-8")
    (repo / "docs" / "guide.md").write_text("# Guide\n\nNew text.\n", encoding="utf-8")
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_feature.py").write_text(
        "def test_value():\n    assert True\n", encoding="utf-8"
    )
    return {rel: (repo / rel).read_bytes() for rel in (_CODE_REL, _TEST_REL, _DOC_REL)}


def _run_extra_cli(repo: Path, argv: List[str]) -> tuple[int, str]:
    res = support.run_cli_inproc(argv, cwd=repo, no_color=True)
    return res.returncode, res.stdout + res.stderr


def _journal_dir(repo: Path) -> Path:
    return repo / ".aw" / "state" / "durable" / "migrations" / "m0001"


def test_apply_with_include_paths_makes_one_commit_that_passes_every_installed_hook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _extra_paths_legacy_repo(tmp_path, monkeypatch, "one_commit")
    expected = _make_uncommitted_cutover_changes(repo)
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()

    rc, out = _run_extra_cli(
        repo,
        [
            "migrate",
            "metadata",
            "--apply",
            "--no-describe",
            "--include-paths",
            _CODE_REL,
            _TEST_REL,
            _DOC_REL,
        ],
    )
    assert rc == 0, out

    commits = _git(repo, "rev-list", f"{head_before}..HEAD").stdout.strip().splitlines()
    assert len(commits) == 1
    changed = set(_git(repo, "show", "--name-only", "--format=", "HEAD").stdout.split())
    assert {_CODE_REL, _TEST_REL, _DOC_REL} <= changed
    assert ".aw/records/meta/pl9001.jsonl" in changed
    assert ".aw/records/meta/bk9001.jsonl" in changed
    assert ".aw/config/project.json" in changed
    assert any(p.startswith(".aw/records/plans/executed/") for p in changed)

    for rel, data in expected.items():
        blob = subprocess.run(
            ["git", "-C", str(repo), "show", f"HEAD:{rel}"],
            capture_output=True,
            check=True,
        ).stdout
        assert blob == data
    assert chain.read_metadata_schema(repo) == 2
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""
    assert not (_journal_dir(repo) / "terminal_commit_marker.json").exists()
    jdata = json.loads((_journal_dir(repo) / "journal.json").read_text("utf-8"))
    assert jdata["include_paths"] == sorted([_CODE_REL, _DOC_REL, _TEST_REL])


def test_extra_path_staged_after_the_marker_is_refused_by_the_installed_hooks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _extra_paths_legacy_repo(tmp_path, monkeypatch, "late_path")
    _make_uncommitted_cutover_changes(repo)
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()

    report = m0001_metadata_v2.run(
        repo, apply=True, commit=False, include_paths=[_CODE_REL, _TEST_REL]
    )
    assert report["status"] == "applied"
    assert report["include_paths"] == [_CODE_REL, _TEST_REL]
    staged = set(_git(repo, "diff", "--cached", "--name-only").stdout.split())
    assert {_CODE_REL, _TEST_REL} <= staged
    assert _DOC_REL not in staged
    marker = json.loads(
        (_journal_dir(repo) / "terminal_commit_marker.json").read_text("utf-8")
    )
    assert marker["tree_id"] == _git(repo, "write-tree").stdout.strip()

    _git(repo, "add", "--", _DOC_REL)
    late = _git(repo, "commit", "-m", "cutover with a late path", check=False)
    assert late.returncode != 0
    assert "terminal commit marker tree_id mismatch" in late.stderr
    assert "raw plan->executed transition" in late.stderr
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_before

    _git(repo, "restore", "--staged", "--", _DOC_REL)
    ok = _git(repo, "commit", "-m", "cutover", check=False)
    assert ok.returncode == 0, ok.stderr
    changed = set(_git(repo, "show", "--name-only", "--format=", "HEAD").stdout.split())
    assert {_CODE_REL, _TEST_REL} <= changed
    assert _DOC_REL not in changed


def test_include_paths_are_inert_without_apply_and_bad_paths_refuse_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _extra_paths_legacy_repo(tmp_path, monkeypatch, "inert")
    _make_uncommitted_cutover_changes(repo)
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()

    rc, out = _run_extra_cli(
        repo,
        [
            "migrate",
            "metadata",
            "--dry-run",
            "--no-describe",
            "--include-paths",
            _CODE_REL,
        ],
    )
    assert rc == 0, out
    assert _git(repo, "diff", "--cached", "--name-only").stdout.strip() == ""
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_before
    assert chain.read_metadata_schema(repo) is None
    assert not (repo / ".aw" / "records" / "meta").exists()
    assert not (_journal_dir(repo) / "terminal_commit_marker.json").exists()

    journal_path = _journal_dir(repo) / "journal.json"
    journal_before = journal_path.read_bytes() if journal_path.exists() else None

    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta" / "seed.jsonl").write_text(
        '{"seq": 0}\n', encoding="utf-8"
    )
    (repo / "build").mkdir()
    (repo / "build" / "out.txt").write_text("x\n", encoding="utf-8")
    (repo / ".gitignore").write_text("ignored.log\n", encoding="utf-8")
    (repo / "ignored.log").write_text("x\n", encoding="utf-8")
    bad = [
        ".aw/records/meta/seed.jsonl",
        "build",
        "ignored.log",
        "missing.py",
        str(tmp_path / "outside.txt"),
    ]
    with pytest.raises(layout_migration.PreflightGateError) as exc_info:
        m0001_metadata_v2.run(repo, apply=True, include_paths=bad)
    msg = str(exc_info.value)
    assert "inside the records meta/ directory" in msg
    assert "build: a directory" in msg
    assert "ignored.log: ignored by git" in msg
    assert "missing.py: neither tracked nor present on disk" in msg
    assert "outside the repository" in msg
    assert _git(repo, "diff", "--cached", "--name-only").stdout.strip() == ""
    assert chain.read_metadata_schema(repo) is None
    journal_after = journal_path.read_bytes() if journal_path.exists() else None
    assert journal_after == journal_before
    assert not (_journal_dir(repo) / "terminal_commit_marker.json").exists()
