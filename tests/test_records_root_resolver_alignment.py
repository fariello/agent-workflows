"""Core behavioral tests aligning artifact_meta records-root resolution with project_records_dir.

Validates IPD 76xes-jum50 (Set fixresolverbar, Order 01; backlog 34raq-qis62).
"""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from agent_workflows import artifact_meta, cli, meta_cli, project_context
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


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
