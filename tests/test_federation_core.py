"""Behavioral unit tests for federation schema, registry, peer resolver, and git-ref reader (IPD 43rup-tad23)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import threading
import pytest

from agent_workflows import federation
from agent_workflows import install_wizard
from agent_workflows import placement_switch
from agent_workflows import project_context
from agent_workflows import project_registry
from agent_workflows import project_schema


# --------------------------------------------------------------------------------------
# Test helpers (real git repos and real AW config files)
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


def _init_git_repo(repo: Path, *, default_branch: str = "main") -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", default_branch)
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")


def _write_project_json(
    repo: Path,
    *,
    federation_block: dict | None = None,
    preset: str = "private-target",
    records_backend: str = "repository",
    delivery_mode: str = "tracked",
    extra: dict | None = None,
) -> Path:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    pls, gps, _, _, _ = install_wizard.get_preset_defaults(preset)
    if records_backend == "repository-untracked":
        pls["records"] = "target-ignored"
        gps["records"] = "ignored"
    data: dict = {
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
    if extra:
        data.update(extra)
    proj_file = cfg_dir / "project.json"
    proj_file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return proj_file


def _write_local_json(
    repo: Path, *, federation_block: dict | None = None, extra: dict | None = None
) -> Path:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    pid = project_context._derive_project_id(project_context._canonical_path(repo))
    data: dict = {
        "schema_version": 2,
        "project_id": pid,
        "human_slug": repo.name,
    }
    if federation_block is not None:
        data["federation"] = federation_block
    if extra:
        data.update(extra)
    local_file = cfg_dir / "local.json"
    local_file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return local_file


def _make_federated_peer(
    repo: Path,
    name: str,
    *,
    peers: list[str] | None = None,
    ref: str | None = None,
    default_branch: str = "main",
    records_backend: str = "repository",
    preset: str = "private-target",
    commit: bool = True,
) -> Path:
    _init_git_repo(repo, default_branch=default_branch)
    fed: dict = {"name": name, "peers": list(peers or [])}
    if ref is not None:
        fed["ref"] = ref
    _write_project_json(
        repo,
        federation_block=fed,
        preset=preset,
        records_backend=records_backend,
        delivery_mode="clean-delta"
        if preset in ("completely-clean-target", "local-only")
        else "tracked",
    )
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "README.md").write_text(
        "# Plans\n", encoding="utf-8"
    )
    if commit:
        _git(repo, "add", ".aw/config/project.json", ".aw/records/plans/README.md")
        _git(repo, "commit", "-q", "-m", f"init {name}")
    return repo


# --------------------------------------------------------------------------------------
# V-01: Schema validation, backend guard, and lossless roundtrip
# --------------------------------------------------------------------------------------


def test_schema_federation_policy_roundtrip_and_omission():
    # Non-federated config omits "federation" key identically
    plain = project_schema.parse_portable_policy(
        {"schema_version": 2, "preset": "private-target"}
    )
    assert plain.federation is None
    assert "federation" not in plain.to_dict()

    # Omitted peers defaults to [] (supports aw install --name before peers are declared)
    minimal = project_schema.parse_portable_policy(
        {"schema_version": 2, "federation": {"name": "alpha"}}
    )
    assert minimal.federation == {"name": "alpha", "peers": []}
    assert minimal.to_dict()["federation"] == {"name": "alpha", "peers": []}

    # Full block with peers and ref round-trips losslessly
    full_payload = {
        "schema_version": 2,
        "preset": "private-target",
        "records_backend": "repository",
        "federation": {
            "name": "acelm-website",
            "peers": ["acelm", "deck"],
            "ref": "refs/remotes/origin/main",
        },
    }
    parsed = project_schema.parse_portable_policy(full_payload)
    assert parsed.federation == full_payload["federation"]
    reparsed = project_schema.parse_portable_policy(parsed.to_dict())
    assert reparsed.federation == full_payload["federation"]


def test_schema_federation_policy_validation_rejections():
    # Non-dict federation block
    for bad_fed in ("alpha", ["alpha"], 123, True):
        with pytest.raises(ValueError, match="federation"):
            project_schema.parse_portable_policy(
                {"schema_version": 2, "federation": bad_fed}
            )

    # D4: missing federation.name is always refused whenever a federation block exists
    with pytest.raises(ValueError, match="federation.name"):
        project_schema.parse_portable_policy({"schema_version": 2, "federation": {}})
    with pytest.raises(ValueError, match="federation.name"):
        project_schema.parse_portable_policy(
            {"schema_version": 2, "federation": {"peers": ["beta"]}}
        )

    # Trailing newline, uppercase, non-strings, invalid hyphens
    for bad_name in (
        "alpha\n",
        "Alpha",
        "-alpha",
        "alpha-",
        "a--b",
        "1alpha",
        "a_b",
        "",
        None,
        42,
    ):
        assert project_schema.validate_federation_name(bad_name) is False
        with pytest.raises(ValueError, match="federation.name"):
            project_schema.parse_portable_policy(
                {"schema_version": 2, "federation": {"name": bad_name}}
            )

    # Invalid peers type or entry
    with pytest.raises(ValueError, match="federation.peers"):
        project_schema.parse_portable_policy(
            {"schema_version": 2, "federation": {"name": "alpha", "peers": "beta"}}
        )
    with pytest.raises(ValueError, match="federation.peers"):
        project_schema.parse_portable_policy(
            {"schema_version": 2, "federation": {"name": "alpha", "peers": ["beta\n"]}}
        )

    # Unsafe federation.ref values
    for bad_ref in (
        "",
        None,
        123,
        "--all",
        "-n",
        "main..other",
        "main@{0}",
        "refs\\heads\\main",
        "main branch",
        "main\n",
        "main\x00",
        "HEAD~1",
        "main:file",
    ):
        assert project_schema.validate_federation_ref(bad_ref) is False
        if bad_ref is not None:
            with pytest.raises(ValueError, match="federation.ref"):
                project_schema.parse_portable_policy(
                    {
                        "schema_version": 2,
                        "federation": {"name": "alpha", "ref": bad_ref},
                    }
                )

    for good_ref in (
        "main",
        "refs/heads/main",
        "refs/remotes/origin/main",
        "origin/main",
        "release/v1.0",
    ):
        assert project_schema.validate_federation_ref(good_ref) is True


def test_schema_local_binding_federation_roundtrip_and_rejections():
    plain = project_schema.parse_local_binding(
        {"schema_version": 2, "project_id": "p-1"}
    )
    assert plain.federation is None
    assert "federation" not in plain.to_dict()

    valid = project_schema.parse_local_binding(
        {
            "schema_version": 2,
            "project_id": "p-1",
            "federation": {
                "paths": {"alpha": "/opt/repos/alpha", "deck-ui": "C:/repos/deck"}
            },
        }
    )
    assert valid.federation == {
        "paths": {"alpha": "/opt/repos/alpha", "deck-ui": "C:/repos/deck"}
    }
    assert valid.to_dict()["federation"] == valid.federation

    for bad_fed in ("bad", [], 99):
        with pytest.raises(ValueError, match="federation"):
            project_schema.parse_local_binding(
                {"schema_version": 2, "federation": bad_fed}
            )

    with pytest.raises(ValueError, match="paths"):
        project_schema.parse_local_binding(
            {"schema_version": 2, "federation": {"paths": ["not-a-dict"]}}
        )

    with pytest.raises(ValueError, match="key"):
        project_schema.parse_local_binding(
            {"schema_version": 2, "federation": {"paths": {"BadName": "/tmp/a"}}}
        )

    for bad_path in (
        "",
        "   ",
        "../escape",
        "/opt/../etc",
        "..\\escape",
        "a\\..\\b",
        "/tmp/a\nb",
        123,
    ):
        with pytest.raises(ValueError):
            project_schema.parse_local_binding(
                {"schema_version": 2, "federation": {"paths": {"alpha": bad_path}}}
            )


def test_backend_federation_supported_guard():
    assert project_schema.check_federation_backend_supported("repository") is None
    assert (
        project_schema.check_federation_backend_supported("companion")
        == "federation-unsupported-backend:companion"
    )
    assert (
        project_schema.check_federation_backend_supported("home")
        == "federation-unsupported-backend:home"
    )
    assert (
        project_schema.check_federation_backend_supported("repository-untracked")
        == "federation-unsupported-backend:repository-untracked"
    )
    assert (
        project_schema.check_federation_backend_supported(None)
        == "federation-unsupported-backend:unknown"
    )
    assert (
        project_schema.check_federation_backend_supported("")
        == "federation-unsupported-backend:unknown"
    )


def test_roundtrip_install_wizard_and_placement_switch_preserve_federation(
    tmp_path: Path,
):
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    repo = tmp_path / "alpha"
    _init_git_repo(repo)
    (repo / ".aw" / "records").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "state" / "durable").mkdir(parents=True, exist_ok=True)

    fed_proj = {"name": "alpha", "peers": ["beta"], "ref": "refs/remotes/origin/main"}
    fed_local = {"paths": {"beta": str(tmp_path / "beta")}}
    (repo / ".aw" / ".gitignore").write_text(
        "/config/local.json\n/state/\n", encoding="utf-8"
    )
    _write_project_json(repo, federation_block=fed_proj)
    _write_local_json(repo, federation_block=fed_local)
    _git(repo, "add", ".aw/.gitignore", ".aw/config/project.json")
    _git(repo, "commit", "-q", "-m", "initial policy")

    # 1. install_wizard.persist_project_policy preserves both project.json and local.json federation
    policy = install_wizard.ProjectPolicy(
        preset="private-target",
        delivery_mode="tracked",
        records_backend="repository",
        aw_home=str(aw_home),
    )
    install_wizard.persist_project_policy(str(repo), policy)
    proj_after = json.loads(
        (repo / ".aw" / "config" / "project.json").read_text(encoding="utf-8")
    )
    local_after = json.loads(
        (repo / ".aw" / "config" / "local.json").read_text(encoding="utf-8")
    )
    assert proj_after["federation"] == fed_proj
    assert local_after["federation"] == fed_local

    # 1b. except ValueError fallback path in persist_project_policy also preserves federation
    proj_file = repo / ".aw" / "config" / "project.json"
    raw_bad_meta = json.loads(proj_file.read_text(encoding="utf-8"))
    raw_bad_meta["metadata_schema"] = (
        0  # triggers parse_portable_policy ValueError without tripping resolve_project_context
    )
    proj_file.write_text(json.dumps(raw_bad_meta, indent=2) + "\n", encoding="utf-8")
    local_file = repo / ".aw" / "config" / "local.json"
    raw_local_bad_ver = json.loads(local_file.read_text(encoding="utf-8"))
    raw_local_bad_ver["schema_version"] = 99
    local_file.write_text(
        json.dumps(raw_local_bad_ver, indent=2) + "\n", encoding="utf-8"
    )

    install_wizard.persist_project_policy(str(repo), policy)
    proj_after_fb = json.loads(proj_file.read_text(encoding="utf-8"))
    local_after_fb = json.loads(local_file.read_text(encoding="utf-8"))
    assert proj_after_fb["federation"] == fed_proj
    assert local_after_fb["federation"] == fed_local

    # 2. placement_switch preserves both project.json and local.json federation across target -> home
    _git(repo, "add", ".aw/config/project.json")
    _git(repo, "commit", "-q", "-m", "sync policy")
    new_policy = install_wizard.ProjectPolicy(
        preset="completely-clean-target",
        delivery_mode="clean-delta",
        records_backend="home",
        aw_home=str(aw_home),
    )
    plan = placement_switch.plan_placement_switch(repo, new_policy, aw_home=aw_home)
    assert not plan.blockers, f"unexpected blockers: {plan.blockers}"
    result = placement_switch.execute_placement_switch(
        repo, new_policy, aw_home=aw_home
    )
    switched_proj = json.loads(
        (result.to_config_dir / "project.json").read_text(encoding="utf-8")
    )
    switched_local = json.loads(
        (result.to_config_dir / "local.json").read_text(encoding="utf-8")
    )
    assert switched_proj["federation"] == fed_proj
    assert switched_local["federation"] == fed_local


# --------------------------------------------------------------------------------------
# V-02: Registry federation_name, legacy loading, list_registered_projects, locked prune
# --------------------------------------------------------------------------------------


def test_registry_federation_name_legacy_list_and_locked_prune(tmp_path: Path):
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    reg_path = project_registry.get_registry_path(str(aw_home))

    # Legacy entry without federation_name loads cleanly
    live_repo = tmp_path / "live-repo"
    _init_git_repo(live_repo)
    legacy_data = {
        "registry_version": 1,
        "projects": {
            "legacy-111111": {
                "project_id": "legacy-111111",
                "human_slug": "legacy",
                "common_dir": None,
                "target_paths": [live_repo.resolve().as_posix()],
                "origin_hint": None,
                "delivery_mode": "tracked",
                "records_backend": "repository",
                "durability_state": "local-git",
                "enabled_hosts": ["opencode"],
                "framework_version": "1.2.1",
            }
        },
    }
    project_registry.save_registry(legacy_data, reg_path)
    listed = project_registry.list_registered_projects(aw_home=str(aw_home))
    assert len(listed) == 1
    assert listed[0].entry.project_id == "legacy-111111"
    assert listed[0].entry.federation_name is None
    assert listed[0].target_path_exists[live_repo.resolve().as_posix()] is True

    # Invalid federation_name rejected
    with pytest.raises(ValueError, match="federation_name"):
        project_registry.register_or_update_project(
            str(live_repo),
            str(aw_home),
            project_id="legacy-111111",
            federation_name="Bad_Name",
        )

    # Set, preserve on None, and clear on ""
    e1 = project_registry.register_or_update_project(
        str(live_repo),
        str(aw_home),
        project_id="legacy-111111",
        federation_name="alpha",
    )
    assert e1.federation_name == "alpha"
    e2 = project_registry.register_or_update_project(
        str(live_repo), str(aw_home), project_id="legacy-111111", federation_name=None
    )
    assert e2.federation_name == "alpha"
    e3 = project_registry.register_or_update_project(
        str(live_repo), str(aw_home), project_id="legacy-111111", federation_name=""
    )
    assert e3.federation_name is None

    # Mixed live+dead entry vs dead-only entry pruning
    dead_repo = tmp_path / "dead-repo"
    mixed_live = tmp_path / "mixed-live"
    mixed_dead = tmp_path / "mixed-dead"
    _init_git_repo(dead_repo)
    _init_git_repo(mixed_live)
    _init_git_repo(mixed_dead)

    project_registry.register_or_update_project(
        str(dead_repo), str(aw_home), project_id="dead-222222", federation_name="gone"
    )
    project_registry.register_or_update_project(
        str(mixed_live),
        str(aw_home),
        project_id="mixed-333333",
        federation_name="mixed",
    )
    project_registry.register_or_update_project(
        str(mixed_dead), str(aw_home), project_id="mixed-333333", federation_name=None
    )

    # Remove dead_repo and mixed_dead from disk
    for p in (dead_repo, mixed_dead):
        for root, dirs, files in os.walk(p, topdown=False):
            for f in files:
                Path(root, f).unlink()
            for d in dirs:
                Path(root, d).rmdir()
        p.rmdir()

    before = {
        i.entry.project_id: i
        for i in project_registry.list_registered_projects(aw_home=str(aw_home))
    }
    assert before["dead-222222"].any_exists is False
    assert (
        before["mixed-333333"].target_path_exists[mixed_live.resolve().as_posix()]
        is True
    )
    assert (
        before["mixed-333333"].target_path_exists[mixed_dead.resolve().as_posix()]
        is False
    )

    pruned = project_registry.prune_registry(aw_home=str(aw_home))
    assert [e.project_id for e in pruned] == ["dead-222222"]
    after_ids = {
        i.entry.project_id
        for i in project_registry.list_registered_projects(aw_home=str(aw_home))
    }
    assert after_ids == {"legacy-111111", "mixed-333333"}

    # Concurrent locked updates do not deadlock or lose entries
    errors: list[Exception] = []
    extra_repos = [tmp_path / f"conc-{idx}" for idx in range(4)]
    for r in extra_repos:
        _init_git_repo(r)

    def _worker(idx: int, repo_dir: Path) -> None:
        try:
            project_registry.register_or_update_project(
                str(repo_dir),
                str(aw_home),
                project_id=f"conc-{idx:06d}",
                federation_name=f"svc-{idx}",
            )
        except Exception as exc:  # pragma: no cover
            errors.append(exc)

    threads = [
        threading.Thread(target=_worker, args=(i, r)) for i, r in enumerate(extra_repos)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    final_ids = {
        i.entry.project_id
        for i in project_registry.list_registered_projects(aw_home=str(aw_home))
    }
    for i in range(4):
        assert f"conc-{i:06d}" in final_ids


# --------------------------------------------------------------------------------------
# V-03: 3-tier resolve_peer, worktrees, ambiguity, D4/D5/D8, security
# --------------------------------------------------------------------------------------


def test_resolve_peer_three_tier_precedence_and_broken_pin_fails_closed(tmp_path: Path):
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    workspace = tmp_path / "ws"
    workspace.mkdir()

    # Sibling peer at ws/alpha
    sib_alpha = _make_federated_peer(workspace / "alpha", "alpha")
    # Registry peer at tmp_path/reg/alpha
    reg_alpha = _make_federated_peer(tmp_path / "reg" / "alpha", "alpha")
    # Pinned peer at tmp_path/pinned/alpha
    pin_alpha = _make_federated_peer(tmp_path / "pinned" / "alpha", "alpha")
    # Current repo at ws/beta
    beta = _make_federated_peer(workspace / "beta", "beta", peers=["alpha"])

    # Tier 3: sibling-dir when neither pin nor registry exists
    res_sib = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_sib.status == "resolved"
    assert res_sib.root_source == "sibling-dir"
    assert res_sib.peer_root == sib_alpha.resolve()
    assert res_sib.records_rel == ".aw/records"
    assert res_sib.ref_name == "refs/heads/main"
    assert res_sib.commit_hash is not None

    # Tier 2: registry overrides sibling-dir
    project_registry.register_or_update_project(
        str(reg_alpha), str(aw_home), federation_name="alpha"
    )
    res_reg = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_reg.status == "resolved"
    assert res_reg.root_source == "registry"
    assert res_reg.peer_root == reg_alpha.resolve()

    # Tier 1: local.json pin overrides registry and sibling
    _write_local_json(beta, federation_block={"paths": {"alpha": str(pin_alpha)}})
    res_pin = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_pin.status == "resolved"
    assert res_pin.root_source == "local-binding"
    assert res_pin.peer_root == pin_alpha.resolve()

    # resolve_all_peers resolves declared peers
    all_peers = federation.resolve_all_peers(beta, aw_home=str(aw_home))
    assert len(all_peers) == 1
    assert all_peers[0].name == "alpha"
    assert all_peers[0].status == "resolved"

    # Broken local.json pin FAILS CLOSED (never falls through to registry or sibling)
    _write_local_json(
        beta, federation_block={"paths": {"alpha": str(tmp_path / "missing-alpha")}}
    )
    res_broken = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_broken.status == "unavailable"
    assert res_broken.root_source == "local-binding"
    assert res_broken.reason and "peer-path-not-found" in res_broken.reason


def test_resolve_peer_from_linked_worktree_lane(tmp_path: Path):
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    workspace = tmp_path / "ws"
    workspace.mkdir()

    alpha = _make_federated_peer(workspace / "alpha", "alpha")
    beta = _make_federated_peer(workspace / "beta", "beta", peers=["alpha"])

    # Create a linked worktree at beta/.aw/worktrees/lane01
    lane = beta / ".aw" / "worktrees" / "lane01"
    lane.parent.mkdir(parents=True, exist_ok=True)
    _git(beta, "worktree", "add", "-q", "-b", "aw/lane/lane01", str(lane), "HEAD")

    # Sibling resolution from inside the linked worktree finds ws/alpha (via checkout_main_root)
    res_sib = federation.resolve_peer(lane, "alpha", aw_home=str(aw_home))
    assert res_sib.status == "resolved"
    assert res_sib.root_source == "sibling-dir"
    assert res_sib.peer_root == alpha.resolve()

    # Pin in main_repo/.aw/config/local.json is honored from inside the linked worktree
    pin_alpha = _make_federated_peer(tmp_path / "pinned-alpha", "alpha")
    _write_local_json(beta, federation_block={"paths": {"alpha": str(pin_alpha)}})
    res_pin = federation.resolve_peer(lane, "alpha", aw_home=str(aw_home))
    assert res_pin.status == "resolved"
    assert res_pin.root_source == "local-binding"
    assert res_pin.peer_root == pin_alpha.resolve()


def test_resolve_peer_worktree_collapse_vs_ambiguous_and_d4_mismatch(tmp_path: Path):
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()

    beta = _make_federated_peer(tmp_path / "beta", "beta", peers=["alpha"])
    alpha1 = _make_federated_peer(tmp_path / "alpha1", "alpha")
    alpha1_wt = alpha1 / ".aw" / "worktrees" / "wt99"
    alpha1_wt.parent.mkdir(parents=True, exist_ok=True)
    _git(alpha1, "worktree", "add", "-q", "-b", "aw/lane/wt99", str(alpha1_wt), "HEAD")

    # Register BOTH main worktree and linked worktree of alpha1 + a mismatched repo + a gone repo
    mismatched = _make_federated_peer(tmp_path / "renamed", "gamma")
    gone_dir = tmp_path / "gone-alpha"
    _init_git_repo(gone_dir)
    project_registry.register_or_update_project(
        str(alpha1), str(aw_home), project_id="a1-111111", federation_name="alpha"
    )
    project_registry.register_or_update_project(
        str(alpha1_wt), str(aw_home), project_id="a1wt-222222", federation_name="alpha"
    )
    project_registry.register_or_update_project(
        str(mismatched), str(aw_home), project_id="mis-333333", federation_name="alpha"
    )
    project_registry.register_or_update_project(
        str(gone_dir), str(aw_home), project_id="gone-444444", federation_name="alpha"
    )
    # Remove gone_dir
    for root, dirs, files in os.walk(gone_dir, topdown=False):
        for f in files:
            Path(root, f).unlink()
        for d in dirs:
            Path(root, d).rmdir()
    gone_dir.rmdir()

    # Worktrees collapse to main worktree; missing and mismatched are dropped -> resolved!
    res = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res.status == "resolved"
    assert res.root_source == "registry"
    assert res.peer_root == alpha1.resolve()

    # Now register a SECOND distinct repository declaring federation.name == "alpha" -> ambiguous-peer!
    alpha2 = _make_federated_peer(tmp_path / "alpha2", "alpha")
    project_registry.register_or_update_project(
        str(alpha2), str(aw_home), project_id="a2-555555", federation_name="alpha"
    )

    res_ambig = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_ambig.status == "ambiguous-peer"
    assert res_ambig.root_source == "registry"
    assert set(res_ambig.candidates) == {
        alpha1.resolve().as_posix(),
        alpha2.resolve().as_posix(),
    }
    assert res_ambig.reason and "federation.paths.alpha" in res_ambig.reason

    # D4: direct sibling with wrong federation.name is rejected
    wrong_sib = _make_federated_peer(tmp_path / "delta", "other-name")
    assert wrong_sib.is_dir()
    res_mismatch = federation.resolve_peer(beta, "delta", aw_home=str(aw_home))
    assert res_mismatch.status == "unavailable"
    assert res_mismatch.reason and "peer-name-mismatch" in res_mismatch.reason


def test_resolve_peer_d8_backends_context_errors_and_security(tmp_path: Path):
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    beta = _make_federated_peer(tmp_path / "beta", "beta")

    # D8(b): unsupported backends resolve unavailable with exact reason code
    for backend, preset in (
        ("companion", "public-target-private-companion"),
        ("home", "completely-clean-target"),
        ("repository-untracked", "private-target"),
    ):
        peer_dir = tmp_path / f"peer-{backend}"
        _init_git_repo(peer_dir)
        if backend == "home":
            # Home-placed config lives under aw_home/projects/<pid>/config/project.json
            from agent_workflows.project_context import (
                _canonical_path,
                _derive_project_id,
            )

            pid = _derive_project_id(_canonical_path(peer_dir))
            home_cfg = aw_home / "projects" / pid / "config"
            home_cfg.mkdir(parents=True, exist_ok=True)
            pls, gps, _, _, _ = install_wizard.get_preset_defaults(preset)
            (home_cfg / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "preset": preset,
                        "role": "target",
                        "placements": pls,
                        "git_policies": gps,
                        "delivery_mode": "clean-delta",
                        "records_backend": "home",
                        "federation": {"name": "alpha", "peers": []},
                    }
                ),
                encoding="utf-8",
            )
            (home_cfg / "local.json").write_text(
                json.dumps({"schema_version": 2, "project_id": pid}),
                encoding="utf-8",
            )
        else:
            _write_project_json(
                peer_dir,
                federation_block={"name": "alpha", "peers": []},
                preset=preset,
                records_backend=backend,
            )
            if backend == "companion":
                comp_dir = tmp_path / f"peer-{backend}.aw"
                (comp_dir / "records").mkdir(parents=True, exist_ok=True)
                _write_local_json(peer_dir, extra={"companion_dir": str(comp_dir)})

        _write_local_json(beta, federation_block={"paths": {"alpha": str(peer_dir)}})
        res = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
        assert res.status == "unavailable"
        assert res.reason == f"federation-unsupported-backend:{backend}"

    # D8(a): context-resolution error (conflicting config) -> unavailable with typed reason
    bad_ctx_peer = tmp_path / "bad-ctx"
    _init_git_repo(bad_ctx_peer)
    (bad_ctx_peer / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    # Tracked local.json triggers PathSecurityError in resolve_project_context
    _write_project_json(bad_ctx_peer, federation_block={"name": "alpha", "peers": []})
    _write_local_json(bad_ctx_peer)
    _git(bad_ctx_peer, "add", "-f", ".aw/config/local.json")
    _write_local_json(beta, federation_block={"paths": {"alpha": str(bad_ctx_peer)}})
    res_ctx = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_ctx.status == "unavailable"
    assert res_ctx.reason and "path-security-error" in res_ctx.reason

    # Layer 1 security: ".." traversal in local.json pin (both "/" and "\")
    for bad_pin in ("../outside", "..\\outside", str(tmp_path) + "/../outside"):
        _write_local_json(beta, federation_block={"paths": {"alpha": bad_pin}})
        res_trav = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
        assert res_trav.status == "unavailable"
        assert res_trav.root_source == "local-binding"
        assert res_trav.reason and "path-security-error" in res_trav.reason

    # Layer 2 security: symlink escape outside peer_root (both .aw/records symlink and parent .aw symlink)
    outside = tmp_path / "outside-secret"
    (outside / "config").mkdir(parents=True, exist_ok=True)
    (outside / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)

    sym_rec_peer = _make_federated_peer(tmp_path / "sym-rec", "alpha")
    rec_dir = sym_rec_peer / ".aw" / "records"
    for root, dirs, files in os.walk(rec_dir, topdown=False):
        for f in files:
            Path(root, f).unlink()
        for d in dirs:
            Path(root, d).rmdir()
    rec_dir.rmdir()
    os.symlink(outside / "records", rec_dir)
    _write_local_json(beta, federation_block={"paths": {"alpha": str(sym_rec_peer)}})
    res_sym1 = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_sym1.status == "unavailable"
    assert res_sym1.reason and "path-security-error" in res_sym1.reason

    # Parent .aw dir symlinked outside peer_root (catches Layer 2 canonical relative_to check)
    sym_aw_peer = tmp_path / "sym-aw"
    _init_git_repo(sym_aw_peer)
    _write_project_json(outside, federation_block={"name": "alpha", "peers": []})
    # Move outside/.aw/config/project.json into outside/config/project.json
    (outside / "config" / "project.json").write_text(
        (outside / ".aw" / "config" / "project.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    os.symlink(outside, sym_aw_peer / ".aw")
    _write_local_json(beta, federation_block={"paths": {"alpha": str(sym_aw_peer)}})
    res_sym2 = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_sym2.status == "unavailable"
    assert res_sym2.reason and "path-security-error" in res_sym2.reason


# --------------------------------------------------------------------------------------
# V-04: 4-step ref_reader, working_tree isolation, meta replay, UTF-8 framing, read-only
# --------------------------------------------------------------------------------------


def test_ref_reader_four_step_precedence_and_local_ahead_hint(tmp_path: Path):
    # Step 4: zero remotes -> refs/heads/main (then master)
    local_main = _make_federated_peer(
        tmp_path / "local-main", "alpha", default_branch="main"
    )
    r_main = federation.resolve_peer_integration_ref(local_main)
    assert r_main.ok is True
    assert r_main.ref_name == "refs/heads/main"
    assert (
        r_main.commit_hash
        == _git(local_main, "rev-parse", "refs/heads/main").stdout.strip()
    )
    assert r_main.local_ahead_hint is None

    local_master = _make_federated_peer(
        tmp_path / "local-master", "alpha", default_branch="master"
    )
    r_master = federation.resolve_peer_integration_ref(local_master)
    assert r_master.ok is True
    assert r_master.ref_name == "refs/heads/master"

    local_other = _make_federated_peer(
        tmp_path / "local-other", "alpha", default_branch="develop"
    )
    r_other = federation.resolve_peer_integration_ref(local_other)
    assert r_other.ok is False
    assert (
        r_other.reason
        and "peer-ref-not-found" in r_other.reason
        and "federation.ref" in r_other.reason
    )

    # Step 1: explicit tracked federation.ref always wins (and rejects unsafe refs)
    r_explicit = federation.resolve_peer_integration_ref(
        local_other, configured_ref="develop"
    )
    assert r_explicit.ok is True
    assert r_explicit.ref_name == "refs/heads/develop"

    r_missing = federation.resolve_peer_integration_ref(
        local_other, configured_ref="no-such-branch"
    )
    assert r_missing.ok is False
    assert r_missing.reason and "peer-ref-not-found" in r_missing.reason

    with pytest.raises(ValueError, match="federation.ref"):
        federation.resolve_peer_integration_ref(local_other, configured_ref="--all")

    # Step 2: remote 'origin' exists -> remote-first, NEVER falls back to local main if unfetched
    bare_origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(bare_origin))
    peer_with_origin = _make_federated_peer(
        tmp_path / "peer-origin", "alpha", default_branch="main"
    )
    _git(peer_with_origin, "remote", "add", "origin", str(bare_origin))

    # Before fetch: fails clearly naming `git -C <peer> fetch origin` (never falls back to local main)
    r_unfetched = federation.resolve_peer_integration_ref(peer_with_origin)
    assert r_unfetched.ok is False
    assert r_unfetched.reason is not None
    assert "peer-ref-not-found" in r_unfetched.reason
    assert "git -C <peer> fetch origin" in r_unfetched.reason

    # Push to bare origin and fetch; explicitly unset origin/HEAD so fallback to origin/main is exercised
    _git(peer_with_origin, "push", "-q", "origin", "main")
    _git(peer_with_origin, "fetch", "-q", "origin")
    subprocess.run(
        [
            "git",
            "-C",
            str(peer_with_origin),
            "symbolic-ref",
            "-d",
            "refs/remotes/origin/HEAD",
        ],
        capture_output=True,
        check=False,
    )
    r_origin_main = federation.resolve_peer_integration_ref(peer_with_origin)
    assert r_origin_main.ok is True
    assert r_origin_main.ref_name == "refs/remotes/origin/main"
    assert r_origin_main.local_ahead_hint is None

    # Local commit not pushed -> local_ahead_hint reports ahead by 1 commit, ref stays at fetched origin/main
    (peer_with_origin / "unpushed.txt").write_text("ahead\n", encoding="utf-8")
    _git(peer_with_origin, "add", "unpushed.txt")
    _git(peer_with_origin, "commit", "-q", "-m", "unpushed commit")
    r_ahead = federation.resolve_peer_integration_ref(peer_with_origin)
    assert r_ahead.ok is True
    assert r_ahead.ref_name == "refs/remotes/origin/main"
    assert r_ahead.commit_hash == r_origin_main.commit_hash
    assert r_ahead.local_ahead_hint is not None
    assert "1 commit ahead" in r_ahead.local_ahead_hint

    # origin/HEAD explicitly pointing to a non-main branch wins over origin/main
    _git(peer_with_origin, "checkout", "-q", "-b", "trunk")
    _git(peer_with_origin, "push", "-q", "origin", "trunk")
    _git(peer_with_origin, "fetch", "-q", "origin")
    _git(
        peer_with_origin,
        "symbolic-ref",
        "refs/remotes/origin/HEAD",
        "refs/remotes/origin/trunk",
    )
    r_head = federation.resolve_peer_integration_ref(peer_with_origin)
    assert r_head.ok is True
    assert r_head.ref_name == "refs/remotes/origin/trunk"

    # Step 3: non-origin remotes
    bare_up = tmp_path / "upstream.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(bare_up))
    peer_up = _make_federated_peer(tmp_path / "peer-up", "alpha", default_branch="main")
    _git(peer_up, "remote", "add", "upstream", str(bare_up))
    _git(peer_up, "push", "-q", "upstream", "main")
    _git(peer_up, "fetch", "-q", "upstream")
    subprocess.run(
        ["git", "-C", str(peer_up), "symbolic-ref", "-d", "refs/remotes/upstream/HEAD"],
        capture_output=True,
        check=False,
    )
    # Without upstream/HEAD -> fails asking for federation.ref
    r_up_nohead = federation.resolve_peer_integration_ref(peer_up)
    assert r_up_nohead.ok is False
    assert r_up_nohead.reason and "federation.ref" in r_up_nohead.reason
    # With upstream/HEAD set -> resolves
    _git(
        peer_up,
        "symbolic-ref",
        "refs/remotes/upstream/HEAD",
        "refs/remotes/upstream/main",
    )
    r_up_ok = federation.resolve_peer_integration_ref(peer_up)
    assert r_up_ok.ok is True
    assert r_up_ok.ref_name == "refs/remotes/upstream/main"
    # Multiple non-origin remotes -> fails asking for federation.ref
    _git(peer_up, "remote", "add", "mirror", str(bare_up))
    r_multi = federation.resolve_peer_integration_ref(peer_up)
    assert r_multi.ok is False
    assert r_multi.reason and "federation.ref" in r_multi.reason


def test_ref_reader_working_tree_isolation_meta_replay_and_utf8_framing(tmp_path: Path):
    peer = _make_federated_peer(tmp_path / "alpha", "alpha")

    # 1. Post-cutover plan with meta/<id>.jsonl + multi-byte UTF-8 content
    plan_id = "22fob-keg11"
    pending_rel = (
        f".aw/records/plans/pending/20261211-demo-01-{plan_id}-utf8-plan.ipd.md"
    )
    pending_file = peer / pending_rel
    pending_file.write_text(
        f"---\nid: {plan_id}\nstatus: approved\n---\n"
        "# IPD: Café — 日本語プラン 🚀\n\n## Goal\nUTF-8 framing test.\n",
        encoding="utf-8",
    )
    meta_file = peer / ".aw" / "records" / "meta" / f"{plan_id}.jsonl"
    meta_events = [
        {
            "v": 1,
            "seq": 1,
            "append": 1,
            "at": "2026-12-11T10:00:00+00:00",
            "actor": {"tool": "aw ipd scaffold"},
            "op": "create",
            "path": f"plans/pending/20261211-demo-01-{plan_id}-utf8-plan.ipd.md",
            "fields": {
                "id": plan_id,
                "type": "ipd",
                "status": "approved",
                "set": "demo",
                "order": 1,
                "plan_role": "child",
                "title": "Café — 日本語プラン 🚀",
                "priority": "high",
                "item_dependencies": "executed:abc123",
            },
        }
    ]
    meta_file.write_bytes(
        (
            "\n".join(json.dumps(ev, ensure_ascii=False) for ev in meta_events) + "\n"
        ).encode("utf-8")
    )

    # 2. Pre-cutover legacy spec (no meta/<id>.jsonl) with multi-byte UTF-8 and legacy header bullets
    spec_id = "abc123"
    spec_rel = (
        f".aw/records/specs/approved/20261101-demo-02-{spec_id}-legacy-spec.spec.md"
    )
    spec_file = peer / spec_rel
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(
        "# Spec: Legacy Résumé Spec\n\n"
        f"- Id: {spec_id}\n"
        "- Status: approved\n"
        "- Set: demo\n"
        "- Order: 02\n"
        "- Priority: medium\n"
        "- Item-Dependencies: exists:backlog:def456\n\n"
        "## Overview\nDetails with naïve — 日本語 text.\n",
        encoding="utf-8",
    )

    # 3. Weekly-sharded executed plan (no meta log, mirror front matter)
    sharded_id = "def456"
    sharded_rel = f".aw/records/plans/executed/2026-W50/20261205-old-00-{sharded_id}-orchestrator.ipd.md"
    sharded_file = peer / sharded_rel
    sharded_file.parent.mkdir(parents=True, exist_ok=True)
    sharded_file.write_text(
        f"---\nid: {sharded_id}\nstatus: executed\n---\n"
        "# IPD: Sharded Orchestrator\n\n- Kind: orchestrator\n- Priority: low\n\n## Goal\nDone.\n",
        encoding="utf-8",
    )

    # Non-artifact INDEX.md must be skipped
    (peer / ".aw" / "records" / "plans" / "INDEX.md").write_text(
        "# Index\n", encoding="utf-8"
    )

    _git(peer, "add", ".aw/records")
    _git(peer, "commit", "-q", "-m", "add peer records")
    log_before = _git(peer, "log", "-1", "--format=%H %s").stdout.strip()

    # Verify initial inventory at refs/heads/main
    inv = federation.inventory_peer_at_ref(peer, "refs/heads/main", ".aw/records")
    assert len(inv.artifacts) == 3
    by_id = {a.id6: a for a in inv.artifacts}

    p_art = by_id[plan_id]
    assert p_art.artifact_type == "plans"
    assert p_art.bucket == "pending"
    assert p_art.status == "approved"
    assert p_art.set_id == "demo"
    assert p_art.order == 1
    assert p_art.plan_role == "child"
    assert p_art.title == "Café — 日本語プラン 🚀"
    assert p_art.priority == "high"
    assert p_art.item_dependencies == ("executed:abc123",)

    s_art = by_id[spec_id]
    assert s_art.artifact_type == "specs"
    assert s_art.bucket == "approved"
    assert s_art.status == "approved"
    assert s_art.set_id == "demo"
    assert s_art.order == 2
    assert s_art.title == "Spec: Legacy Résumé Spec"
    assert s_art.priority == "medium"
    assert s_art.item_dependencies == ("exists:backlog:def456",)

    sh_art = by_id[sharded_id]
    assert sh_art.artifact_type == "plans"
    assert sh_art.bucket == "executed"
    assert sh_art.status == "executed"
    assert sh_art.plan_role == "orchestrator"
    assert sh_art.priority == "low"

    # (f) Read-only check: peer repo status is empty and log unchanged
    assert _git(peer, "status", "--porcelain").stdout == ""
    assert _git(peer, "log", "-1", "--format=%H %s").stdout.strip() == log_before

    # (a) Uncommitted working-tree move of plan into executed/ MUST NOT affect ref inventory
    exec_dest = (
        peer / ".aw" / "records" / "plans" / "executed" / "2026-W50" / pending_file.name
    )
    pending_file.rename(exec_dest)
    exec_dest.write_text(
        exec_dest.read_text(encoding="utf-8").replace(
            "status: approved", "status: executed"
        ),
        encoding="utf-8",
    )

    plan_at_ref_before_commit = federation.read_peer_plan_status_at_ref(
        peer, "refs/heads/main", ".aw/records", plan_id
    )
    assert plan_at_ref_before_commit is not None
    assert plan_at_ref_before_commit.bucket == "pending"
    assert plan_at_ref_before_commit.status == "approved"

    # (b) Committing the move + meta transition updates the ref inventory to executed
    meta_events.extend(
        [
            {
                "v": 1,
                "seq": 2,
                "append": 2,
                "at": "2026-12-11T11:00:00+00:00",
                "actor": {"tool": "aw ipd finalize"},
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": f"plans/executed/2026-W50/{pending_file.name}",
            },
            {
                "v": 1,
                "seq": 3,
                "append": 2,
                "at": "2026-12-11T11:00:00+00:00",
                "actor": {"tool": "aw ipd finalize"},
                "op": "finalize",
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
        ]
    )
    meta_file.write_bytes(
        (
            "\n".join(json.dumps(ev, ensure_ascii=False) for ev in meta_events) + "\n"
        ).encode("utf-8")
    )
    _git(peer, "add", "-A", ".aw/records")
    _git(peer, "commit", "-q", "-m", "finalize plan to executed shard")
    log_after = _git(peer, "log", "-1", "--format=%H %s").stdout.strip()

    plan_at_ref_after_commit = federation.read_peer_plan_status_at_ref(
        peer, "refs/heads/main", ".aw/records", plan_id
    )
    assert plan_at_ref_after_commit is not None
    assert plan_at_ref_after_commit.bucket == "executed"
    assert plan_at_ref_after_commit.status == "executed"
    assert plan_at_ref_after_commit.rel_path.startswith(
        ".aw/records/plans/executed/2026-W50/"
    )
    assert _git(peer, "status", "--porcelain").stdout == ""
    assert _git(peer, "log", "-1", "--format=%H %s").stdout.strip() == log_after
