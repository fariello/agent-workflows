"""CLI tests for `aw migrate` group, bare `aw migrate`, and `chain.pending_migrations`.

Covers IPD 85quk-mut12 E-01, E-02, E-04, E-05 (V-01, V-02, V-05).
All tests use real `git init` repositories under `tmp_path` and assert on CLI outputs,
exit codes, git state, and SHA-256 file bytes.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Dict, Optional, Sequence, Tuple
import pytest

from agent_workflows import cli
from agent_workflows.migrations import chain


def _clean_git_env() -> Dict[str, str]:
    from tests.support import clean_git_env

    env = clean_git_env()
    for key in (
        "GIT_AUTHOR_DATE",
        "GIT_COMMITTER_DATE",
        "GIT_AUTHOR_NAME",
        "GIT_AUTHOR_EMAIL",
        "GIT_COMMITTER_NAME",
        "GIT_COMMITTER_EMAIL",
    ):
        env.pop(key, None)
    return env


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        env=_clean_git_env(),
        capture_output=True,
        text=True,
        check=True,
    )


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "init", str(repo)],
        env=_clean_git_env(),
        capture_output=True,
        text=True,
        check=True,
    )
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "core.autocrlf", "false")
    _git(repo, "config", "gc.auto", "0")
    _git(repo, "config", "gc.autoDetach", "false")
    _git(repo, "config", "maintenance.auto", "false")


def _commit_all(repo: Path, message: str) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


def _tree_sha256(
    root: Path, *, ignore_prefixes: Tuple[str, ...] = (".git/", ".aw/state/")
) -> Dict[str, str]:
    digests: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(rel.startswith(pref) for pref in ignore_prefixes):
            continue
        digests[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return digests


def _run_cli_inproc(
    repo: Path,
    argv: Sequence[str],
    *,
    aw_home: Path,
    stdin_text: Optional[str] = None,
) -> Tuple[int, str, str]:
    old_cwd = os.getcwd()
    old_env = dict(os.environ)
    old_argv = list(sys.argv)
    old_stdin = sys.stdin

    out = io.StringIO()
    err = io.StringIO()
    try:
        os.environ["AW_HOME"] = str(aw_home)
        os.environ["HOME"] = str(aw_home)
        os.environ["USERPROFILE"] = str(aw_home)
        os.environ.pop("HOMEDRIVE", None)
        os.environ.pop("HOMEPATH", None)
        os.environ["XDG_CONFIG_HOME"] = str(aw_home / "xdg")
        os.environ["NO_COLOR"] = "1"
        os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
        os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
        for _gkey in (
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_INDEX_FILE",
            "GIT_COMMON_DIR",
            "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        ):
            os.environ.pop(_gkey, None)
        os.environ.pop("AW_NONINTERACTIVE", None)
        os.environ.pop("CI", None)
        os.chdir(repo)
        sys.argv = ["agent-workflows", *argv]
        if stdin_text is not None:
            sys.stdin = io.StringIO(stdin_text)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = cli.main(list(argv))
            except SystemExit as exc:
                rc = (
                    int(exc.code)
                    if isinstance(exc.code, int)
                    else (1 if exc.code else 0)
                )
        return rc, out.getvalue(), err.getvalue()
    finally:
        sys.stdin = old_stdin
        sys.argv = old_argv
        os.chdir(old_cwd)
        os.environ.clear()
        os.environ.update(old_env)


def _seed_legacy_aw_repo(repo: Path, *, with_sidecar: bool = True) -> None:
    _init_git_repo(repo)
    plan_dir = repo / ".aw" / "records" / "plans" / "pending"
    plan_dir.mkdir(parents=True, exist_ok=True)
    (plan_dir / "20261101-demo-01-ab1234-legacy-plan.ipd.md").write_text(
        "# IPD: Legacy plan\n\n"
        "- Id: ab1234\n"
        "- Status: approved\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Short-Description: Legacy plan\n\n"
        "## Workflow history\n\n"
        "- 2026-11-01 approved (tester): approved\n",
        encoding="utf-8",
    )
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "private-target",
                "role": "target",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (repo / ".aw" / ".gitignore").write_text(
        "/state/\nrecords/history.jsonl\n", encoding="utf-8"
    )
    _commit_all(repo, "seed legacy aw repo")
    if with_sidecar:
        (repo / ".aw" / "records" / "history.jsonl").write_text(
            json.dumps(
                {
                    "date": "2026-11-01",
                    "type": "ipd",
                    "id6": "ab1234",
                    "verb": "set",
                    "status": "approved",
                }
            )
            + "\n",
            encoding="utf-8",
        )


def _seed_legacy_agents_repo(repo: Path) -> None:
    _init_git_repo(repo)
    (repo / ".agents" / "workflows").mkdir(parents=True, exist_ok=True)
    (repo / ".agents" / "workflows" / "index.md").write_text(
        "# workflows\n", encoding="utf-8"
    )
    plans_dir = repo / ".agents" / "plans" / "pending"
    plans_dir.mkdir(parents=True, exist_ok=True)
    (plans_dir / "20261101-demo-01-ab1234-legacy-plan.md").write_text(
        "# IPD: Legacy agents plan\n\n"
        "- Id: ab1234\n"
        "- Status: approved\n"
        "- Set: demo\n"
        "- Order: 1\n"
        "- Short-Description: Legacy agents plan\n\n"
        "## Workflow history\n\n"
        "- 2026-11-01 approved (tester): approved\n",
        encoding="utf-8",
    )
    _commit_all(repo, "seed legacy agents repo")


# --------------------------------------------------------------------------------------
# E-01: aw migrate group, metadata leaf, and layout leaf
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_migrate_help_lists_metadata_and_layout_and_group_flags(
    tmp_path: Path,
) -> None:
    """`aw migrate --help` lists `metadata` and `layout` plus bare-group flags."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    rc, out, _ = _run_cli_inproc(tmp_path, ["migrate", "--help"], aw_home=aw_home)
    assert rc == 0
    assert "metadata" in out
    assert "layout" in out
    assert "[<subcommand>]" in out
    assert "--dry-run" in out
    assert "--apply" in out
    assert "--commit" in out


def test_migrate_layout_status_matches_migrate_layout_status(tmp_path: Path) -> None:
    """`aw migrate layout status` and `aw migrate-layout status` produce identical output."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_agents_repo(repo)

    rc_new, out_new, err_new = _run_cli_inproc(
        repo, ["migrate", "layout", "status"], aw_home=aw_home
    )
    rc_old, out_old, err_old = _run_cli_inproc(
        repo, ["migrate-layout", "status"], aw_home=aw_home
    )
    assert rc_new == rc_old == 0
    assert out_new == out_old
    assert err_new == err_old


def test_migrate_metadata_explicit_leaf_runs_before_cutover(tmp_path: Path) -> None:
    """`aw migrate metadata` executes by default and requires `--dry-run` to preview."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_aw_repo(repo, with_sidecar=True)

    assert chain.CURRENT_METADATA_SCHEMA == 2
    before_tree = _tree_sha256(repo)
    rc_dry, out_dry, _ = _run_cli_inproc(
        repo, ["migrate", "metadata", "--dry-run"], aw_home=aw_home
    )
    assert rc_dry == 0, out_dry
    assert _tree_sha256(repo) == before_tree
    assert "Dry run only" in out_dry

    rc_apply, out_apply, _ = _run_cli_inproc(
        repo, ["migrate", "metadata"], aw_home=aw_home
    )
    assert rc_apply == 0, out_apply
    journal_file = (
        repo / ".aw" / "state" / "durable" / "migrations" / "m0001" / "journal.json"
    )
    assert journal_file.is_file()
    journal_data = json.loads(journal_file.read_text(encoding="utf-8"))
    assert journal_data["status"] == "applied"
    assert not (repo / ".aw" / "records" / "history.jsonl").exists()


# --------------------------------------------------------------------------------------
# E-05: chain.pending_migrations (4 cases)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_pending_migrations_returns_m0001_when_schema_2_and_legacy_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unstamped legacy repo returns [m0001] when CURRENT_METADATA_SCHEMA is 2."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))
    repo = tmp_path / "repo"
    _seed_legacy_aw_repo(repo, with_sidecar=False)

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    pending = chain.pending_migrations(repo)
    assert pending == [chain.MIGRATIONS[0]]


@pytest.mark.core
def test_pending_migrations_returns_empty_when_schema_1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Same legacy repo returns [] when CURRENT_METADATA_SCHEMA is 1."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))
    repo = tmp_path / "repo"
    _seed_legacy_aw_repo(repo, with_sidecar=False)

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 1)
    assert chain.pending_migrations(repo) == []


@pytest.mark.core
def test_pending_migrations_returns_empty_when_stamped_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Repo stamped metadata_schema=2 returns [] even under CURRENT_METADATA_SCHEMA=2."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    chain.write_metadata_schema(repo, 2)

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    assert chain.pending_migrations(repo) == []


@pytest.mark.core
def test_pending_migrations_returns_empty_for_empty_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Empty repo with no legacy records returns [] under CURRENT_METADATA_SCHEMA=2."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))
    repo = tmp_path / "repo"
    _init_git_repo(repo)

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    assert chain.pending_migrations(repo) == []


# --------------------------------------------------------------------------------------
# E-02: bare aw migrate (7 cases)
# --------------------------------------------------------------------------------------


def test_bare_migrate_case1_legacy_layout_and_records_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Case 1: `--dry-run` on legacy .agents/ + legacy records lists layout then metadata with zero tracked changes and no interactive rename prompt."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_agents_repo(repo)

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    monkeypatch.setattr("agent_workflows.term.is_interactive", lambda *a, **kw: True)
    before = _tree_sha256(repo)
    rc, out, _ = _run_cli_inproc(repo, ["migrate", "--dry-run"], aw_home=aw_home)
    after = _tree_sha256(repo)

    assert rc == 0, out
    assert before == after
    assert "Also rename migrated records" not in out
    assert "Dry run only" in out
    assert "layout" in out
    assert "metadata" in out
    assert out.index("layout") < out.index("metadata")


def test_bare_migrate_case2_default_commit_runs_layout_commits_then_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Case 2: bare `aw migrate --commit` executes by default: runs layout, commits its moves, then runs metadata."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_agents_repo(repo)
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    rc, out, _ = _run_cli_inproc(
        repo, ["migrate", "--commit", "--json"], aw_home=aw_home
    )
    assert rc == 0, out
    records = [json.loads(line) for line in out.strip().splitlines() if line.strip()]
    assert [r["step"] for r in records] == ["layout", "metadata"]
    assert all(r["applied"] is True for r in records)

    head_after = _git(repo, "rev-parse", "HEAD").stdout.strip()
    assert head_after != head_before
    assert (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261101-demo-01-ab1234-legacy-plan.md"
    ).is_file()
    journal_file = (
        repo / ".aw" / "state" / "durable" / "migrations" / "m0001" / "journal.json"
    )
    assert journal_file.is_file()
    assert json.loads(journal_file.read_text(encoding="utf-8"))["status"] == "applied"


def test_bare_migrate_case3_without_commit_leaves_uncommitted_and_skips_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Case 3: bare `aw migrate` without `--commit` executes layout, leaves moves uncommitted, and skips metadata."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_agents_repo(repo)
    head_before = _git(repo, "rev-parse", "HEAD").stdout.strip()

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    rc, out, _ = _run_cli_inproc(repo, ["migrate"], aw_home=aw_home)
    assert rc == 1, out
    assert "layout" in out
    assert "aw migrate --commit" in out
    assert "aw commit" in out
    assert _git(repo, "rev-parse", "HEAD").stdout.strip() == head_before
    status_out = _git(repo, "status", "--porcelain", "--", ".aw/records").stdout.strip()
    assert status_out != ""
    assert not (
        repo / ".aw" / "state" / "durable" / "migrations" / "m0001" / "journal.json"
    ).exists()


def test_bare_migrate_case4_aw_only_legacy_records_lists_only_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Case 4: repository with only `.aw/` legacy records lists only metadata on `--dry-run`."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_aw_repo(repo, with_sidecar=False)

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    rc, out, _ = _run_cli_inproc(
        repo, ["migrate", "--dry-run", "--json"], aw_home=aw_home
    )
    assert rc == 0, out
    records = [json.loads(line) for line in out.strip().splitlines() if line.strip()]
    assert [r["step"] for r in records] == ["metadata"]
    assert records[0]["applied"] is False


@pytest.mark.core
def test_bare_migrate_case5_migrated_repo_prints_nothing_to_migrate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Case 5: fully migrated repository prints 'nothing to migrate' and exits 0."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _init_git_repo(repo)
    chain.write_metadata_schema(repo, 2)
    _commit_all(repo, "stamped v2")

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    rc, out, _ = _run_cli_inproc(repo, ["migrate"], aw_home=aw_home)
    assert rc == 0, out
    assert "nothing to migrate" in out.lower()


@pytest.mark.core
def test_bare_migrate_case6_refused_layout_step_does_not_start_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Case 6: when the layout step refuses under bare `aw migrate --commit`, metadata does not start."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_agents_repo(repo)

    # Plant an unknown-owner top-level directory under `.agents/` so layout preflight refuses.
    (repo / ".agents" / "unknown_custom").mkdir(parents=True, exist_ok=True)
    (repo / ".agents" / "unknown_custom" / "stray.md").write_text(
        "# stray\n", encoding="utf-8"
    )
    _commit_all(repo, "add unknown owner under .agents")

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    rc, out, err = _run_cli_inproc(repo, ["migrate", "--commit"], aw_home=aw_home)
    assert rc != 0
    assert "layout" in (out + err).lower()
    assert not (
        repo / ".aw" / "state" / "durable" / "migrations" / "m0001" / "journal.json"
    ).exists()


@pytest.mark.core
def test_bare_migrate_case7_phase_a_constant_1_aw_only_prints_nothing_to_migrate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Case 7: with CURRENT_METADATA_SCHEMA at 1, `.aw/`-only legacy repo prints 'nothing to migrate'."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_aw_repo(repo, with_sidecar=False)

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 1)
    rc, out, _ = _run_cli_inproc(repo, ["migrate"], aw_home=aw_home)
    assert rc == 0, out
    assert "nothing to migrate" in out.lower()


@pytest.mark.core
def test_bare_migrate_ignores_preserved_agents_skills_in_modern_aw_repo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Modern `.aw/` repo with only `.agents/skills/` reports nothing to migrate and mutates zero files."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_aw_repo(repo, with_sidecar=False)
    (repo / ".agents" / "skills" / "demo").mkdir(parents=True, exist_ok=True)
    (repo / ".agents" / "skills" / "demo" / "SKILL.md").write_text(
        "# Demo skill\n", encoding="utf-8"
    )
    (repo / ".aw" / "config" / "config.json").write_text(
        json.dumps({"records_backend": "repository"}, indent=2) + "\n",
        encoding="utf-8",
    )
    _commit_all(repo, "add preserved .agents/skills and config.json")
    before_tree = _tree_sha256(repo)

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 1)
    rc, out, err = _run_cli_inproc(repo, ["migrate", "--agent"], aw_home=aw_home)
    assert rc == 0, err or out
    rec = json.loads(out.strip().splitlines()[-1])
    assert rec["outcome"] == "clean", rec
    assert rec["applied"] is False, rec

    rc_plain, out_plain, err_plain = _run_cli_inproc(repo, ["migrate"], aw_home=aw_home)
    assert rc_plain == 0, err_plain or out_plain
    assert "nothing to migrate" in out_plain.lower()
    assert _tree_sha256(repo) == before_tree
    assert not (
        repo / ".aw" / "state" / "durable" / "migrations" / "switch_receipt.json"
    ).exists()
    assert not (
        repo / ".aw" / "state" / "durable" / "migrations" / "retention_manifest.json"
    ).exists()


@pytest.mark.core
def test_load_tools_migration_fails_closed_when_tools_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Wheel-mode simulation: load_tools_migration raises ToolsMigrationUnavailableError cleanly."""
    import importlib

    real_import = importlib.import_module

    def _blocked_import(name: str, package: str | None = None):
        if name == "tools.migrations.layout_migration":
            raise ModuleNotFoundError("No module named 'tools'", name="tools")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _blocked_import)
    with pytest.raises(chain.ToolsMigrationUnavailableError) as exc_info:
        chain.load_tools_migration("layout_migration")
    assert "layout_migration" in str(exc_info.value)
    assert "tools/migrations/migrate_repo.py" in str(exc_info.value)


# --------------------------------------------------------------------------------------
# IPD 57bad-cow21 E-01 / V-01: interactive human-mode `aw migrate --dry-run`
# --------------------------------------------------------------------------------------


def test_bare_migrate_dry_run_interactive_never_prompts_and_prints_notices(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Interactive human-mode `aw migrate --dry-run` prints DRY RUN banner & zero-files notice and never calls input()."""
    import builtins

    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_agents_repo(repo)

    def _forbid_input(*_args, **_kwargs):
        raise AssertionError("builtins.input must not be called during --dry-run")

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    monkeypatch.setattr("agent_workflows.term.is_interactive", lambda *a, **kw: True)
    monkeypatch.setattr(builtins, "input", _forbid_input)

    before = _tree_sha256(repo)
    rc, out, err = _run_cli_inproc(repo, ["migrate", "--dry-run"], aw_home=aw_home)
    after = _tree_sha256(repo)

    assert rc == 0, err or out
    assert before == after
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""
    assert "DRY RUN" in out
    assert "zero tracked files were modified" in out.lower()
    assert "gitignored m0001 dry-run journal persisted" in out
    assert "temporary scratch/ removed" in out
    assert "Dry run only" in out
    assert "Also rename migrated records" not in out
    assert "Select backend" not in out
    assert "AW Layout Migration Wizard" not in out
    assert out.index("DRY RUN") < out.index("Step 1: layout")
    assert out.index("layout") < out.index("metadata")


def test_bare_migrate_dry_run_aw_only_human_mode_prints_banner_and_notice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Human-mode `aw migrate --dry-run` with only metadata pending prints DRY RUN banner and zero-files notice."""
    import builtins

    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_aw_repo(repo, with_sidecar=False)

    def _forbid_input(*_args, **_kwargs):
        raise AssertionError("builtins.input must not be called during --dry-run")

    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    monkeypatch.setattr("agent_workflows.term.is_interactive", lambda *a, **kw: True)
    monkeypatch.setattr(builtins, "input", _forbid_input)

    before = _tree_sha256(repo)
    rc, out, err = _run_cli_inproc(repo, ["migrate", "--dry-run"], aw_home=aw_home)
    after = _tree_sha256(repo)

    assert rc == 0, err or out
    assert before == after
    assert "DRY RUN" in out
    assert "zero tracked files were modified" in out.lower()
    assert "gitignored m0001 dry-run journal persisted" in out
    assert "temporary scratch/ removed" in out
    assert "Step 1: layout" not in out
    assert "metadata" in out


@pytest.mark.core
def test_migrate_layout_plan_keeps_json_while_preview_renders_human(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`aw migrate-layout plan` keeps JSON output while `_run_migrate_layout` action='preview' renders human preview."""
    import argparse
    import builtins

    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_agents_repo(repo)

    def _forbid_input(*_args, **_kwargs):
        raise AssertionError("builtins.input must not be called during preview/plan")

    monkeypatch.setattr("agent_workflows.term.is_interactive", lambda *a, **kw: True)
    monkeypatch.setattr(builtins, "input", _forbid_input)

    rc_plan, out_plan, err_plan = _run_cli_inproc(
        repo, ["migrate-layout", "plan"], aw_home=aw_home
    )
    assert rc_plan == 0, err_plan or out_plan
    parsed = json.loads(out_plan)
    assert parsed["valid"] is True
    assert "migration_map" in parsed

    preview_stream = io.StringIO()
    preview_term = cli.Term(color=False, stream=preview_stream)
    preview_args = argparse.Namespace(
        action="preview",
        dry_run=True,
        json=False,
        output=None,
        dir=str(repo),
        config=None,
        target_backend=None,
        leftovers=None,
        root=[],
        confirm=False,
        yes=False,
        apply=False,
        rename_to_grammar=False,
        fault_injection=None,
        include_root_paths=False,
    )
    rc_prev = cli._run_migrate_layout(preview_args, preview_term)
    prev_out = preview_stream.getvalue()
    assert rc_prev == 0, prev_out
    assert "AW Layout Migration Plan" in prev_out
    assert "Dry run only" in prev_out
    assert not prev_out.lstrip().startswith("{")


def test_migrate_metadata_agrees_with_pending_migrations_across_output_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`aw migrate metadata` reports not_active / already_migrated without probing hosts across human, --json, and --agent modes."""
    from tools.migrations import m0001_describe, m0001_metadata_v2

    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()

    def _forbid_describe_argv(*_args, **_kwargs):
        raise AssertionError(
            "describe_argv must not be called when m0001 is inactive or already clean"
        )

    monkeypatch.setattr(m0001_describe, "describe_argv", _forbid_describe_argv)

    # Case 1: CURRENT_METADATA_SCHEMA == 1 (pre-cutover) with legacy records -> not_active (exit 0)
    legacy_repo = tmp_path / "legacy_pre_cutover"
    _seed_legacy_aw_repo(legacy_repo, with_sidecar=False)
    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 1)
    assert chain.pending_migrations(legacy_repo) == []

    rc_h, out_h, err_h = _run_cli_inproc(
        legacy_repo, ["migrate", "metadata"], aw_home=aw_home
    )
    assert rc_h == 0, err_h or out_h
    assert (
        "not active" in out_h.lower()
        or "no metadata migration is active" in out_h.lower()
    )

    rc_j, out_j, err_j = _run_cli_inproc(
        legacy_repo, ["migrate", "metadata", "--json"], aw_home=aw_home
    )
    assert rc_j == 0, err_j or out_j
    parsed_j = json.loads(out_j)
    assert parsed_j["status"] == "not_active"
    assert parsed_j["applied"] is False

    rc_a, out_a, err_a = _run_cli_inproc(
        legacy_repo, ["migrate", "metadata", "--agent", "--verbose"], aw_home=aw_home
    )
    assert rc_a == 0, err_a or out_a
    agent_rec = json.loads(out_a.strip().splitlines()[-1])
    assert agent_rec["outcome"] == "ok"
    assert agent_rec["applied"] is False
    assert agent_rec["next"] is None
    assert agent_rec["evidence"][0]["value"]["status"] == "not_active"

    # Case 2: CURRENT_METADATA_SCHEMA == 2, unstamped .aw/ repo with zero legacy records -> already_migrated (exit 0)
    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    clean_repo = tmp_path / "clean_unstamped"
    _init_git_repo(clean_repo)
    (clean_repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (clean_repo / ".aw" / "records" / "plans" / "README.md").write_text(
        "# Plans\n", encoding="utf-8"
    )
    _git(clean_repo, "add", ".")
    _git(clean_repo, "commit", "-q", "-m", "seed clean unstamped aw repo")
    assert chain.read_metadata_schema(clean_repo) is None
    assert chain.pending_migrations(clean_repo) == []

    rc_ch, out_ch, err_ch = _run_cli_inproc(
        clean_repo, ["migrate", "metadata", "--describe-host", "agy"], aw_home=aw_home
    )
    assert rc_ch == 0, err_ch or out_ch
    assert (
        "nothing to migrate" in out_ch.lower() or "no legacy records" in out_ch.lower()
    )

    rc_cj, out_cj, err_cj = _run_cli_inproc(
        clean_repo,
        ["migrate", "metadata", "--json", "--describe-host", "agy"],
        aw_home=aw_home,
    )
    assert rc_cj == 0, err_cj or out_cj
    parsed_cj = json.loads(out_cj)
    assert parsed_cj["status"] == "already_migrated"
    assert parsed_cj["applied"] is False

    rc_ca, out_ca, err_ca = _run_cli_inproc(
        clean_repo,
        ["migrate", "metadata", "--agent", "--verbose", "--describe-host", "agy"],
        aw_home=aw_home,
    )
    assert rc_ca == 0, err_ca or out_ca
    agent_clean = json.loads(out_ca.strip().splitlines()[-1])
    assert agent_clean["outcome"] == "ok"
    assert agent_clean["applied"] is False
    assert agent_clean["next"] is None
    assert agent_clean["evidence"][0]["value"]["status"] == "already_migrated"

    # Case 3: In-progress `applying` journal on an unstamped clean repo must resume rather than short-circuit
    journal_dir = clean_repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
    journal_dir.mkdir(parents=True, exist_ok=True)
    (journal_dir / "journal.json").write_text(
        json.dumps({"status": "applying", "transaction_id": "m0001-crash-test"}) + "\n",
        encoding="utf-8",
    )
    resumed_calls: list[Path] = []

    def _fake_resume(repo_p: Path, *_args, **_kwargs):
        resumed_calls.append(repo_p)
        return {
            "migration_id": "m0001",
            "status": "applied",
            "applied": True,
            "resumed": True,
            "applied_files": [],
            "staged_paths": [],
        }

    monkeypatch.setattr(m0001_metadata_v2, "_resume_applying_journal", _fake_resume)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    res = m0001_metadata_v2.run(
        clean_repo,
        apply=True,
        describer=m0001_describe.Describer(fallback="title"),
    )
    assert res["status"] == "applied"
    assert res["resumed"] is True
    assert resumed_calls == [clean_repo]


# --------------------------------------------------------------------------------------
# IPD 47rom-jep80 E-01 / E-02 (V-01 / V-02 / V-04): switched-authority `.agents/workflows/`
# leftovers in bare `aw migrate` and m0001 dry-run journal persistence notices
# --------------------------------------------------------------------------------------

_CLEANUP_CMD = "aw migrate layout cleanup"
_LEFTOVER_RULE = "migrate.layout-leftovers"
_M0001_JOURNAL = Path(".aw/state/durable/migrations/m0001/journal.json")


def _write_switch_receipt(repo: Path, authority: str = "switched") -> None:
    receipt = repo / ".aw" / "state" / "durable" / "migrations" / "switch_receipt.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(
        json.dumps({"transaction_id": "tx-switched", "authority": authority}) + "\n",
        encoding="utf-8",
    )


def _seed_switched_leftover_repo(repo: Path, *, stamped_v2: bool) -> None:
    """`.aw/` repo whose layout authority switched, with non-empty `.agents/workflows/` leftovers."""
    if stamped_v2:
        _init_git_repo(repo)
        (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / ".gitignore").write_text("/state/\n", encoding="utf-8")
        chain.write_metadata_schema(repo, 2)
    else:
        _seed_legacy_aw_repo(repo, with_sidecar=False)
    (repo / ".aw" / "system").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "system" / "README.md").write_text("# system\n", encoding="utf-8")
    (repo / ".agents" / "workflows").mkdir(parents=True, exist_ok=True)
    (repo / ".agents" / "workflows" / "index.md").write_text(
        "# leftover workflows index\n", encoding="utf-8"
    )
    _commit_all(repo, "seed switched-authority repo with .agents/workflows leftovers")
    _write_switch_receipt(repo)


def _json_lines(out: str) -> list:
    return [json.loads(line) for line in out.strip().splitlines() if line.strip()]


def test_bare_migrate_switched_leftovers_with_pending_m0001_skips_layout_all_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Switched authority + `.agents/workflows/` leftovers + pending m0001: layout skipped, cleanup warning in every mode."""
    from agent_workflows import engine

    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_switched_leftover_repo(repo, stamped_v2=False)
    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    assert engine.detect_split_brain_layout(repo) is True
    before = _tree_sha256(repo)

    # Human dry run.
    rc, out, err = _run_cli_inproc(repo, ["migrate", "--dry-run"], aw_home=aw_home)
    assert rc == 0, err or out
    assert "Step 1: layout" not in out
    assert _CLEANUP_CMD in out
    assert ".agents/workflows/" in out
    assert "Step: metadata (0001" in out
    assert out.index("DRY RUN") < out.index(_CLEANUP_CMD) < out.index("Step: metadata")
    assert "zero tracked files were modified" in out.lower()

    # --json dry run: no layout record, warning and next on the metadata record.
    rc, out, err = _run_cli_inproc(
        repo, ["migrate", "--dry-run", "--json"], aw_home=aw_home
    )
    assert rc == 0, err or out
    records = _json_lines(out)
    assert [r["step"] for r in records] == ["metadata"]
    assert records[0]["next"] == [_CLEANUP_CMD]
    assert len(records[0]["warnings"]) == 1
    assert _CLEANUP_CMD in records[0]["warnings"][0]

    # --agent compact dry run.
    rc, out, err = _run_cli_inproc(
        repo, ["migrate", "--dry-run", "--agent"], aw_home=aw_home
    )
    assert rc == 0, err or out
    recs = _json_lines(out)
    assert all(r.get("step") != "layout" for r in recs)
    final = recs[-1]
    assert final["outcome"] == "preview"
    assert final["next"] == "aw migrate"
    assert final["findings_by_severity"]["warning"] == 1
    assert [d["rule"] for d in final["diagnostics"]] == [_LEFTOVER_RULE]
    assert "detail" not in final["diagnostics"][0]

    # --agent --verbose dry run carries detail and fix.
    rc, out, err = _run_cli_inproc(
        repo, ["migrate", "--dry-run", "--agent", "--verbose"], aw_home=aw_home
    )
    assert rc == 0, err or out
    diag = _json_lines(out)[-1]["diagnostics"][0]
    assert diag["rule"] == _LEFTOVER_RULE
    assert diag["fix"] == _CLEANUP_CMD
    assert diag["severity"] == "warning"
    assert ".agents/workflows/" in diag["detail"]

    assert _tree_sha256(repo) == before
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""
    assert engine.detect_split_brain_layout(repo) is True

    # --agent apply: metadata runs, layout skipped, cleanup is the primary next action.
    rc, out, err = _run_cli_inproc(repo, ["migrate", "--agent"], aw_home=aw_home)
    assert rc == 0, err or out
    recs = _json_lines(out)
    assert [r.get("step") for r in recs[:-1]] == ["metadata"]
    final = recs[-1]
    assert final["outcome"] == "ok"
    assert final["applied"] is True
    assert final["next"] == _CLEANUP_CMD
    assert final["findings_by_severity"]["warning"] == 1
    assert [d["rule"] for d in final["diagnostics"]] == [_LEFTOVER_RULE]
    journal = json.loads((repo / _M0001_JOURNAL).read_text(encoding="utf-8"))
    assert journal["status"] == "applied"
    assert (repo / ".agents" / "workflows" / "index.md").is_file()
    assert engine.detect_split_brain_layout(repo) is True


def test_bare_migrate_switched_leftovers_human_apply_skips_layout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Human-mode bare `aw migrate` apply skips layout, warns, and runs the metadata step."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_switched_leftover_repo(repo, stamped_v2=False)
    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)

    rc, out, err = _run_cli_inproc(repo, ["migrate"], aw_home=aw_home)
    assert rc == 0, err or out
    assert "Step 1: layout" not in out
    assert _CLEANUP_CMD in out
    assert "Step: metadata (0001" in out
    journal = json.loads((repo / _M0001_JOURNAL).read_text(encoding="utf-8"))
    assert journal["status"] == "applied"


def test_bare_migrate_switched_leftovers_at_schema_2_reports_nothing_with_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Switched leftovers with no pending metadata: `nothing to migrate` plus the cleanup warning in every mode."""
    from agent_workflows import engine

    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_switched_leftover_repo(repo, stamped_v2=True)
    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    assert chain.pending_migrations(repo) == []
    assert engine.detect_split_brain_layout(repo) is True
    before = _tree_sha256(repo)

    for argv in (["migrate", "--dry-run"], ["migrate"]):
        rc, out, err = _run_cli_inproc(repo, argv, aw_home=aw_home)
        assert rc == 0, err or out
        assert "nothing to migrate" in out.lower()
        assert _CLEANUP_CMD in out
        assert "Step 1: layout" not in out
        assert out.index(_CLEANUP_CMD) < out.lower().index("nothing to migrate")

        rc, out, err = _run_cli_inproc(repo, [*argv, "--json"], aw_home=aw_home)
        assert rc == 0, err or out
        records = _json_lines(out)
        assert len(records) == 1
        assert records[0]["status"] == "nothing_to_migrate"
        assert records[0]["next"] == [_CLEANUP_CMD]
        assert _CLEANUP_CMD in records[0]["warnings"][0]

        rc, out, err = _run_cli_inproc(repo, [*argv, "--agent"], aw_home=aw_home)
        assert rc == 0, err or out
        final = _json_lines(out)[-1]
        assert final["outcome"] == "clean"
        assert final["next"] == _CLEANUP_CMD
        assert final["findings_by_severity"]["warning"] == 1
        assert [d["rule"] for d in final["diagnostics"]] == [_LEFTOVER_RULE]

        rc, out, err = _run_cli_inproc(
            repo, [*argv, "--agent", "--verbose"], aw_home=aw_home
        )
        assert rc == 0, err or out
        diag = _json_lines(out)[-1]["diagnostics"][0]
        assert diag["fix"] == _CLEANUP_CMD
        assert ".agents/workflows/" in diag["detail"]

    assert _tree_sha256(repo) == before
    assert _git(repo, "status", "--porcelain").stdout.strip() == ""
    assert not (
        repo / ".aw" / "state" / "durable" / "migrations" / "retention_manifest.json"
    ).exists()


def test_bare_migrate_pre_switch_split_brain_and_remaining_records_still_run_layout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pre-switch split-brain (including fail-closed receipts) and switched repos with legacy records still run layout."""
    from agent_workflows import engine

    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)

    def _assert_layout_runs(repo: Path) -> None:
        assert engine.detect_split_brain_layout(repo) is True
        rc, out, err = _run_cli_inproc(repo, ["migrate", "--dry-run"], aw_home=aw_home)
        assert rc == 0, err or out
        assert "Step 1: layout" in out
        assert _CLEANUP_CMD not in out
        rc, out, err = _run_cli_inproc(
            repo, ["migrate", "--dry-run", "--json"], aw_home=aw_home
        )
        assert rc == 0, err or out
        records = _json_lines(out)
        assert records[0]["step"] == "layout"
        assert all("warnings" not in r for r in records)
        assert engine.detect_split_brain_layout(repo) is True

    # Genuine pre-switch split brain: no receipt at all.
    pre_switch = tmp_path / "pre_switch"
    _seed_switched_leftover_repo(pre_switch, stamped_v2=False)
    (
        pre_switch / ".aw" / "state" / "durable" / "migrations" / "switch_receipt.json"
    ).unlink()
    _assert_layout_runs(pre_switch)

    # A receipt that still names legacy authority fails closed to "not switched".
    _write_switch_receipt(pre_switch, authority="legacy")
    _assert_layout_runs(pre_switch)

    # Switched authority but a legacy record tree still remains under `.agents/`.
    remaining = tmp_path / "remaining"
    _seed_switched_leftover_repo(remaining, stamped_v2=False)
    plan_dir = remaining / ".agents" / "plans" / "pending"
    plan_dir.mkdir(parents=True, exist_ok=True)
    (plan_dir / "20261102-demo-02-cd5678-remaining.md").write_text(
        "# IPD: Remaining legacy plan\n\n- Id: cd5678\n- Status: approved\n",
        encoding="utf-8",
    )
    _commit_all(remaining, "add remaining legacy record")
    _assert_layout_runs(remaining)


def test_m0001_dry_run_keeps_tracked_tree_persists_journal_and_reports_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`aw migrate metadata --dry-run` and `aw migrate --dry-run` modify zero tracked files, keep journal.json, remove scratch/."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "repo"
    _seed_legacy_aw_repo(repo, with_sidecar=False)
    monkeypatch.setattr(chain, "CURRENT_METADATA_SCHEMA", 2)
    journal_dir = repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
    before = _tree_sha256(repo)

    for argv in (["migrate", "metadata", "--dry-run"], ["migrate", "--dry-run"]):
        rc, out, err = _run_cli_inproc(repo, argv, aw_home=aw_home)
        assert rc == 0, err or out
        assert _git(repo, "status", "--porcelain").stdout.strip() == ""
        assert _tree_sha256(repo) == before
        assert not (journal_dir / "scratch").exists()
        journal = json.loads((journal_dir / "journal.json").read_text(encoding="utf-8"))
        assert journal["status"] == "dry_run"
        assert "Dry run only" in out
        assert "zero tracked files were modified" in out.lower()
        assert (
            "gitignored dry-run journal persisted at "
            ".aw/state/durable/migrations/m0001/journal.json" in out
        )
        assert "temporary scratch/ removed" in out
        assert str(aw_home) not in out
        assert str(tmp_path) not in out
        assert "no files changed" not in out

    # Bare `aw migrate --dry-run` closing notice names the m0001 journal.
    assert "DRY RUN complete: zero tracked files were modified" in out
    assert "gitignored m0001 dry-run journal persisted" in out


@pytest.mark.core
def test_print_metadata_report_falls_back_when_journal_outside_repo(
    tmp_path: Path,
) -> None:
    """A journal path outside the repo (or no repo_path) renders the `<state_durable>` placeholder, never an absolute path."""
    outside = tmp_path / "elsewhere" / "journal.json"
    repo = tmp_path / "repo"
    repo.mkdir()
    for kwargs in ({"repo_path": repo}, {}):
        stream = io.StringIO()
        term = cli.Term(color=False, stream=stream)
        cli._print_metadata_migration_report(
            term,
            {"status": "dry_run", "journal_path": str(outside)},
            apply_mode=False,
            **kwargs,
        )
        text = stream.getvalue()
        assert "<state_durable>/migrations/m0001/journal.json" in text
        assert str(tmp_path) not in text
        assert "zero tracked files were modified" in text
