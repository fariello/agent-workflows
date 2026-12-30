"""Dual-host behavioral tests for federated runner integration (Set awfed Order 06, IPD 71nib-dif59).

Covers backlog 41gun-meg27 requirements R4.4, R4.6, R7.1, decisions D1, D2, D3, D5, D6, D7,
D9, and D12, resolved OQ-01/OQ-02, and acceptance steps 6, 11, 12, 14, and 15 through real
git repositories, real metadata logs, and real runner/viewer entry points across both
OpenCode (`oc`) and Antigravity (`agy`) hosts (plus flag-forwarding parity on `codex` and `kiro`).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional, Sequence
from unittest import mock

import pytest

from agent_workflows import artifact_meta
from agent_workflows import coverage_record
from agent_workflows import install_wizard
from agent_workflows import ipd_schema
from agent_workflows import project_context
from agent_workflows import project_registry
from agent_workflows import run_viewer
from agent_workflows import runner_shared as rs
from agent_workflows.runners import agy as agy_runipd
from agent_workflows.runners import codex as codex_runipd
from agent_workflows.runners import kiro as kiro_runipd
from agent_workflows.runners import oc as oc_runipd
from tests.record_builder import RecordBuilder


# --------------------------------------------------------------------------------------
# Test helpers: real git repos, real metadata logs, isolated AW_HOME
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


def _git_snapshot(repo: Path) -> tuple[str, str]:
    """Return ``(git log --oneline, git status --porcelain)`` to verify zero peer mutation (R4.6)."""
    log_out = _git(repo, "log", "--format=%H %s").stdout
    status_out = _git(repo, "status", "--porcelain").stdout
    return log_out, status_out


def _write_project_json(
    repo: Path,
    *,
    federation_block: Any = None,
    preset: str = "private-target",
    records_backend: str = "repository",
) -> Path:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    pls, gps, _, _, _ = install_wizard.get_preset_defaults(preset)
    data: dict[str, Any] = {
        "schema_version": 2,
        "metadata_schema": 2,
        "preset": preset,
        "role": "target",
        "placements": pls,
        "git_policies": gps,
        "enabled_hosts": ["opencode", "claude", "antigravity"],
        "non_secret_consent": {},
        "delivery_mode": "tracked",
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
) -> Path:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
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
    """Author a lint-conforming IPD plan with real metadata log and review attestation."""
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


def _create_federated_orchestrator(
    repo: Path,
    *,
    id6: str,
    set_id: str,
    slug: str,
    child_rows: Sequence[tuple[str, str, str, str]],
    status: str = "approved",
    commit: bool = True,
) -> Path:
    """Author a lint-conforming orchestrator plan with local and/or qualified peer child rows.

    Each tuple in ``child_rows`` is ``(order_token, id_cell, required_status, description)``.
    """
    e_lines: list[str] = []
    v_lines: list[str] = []
    table_lines: list[str] = [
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
    """Move a plan from pending/ to executed/ and update its metadata log."""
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
            {
                "op": "unset",
                "fields": ["approval"],
            },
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


def _write_local_pin(repo: Path, peer_name: str, peer_path: Path) -> None:
    local_file = repo / ".aw" / "config" / "local.json"
    local_file.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {}
    if local_file.is_file():
        data = json.loads(local_file.read_text(encoding="utf-8"))
    data.setdefault("schema_version", 2)
    fed = data.setdefault("federation", {})
    paths = fed.setdefault("paths", {})
    paths[peer_name] = str(peer_path)
    local_file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _host_initialize_and_run(
    host_mod: Any,
    repo: Path,
    selectors: Sequence[str],
    *,
    allow_unavailable_peers: Optional[str] = None,
    prepare_only: bool = False,
) -> tuple[Path, list[str], str, str]:
    """Initialize and run a queue through a real host runner (`oc` or `agy`) with fake execute_item."""
    parser = host_mod.build_parser()
    argv = ["start", "--repo", str(repo), "--unattended", "--no-verify"]
    if prepare_only:
        argv.append("--prepare-only")
    if allow_unavailable_peers is not None:
        argv.extend(["--allow-unavailable-peers", allow_unavailable_peers])
    argv.extend(selectors)
    args = parser.parse_args(argv)

    dispatched: list[str] = []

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
        if not prepare_only:
            host_mod.run_queue(run_dir, retry_incomplete=False)
    return run_dir, dispatched, stdout_buf.getvalue(), stderr_buf.getvalue()


@pytest.fixture
def isolated_aw_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    aw_home = tmp_path / "aw-home"
    (aw_home / "config").mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))
    return aw_home


# --------------------------------------------------------------------------------------
# V-01: Preflight, peer-unavailable gating, ref authority, OQ-02 Set targets, D2 collisions
# --------------------------------------------------------------------------------------


def test_preflight_blocks_undeclared_and_ambiguous_peer_but_allows_unavailable(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-01/V-01: undeclared-peer and ambiguous-peer fail preflight; unavailable passes preflight."""
    alpha1 = _make_federated_repo(tmp_path / "alpha-one", "alpha")
    alpha2 = _make_federated_repo(tmp_path / "alpha-two", "alpha")
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])

    # 1. undeclared-peer fails preflight on both oc and agy before any session starts.
    undec_plan = _create_plan(
        beta,
        id6="und101",
        set_id="undec",
        order=1,
        slug="undeclared-dep",
        item_dependencies="executed:gamma/gam101",
    )
    for host_mod in (oc_runipd, agy_runipd):
        with pytest.raises(rs.DriverError) as exc_info:
            host_mod.enforce_dependency_preflight(beta, [undec_plan])
        assert ipd_schema.RULE_IPD_DEP_UNDECLARED_PEER in str(exc_info.value)

    # 2. ambiguous-peer (two distinct registered alpha repos) fails preflight as fatal.
    reg_path = project_registry.get_registry_path(str(isolated_aw_home))
    project_registry.register_or_update_project(
        str(alpha1),
        str(isolated_aw_home),
        project_id="proj-alpha-1",
        records_backend="repository",
        federation_name="alpha",
    )
    project_registry.register_or_update_project(
        str(alpha2),
        str(isolated_aw_home),
        project_id="proj-alpha-2",
        records_backend="repository",
        federation_name="alpha",
    )
    ambig_plan = _create_plan(
        beta,
        id6="amb101",
        set_id="ambig",
        order=1,
        slug="ambiguous-dep",
        item_dependencies="executed:alpha/alp101",
    )
    for host_mod in (oc_runipd, agy_runipd):
        with pytest.raises(rs.DriverError) as exc_info:
            host_mod.enforce_dependency_preflight(beta, [ambig_plan])
        assert ipd_schema.RULE_IPD_DEP_AMBIGUOUS_PEER in str(exc_info.value)
        assert "ABORTED" in str(exc_info.value)

    # 3. unavailable declared peer passes preflight (warning filtered out of preflight aborts).
    Path(
        reg_path
    ).unlink()  # remove registry entries; alpha-one/alpha-two aren't named "alpha" sibling
    unav_plan = _create_plan(
        beta,
        id6="una101",
        set_id="unav",
        order=1,
        slug="unavailable-dep",
        item_dependencies="executed:alpha/alp101",
    )
    for host_mod in (oc_runipd, agy_runipd):
        findings = host_mod.enforce_dependency_preflight(beta, [unav_plan])
        assert findings == []


def test_peer_unavailable_blocks_only_affected_item_and_release_never_mutates_peer(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-01/V-01 (steps 6 & 15): unavailable peer blocks only dependent item with peer-unavailable:alpha;
    once alpha executes at integration ref, item releases with zero mutation in alpha."""
    alpha_dir = tmp_path / "alpha"
    alpha_away = tmp_path / "alpha-moved-away"
    alpha = _make_federated_repo(alpha_dir, "alpha")
    alpha_plan = _create_plan(
        alpha,
        id6="alp201",
        set_id="aset",
        order=1,
        slug="alpha-prereq",
        status="approved",
        disposition="pending",
    )

    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_plan(
        beta,
        id6="ind201",
        set_id="bset",
        order=1,
        slug="independent-work",
        item_dependencies="none",
    )
    _create_plan(
        beta,
        id6="dep201",
        set_id="bset",
        order=2,
        slug="dependent-work",
        item_dependencies="executed:alpha/alp201",
    )

    # Move alpha away -> peer unavailable.
    shutil.move(str(alpha_dir), str(alpha_away))

    run_dir, dispatched, _out, _err = _host_initialize_and_run(
        oc_runipd, beta, ["bset"]
    )
    # Independent item ran; dependent item was held with peer-unavailable:alpha.
    assert dispatched == ["ind201"]
    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    by_id = {it["id6"]: it for it in state["queue"]}
    assert by_id["ind201"]["status"] == "executed"
    assert by_id["dep201"]["status"] == "fail-depend"
    reasons = by_id["dep201"]["unsatisfied_dependency_reasons"]
    assert reasons["executed:alpha/alp201"].startswith("peer-unavailable:alpha")

    # Bring alpha back and execute alpha's plan on alpha's integration ref (main).
    shutil.move(str(alpha_away), str(alpha_dir))
    _move_plan_to_executed(alpha_dir, alpha_plan, "alp201", commit=True)
    snap_before = _git_snapshot(alpha_dir)

    run_dir2, dispatched2, _out2, _err2 = _host_initialize_and_run(
        oc_runipd, beta, ["dep201"]
    )
    assert dispatched2 == ["dep201"]
    state2 = json.loads((run_dir2 / "state.json").read_text(encoding="utf-8"))
    assert state2["queue"][0]["status"] == "executed"

    # R4.6: zero changes to alpha (git status --porcelain empty, git log unchanged).
    snap_after = _git_snapshot(alpha_dir)
    assert snap_after == snap_before
    assert snap_after[1] == ""


def test_ref_authority_ignores_working_tree_move_until_committed_with_local_ahead_hint(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-01/V-01 (step 12, D6, OQ-01): uncommitted move in alpha leaves edge unsatisfied;
    remote-tracking ref behind local main reports commit hash and local_ahead_hint."""
    bare_origin = tmp_path / "alpha-origin.git"
    _git(tmp_path, "init", "--bare", "-q", "-b", "main", str(bare_origin))

    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    alpha_plan = _create_plan(
        alpha,
        id6="alp301",
        set_id="aset",
        order=1,
        slug="alpha-ref-test",
        status="approved",
        disposition="pending",
    )
    _git(alpha, "remote", "add", "origin", str(bare_origin))
    _git(alpha, "push", "-q", "-u", "origin", "main")
    origin_sha_before = _git(
        alpha, "rev-parse", "refs/remotes/origin/main"
    ).stdout.strip()

    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_plan(
        beta,
        id6="bet301",
        set_id="bset",
        order=1,
        slug="beta-waits-on-ref",
        item_dependencies="executed:alpha/alp301",
    )

    edge = rs.parse_dependency_token("executed:alpha/alp301")
    item = {"id6": "bet301", "action": "execute"}
    state = {"repo": str(beta), "queue": [item], "options": {}}

    # 1. Working-tree move in alpha (UNCOMMITTED) leaves edge unsatisfied.
    exec_wt = _move_plan_to_executed(alpha, alpha_plan, "alp301", commit=False)
    sat_wt, reason_wt = rs.edge_satisfied(edge, item, state, {})
    assert not sat_wt
    assert "refs/remotes/origin/main" in reason_wt
    assert origin_sha_before in reason_wt

    # 2. Commit locally on alpha's main (NOT pushed/fetched to origin/main): still unsatisfied
    #    and surfaces read-only local_ahead_hint (OQ-01).
    _git(alpha, "add", "-A", ".aw/records")
    _git(alpha, "commit", "-q", "-m", "local execute not pushed")
    sat_local, reason_local = rs.edge_satisfied(edge, item, state, {})
    assert not sat_local
    assert "refs/remotes/origin/main" in reason_local
    assert origin_sha_before in reason_local
    assert "local main is 1 commit ahead of refs/remotes/origin/main" in reason_local

    # 3. Push to origin (updating refs/remotes/origin/main) -> edge is now satisfied!
    _git(alpha, "push", "-q", "origin", "main")
    snap_before = _git_snapshot(alpha)
    sat_pushed, reason_pushed = rs.edge_satisfied(edge, item, state, {})
    assert sat_pushed
    assert reason_pushed == ""
    assert exec_wt.is_file()
    assert _git_snapshot(alpha) == snap_before


def test_set_target_evaluation_local_and_peer_with_and_without_orchestrator(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-01/V-01 (resolved OQ-02 Option 1): executed:[<name>/]set/<setid> and exists:set:[<name>/]set/<setid>."""
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    # Peer Set 1: WITH Order-00 orchestrator.
    p_child1 = _create_plan(
        alpha, id6="ach401", set_id="pset1", order=1, slug="pchild1"
    )
    p_orch = _create_federated_orchestrator(
        alpha,
        id6="aor400",
        set_id="pset1",
        slug="porch1",
        child_rows=[("01", "ach401", "executed", "peer child 1")],
    )
    # Peer Set 2: WITHOUT orchestrator (2 children).
    p_no_orch_1 = _create_plan(
        alpha, id6="ano401", set_id="pset2", order=1, slug="pnoorch1"
    )
    p_no_orch_2 = _create_plan(
        alpha, id6="ano402", set_id="pset2", order=2, slug="pnoorch2"
    )

    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    # Local Set without orchestrator.
    l_child = _create_plan(beta, id6="lch401", set_id="lset1", order=1, slug="lchild1")

    state = {"repo": str(beta), "queue": [], "options": {}}
    item = {"id6": "con401", "action": "execute"}

    # exists:set: satisfied for existing peer & local Sets, unsatisfied for missing Set.
    assert rs.edge_satisfied(
        rs.parse_dependency_token("exists:set:alpha/set/pset1"), item, state, {}
    )[0]
    assert rs.edge_satisfied(
        rs.parse_dependency_token("exists:set:set/lset1"), item, state, {}
    )[0]
    assert not rs.edge_satisfied(
        rs.parse_dependency_token("exists:set:alpha/set/nosuch"), item, state, {}
    )[0]

    # Peer Set 1 (with orchestrator): executing child alone is NOT enough until orchestrator is executed.
    e_pset1 = rs.parse_dependency_token("executed:alpha/set/pset1")
    assert not rs.edge_satisfied(e_pset1, item, state, {})[0]
    _move_plan_to_executed(alpha, p_child1, "ach401", commit=True)
    assert not rs.edge_satisfied(e_pset1, item, state, {})[0]
    _move_plan_to_executed(alpha, p_orch, "aor400", commit=True)
    assert rs.edge_satisfied(e_pset1, item, state, {})[0]

    # Peer Set 2 (no orchestrator): requires EVERY child plan to be executed.
    e_pset2 = rs.parse_dependency_token("executed:alpha/set/pset2")
    assert not rs.edge_satisfied(e_pset2, item, state, {})[0]
    _move_plan_to_executed(alpha, p_no_orch_1, "ano401", commit=True)
    assert not rs.edge_satisfied(e_pset2, item, state, {})[0]
    _move_plan_to_executed(alpha, p_no_orch_2, "ano402", commit=True)
    assert rs.edge_satisfied(e_pset2, item, state, {})[0]

    # Local Set (no orchestrator): satisfied once local child moves to executed/.
    e_lset1 = rs.parse_dependency_token("executed:set/lset1")
    assert not rs.edge_satisfied(e_lset1, item, state, {})[0]
    _move_plan_to_executed(beta, l_child, "lch401", commit=True)
    assert rs.edge_satisfied(e_lset1, item, state, {})[0]


def test_collision_d2_isolates_findings_depth_and_cascade_and_normalizes_self_qualified(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-01/V-01 (D2 & D9): colliding peer id6 causes zero local findings block, phantom depth, or cascade."""
    shared_id = "col501"
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    a_plan = _create_plan(
        alpha, id6=shared_id, set_id="aset", order=1, slug="alpha-shared"
    )
    _move_plan_to_executed(alpha, a_plan, shared_id, commit=True)

    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_plan(
        beta,
        id6=shared_id,
        set_id="bset",
        order=1,
        slug="beta-shared",
        status="approved",
        disposition="pending",
    )
    _create_plan(
        beta,
        id6="con501",
        set_id="bset",
        order=2,
        slug="beta-consumer",
        item_dependencies=f"executed:alpha/{shared_id}",
    )

    # 1. D2: _findings_block_reason must NOT trigger on peer edge even when local shared_id has findings!
    queue = [
        {
            "id6": shared_id,
            "setid": "bset",
            "action": "execute",
            "status": "fail-gate",  # local colliding item failed!
            "dependencies": [],
        },
        {
            "id6": "con501",
            "setid": "bset",
            "action": "execute",
            "status": "queued",
            "dependencies": [f"executed:alpha/{shared_id}"],
        },
    ]
    state = {"repo": str(beta), "queue": queue, "options": {}}
    with mock.patch.object(
        rs, "_findings_block_reason", return_value="local finding on colliding id"
    ) as findings_mock:
        sat, missing, reasons = rs.dependency_status_detailed(queue[1], state)
        assert sat is True
        assert missing == []
        assert reasons == {}
        findings_mock.assert_not_called()

    # 2. D2: dependency_depth must NOT create phantom local dependency on colliding local item.
    by_id = {e["id6"]: e for e in queue}
    assert rs.dependency_depth("con501", by_id) == 0

    # 3. D2: cascade_dependency_blocked must NOT cascade local failure to peer-dependent item.
    blocked = rs.cascade_dependency_blocked(state)
    assert blocked == []
    assert queue[1]["status"] == "queued"

    # 3b. D2: simulate_dispatch_order, run_order_rationale, and awaiting-human upstream checks
    # must NOT treat a colliding peer id6 as an in-queue local prerequisite.
    rev_queue = [
        {
            "id6": "con501",
            "setid": "bset",
            "order": 1,
            "position": 1,
            "action": "execute",
            "status": "queued",
            "dependencies": [f"executed:alpha/{shared_id}"],
        },
        {
            "id6": shared_id,
            "setid": "bset",
            "order": 2,
            "position": 2,
            "action": "execute",
            "status": rs.AWAITING_HUMAN_STATUS,
            "dependencies": [],
        },
    ]
    assert rs.simulate_dispatch_order(rev_queue) == ["con501", shared_id]
    rationale = rs.run_order_rationale(rev_queue)
    assert rationale["reordered"] is False
    assert rationale["causes"] == {}
    assert rs.waits_on_awaiting_human(rev_queue[0], {"queue": rev_queue}) is False
    assert rs.find_awaiting_human_upstream(rev_queue[0], {"queue": rev_queue}) == []

    # 4. D9: self-qualified edge (beta/<id6> inside beta) normalizes to local authority & findings check.
    b_local_done = _create_plan(
        beta, id6="slf501", set_id="bset", order=3, slug="self-target"
    )
    _move_plan_to_executed(beta, b_local_done, "slf501", commit=True)
    self_item = {
        "id6": "slf502",
        "setid": "bset",
        "action": "execute",
        "status": "queued",
        "dependencies": ["executed:beta/slf501"],
    }
    sat_self, _, _ = rs.dependency_status_detailed(self_item, state)
    assert sat_self is True
    with mock.patch.object(
        rs, "_findings_block_reason", return_value="unresolved local finding"
    ) as self_findings_mock:
        sat_blocked, missing_blocked, reasons_blocked = rs.dependency_status_detailed(
            self_item, state
        )
        assert sat_blocked is False
        assert missing_blocked == ["executed:beta/slf501"]
        assert "unresolved local finding" in reasons_blocked["executed:beta/slf501"]
        self_findings_mock.assert_called_once_with(beta, "slf501")


# --------------------------------------------------------------------------------------
# V-02: --allow-unavailable-peers override, validation, and aw runs display (human/JSON/--agent)
# --------------------------------------------------------------------------------------


def test_allow_unavailable_peers_releases_item_and_displays_in_aw_runs_all_formats(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-02/V-02 (D7, step 14): justified override releases item, records event, displays in aw runs."""
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_plan(
        beta,
        id6="ovd601",
        set_id="ovset",
        order=1,
        slug="override-consumer",
        item_dependencies="executed:alpha/alp601",
    )

    why = "contractor mirror offline during maintenance"
    run_dir, dispatched, _out, _err = _host_initialize_and_run(
        oc_runipd,
        beta,
        ["ovd601"],
        allow_unavailable_peers=why,
    )
    assert dispatched == ["ovd601"]
    state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
    assert state["options"]["allow_unavailable_peers"] == why
    assert state["queue"][0]["status"] == "executed"

    events = [
        json.loads(ln)
        for ln in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    assert any(
        ev.get("event") == "unavailable-peer-overridden"
        and ev.get("peer") == "alpha"
        and ev.get("justification") == why
        for ev in events
    )

    # Verify aw runs (run_viewer) displays the justification across human, JSON, and --agent formats.
    summary = run_viewer.load_run_summary(run_dir, beta)
    assert summary is not None
    assert summary.allow_unavailable_peers == why

    def _run_viewer_cmd(*extra_args: str) -> str:
        ns = argparse.Namespace(
            dir=str(beta),
            targets=[run_dir.name],
            json=False,
            agent=False,
            issues=False,
            latest=False,
            summary=False,
            detail=False,
            short=False,
            all_classes=False,
            set_filter=None,
            ipd_filter=None,
            status_filter=None,
            failed=False,
            active=False,
            last=None,
            since=None,
            no_color=True,
            color="never",
        )
        for flag in extra_args:
            if flag == "--json":
                ns.json = True
            elif flag == "--agent":
                ns.agent = True
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = run_viewer.run_viewer_cli(ns)
        assert rc == 0
        return buf.getvalue()

    human_out = _run_viewer_cmd()
    assert "--allow-unavailable-peers" in human_out
    assert why in human_out

    json_out = json.loads(_run_viewer_cmd("--json"))
    assert json_out["runs"][0]["allow_unavailable_peers"] == why

    agent_lines = [
        json.loads(ln) for ln in _run_viewer_cmd("--agent").splitlines() if ln.strip()
    ]
    item_recs = [r for r in agent_lines if r.get("kind") == "item"]
    assert len(item_recs) == 1
    assert item_recs[0]["allow_unavailable_peers"] == why


def test_allow_unavailable_peers_rejects_missing_empty_or_whitespace_and_never_waives_undeclared_or_ambiguous(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-02/V-02 (D7): missing/empty/whitespace justification fails closed before starting;
    undeclared-peer and ambiguous-peer are never waived."""
    # 1. CLI argparse refuses bare flag, empty string, and whitespace-only string across all 4 hosts.
    for host_mod in (oc_runipd, agy_runipd, codex_runipd, kiro_runipd):
        parser = host_mod.build_parser()
        for bad_argv in (
            ["start", "--allow-unavailable-peers"],
            ["start", "--allow-unavailable-peers", "", "all"],
            ["start", "--allow-unavailable-peers", "   \t  ", "all"],
        ):
            with pytest.raises(SystemExit) as exc_info:
                parser.parse_args(bad_argv)
            assert exc_info.value.code == 2

    # 2. Programmatic initialize_run_core refuses empty/whitespace before creating any run_dir.
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_plan(
        beta,
        id6="bad602",
        set_id="bset",
        order=1,
        slug="bad-just-plan",
    )
    for bad_val in ("", "   "):
        with pytest.raises(rs.DriverError):
            rs.resolve_allow_unavailable_peers(bad_val)
        args = oc_runipd.build_parser().parse_args(
            ["start", "--repo", str(beta), "--unattended", "bad602"]
        )
        args.allow_unavailable_peers = bad_val
        with pytest.raises(rs.DriverError):
            oc_runipd.initialize_run(args)
    assert not (beta / ".aw" / "records" / "runs").exists()

    # 3. Override NEVER waives undeclared-peer or ambiguous-peer in edge_satisfied.
    alpha1 = _make_federated_repo(tmp_path / "a1", "alpha")
    alpha2 = _make_federated_repo(tmp_path / "a2", "alpha")
    project_registry.register_or_update_project(
        str(alpha1),
        str(isolated_aw_home),
        project_id="p-a1",
        records_backend="repository",
        federation_name="alpha",
    )
    project_registry.register_or_update_project(
        str(alpha2),
        str(isolated_aw_home),
        project_id="p-a2",
        records_backend="repository",
        federation_name="alpha",
    )
    state_with_override = {
        "repo": str(beta),
        "queue": [],
        "options": {"allow_unavailable_peers": "mirror offline"},
    }
    item = {"id6": "bad602", "action": "execute"}

    ok_undec, why_undec = rs.edge_satisfied(
        rs.parse_dependency_token("executed:gamma/gam601"),
        item,
        state_with_override,
        {},
    )
    assert not ok_undec
    assert "undeclared-peer:gamma" in why_undec

    ok_ambig, why_ambig = rs.edge_satisfied(
        rs.parse_dependency_token("executed:alpha/alp602"),
        item,
        state_with_override,
        {},
    )
    assert not ok_ambig
    assert "ambiguous-peer:alpha" in why_ambig


# --------------------------------------------------------------------------------------
# V-03: Federated orchestrator retirement (peer-children-unfinished, peer-unavailable, retire)
# --------------------------------------------------------------------------------------


def test_retirement_federated_orchestrator_refusals_terminate_cleanly(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-03/V-03 (D3, step 11): peer-children-unfinished and peer-unavailable terminate cleanly
    (ORCH_DISPATCH_TERMINATE, no spin), including working-tree moves not committed at peer ref."""
    alpha_dir = tmp_path / "alpha"
    alpha_away = tmp_path / "alpha-away"
    alpha = _make_federated_repo(alpha_dir, "alpha")
    alpha_child = _create_plan(
        alpha,
        id6="ach701",
        set_id="aset",
        order=1,
        slug="alpha-child",
        status="approved",
        disposition="pending",
    )

    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    # Orchestrator with ONLY qualified peer children (must NOT fail no-children).
    _create_federated_orchestrator(
        beta,
        id6="bor700",
        set_id="peeronly",
        slug="peer-only-orch",
        child_rows=[("01", "alpha/ach701", "executed", "peer child in alpha")],
    )

    # Verify _ORCH_REASON_TEXT covers both new codes (host-neutral, no --full-auto).
    for code in (
        rs.ORCH_REASON_PEER_CHILDREN_UNFINISHED,
        rs.ORCH_REASON_PEER_UNAVAILABLE,
    ):
        reason_txt, remedy_txt = rs.orchestrator_refusal_text(code)
        assert "DOES NOT RECOGNIZE" not in reason_txt
        assert remedy_txt.strip()
        assert "--full-auto" not in remedy_txt
        assert "aw oc run" not in remedy_txt and "aw agy run" not in remedy_txt

    # 1. Peer child pending at alpha's ref -> peer-children-unfinished + ORCH_DISPATCH_TERMINATE.
    dec_unfin = rs.evaluate_set_retirement(beta, "peeronly")
    assert not dec_unfin.eligible
    assert dec_unfin.reason == rs.RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED
    assert any(cid == "alpha/ach701" for cid, _ in dec_unfin.unfinished)

    disp_unfin = rs.decide_orchestrator_dispatch(
        beta,
        "peeronly",
        "bor700",
        [
            {
                "id6": "bor700",
                "setid": "peeronly",
                "action": "orchestrate",
                "status": "queued",
            }
        ],
        terminal_states=rs.TERMINAL_STATES,
        success_states=rs.EXECUTION_SUCCESS_STATES,
    )
    assert disp_unfin.outcome == rs.ORCH_DISPATCH_TERMINATE
    assert disp_unfin.reason == rs.ORCH_REASON_PEER_CHILDREN_UNFINISHED

    # Drive real run_queue through oc_runipd: confirms single-pass termination (no spin loop).
    run_unfin, _, _, _ = _host_initialize_and_run(oc_runipd, beta, ["bor700"])
    st_unfin = json.loads((run_unfin / "state.json").read_text(encoding="utf-8"))
    assert st_unfin["queue"][0]["status"] == "fail-depend"
    assert (
        st_unfin["queue"][0]["orchestrator_refusal_reason"]
        == rs.ORCH_REASON_PEER_CHILDREN_UNFINISHED
    )

    # 2. Peer absent -> peer-unavailable + ORCH_DISPATCH_TERMINATE.
    shutil.move(str(alpha_dir), str(alpha_away))
    dec_unav = rs.evaluate_set_retirement(beta, "peeronly")
    assert not dec_unav.eligible
    assert dec_unav.reason == rs.RETIRE_REFUSED_PEER_UNAVAILABLE
    disp_unav = rs.decide_orchestrator_dispatch(
        beta,
        "peeronly",
        "bor700",
        [
            {
                "id6": "bor700",
                "setid": "peeronly",
                "action": "orchestrate",
                "status": "queued",
            }
        ],
        terminal_states=rs.TERMINAL_STATES,
        success_states=rs.EXECUTION_SUCCESS_STATES,
    )
    assert disp_unav.outcome == rs.ORCH_DISPATCH_TERMINATE
    assert disp_unav.reason == rs.ORCH_REASON_PEER_UNAVAILABLE

    # 3. Restore alpha, move alpha child in working tree ONLY -> still peer-children-unfinished.
    shutil.move(str(alpha_away), str(alpha_dir))
    _move_plan_to_executed(alpha_dir, alpha_child, "ach701", commit=False)
    dec_wt = rs.evaluate_set_retirement(beta, "peeronly")
    assert not dec_wt.eligible
    assert dec_wt.reason == rs.RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED


def test_retirement_federated_orchestrator_retires_once_peer_executed(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-03/V-03 (D3, step 11): peer-only orchestrator retires once peer child executes at peer ref,
    and mixed local+peer orchestrator honors local terminal children + qualified peer rows."""
    alpha_dir = tmp_path / "alpha"
    alpha = _make_federated_repo(alpha_dir, "alpha")
    alpha_child = _create_plan(
        alpha,
        id6="ach702",
        set_id="aset",
        order=1,
        slug="alpha-child-done",
        status="approved",
        disposition="pending",
    )
    _move_plan_to_executed(alpha_dir, alpha_child, "ach702", commit=True)

    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_federated_orchestrator(
        beta,
        id6="bor702",
        set_id="peerret",
        slug="peer-retire-orch",
        child_rows=[("01", "alpha/ach702", "executed", "peer child in alpha")],
    )

    snap_alpha_before = _git_snapshot(alpha_dir)
    dec_ok = rs.evaluate_set_retirement(beta, "peerret")
    assert dec_ok.eligible
    assert "alpha/ach702" in dec_ok.detail
    disp_ok = rs.decide_orchestrator_dispatch(
        beta,
        "peerret",
        "bor702",
        [
            {
                "id6": "bor702",
                "setid": "peerret",
                "action": "orchestrate",
                "status": "queued",
            }
        ],
        terminal_states=rs.TERMINAL_STATES,
        success_states=rs.EXECUTION_SUCCESS_STATES,
    )
    assert disp_ok.outcome == rs.ORCH_DISPATCH_RETIRE

    # Full end-to-end retirement via real run_queue moves orchestrator to plans/executed/.
    run_ret, _, _, _ = _host_initialize_and_run(oc_runipd, beta, ["bor702"])
    st_ret = json.loads((run_ret / "state.json").read_text(encoding="utf-8"))
    assert st_ret["queue"][0]["status"] == "executed"
    assert list((beta / ".aw" / "records" / "plans" / "executed").glob("*bor702*"))
    assert _git_snapshot(alpha_dir) == snap_alpha_before


# --------------------------------------------------------------------------------------
# V-04: Run-start qualified-dependency report (R7.1) & dual-host parity (D12)
# --------------------------------------------------------------------------------------


def test_run_start_report_prints_peer_status_ref_commit_and_local_ahead_hint_and_silent_otherwise(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-04/V-04 (R7.1, OQ-01): run-start report shows peer status, ref, commit, local_ahead_hint;
    silent when no queued item declares qualified peer dependencies."""
    bare_origin = tmp_path / "alpha-origin.git"
    _git(tmp_path, "init", "--bare", "-q", "-b", "main", str(bare_origin))

    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    alpha_plan = _create_plan(
        alpha, id6="alp801", set_id="aset", order=1, slug="alpha-report-dep"
    )
    _git(alpha, "remote", "add", "origin", str(bare_origin))
    _git(alpha, "push", "-q", "-u", "origin", "main")
    origin_sha = _git(alpha, "rev-parse", "refs/remotes/origin/main").stdout.strip()

    # Advance local main 1 commit ahead of origin/main to trigger local_ahead_hint.
    _move_plan_to_executed(alpha, alpha_plan, "alp801", commit=True)

    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha", "delta"])
    _create_plan(
        beta,
        id6="loc801",
        set_id="lonly",
        order=1,
        slug="local-only-plan",
        item_dependencies="none",
    )
    _create_plan(
        beta,
        id6="fed801",
        set_id="fset",
        order=1,
        slug="federated-report-plan",
        item_dependencies="executed:alpha/alp801, executed:delta/del801",
    )

    # 1. Silent when no queued item declares qualified peer dependencies.
    _rd_local, _, out_local, _ = _host_initialize_and_run(
        oc_runipd, beta, ["loc801"], prepare_only=True
    )
    assert "Qualified peer dependencies" not in out_local

    # 2. Prints peer status, ref name, commit hash, and local_ahead_hint when qualified deps exist.
    for host_mod in (oc_runipd, agy_runipd):
        _rd_fed, _, out_fed, _ = _host_initialize_and_run(
            host_mod, beta, ["fed801"], prepare_only=True
        )
        assert "Qualified peer dependencies" in out_fed
        assert "peer=alpha status=resolved" in out_fed
        assert "ref=refs/remotes/origin/main" in out_fed
        assert f"commit={origin_sha}" in out_fed
        assert "local main is 1 commit ahead of refs/remotes/origin/main" in out_fed
        assert "peer=delta status=unavailable" in out_fed


def test_both_hosts_oc_and_agy_identical_hold(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-04/V-04 (D12, step 15): aw oc run and aw agy run produce identical hold outcomes."""
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_plan(
        beta,
        id6="ind901",
        set_id="pset",
        order=1,
        slug="parity-indep",
        item_dependencies="none",
    )
    _create_plan(
        beta,
        id6="dep901",
        set_id="pset",
        order=2,
        slug="parity-dep",
        item_dependencies="executed:alpha/alp901",
    )

    hold_results: dict[str, tuple[list[str], str, str]] = {}
    for label, host_mod in (("oc", oc_runipd), ("agy", agy_runipd)):
        rd, disp, stdout_txt, _ = _host_initialize_and_run(host_mod, beta, ["pset"])
        st = json.loads((rd / "state.json").read_text(encoding="utf-8"))
        by_id = {it["id6"]: it for it in st["queue"]}
        dep_reason = by_id["dep901"]["unsatisfied_dependency_reasons"][
            "executed:alpha/alp901"
        ]
        assert dep_reason.startswith("peer-unavailable:alpha")
        assert "peer=alpha status=unavailable" in stdout_txt
        hold_results[label] = (
            disp,
            by_id["ind901"]["status"],
            by_id["dep901"]["status"],
        )
    assert (
        hold_results["oc"]
        == hold_results["agy"]
        == (
            ["ind901"],
            "executed",
            "fail-depend",
        )
    )


def test_both_hosts_oc_and_agy_identical_override(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-04/V-04 (D7, D12, step 15): aw oc run and aw agy run produce identical override outcomes."""
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_plan(
        beta,
        id6="dep903",
        set_id="oset",
        order=1,
        slug="parity-override-dep",
        item_dependencies="executed:alpha/alp901",
    )

    override_results: dict[str, tuple[list[str], str, str]] = {}
    for label, host_mod in (("oc", oc_runipd), ("agy", agy_runipd)):
        rd, disp, _out, _err = _host_initialize_and_run(
            host_mod,
            beta,
            ["dep903"],
            allow_unavailable_peers="contractor mirror offline",
        )
        st = json.loads((rd / "state.json").read_text(encoding="utf-8"))
        override_results[label] = (
            disp,
            st["queue"][0]["status"],
            st["options"]["allow_unavailable_peers"],
        )
    assert (
        override_results["oc"]
        == override_results["agy"]
        == (
            ["dep903"],
            "executed",
            "contractor mirror offline",
        )
    )


def test_both_hosts_oc_and_agy_identical_release_and_all_four_hosts_forward_flag(
    tmp_path: Path, isolated_aw_home: Path
) -> None:
    """E-04/V-04 (D12, step 15): aw oc run and aw agy run produce identical release outcomes with
    zero peer mutation, and all four host drivers (oc, agy, codex, kiro) forward --allow-unavailable-peers."""
    # Verify all four host parsers accept and strip --allow-unavailable-peers on start & resume.
    for host_mod in (oc_runipd, agy_runipd, codex_runipd, kiro_runipd):
        parser = host_mod.build_parser()
        ns_start = parser.parse_args(
            ["start", "--allow-unavailable-peers", "  mirror down  ", "all"]
        )
        assert ns_start.allow_unavailable_peers == "mirror down"
        ns_resume = parser.parse_args(
            ["resume", "run-123", "--allow-unavailable-peers", "  still down  "]
        )
        assert ns_resume.allow_unavailable_peers == "still down"

    alpha_dir = tmp_path / "alpha"
    alpha = _make_federated_repo(alpha_dir, "alpha")
    alpha_plan = _create_plan(
        alpha, id6="alp902", set_id="aset", order=1, slug="alpha-parity-rel"
    )
    _move_plan_to_executed(alpha_dir, alpha_plan, "alp902", commit=True)

    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_plan(
        beta,
        id6="dep902",
        set_id="pset",
        order=1,
        slug="parity-dep-rel",
        item_dependencies="executed:alpha/alp902",
    )

    snap_before = _git_snapshot(alpha_dir)
    release_results: dict[str, tuple[list[str], str]] = {}
    for label, host_mod in (("oc", oc_runipd), ("agy", agy_runipd)):
        rd, disp, stdout_txt, _ = _host_initialize_and_run(host_mod, beta, ["dep902"])
        st = json.loads((rd / "state.json").read_text(encoding="utf-8"))
        assert "peer=alpha status=resolved" in stdout_txt
        release_results[label] = (disp, st["queue"][0]["status"])

    assert (
        release_results["oc"]
        == release_results["agy"]
        == (
            ["dep902"],
            "executed",
        )
    )
    assert _git_snapshot(alpha_dir) == snap_before
    assert snap_before[1] == ""
