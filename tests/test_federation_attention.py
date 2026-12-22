"""Behavioral tests for multi-project aw attention federation mode and QualifiedId depths
(Set awfed Order 05, IPD 46gay-suz87).

Covers:
- QualifiedId(project, id6) dependency_depths, _order_key, and cycle-notice formatting (D2)
- 3-repository scratch federation (alpha, beta, gamma) across plain, table, JSON, and --agent
- Canonical "name" key in peers[] objects (resolved OQ-03 / D11)
- --public absolute filesystem path redaction across all output surfaces (R6.2)
- Deliberate id6 and relative-path collisions across projects (D2, acceptance step 10)
- Cross-repo dependency chain gamma -> beta -> alpha under -o depth (acceptance step 10)
- Unavailable and ambiguous-peer header & non-failing --check behavior (R3.3, R6.1)
- --projects subset filtering and exit-2 refusal on undeclared peers (D1)
- --check-peers gating vs default local-only --check and exit-2 refusal without federation (R6.3)
- Strictly read-only peer access at the peer's integration ref (D6, R4.6)
- Byte-identical non-federated aw attention backward compatibility
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from agent_workflows import artifact_core as core
from agent_workflows import attention as att
from agent_workflows import attention_contract as A
from agent_workflows import cli
from agent_workflows import federation
from agent_workflows import install_wizard
from agent_workflows import project_context
from agent_workflows import project_registry
from agent_workflows import term as T
from agent_workflows.federation import QualifiedId
from tests.record_builder import RecordBuilder


# --------------------------------------------------------------------------------------
# Test helpers (real git repos, real AW metadata logs, isolated AW_HOME)
# --------------------------------------------------------------------------------------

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


def _init_git_repo(repo: Path, *, default_branch: str = "main") -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", default_branch)
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")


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
    data: Dict[str, Any] = {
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


def _write_local_json(
    repo: Path, *, federation_paths: Optional[Dict[str, str]] = None
) -> Path:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    pid = project_context._derive_project_id(project_context._canonical_path(repo))
    data: Dict[str, Any] = {
        "schema_version": 2,
        "project_id": pid,
        "human_slug": repo.name,
    }
    if federation_paths is not None:
        data["federation"] = {"paths": dict(federation_paths)}
    local_file = cfg_dir / "local.json"
    local_file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return local_file


def _make_federated_repo(
    repo: Path,
    name: Optional[str],
    *,
    peers: Optional[List[str]] = None,
    ref: Optional[str] = None,
    commit: bool = True,
) -> Path:
    _init_git_repo(repo)
    fed: Optional[Dict[str, Any]] = None
    if name is not None:
        fed = {"name": name, "peers": list(peers or [])}
        if ref is not None:
            fed["ref"] = ref
    _write_project_json(repo, federation_block=fed)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    if commit:
        _git(repo, "add", ".aw")
        _git(repo, "commit", "-q", "-m", f"init {name or repo.name}")
    return repo


def _add_plan(
    repo: Path,
    *,
    id6: str,
    set_id: str,
    order: int,
    slug: str,
    status: str = "approved",
    title: Optional[str] = None,
    item_dependencies: Optional[List[str]] = None,
    priority: Optional[str] = None,
    blocks_release: Optional[str] = None,
    readiness: Optional[str] = None,
    commit: bool = True,
) -> Path:
    extra: Dict[str, Any] = {}
    if priority is not None:
        extra["priority"] = priority
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if readiness is not None:
        extra["readiness"] = readiness
    dep_str = ", ".join(item_dependencies) if item_dependencies else "none"
    p = Path(
        RecordBuilder(repo).plan(
            title=title or f"Plan {slug}",
            when="2026-12-11",
            plan_role="child",
            scope_paths="x.py",
            item_dependencies=dep_str,
            status=status,
            set=set_id,
            order=order,
            id6=id6,
            slug=slug,
            **extra,
        )
    )
    if commit:
        meta_log = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
        to_add = [str(p.relative_to(repo))]
        if meta_log.is_file():
            to_add.append(str(meta_log.relative_to(repo)))
        _git(repo, "add", *to_add)
        _git(repo, "commit", "-q", "-m", f"add plan {id6}")
    return p


def _run_cli(argv: List[str]) -> Tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _assert_no_absolute_paths(text: str, forbidden: List[str] = []) -> None:
    for fpath in forbidden:
        assert fpath not in text, f"Leaked forbidden path {fpath!r} in output:\n{text}"
    m_posix = _ABS_POSIX_PATH_RE.search(text)
    assert (
        m_posix is None
    ), f"Leaked POSIX absolute path {m_posix.group(0)!r} in:\n{text}"
    m_win = _ABS_WIN_PATH_RE.search(text)
    assert m_win is None, f"Leaked Windows absolute path {m_win.group(0)!r} in:\n{text}"
    assert "file://" not in text, f"Leaked file:// URI in:\n{text}"


# --------------------------------------------------------------------------------------
# V-01: QualifiedId dependency_depths, _order_key, cycle notices, and contract types
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_collision_and_depth_chain_qualified_ids() -> None:
    """Two projects with the same id6 stay distinct nodes, cross-repo chain gamma -> beta -> alpha
    computes depths 0, 1, 2 and sorts cleanly under -o depth, and single-project calls keep bare str keys."""
    assert A.FEDERATION_PEER_STATUSES == frozenset(
        ("resolved", "unavailable", "ambiguous-peer")
    )
    ps = A.PeerSummary(
        name="beta",
        status="resolved",
        root_source="sibling-dir",
        ref_name="refs/heads/main",
        commit_hash="abc1234",
        local_ahead_hint=None,
        reason=None,
    )
    assert ps.to_dict() == {
        "name": "beta",
        "status": "resolved",
        "root_source": "sibling-dir",
        "ref": "refs/heads/main",
        "commit": "abc1234",
        "local_ahead_hint": None,
        "reason": None,
    }
    assert "alias" not in ps.to_dict()

    # Deliberate colliding id6 ("11bab-bob22") in both alpha and beta, plus cross-repo chain
    # gamma/33hih-jok44 -> beta/11bab-bob22 -> alpha/11bab-bob22, and intra-peer unqualified edge
    # beta/22ced-feg33 -> (unqualified) 11bab-bob22 (must resolve to beta/11bab-bob22, depth 2).
    alpha_root = att.Item(
        id="11bab-bob22",
        path=".aw/records/plans/pending/20261211-s-01-11bab-bob22-a.ipd.md",
        tree="plans",
        native_status="approved",
        attention_class=A.READY,
        gate=None,
        last_history_at="2026-12-11",
        item_dependencies=(),
        project="alpha",
    )
    beta_colliding = att.Item(
        id="11bab-bob22",
        path=".aw/records/plans/pending/20261211-s-01-11bab-bob22-a.ipd.md",
        tree="plans",
        native_status="approved",
        attention_class=A.READY,
        gate=None,
        last_history_at="2026-12-11",
        item_dependencies=("executed:alpha/11bab-bob22",),
        project="beta",
    )
    beta_local_dep = att.Item(
        id="22ced-feg33",
        path=".aw/records/plans/pending/20261211-s-02-22ced-feg33-b2.ipd.md",
        tree="plans",
        native_status="approved",
        attention_class=A.READY,
        gate=None,
        last_history_at="2026-12-11",
        item_dependencies=("executed:11bab-bob22",),
        project="beta",
    )
    gamma_leaf = att.Item(
        id="33hih-jok44",
        path=".aw/records/plans/pending/20261211-s-01-33hih-jok44-g.ipd.md",
        tree="plans",
        native_status="approved",
        attention_class=A.READY,
        gate=None,
        last_history_at="2026-12-11",
        item_dependencies=("executed:beta/11bab-bob22",),
        project="gamma",
    )

    items = [gamma_leaf, beta_local_dep, beta_colliding, alpha_root]
    depths, cycles = att.dependency_depths(items)
    assert cycles == []
    assert depths[QualifiedId("alpha", "11bab-bob22")] == 0
    assert depths[QualifiedId("beta", "11bab-bob22")] == 1
    assert depths[QualifiedId("beta", "22ced-feg33")] == 2
    assert depths[QualifiedId("gamma", "33hih-jok44")] == 2

    ordered, notices = att.sort_items_with_notices(items, order_by="depth")
    assert notices == []
    ordered_keys = [(it.project, it.id) for it in ordered]
    assert ordered_keys[0] == ("alpha", "11bab-bob22")
    assert ordered_keys[1] == ("beta", "11bab-bob22")
    assert ordered_keys[2:] == [("beta", "22ced-feg33"), ("gamma", "33hih-jok44")]

    # Single-project calls (project=None) keep bare str keys and byte-identical behavior.
    sp_a = att.Item(
        "11bab-bob22",
        ".aw/records/plans/pending/a.ipd.md",
        "plans",
        "approved",
        A.READY,
        None,
        None,
        item_dependencies=(),
    )
    sp_b = att.Item(
        "22ced-feg33",
        ".aw/records/plans/pending/b.ipd.md",
        "plans",
        "approved",
        A.READY,
        None,
        None,
        item_dependencies=("executed:11bab-bob22",),
    )
    sp_depths, sp_cycles = att.dependency_depths([sp_b, sp_a])
    assert sp_cycles == []
    assert sp_depths == {"11bab-bob22": 0, "22ced-feg33": 1}
    assert all(isinstance(k, str) for k in sp_depths.keys())


@pytest.mark.core
def test_cycle_notice_and_render_json_public_redaction() -> None:
    """Cross-project dependency cycles format QualifiedId nodes cleanly without TypeError,
    and render_json/render_board/render_table scrub absolute paths under --public."""
    a_item = att.Item(
        id="11bab-bob22",
        path=".aw/records/plans/pending/20261211-c-01-11bab-bob22-a.ipd.md",
        tree="plans",
        native_status="approved",
        attention_class=A.READY,
        gate=None,
        last_history_at="2026-12-11",
        item_dependencies=("executed:beta/11bab-bob22",),
        detail_kind="summary",
        detail_text="See /home/alice/secret/alpha/spec.md",
        project="alpha",
    )
    b_item = att.Item(
        id="11bab-bob22",
        path=".aw/records/plans/pending/20261211-c-01-11bab-bob22-a.ipd.md",
        tree="plans",
        native_status="approved",
        attention_class=A.READY,
        gate=None,
        last_history_at="2026-12-11",
        item_dependencies=("executed:alpha/11bab-bob22",),
        project="beta",
    )

    depths, cycles = att.dependency_depths([b_item, a_item])
    assert len(cycles) == 1
    assert all(isinstance(n, QualifiedId) for n in cycles[0])
    ordered, notices = att.sort_items_with_notices([b_item, a_item], order_by="depth")
    assert len(ordered) == 2
    assert len(notices) == 1
    assert "alpha/11bab-bob22" in notices[0]
    assert "beta/11bab-bob22" in notices[0]
    assert " -> " in notices[0]

    peers = [
        A.PeerSummary(
            name="beta",
            status="resolved",
            root_source="sibling-dir",
            ref_name="refs/heads/main",
            commit_hash="deadbeef",
        ),
        A.PeerSummary(
            name="gamma",
            status="unavailable",
            root_source="local-binding",
            reason="peer-path-not-found: /tmp/private-user/gamma-checkout",
        ),
    ]
    drift = [
        core.Drift(
            "/home/alice/repos/alpha/.aw/records/plans/pending/bad.ipd.md",
            "attention.missing-status",
            "missing status under /home/alice/repos/alpha",
        )
    ]

    json_pub = att.render_json(
        [a_item, b_item],
        drift,
        peers=peers,
        public=True,
        known_paths=("/home/alice/repos/alpha", "/tmp/private-user/gamma-checkout"),
    )
    _assert_no_absolute_paths(
        json_pub, ["/home/alice/repos/alpha", "/tmp/private-user/gamma-checkout"]
    )
    payload = json.loads(json_pub)
    assert [p["name"] for p in payload["peers"]] == ["beta", "gamma"]
    assert all("project" in it for it in payload["items"])
    assert "peer_root" not in payload["peers"][0]
    assert "candidates" not in payload["peers"][1]

    board_pub = att.render_board(
        [a_item, b_item],
        drift,
        term=T.Term(color=False),
        details=True,
        peers=peers,
        public=True,
        known_paths=("/home/alice/repos/alpha", "/tmp/private-user/gamma-checkout"),
    )
    _assert_no_absolute_paths(
        board_pub, ["/home/alice/repos/alpha", "/tmp/private-user/gamma-checkout"]
    )
    assert "Unavailable peers:" in board_pub
    assert "gamma (unavailable:" in board_pub
    assert "[alpha]" in board_pub
    assert "[beta]" in board_pub

    table_pub = att.render_table(
        [a_item, b_item],
        drift,
        term=T.Term(color=False),
        details=True,
        peers=peers,
        public=True,
        known_paths=("/home/alice/repos/alpha", "/tmp/private-user/gamma-checkout"),
    )
    _assert_no_absolute_paths(
        table_pub, ["/home/alice/repos/alpha", "/tmp/private-user/gamma-checkout"]
    )
    assert "Project" in table_pub
    assert "Unavailable peers:" in table_pub


# --------------------------------------------------------------------------------------
# V-02: scan_federation, peer ref authority, collision safety, unavailable & check_peers
# --------------------------------------------------------------------------------------


def test_scan_federation_read_only_ref_and_collisions(tmp_path: Path) -> None:
    """scan_federation reads peers at their integration ref without modifying peer repos,
    preserves colliding (project, id6) and (project, path) items, and ignores working-tree edits."""
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=["beta", "gamma"])
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    gamma = _make_federated_repo(tmp_path / "gamma", "gamma", peers=["beta"])

    # Same id6 and same relative path in alpha and beta (D2 collision test).
    _add_plan(
        alpha,
        id6="11bab-bob22",
        set_id="shared",
        order=1,
        slug="same",
        status="approved",
        blocks_release="next",
    )
    _add_plan(
        beta,
        id6="11bab-bob22",
        set_id="shared",
        order=1,
        slug="same",
        status="approved",
        item_dependencies=["executed:alpha/11bab-bob22"],
    )
    _add_plan(
        gamma,
        id6="33hih-jok44",
        set_id="shared",
        order=2,
        slug="gamma-step",
        status="approved",
        item_dependencies=["executed:beta/11bab-bob22"],
    )

    # Make an UNCOMMITTED plan in beta's working tree: D6 requires reading at integration ref,
    # so this uncommitted working-tree plan MUST NOT appear in scan_federation!
    _add_plan(
        beta,
        id6="99num-com11",
        set_id="uncom",
        order=1,
        slug="uncommitted-work",
        status="approved",
        commit=False,
    )
    shutil.rmtree(gamma / ".aw" / "state", ignore_errors=True)

    beta_head_before = _git(beta, "rev-parse", "HEAD").stdout.strip()
    beta_status_before = _git(beta, "status", "--porcelain").stdout
    gamma_head_before = _git(gamma, "rev-parse", "HEAD").stdout.strip()
    gamma_status_before = _git(gamma, "status", "--porcelain").stdout

    res = att.scan_federation(alpha)
    assert res.local_project == "alpha"
    assert [p.name for p in res.peers] == ["beta", "gamma"]
    assert all(p.status == federation.PEER_STATUS_RESOLVED for p in res.peers)
    assert all(p.ref_name == "refs/heads/main" for p in res.peers)
    assert all(p.commit_hash for p in res.peers)

    found_pairs = {(it.project, it.id) for it in res.items}
    assert ("alpha", "11bab-bob22") in found_pairs
    assert ("beta", "11bab-bob22") in found_pairs
    assert ("gamma", "33hih-jok44") in found_pairs
    assert ("beta", "99num-com11") not in found_pairs

    depths, cycles = att.dependency_depths(res.items)
    assert cycles == []
    assert depths[QualifiedId("alpha", "11bab-bob22")] == 0
    assert depths[QualifiedId("beta", "11bab-bob22")] == 1
    assert depths[QualifiedId("gamma", "33hih-jok44")] == 2

    # Strictly read-only on peers (R4.6).
    assert _git(beta, "rev-parse", "HEAD").stdout.strip() == beta_head_before
    assert _git(beta, "status", "--porcelain").stdout == beta_status_before
    assert _git(gamma, "rev-parse", "HEAD").stdout.strip() == gamma_head_before
    assert _git(gamma, "status", "--porcelain").stdout == gamma_status_before
    assert gamma_status_before == ""

    # Blocker-key separation in plain human board: alpha's 11bab-bob22 has blocks_release="next",
    # beta's colliding path does NOT; BOTH items must appear in the rendered output!
    rc, out, err = _run_cli(
        ["attention", "--dir", str(alpha), "--federation", "--no-color"]
    )
    assert rc == 0, err
    assert "[alpha]" in out
    assert "[beta]" in out
    assert "[gamma]" in out
    assert "## release-blockers" in out

    # Review-context collision safety under --details (keyed by (project, path)):
    # add a local no-go plan in alpha and a colliding same-path approved plan in beta.
    _add_plan(
        alpha,
        id6="66nog-rev77",
        set_id="rc",
        order=1,
        slug="same-rc",
        status="reviewed",
        readiness="no-go",
    )
    _add_plan(
        beta,
        id6="66nog-rev77",
        set_id="rc",
        order=1,
        slug="same-rc",
        status="approved",
    )
    rc_det, out_det, err_det = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--federation",
            "--details",
            "--format",
            "json",
        ]
    )
    assert rc_det == 0, err_det
    det_items = {(it["project"], it["id"]): it for it in json.loads(out_det)["items"]}
    assert det_items[("alpha", "66nog-rev77")]["review_context"] is not None
    assert det_items[("beta", "66nog-rev77")]["review_context"] is None


def test_scan_unavailable_ambiguous_peer_and_check_peers_gating(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unavailable/ambiguous peers never fail --check (R3.3); peer contract violations fail
    --check ONLY when --check-peers is passed (R6.3); repos with no declared peers scan cleanly."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    alpha = _make_federated_repo(
        tmp_path / "alpha", "alpha", peers=["beta", "missing-peer", "ambig-peer"]
    )
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=[])

    # Register two distinct repos both claiming federation_name="ambig-peer" to exercise ambiguous-peer.
    ambig1 = _make_federated_repo(tmp_path / "ambig_one", "ambig-peer", peers=[])
    ambig2 = _make_federated_repo(tmp_path / "ambig_two", "ambig-peer", peers=[])
    project_registry.register_or_update_project(
        repo_path=str(ambig1),
        aw_home=str(aw_home),
        project_id="ambig-one-1111",
        delivery_mode="tracked",
        records_backend="repository",
        enabled_hosts=["opencode"],
        federation_name="ambig-peer",
    )
    project_registry.register_or_update_project(
        repo_path=str(ambig2),
        aw_home=str(aw_home),
        project_id="ambig-two-2222",
        delivery_mode="tracked",
        records_backend="repository",
        enabled_hosts=["opencode"],
        federation_name="ambig-peer",
    )

    _add_plan(
        alpha, id6="11bab-bob22", set_id="s", order=1, slug="a-ok", status="approved"
    )
    _add_plan(
        beta, id6="22ced-feg33", set_id="s", order=1, slug="b-ok", status="approved"
    )

    # Add a malformed plan (unknown status) committed in beta so beta has peer_drift.
    bad_plan = (
        beta
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261211-s-02-44bad-pen55-bad.ipd.md"
    )
    bad_plan.write_text(
        "---\nid: 44bad-pen55\nstatus: totally-bogus-status\n---\n# Bad plan\n",
        encoding="utf-8",
    )
    _git(beta, "add", ".aw")
    _git(beta, "commit", "-q", "-m", "add bogus status plan in beta")

    # Default check_peers=False: local_drift is empty, peer_drift has bogus plan, gating drift is empty.
    res_default = att.scan_federation(alpha, check_peers=False)
    assert res_default.local_drift == []
    assert any(d.rule == "attention.unknown-status" for d in res_default.peer_drift)
    assert res_default.drift == []
    peer_by_name = {p.name: p for p in res_default.peers}
    assert peer_by_name["beta"].status == "resolved"
    assert peer_by_name["missing-peer"].status == "unavailable"
    assert peer_by_name["ambig-peer"].status == "ambiguous-peer"

    # check_peers=True: gating drift includes peer_drift (but NOT the unavailable/ambiguous peers).
    res_checked = att.scan_federation(alpha, check_peers=True)
    assert any(
        d.rule == "attention.unknown-status" and d.location.startswith("beta:")
        for d in res_checked.drift
    )
    assert not any("missing-peer" in d.location for d in res_checked.drift)

    # --public redacts the candidate paths inside ambig-peer's reason too.
    rc, out_pub_json, err = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--federation",
            "--format",
            "json",
            "--public",
        ]
    )
    assert rc == 0, err
    _assert_no_absolute_paths(
        out_pub_json, [str(tmp_path), str(ambig1), str(ambig2), str(alpha), str(beta)]
    )

    # Repo with no declared peers under --federation scans local items cleanly with peers=[].
    solo = _make_federated_repo(tmp_path / "solo", "solo", peers=[])
    _add_plan(
        solo, id6="55sop-pun66", set_id="s", order=1, slug="solo-ok", status="approved"
    )
    solo_res = att.scan_federation(solo)
    assert solo_res.peers == []
    assert len(solo_res.items) == 1
    assert solo_res.items[0].project == "solo"


# --------------------------------------------------------------------------------------
# V-03: 3-repo rendering (plain, table, JSON, --agent), --public redaction, non-federated parity
# --------------------------------------------------------------------------------------


def test_render_json_table_agent_and_public_three_repo_federation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3-repository scratch federation across plain text, table, JSON, and --agent modes,
    verifying project labels, peers[] keyed by 'name', unavailable header, --public redaction,
    and byte-identical non-federated backward compatibility."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    alpha = _make_federated_repo(
        tmp_path / "alpha", "alpha", peers=["beta", "gamma", "ghost-offline"]
    )
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    gamma = _make_federated_repo(tmp_path / "gamma", "gamma", peers=["beta"])

    missing_abs = str(tmp_path / "secret local dir" / "ghost-offline")
    _write_local_json(alpha, federation_paths={"ghost-offline": missing_abs})

    _add_plan(
        alpha,
        id6="11bab-bob22",
        set_id="fed",
        order=1,
        slug="a-plan",
        status="approved",
    )
    _add_plan(
        beta,
        id6="22ced-feg33",
        set_id="fed",
        order=2,
        slug="b-plan",
        status="approved",
        item_dependencies=["executed:alpha/11bab-bob22"],
    )
    _add_plan(
        gamma,
        id6="33hih-jok44",
        set_id="fed",
        order=3,
        slug="g-plan",
        status="approved",
        item_dependencies=["executed:beta/22ced-feg33"],
    )

    forbidden = [
        str(tmp_path),
        str(alpha),
        str(beta),
        str(gamma),
        missing_abs,
        "secret local dir",
        str(aw_home),
    ]

    # 1. JSON with --federation --public
    rc, out_json, err = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--federation",
            "--format",
            "json",
            "--public",
        ]
    )
    assert rc == 0, err
    _assert_no_absolute_paths(out_json, forbidden)
    payload = json.loads(out_json)
    assert payload["valid"] is True
    assert {it["project"] for it in payload["items"]} == {"alpha", "beta", "gamma"}
    peers_by_name = {p["name"]: p for p in payload["peers"]}
    assert set(peers_by_name.keys()) == {"beta", "gamma", "ghost-offline"}
    assert peers_by_name["beta"]["status"] == "resolved"
    assert peers_by_name["gamma"]["status"] == "resolved"
    assert peers_by_name["ghost-offline"]["status"] == "unavailable"
    for p in payload["peers"]:
        assert set(p.keys()) == {
            "name",
            "status",
            "root_source",
            "ref",
            "commit",
            "local_ahead_hint",
            "reason",
        }
        assert "alias" not in p
        assert "peer_root" not in p
        assert "candidates" not in p

    # 2. Plain text (--no-color) with --federation --public
    rc, out_plain, err = _run_cli(
        ["attention", "--dir", str(alpha), "--federation", "--no-color", "--public"]
    )
    assert rc == 0, err
    _assert_no_absolute_paths(out_plain, forbidden)
    assert out_plain.splitlines()[0].startswith("Unavailable peers:")
    assert "ghost-offline (unavailable" in out_plain.splitlines()[0]
    assert "[alpha]" in out_plain
    assert "[beta]" in out_plain
    assert "[gamma]" in out_plain

    # 3. Columnar table (--cols explicit + default leading Project column) with --federation --public
    rc, out_tbl, err = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--federation",
            "--cols",
            "project,type,id,status,deps",
            "--public",
        ]
    )
    assert rc == 0, err
    _assert_no_absolute_paths(out_tbl, forbidden)
    assert "Unavailable peers:" in out_tbl
    assert "Project" in out_tbl
    assert "alpha" in out_tbl and "beta" in out_tbl and "gamma" in out_tbl

    fed_res = att.scan_federation(alpha)
    tbl_default = att.render_table(
        fed_res.items,
        fed_res.drift,
        term=T.Term(color=False),
        peers=fed_res.peers,
        public=True,
        known_paths=fed_res.known_paths,
    )
    _assert_no_absolute_paths(tbl_default, forbidden)
    tbl_lines = tbl_default.splitlines()
    assert tbl_lines[0].startswith("Unavailable peers:")
    assert tbl_lines[1].startswith("Project")

    # 4. --agent mode with --federation --public
    rc, out_agent, err = _run_cli(
        ["attention", "--dir", str(alpha), "--federation", "--agent", "--public"]
    )
    assert rc == 0, err
    _assert_no_absolute_paths(out_agent, forbidden)
    agent_rec = json.loads(out_agent.strip().splitlines()[-1])
    assert agent_rec["outcome"] == "clean"
    assert agent_rec["exit"] == 0

    rc_chk, out_chk_agent, _ = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--federation",
            "--check",
            "--agent",
            "--public",
        ]
    )
    assert rc_chk == 0
    _assert_no_absolute_paths(out_chk_agent, forbidden)

    # Also verify --agent --verbose emits data.items[].project and data.peers[].name
    rc_v, out_agent_v, err_v = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--federation",
            "--agent",
            "--verbose",
            "--public",
        ]
    )
    assert rc_v == 0, err_v
    _assert_no_absolute_paths(out_agent_v, forbidden)
    agent_v_rec = json.loads(out_agent_v.strip().splitlines()[-1])
    if "data" in agent_v_rec:
        assert {it["project"] for it in agent_v_rec["data"]["items"]} == {
            "alpha",
            "beta",
            "gamma",
        }
        assert {p["name"] for p in agent_v_rec["data"]["peers"]} == {
            "beta",
            "gamma",
            "ghost-offline",
        }

    # 5. Non-federated single-project backward compatibility: NO "project", NO "peers", NO "Project" column!
    rc, out_single_json, err = _run_cli(
        ["attention", "--dir", str(alpha), "--format", "json"]
    )
    assert rc == 0, err
    single_payload = json.loads(out_single_json)
    assert "peers" not in single_payload
    assert len(single_payload["items"]) == 1
    assert "project" not in single_payload["items"][0]

    rc, out_single_plain, err = _run_cli(
        ["attention", "--dir", str(alpha), "--no-color"]
    )
    assert rc == 0, err
    assert "[alpha]" not in out_single_plain
    assert "Unavailable peers:" not in out_single_plain

    single_items, single_drift = att.scan(alpha)
    single_tbl = att.render_table(single_items, single_drift, term=T.Term(color=False))
    assert not single_tbl.splitlines()[0].startswith("Project")

    # 6. --public outside an AW project must scrub the non-project absolute path (including spaces).
    non_aw_dir = tmp_path / "non aw dir with spaces"
    non_aw_dir.mkdir()
    for extra_flags in ([], ["--format", "json"], ["--agent"]):
        rc_na, out_na, err_na = _run_cli(
            [
                "attention",
                "--dir",
                str(non_aw_dir),
                "--federation",
                "--public",
                *extra_flags,
            ]
        )
        assert rc_na == 2
        _assert_no_absolute_paths(
            out_na + err_na,
            [str(tmp_path), str(non_aw_dir), "non aw dir with spaces"],
        )


# --------------------------------------------------------------------------------------
# V-04: End-to-end CLI tests (flags, aliases, --projects subset, exit-2 refusals, --check-peers)
# --------------------------------------------------------------------------------------


def test_cli_federation_flags_projects_subset_and_refusals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CLI end-to-end: --federation, --projects subset & undeclared exit-2, --check-peers
    refusal without federation & gating with federation, --public, -o depth, and aliases."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=["beta", "gamma"])
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    gamma = _make_federated_repo(tmp_path / "gamma", "gamma", peers=["beta"])

    _add_plan(
        alpha, id6="11bab-bob22", set_id="s", order=1, slug="a1", status="approved"
    )
    _add_plan(
        beta,
        id6="22ced-feg33",
        set_id="s",
        order=2,
        slug="b1",
        status="approved",
        item_dependencies=["executed:alpha/11bab-bob22"],
    )
    _add_plan(
        gamma,
        id6="33hih-jok44",
        set_id="s",
        order=3,
        slug="g1",
        status="approved",
        item_dependencies=["executed:beta/22ced-feg33"],
    )

    # Clean builder-created SQLite caches in peers before running CLI to prove zero writes (R4.6).
    shutil.rmtree(beta / ".aw" / "state", ignore_errors=True)
    shutil.rmtree(gamma / ".aw" / "state", ignore_errors=True)
    assert _git(beta, "status", "--porcelain").stdout == ""
    assert _git(gamma, "status", "--porcelain").stdout == ""

    # 1. --check-peers WITHOUT --federation or --projects -> exit 2 (human and JSON)
    rc, _out, err = _run_cli(["attention", "--dir", str(alpha), "--check-peers"])
    assert rc == 2
    assert "--check-peers" in err

    rc, out_j, _err = _run_cli(
        ["attention", "--dir", str(alpha), "--check-peers", "--format", "json"]
    )
    assert rc == 2
    j_refusal = json.loads(out_j)
    assert j_refusal["status"] == "cannot-run"

    # 2. --projects alpha,beta -> implicitly enables federation, excludes gamma
    rc, out_sub, err = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--projects",
            "alpha,beta",
            "--format",
            "json",
        ]
    )
    assert rc == 0, err
    sub_payload = json.loads(out_sub)
    assert {it["project"] for it in sub_payload["items"]} == {"alpha", "beta"}
    assert [p["name"] for p in sub_payload["peers"]] == ["beta"]

    # 3. --projects naming an undeclared peer -> exit 2 (D1, human and JSON)
    rc, _out, err = _run_cli(
        ["attention", "--dir", str(alpha), "--projects", "alpha,undeclared-repo"]
    )
    assert rc == 2
    assert "undeclared-repo" in err

    rc, out_undec_j, _err = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--projects",
            "alpha,undeclared-repo",
            "--format",
            "json",
        ]
    )
    assert rc == 2
    assert json.loads(out_undec_j)["status"] == "cannot-run"

    # 4. --federation -o depth -> orders alpha -> beta -> gamma
    rc, out_depth, err = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--federation",
            "-o",
            "depth",
            "--format",
            "json",
        ]
    )
    assert rc == 0, err
    depth_items = json.loads(out_depth)["items"]
    assert [(it["project"], it["id"]) for it in depth_items] == [
        ("alpha", "11bab-bob22"),
        ("beta", "22ced-feg33"),
        ("gamma", "33hih-jok44"),
    ]

    # 5. Aliases (next, att, todo) all accept --federation --format json
    for alias in ("next", "att", "todo"):
        rc_a, out_a, err_a = _run_cli(
            [alias, "--dir", str(alpha), "--federation", "--format", "json"]
        )
        assert rc_a == 0, f"{alias} failed: {err_a}"
        assert {it["project"] for it in json.loads(out_a)["items"]} == {
            "alpha",
            "beta",
            "gamma",
        }

    # 5b. Qualified <project>/<id6> selectors (single and multi-token) match without false refusal
    rc_q1, out_q1, err_q1 = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--federation",
            "beta/22ced-feg33",
            "--format",
            "json",
        ]
    )
    assert rc_q1 == 0, err_q1
    q1_items = json.loads(out_q1)["items"]
    assert [(it["project"], it["id"]) for it in q1_items] == [("beta", "22ced-feg33")]

    rc_q2, out_q2, err_q2 = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--federation",
            "alpha/11bab-bob22",
            "gamma/33hih-jok44",
            "--format",
            "json",
        ]
    )
    assert rc_q2 == 0, err_q2
    q2_pairs = {(it["project"], it["id"]) for it in json.loads(out_q2)["items"]}
    assert q2_pairs == {("alpha", "11bab-bob22"), ("gamma", "33hih-jok44")}

    # 6. --check ignores peer drift by default and fails closed with --check-peers
    bad_plan = (
        beta
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261211-s-09-77bad-pin88-bad.ipd.md"
    )
    bad_plan.write_text(
        "---\nid: 77bad-pin88\nstatus: invalid-peer-status\n---\n# Bad peer plan\n",
        encoding="utf-8",
    )
    _git(beta, "add", ".aw")
    _git(beta, "commit", "-q", "-m", "commit invalid peer plan")

    rc_no_cp, out_no_cp, err_no_cp = _run_cli(
        ["attention", "--dir", str(alpha), "--federation", "--check"]
    )
    assert rc_no_cp == 0, err_no_cp
    assert "the view is valid" in out_no_cp

    rc_cp, out_cp, _err_cp = _run_cli(
        [
            "attention",
            "--dir",
            str(alpha),
            "--federation",
            "--check",
            "--check-peers",
            "--public",
        ]
    )
    assert rc_cp == 1
    assert "attention.unknown-status" in out_cp
    _assert_no_absolute_paths(
        out_cp, [str(tmp_path), str(alpha), str(beta), str(gamma)]
    )

    # Confirm zero writes to peer repositories across all CLI invocations (R4.6).
    assert not (beta / ".aw" / "state").exists()
    assert not (gamma / ".aw" / "state").exists()
    assert _git(beta, "status", "--porcelain").stdout == ""
    assert _git(gamma, "status", "--porcelain").stdout == ""
