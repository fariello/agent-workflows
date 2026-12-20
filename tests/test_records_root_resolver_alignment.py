"""Core behavioral tests aligning artifact_meta records-root resolution with project_records_dir.

Validates Set fixresolverbar: IPD 76xes-jum50 (Order 01), IPD 59zes-cix36 (Order 02),
and IPD 20sah-nas68 (Order 03; backlog 34raq-qis62).
"""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta,
    attention,
    check_engine,
    cli,
    ipd_lint,
    meta_cli,
    partition,
    plans,
    project_context,
    review_split,
    runner_shared,
    selectors,
    status_set,
    suite_cache,
)
from tests.record_builder import RecordBuilder


def _init_git_repo(repo: Path) -> Path:
    """Create a git repository with an initial commit."""
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "init", "-q", "-b", "main"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    (repo / "README.md").write_text("# Bare Repo\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "README.md"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-qm", "initial commit"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    return repo


def _isolate_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path, Path]:
    """Isolate HOME, AW_HOME, and XDG_CONFIG_HOME under tmp_path."""
    home = tmp_path / "isolated_user_dir"
    aw_home = tmp_path / "isolated_aw_dir"
    xdg_cfg = tmp_path / "isolated_xdg_dir"
    home.mkdir(exist_ok=True)
    aw_home.mkdir(exist_ok=True)
    xdg_cfg.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg_cfg))
    monkeypatch.setenv("AW_NO_REEXEC", "1")
    monkeypatch.delenv("AW_CONFIG_DIR", raising=False)
    return home, aw_home, xdg_cfg


def _aw_find_paths(repo: Path) -> list[str]:
    """Run ``aw find all --paths --dir <repo>`` in-process and return sorted lines."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli.main(["find", "all", "--paths", "--dir", str(repo)])
    assert rc == 0, f"aw find all --paths failed with rc={rc}"
    return sorted(line.strip() for line in buf.getvalue().splitlines() if line.strip())


def _write_conflicting_aw_home_meta(
    aw_home_records: Path,
    *,
    conflicting_id6: str,
    extra_id6: str,
) -> Path:
    """Populate AW_HOME records/meta with a conflicting log and an AW_HOME-only log."""
    meta_dir = aw_home_records / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    conflict_log = meta_dir / f"{conflicting_id6}.jsonl"
    conflict_ev = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-08T00:00:00Z",
        "actor": {"tool": "test-fixture"},
        "op": "create",
        "path": f"plans/pending/20261208-awhome-01-{conflicting_id6}-conflict.ipd.md",
        "fields": {
            "id": conflicting_id6,
            "type": "ipd",
            "status": "approved",
            "title": "Conflicting AW_HOME Plan",
            "set": "awhome",
            "order": 1,
            "plan_role": "child",
        },
    }
    conflict_log.write_text(
        artifact_meta.encode_event(conflict_ev),
        encoding="utf-8",
    )
    extra_log = meta_dir / f"{extra_id6}.jsonl"
    extra_ev = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": "2026-12-08T00:00:00Z",
        "actor": {"tool": "test-fixture"},
        "op": "create",
        "path": f"plans/pending/20261208-awhome-02-{extra_id6}-extra.ipd.md",
        "fields": {
            "id": extra_id6,
            "type": "ipd",
            "status": "draft",
            "title": "AW_HOME Only Plan",
            "set": "awhome",
            "order": 2,
            "plan_role": "child",
        },
    }
    extra_log.write_text(
        artifact_meta.encode_event(extra_ev),
        encoding="utf-8",
    )
    return conflict_log


@pytest.mark.parametrize("aw_home_state", ["absent", "empty", "conflicting_meta"])
def test_bare_repo_artifact_meta_alignment_across_aw_home_states(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    aw_home_state: str,
) -> None:
    """Bare repos read and write <repo>/.aw/records across absent, empty, and conflicting AW_HOME."""
    _home, aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)
    repo = _init_git_repo(tmp_path / "bare_repo")

    plan_id = "11bab-cac11"
    plan_path = RecordBuilder(repo).plan(
        id6=plan_id,
        set="barealign",
        order=1,
        when="2026-12-08",
        slug="in-tree-plan",
        plan_role="child",
        status="draft",
        title="In-Tree Bare Plan",
        body="## Summary\nIn-tree plan body.\n",
    )
    review_path = RecordBuilder(repo).review(
        plan_id,
        when="2026-12-08",
        set="barealign",
        order=1,
        slug="in-tree-plan",
        verdict="APPROVE",
    )
    subprocess.run(
        ["git", "add", ".aw/records"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-qm", "commit in-tree records"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    assert not (repo / ".aw" / "config").exists()

    resolved_ctx = project_context.resolve_project_context(target_repo=str(repo))
    aw_home_records = Path(resolved_ctx.logical_roots["records"])
    assert resolved_ctx.records_backend == "home"
    assert resolved_ctx.provenance["records_backend"]["source"] == "builtin_defaults"
    assert aw_home_records.resolve().is_relative_to(aw_home.resolve())

    conflict_log_before: str | None = None
    conflict_log_path: Path | None = None
    if aw_home_state == "absent":
        assert not aw_home_records.exists()
    elif aw_home_state == "empty":
        aw_home_records.mkdir(parents=True, exist_ok=True)
    elif aw_home_state == "conflicting_meta":
        conflict_log_path = _write_conflicting_aw_home_meta(
            aw_home_records,
            conflicting_id6=plan_id,
            extra_id6="99zaz-zaz99",
        )
        conflict_log_before = conflict_log_path.read_text(encoding="utf-8")

    leg_ctx = artifact_meta.legacy_context(repo)
    assert (
        Path(leg_ctx.logical_roots["records"]).resolve()
        == (repo / ".aw" / "records").resolve()
    )
    assert (
        Path(leg_ctx.logical_roots["state"]).resolve()
        == (repo / ".aw" / "state").resolve()
    )

    expected_find_paths = _aw_find_paths(repo)
    plan_rel = plan_path.resolve().relative_to(repo.resolve()).as_posix()
    review_rel = Path(review_path).resolve().relative_to(repo.resolve()).as_posix()
    assert expected_find_paths == sorted([plan_rel, review_rel])

    nested = repo / "src" / "pkg" / "deep"
    nested.mkdir(parents=True)

    def _assert_reads_match_in_tree(ctx_arg: Any) -> None:
        st = artifact_meta.read(plan_id, project_context=ctx_arg)
        assert st.id6 == plan_id
        assert st.title == "In-Tree Bare Plan"
        assert st.status == "draft"

        rows = artifact_meta.query(project_context=ctx_arg)
        assert [r.id6 for r in rows] == [plan_id]
        query_paths = sorted(
            [
                (repo / ".aw" / "records" / r.path)
                .resolve()
                .relative_to(repo.resolve())
                .as_posix()
                for r in rows
                if r.path
            ]
            + [
                (repo / ".aw" / "records" / rp)
                .resolve()
                .relative_to(repo.resolve())
                .as_posix()
                for rp in artifact_meta.query_review_file_paths(project_context=ctx_arg)
            ]
        )
        assert query_paths == expected_find_paths

        hist = artifact_meta.history(plan_id, project_context=ctx_arg)
        assert any(ev.get("op") == "create" for ev in hist)
        assert any(ev.get("op") == "review" for ev in hist)

        expected_rec_rel = (
            plan_path.resolve()
            .relative_to((repo / ".aw" / "records").resolve())
            .as_posix()
        )
        assert (
            artifact_meta.resolve(plan_id, project_context=ctx_arg) == expected_rec_rel
        )

        rev_rows = artifact_meta.review_rows(plan_id, project_context=ctx_arg)
        assert len(rev_rows) == 1
        expected_review_rel = (
            Path(review_path)
            .resolve()
            .relative_to((repo / ".aw" / "records").resolve())
            .as_posix()
        )
        assert rev_rows[0]["path"] == expected_review_rel
        assert rev_rows[0]["parse_ok"] is True
        assert rev_rows[0]["round_count"] == 1

        head_res = artifact_meta.read_at(plan_id, "HEAD", project_context=ctx_arg)
        assert head_res.kind == "ok", f"unexpected read_at result: {head_res}"
        assert head_res.state is not None
        assert head_res.state.title == "In-Tree Bare Plan"
        assert head_res.state.status == "draft"

    # 1. project_context=None from repo root
    monkeypatch.chdir(repo)
    _assert_reads_match_in_tree(None)

    # 2. project_context=None from nested subdirectory
    monkeypatch.chdir(nested)
    _assert_reads_match_in_tree(None)

    # 3. project_context=resolve_project_context(target_repo=str(repo))
    _assert_reads_match_in_tree(resolved_ctx)

    # 4. Writes via append and create (both project_context=None from nested and full ctx)
    artifact_meta.append(
        plan_id,
        [{"op": "note", "message": "note via omitted context"}],
        project_context=None,
    )
    artifact_meta.append(
        plan_id,
        [{"op": "note", "message": "note via full context"}],
        project_context=resolved_ctx,
    )
    leg_hist = artifact_meta.history(plan_id, project_context=leg_ctx)
    note_msgs = [ev.get("message") for ev in leg_hist if ev.get("op") == "note"]
    assert "note via omitted context" in note_msgs
    assert "note via full context" in note_msgs

    created_none_id = "22cac-dad22"
    created_ctx_id = "33dad-faf33"
    artifact_meta.create(
        created_none_id,
        "backlog",
        {"status": "open", "title": "Created via omitted ctx"},
        "## Summary\nCreated with project_context=None.\n",
        destination=(
            f"backlog/open/20261208-{created_none_id}-01-{created_none_id}-via-none.backlog.md"
        ),
        project_context=None,
    )
    artifact_meta.create(
        created_ctx_id,
        "backlog",
        {"status": "open", "title": "Created via full ctx"},
        "## Summary\nCreated with resolve_project_context.\n",
        destination=(
            f"backlog/open/20261208-{created_ctx_id}-01-{created_ctx_id}-via-ctx.backlog.md"
        ),
        project_context=resolved_ctx,
    )

    assert (repo / ".aw" / "records" / "meta" / f"{created_none_id}.jsonl").is_file()
    assert (repo / ".aw" / "records" / "meta" / f"{created_ctx_id}.jsonl").is_file()

    final_find = _aw_find_paths(repo)
    final_full_query = sorted(
        [
            (repo / ".aw" / "records" / r.path)
            .resolve()
            .relative_to(repo.resolve())
            .as_posix()
            for r in artifact_meta.query(project_context=resolved_ctx)
            if r.path
        ]
        + [
            (repo / ".aw" / "records" / rp)
            .resolve()
            .relative_to(repo.resolve())
            .as_posix()
            for rp in artifact_meta.query_review_file_paths(
                project_context=resolved_ctx
            )
        ]
    )
    final_leg_query = sorted(
        [
            (repo / ".aw" / "records" / r.path)
            .resolve()
            .relative_to(repo.resolve())
            .as_posix()
            for r in artifact_meta.query(project_context=leg_ctx)
            if r.path
        ]
        + [
            (repo / ".aw" / "records" / rp)
            .resolve()
            .relative_to(repo.resolve())
            .as_posix()
            for rp in artifact_meta.query_review_file_paths(project_context=leg_ctx)
        ]
    )
    assert final_full_query == final_find
    assert final_leg_query == final_find
    assert len(final_find) == 4

    if aw_home_state == "absent":
        assert not aw_home_records.exists()
    elif aw_home_state == "conflicting_meta":
        assert conflict_log_path is not None
        assert conflict_log_path.read_text(encoding="utf-8") == conflict_log_before
        assert not (aw_home_records / "meta" / f"{created_none_id}.jsonl").exists()
        assert not (aw_home_records / "meta" / f"{created_ctx_id}.jsonl").exists()


def test_bare_repo_global_defaults_profile_and_explicit_flag(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Global defaults and named profiles align to in-tree records; explicit_flags honors AW_HOME."""
    _home, aw_home, xdg_cfg = _isolate_env(tmp_path, monkeypatch)
    repo = _init_git_repo(tmp_path / "bare_policy_repo")

    in_tree_id = "44gag-hah44"
    RecordBuilder(repo).plan(
        id6=in_tree_id,
        set="policy",
        order=1,
        when="2026-12-08",
        slug="in-tree-policy",
        plan_role="child",
        status="draft",
        title="In-Tree Policy Plan",
        body="## Summary\nIn-tree body.\n",
    )

    aw_home_id = "88waw-waw88"
    base_ctx = project_context.resolve_project_context(target_repo=str(repo))
    aw_home_records = Path(base_ctx.logical_roots["records"])
    aw_home_state = aw_home / "projects" / base_ctx.project_id / "state"
    aw_home_ctx = SimpleNamespace(
        logical_roots={
            "records": str(aw_home_records),
            "state": str(aw_home_state),
        }
    )
    artifact_meta.create(
        aw_home_id,
        "backlog",
        {"status": "open", "title": "Explicit AW_HOME Backlog"},
        "## Summary\nAW_HOME record.\n",
        destination=(
            f"backlog/open/20261208-{aw_home_id}-01-{aw_home_id}-aw-home-item.backlog.md"
        ),
        project_context=aw_home_ctx,
    )

    user_cfg_dir = xdg_cfg / "agent-workflows"
    user_cfg_dir.mkdir(parents=True, exist_ok=True)
    (user_cfg_dir / "config.json").write_text(
        json.dumps({"default_records_backend": "home"}, indent=2) + "\n",
        encoding="utf-8",
    )
    profiles_dir = user_cfg_dir / "profiles"
    profiles_dir.mkdir(parents=True, exist_ok=True)
    (profiles_dir / "homeprof.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "home"}, indent=2)
        + "\n",
        encoding="utf-8",
    )

    # 1. global_defaults -> aligns to <repo>/.aw/records
    ctx_global = project_context.resolve_project_context(
        target_repo=str(repo),
        user_config_dir=str(user_cfg_dir),
    )
    assert ctx_global.records_backend == "home"
    assert ctx_global.provenance["records_backend"]["source"] == "global_defaults"
    assert (
        artifact_meta._meta_records_root(ctx_global).resolve()
        == project_context.project_records_dir(repo).resolve()
        == (repo / ".aw" / "records").resolve()
    )
    assert (
        artifact_meta.read(in_tree_id, project_context=ctx_global).title
        == "In-Tree Policy Plan"
    )
    assert [r.id6 for r in artifact_meta.query(project_context=ctx_global)] == [
        in_tree_id
    ]

    # 2. named_global_profile -> aligns to <repo>/.aw/records
    ctx_profile = project_context.resolve_project_context(
        target_repo=str(repo),
        profile="homeprof",
        user_config_dir=str(user_cfg_dir),
    )
    assert ctx_profile.records_backend == "home"
    assert ctx_profile.provenance["records_backend"]["source"] == "named_global_profile"
    assert (
        artifact_meta._meta_records_root(ctx_profile).resolve()
        == project_context.project_records_dir(repo).resolve()
        == (repo / ".aw" / "records").resolve()
    )
    assert (
        artifact_meta.read(in_tree_id, project_context=ctx_profile).title
        == "In-Tree Policy Plan"
    )
    assert [r.id6 for r in artifact_meta.query(project_context=ctx_profile)] == [
        in_tree_id
    ]

    # 3. explicit_flags -> honored, reads AW_HOME
    ctx_flag = project_context.resolve_project_context(
        target_repo=str(repo),
        records_backend="home",
        user_config_dir=str(user_cfg_dir),
    )
    assert ctx_flag.records_backend == "home"
    assert ctx_flag.provenance["records_backend"]["source"] == "explicit_flags"
    assert (
        artifact_meta._meta_records_root(ctx_flag).resolve()
        == aw_home_records.resolve()
    )
    assert (
        artifact_meta.read(aw_home_id, project_context=ctx_flag).title
        == "Explicit AW_HOME Backlog"
    )
    assert [r.id6 for r in artifact_meta.query(project_context=ctx_flag)] == [
        aw_home_id
    ]


def test_configured_backends_and_local_state_root_override_parity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Configured backends and bare-repo local.json state_root overrides preserve parity."""
    _home, aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)

    def _assert_context_parity_and_io(
        target: Path,
        *,
        expected_records: Path,
        expected_state: Path,
        item_id: str,
        expect_clean_target_state: bool = False,
    ) -> None:
        resolved = project_context.resolve_project_context(target_repo=str(target))
        leg = artifact_meta.legacy_context(target)
        mctx = meta_cli.meta_context(target)

        exp_rec = expected_records.resolve()
        exp_state = expected_state.resolve()

        assert artifact_meta._meta_records_root(resolved).resolve() == exp_rec
        assert Path(leg.logical_roots["records"]).resolve() == exp_rec
        assert mctx.records_root.resolve() == exp_rec

        assert artifact_meta._meta_state_root(resolved).resolve() == exp_state
        assert Path(leg.logical_roots["state"]).resolve() == exp_state
        assert mctx.state_root.resolve() == exp_state

        artifact_meta.create(
            item_id,
            "backlog",
            {"status": "open", "title": f"Item {item_id}"},
            "## Summary\nConfigured backend item.\n",
            destination=f"backlog/open/20261208-{item_id}-01-{item_id}-item.backlog.md",
            project_context=resolved,
        )
        assert (exp_rec / "meta" / f"{item_id}.jsonl").is_file()
        assert (
            artifact_meta.read(item_id, project_context=resolved).title
            == f"Item {item_id}"
        )
        assert (
            artifact_meta.read(item_id, project_context=leg).title == f"Item {item_id}"
        )
        assert (
            artifact_meta.read(item_id, project_context=mctx).title == f"Item {item_id}"
        )
        assert (exp_state / "index.db").is_file()

        if expect_clean_target_state:
            assert not (target / ".aw" / "state").exists()

    # 1. records_backend: repository
    t_repo = _init_git_repo(tmp_path / "cfg_repository")
    (t_repo / ".aw" / "config").mkdir(parents=True)
    (t_repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"records_backend": "repository"}), encoding="utf-8"
    )
    _assert_context_parity_and_io(
        t_repo,
        expected_records=t_repo / ".aw" / "records",
        expected_state=t_repo / ".aw" / "state",
        item_id="51bab-cac51",
    )

    # 2. records_backend: repository-untracked
    t_untracked = _init_git_repo(tmp_path / "cfg_repository_untracked")
    (t_untracked / ".aw" / "config").mkdir(parents=True)
    (t_untracked / ".aw" / "config" / "project.json").write_text(
        json.dumps({"records_backend": "repository-untracked"}), encoding="utf-8"
    )
    _assert_context_parity_and_io(
        t_untracked,
        expected_records=t_untracked / ".aw" / "records",
        expected_state=t_untracked / ".aw" / "state",
        item_id="52cac-dad52",
    )

    # 3. records_backend: home under delivery_mode: tracked
    t_home_tracked = _init_git_repo(tmp_path / "cfg_home_tracked")
    (t_home_tracked / ".aw" / "config").mkdir(parents=True)
    (t_home_tracked / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "home"}),
        encoding="utf-8",
    )
    pid_ht = project_context._derive_project_id(str(t_home_tracked.resolve()))
    _assert_context_parity_and_io(
        t_home_tracked,
        expected_records=aw_home / "projects" / pid_ht / "records",
        expected_state=aw_home / "projects" / pid_ht / "state",
        item_id="53dad-faf53",
        expect_clean_target_state=True,
    )

    # 4. records_backend: home under delivery_mode: clean-delta (clean target)
    t_clean_delta = _init_git_repo(tmp_path / "cfg_home_clean_delta")
    pid_cd = project_context._derive_project_id(str(t_clean_delta.resolve()))
    cd_cfg_dir = aw_home / "projects" / pid_cd / "config"
    cd_cfg_dir.mkdir(parents=True)
    (cd_cfg_dir / "project.json").write_text(
        json.dumps(
            {"preset": "completely-clean-target", "delivery_mode": "clean-delta"}
        ),
        encoding="utf-8",
    )
    _assert_context_parity_and_io(
        t_clean_delta,
        expected_records=aw_home / "projects" / pid_cd / "records",
        expected_state=aw_home / "projects" / pid_cd / "state",
        item_id="54faf-gag54",
        expect_clean_target_state=True,
    )
    assert not (t_clean_delta / ".aw").exists()

    # 5. records_backend: companion
    t_comp = _init_git_repo(tmp_path / "cfg_companion")
    comp_dir = tmp_path / "companion_store"
    comp_dir.mkdir()
    (t_comp / ".aw" / "config").mkdir(parents=True)
    (t_comp / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "companion"}),
        encoding="utf-8",
    )
    (t_comp / ".aw" / "config" / "local.json").write_text(
        json.dumps({"companion_dir": str(comp_dir)}), encoding="utf-8"
    )
    _assert_context_parity_and_io(
        t_comp,
        expected_records=comp_dir / "records",
        expected_state=t_comp / ".aw" / "state",
        item_id="55gag-hah55",
    )

    # 6. local.json-only home
    t_local_home = _init_git_repo(tmp_path / "cfg_local_only_home")
    (t_local_home / ".aw" / "config").mkdir(parents=True)
    (t_local_home / ".aw" / "config" / "local.json").write_text(
        json.dumps({"records_backend": "home"}), encoding="utf-8"
    )
    pid_lh = project_context._derive_project_id(str(t_local_home.resolve()))
    _assert_context_parity_and_io(
        t_local_home,
        expected_records=aw_home / "projects" / pid_lh / "records",
        expected_state=aw_home / "projects" / pid_lh / "state",
        item_id="56hah-jaj56",
        expect_clean_target_state=True,
    )

    # 7. Bare repo with explicit local.json state_root override (no stored records_backend)
    t_bare_state = _init_git_repo(tmp_path / "bare_state_override")
    custom_state = tmp_path / "custom_bare_state"
    (t_bare_state / ".aw" / "config").mkdir(parents=True)
    (t_bare_state / ".aw" / "config" / "local.json").write_text(
        json.dumps({"state_root": str(custom_state)}), encoding="utf-8"
    )
    _assert_context_parity_and_io(
        t_bare_state,
        expected_records=t_bare_state / ".aw" / "records",
        expected_state=custom_state,
        item_id="57jaj-kak57",
        expect_clean_target_state=True,
    )
    monkeypatch.chdir(t_bare_state)
    assert (
        artifact_meta.read("57jaj-kak57", project_context=None).title
        == "Item 57jaj-kak57"
    )
    assert not (t_bare_state / ".aw" / "state").exists()


def test_synthetic_contexts_preserve_logical_roots_records(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Synthetic contexts without provenance keep logical_roots['records'] untouched."""
    _home, _aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)
    repo = _init_git_repo(tmp_path / "synthetic_repo")

    custom_records = tmp_path / "custom_synthetic_records"
    custom_state = tmp_path / "custom_synthetic_state"
    custom_id = "66kak-mam66"
    stub_only_roots = SimpleNamespace(
        logical_roots={
            "records": str(custom_records),
            "state": str(custom_state),
        }
    )
    artifact_meta.create(
        custom_id,
        "backlog",
        {"status": "open", "title": "Synthetic Root Item"},
        "## Summary\nStored in custom synthetic root.\n",
        destination=f"backlog/open/20261208-{custom_id}-01-{custom_id}-synth.backlog.md",
        project_context=stub_only_roots,
    )

    # 1. LegacyContext
    leg = artifact_meta.legacy_context(repo)
    assert artifact_meta._meta_records_root(leg) == Path(leg.logical_roots["records"])

    # 2. meta_cli.MetaContext pointing at custom records
    mctx = meta_cli.MetaContext(
        logical_roots={"records": str(custom_records), "state": str(custom_state)},
        repo_root=repo,
    )
    assert artifact_meta._meta_records_root(mctx) == custom_records
    assert (
        artifact_meta.read(custom_id, project_context=mctx).title
        == "Synthetic Root Item"
    )

    # 3. Minimal stub carrying only logical_roots
    assert artifact_meta._meta_records_root(stub_only_roots) == custom_records
    assert [r.id6 for r in artifact_meta.query(project_context=stub_only_roots)] == [
        custom_id
    ]

    # 4. Stub carrying target_repo without provenance (such as _GitReadAtCtx)
    git_read_at_like = SimpleNamespace(
        target_repo=str(repo),
        logical_roots={"records": str(custom_records), "state": str(custom_state)},
    )
    assert artifact_meta._meta_records_root(git_read_at_like) == custom_records
    assert (
        artifact_meta.read(custom_id, project_context=git_read_at_like).title
        == "Synthetic Root Item"
    )

    # 5. Context with unrecognized provenance source fails safe to logical_roots["records"]
    unknown_prov_ctx = SimpleNamespace(
        target_repo=str(repo),
        delivery_mode="tracked",
        provenance={"records_backend": {"source": "custom_external_source"}},
        logical_roots={"records": str(custom_records), "state": str(custom_state)},
    )
    assert artifact_meta._meta_records_root(unknown_prov_ctx) == custom_records
    assert (
        artifact_meta.read(custom_id, project_context=unknown_prov_ctx).title
        == "Synthetic Root Item"
    )


@pytest.mark.core
def test_default_meta_context_fallback_without_aw_marker(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Omitted project_context falls back to git root and cwd when no .aw/ marker exists."""
    _home, _aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)

    # 1. Bare git repo with no .aw/ directory yet, invoked from nested subdir
    bare_git = _init_git_repo(tmp_path / "bare_no_aw")
    sub = bare_git / "a" / "b"
    sub.mkdir(parents=True)
    monkeypatch.chdir(sub)
    artifact_meta.create(
        "71mam-nan71",
        "backlog",
        {"status": "open", "title": "Git Root Fallback Item"},
        "## Summary\nCreated from nested subdir without .aw/.\n",
        destination="backlog/open/20261208-71mam-nan71-01-71mam-nan71-fallback.backlog.md",
        project_context=None,
    )
    assert (bare_git / ".aw" / "records" / "meta" / "71mam-nan71.jsonl").is_file()
    assert not (sub / ".aw").exists()
    assert (
        artifact_meta.read("71mam-nan71", project_context=None).title
        == "Git Root Fallback Item"
    )

    # 2. Non-git directory with no .aw/ marker falls back to cwd
    plain_dir = tmp_path / "plain_non_git"
    plain_dir.mkdir()
    monkeypatch.chdir(plain_dir)
    ctx_plain = artifact_meta._default_meta_context()
    assert (
        Path(ctx_plain.logical_roots["records"]).resolve()
        == (plain_dir / ".aw" / "records").resolve()
    )


def _sqlite_indexed_artifacts(db_path: Path) -> dict[str, str]:
    """Return ``{id6: title}`` rows currently stored in a metadata cache DB."""
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute("SELECT id6, title FROM artifacts").fetchall()
    finally:
        conn.close()
    return {str(r[0]): str(r[1]) for r in rows}


def test_plans_readers_align_with_in_tree_and_configured_layouts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """plans readers resolve <repo>/.aw/records on bare repos and preserve configured/.agents layouts."""
    _home, aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)

    # 1. Bare repo with conflicting AW_HOME plans/ AND meta/
    bare = _init_git_repo(tmp_path / "plans_bare_repo")
    plan_id = "12bab-cac12"
    plan_path = RecordBuilder(bare).plan(
        id6=plan_id,
        set="bareplan",
        order=1,
        when="2026-12-08",
        slug="in-tree-plan",
        plan_role="child",
        status="draft",
        title="In-Tree Bare Plan",
        body="## Summary\nIn-tree plan body.\n",
    )
    resolved_bare = project_context.resolve_project_context(target_repo=str(bare))
    aw_home_rec = Path(resolved_bare.logical_roots["records"])
    _write_conflicting_aw_home_meta(
        aw_home_rec,
        conflicting_id6=plan_id,
        extra_id6="98zaz-zaz98",
    )
    aw_home_plan = (
        aw_home_rec
        / "plans"
        / "pending"
        / f"20261208-awhome-01-{plan_id}-conflict.ipd.md"
    )
    aw_home_plan.parent.mkdir(parents=True, exist_ok=True)
    aw_home_plan.write_text(
        f"---\nid: {plan_id}\nstatus: approved\n---\n# Conflicting AW_HOME Plan\n",
        encoding="utf-8",
    )

    area_dir = plans._resolve_area_dir(bare, "plans")
    assert area_dir.resolve() == (bare / ".aw" / "records" / "plans").resolve()

    by_path = plans._cached_states_by_path(bare)
    assert plan_path.resolve() in by_path
    assert aw_home_plan.resolve() not in by_path
    assert getattr(by_path[plan_path.resolve()], "status") == "draft"

    db_recs = plans._scan_db_first(
        bare,
        {"plans": area_dir},
        disposition=None,
        status_norm=None,
        status_not_set=set(),
    )
    assert db_recs is not None
    assert [r.path.resolve() for r in db_recs] == [plan_path.resolve()]
    assert db_recs[0].status == "draft"
    assert db_recs[0].set_id == "bareplan"

    scanned = plans.scan(bare, include_prompts=False)
    assert [r.path.resolve() for r in scanned] == [plan_path.resolve()]
    assert [
        r.path.resolve().relative_to(bare.resolve()).as_posix() for r in scanned
    ] == _aw_find_paths(bare)

    # 2. Configured home repo
    t_home = _init_git_repo(tmp_path / "plans_home_repo")
    (t_home / ".aw" / "config").mkdir(parents=True)
    (t_home / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "home"}),
        encoding="utf-8",
    )
    home_ctx = artifact_meta.legacy_context(t_home)
    home_rec_root = Path(home_ctx.logical_roots["records"])
    home_id = "14dad-faf14"
    home_rel = f"plans/pending/20261208-homeset-01-{home_id}-home-plan.ipd.md"
    artifact_meta.create(
        home_id,
        "ipd",
        {
            "status": "to-review",
            "title": "Configured Home Plan",
            "set": "homeset",
            "order": 1,
            "plan_role": "child",
        },
        "## Summary\nConfigured home plan.\n",
        destination=home_rel,
        project_context=home_ctx,
    )
    home_plan_abs = (home_rec_root / home_rel).resolve()
    assert home_plan_abs.is_relative_to(aw_home.resolve())
    assert (
        plans._resolve_area_dir(t_home, "plans").resolve()
        == (home_rec_root / "plans").resolve()
    )
    assert home_plan_abs in plans._cached_states_by_path(t_home)
    home_scanned = plans.scan(t_home, include_prompts=False)
    assert [r.path.resolve() for r in home_scanned] == [home_plan_abs]
    assert home_scanned[0].status == "to-review"

    # 3. Configured companion repo
    t_comp = _init_git_repo(tmp_path / "plans_comp_repo")
    comp_dir = tmp_path / "plans_companion_store"
    comp_dir.mkdir()
    (t_comp / ".aw" / "config").mkdir(parents=True)
    (t_comp / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "companion"}),
        encoding="utf-8",
    )
    (t_comp / ".aw" / "config" / "local.json").write_text(
        json.dumps({"companion_dir": str(comp_dir)}),
        encoding="utf-8",
    )
    comp_ctx = artifact_meta.legacy_context(t_comp)
    comp_rec_root = Path(comp_ctx.logical_roots["records"])
    comp_id = "15faf-gag15"
    comp_rel = f"plans/pending/20261208-compset-01-{comp_id}-comp-plan.ipd.md"
    artifact_meta.create(
        comp_id,
        "ipd",
        {
            "status": "reviewed",
            "title": "Configured Companion Plan",
            "set": "compset",
            "order": 1,
            "plan_role": "child",
        },
        "## Summary\nConfigured companion plan.\n",
        destination=comp_rel,
        project_context=comp_ctx,
    )
    comp_plan_abs = (comp_rec_root / comp_rel).resolve()
    assert comp_plan_abs.is_relative_to(comp_dir.resolve())
    assert (
        plans._resolve_area_dir(t_comp, "plans").resolve()
        == (comp_dir / "records" / "plans").resolve()
    )
    assert comp_plan_abs in plans._cached_states_by_path(t_comp)
    comp_scanned = plans.scan(t_comp, include_prompts=False)
    assert [r.path.resolve() for r in comp_scanned] == [comp_plan_abs]
    assert comp_scanned[0].status == "reviewed"

    # 4. Legacy .agents/ fallback preserved even when AW_HOME has a plans/ directory
    legacy_repo = _init_git_repo(tmp_path / "plans_legacy_agents_repo")
    leg_plan = (
        legacy_repo
        / ".agents"
        / "plans"
        / "pending"
        / "20261208-legset-01-16gag-hah16-legacy-plan.ipd.md"
    )
    leg_plan.parent.mkdir(parents=True, exist_ok=True)
    leg_plan.write_text(
        "# Legacy Plan\n\n- Id: 16gag-hah16\n- Status: draft\n- Set: legset\n- Order: 1\n",
        encoding="utf-8",
    )
    leg_aw_rec = Path(
        project_context.resolve_project_context(
            target_repo=str(legacy_repo)
        ).logical_roots["records"]
    )
    (leg_aw_rec / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (
        leg_aw_rec
        / "plans"
        / "pending"
        / "20261208-awhome-01-97waw-waw97-conflict.ipd.md"
    ).write_text("# AW_HOME Plan\n- Status: approved\n", encoding="utf-8")

    assert (
        plans._resolve_area_dir(legacy_repo, "plans").resolve()
        == (legacy_repo / ".agents" / "plans").resolve()
    )
    leg_scanned = plans.scan(legacy_repo, include_prompts=False)
    assert [r.path.resolve() for r in leg_scanned] == [leg_plan.resolve()]


def test_partition_cluster_backlog_sets_reads_bare_and_configured_logs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """partition._cluster_backlog_sets reads log-backed set_id on bare and configured repos without index.db."""
    _home, aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)

    # 1. Bare uninitialized repo where filenames use distinct per-item sets, but logs share "sharedset"
    bare = _init_git_repo(tmp_path / "partition_bare_repo")
    id_a = "21bab-cac21"
    id_b = "22cac-dad22"
    leg_ctx = artifact_meta.legacy_context(bare)
    rel_a = f"backlog/open/20261208-{id_a}-01-{id_a}-first.backlog.md"
    rel_b = f"backlog/open/20261208-{id_b}-02-{id_b}-second.backlog.md"
    artifact_meta.create(
        id_a,
        "backlog",
        {"status": "open", "title": "First", "set": "sharedset"},
        "## Summary\nFirst item.\n",
        destination=rel_a,
        project_context=leg_ctx,
    )
    artifact_meta.create(
        id_b,
        "backlog",
        {"status": "open", "title": "Second", "set": "sharedset"},
        "## Summary\nSecond item.\n",
        destination=rel_b,
        project_context=leg_ctx,
    )
    if (bare / ".aw" / "state").exists():
        shutil.rmtree(bare / ".aw" / "state")

    # Populate conflicting AW_HOME meta logs with disjoint sets
    bare_res_ctx = project_context.resolve_project_context(target_repo=str(bare))
    aw_rec = Path(bare_res_ctx.logical_roots["records"])
    (aw_rec / "meta").mkdir(parents=True, exist_ok=True)
    for item_id, bad_set, rel in (
        (id_a, "awonly1", rel_a),
        (id_b, "awonly2", rel_b),
    ):
        (aw_rec / "meta" / f"{item_id}.jsonl").write_text(
            artifact_meta.encode_event(
                {
                    "v": 1,
                    "seq": 1,
                    "append": 1,
                    "at": "2026-12-08T00:00:00Z",
                    "actor": {"tool": "test-fixture"},
                    "op": "create",
                    "path": rel,
                    "fields": {
                        "id": item_id,
                        "type": "backlog",
                        "status": "open",
                        "title": "AW_HOME Conflict",
                        "set": bad_set,
                    },
                }
            ),
            encoding="utf-8",
        )

    candidates = [
        attention.Item(
            id=id_a,
            path=f".aw/records/{rel_a}",
            tree="backlog",
            native_status="open",
            attention_class="ready",
            gate=None,
            last_history_at=None,
        ),
        attention.Item(
            id=id_b,
            path=f".aw/records/{rel_b}",
            tree="backlog",
            native_status="open",
            attention_class="ready",
            gate=None,
            last_history_at=None,
        ),
    ]
    edges, set_by_item = partition._cluster_backlog_sets(bare, candidates)
    assert edges == [(id_a, id_b)]
    assert set_by_item == {id_a: "sharedset", id_b: "sharedset"}
    assert not (bare / ".aw" / "state" / "index.db").exists()
    assert not (
        aw_home / "projects" / bare_res_ctx.project_id / "state" / "index.db"
    ).exists()

    # 2. Configured home repo
    t_home = _init_git_repo(tmp_path / "partition_home_repo")
    (t_home / ".aw" / "config").mkdir(parents=True)
    (t_home / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "home"}),
        encoding="utf-8",
    )
    home_ctx = artifact_meta.legacy_context(t_home)
    hid_a = "23dad-faf23"
    hid_b = "24faf-gag24"
    hrel_a = f"backlog/open/20261208-{hid_a}-01-{hid_a}-hfirst.backlog.md"
    hrel_b = f"backlog/open/20261208-{hid_b}-02-{hid_b}-hsecond.backlog.md"
    artifact_meta.create(
        hid_a,
        "backlog",
        {"status": "open", "title": "Home First", "set": "homeset"},
        "## Summary\nHome first.\n",
        destination=hrel_a,
        project_context=home_ctx,
    )
    artifact_meta.create(
        hid_b,
        "backlog",
        {"status": "open", "title": "Home Second", "set": "homeset"},
        "## Summary\nHome second.\n",
        destination=hrel_b,
        project_context=home_ctx,
    )
    home_state = Path(home_ctx.logical_roots["state"])
    if home_state.exists():
        shutil.rmtree(home_state)
    home_candidates = [
        attention.Item(
            id=hid_a,
            path=hrel_a,
            tree="backlog",
            native_status="open",
            attention_class="ready",
            gate=None,
            last_history_at=None,
        ),
        attention.Item(
            id=hid_b,
            path=hrel_b,
            tree="backlog",
            native_status="open",
            attention_class="ready",
            gate=None,
            last_history_at=None,
        ),
    ]
    h_edges, h_sets = partition._cluster_backlog_sets(t_home, home_candidates)
    assert h_edges == [(hid_a, hid_b)]
    assert h_sets == {hid_a: "homeset", hid_b: "homeset"}
    assert not (home_state / "index.db").exists()
    assert not (t_home / ".aw" / "state").exists()


def test_suite_cache_warms_bare_home_and_companion_aligned_caches(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """suite_cache._warm_metadata_index_cache warms the aligned cache on bare, home, and companion repos."""
    _home, aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)

    # 1. Bare repo with in-tree meta/ and conflicting AW_HOME meta/
    bare = _init_git_repo(tmp_path / "suite_bare_repo")
    bare_id = "31bab-cac31"
    RecordBuilder(bare).plan(
        id6=bare_id,
        set="suiteset",
        order=1,
        when="2026-12-08",
        slug="bare-suite-plan",
        plan_role="child",
        status="draft",
        title="In-Tree Suite Plan",
    )
    if (bare / ".aw" / "state").exists():
        shutil.rmtree(bare / ".aw" / "state")
    bare_res = project_context.resolve_project_context(target_repo=str(bare))
    _write_conflicting_aw_home_meta(
        Path(bare_res.logical_roots["records"]),
        conflicting_id6=bare_id,
        extra_id6="96zaz-zaz96",
    )
    aw_home_bare_state = aw_home / "projects" / bare_res.project_id / "state"
    assert not (bare / ".aw" / "state" / "index.db").exists()
    assert not (aw_home_bare_state / "index.db").exists()

    suite_cache._warm_metadata_index_cache(bare)
    bare_db = bare / ".aw" / "state" / "index.db"
    assert bare_db.is_file()
    assert _sqlite_indexed_artifacts(bare_db) == {bare_id: "In-Tree Suite Plan"}
    assert not (aw_home_bare_state / "index.db").exists()

    # 2. Bare repo with NO in-tree meta/ returns early without creating index.db
    no_meta = _init_git_repo(tmp_path / "suite_no_meta_repo")
    no_meta_res = project_context.resolve_project_context(target_repo=str(no_meta))
    _write_conflicting_aw_home_meta(
        Path(no_meta_res.logical_roots["records"]),
        conflicting_id6="95bab-cac95",
        extra_id6="94cac-dad94",
    )
    suite_cache._warm_metadata_index_cache(no_meta)
    assert not (no_meta / ".aw" / "state" / "index.db").exists()
    assert not (
        aw_home / "projects" / no_meta_res.project_id / "state" / "index.db"
    ).exists()

    # 3. Configured home repo with NO in-tree .aw/records/meta warms AW_HOME state/index.db
    t_home = _init_git_repo(tmp_path / "suite_home_repo")
    (t_home / ".aw" / "config").mkdir(parents=True)
    (t_home / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "home"}),
        encoding="utf-8",
    )
    home_ctx = artifact_meta.legacy_context(t_home)
    home_id = "32cac-dad32"
    artifact_meta.create(
        home_id,
        "backlog",
        {"status": "open", "title": "Home Suite Item"},
        "## Summary\nHome item.\n",
        destination=f"backlog/open/20261208-{home_id}-01-{home_id}-home.backlog.md",
        project_context=home_ctx,
    )
    home_state = Path(home_ctx.logical_roots["state"])
    shutil.rmtree(home_state)
    assert not (t_home / ".aw" / "records" / "meta").exists()

    suite_cache._warm_metadata_index_cache(t_home)
    home_db = home_state / "index.db"
    assert home_db.is_file()
    assert _sqlite_indexed_artifacts(home_db) == {home_id: "Home Suite Item"}
    assert not (t_home / ".aw" / "state").exists()

    # 4. Configured companion repo with NO in-tree .aw/records/meta warms <repo>/.aw/state/index.db
    t_comp = _init_git_repo(tmp_path / "suite_comp_repo")
    comp_dir = tmp_path / "suite_companion_store"
    comp_dir.mkdir()
    (t_comp / ".aw" / "config").mkdir(parents=True)
    (t_comp / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "companion"}),
        encoding="utf-8",
    )
    (t_comp / ".aw" / "config" / "local.json").write_text(
        json.dumps({"companion_dir": str(comp_dir)}),
        encoding="utf-8",
    )
    comp_ctx = artifact_meta.legacy_context(t_comp)
    comp_id = "33dad-faf33"
    artifact_meta.create(
        comp_id,
        "backlog",
        {"status": "open", "title": "Companion Suite Item"},
        "## Summary\nCompanion item.\n",
        destination=f"backlog/open/20261208-{comp_id}-01-{comp_id}-comp.backlog.md",
        project_context=comp_ctx,
    )
    shutil.rmtree(t_comp / ".aw" / "state")
    assert not (t_comp / ".aw" / "records" / "meta").exists()

    suite_cache._warm_metadata_index_cache(t_comp)
    comp_db = t_comp / ".aw" / "state" / "index.db"
    assert comp_db.is_file()
    assert _sqlite_indexed_artifacts(comp_db) == {comp_id: "Companion Suite Item"}


def test_check_engine_metadata_readers_and_git_read_at_context(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """check_engine D177 checks, meta helpers, and _git_read_at_context align with in-tree and configured roots."""
    _home, _aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)

    # 1. check_names accepts valid D177 attributed filename on uninitialized bare repo without creating index.db
    bare = _init_git_repo(tmp_path / "check_engine_bare_repo")
    d177_id = "41bab-cac41"
    d177_rel = (
        f"specs/draft/20261208-d177set-01-{d177_id}-sample.codex.gpt-5-high.spec.md"
    )
    d177_path = bare / ".aw" / "records" / d177_rel
    d177_path.parent.mkdir(parents=True, exist_ok=True)
    d177_path.write_text(
        f"---\nid: {d177_id}\nstatus: draft\n---\n# D177 Sample Spec\n",
        encoding="utf-8",
    )
    meta_dir = bare / ".aw" / "records" / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / f"{d177_id}.jsonl").write_text(
        artifact_meta.encode_event(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-08T00:00:00Z",
                "actor": {"tool": "test-fixture"},
                "op": "create",
                "path": d177_rel,
                "fields": {
                    "id": d177_id,
                    "type": "spec",
                    "status": "draft",
                    "title": "D177 Sample Spec",
                    "ace": "codex",
                    "model": "gpt-5-high",
                },
            }
        ),
        encoding="utf-8",
    )

    bare_plan_id = "42cac-dad42"
    bare_plan_path = RecordBuilder(bare).plan(
        id6=bare_plan_id,
        set="chkplan",
        order=1,
        when="2026-12-08",
        slug="check-engine-plan",
        plan_role="child",
        status="to-review",
        title="In-Tree Check Plan",
    )
    if (bare / ".aw" / "state").exists():
        shutil.rmtree(bare / ".aw" / "state")

    # Populate conflicting AW_HOME meta logs for both D177 spec (wrong ace/model) and plan (wrong status/title)
    bare_res = project_context.resolve_project_context(target_repo=str(bare))
    aw_rec = Path(bare_res.logical_roots["records"])
    _write_conflicting_aw_home_meta(
        aw_rec,
        conflicting_id6=bare_plan_id,
        extra_id6="93waw-waw93",
    )
    (aw_rec / "meta" / f"{d177_id}.jsonl").write_text(
        artifact_meta.encode_event(
            {
                "v": 1,
                "seq": 1,
                "append": 1,
                "at": "2026-12-08T00:00:00Z",
                "actor": {"tool": "test-fixture"},
                "op": "create",
                "path": d177_rel,
                "fields": {
                    "id": d177_id,
                    "type": "spec",
                    "status": "draft",
                    "title": "Conflicting AW_HOME Spec",
                    "ace": "wrong-ace",
                    "model": "wrong-model",
                },
            }
        ),
        encoding="utf-8",
    )

    assert check_engine.check_names(bare, "specs") == []
    assert not (bare / ".aw" / "state" / "index.db").exists()

    # 2. _meta_context_for_repo and _resolve_plan_state_from_text read in-tree records despite conflicting AW_HOME
    mctx = check_engine._meta_context_for_repo(bare)
    assert (
        Path(mctx.logical_roots["records"]).resolve()
        == (bare / ".aw" / "records").resolve()
    )
    st = check_engine._resolve_plan_state_from_text(
        bare, bare_plan_path.read_text(encoding="utf-8")
    )
    assert st is not None
    assert st.status == "to-review"
    assert st.title == "In-Tree Check Plan"
    assert not (bare / ".aw" / "state" / "index.db").exists()

    # 3. _git_read_at_context resolves <repo>/.aw/records with target_repo intact even when AW_HOME
    # sits inside an outer git repository and already holds a populated meta/ directory
    outer_git = _init_git_repo(tmp_path / "outer_git_for_aw_home")
    outer_aw_home = outer_git / "aw_home"
    outer_aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(outer_aw_home))

    bare_git = _init_git_repo(tmp_path / "bare_git_with_outer_aw_home")
    git_plan_id = "43dad-faf43"
    RecordBuilder(bare_git).plan(
        id6=git_plan_id,
        set="gitctx",
        order=1,
        when="2026-12-08",
        slug="git-read-at-plan",
        plan_role="child",
        status="draft",
        title="In-Tree Git Plan",
    )
    subprocess.run(
        ["git", "add", ".aw/records"],
        cwd=bare_git,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-qm", "commit bare git records"],
        cwd=bare_git,
        check=True,
        capture_output=True,
    )

    outer_res = project_context.resolve_project_context(target_repo=str(bare_git))
    _write_conflicting_aw_home_meta(
        Path(outer_res.logical_roots["records"]),
        conflicting_id6=git_plan_id,
        extra_id6="92waw-waw92",
    )
    subprocess.run(
        ["git", "add", "aw_home"],
        cwd=outer_git,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-qm", "commit conflicting aw_home meta"],
        cwd=outer_git,
        check=True,
        capture_output=True,
    )

    gctx = check_engine._git_read_at_context(bare_git)
    assert (
        Path(gctx.logical_roots["records"]).resolve()
        == (bare_git / ".aw" / "records").resolve()
    )
    assert (
        Path(gctx.logical_roots["state"]).resolve()
        == (bare_git / ".aw" / "state").resolve()
    )
    assert getattr(gctx, "target_repo", None) == str(bare_git.resolve())

    # Bare repo with explicit local.json state_root override preserves custom state root in _git_read_at_context
    bare_state_override = _init_git_repo(tmp_path / "bare_git_state_override")
    custom_state = tmp_path / "custom_git_read_at_state"
    (bare_state_override / ".aw" / "config").mkdir(parents=True)
    (bare_state_override / ".aw" / "config" / "local.json").write_text(
        json.dumps({"state_root": str(custom_state)}),
        encoding="utf-8",
    )
    gctx_override = check_engine._git_read_at_context(bare_state_override)
    assert (
        Path(gctx_override.logical_roots["records"]).resolve()
        == (bare_state_override / ".aw" / "records").resolve()
    )
    assert (
        Path(gctx_override.logical_roots["state"]).resolve() == custom_state.resolve()
    )
    assert getattr(gctx_override, "target_repo", None) == str(
        bare_state_override.resolve()
    )

    # Configured home repo inside outer_git keeps AW_HOME records/state in _git_read_at_context
    cfg_home = _init_git_repo(tmp_path / "cfg_home_in_outer_git")
    (cfg_home / ".aw" / "config").mkdir(parents=True)
    (cfg_home / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "home"}),
        encoding="utf-8",
    )
    cfg_home_res = project_context.resolve_project_context(target_repo=str(cfg_home))
    cfg_home_rec = Path(cfg_home_res.logical_roots["records"])
    cfg_home_rec.mkdir(parents=True, exist_ok=True)
    gctx_home = check_engine._git_read_at_context(cfg_home)
    assert Path(gctx_home.logical_roots["records"]).resolve() == cfg_home_rec.resolve()
    assert (
        Path(str(getattr(gctx_home, "target_repo", ""))).resolve() == cfg_home.resolve()
    )


def _aw_search_paths(repo: Path, pattern: str) -> tuple[int, list[str]]:
    """Run ``aw search <pattern> --paths --dir <repo>`` in-process and return ``(rc, sorted_lines)``."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli.main(["search", pattern, "--paths", "--dir", str(repo)])
    lines = sorted(line.strip() for line in buf.getvalue().splitlines() if line.strip())
    return rc, lines


@pytest.mark.parametrize("aw_home_state", ["empty", "conflicting_meta"])
def test_consolidated_helpers_bare_repo_alignment_across_aw_home_states(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    aw_home_state: str,
) -> None:
    """cli search, ipd_lint, selectors, status_set, review_split, and runner_shared align with aw find on bare repos."""
    _home, aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)
    repo = _init_git_repo(tmp_path / f"consolidated_bare_{aw_home_state}")

    plan_id = "61bab-cac61"
    plan_rel = f"plans/pending/20261208-consol-01-{plan_id}-in-tree-consol.ipd.md"
    in_tree_sentinel = "intree-only-meta-sentinel-61"
    aw_home_sentinel = "awhome-only-meta-sentinel-61"
    leg_ctx = artifact_meta.legacy_context(repo)
    artifact_meta.create(
        plan_id,
        "ipd",
        {
            "status": "draft",
            "title": "In-Tree Consolidated Plan",
            "short_description": in_tree_sentinel,
            "set": "consol",
            "order": 1,
            "plan_role": "child",
        },
        "## Summary\nPlain body text without sentinel.\n",
        destination=plan_rel,
        project_context=leg_ctx,
    )
    plan_path = (repo / ".aw" / "records" / plan_rel).resolve()
    assert plan_path.is_file()
    if (repo / ".aw" / "state").exists():
        shutil.rmtree(repo / ".aw" / "state")
    assert not (repo / ".aw" / "config").exists()

    resolved_ctx = project_context.resolve_project_context(target_repo=str(repo))
    aw_home_records = Path(resolved_ctx.logical_roots["records"])
    assert resolved_ctx.records_backend == "home"
    assert aw_home_records.resolve().is_relative_to(aw_home.resolve())

    if aw_home_state == "empty":
        aw_home_records.mkdir(parents=True, exist_ok=True)
    else:
        _write_conflicting_aw_home_meta(
            aw_home_records,
            conflicting_id6=plan_id,
            extra_id6="91zaz-zaz91",
        )
        # Override the conflicting log with a distinct short_description sentinel
        (aw_home_records / "meta" / f"{plan_id}.jsonl").write_text(
            artifact_meta.encode_event(
                {
                    "v": 1,
                    "seq": 1,
                    "append": 1,
                    "at": "2026-12-08T00:00:00Z",
                    "actor": {"tool": "test-fixture"},
                    "op": "create",
                    "path": plan_rel,
                    "fields": {
                        "id": plan_id,
                        "type": "ipd",
                        "status": "approved",
                        "title": "Conflicting AW_HOME Plan",
                        "short_description": aw_home_sentinel,
                        "set": "awhome",
                        "order": 1,
                        "plan_role": "child",
                    },
                }
            ),
            encoding="utf-8",
        )

    expected_records = (repo / ".aw" / "records").resolve()
    expected_find = _aw_find_paths(repo)
    plan_repo_rel = plan_path.relative_to(repo.resolve()).as_posix()
    assert expected_find == [plan_repo_rel]

    # 1. cli._run_search (aw search) reads in-tree log metadata, not AW_HOME
    assert _aw_search_paths(repo, in_tree_sentinel) == (0, expected_find)
    aw_rc, aw_lines = _aw_search_paths(repo, aw_home_sentinel)
    assert aw_rc == 1
    assert not any(plan_id in line for line in aw_lines)

    # 2. ipd_lint._meta_context_and_state_map
    lint_ctx, lint_map = ipd_lint._meta_context_and_state_map(repo)
    assert lint_ctx is not None
    assert Path(lint_ctx.logical_roots["records"]).resolve() == expected_records
    assert sorted(lint_map.keys()) == [plan_path]
    assert lint_map[plan_path].status == "draft"
    assert lint_map[plan_path].title == "In-Tree Consolidated Plan"

    # 3. selectors._resolve_selector_meta_context and _cached_states_by_path
    sel_ctx, sel_rec_root, _sel_scan_repo, sel_has_tree = (
        selectors._resolve_selector_meta_context(repo)
    )
    assert sel_has_tree is True
    assert Path(sel_ctx.logical_roots["records"]).resolve() == expected_records
    assert sel_rec_root.resolve() == expected_records
    sel_by_path = selectors._cached_states_by_path(repo, "plans")
    assert sorted(sel_by_path.keys()) == [plan_path]
    assert sel_by_path[plan_path].status == "draft"
    assert sel_by_path[plan_path].title == "In-Tree Consolidated Plan"

    # 4. status_set._meta_context_for_repo and _cached_states_by_path
    ss_ctx = status_set._meta_context_for_repo(repo)
    assert Path(ss_ctx.logical_roots["records"]).resolve() == expected_records
    ss_by_path = status_set._cached_states_by_path(repo)
    assert sorted(ss_by_path.keys()) == [plan_path]
    assert ss_by_path[plan_path].status == "draft"
    assert ss_by_path[plan_path].title == "In-Tree Consolidated Plan"

    # 5. review_split._meta_context and _read_plan_state_fresh
    rs_ctx = review_split._meta_context(repo)
    assert Path(rs_ctx.logical_roots["records"]).resolve() == expected_records
    rs_id, rs_st = review_split._read_plan_state_fresh(repo, plan_path, meta_ctx=rs_ctx)
    assert rs_id == plan_id
    assert rs_st is not None
    assert rs_st.status == "draft"
    assert rs_st.title == "In-Tree Consolidated Plan"

    # 6. runner_shared._meta_context_for_repo and _read_state_for_path
    rsh_ctx = runner_shared._meta_context_for_repo(repo, artifact_meta, project_context)
    assert Path(rsh_ctx.logical_roots["records"]).resolve() == expected_records
    rsh_st, _rsh_raw = runner_shared._read_state_for_path(repo, plan_path)
    assert rsh_st is not None
    assert rsh_st.status == "draft"
    assert rsh_st.title == "In-Tree Consolidated Plan"


@pytest.mark.core
def test_runner_shared_uninitialized_bare_repo_without_meta_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """runner_shared._meta_context_for_repo resolves <repo>/.aw/records even when meta/ does not exist yet."""
    _home, aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)
    repo = _init_git_repo(tmp_path / "runner_bare_no_meta")
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    assert not (repo / ".aw" / "records" / "meta").exists()

    resolved_ctx = project_context.resolve_project_context(target_repo=str(repo))
    aw_home_records = Path(resolved_ctx.logical_roots["records"])
    assert aw_home_records.resolve().is_relative_to(aw_home.resolve())
    _write_conflicting_aw_home_meta(
        aw_home_records,
        conflicting_id6="62cac-dad62",
        extra_id6="90zaz-zaz90",
    )

    rsh_ctx = runner_shared._meta_context_for_repo(repo, artifact_meta, project_context)
    assert (
        Path(rsh_ctx.logical_roots["records"]).resolve()
        == (repo / ".aw" / "records").resolve()
    )
    assert (
        Path(rsh_ctx.logical_roots["state"]).resolve()
        == (repo / ".aw" / "state").resolve()
    )


def test_consolidated_helpers_configured_home_and_companion_layouts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Configured home (including selectors state_root) and companion roots are preserved across all five modules."""
    _home, aw_home, _xdg = _isolate_env(tmp_path, monkeypatch)

    # 1. Stored records_backend: home under delivery_mode: tracked
    t_home = _init_git_repo(tmp_path / "consolidated_home_repo")
    (t_home / ".aw" / "config").mkdir(parents=True)
    (t_home / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "home"}),
        encoding="utf-8",
    )
    pid_home = project_context._derive_project_id(str(t_home.resolve()))
    exp_home_records = (aw_home / "projects" / pid_home / "records").resolve()
    exp_home_state = (aw_home / "projects" / pid_home / "state").resolve()

    home_id = "63dad-faf63"
    home_rel = f"plans/pending/20261208-homeset-01-{home_id}-home-consol.ipd.md"
    home_sentinel = "home-only-meta-sentinel-63"
    home_ctx = artifact_meta.legacy_context(t_home)
    artifact_meta.create(
        home_id,
        "ipd",
        {
            "status": "to-review",
            "title": "Configured Home Consolidated Plan",
            "short_description": home_sentinel,
            "set": "homeset",
            "order": 1,
            "plan_role": "child",
        },
        "## Summary\nConfigured home plan body.\n",
        destination=home_rel,
        project_context=home_ctx,
    )
    home_plan_path = (exp_home_records / home_rel).resolve()

    # selectors resolves both records and state under AW_HOME (never <repo>/.aw/state)
    sel_h_ctx, sel_h_rec, _sel_h_scan, sel_h_tree = (
        selectors._resolve_selector_meta_context(t_home)
    )
    assert sel_h_tree is True
    assert sel_h_rec.resolve() == exp_home_records
    assert Path(sel_h_ctx.logical_roots["records"]).resolve() == exp_home_records
    assert Path(sel_h_ctx.logical_roots["state"]).resolve() == exp_home_state
    sel_h_map = selectors._cached_states_by_path(t_home, "plans")
    assert sorted(sel_h_map.keys()) == [home_plan_path]
    assert sel_h_map[home_plan_path].status == "to-review"
    assert not (t_home / ".aw" / "state").exists()

    # cli search, ipd_lint, status_set, review_split, runner_shared all resolve AW_HOME records
    home_search_rc, home_search_hits = _aw_search_paths(t_home, home_sentinel)
    assert home_search_rc == 0
    assert len(home_search_hits) == 1
    assert home_search_hits[0].endswith(home_rel)

    lint_h_ctx, lint_h_map = ipd_lint._meta_context_and_state_map(t_home)
    assert lint_h_ctx is not None
    assert Path(lint_h_ctx.logical_roots["records"]).resolve() == exp_home_records
    assert sorted(lint_h_map.keys()) == [home_plan_path]

    assert (
        Path(
            status_set._meta_context_for_repo(t_home).logical_roots["records"]
        ).resolve()
        == exp_home_records
    )
    assert (
        Path(review_split._meta_context(t_home).logical_roots["records"]).resolve()
        == exp_home_records
    )
    assert (
        Path(
            runner_shared._meta_context_for_repo(
                t_home, artifact_meta, project_context
            ).logical_roots["records"]
        ).resolve()
        == exp_home_records
    )
    assert not (t_home / ".aw" / "state").exists()

    # 2. Configured records_backend: companion
    t_comp = _init_git_repo(tmp_path / "consolidated_comp_repo")
    comp_dir = tmp_path / "consolidated_companion_store"
    comp_dir.mkdir()
    (t_comp / ".aw" / "config").mkdir(parents=True)
    (t_comp / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "tracked", "records_backend": "companion"}),
        encoding="utf-8",
    )
    (t_comp / ".aw" / "config" / "local.json").write_text(
        json.dumps({"companion_dir": str(comp_dir)}),
        encoding="utf-8",
    )
    exp_comp_records = (comp_dir / "records").resolve()

    comp_id = "64faf-gag64"
    comp_rel = f"plans/pending/20261208-compset-01-{comp_id}-comp-consol.ipd.md"
    comp_sentinel = "companion-only-meta-sentinel-64"
    comp_ctx = artifact_meta.legacy_context(t_comp)
    artifact_meta.create(
        comp_id,
        "ipd",
        {
            "status": "reviewed",
            "title": "Configured Companion Consolidated Plan",
            "short_description": comp_sentinel,
            "set": "compset",
            "order": 1,
            "plan_role": "child",
        },
        "## Summary\nConfigured companion plan body.\n",
        destination=comp_rel,
        project_context=comp_ctx,
    )
    comp_plan_path = (exp_comp_records / comp_rel).resolve()

    comp_search_rc, comp_search_hits = _aw_search_paths(t_comp, comp_sentinel)
    assert comp_search_rc == 0
    assert len(comp_search_hits) == 1
    assert comp_search_hits[0].endswith(comp_rel)

    lint_c_ctx, lint_c_map = ipd_lint._meta_context_and_state_map(t_comp)
    assert lint_c_ctx is not None
    assert Path(lint_c_ctx.logical_roots["records"]).resolve() == exp_comp_records
    assert sorted(lint_c_map.keys()) == [comp_plan_path]
    assert lint_c_map[comp_plan_path].status == "reviewed"

    sel_c_ctx, sel_c_rec, _sel_c_scan, sel_c_tree = (
        selectors._resolve_selector_meta_context(t_comp)
    )
    assert sel_c_tree is True
    assert sel_c_rec.resolve() == exp_comp_records
    assert Path(sel_c_ctx.logical_roots["records"]).resolve() == exp_comp_records
    sel_c_map = selectors._cached_states_by_path(t_comp, "plans")
    assert sorted(sel_c_map.keys()) == [comp_plan_path]
    assert sel_c_map[comp_plan_path].status == "reviewed"

    ss_c_ctx = status_set._meta_context_for_repo(t_comp)
    assert Path(ss_c_ctx.logical_roots["records"]).resolve() == exp_comp_records
    rs_c_ctx = review_split._meta_context(t_comp)
    assert Path(rs_c_ctx.logical_roots["records"]).resolve() == exp_comp_records
    rs_c_id, rs_c_st = review_split._read_plan_state_fresh(
        t_comp, comp_plan_path, meta_ctx=rs_c_ctx
    )
    assert rs_c_id == comp_id
    assert rs_c_st is not None
    assert rs_c_st.status == "reviewed"

    rsh_c_ctx = runner_shared._meta_context_for_repo(
        t_comp, artifact_meta, project_context
    )
    assert Path(rsh_c_ctx.logical_roots["records"]).resolve() == exp_comp_records
    rsh_c_st, _ = runner_shared._read_state_for_path(t_comp, comp_plan_path)
    assert rsh_c_st is not None
    assert rsh_c_st.status == "reviewed"
