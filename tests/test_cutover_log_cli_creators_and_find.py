"""Core behavioral tests for CLI creator log fields and bare-repo context alignment (IPD 47zan-peh36)."""

from __future__ import annotations

import io
import json
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import check_engine, cli, selectors, status_set
from agent_workflows import project_context as proj_ctx
from tests import repo_template
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _bare_records_repo(base: Path) -> Path:
    """Create a bare temporary git repository with `.aw/records/` and no `.aw/config/`."""
    repo = repo_template.copy_template_repo(base)
    for sub in (
        "plans/pending",
        "specs/draft",
        "backlog/open",
        "backlog/done",
        "research",
        "releases",
        "prompts/pending",
        "walkthroughs",
        "reviews",
    ):
        (repo / ".aw" / "records" / sub).mkdir(parents=True, exist_ok=True)
    return repo


def _run_cli_in_repo(
    repo: Path, argv: list[str], monkeypatch: pytest.MonkeyPatch
) -> tuple[int, str, str]:
    monkeypatch.chdir(repo)
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = int(exc.code or 0)
    return rc, out.getvalue(), err.getvalue()


def _single_state(repo: Path, record_type: str, *, ctx=None) -> meta.State:
    eff_ctx = ctx if ctx is not None else meta.legacy_context(repo)
    rows = meta.query(type=record_type, project_context=eff_ctx).rows
    assert len(rows) == 1, f"expected 1 {record_type} row, got {rows}"
    return meta.read(rows[0].id6, project_context=eff_ctx)


def test_cli_creators_populate_log_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-02 (37veg-zoj89): ipd scaffold, specs new, releases new, and prompts new write title/set/order."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    # 1. aw ipd scaffold --apply populates title, set_id, and order_nn
    r_ipd = _bare_records_repo(tmp_path / "ipd_repo")
    rc, _out, err = _run_cli_in_repo(
        r_ipd,
        [
            "ipd",
            "scaffold",
            "--kind",
            "child",
            "--title",
            "Scaffolded Plan Title",
            "--set",
            "demo",
            "--order",
            "3",
            "--author",
            "tester",
            "--priority",
            "high",
            "--work-kind",
            "bug",
            "--summary",
            "Plan summary",
            "--apply",
        ],
        monkeypatch,
    )
    assert rc == 0, err
    ipd_st = _single_state(r_ipd, "ipd")
    assert ipd_st.title == "Scaffolded Plan Title"
    assert ipd_st.set_id == "demo"
    assert ipd_st.order_nn == 3

    # 2. aw specs new --apply populates title, derived mnemonic set_id, and order_nn=1
    r_spec = _bare_records_repo(tmp_path / "spec_repo")
    rc, _out, err = _run_cli_in_repo(
        r_spec,
        [
            "specs",
            "new",
            "--title",
            "New Spec Title",
            "--slug",
            "new-spec",
            "--summary",
            "Spec summary",
            "--date",
            "2026-11-27",
            "--apply",
        ],
        monkeypatch,
    )
    assert rc == 0, err
    spec_st = _single_state(r_spec, "spec")
    assert spec_st.title == "New Spec Title"
    assert spec_st.set_id == "new-spec"
    assert spec_st.set_id != spec_st.id6
    assert spec_st.order_nn == 1

    # 3. aw releases new --apply populates title, derived mnemonic set_id, and order_nn=1
    r_rel = _bare_records_repo(tmp_path / "rel_repo")
    rc, _out, err = _run_cli_in_repo(
        r_rel,
        [
            "releases",
            "new",
            "--version",
            "2.4.0",
            "--summary",
            "Release summary",
            "--status",
            "planned",
            "--apply",
        ],
        monkeypatch,
    )
    assert rc == 0, err
    rel_st = _single_state(r_rel, "release")
    assert rel_st.title == "Release: 2.4.0"
    assert rel_st.set_id == "release"
    assert rel_st.set_id != rel_st.id6
    assert rel_st.order_nn == 1

    # 4. aw prompts new --apply populates order_nn matching next_order_for_set
    r_prm = _bare_records_repo(tmp_path / "prm_repo")
    rc, _out, err = _run_cli_in_repo(
        r_prm,
        [
            "prompts",
            "new",
            "--slug",
            "first-prompt",
            "--set",
            "demo",
            "--kind",
            "run-once",
            "--status",
            "pending",
            "--summary",
            "First prompt",
            "--date",
            "2026-11-27",
            "--apply",
        ],
        monkeypatch,
    )
    assert rc == 0, err
    prm_st_1 = _single_state(r_prm, "prompt")
    assert prm_st_1.set_id == "demo"
    assert prm_st_1.order_nn == 1

    rc, _out, err = _run_cli_in_repo(
        r_prm,
        [
            "prompts",
            "new",
            "--slug",
            "second-prompt",
            "--set",
            "demo",
            "--kind",
            "run-once",
            "--status",
            "pending",
            "--summary",
            "Second prompt",
            "--date",
            "2026-11-27",
            "--apply",
        ],
        monkeypatch,
    )
    assert rc == 0, err
    prm_ctx = meta.legacy_context(r_prm)
    prm_rows = meta.query(type="prompt", project_context=prm_ctx).rows
    orders = sorted(
        meta.read(r.id6, project_context=prm_ctx).order_nn for r in prm_rows
    )
    assert orders == [1, 2]


@pytest.mark.parametrize("create_empty_aw_home_records", [False, True])
def test_aw_find_bare_repo_returns_all_eight_types_including_research(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    create_empty_aw_home_records: bool,
) -> None:
    """E-03 (85yat-puk16): aw find -p on a bare repo finds all 8 record types without dropping research."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = _bare_records_repo(tmp_path / "bare_find_repo")
    if create_empty_aw_home_records:
        resolved = proj_ctx.resolve_project_context(target_repo=str(repo))
        Path(resolved.logical_roots["records"]).mkdir(parents=True, exist_ok=True)

    rb = RecordBuilder(repo)
    rb.plan(id6="p10001", set="vis", order=1, status="draft")
    rb.spec(id6="s10001", set="vis", order=1, status="draft")
    rb.backlog(id6="b10001", set="vis", order=1, status="open")
    research_path = rb.research(id6="q10001", set="vis", order=1, status="reference")
    rb.release(id6="l10001", set="vis", order=1, status="planned")
    rb.prompt(id6="m10001", set="vis", order=1, status="pending")
    rb.walkthrough(id6="w10001", set="vis", order=1, target_id="p10001")
    rb.review("p10001", set="vis", order=1)

    rc, out, err = _run_cli_in_repo(repo, ["find", "--paths"], monkeypatch)
    assert rc == 0, err
    paths = [line.strip() for line in out.splitlines() if line.strip()]
    assert len(paths) == 8, paths
    assert any(Path(research_path).name in p for p in paths), paths


@pytest.mark.parametrize("create_empty_aw_home_records", [False, True])
def test_status_set_and_check_engine_bare_repo_reads_log_fields_and_dates(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    create_empty_aw_home_records: bool,
) -> None:
    """E-03 (94cay-zoq41): status_set and check_engine read full JSONL log fields on bare repos."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = _bare_records_repo(tmp_path / "bare_meta_repo")
    if create_empty_aw_home_records:
        resolved = proj_ctx.resolve_project_context(target_repo=str(repo))
        Path(resolved.logical_roots["records"]).mkdir(parents=True, exist_ok=True)

    rb = RecordBuilder(repo)
    grad_backlog_path = Path(
        rb.backlog(
            id6="b10001",
            set="bset",
            order=1,
            status="graduated",
            blocks_release="next",
            gate_kind="external",
            gate_ref="ticket-42",
            gate_summary="Wait for upstream",
            history=[
                {
                    "op": "legacy",
                    "line": "- 2026-11-20 graduated (tester): handed off",
                    "observed_day": "2026-11-20",
                }
            ],
        )
    )
    rb.backlog(
        id6="b10002",
        set="bset",
        order=2,
        status="done",
        disposition="done",
        history=[
            {
                "op": "legacy",
                "line": "- 2099-11-22 done (tester): completed",
                "observed_day": "2099-11-22",
            }
        ],
    )
    plan_path = Path(
        rb.plan(
            id6="p10001",
            set="pset",
            order=1,
            status="approved",
            from_backlog="b10001",
            blocks_release="next",
        )
    )
    rb.spec(
        id6="s10001",
        set="sset",
        order=1,
        status="implementing",
        from_backlog="b10001",
        history=[
            {
                "op": "legacy",
                "line": "- 2026-11-21 implementing (tester): started implementation",
                "observed_day": "2026-11-21",
            }
        ],
    )

    # status_set._cached_states_by_path
    by_path = status_set._cached_states_by_path(repo)
    assert grad_backlog_path.resolve() in by_path
    assert plan_path.resolve() in by_path
    assert by_path[grad_backlog_path.resolve()].set_id == "bset"
    assert by_path[plan_path.resolve()].set_id == "pset"

    # status_set._cached_state_for_path (uncached branch)
    uncached_bk = status_set._cached_state_for_path(
        grad_backlog_path, repo, load_fields=True
    )
    assert uncached_bk is not None
    assert uncached_bk.set_id == "bset"
    assert uncached_bk.fields["blocks_release"] == "next"
    assert uncached_bk.fields["gate_summary"] == "Wait for upstream"

    # status_set._cached_state_for_path (scan_cache load_fields branch)
    with selectors.scan_once():
        cached_bk = status_set._cached_state_for_path(
            grad_backlog_path, repo, load_fields=True
        )
        assert cached_bk is not None
        assert cached_bk.set_id == "bset"
        assert cached_bk.fields["blocks_release"] == "next"
        assert cached_bk.fields["gate_summary"] == "Wait for upstream"

    # status_set._state_for_record
    bk_rec = status_set.ArtifactRecord(
        path=grad_backlog_path,
        record_type="backlog",
        id6="b10001",
        set_id=None,
        status="graduated",
        raw_text=grad_backlog_path.read_text(encoding="utf-8"),
    )
    bk_st = status_set._state_for_record(bk_rec, repo_root=repo)
    assert bk_st.set_id == "bset"
    assert bk_st.fields["blocks_release"] == "next"
    assert bk_st.fields["gate_summary"] == "Wait for upstream"

    plan_rec = status_set.ArtifactRecord(
        path=plan_path,
        record_type="plans",
        id6="p10001",
        set_id=None,
        status="approved",
        raw_text=plan_path.read_text(encoding="utf-8"),
    )
    plan_st = status_set._state_for_record(plan_rec, repo_root=repo)
    assert plan_st.set_id == "pset"
    assert plan_st.fields["from_backlog"] == "b10001"
    assert plan_st.fields["blocks_release"] == "next"

    # check_engine._meta_state_for_path and _meta_state_map
    ce_bk_st = check_engine._meta_state_for_path(
        repo, grad_backlog_path, meta_type="backlog"
    )
    assert ce_bk_st is not None
    assert ce_bk_st.set_id == "bset"
    assert ce_bk_st.fields["blocks_release"] == "next"
    assert ce_bk_st.fields["gate_summary"] == "Wait for upstream"

    ce_map = check_engine._meta_state_map(repo, "backlog", load_fields=True)
    assert grad_backlog_path.resolve() in ce_map
    assert ce_map[grad_backlog_path.resolve()].fields["gate_summary"] == (
        "Wait for upstream"
    )

    # check_engine._meta_records_with_fields
    ipd_records = check_engine._meta_records_with_fields(repo, "ipd")
    assert len(ipd_records) == 1
    assert ipd_records[0][1].set_id == "pset"
    assert ipd_records[0][1].fields["from_backlog"] == "b10001"
    assert ipd_records[0][1].fields["blocks_release"] == "next"

    # check_engine.build_graduation_reverse_index
    grad_idx = check_engine.build_graduation_reverse_index(repo)
    linked_ids = {item.id6 for item in grad_idx.get(("backlog", "b10001"), ())}
    assert {"p10001", "s10001"} <= linked_ids

    # check_engine history date readers
    assert (
        check_engine._item_close_date(repo_root=repo, item_id6="b10002") == "20991122"
    )
    assert (
        check_engine._item_graduated_date(repo_root=repo, item_id6="b10001")
        == "20261120"
    )
    assert (
        check_engine._spec_implementing_date(repo_root=repo, spec_id6="s10001")
        == "20261121"
    )


def test_check_engine_history_readers_do_not_create_index_db_in_uninitialized_bare_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03 (F-05): read-only date checks never create stray `.aw/state/index.db` on bare repos."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = _bare_records_repo(tmp_path / "uninit_repo")
    assert not (repo / ".aw" / "state").exists()
    assert not (repo / ".aw" / "records" / "meta").exists()

    assert check_engine._item_close_date(repo_root=repo, item_id6="b99999") is None
    assert check_engine._item_graduated_date(repo_root=repo, item_id6="b99999") is None
    assert (
        check_engine._spec_implementing_date(repo_root=repo, spec_id6="s99999") is None
    )
    assert not (repo / ".aw" / "state" / "index.db").exists()


def test_git_read_at_context_bare_repo_under_git_aw_home_and_agents_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03 (94cay-zoq41): _git_read_at_context resolves in-tree records even if AW_HOME is inside git."""
    outer_git = repo_template.copy_template_repo(tmp_path / "outer_git")
    aw_home = outer_git / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    # Case 1: bare repo with .aw/records/ and absent AW_HOME records dir inside outer_git
    repo = _bare_records_repo(tmp_path / "bare_git_repo")
    ctx = check_engine._git_read_at_context(repo)
    assert (
        Path(ctx.logical_roots["records"]).resolve()
        == (repo / ".aw" / "records").resolve()
    )
    assert getattr(ctx, "target_repo", None) == str(repo.resolve())

    # Case 2: empty AW_HOME records dir exists inside outer_git while in-tree meta/ exists
    resolved = proj_ctx.resolve_project_context(target_repo=str(repo))
    Path(resolved.logical_roots["records"]).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    ctx_empty = check_engine._git_read_at_context(repo)
    assert (
        Path(ctx_empty.logical_roots["records"]).resolve()
        == (repo / ".aw" / "records").resolve()
    )
    assert getattr(ctx_empty, "target_repo", None) == str(repo.resolve())

    # Case 3: legacy .agents/ fallback preserved
    agents_repo = repo_template.copy_template_repo(tmp_path / "agents_repo")
    (agents_repo / ".agents" / "plans").mkdir(parents=True, exist_ok=True)
    ctx_agents = check_engine._git_read_at_context(
        agents_repo, rel_path=".agents/plans/example.md"
    )
    assert (
        Path(ctx_agents.logical_roots["records"]).resolve()
        == (agents_repo / ".agents").resolve()
    )
    assert getattr(ctx_agents, "target_repo", None) == str(agents_repo.resolve())


def test_configured_companion_and_home_layouts_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03: configured `.aw/config/project.json` home and companion layouts remain intact."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    # 1. Home-backed project
    home_repo = repo_template.copy_template_repo(tmp_path / "home_repo")
    (home_repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (home_repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"delivery_mode": "clean-delta", "records_backend": "home"}) + "\n",
        encoding="utf-8",
    )
    home_ctx = proj_ctx.resolve_project_context(target_repo=str(home_repo))
    home_records = Path(home_ctx.logical_roots["records"])
    for sub in ("backlog/open", "research"):
        (home_records / sub).mkdir(parents=True, exist_ok=True)
    # Seed records via artifact_meta directly in the configured home records root
    home_bk = meta.create(
        "hb1001",
        "backlog",
        {
            "status": "open",
            "set": "hset",
            "priority": "high",
            "work_kind": "bug",
            "summary": "Home backlog item",
            "blocks_release": "next",
        },
        "",
        destination="backlog/open/20261127-hset-01-hb1001-home-item.backlog.md",
        dry_run=False,
        project_context=home_ctx,
        actor={"tool": "test"},
    )
    home_bk_path = Path(home_bk["destination"])
    home_rs = meta.create(
        "hr1001",
        "research",
        {
            "created": "20261127",
            "set": "hset",
            "order": 1,
            "topic": ["home"],
            "model": None,
            "research_kind": "research-report",
            "status": "reference",
            "outcome": "informational",
            "summary": "Home research",
            "consumed_by": [],
        },
        "# Home Research\n",
        destination="research/20261127-hset-01-hr1001-home-res.research-report.md",
        dry_run=False,
        project_context=home_ctx,
        actor={"tool": "test"},
    )
    home_rs_path = Path(home_rs["destination"])

    # Even with an unrelated empty in-tree .aw/records dir, configured home layout wins
    (home_repo / ".aw" / "records").mkdir(parents=True, exist_ok=True)

    rc, out, err = _run_cli_in_repo(home_repo, ["find", "--paths"], monkeypatch)
    assert rc == 0, err
    assert home_rs_path.name in out
    assert home_bk_path.name in out

    home_rec = status_set.ArtifactRecord(
        path=home_bk_path,
        record_type="backlog",
        id6="hb1001",
        set_id=None,
        status="open",
        raw_text=home_bk_path.read_text(encoding="utf-8"),
    )
    st_home = status_set._state_for_record(home_rec, repo_root=home_repo)
    assert st_home.set_id == "hset"
    assert st_home.fields["blocks_release"] == "next"

    ce_home = check_engine._meta_state_for_path(
        home_repo, home_bk_path, meta_type="backlog"
    )
    assert ce_home is not None
    assert ce_home.set_id == "hset"
    assert ce_home.fields["blocks_release"] == "next"

    # 2. Companion-backed project (default sibling `<target_repo>.aw`)
    target_repo = repo_template.copy_template_repo(tmp_path / "companion_target_repo")
    comp_repo = repo_template.copy_template_repo(tmp_path / "companion_target_repo.aw")
    for sub in ("records/backlog/open", "records/research"):
        (comp_repo / sub).mkdir(parents=True, exist_ok=True)
    (target_repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (target_repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "delivery_mode": "clean-delta",
                "records_backend": "companion",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    comp_ctx = proj_ctx.resolve_project_context(target_repo=str(target_repo))
    assert (
        Path(comp_ctx.logical_roots["records"]).resolve()
        == (comp_repo / "records").resolve()
    )
    comp_bk = meta.create(
        "cb1001",
        "backlog",
        {
            "status": "open",
            "set": "cset",
            "priority": "medium",
            "work_kind": "chore",
            "summary": "Companion backlog item",
            "blocks_release": "next",
        },
        "",
        destination="backlog/open/20261127-cset-01-cb1001-comp-item.backlog.md",
        dry_run=False,
        project_context=comp_ctx,
        actor={"tool": "test"},
    )
    comp_bk_path = Path(comp_bk["destination"])
    subprocess.run(["git", "add", "-A"], cwd=comp_repo, check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", "seed companion"], cwd=comp_repo, check=True
    )

    rc, out, err = _run_cli_in_repo(target_repo, ["find", "--paths"], monkeypatch)
    assert rc == 0, err
    assert comp_bk_path.name in out

    by_path_comp = status_set._cached_states_by_path(target_repo)
    assert comp_bk_path.resolve() in by_path_comp
    assert by_path_comp[comp_bk_path.resolve()].set_id == "cset"

    ce_comp = check_engine._meta_state_for_path(
        target_repo, comp_bk_path, meta_type="backlog"
    )
    assert ce_comp is not None
    assert ce_comp.set_id == "cset"
    assert ce_comp.fields["blocks_release"] == "next"

    git_ctx_comp = check_engine._git_read_at_context(target_repo)
    assert (
        Path(git_ctx_comp.logical_roots["records"]).resolve()
        == (comp_repo / "records").resolve()
    )


def test_item_close_date_uses_historical_checkpoint_day_not_migration_at(
    tmp_path: Path,
) -> None:
    """Migrated checkpoint/legacy events report historical close dates, not migration `at`."""
    repo = tmp_path / "migrated_close_date"
    repo.mkdir()
    records = repo / ".aw" / "records"
    meta_dir = records / "meta"
    done_dir = records / "backlog" / "done"
    cfg_dir = repo / ".aw" / "config"
    for d in (meta_dir, done_dir, cfg_dir):
        d.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps({"metadata_schema": 2, "release_gate_at_rest_cutover": "2026-09-25"})
        + "\n",
        encoding="utf-8",
    )

    bk_rel = "backlog/done/20260820-demo-01-mg0001-historical-done.backlog.md"
    (records / bk_rel).write_text(
        "---\nid: mg0001\nstatus: done\n---\n\n# Historical item\n",
        encoding="utf-8",
    )
    events = [
        {
            "v": 1,
            "seq": 0,
            "append": 0,
            "at": "2026-12-03T23:51:24Z",
            "actor": {"tool": "aw migrate metadata"},
            "op": "checkpoint",
            "path": bk_rel,
            "fields": {
                "id": "mg0001",
                "type": "backlog",
                "status": "done",
                "set": "demo",
                "priority": "high",
                "work_kind": "bug",
                "blocks_release": "next",
                "filename_date": "2026-08-20",
                "last_history_day": "2026-08-21",
                "short_description": "Historical done item",
            },
        },
        {
            "v": 1,
            "seq": 1,
            "append": 0,
            "at": "2026-12-03T23:51:24Z",
            "actor": {"tool": "aw migrate metadata"},
            "op": "legacy",
            "source": "history",
            "position": 0,
            "observed_day": "2026-08-21",
            "ordering_confidence": "unknown",
            "line": "- 2026-08-21 set (aw backlog): status -> done",
        },
        {
            "v": 1,
            "seq": 2,
            "append": 0,
            "at": "2026-12-03T23:51:24Z",
            "actor": {"tool": "aw migrate metadata"},
            "op": "legacy",
            "source": "sidecar",
            "position": 1,
            "observed_day": "2026-08-20",
            "ordering_confidence": "unknown",
            "line": {
                "actor": "aw backlog",
                "date": "20260820",
                "id6": "mg0001",
                "message": "status -> open",
                "tree": "backlog",
            },
        },
    ]
    (meta_dir / "mg0001.jsonl").write_bytes(
        "".join(meta.encode_event(e) for e in events).encode("utf-8")
    )

    assert (
        check_engine._item_close_date(repo_root=repo, item_id6="mg0001") == "20260821"
    )
    findings = check_engine.check_release_gate_consistency(repo, at_rest=True)
    assert not [
        d for d in findings if d.rule == "check.blocking-item-closed-without-gate"
    ]

    # Also verify meta_cli.render_history_human formats migrated sidecar dict messages cleanly.
    from agent_workflows import meta_cli

    hist_res = meta_cli.show_history(repo, "mg0001")
    rendered = meta_cli.render_history_human(hist_res)
    assert "mg0001" in rendered
    assert "status -> open" in rendered
