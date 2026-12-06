"""Core behavioral tests for post-cutover status_set, selectors, and runner commit log handling (IPD 92ged-kut40)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import check_engine, runner_shared, selectors
from agent_workflows import project_context as proj_ctx
from tests import support
from tests.record_builder import RecordBuilder

pytestmark = pytest.mark.core


def _bare_records_repo(base: Path) -> Path:
    """Create a bare temporary git repository with `.aw/records/` and no `.aw/config/`."""
    repo = support.clone_template_git_repo(base, with_commit=False)
    for sub in (
        "plans/pending",
        "specs/draft",
        "specs/approved",
        "specs/implementing",
        "backlog/open",
        "backlog/graduated",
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
    res = support.run_cli_inproc(argv, cwd=repo, no_color=True)
    return res.returncode, res.stdout, res.stderr


def _git_commit_all(repo: Path, message: str) -> None:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", message], cwd=repo, check=True)


def _head_files(repo: Path) -> set[str]:
    proc = subprocess.run(
        ["git", "show", "--name-only", "--pretty=", "HEAD"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return {line.strip() for line in proc.stdout.splitlines() if line.strip()}


def _status_paths(repo: Path) -> str:
    proc = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def test_backlog_set_done_clears_blocks_release_with_dash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-02 (48giq-nab31): `--blocks-release -` unsets blocks_release so evaluate_blocking_close accepts done."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = _bare_records_repo(tmp_path / "degate_repo")
    rb = RecordBuilder(repo)
    rb.release(id6="rel001", set="rel001", version="1.0.0", status="planned")
    item_path = Path(
        rb.backlog(
            id6="bk2001",
            set="bset",
            status="open",
            priority="high",
            work_kind="bug",
            blocks_release="next",
            summary="Blocking defect to close via de-gating",
        )
    )
    _git_commit_all(repo, "seed blocking backlog item")

    # Closing without de-gating (and without handoff or evidence) must still refuse.
    rc_refused, _out_ref, _err_ref = _run_cli_in_repo(
        repo,
        [
            "backlog",
            "set",
            "done",
            "bk2001",
            "--yes",
            "--no-commit",
            "--message",
            "should refuse",
        ],
        monkeypatch,
    )
    assert rc_refused != 0

    # Same-call de-gating with `--blocks-release -` must clear the field and accept the close.
    rc, out, err = _run_cli_in_repo(
        repo,
        [
            "backlog",
            "set",
            "done",
            "bk2001",
            "--blocks-release",
            "-",
            "--yes",
            "--no-commit",
            "--message",
            "de-gated close",
        ],
        monkeypatch,
    )
    assert rc == 0, f"stdout={out}\nstderr={err}"

    ctx = meta.legacy_context(repo)
    st = meta.read("bk2001", project_context=ctx)
    assert st.status == "done"
    assert (st.fields or {}).get("blocks_release") is None

    done_paths = list((repo / ".aw" / "records" / "backlog" / "done").glob("*bk2001*"))
    assert len(done_paths) == 1
    assert not item_path.exists()
    verdict = check_engine.evaluate_blocking_close(repo, done_paths[0], "done")
    assert verdict.legitimate is True
    assert verdict.path == "DE-GATED"


@pytest.mark.parametrize("create_empty_aw_home_records", [False, True])
def test_selectors_bare_repo_resolves_setid_without_creating_index_db(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    create_empty_aw_home_records: bool,
) -> None:
    """E-03 (70jaq-dev23): bare unregistered repos resolve MATCH_SETID and read_set_membership without index.db."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))
    selectors._record_dirs_cached.cache_clear()

    repo = _bare_records_repo(tmp_path / "bare_selector_repo")
    if create_empty_aw_home_records:
        resolved = proj_ctx.resolve_project_context(target_repo=str(repo))
        Path(resolved.logical_roots["records"]).mkdir(parents=True, exist_ok=True)

    rb = RecordBuilder(repo)
    orch_p = Path(
        rb.plan(
            id6="or4001",
            set="setx41",
            order=0,
            kind="orchestrator",
            status="to-review",
            title="Bare Set Orchestrator",
        )
    )
    ch1_p = Path(
        rb.plan(
            id6="ch4001",
            set="setx41",
            order=1,
            kind="child",
            status="to-review",
            title="Bare Set Child 1",
        )
    )
    ch2_p = Path(
        rb.plan(
            id6="ch4002",
            set="setx41",
            order=2,
            kind="child",
            status="to-review",
            title="Bare Set Child 2",
        )
    )

    index_db = repo / ".aw" / "state" / "index.db"
    if index_db.exists():
        index_db.unlink()

    res = selectors.resolve(repo, "plans", "setx41")
    assert res.kind == selectors.MATCH_SETID
    resolved_paths = {p.resolve() for p in res.paths}
    assert resolved_paths == {orch_p.resolve(), ch1_p.resolve(), ch2_p.resolve()}
    assert not index_db.exists()

    membership = runner_shared.read_set_membership(repo, "setx41")
    assert membership.orchestrator is not None
    assert membership.orchestrator.id6 == "or4001"
    assert {c.id6 for c in membership.children} == {"ch4001", "ch4002"}
    assert not index_db.exists()


@pytest.mark.parametrize("kind", ["spec", "backlog"])
def test_production_commit_helpers_include_companion_meta_logs_and_reject_unrelated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    """E-03 (76mas-fup34): production commit helpers commit companion meta logs and report unrelated files/logs out_of_scope."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = _bare_records_repo(tmp_path / f"prod_{kind}_repo")
    rb = RecordBuilder(repo)
    rb.plan(id6="bs5001", set="pset51", order=1, status="to-review", title="Baseline")
    cont_p = Path(
        rb.plan(
            id6="cn5001",
            set="pset51",
            order=2,
            status="to-review",
            title="Continued Plan",
        )
    )
    _git_commit_all(repo, "baseline plans")

    # Produce a brand-new plan (writes both .ipd.md and meta/nw5001.jsonl)
    new_p = Path(
        rb.plan(
            id6="nw5001",
            set="pset51",
            order=3,
            status="to-review",
            title="Newly Produced Plan",
        )
    )
    # Modify continued plan markdown and its companion meta log
    cont_p.write_text(
        cont_p.read_text(encoding="utf-8") + "\nAdditional detail.\n",
        encoding="utf-8",
    )
    cont_log = repo / ".aw" / "records" / "meta" / "cn5001.jsonl"
    cont_log.write_text(
        cont_log.read_text(encoding="utf-8") + '{"note":"continued"}\n',
        encoding="utf-8",
    )
    # Add an unrelated file, an unrelated meta log, and a `.aw/state/` runtime file
    unrelated = repo / "unrelated_note.txt"
    unrelated.write_text("do not commit\n", encoding="utf-8")
    unrelated_meta = repo / ".aw" / "records" / "meta" / "ot9999.jsonl"
    unrelated_meta.write_text('{"id":"ot9999"}\n', encoding="utf-8")
    state_copy = (
        repo / ".aw" / "state" / "lane-inputs" / "rev-1" / "meta" / "nw5001.jsonl"
    )
    state_copy.parent.mkdir(parents=True, exist_ok=True)
    state_copy.write_text('{"state":"ignored"}\n', encoding="utf-8")

    commit_fn = (
        runner_shared.commit_spec_production_output
        if kind == "spec"
        else runner_shared.commit_backlog_production_output
    )
    sha, committed, out_of_scope = commit_fn(
        repo,
        "sp5001" if kind == "spec" else "bk5001",
        {"bs5001", "cn5001"},
        host_label="agy",
        run_id="run-test-76mas-fup34",
        continued_plan_ids={"cn5001"},
    )

    assert sha is not None
    expected_committed = {
        new_p.relative_to(repo).as_posix(),
        ".aw/records/meta/nw5001.jsonl",
        cont_p.relative_to(repo).as_posix(),
        ".aw/records/meta/cn5001.jsonl",
    }
    assert set(committed) == expected_committed
    assert set(out_of_scope) == {
        "unrelated_note.txt",
        ".aw/records/meta/ot9999.jsonl",
    }

    head_files = _head_files(repo)
    assert expected_committed.issubset(head_files)
    assert "unrelated_note.txt" not in head_files
    assert ".aw/records/meta/ot9999.jsonl" not in head_files
    assert not any(p.startswith(".aw/state/") for p in head_files)

    # Guard: deleted continued meta log must be flagged out_of_scope, not committed.
    cont_log.unlink()
    sha_del, committed_del, oos_del = commit_fn(
        repo,
        "sp5001" if kind == "spec" else "bk5001",
        {"bs5001", "cn5001", "nw5001"},
        host_label="agy",
        run_id="run-test-76mas-fup34",
        continued_plan_ids={"cn5001"},
    )
    assert sha_del is None
    assert committed_del == ()
    assert ".aw/records/meta/cn5001.jsonl" in oos_del


def test_spec_transition_commit_helper_includes_meta_log_and_excludes_state_and_unrelated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03 (76mas-fup34): commit_spec_transition_output commits moved .spec.md + meta/<id6>.jsonl only."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = _bare_records_repo(tmp_path / "trans_spec_repo")
    rb = RecordBuilder(repo)
    spec_path = Path(
        rb.spec(
            id6="sp6001", set="sp6001", status="approved", title="Spec To Transition"
        )
    )
    _git_commit_all(repo, "seed approved spec")

    # Simulate a disposition move (`git mv`) plus companion meta log append.
    dest_path = repo / ".aw" / "records" / "specs" / "implementing" / spec_path.name
    subprocess.run(
        [
            "git",
            "mv",
            spec_path.relative_to(repo).as_posix(),
            dest_path.relative_to(repo).as_posix(),
        ],
        cwd=repo,
        check=True,
    )
    dest_path.write_text(
        dest_path.read_text(encoding="utf-8").replace(
            "status: approved", "status: implementing"
        ),
        encoding="utf-8",
    )
    spec_log = repo / ".aw" / "records" / "meta" / "sp6001.jsonl"
    spec_log.write_text(
        spec_log.read_text(encoding="utf-8")
        + '{"op":"transition","to":"implementing"}\n',
        encoding="utf-8",
    )

    # Plant unrelated file, unrelated meta log, and `.aw/state/lane-inputs/` copies matching spec_id6.
    (repo / "unrelated.txt").write_text("leave uncommitted\n", encoding="utf-8")
    (repo / ".aw" / "records" / "meta" / "ot6999.jsonl").write_text(
        '{"id":"ot6999"}\n', encoding="utf-8"
    )
    state_dir = repo / ".aw" / "state" / "lane-inputs" / "rev-1"
    (state_dir / "meta").mkdir(parents=True, exist_ok=True)
    (state_dir / f"plan-{spec_path.name}").write_text("copy\n", encoding="utf-8")
    (state_dir / "meta" / "sp6001.jsonl").write_text("copy\n", encoding="utf-8")

    sha, committed = runner_shared.commit_spec_transition_output(
        repo,
        "sp6001",
        dest_path,
        run_id="run-test-76mas-fup34",
        host_label="agy",
    )

    assert sha is not None
    assert dest_path.relative_to(repo).as_posix() in committed
    assert ".aw/records/meta/sp6001.jsonl" in committed
    assert "unrelated.txt" not in committed
    assert ".aw/records/meta/ot6999.jsonl" not in committed
    assert not any(p.startswith(".aw/state/") for p in committed)

    head_files = _head_files(repo)
    assert dest_path.relative_to(repo).as_posix() in head_files
    assert ".aw/records/meta/sp6001.jsonl" in head_files
    assert "unrelated.txt" not in head_files
    assert ".aw/records/meta/ot6999.jsonl" not in head_files
    assert not any(p.startswith(".aw/state/") for p in head_files)


def test_backlog_transition_commit_helper_includes_meta_log_and_excludes_state_and_unrelated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E-03 (76mas-fup34): commit_backlog_transition_output commits moved .backlog.md + meta/<id6>.jsonl only."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = _bare_records_repo(tmp_path / "trans_backlog_repo")
    rb = RecordBuilder(repo)
    bk_path = Path(
        rb.backlog(
            id6="bk6001",
            set="bset61",
            status="open",
            priority="high",
            work_kind="bug",
            summary="Backlog item to graduate",
        )
    )
    _git_commit_all(repo, "seed open backlog item")

    dest_path = repo / ".aw" / "records" / "backlog" / "graduated" / bk_path.name
    subprocess.run(
        [
            "git",
            "mv",
            bk_path.relative_to(repo).as_posix(),
            dest_path.relative_to(repo).as_posix(),
        ],
        cwd=repo,
        check=True,
    )
    dest_path.write_text(
        dest_path.read_text(encoding="utf-8").replace(
            "status: open", "status: graduated"
        ),
        encoding="utf-8",
    )
    bk_log = repo / ".aw" / "records" / "meta" / "bk6001.jsonl"
    bk_log.write_text(
        bk_log.read_text(encoding="utf-8") + '{"op":"transition","to":"graduated"}\n',
        encoding="utf-8",
    )

    # Plant unrelated file, unrelated meta log, and `.aw/state/lane-inputs/` copies matching item_id6.
    (repo / "unrelated.txt").write_text("leave uncommitted\n", encoding="utf-8")
    (repo / ".aw" / "records" / "meta" / "ot6888.jsonl").write_text(
        '{"id":"ot6888"}\n', encoding="utf-8"
    )
    state_dir = repo / ".aw" / "state" / "lane-inputs" / "rev-1"
    (state_dir / "meta").mkdir(parents=True, exist_ok=True)
    (state_dir / f"plan-{bk_path.name}").write_text("copy\n", encoding="utf-8")
    (state_dir / "meta" / "bk6001.jsonl").write_text("copy\n", encoding="utf-8")

    sha, committed = runner_shared.commit_backlog_transition_output(
        repo,
        "bk6001",
        status_label="graduated",
        run_id="run-test-76mas-fup34",
        host_label="agy",
    )

    assert sha is not None
    assert dest_path.relative_to(repo).as_posix() in committed
    assert ".aw/records/meta/bk6001.jsonl" in committed
    assert "unrelated.txt" not in committed
    assert ".aw/records/meta/ot6888.jsonl" not in committed
    assert not any(p.startswith(".aw/state/") for p in committed)

    head_files = _head_files(repo)
    assert dest_path.relative_to(repo).as_posix() in head_files
    assert ".aw/records/meta/bk6001.jsonl" in head_files
    assert "unrelated.txt" not in head_files
    assert ".aw/records/meta/ot6888.jsonl" not in head_files
    assert not any(p.startswith(".aw/state/") for p in head_files)
