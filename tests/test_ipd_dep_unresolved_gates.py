"""Behavioral tests for Item-Dependencies `unresolved` visibility, gates, and batching.

Covers:
1. `aw ipd set to-review` (and reviewed/approved/auto-approved) refuses plans with
   `Item-Dependencies: unresolved` and accepts `--dependencies none` inline; also refuses
   invalid or dangling `--dependencies` values.
2. `aw ipd scaffold --dependencies none` initializes a plan with `item_dependencies: none`
   and refuses invalid `--dependencies` values.
3. `aw ipd lint` displays `check.ipd-dependency-unresolved` as a visible advisory on `draft`
   plans (never a blank `advisory` label) and blocks (exit 1) on non-`draft` plans
   (`to-review`, `reviewed`, `approved`, `auto-approved`).
4. `aw ipd coverage` refuses an orchestrator whose own `Item-Dependencies` is `unresolved`,
   and refuses when a non-draft child has `Item-Dependencies: unresolved`.
5. `aw ipd dependencies set` supports comma-separated selectors (`id1,id2 none`),
   `--edges <val> id1 id2 ...`, single batched path-scoped commits, and `--no-commit`;
   `aw ipd dependencies remove` supports `--no-commit` and single batched commits.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from agent_workflows import artifact_meta, cli, project_context, status_set


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "metadata_schema": 2,
                "dependency_schema_cutover": {"date": "20260101"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    _git(repo, "add", ".aw/config/project.json")
    _git(repo, "commit", "-m", "init repo")


def _run_cli(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> tuple[int, str, str]:
    try:
        rc = cli.main(argv)
    except SystemExit as exc:
        rc = exc.code if isinstance(exc.code, int) else 1
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _commit_all(repo: Path, msg: str) -> None:
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", msg)


def _commit_count(repo: Path) -> int:
    return int(_git(repo, "rev-list", "--count", "HEAD"))


def _write_plan(
    repo: Path,
    *,
    id6: str,
    setid: str = "depset",
    order: int = 1,
    status: str = "draft",
    item_dependencies: str = "unresolved",
    plan_role: str | None = None,
    scope_paths: str = "src/app.py",
    extra_body: str = "",
) -> Path:
    slug = f"plan-{id6}"
    fname = f"20261231-{setid}-{order:02d}-{id6}-{slug}.ipd.md"
    path = repo / ".aw" / "records" / "plans" / "pending" / fname
    body = f"""# Plan {id6}

## Objective

Verify dependency resolution behavior for {id6}.

## Execution items

- **E-01:** Implement change.
  - Files: `src/app.py`
  - Change: update handler.
  - Expected outcome: works as specified.

## Validation items

- **V-01:** Verify E-01.
  - Evidence type: command output
  - Test or command: `true`
  - Pass criteria: exits 0.
{extra_body}
"""
    fields: dict[str, object] = {
        "status": status,
        "title": f"Plan {id6}",
        "work_kind": "bug",
        "priority": "medium",
        "scope_paths": scope_paths,
        "item_dependencies": item_dependencies,
        "author": "test",
        "highest_e_allocated": "01",
    }
    if plan_role is not None:
        fields["plan_role"] = plan_role
    ctx = project_context.resolve_project_context(target_repo=str(repo))
    artifact_meta.create(
        id6,
        "ipd",
        fields,
        body,
        destination=path,
        project_context=ctx,
    )
    return path


def _stored_deps(repo: Path, id6: str) -> str | None:
    ctx = project_context.resolve_project_context(target_repo=str(repo))
    st = artifact_meta.read(id6, project_context=ctx)
    return status_set.read_item_dependencies_value(st)


def test_ipd_set_to_review_refuses_unresolved_and_accepts_inline_dependencies(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = tmp_path / "repo"
    _init_git_repo(repo)
    _write_plan(repo, id6="aaa111", status="draft", item_dependencies="unresolved")
    _commit_all(repo, "add draft plan")

    # Refuses without resolving Item-Dependencies.
    rc, out, err = _run_cli(
        [
            "ipd",
            "set",
            "to-review",
            "aaa111",
            "--dir",
            str(repo),
            "--no-commit",
            "--yes",
        ],
        capsys,
    )
    combined = out + err
    assert rc != 0
    assert "check.ipd-dependency-unresolved" in combined
    assert "aw ipd dependencies set aaa111" in combined
    assert _stored_deps(repo, "aaa111") == "unresolved"

    # Refuses dangling inline --dependencies.
    rc, out, err = _run_cli(
        [
            "ipd",
            "set",
            "to-review",
            "aaa111",
            "--dependencies",
            "executed:zzz999",
            "--dir",
            str(repo),
            "--no-commit",
            "--yes",
        ],
        capsys,
    )
    assert rc != 0
    assert "zzz999" in (out + err)
    assert _stored_deps(repo, "aaa111") == "unresolved"

    # Succeeds with inline --dependencies none.
    rc, out, err = _run_cli(
        [
            "ipd",
            "set",
            "to-review",
            "aaa111",
            "--dependencies",
            "none",
            "--dir",
            str(repo),
            "--no-commit",
            "--yes",
        ],
        capsys,
    )
    assert rc == 0, f"{out}\n{err}"
    assert _stored_deps(repo, "aaa111") == "none"


def test_ipd_scaffold_supports_dependencies_flag(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = tmp_path / "repo"
    _init_git_repo(repo)
    monkeypatch.chdir(repo)

    rc, out, err = _run_cli(
        [
            "ipd",
            "scaffold",
            "--set",
            "scaffdep",
            "--order",
            "1",
            "--plan-role",
            "child",
            "--title",
            "Scaffold with deps",
            "--priority",
            "medium",
            "--work-kind",
            "bug",
            "--author",
            "test",
            "--dependencies",
            "not-an-edge",
            "--apply",
        ],
        capsys,
    )
    assert rc != 0
    assert "invalid --dependencies" in (out + err)

    rc, out, err = _run_cli(
        [
            "ipd",
            "scaffold",
            "--set",
            "scaffdep",
            "--order",
            "1",
            "--plan-role",
            "child",
            "--title",
            "Scaffold with deps",
            "--priority",
            "medium",
            "--work-kind",
            "bug",
            "--author",
            "test",
            "--dependencies",
            "none",
            "--apply",
        ],
        capsys,
    )
    assert rc == 0, f"{out}\n{err}"
    created = list((repo / ".aw" / "records" / "plans" / "pending").glob("*.ipd.md"))
    assert len(created) == 1
    created_id = created[0].name.split("-")[3]
    ctx = project_context.resolve_project_context(target_repo=str(repo))
    st = artifact_meta.read(created_id, project_context=ctx)
    assert status_set.read_item_dependencies_value(st) == "none"


def test_ipd_lint_shows_unresolved_on_draft_and_blocks_on_to_review(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = tmp_path / "repo"
    _init_git_repo(repo)
    draft_path = _write_plan(
        repo,
        id6="bbb111",
        order=1,
        status="draft",
        plan_role="child",
        item_dependencies="unresolved",
    )
    review_path = _write_plan(
        repo,
        id6="bbb222",
        order=2,
        status="to-review",
        plan_role="child",
        item_dependencies="unresolved",
    )
    _commit_all(repo, "add plans for lint")
    monkeypatch.chdir(repo)

    rc_draft, out_draft, err_draft = _run_cli(["ipd", "lint", str(draft_path)], capsys)
    draft_text = out_draft + err_draft
    assert "advisory: check.ipd-dependency-unresolved:" in draft_text
    assert "! check.ipd-dependency-unresolved:" not in draft_text
    assert "aw ipd dependencies set" in draft_text

    rc_rev, out_rev, err_rev = _run_cli(["ipd", "lint", str(review_path)], capsys)
    rev_text = out_rev + err_rev
    assert rc_rev == 1, rev_text
    assert "! check.ipd-dependency-unresolved:" in rev_text


def test_ipd_coverage_refuses_unresolved_orchestrator_and_child(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = tmp_path / "repo"
    _init_git_repo(repo)
    orch_path = _write_plan(
        repo,
        id6="ccc000",
        setid="covset",
        order=0,
        status="to-review",
        plan_role="orchestrator",
        item_dependencies="unresolved",
        extra_body="""
## Child IPDs, sequence, and dependencies

| Order | Id | Status | Plan | Depends on |
|---|---|---|---|---|
| 01 | `ccc111` | `to-review` | `20261231-covset-01-ccc111-plan-ccc111.ipd.md` | none |
""",
    )
    _write_plan(
        repo,
        id6="ccc111",
        setid="covset",
        order=1,
        status="to-review",
        plan_role="child",
        item_dependencies="unresolved",
    )
    _commit_all(repo, "add orchestrator and child")
    monkeypatch.chdir(repo)

    from agent_workflows import orchestrator_readiness

    res = orchestrator_readiness.review_readiness(repo, orch_path, ask=False)
    assert not res.ready
    rendered = "\n".join(
        f"{f.code} {f.subject}: {f.detail} ({f.remedy})" for f in res.findings
    )
    assert "check.ipd-dependency-unresolved" in rendered
    assert "ccc000" in rendered
    assert "ccc111" in rendered


def test_ipd_dependencies_set_multi_select_batched_commit_and_no_commit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = tmp_path / "repo"
    _init_git_repo(repo)
    _write_plan(
        repo, id6="ddd111", setid="batset", order=1, item_dependencies="unresolved"
    )
    _write_plan(
        repo, id6="ddd222", setid="batset", order=2, item_dependencies="unresolved"
    )
    _write_plan(
        repo, id6="ddd333", setid="batset", order=3, item_dependencies="unresolved"
    )
    _write_plan(
        repo, id6="ddd444", setid="batset", order=4, item_dependencies="unresolved"
    )
    _commit_all(repo, "add batch plans")

    base_commits = _commit_count(repo)

    # Comma-separated selectors commit both plans in ONE commit.
    rc, out, err = _run_cli(
        ["ipd", "dependencies", "set", "ddd111,ddd222", "none", "--dir", str(repo)],
        capsys,
    )
    assert rc == 0, f"{out}\n{err}"
    assert _stored_deps(repo, "ddd111") == "none"
    assert _stored_deps(repo, "ddd222") == "none"
    assert _stored_deps(repo, "ddd333") == "unresolved"
    assert _commit_count(repo) == base_commits + 1

    # --no-commit leaves commit count unchanged.
    rc, out, err = _run_cli(
        [
            "ipd",
            "dependencies",
            "set",
            "--edges",
            "executed:ddd111",
            "ddd333",
            "ddd444",
            "--dir",
            str(repo),
            "--no-commit",
        ],
        capsys,
    )
    assert rc == 0, f"{out}\n{err}"
    assert _stored_deps(repo, "ddd333") == "executed:ddd111"
    assert _stored_deps(repo, "ddd444") == "executed:ddd111"
    assert _commit_count(repo) == base_commits + 1

    # Remove across the whole Set creates ONE batched commit.
    _commit_all(repo, "save no-commit edits")
    pre_rm_commits = _commit_count(repo)
    rc, out, err = _run_cli(
        [
            "ipd",
            "dependencies",
            "remove",
            "batset",
            "executed:ddd111",
            "--if-present",
            "--dir",
            str(repo),
        ],
        capsys,
    )
    assert rc == 0, f"{out}\n{err}"
    assert _stored_deps(repo, "ddd333") == "none"
    assert _stored_deps(repo, "ddd444") == "none"
    assert _commit_count(repo) == pre_rm_commits + 1
