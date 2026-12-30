"""End-to-end behavioral acceptance suite for cross-repository AW project federation
(Set awfed Order 07, IPD 99boc-jij54; backlog 41gun-meg27 steps 1-8 and 10-16 + completion).

Runs in isolated temporary directories with isolated AW_HOME/AW_CONFIG_DIR and zero external
network or LLM calls. Deliberately carries NO module-level ``pytestmark = pytest.mark.core``
and NO ``@pytest.mark.slow`` so ``python3 -m pytest tests/test_federation_e2e.py`` and
``make test-all`` run every test while bare ``python3 -m pytest`` preserves its 30.00s
core-tier wall-time budget.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, List, Optional, Sequence, Tuple
from unittest import mock

import pytest

from agent_workflows import artifact_meta
from agent_workflows import cli
from agent_workflows import completion
from agent_workflows import coverage_record
from agent_workflows import federation
from agent_workflows import install_wizard
from agent_workflows import ipd_schema as S
from agent_workflows import project_context
from agent_workflows import project_registry
from agent_workflows import runner_shared as rs
from agent_workflows.runners import agy as agy_runipd
from agent_workflows.runners import oc as oc_runipd
from tests.record_builder import RecordBuilder


_ABS_POSIX_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9._:/-])/(?:tmp|home|Users|mnt|var|private|opt|srv|etc)/[^\s\"',)]+"
)
_ABS_WIN_PATH_RE = re.compile(r"[A-Za-z]:[\\/][^\s\"',)]+")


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


def _git_snapshot(repo: Path) -> Tuple[str, str]:
    """Return ``(git log, git status --porcelain)`` to assert zero peer mutations (R4.6)."""
    return (
        _git(repo, "log", "--format=%H %s").stdout,
        _git(repo, "status", "--porcelain").stdout,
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
    (aw_home / "config").mkdir(parents=True, exist_ok=True)
    cfg_dir = tmp_path / "aw-config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    monkeypatch.setenv("AW_CONFIG_DIR", str(cfg_dir))
    monkeypatch.setenv("NO_COLOR", "1")
    return aw_home, cfg_dir


def _run_cli(
    argv: Sequence[str], capsys: pytest.CaptureFixture[str]
) -> Tuple[int, str, str]:
    rc = cli.main(list(argv))
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _assert_no_absolute_paths(text: str, forbidden: Sequence[str] = ()) -> None:
    assert _ABS_POSIX_PATH_RE.search(text) is None, f"Found POSIX abs path in:\n{text}"
    assert _ABS_WIN_PATH_RE.search(text) is None, f"Found Win abs path in:\n{text}"
    for tok in forbidden:
        assert tok not in text, f"Found forbidden path {tok!r} in:\n{text}"


def _write_project_json(
    repo: Path,
    *,
    federation_block: Any = None,
    preset: str = "private-target",
    records_backend: str = "repository",
    delivery_mode: str = "tracked",
) -> Path:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    pls, gps, _, _, _ = install_wizard.get_preset_defaults(preset)
    if records_backend == "repository-untracked":
        pls["records"] = "target-ignored"
        gps["records"] = "ignored"
    elif records_backend == "home":
        pls["records"] = "home-untracked"
        gps["records"] = "untracked"
    data: dict[str, Any] = {
        "schema_version": 2,
        "metadata_schema": 2,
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
    proj_file = cfg_dir / "project.json"
    proj_file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return proj_file


def _make_federated_repo(
    repo: Path,
    name: Optional[str],
    *,
    peers: Optional[Sequence[str]] = None,
    ref: Optional[str] = None,
    register: bool = True,
    aw_home: Optional[Path] = None,
) -> Path:
    _init_git_repo(repo)
    fed: Optional[dict[str, Any]] = None
    if name is not None:
        fed = {"name": name, "peers": list(peers or [])}
        if ref is not None:
            fed["ref"] = ref
    _write_project_json(repo, federation_block=fed)
    for sub in ("pending", "executed", "superseded", "not-executed"):
        (repo / ".aw" / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "specs" / "approved").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "specs" / "implemented").mkdir(
        parents=True, exist_ok=True
    )
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "README.md").write_text(
        "# Plans\n", encoding="utf-8"
    )
    (repo / ".aw" / ".gitignore").write_text(
        "/state/\n/config/local.json\n/records/runs/\n", encoding="utf-8"
    )
    _git(
        repo,
        "add",
        ".aw/.gitignore",
        ".aw/config/project.json",
        ".aw/records/plans/README.md",
    )
    _git(repo, "commit", "-q", "-m", f"init {name or repo.name}")
    if register:
        eff_home = str(aw_home) if aw_home is not None else os.environ["AW_HOME"]
        project_registry.register_or_update_project(
            repo_path=str(repo.resolve()),
            aw_home=eff_home,
            delivery_mode="tracked",
            records_backend="repository",
            enabled_hosts=["opencode", "claude", "antigravity"],
            federation_name=name,
        )
    return repo


def _create_plan(
    repo: Path,
    *,
    id6: str,
    set_id: str,
    order: int,
    slug: str,
    status: str = "approved",
    disposition: str = "pending",
    plan_role: str = "child",
    item_dependencies: str = "none",
    body: Optional[str] = None,
    commit: bool = True,
) -> Path:
    if body is None:
        e_state = "performed" if disposition == "executed" else "pending"
        v_res = "pass" if disposition == "executed" else "pending"
        v_obs = "verified output" if disposition == "executed" else ""
        box = "x" if disposition == "executed" else " "
        body = (
            "## Goal\n\n"
            f"Deliver {slug} cleanly.\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            f"- [{box}] E-01 Perform {slug}\n"
            "  - Depends on: none\n"
            "  - Expected outcome: Work completed.\n"
            f"  - Execution state: {e_state}\n\n"
            "## Project conventions discovered (Step 0)\n\n"
            "- Standard repository layout.\n\n"
            "## Findings\n\n"
            "None.\n\n"
            "## Proposed changes (ordered, validatable)\n\n"
            f"1. Implement {slug}.\n\n"
            "## Deferred / out of scope (with reason)\n\n"
            "None.\n\n"
            "## Scope check\n\n"
            "- Over-scope: none.\n"
            "- Under-scope: none.\n\n"
            "## Required tests / validation\n\n"
            "- Run unit tests.\n\n"
            "## Spec / documentation sync\n\n"
            "None.\n\n"
            "## Open questions\n\n"
            "None.\n\n"
            "## Validation and cross-check (verify before reporting done)\n\n"
            f"- [{box}] V-01 validates E-01\n"
            "  - Required evidence: Paste test output.\n"
            f"  - Observed evidence: {v_obs}\n"
            f"  - Result: {v_res}\n\n"
            "## Approval and execution gate\n\n"
            "- Size assessment: standard\n"
            "- Cohesion rationale: not required\n"
        )
    p = RecordBuilder(repo).plan(
        title=f"Plan {slug}",
        slug=slug,
        when="2026-12-11",
        id6=id6,
        set=set_id,
        order=order,
        plan_role=plan_role,
        status=status,
        disposition=disposition,
        item_dependencies=item_dependencies,
        body=body,
        scope_paths="README.md",
        work_kind="feature",
        priority="medium",
        approval='2026-12-11, human ("approved"): approved for test'
        if status in ("approved", "auto-approved", "executed")
        else None,
        readiness="go-pending-approval"
        if status in ("reviewed", "approved", "auto-approved", "executed")
        else None,
    )
    assert isinstance(p, Path)
    if commit:
        _git(repo, "add", ".aw/records")
        _git(repo, "commit", "-q", "-m", f"add plan {id6}")
    return p


def _create_orchestrator(
    repo: Path,
    *,
    id6: str,
    set_id: str,
    slug: str,
    child_rows: Sequence[Tuple[str, str, str, str]],
    status: str = "approved",
    commit: bool = True,
) -> Path:
    e_lines: List[str] = []
    v_lines: List[str] = []
    table_lines = [
        "## Child IPDs, sequence, and dependencies",
        "",
        "| Order | Id | What it does | Depends on |",
        "|---|---|---|---|",
    ]
    for idx, (ord_tok, id_cell, req_st, desc) in enumerate(child_rows, start=1):
        eid = f"E-{idx:02d}"
        vid = f"V-{idx:02d}"
        e_lines.append(
            f"- [ ] {eid} CONFIRM {id_cell} REACHED {req_st}\n"
            "  - Depends on: none\n"
            f"  - Expected outcome: Child `{id_cell}` reaches `{req_st}`.\n"
            "  - Execution state: pending"
        )
        v_lines.append(
            f"- [ ] {vid} validates {eid}\n"
            f"  - Required evidence: Confirm `{id_cell}` reached `{req_st}`.\n"
            "  - Observed evidence:\n"
            "  - Result: pending"
        )
        table_lines.append(f"| {ord_tok} | `{id_cell}` | {desc} | none |")

    body = (
        "## Goal\n\n"
        f"Coordinate Set `{set_id}`.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        + "\n\n".join(e_lines)
        + "\n\n"
        + "\n".join(table_lines)
        + "\n\n"
        "## Completion criteria (the whole Set is done only when)\n\n"
        "- All declared children are complete.\n\n"
        "## Cross-IPD validation\n\n"
        "- Verified per child.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "- Verified per child.\n\n"
        "## Open questions\n\n"
        "None.\n\n"
        "## Validation and cross-check (verify before reporting the Set complete)\n\n"
        + "\n\n".join(v_lines)
        + "\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )
    p = _create_plan(
        repo,
        id6=id6,
        set_id=set_id,
        order=0,
        slug=slug,
        status=status,
        disposition="pending",
        plan_role="orchestrator",
        item_dependencies="none",
        body=body,
        commit=False,
    )
    coverage_record.write(
        p,
        coverage_record.COVERAGE_PASS,
        model="test-model",
        tool="test",
        commit=False,
        repo=repo,
    )
    if commit:
        _git(repo, "add", ".aw/records")
        _git(repo, "commit", "-q", "-m", f"add orchestrator {id6}")
    return p


def _move_plan_to_executed(
    repo: Path, pending_path: Path, id6: str, *, commit: bool
) -> Path:
    exec_path = repo / ".aw" / "records" / "plans" / "executed" / pending_path.name
    exec_path.parent.mkdir(parents=True, exist_ok=True)
    text = pending_path.read_text(encoding="utf-8")
    text = text.replace("status: approved", "status: executed", 1)
    exec_path.write_text(text, encoding="utf-8")
    pending_path.unlink()
    ctx = project_context.resolve_project_context(target_repo=str(repo))
    artifact_meta.append(
        id6,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "message": "executed",
            },
            {
                "op": "finalize",
                "changed_paths": [],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [],
                "turns": [],
            },
            {"op": "unset", "fields": ["approval"]},
            {
                "op": "rename",
                "verb": "rename",
                "path": f"plans/executed/{pending_path.name}",
            },
        ],
        project_context=ctx,
        actor={"tool": "test"},
    )
    if commit:
        _git(repo, "add", "-A", ".aw/records")
        _git(repo, "commit", "-q", "-m", f"execute {id6}")
    return exec_path


def _check_edge_satisfied(repo: Path, token: str) -> Tuple[bool, str]:
    edge = rs.parse_dependency_token(token)
    return rs.edge_satisfied(edge, {"id6": "probe"}, {"repo": str(repo)}, {})


def _run_state(run_dir: Path) -> dict[str, Any]:
    return json.loads((run_dir / "state.json").read_text(encoding="utf-8"))


def _host_run(
    host_mod: Any,
    repo: Path,
    selectors: Sequence[str],
    *,
    allow_unavailable_peers: Optional[str] = None,
) -> Tuple[Path, List[str], str, str]:
    """Run a real host runner (`oc` or `agy`) with a local stubbed execute_item (no LLM calls)."""
    parser = host_mod.build_parser()
    argv = ["start", "--repo", str(repo), "--unattended", "--no-verify"]
    if allow_unavailable_peers is not None:
        argv.extend(["--allow-unavailable-peers", allow_unavailable_peers])
    argv.extend(selectors)
    args = parser.parse_args(argv)

    dispatched: List[str] = []

    def _fake_execute(
        rd: Path, st: dict[str, Any], it: dict[str, Any], *a: object, **kw: object
    ) -> None:
        dispatched.append(str(it["id6"]))
        it["status"] = "executed"
        host_mod.save_state(rd, st)

    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    with (
        mock.patch.object(rs, "enforce_red_ci_gate", return_value=None),
        mock.patch.object(
            rs,
            "enforce_main_typecheck_gate",
            return_value=mock.Mock(proceed=True, message=""),
        ),
        mock.patch.object(
            rs,
            "enforce_spec_edit_ack_gate",
            return_value=mock.Mock(proceed=True, message=""),
        ),
        mock.patch.object(rs, "enforce_overlapping_dirty_base_gate", return_value=None),
        mock.patch.object(
            rs,
            "enforce_orchestrator_probe_gate",
            return_value=mock.Mock(proceed=True, message=""),
        ),
        mock.patch.object(host_mod, "execute_item", _fake_execute),
        contextlib.redirect_stdout(stdout_buf),
        contextlib.redirect_stderr(stderr_buf),
    ):
        run_dir = host_mod.initialize_run(args)
        host_mod.run_queue(run_dir, retry_incomplete=False)
    return run_dir, dispatched, stdout_buf.getvalue(), stderr_buf.getvalue()


# --------------------------------------------------------------------------------------
# Dynamic and static federation shell completion (V-01 / E-01 / E-03)
# --------------------------------------------------------------------------------------


def test_e2e_federation_completion_static_and_dynamic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Static generators expose federation flags/subcommands across bash/zsh/fish, and
    complete_query dynamically completes aw config federation keys and aw attention --projects peers.
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    repo = _make_federated_repo(
        tmp_path / "beta",
        "beta",
        peers=["alpha", "gamma"],
        aw_home=aw_home,
    )
    (repo / ".aw" / "config" / "local.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "federation": {"paths": {"delta": str(tmp_path / "delta")}},
            }
        )
        + "\n",
        encoding="utf-8",
    )

    # 1. Static auto-introspection across bash, zsh, and fish
    tree = completion.introspect_cli_tree(completion._lazy_parser())
    fed_tokens = (
        "peers",
        "--prune",
        "--public",
        "--no-register",
        "--require-peers",
        "--federation",
        "--projects",
        "--check-peers",
        "--allow-unavailable-peers",
    )
    for shell_gen in (
        completion.generate_bash_completion,
        completion.generate_zsh_completion,
    ):
        script = shell_gen(tree)
        for token in fed_tokens:
            assert token in script, f"Missing {token!r} in {shell_gen.__name__}"
    fish_script = completion.generate_fish_completion(tree)
    assert "peers" in fish_script
    for token in fed_tokens:
        if token.startswith("--"):
            assert f"-l '{token[2:]}'" in fish_script, f"Missing {token!r} in fish"

    # 2. Dynamic aw config federation keys (get/set/unset + add/remove/is + --dir)
    cands_set = completion.complete_query(["aw", "config", "set", "fed"], 3, repo)
    assert cands_set == [
        "federation.name",
        "federation.paths.alpha",
        "federation.paths.delta",
        "federation.paths.gamma",
        "federation.peers",
        "federation.ref",
    ]
    cands_get_dir = completion.complete_query(
        ["aw", "config", "get", "--dir", str(repo), "federation.paths."], 5
    )
    assert cands_get_dir == [
        "federation.paths.alpha",
        "federation.paths.delta",
        "federation.paths.gamma",
    ]
    assert completion.complete_query(
        ["aw", "config", "add", "alpha", "to", "fed"], 5, repo
    ) == ["federation.peers"]
    assert completion.complete_query(
        ["aw", "config", "remove", "alpha", "from", "fed"], 5, repo
    ) == ["federation.peers"]
    assert completion.complete_query(
        ["aw", "config", "is", "alpha", "in", "fed"], 5, repo
    ) == ["federation.peers"]
    # Value slot of --dir still yields [] (filesystem fallback), not config keys
    assert (
        completion.complete_query(["aw", "config", "get", "--dir", ""], 4, repo) == []
    )

    # 3. Dynamic aw attention / aw next --projects declared peer names
    assert completion.complete_query(
        ["aw", "attention", "--projects", ""], 3, repo
    ) == ["alpha", "gamma"]
    assert completion.complete_query(["aw", "next", "--projects", "a"], 3, repo) == [
        "alpha"
    ]
    assert completion.complete_query(
        ["aw", "attention", "--projects", "alpha,"], 3, repo
    ) == ["alpha,gamma"]
    assert completion.complete_query(
        ["aw", "attention", "--dir", str(repo), "--projects=g"], 4
    ) == ["--projects=gamma"]


# --------------------------------------------------------------------------------------
# Acceptance Step 1: 3-repo scratch federation, aw project list, aw project peers (D10)
# --------------------------------------------------------------------------------------


def test_e2e_step01_three_repo_scratch_federation_project_list_and_peers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 1: 3-repo federation (alpha, beta, gamma) via aw install --name, aw config add,
    aw project list, and aw project peers [--public].
    """
    _isolate_env(monkeypatch, tmp_path)
    alpha = _init_git_repo(tmp_path / "alpha")
    beta = _init_git_repo(tmp_path / "beta")
    gamma = _init_git_repo(tmp_path / "gamma")

    for name, repo in (("alpha", alpha), ("beta", beta), ("gamma", gamma)):
        rc, out, err = _run_cli(["install", "--name", name, "--yes", str(repo)], capsys)
        assert rc == 0, f"install {name} failed: {out}\n{err}"

    for peer in ("alpha", "gamma"):
        rc, out, err = _run_cli(
            ["config", "add", peer, "to", "federation.peers", "--dir", str(beta)],
            capsys,
        )
        assert rc == 0, f"config add {peer} failed: {out}\n{err}"

    _git(beta, "add", ".aw/config/project.json")
    _git(beta, "commit", "-q", "-m", "commit beta federation peers")

    rc, out, err = _run_cli(["project", "list", "--json"], capsys)
    assert rc == 0, err
    plist = json.loads(out)
    fed_names = sorted(
        p["federation_name"]
        for p in plist["data"]["projects"]
        if p.get("federation_name")
    )
    assert fed_names == ["alpha", "beta", "gamma"]

    rc, out, err = _run_cli(
        ["project", "peers", "--dir", str(beta), "--json", "--public"], capsys
    )
    assert rc == 0, err
    _assert_no_absolute_paths(out, [str(tmp_path)])
    peers_data = json.loads(out)["data"]["peers"]
    by_name = {p["name"]: p for p in peers_data}
    assert set(by_name) == {"alpha", "gamma"}
    assert by_name["alpha"]["status"] == "resolved"
    assert by_name["alpha"]["root_source"] == "registry"
    assert by_name["gamma"]["status"] == "resolved"


# --------------------------------------------------------------------------------------
# Acceptance Step 2: bare origin remote lifecycle, local_ahead_hint, absent & --require-peers
# --------------------------------------------------------------------------------------


def test_e2e_step02_bare_origin_remote_lifecycle_absent_and_require_peers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 2: beta plan executed:alpha/<id6> across pending, finalized-unpushed (unsatisfied +
    local_ahead_hint), pushed+fetched (satisfied), absent peer (advisory/warning), and --require-peers.
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    bare = tmp_path / "alpha-origin.git"
    bare.mkdir()
    _git(bare, "init", "-q", "--bare", "-b", "main")

    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=[], aw_home=aw_home)
    _git(alpha, "remote", "add", "origin", str(bare))
    a_plan = _create_plan(
        alpha, id6="11bab-cac11", set_id="aset", order=1, slug="alpha-task"
    )
    _git(alpha, "push", "-q", "-u", "origin", "main")
    _git(alpha, "remote", "set-head", "origin", "main")

    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha"], aw_home=aw_home
    )
    b_plan = _create_plan(
        beta,
        id6="22beb-ded22",
        set_id="bset",
        order=1,
        slug="beta-task",
        item_dependencies="executed:alpha/11bab-cac11",
    )

    # 1. Pending in alpha: lint & check resolve edge cleanly, runner sees unsatisfied
    rc_lint, out_lint, _ = _run_cli(["ipd", "lint", str(b_plan)], capsys)
    assert rc_lint == 0, out_lint
    rc_chk, out_chk, _ = _run_cli(["check", "plans", "--dir", str(beta)], capsys)
    assert rc_chk == 0, out_chk
    sat, reason = _check_edge_satisfied(beta, "executed:alpha/11bab-cac11")
    assert not sat, reason

    # 2. Finalized locally in alpha, NOT pushed: still unsatisfied + local_ahead_hint (OQ-01)
    _move_plan_to_executed(alpha, a_plan, "11bab-cac11", commit=True)
    sat_unpushed, _ = _check_edge_satisfied(beta, "executed:alpha/11bab-cac11")
    assert not sat_unpushed
    res_unpushed = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_unpushed.status == federation.PEER_STATUS_RESOLVED
    assert res_unpushed.ref_name == "refs/remotes/origin/main"
    assert res_unpushed.local_ahead_hint is not None

    # 3. Pushed to bare origin and fetched: satisfied!
    _git(alpha, "push", "-q", "origin", "main")
    _git(alpha, "fetch", "-q", "origin")
    sat_pushed, _ = _check_edge_satisfied(beta, "executed:alpha/11bab-cac11")
    assert sat_pushed

    # 4. Alpha moved away: lint advisory exit 0, check warning; --require-peers exits 1 in both
    moved = tmp_path / "alpha-away"
    shutil.move(str(alpha), str(moved))
    rc_lint_abs, out_lint_abs, _ = _run_cli(["ipd", "lint", str(b_plan)], capsys)
    assert rc_lint_abs == 0
    assert "unavailable" in out_lint_abs.lower()

    rc_chk_abs, out_chk_abs, _ = _run_cli(
        ["check", "plans", "--dir", str(beta), "--agent"], capsys
    )
    assert "check.ipd-dependency-peer-unavailable" in out_chk_abs

    rc_lint_req, out_lint_req, _ = _run_cli(
        ["ipd", "lint", "--require-peers", str(b_plan)], capsys
    )
    assert rc_lint_req == 1, out_lint_req
    rc_chk_req, out_chk_req, _ = _run_cli(
        ["check", "plans", "--dir", str(beta), "--require-peers", "--agent"], capsys
    )
    assert rc_chk_req == 1, out_chk_req


# --------------------------------------------------------------------------------------
# Acceptance Step 3: aw ipd dependencies set rejects undeclared peer even with --allow-dangling
# --------------------------------------------------------------------------------------


def test_e2e_step03_dependencies_set_rejects_undeclared_peer_even_with_allow_dangling(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 3: aw ipd dependencies set refuses an undeclared peer with and without --allow-dangling."""
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha"], aw_home=aw_home
    )
    _create_plan(beta, id6="22beb-ded22", set_id="bset", order=1, slug="beta-task")

    for extra in ([], ["--allow-dangling"]):
        rc, out, err = _run_cli(
            [
                "ipd",
                "dependencies",
                "set",
                "22beb-ded22",
                "executed:gamma/33gag-hah33",
                "--dir",
                str(beta),
                "--yes",
                *extra,
            ],
            capsys,
        )
        assert rc != 0
        combined = (out + err).lower()
        assert "undeclared" in combined or "gamma" in combined


# --------------------------------------------------------------------------------------
# Acceptance Step 4: Orchestrator CONFIRM row, IPD-S408 unavailable info, board & execute-set
# --------------------------------------------------------------------------------------


def test_e2e_step04_orchestrator_confirm_row_s408_info_and_board(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 4: Orchestrator with CONFIRM alpha/<id6> REACHED executed conforms when alpha is
    present, reports IPD-S408 unavailable info (exit 0) when alpha is absent, and displays
    read-only in aw ipd board and aw ipd execute-set --plan-only.
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=[], aw_home=aw_home)
    _create_plan(alpha, id6="11bab-cac11", set_id="aset", order=1, slug="alpha-child")

    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha"], aw_home=aw_home
    )
    orch = _create_orchestrator(
        beta,
        id6="22beb-ded44",
        set_id="bset",
        slug="beta-orch",
        child_rows=[("01", "alpha/11bab-cac11", "executed", "Alpha child task")],
    )

    rc_present, out_present, _ = _run_cli(
        ["ipd", "lint", "--phase", "pre-execution", str(orch)], capsys
    )
    assert rc_present == 0, out_present

    rc_board, out_board, _ = _run_cli(["ipd", "board", "--dir", str(beta)], capsys)
    assert rc_board == 0, out_board
    assert "alpha/11bab-cac11" in out_board

    rc_plan, out_plan, _ = _run_cli(
        ["ipd", "execute-set", "bset", "--plan-only", "--dir", str(beta)], capsys
    )
    assert rc_plan == 0, out_plan
    assert "alpha/11bab-cac11" in out_plan

    # Move alpha away: IPD-S408 emits visible info note and lint stays exit 0
    shutil.move(str(alpha), str(tmp_path / "alpha-away"))
    rc_absent, out_absent, _ = _run_cli(
        ["ipd", "lint", "--phase", "pre-execution", "--detail", str(orch)], capsys
    )
    assert rc_absent == 0, out_absent
    assert "IPD-S408" in out_absent
    assert "unavailable" in out_absent.lower()


# --------------------------------------------------------------------------------------
# Acceptance Step 5: aw attention --federation text, JSON (peers[].name), and --public
# --------------------------------------------------------------------------------------


def test_e2e_step05_attention_federation_text_json_and_public(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 5: aw attention --federation text and JSON with items from alpha/beta/gamma,
    project field, canonical peers[].name (OQ-03), and zero absolute paths under --public.
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=[], aw_home=aw_home)
    _create_plan(alpha, id6="11bab-cac11", set_id="aset", order=1, slug="alpha-work")

    gamma = _make_federated_repo(tmp_path / "gamma", "gamma", peers=[], aw_home=aw_home)
    _create_plan(gamma, id6="33gag-hah33", set_id="gset", order=1, slug="gamma-work")

    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha", "gamma"], aw_home=aw_home
    )
    _create_plan(
        beta,
        id6="22beb-ded22",
        set_id="bset",
        order=1,
        slug="beta-work",
        item_dependencies="executed:alpha/11bab-cac11",
    )

    rc_txt, out_txt, _ = _run_cli(
        ["attention", "--dir", str(beta), "--federation", "--public"], capsys
    )
    assert rc_txt == 0, out_txt
    _assert_no_absolute_paths(out_txt, [str(tmp_path)])
    for id6 in ("11bab-cac11", "22beb-ded22", "33gag-hah33"):
        assert id6 in out_txt

    rc_json, out_json, _ = _run_cli(
        [
            "attention",
            "--dir",
            str(beta),
            "--federation",
            "--format",
            "json",
            "--public",
        ],
        capsys,
    )
    assert rc_json == 0, out_json
    _assert_no_absolute_paths(out_json, [str(tmp_path)])
    payload = json.loads(out_json)
    items = payload["items"]
    by_id = {(it["project"], it["id"]): it for it in items}
    assert ("alpha", "11bab-cac11") in by_id
    assert ("beta", "22beb-ded22") in by_id
    assert ("gamma", "33gag-hah33") in by_id
    peers = payload["peers"]
    assert {p["name"] for p in peers} == {"alpha", "gamma"}
    assert all("alias" not in p for p in peers)


# --------------------------------------------------------------------------------------
# Acceptance Step 6: aw oc run hold, release, and unmodified alpha git state
# --------------------------------------------------------------------------------------


def test_e2e_step06_oc_run_hold_release_and_read_only_peer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step 6: aw oc run holds beta item with peer-unavailable:alpha when alpha is absent,
    releases once alpha executes, and leaves alpha git status/log completely unchanged (R4.6).
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=[], aw_home=aw_home)
    a_plan = _create_plan(
        alpha, id6="11bab-cac11", set_id="aset", order=1, slug="alpha-work"
    )

    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha"], aw_home=aw_home
    )
    _create_plan(
        beta,
        id6="22beb-ded22",
        set_id="bset",
        order=1,
        slug="beta-work",
        item_dependencies="executed:alpha/11bab-cac11",
    )

    # Absent alpha -> held with peer-unavailable:alpha
    moved = tmp_path / "alpha-away"
    shutil.move(str(alpha), str(moved))
    rd1, disp1, _, _ = _host_run(oc_runipd, beta, ["22beb-ded22"])
    st1 = _run_state(rd1)
    assert disp1 == []
    assert st1["queue"][0]["status"] == "fail-depend"
    assert st1["queue"][0]["unsatisfied_dependency_reasons"][
        "executed:alpha/11bab-cac11"
    ].startswith("peer-unavailable:alpha")

    # Restore alpha, execute alpha's plan, snapshot alpha, then run beta -> released & alpha untouched
    shutil.move(str(moved), str(alpha))
    _move_plan_to_executed(alpha, a_plan, "11bab-cac11", commit=True)
    snap_before = _git_snapshot(alpha)
    rd2, disp2, _, _ = _host_run(oc_runipd, beta, ["22beb-ded22"])
    st2 = _run_state(rd2)
    assert disp2 == ["22beb-ded22"]
    assert st2["queue"][0]["status"] == "executed"
    assert _git_snapshot(alpha) == snap_before
    assert _git_snapshot(alpha)[1] == ""


# --------------------------------------------------------------------------------------
# Acceptance Step 7: Fresh aw install registry write and unwritable AW_HOME warning
# --------------------------------------------------------------------------------------


def test_e2e_step07_install_registry_write_and_unwritable_aw_home_warning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 7: Fresh aw install --name writes registry entry; unwritable AW_HOME succeeds
    (exit 0) with a warning naming aw project attach.
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    repo1 = _init_git_repo(tmp_path / "fresh-alpha")
    rc1, out1, err1 = _run_cli(
        ["install", "--name", "fresh-alpha", "--yes", str(repo1)], capsys
    )
    assert rc1 == 0, f"{out1}\n{err1}"
    infos = project_registry.list_registered_projects(aw_home=str(aw_home))
    assert any(i.entry.federation_name == "fresh-alpha" for i in infos)

    # Unwritable AW_HOME (file blocking config directory) -> exit 0 + warning naming aw project attach
    blocked_home = tmp_path / "unwritable-home"
    blocked_home.write_text("not a directory\n", encoding="utf-8")
    monkeypatch.setenv("AW_HOME", str(blocked_home))
    repo2 = _init_git_repo(tmp_path / "warn-beta")
    rc2, out2, err2 = _run_cli(
        ["install", "--name", "warn-beta", "--yes", str(repo2)], capsys
    )
    assert rc2 == 0, f"{out2}\n{err2}"
    assert "aw project attach" in (out2 + err2)


# --------------------------------------------------------------------------------------
# Acceptance Step 8: Cross-machine copy with local.json federation.paths provenance
# --------------------------------------------------------------------------------------


def test_e2e_step08_cross_machine_copy_with_local_json_binding_provenance(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 8: Copy beta to another path with empty AW_HOME and a local.json federation.paths
    pin; edge resolves through local-binding and provenance names that source.
    """
    aw_home_a, _ = _isolate_env(monkeypatch, tmp_path)
    alpha = _make_federated_repo(
        tmp_path / "machine-a" / "alpha", "alpha", aw_home=aw_home_a
    )
    a_plan = _create_plan(
        alpha, id6="11bab-cac11", set_id="aset", order=1, slug="alpha-work"
    )
    _move_plan_to_executed(alpha, a_plan, "11bab-cac11", commit=True)

    beta_orig = _make_federated_repo(
        tmp_path / "machine-a" / "beta", "beta", peers=["alpha"], aw_home=aw_home_a
    )
    _create_plan(
        beta_orig,
        id6="22beb-ded22",
        set_id="bset",
        order=1,
        slug="beta-work",
        item_dependencies="executed:alpha/11bab-cac11",
    )

    # Simulate second machine: fresh empty AW_HOME, non-sibling beta copy, local.json pin
    aw_home_b = tmp_path / "machine-b-home"
    (aw_home_b / "config").mkdir(parents=True)
    monkeypatch.setenv("AW_HOME", str(aw_home_b))
    beta_copy = tmp_path / "machine-b" / "isolated-beta"
    shutil.copytree(beta_orig, beta_copy)

    rc_set, out_set, err_set = _run_cli(
        [
            "config",
            "set",
            "federation.paths.alpha",
            str(alpha),
            "--dir",
            str(beta_copy),
        ],
        capsys,
    )
    assert rc_set == 0, f"{out_set}\n{err_set}"

    rc_peers, out_peers, _ = _run_cli(
        ["project", "peers", "--dir", str(beta_copy), "--json"], capsys
    )
    assert rc_peers == 0, out_peers
    peer_rec = json.loads(out_peers)["data"]["peers"][0]
    assert peer_rec["name"] == "alpha"
    assert peer_rec["status"] == "resolved"
    assert peer_rec["root_source"] == federation.ROOT_SOURCE_LOCAL_BINDING

    sat, _ = _check_edge_satisfied(beta_copy, "executed:alpha/11bab-cac11")
    assert sat


# --------------------------------------------------------------------------------------
# Acceptance Step 10: id6 collision, gamma -> beta -> alpha chain, and OQ-02 Set targets
# --------------------------------------------------------------------------------------


def test_e2e_step10_id6_collision_depth_chain_and_oq02_set_targets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 10: Deliberate id6 collision between alpha and beta, gamma -> beta -> alpha depth
    chain ordering, and resolved OQ-02 Set targets (executed/exists accepted; state:set rejected).
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    shared_id6 = "12kef-min34"

    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=[], aw_home=aw_home)
    a_plan = _create_plan(
        alpha, id6=shared_id6, set_id="aset", order=1, slug="alpha-shared-id"
    )

    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha"], aw_home=aw_home
    )
    _create_plan(
        beta,
        id6=shared_id6,
        set_id="bset",
        order=1,
        slug="beta-shared-id",
        item_dependencies=f"executed:alpha/{shared_id6}",
    )

    gamma = _make_federated_repo(
        tmp_path / "gamma", "gamma", peers=["alpha", "beta"], aw_home=aw_home
    )
    _create_plan(
        gamma,
        id6="33gag-hah33",
        set_id="gset",
        order=1,
        slug="gamma-downstream",
        item_dependencies=f"executed:beta/{shared_id6}",
    )

    rc, out, _ = _run_cli(
        [
            "attention",
            "--dir",
            str(gamma),
            "--federation",
            "-o",
            "depth",
            "--format",
            "json",
        ],
        capsys,
    )
    assert rc == 0, out
    items = json.loads(out)["items"]
    plan_order = [(it["project"], it["id"]) for it in items if it["tree"] == "plans"]
    assert ("alpha", shared_id6) in plan_order
    assert ("beta", shared_id6) in plan_order
    assert ("gamma", "33gag-hah33") in plan_order
    assert plan_order.index(("alpha", shared_id6)) < plan_order.index(
        ("beta", shared_id6)
    )
    assert plan_order.index(("beta", shared_id6)) < plan_order.index(
        ("gamma", "33gag-hah33")
    )

    # Resolved OQ-02 Set targets: executed:<name>/set/<setid>, exists:set:<name>/set/<setid>, reject state:set:...
    exec_deps, _, exec_err = S.parse_item_dependencies("executed:alpha/set/aset")
    exists_deps, _, exists_err = S.parse_item_dependencies("exists:set:alpha/set/aset")
    assert exec_err is None and exists_err is None
    assert exec_deps[0].target_type == "set" and exec_deps[0].project == "alpha"
    assert exists_deps[0].target_type == "set" and exists_deps[0].project == "alpha"
    assert _check_edge_satisfied(beta, "exists:set:alpha/set/aset")[0] is True
    assert _check_edge_satisfied(beta, "executed:alpha/set/aset")[0] is False
    _move_plan_to_executed(alpha, a_plan, shared_id6, commit=True)
    assert _check_edge_satisfied(beta, "executed:alpha/set/aset")[0] is True

    bad_deps, _, bad_err = S.parse_item_dependencies(
        "state:set:executed:alpha/set/aset"
    )
    assert (
        bad_deps == []
        and bad_err is not None
        and "state edge does not support 'set'" in bad_err
    )


# --------------------------------------------------------------------------------------
# Acceptance Step 11: Orchestrator retirement refusals and retirement on peer executed
# --------------------------------------------------------------------------------------


def test_e2e_step11_orchestrator_retirement_refusals_and_completion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step 11: Orchestrator in beta with qualified alpha child refuses with
    peer-children-unfinished while pending, peer-unavailable while absent, and retires once executed.
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=[], aw_home=aw_home)
    a_plan = _create_plan(
        alpha, id6="11bab-cac11", set_id="aset", order=1, slug="alpha-child"
    )

    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha"], aw_home=aw_home
    )
    _create_orchestrator(
        beta,
        id6="22beb-ded44",
        set_id="bset",
        slug="beta-orch",
        child_rows=[("01", "alpha/11bab-cac11", "executed", "Alpha child")],
    )

    # 1. Pending in alpha -> peer-children-unfinished
    dec1 = rs.evaluate_set_retirement(beta, "bset")
    assert not dec1.eligible
    assert dec1.reason == rs.RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED

    # 2. Alpha absent -> peer-unavailable
    moved = tmp_path / "alpha-away"
    shutil.move(str(alpha), str(moved))
    dec2 = rs.evaluate_set_retirement(beta, "bset")
    assert not dec2.eligible
    assert dec2.reason == rs.RETIRE_REFUSED_PEER_UNAVAILABLE

    # 3. Restore alpha and execute -> eligible to retire
    shutil.move(str(moved), str(alpha))
    _move_plan_to_executed(alpha, a_plan, "11bab-cac11", commit=True)
    dec3 = rs.evaluate_set_retirement(beta, "bset")
    assert dec3.eligible, dec3


# --------------------------------------------------------------------------------------
# Acceptance Step 12: Zero-remote ref authority vs working-tree move (OQ-01, D6)
# --------------------------------------------------------------------------------------


def test_e2e_step12_zero_remote_ref_authority_vs_working_tree_move(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step 12: Zero-remote local-only alpha ignores uncommitted working-tree move to executed/;
    committing on main satisfies the edge and provenance records ref + commit hash.
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=[], aw_home=aw_home)
    a_plan = _create_plan(
        alpha, id6="11bab-cac11", set_id="aset", order=1, slug="alpha-task"
    )

    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha"], aw_home=aw_home
    )
    # Working-tree move without committing -> still unsatisfied
    _move_plan_to_executed(alpha, a_plan, "11bab-cac11", commit=False)
    assert _check_edge_satisfied(beta, "executed:alpha/11bab-cac11")[0] is False

    # Commit on alpha's main -> satisfied with ref + commit provenance
    _git(alpha, "add", "-A", ".aw/records")
    _git(alpha, "commit", "-q", "-m", "commit executed alpha plan")
    expected_sha = _git(alpha, "rev-parse", "HEAD").stdout.strip()
    res = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res.status == federation.PEER_STATUS_RESOLVED
    assert res.ref_name == "refs/heads/main"
    assert res.commit_hash == expected_sha
    assert _check_edge_satisfied(beta, "executed:alpha/11bab-cac11")[0] is True


# --------------------------------------------------------------------------------------
# Acceptance Step 13: undeclared-peer, ambiguous-peer vs worktree collapse, self-qualified
# --------------------------------------------------------------------------------------


def test_e2e_step13_verdicts_undeclared_ambiguous_worktree_collapse_and_self_qualified(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 13: undeclared-peer is always an error (present or absent), two distinct registered
    alpha repos yield ambiguous-peer while two worktrees of one repo collapse cleanly, and a
    self-qualified edge is rewritten by dependencies set and warned by lint.
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    alpha1 = _make_federated_repo(
        tmp_path / "alpha1", "alpha", peers=[], aw_home=aw_home
    )
    _create_plan(alpha1, id6="11bab-cac11", set_id="aset", order=1, slug="alpha-one")

    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha"], aw_home=aw_home
    )
    _create_plan(beta, id6="22beb-ded11", set_id="bset", order=1, slug="beta-one")

    # 1. Undeclared peer 'gamma' is an error whether gamma exists or not (D1)
    gamma = _make_federated_repo(tmp_path / "gamma", "gamma", peers=[], aw_home=aw_home)
    _create_plan(gamma, id6="33gag-hah33", set_id="gset", order=1, slug="gamma-one")
    b_undecl = _create_plan(
        beta,
        id6="22beb-ded22",
        set_id="bset",
        order=2,
        slug="beta-undecl",
        item_dependencies="executed:gamma/33gag-hah33",
    )
    rc_present, out_present, _ = _run_cli(["ipd", "lint", str(b_undecl)], capsys)
    assert rc_present == 1
    assert "undeclared" in out_present.lower()
    shutil.move(str(gamma), str(tmp_path / "gamma-away"))
    rc_absent, out_absent, _ = _run_cli(["ipd", "lint", str(b_undecl)], capsys)
    assert rc_absent == 1
    assert "undeclared" in out_absent.lower()

    # 2. Two worktrees of alpha1 collapse cleanly (D5)
    wt_path = tmp_path / "alpha1-wt"
    _git(alpha1, "worktree", "add", "-q", "-b", "wt-branch", str(wt_path))
    project_registry.register_or_update_project(
        repo_path=str(wt_path.resolve()),
        aw_home=str(aw_home),
        delivery_mode="tracked",
        records_backend="repository",
        enabled_hosts=["opencode"],
        federation_name="alpha",
    )
    res_wt = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_wt.status == federation.PEER_STATUS_RESOLVED

    # 3. Second distinct repo named alpha yields ambiguous-peer (D5)
    _make_federated_repo(tmp_path / "alpha2", "alpha", peers=[], aw_home=aw_home)
    res_ambig = federation.resolve_peer(beta, "alpha", aw_home=str(aw_home))
    assert res_ambig.status == federation.PEER_STATUS_AMBIGUOUS
    assert len(res_ambig.candidates) >= 2

    # 4. Self-qualified edge: lint warns (D9) and aw ipd dependencies set rewrites to unqualified
    b_self = _create_plan(
        beta,
        id6="22beb-ded33",
        set_id="bset",
        order=3,
        slug="beta-self-qual",
        item_dependencies="executed:beta/22beb-ded11",
    )
    rc_self_lint, out_self_lint, _ = _run_cli(
        ["ipd", "lint", "--detail", str(b_self)], capsys
    )
    assert rc_self_lint == 0, out_self_lint
    assert "self" in out_self_lint.lower()

    rc_set, out_set, _ = _run_cli(
        [
            "ipd",
            "dependencies",
            "set",
            "22beb-ded33",
            "executed:beta/22beb-ded11",
            "--dir",
            str(beta),
            "--yes",
        ],
        capsys,
    )
    assert rc_set == 0, out_set
    ctx_beta = project_context.resolve_project_context(target_repo=str(beta))
    st_after = artifact_meta.read("22beb-ded33", project_context=ctx_beta)
    assert st_after is not None
    assert st_after.fields.get("item_dependencies") == "executed:22beb-ded11"


# --------------------------------------------------------------------------------------
# Acceptance Step 14: --allow-unavailable-peers '<why>' recorded in aw runs; empty refused
# --------------------------------------------------------------------------------------


def test_e2e_step14_allow_unavailable_peers_recorded_in_aw_runs_and_empty_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 14: --allow-unavailable-peers '<why>' releases held item and shows in aw runs;
    empty or whitespace justification is refused (D7).
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha"], aw_home=aw_home
    )
    _create_plan(
        beta,
        id6="22beb-ded22",
        set_id="bset",
        order=1,
        slug="beta-work",
        item_dependencies="executed:alpha/11bab-cac11",
    )

    # Empty / whitespace justification refused
    for bad in ("", "   "):
        with pytest.raises(SystemExit) as exc_info:
            _host_run(oc_runipd, beta, ["22beb-ded22"], allow_unavailable_peers=bad)
        assert exc_info.value.code != 0

    # Non-empty justification releases item and appears in aw runs
    why = "contractor release without dealer repo"
    rd, disp, _, _ = _host_run(
        oc_runipd, beta, ["22beb-ded22"], allow_unavailable_peers=why
    )
    assert disp == ["22beb-ded22"]
    assert _run_state(rd)["queue"][0]["status"] == "executed"

    rc_runs, out_runs, _ = _run_cli(["runs", "--dir", str(beta), "--json"], capsys)
    assert rc_runs == 0, out_runs
    assert why in out_runs


# --------------------------------------------------------------------------------------
# Acceptance Step 15: Identical step 6 outcomes on both aw oc run and aw agy run (D12)
# --------------------------------------------------------------------------------------


def test_e2e_step15_dual_host_oc_and_agy_identical_outcomes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Step 15: Hold and release outcomes match identically between aw oc run and aw agy run."""
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=[], aw_home=aw_home)
    a_plan = _create_plan(
        alpha, id6="11bab-cac11", set_id="aset", order=1, slug="alpha-work"
    )

    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha"], aw_home=aw_home
    )
    _create_plan(
        beta,
        id6="22beb-ded22",
        set_id="bset",
        order=1,
        slug="beta-work",
        item_dependencies="executed:alpha/11bab-cac11",
    )

    # Hold parity while alpha is absent
    moved = tmp_path / "alpha-away"
    shutil.move(str(alpha), str(moved))
    rd_oc_hold, disp_oc_hold, _, _ = _host_run(oc_runipd, beta, ["22beb-ded22"])
    rd_agy_hold, disp_agy_hold, _, _ = _host_run(agy_runipd, beta, ["22beb-ded22"])
    assert disp_oc_hold == disp_agy_hold == []
    st_oc_hold = _run_state(rd_oc_hold)["queue"][0]
    st_agy_hold = _run_state(rd_agy_hold)["queue"][0]
    assert st_oc_hold["status"] == st_agy_hold["status"] == "fail-depend"
    assert st_oc_hold["unsatisfied_dependency_reasons"][
        "executed:alpha/11bab-cac11"
    ].startswith("peer-unavailable:alpha")
    assert st_agy_hold["unsatisfied_dependency_reasons"][
        "executed:alpha/11bab-cac11"
    ].startswith("peer-unavailable:alpha")

    # Release parity once alpha executes; alpha untouched
    shutil.move(str(moved), str(alpha))
    _move_plan_to_executed(alpha, a_plan, "11bab-cac11", commit=True)
    snap = _git_snapshot(alpha)
    rd_oc_rel, disp_oc_rel, _, _ = _host_run(oc_runipd, beta, ["22beb-ded22"])
    rd_agy_rel, disp_agy_rel, _, _ = _host_run(agy_runipd, beta, ["22beb-ded22"])
    assert disp_oc_rel == disp_agy_rel == ["22beb-ded22"]
    assert (
        _run_state(rd_oc_rel)["queue"][0]["status"]
        == _run_state(rd_agy_rel)["queue"][0]["status"]
        == "executed"
    )
    assert _git_snapshot(alpha) == snap


# --------------------------------------------------------------------------------------
# Acceptance Step 16: Unsupported backends (companion and home) refused everywhere (D8(b))
# --------------------------------------------------------------------------------------


def test_e2e_step16_unsupported_backend_refusals_companion_and_home(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Step 16: public-target-private-companion and home backends refuse aw install --name,
    aw config set federation.name, report federation-unsupported-backend:<backend> in aw check,
    and resolve as unavailable with that reason when referenced as a peer.
    """
    aw_home, _ = _isolate_env(monkeypatch, tmp_path)

    # 1. aw install --name refuses both companion preset and home records backend
    comp_repo = _init_git_repo(tmp_path / "comp-repo")
    comp_dir = tmp_path / "comp-store"
    rc_i_comp, out_i_comp, err_i_comp = _run_cli(
        [
            "install",
            "--preset",
            "public-target-private-companion",
            "--companion-dir",
            str(comp_dir),
            "--name",
            "comp-peer",
            "--yes",
            str(comp_repo),
        ],
        capsys,
    )
    assert rc_i_comp != 0
    assert "federation-unsupported-backend:companion" in (out_i_comp + err_i_comp)

    home_repo = _init_git_repo(tmp_path / "home-repo")
    rc_i_home, out_i_home, err_i_home = _run_cli(
        [
            "install",
            "--preset",
            "local-only",
            "--records-backend",
            "home",
            "--name",
            "home-peer",
            "--yes",
            str(home_repo),
        ],
        capsys,
    )
    assert rc_i_home != 0
    assert "federation-unsupported-backend:home" in (out_i_home + err_i_home)

    # 2. Install without --name, then verify aw config refuses, aw check flags hand-written block,
    #    and peer resolution reports unavailable with federation-unsupported-backend:<backend>
    for label, preset, backend, extra_args in (
        (
            "comp-peer",
            "public-target-private-companion",
            "companion",
            [
                "--preset",
                "public-target-private-companion",
                "--companion-dir",
                str(tmp_path / "comp2"),
            ],
        ),
        (
            "home-peer",
            "local-only",
            "home",
            ["--preset", "local-only", "--records-backend", "home"],
        ),
    ):
        repo = _init_git_repo(tmp_path / label)
        rc_ok, out_ok, err_ok = _run_cli(
            ["install", *extra_args, "--yes", str(repo)], capsys
        )
        assert rc_ok == 0, f"{out_ok}\n{err_ok}"

        rc_cfg, out_cfg, err_cfg = _run_cli(
            ["config", "set", "federation.name", label, "--dir", str(repo)], capsys
        )
        assert rc_cfg != 0
        assert f"federation-unsupported-backend:{backend}" in (out_cfg + err_cfg)

        # Hand-write federation block -> aw check flags it
        ctx_unsup = project_context.resolve_project_context(
            target_repo=str(repo), aw_home=str(aw_home)
        )
        proj_path = Path(ctx_unsup.physical_classes["config_project"])
        data = json.loads(proj_path.read_text(encoding="utf-8"))
        data["federation"] = {"name": label, "peers": []}
        proj_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

        rc_chk, out_chk, err_chk = _run_cli(
            ["check", "plans", "--dir", str(repo), "--agent", "--verbose"], capsys
        )
        assert rc_chk == 1
        assert "check.federation-unsupported-backend" in (out_chk + err_chk)
        assert f"federation-unsupported-backend:{backend}" in (out_chk + err_chk)

        # Resolve as a peer from a repository-backed beta -> unavailable with that reason
        beta = _make_federated_repo(
            tmp_path / f"beta-for-{backend}",
            f"beta-{backend}",
            peers=[label],
            aw_home=aw_home,
        )
        (beta / ".aw" / "config" / "local.json").write_text(
            json.dumps(
                {"schema_version": 2, "federation": {"paths": {label: str(repo)}}}
            )
            + "\n",
            encoding="utf-8",
        )
        res = federation.resolve_peer(beta, label, aw_home=str(aw_home))
        assert res.status == federation.PEER_STATUS_UNAVAILABLE
        assert res.reason == f"federation-unsupported-backend:{backend}"
