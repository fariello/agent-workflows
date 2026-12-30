"""Behavioral tests for install auto-registration, federation config setters, and aw project list/peers (IPD 70qiz-veg50)."""

from __future__ import annotations

import builtins
import io
import json
import os
from pathlib import Path
import re
import subprocess
from typing import Any, List, Tuple

import pytest

from agent_workflows import cli
from agent_workflows import config
from agent_workflows import engine
from agent_workflows import install_wizard
from agent_workflows import project_context
from agent_workflows import project_registry
from agent_workflows.term import Term
from tests import support


# --------------------------------------------------------------------------------------
# Test helpers
# --------------------------------------------------------------------------------------


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.setdefault("GIT_AUTHOR_NAME", "Test User")
    env.setdefault("GIT_AUTHOR_EMAIL", "test@example.com")
    env.setdefault("GIT_COMMITTER_NAME", "Test User")
    env.setdefault("GIT_COMMITTER_EMAIL", "test@example.com")
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )


def _init_git_repo(repo: Path, *, default_branch: str = "main") -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", default_branch)
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "README.md").write_text(f"# {repo.name}\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-q", "-m", "initial commit")
    return repo


def _isolate_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Tuple[Path, Path]:
    aw_home = tmp_path / "aw-home"
    aw_home.mkdir(parents=True, exist_ok=True)
    cfg_dir = tmp_path / "aw-config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    monkeypatch.setenv("NO_COLOR", "1")
    return aw_home, cfg_dir


def _run_cli(
    argv: List[str], capsys: pytest.CaptureFixture[str]
) -> Tuple[int, str, str]:
    rc = cli.main(argv)
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _make_minimal_aw_project(
    repo: Path,
    *,
    federation_block: dict[str, Any] | None = None,
    preset: str = "private-target",
    records_backend: str = "repository",
    delivery_mode: str = "tracked",
    commit: bool = True,
) -> Path:
    """Create a real git-backed AW project without running full bundle copy (fast for CLI tests)."""
    _init_git_repo(repo)
    pls, gps, _, _, _ = install_wizard.get_preset_defaults(preset)
    if records_backend == "repository-untracked":
        pls["records"] = "target-ignored"
        gps["records"] = "ignored"
    if records_backend == "home":
        pls["records"] = "home-untracked"
        gps["records"] = "untracked"
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {
        "schema_version": 2,
        "preset": preset,
        "role": "target",
        "placements": pls,
        "git_policies": gps,
        "enabled_hosts": ["opencode", "claude", "antigravity"],
        "non_secret_consent": {},
        "delivery_mode": delivery_mode,
        "records_backend": records_backend,
    }
    if federation_block is not None:
        data["federation"] = federation_block
    (cfg_dir / "project.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf-8"
    )
    if commit:
        _git(repo, "add", ".aw")
        _git(repo, "commit", "-q", "-m", "add aw config")
    return repo


def _assert_no_absolute_paths(text: str, forbidden_substrings: List[str]) -> None:
    """Assert that ``text`` contains zero local absolute filesystem paths (D10)."""
    for bad in forbidden_substrings:
        if bad:
            assert (
                bad not in text
            ), f"Forbidden path leaked into --public output: {bad!r}\n{text}"
    assert not re.search(
        r"(?<![A-Za-z0-9._-])/(?:tmp|var|home|Users|mnt|opt|etc|private)/",
        text,
    ), f"POSIX absolute path leaked into --public output:\n{text}"
    assert not re.search(
        r"[A-Za-z]:[\\/]", text
    ), f"Windows absolute path leaked into --public output:\n{text}"


# --------------------------------------------------------------------------------------
# V-01: Install wizard & engine auto-registration, unwritable AW_HOME, backend guards
# --------------------------------------------------------------------------------------


def test_install_register_auto_and_no_auto_derive_and_no_register(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fresh install writes registry.json (without auto-deriving federation.name), supports --name and register=False."""
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    source_root = engine.resolve_source_root(None)

    # 1. Direct install_into_repo without federation_name registers project with federation_name=None (D4)
    repo_unnamed = _init_git_repo(tmp_path / "repo-unnamed")
    res1 = engine.install_into_repo(repo_unnamed, source_root, yes=True, no_color=True)
    assert res1["warnings"] == []
    reg_path = Path(project_registry.get_registry_path(str(aw_home)))
    assert reg_path.is_file()
    reg_data = project_registry.load_registry(str(reg_path))
    assert len(reg_data["projects"]) == 1
    entry1 = next(iter(reg_data["projects"].values()))
    assert entry1["federation_name"] is None
    assert repo_unnamed.resolve().as_posix() in [
        Path(p).as_posix() for p in entry1["target_paths"]
    ]

    # Tracked project.json must not have an auto-derived federation block
    proj1 = json.loads(
        (repo_unnamed / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    assert "federation" not in proj1

    # 2. Direct install_into_repo with federation_name writes project.json and registers it idempotently
    repo_named = _init_git_repo(tmp_path / "repo-named")
    res2 = engine.install_into_repo(
        repo_named,
        source_root,
        yes=True,
        no_color=True,
        federation_name="alpha-core",
    )
    assert res2["warnings"] == []
    proj2 = json.loads(
        (repo_named / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    assert proj2["federation"]["name"] == "alpha-core"
    infos = project_registry.list_registered_projects(aw_home=str(aw_home))
    by_fed = {i.entry.federation_name: i for i in infos}
    assert "alpha-core" in by_fed

    # Idempotent re-run preserves existing peers and does not duplicate registry entries
    proj2["federation"]["peers"] = ["beta"]
    (repo_named / ".aw" / "config" / "project.json").write_text(
        json.dumps(proj2, indent=2) + "\n", encoding="utf-8"
    )
    res2_again = engine.install_into_repo(
        repo_named,
        source_root,
        yes=True,
        no_color=True,
        federation_name="alpha-core",
    )
    assert res2_again["warnings"] == []
    proj2_after = json.loads(
        (repo_named / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    assert proj2_after["federation"] == {"name": "alpha-core", "peers": ["beta"]}
    assert len(project_registry.list_registered_projects(aw_home=str(aw_home))) == 2

    # 3. register=False writes nothing to registry.json
    repo_scratch = _init_git_repo(tmp_path / "repo-scratch")
    res3 = engine.install_into_repo(
        repo_scratch,
        source_root,
        yes=True,
        no_color=True,
        register=False,
    )
    assert res3["warnings"] == []
    all_paths = [
        tp
        for info in project_registry.list_registered_projects(aw_home=str(aw_home))
        for tp in info.entry.target_paths
    ]
    assert str(repo_scratch.resolve()) not in all_paths


def test_install_register_interactive_wizard_federation_name_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Interactive wizard may suggest directory name, writes explicit entry, and leaves blank as None (D4)."""
    _isolate_env(monkeypatch, tmp_path)
    term = Term(color=False, stream=io.StringIO())

    # Blank response -> federation_name stays None (never auto-derived)
    repo_blank = _init_git_repo(tmp_path / "My_Project")
    answers_blank = iter(["1", "private", ""])
    prompts_seen: List[str] = []

    def _fake_input_blank(prompt: str = "") -> str:
        prompts_seen.append(prompt)
        return next(answers_blank)

    monkeypatch.setattr(builtins, "input", _fake_input_blank)
    pol_blank = install_wizard.collect_policy_interactive(
        term=term,
        repo_path=str(repo_blank),
        interactive=True,
    )
    assert pol_blank.federation_name is None
    assert any("my-project" in p for p in prompts_seen)

    # Explicit interactive entry -> stored and persisted
    repo_entered = _init_git_repo(tmp_path / "AnotherRepo")
    answers_named = iter(["1", "private", "custom-fed"])
    monkeypatch.setattr(builtins, "input", lambda _p="": next(answers_named))
    pol_named = install_wizard.collect_policy_interactive(
        term=term,
        repo_path=str(repo_entered),
        interactive=True,
    )
    assert pol_named.federation_name == "custom-fed"
    install_wizard.persist_project_policy(str(repo_entered), pol_named)
    written = json.loads(
        (repo_entered / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    assert written["federation"]["name"] == "custom-fed"


def test_unwritable_home_warns_and_succeeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unwritable AW_HOME records a warning naming 'aw project attach' and still succeeds (acceptance step 7)."""
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    # Block AW_HOME/config by placing a regular file there (triggers OSError even if root)
    (aw_home / "config").write_text("not a directory\n", encoding="utf-8")

    repo = _init_git_repo(tmp_path / "unwritable-target")
    source_root = engine.resolve_source_root(None)
    res = engine.install_into_repo(
        repo,
        source_root,
        yes=True,
        no_color=True,
        federation_name="alpha",
    )
    assert res["warnings"], "Expected registration warning when AW_HOME is unwritable"
    assert any("aw project attach" in w for w in res["warnings"])
    assert (repo / ".aw" / "config" / "project.json").is_file()


@pytest.mark.core
def test_unsupported_backend_install_wizard_and_cli_fail_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """--name with companion, home, or repository-untracked fails closed before writing files (D8(b), step 16)."""
    _isolate_env(monkeypatch, tmp_path)
    term = Term(color=False, stream=io.StringIO())

    cases = [
        (
            "companion",
            {
                "explicit_preset": "public-target-private-companion",
                "explicit_companion": str(tmp_path / "comp-dir"),
            },
            [
                "install",
                "--preset",
                "public-target-private-companion",
                "--name",
                "alpha",
                "--yes",
            ],
        ),
        (
            "home",
            {
                "explicit_preset": "local-only",
                "explicit_backend": "home",
            },
            [
                "install",
                "--preset",
                "local-only",
                "--records-backend",
                "home",
                "--name",
                "alpha",
                "--yes",
            ],
        ),
        (
            "repository-untracked",
            {
                "explicit_preset": "private-target",
                "explicit_backend": "repository-untracked",
            },
            [
                "install",
                "--preset",
                "private-target",
                "--records-backend",
                "repository-untracked",
                "--name",
                "alpha",
                "--yes",
            ],
        ),
    ]

    for expected_backend, wizard_kwargs, cli_prefix in cases:
        repo = _init_git_repo(tmp_path / f"unsup-{expected_backend}")
        with pytest.raises(install_wizard.InvalidPolicyError) as exc_info:
            install_wizard.collect_policy_interactive(
                term=term,
                repo_path=str(repo),
                assume_yes=True,
                explicit_federation_name="alpha",
                **wizard_kwargs,
            )
        assert f"federation-unsupported-backend:{expected_backend}" in str(
            exc_info.value
        )
        # No .aw directory written before refusal
        assert not (repo / ".aw").exists()

        # Verify through CLI as well
        rc, out, err = _run_cli([*cli_prefix, str(repo)], capsys)
        assert rc != 0
        combined = out + err
        assert f"federation-unsupported-backend:{expected_backend}" in combined
        assert not (repo / ".aw").exists()


# --------------------------------------------------------------------------------------
# V-02: CLI install --name, --no-register, install more/all refusal, _install_one warnings
# --------------------------------------------------------------------------------------


def test_install_cli_flags_name_and_no_register(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """aw install --name writes federation.name + registers; --no-register skips registration."""
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)

    # 1. aw install --name alpha --yes writes federation.name and registers alpha
    repo_alpha = _init_git_repo(tmp_path / "cli-alpha")
    rc, out, err = _run_cli(
        ["install", "--name", "alpha", "--yes", str(repo_alpha)], capsys
    )
    assert rc == 0, f"install --name failed: {out}\n{err}"
    proj_alpha = json.loads(
        (repo_alpha / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    assert proj_alpha["federation"]["name"] == "alpha"
    infos = project_registry.list_registered_projects(aw_home=str(aw_home))
    assert any(i.entry.federation_name == "alpha" for i in infos)

    # 2. aw install --no-register --yes installs without writing to registry.json
    repo_noreg = _init_git_repo(tmp_path / "cli-noreg")
    rc, out, err = _run_cli(
        ["install", "--no-register", "--yes", str(repo_noreg)], capsys
    )
    assert rc == 0, f"install --no-register failed: {out}\n{err}"
    infos_after = project_registry.list_registered_projects(aw_home=str(aw_home))
    all_paths = [tp for i in infos_after for tp in i.entry.target_paths]
    assert str(repo_noreg.resolve()) not in all_paths


def test_install_cli_flags_refusals_and_unwritable_warning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """aw install more/all/multi-repo --name refusals, and unwritable AW_HOME warning via _install_one."""
    _isolate_env(monkeypatch, tmp_path)

    # 1. aw install more --name alpha and --no-register fail cleanly
    rc, out, err = _run_cli(["install", "more", "--name", "alpha"], capsys)
    assert rc != 0
    assert "--name" in (out + err)

    rc, out, err = _run_cli(["install", "more", "--no-register"], capsys)
    assert rc != 0
    assert "--no-register" in (out + err)

    # 2. aw install all --name alpha and multi-repo --name alpha fail cleanly (D4)
    rc, out, err = _run_cli(["install", "all", "--name", "alpha", "--yes"], capsys)
    assert rc != 0
    assert "--name" in (out + err)

    repo_m1 = _init_git_repo(tmp_path / "multi-1")
    repo_m2 = _init_git_repo(tmp_path / "multi-2")
    rc, out, err = _run_cli(
        ["install", "--name", "dup", "--yes", str(repo_m1), str(repo_m2)], capsys
    )
    assert rc != 0
    assert "--name" in (out + err)

    # 3. Unwritable AW_HOME surfaces warning naming `aw project attach` via _install_one while exiting 0
    bad_home = tmp_path / "bad-aw-home"
    bad_home.mkdir()
    (bad_home / "config").write_text("file-blocking-dir\n", encoding="utf-8")
    monkeypatch.setenv("AW_HOME", str(bad_home))

    repo_warn = _init_git_repo(tmp_path / "cli-warn")
    rc, out, err = _run_cli(
        ["install", "--name", "gamma", "--yes", str(repo_warn)], capsys
    )
    assert rc == 0, f"Expected exit 0 despite unwritable AW_HOME: {out}\n{err}"
    assert "aw project attach" in (out + err)


# --------------------------------------------------------------------------------------
# V-03: Project federation config setters (aw config set/get/show/add/remove/is/unset)
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_config_federation_crud_guards_registry_sync_and_user_isolation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """aw config handles federation.name/peers/ref/paths with D4/D8(b) guards and isolates user config."""
    aw_home, cfg_dir = _isolate_env(monkeypatch, tmp_path)
    repo = _make_minimal_aw_project(tmp_path / "cfg-repo")

    # D4: setting peers/ref or adding peers before federation.name is refused
    for argv in (
        ["config", "set", "--dir", str(repo), "federation.peers", "alpha,beta"],
        ["config", "add", "--dir", str(repo), "alpha", "to", "federation.peers"],
        ["config", "set", "--dir", str(repo), "federation.ref", "main"],
    ):
        rc, out, err = _run_cli(argv, capsys)
        assert rc == 2, f"Expected D4 refusal for {argv}: {out}\n{err}"
        assert "federation.name" in (out + err)

    # Set federation.name -> writes project.json AND syncs AW_HOME registry
    rc, out, err = _run_cli(
        ["config", "set", "--dir", str(repo), "federation.name", "deck"], capsys
    )
    assert rc == 0, f"set federation.name failed: {out}\n{err}"
    proj_data = json.loads(
        (repo / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    assert proj_data["federation"]["name"] == "deck"
    infos = project_registry.list_registered_projects(aw_home=str(aw_home))
    assert any(i.entry.federation_name == "deck" for i in infos)

    # Update federation.name -> updates registry entry too
    rc, out, err = _run_cli(
        ["config", "set", "--dir", str(repo), "federation.name", "deck-v2"], capsys
    )
    assert rc == 0
    infos = project_registry.list_registered_projects(aw_home=str(aw_home))
    assert any(i.entry.federation_name == "deck-v2" for i in infos)

    # Get & show federation.name (and cwd resolution without --dir)
    monkeypatch.chdir(repo)
    rc, out, err = _run_cli(["config", "get", "federation.name"], capsys)
    assert rc == 0
    assert out.strip() == "deck-v2"

    rc, out, err = _run_cli(["config", "show", "federation.name", "--json"], capsys)
    assert rc == 0
    show_payload = json.loads(out)
    assert show_payload["key"] == "federation.name"
    assert show_payload["value"] == "deck-v2"
    assert show_payload["config_file"].endswith("project.json")

    # federation.peers: set comma-separated, add (value-first and key-first), is, remove (both orders), unset
    rc, out, err = _run_cli(["config", "set", "federation.peers", "alpha,beta"], capsys)
    assert rc == 0
    rc, out, err = _run_cli(
        ["config", "add", "gamma", "to", "federation.peers"], capsys
    )
    assert rc == 0
    rc, out, err = _run_cli(["config", "add", "federation.peers", "delta"], capsys)
    assert rc == 0
    rc, out, err = _run_cli(["config", "get", "federation.peers"], capsys)
    assert rc == 0
    assert json.loads(out) == ["alpha", "beta", "gamma", "delta"]

    rc, out, err = _run_cli(["config", "is", "beta", "in", "federation.peers"], capsys)
    assert rc == 0
    rc, out, err = _run_cli(
        ["config", "is", "federation.peers", "missing-peer"], capsys
    )
    assert rc == 1

    rc, out, err = _run_cli(
        ["config", "remove", "gamma", "from", "federation.peers"], capsys
    )
    assert rc == 0
    rc, out, err = _run_cli(["config", "remove", "federation.peers", "delta"], capsys)
    assert rc == 0
    rc, out, err = _run_cli(["config", "get", "federation.peers"], capsys)
    assert rc == 0
    assert json.loads(out) == ["alpha", "beta"]

    # federation.ref: set, get, reject unsafe ref (option-like and '..'), unset
    rc, out, err = _run_cli(["config", "set", "federation.ref", "origin/main"], capsys)
    assert rc == 0
    rc, out, err = _run_cli(["config", "get", "federation.ref"], capsys)
    assert rc == 0
    assert out.strip() == "origin/main"

    rc, out, err = _run_cli(["config", "set", "federation.ref=--evil-opt"], capsys)
    assert rc == 2
    rc, out, err = _run_cli(["config", "set", "federation.ref", "bad..ref"], capsys)
    assert rc == 2

    rc, out, err = _run_cli(["config", "unset", "federation.ref"], capsys)
    assert rc == 0
    rc, out, err = _run_cli(["config", "get", "federation.ref"], capsys)
    assert rc == 0
    assert out.strip() == ""

    # Registry sync failure on unwritable AW_HOME warns naming `aw project attach` without failing config set (R2.2)
    blocked_home = tmp_path / "blocked-cfg-home"
    blocked_home.mkdir()
    (blocked_home / "config").write_text("not-a-dir\n", encoding="utf-8")
    monkeypatch.setenv("AW_HOME", str(blocked_home))
    rc, out, err = _run_cli(["config", "set", "federation.name", "deck-v3"], capsys)
    assert rc == 0, out + err
    assert "aw project attach" in (out + err)
    monkeypatch.setenv("AW_HOME", str(aw_home))

    # federation.peers unset + D4 guard on unset federation.name
    rc, out, err = _run_cli(["config", "unset", "federation.name"], capsys)
    assert rc == 2  # peers still present
    rc, out, err = _run_cli(["config", "unset", "federation.peers"], capsys)
    assert rc == 0
    rc, out, err = _run_cli(["config", "get", "federation.peers"], capsys)
    assert rc == 0
    assert json.loads(out) == []

    # federation.paths.<name>: writes machine-local local.json, rejects .. traversal & bad peer name, supports unset
    peer_path = str(tmp_path / "external-alpha")
    rc, out, err = _run_cli(
        ["config", "set", "federation.paths.alpha", peer_path], capsys
    )
    assert rc == 0
    local_data = json.loads(
        (repo / ".aw" / "config" / "local.json").read_text(encoding="utf-8")
    )
    assert local_data["federation"]["paths"]["alpha"] == peer_path

    rc, out, err = _run_cli(["config", "get", "federation.paths.alpha"], capsys)
    assert rc == 0
    assert out.strip() == peer_path

    rc, out, err = _run_cli(
        ["config", "set", "federation.paths.alpha", "/tmp/../escape"], capsys
    )
    assert rc == 2

    rc, out, err = _run_cli(
        ["config", "set", "federation.paths.BadName", peer_path], capsys
    )
    assert rc == 2

    rc, out, err = _run_cli(["config", "unset", "federation.paths.alpha"], capsys)
    assert rc == 0
    rc, out, err = _run_cli(["config", "get", "federation.paths.alpha"], capsys)
    assert rc == 0
    assert out.strip() == ""

    # User-level config.json and bare `aw config show` remain untouched and unpolluted
    assert not (cfg_dir / "config.json").exists()
    rc, out, err = _run_cli(["config", "show", "--json"], capsys)
    assert rc == 0
    bare_show = json.loads(out)
    assert "federation" not in bare_show["config"]
    assert "federation.name" not in config.CONFIG_SCHEMA

    # D8(b): unsupported backends refuse tracked federation.* writes with federation-unsupported-backend:<backend>
    for backend_name, preset_name in (
        ("companion", "public-target-private-companion"),
        ("home", "local-only"),
        ("repository-untracked", "private-target"),
    ):
        bad_repo = _make_minimal_aw_project(
            tmp_path / f"cfg-unsup-{backend_name}",
            preset=preset_name,
            records_backend=backend_name,
            delivery_mode="clean-delta" if backend_name == "home" else "tracked",
            commit=False,
        )
        rc, out, err = _run_cli(
            ["config", "set", "--dir", str(bad_repo), "federation.name", "nope"],
            capsys,
        )
        assert rc == 2, f"Expected D8(b) refusal on {backend_name}: {out}\n{err}"
        assert f"federation-unsupported-backend:{backend_name}" in (out + err)


# --------------------------------------------------------------------------------------
# V-04: aw project list [--prune] and aw project peers [--dir|--repo] [--public]
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_project_list_and_prune_and_peers_all_modes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """aw project list [--prune] and aw project peers [--public] across human, --json, and --agent modes."""
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)

    # Create three repos (alpha, beta, gamma) plus a doomed repo to prune
    alpha = _make_minimal_aw_project(
        tmp_path / "alpha", federation_block={"name": "alpha", "peers": ["beta"]}
    )
    beta = _make_minimal_aw_project(
        tmp_path / "beta",
        federation_block={"name": "beta", "peers": ["alpha", "gamma", "ghost"]},
    )
    gamma = _make_minimal_aw_project(
        tmp_path / "gamma", federation_block={"name": "gamma", "peers": []}
    )
    doomed = _make_minimal_aw_project(
        tmp_path / "doomed", federation_block={"name": "doomed", "peers": []}
    )

    for repo, fed in (
        (alpha, "alpha"),
        (beta, "beta"),
        (gamma, "gamma"),
        (doomed, "doomed"),
    ):
        ctx = project_context.resolve_project_context(target_repo=str(repo))
        project_registry.register_or_update_project(
            repo_path=str(repo),
            aw_home=str(aw_home),
            project_id=ctx.project_id,
            delivery_mode=ctx.delivery_mode,
            records_backend=ctx.records_backend,
            enabled_hosts=list(ctx.enabled_hosts),
            federation_name=fed,
        )

    # Remove doomed repo from disk; project list without --prune must keep it and mark [missing]
    support.rmtree_readonly(doomed)

    rc, out, err = _run_cli(["project", "list"], capsys)
    assert rc == 0, err
    assert "alpha" in out and "beta" in out and "gamma" in out and "doomed" in out
    assert "[exists]" in out and "[missing]" in out

    rc, out, err = _run_cli(["project", "list", "--json"], capsys)
    assert rc == 0
    list_json = json.loads(out)
    projects_by_fed = {p["federation_name"]: p for p in list_json["data"]["projects"]}
    assert projects_by_fed["alpha"]["any_exists"] is True
    assert projects_by_fed["doomed"]["any_exists"] is False

    rc, out, err = _run_cli(["project", "list", "--agent"], capsys)
    assert rc == 0
    agent_lines = [json.loads(ln) for ln in out.strip().splitlines() if ln.strip()]
    assert agent_lines[-1]["kind"] == "summary"
    assert agent_lines[-1]["total"] == 4
    item_feds = {r["federation_name"] for r in agent_lines if r["kind"] == "item"}
    assert item_feds == {"alpha", "beta", "gamma", "doomed"}

    # Explicit --prune removes only doomed
    rc, out, err = _run_cli(["project", "list", "--prune", "--json"], capsys)
    assert rc == 0
    pruned_json = json.loads(out)
    assert len(pruned_json["data"]["pruned"]) == 1
    assert pruned_json["data"]["pruned"][0]["federation_name"] == "doomed"
    remaining_feds = {p["federation_name"] for p in pruned_json["data"]["projects"]}
    assert remaining_feds == {"alpha", "beta", "gamma"}

    # aw project peers on beta: alpha (registry), gamma (registry), ghost (unavailable)
    rc, out, err = _run_cli(["project", "peers", "--dir", str(beta)], capsys)
    assert rc == 0, err
    assert "alpha" in out and "[resolved]" in out and "source=registry" in out
    assert "ghost" in out and "[unavailable]" in out

    rc, out, err = _run_cli(["project", "peers", "--repo", str(beta), "--json"], capsys)
    assert rc == 0
    peers_json = json.loads(out)
    by_name = {p["name"]: p for p in peers_json["data"]["peers"]}
    assert by_name["alpha"]["status"] == "resolved"
    assert by_name["alpha"]["root_source"] == "registry"
    assert by_name["alpha"]["ref_name"] == "refs/heads/main"
    assert by_name["alpha"]["commit_hash"]
    assert by_name["ghost"]["status"] == "unavailable"

    rc, out, err = _run_cli(["project", "peers", "--dir", str(beta), "--agent"], capsys)
    assert rc == 0
    peer_agent = [json.loads(ln) for ln in out.strip().splitlines() if ln.strip()]
    assert peer_agent[-1]["kind"] == "summary"
    assert peer_agent[-1]["total"] == 3

    # Outside an AW project -> fails with no_project_message and exit 2
    bare_dir = tmp_path / "not-an-aw-project"
    bare_dir.mkdir()
    rc, out, err = _run_cli(["project", "peers", "--dir", str(bare_dir)], capsys)
    assert rc == 2
    assert "no AW project found" in err


def test_project_peers_local_binding_sibling_ambiguous_ahead_and_public_redaction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify local-binding (step 8), sibling-dir, ambiguous-peer, local_ahead_hint, and --public redaction."""
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)

    workspace = tmp_path / "ws"
    workspace.mkdir()

    # 1. Sibling peer (unregistered, resolved via sibling-dir)
    sib = _make_minimal_aw_project(
        workspace / "sib-peer", federation_block={"name": "sib-peer", "peers": []}
    )

    # 2. Local-binding peer in another directory with a bare origin remote where local main is ahead (local_ahead_hint)
    bare_origin = tmp_path / "origin-pinned.git"
    subprocess.run(
        ["git", "init", "--bare", "-q", "-b", "main", str(bare_origin)], check=True
    )
    pinned = _make_minimal_aw_project(
        tmp_path / "elsewhere" / "pinned-checkout",
        federation_block={"name": "pinned-peer", "peers": []},
    )
    _git(pinned, "remote", "add", "origin", str(bare_origin))
    _git(pinned, "push", "-q", "-u", "origin", "main")
    # Make one unpushed local commit on pinned's main -> triggers local_ahead_hint
    (pinned / "unpushed.txt").write_text("ahead\n", encoding="utf-8")
    _git(pinned, "add", "unpushed.txt")
    _git(pinned, "commit", "-q", "-m", "local ahead commit")

    # 3. Ambiguous peer: two distinct registered repos both named 'dup-peer'
    dup1 = _make_minimal_aw_project(
        tmp_path / "clones" / "dup-one",
        federation_block={"name": "dup-peer", "peers": []},
    )
    dup2 = _make_minimal_aw_project(
        tmp_path / "clones" / "dup-two",
        federation_block={"name": "dup-peer", "peers": []},
    )
    for d in (dup1, dup2):
        ctx = project_context.resolve_project_context(target_repo=str(d))
        project_registry.register_or_update_project(
            repo_path=str(d),
            aw_home=str(aw_home),
            project_id=ctx.project_id,
            delivery_mode=ctx.delivery_mode,
            records_backend=ctx.records_backend,
            enabled_hosts=list(ctx.enabled_hosts),
            federation_name="dup-peer",
        )

    # 4. Main consumer repo declaring all four peers (including a broken local pin with spaces whose reason carries an absolute path)
    broken_pin_path = str(tmp_path / "does not exist secret dir" / "peer-checkout")
    consumer = _make_minimal_aw_project(
        workspace / "consumer",
        federation_block={
            "name": "consumer",
            "peers": ["pinned-peer", "sib-peer", "dup-peer", "broken-pin"],
        },
    )
    rc, out, err = _run_cli(
        [
            "config",
            "set",
            "--dir",
            str(consumer),
            "federation.paths.pinned-peer",
            str(pinned),
        ],
        capsys,
    )
    assert rc == 0, out + err
    rc, out, err = _run_cli(
        [
            "config",
            "set",
            "--dir",
            str(consumer),
            "federation.paths.broken-pin",
            broken_pin_path,
        ],
        capsys,
    )
    assert rc == 0, out + err

    # Non-public JSON confirms exact statuses, sources, local_ahead_hint, and candidates
    rc, out, err = _run_cli(
        ["project", "peers", "--dir", str(consumer), "--json"], capsys
    )
    assert rc == 0, err
    data = json.loads(out)["data"]
    by_name = {p["name"]: p for p in data["peers"]}

    assert by_name["pinned-peer"]["status"] == "resolved"
    assert by_name["pinned-peer"]["root_source"] == "local-binding"
    assert by_name["pinned-peer"]["ref_name"] == "refs/remotes/origin/main"
    assert by_name["pinned-peer"]["local_ahead_hint"] is not None
    assert "ahead" in by_name["pinned-peer"]["local_ahead_hint"]

    assert by_name["sib-peer"]["status"] == "resolved"
    assert by_name["sib-peer"]["root_source"] == "sibling-dir"

    assert by_name["dup-peer"]["status"] == "ambiguous-peer"
    assert len(by_name["dup-peer"]["candidates"]) == 2
    assert dup1.resolve().as_posix() in by_name["dup-peer"]["reason"].replace("\\", "/")

    assert by_name["broken-pin"]["status"] == "unavailable"
    assert broken_pin_path in by_name["broken-pin"]["reason"]

    # --public mode across human, --json, and --agent must contain ZERO absolute paths anywhere
    forbidden = [
        str(tmp_path),
        str(tmp_path.resolve()),
        str(consumer),
        str(pinned),
        str(sib),
        str(dup1),
        str(dup2),
        broken_pin_path,
        "secret dir",
        "peer-checkout",
        str(aw_home),
    ]

    for extra_flags in ([], ["--json"], ["--agent"]):
        rc, out, err = _run_cli(
            ["project", "peers", "--dir", str(consumer), "--public", *extra_flags],
            capsys,
        )
        assert rc == 0, f"--public {extra_flags} failed: {err}"
        _assert_no_absolute_paths(out + err, forbidden)

        if extra_flags == ["--json"]:
            pub_payload = json.loads(out)["data"]
            assert "repo_root" not in pub_payload
            pub_by_name = {p["name"]: p for p in pub_payload["peers"]}
            for p_obj in pub_by_name.values():
                assert "peer_root" not in p_obj
            assert pub_by_name["dup-peer"]["candidates"] == [
                "<redacted-candidate-1>",
                "<redacted-candidate-2>",
            ]
            assert "ambiguous-peer" in pub_by_name["dup-peer"]["reason"]
            assert "local_ahead_hint" in pub_by_name["pinned-peer"]
            assert "ahead" in pub_by_name["pinned-peer"]["local_ahead_hint"]
        elif extra_flags == ["--agent"]:
            recs = [json.loads(ln) for ln in out.strip().splitlines() if ln.strip()]
            assert recs[-1]["kind"] == "summary"
            item_recs = [r for r in recs if r["kind"] == "item"]
            assert len(item_recs) == 4
            for r in item_recs:
                assert "peer_root" not in r

    # --public outside an AW project must also scrub absolute paths from refusal output
    non_aw_dir = tmp_path / "non aw dir with spaces"
    non_aw_dir.mkdir()
    for extra_flags in ([], ["--json"], ["--agent"]):
        rc, out, err = _run_cli(
            ["project", "peers", "--dir", str(non_aw_dir), "--public", *extra_flags],
            capsys,
        )
        assert rc == 2
        _assert_no_absolute_paths(
            out + err,
            [str(tmp_path), str(non_aw_dir), "non aw dir with spaces"],
        )
