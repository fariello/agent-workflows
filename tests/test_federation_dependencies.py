"""Behavioral tests for qualified Item-Dependencies grammar, federated check/lint/pre-commit
evaluator, D4/D8(b) federation config checks, and dependency setter/remover (Set awfed Order 03,
IPD 88nir-mam44).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
from typing import Any, List, Optional, Tuple

import pytest

from agent_workflows import artifact_core
from agent_workflows import artifact_meta
from agent_workflows import check_engine as ce
from agent_workflows import cli
from agent_workflows import federation
from agent_workflows import install_wizard
from agent_workflows import ipd_schema as S
from agent_workflows import project_context
from agent_workflows import project_registry
from agent_workflows import review_findings as rf
from agent_workflows import status_set
from agent_workflows.hooks import ipd_dependency_statement_gate as dep_hook
from tests.record_builder import RecordBuilder


# --------------------------------------------------------------------------------------
# Test helpers (real git repos, real AW metadata logs, isolated AW_HOME)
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
    federation_block: Any = None,
    include_federation_key: bool = False,
    preset: str = "private-target",
    records_backend: str = "repository",
    delivery_mode: str = "tracked",
    extra: Optional[dict] = None,
) -> Path:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    pls, gps, _, _, _ = install_wizard.get_preset_defaults(preset)
    if records_backend == "repository-untracked":
        pls["records"] = "target-ignored"
        gps["records"] = "ignored"
    data: dict = {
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
    if federation_block is not None or include_federation_key:
        data["federation"] = federation_block
    if extra:
        data.update(extra)
    proj_file = cfg_dir / "project.json"
    proj_file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return proj_file


def _make_federated_repo(
    repo: Path,
    name: Optional[str],
    *,
    peers: Optional[List[str]] = None,
    ref: Optional[str] = None,
    records_backend: str = "repository",
    preset: str = "private-target",
    commit: bool = True,
) -> Path:
    _init_git_repo(repo)
    fed: Optional[dict] = None
    if name is not None:
        fed = {"name": name, "peers": list(peers or [])}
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
    (repo / ".aw" / "records" / "specs" / "draft").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "README.md").write_text(
        "# Plans\n", encoding="utf-8"
    )
    (repo / ".aw" / ".gitignore").write_text(
        "/state/\n/config/local.json\n", encoding="utf-8"
    )
    if commit:
        _git(
            repo,
            "add",
            ".aw/.gitignore",
            ".aw/config/project.json",
            ".aw/records/plans/README.md",
        )
        _git(repo, "commit", "-q", "-m", f"init {name or repo.name}")
    return repo


def _conformant_plan_body(title: str = "Sample plan") -> str:
    return (
        f"## Goal\n\n{title}.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: Core work\n\n"
        "- [ ] E-01 Perform sample action.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: Action completed.\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Standard layout.\n\n"
        "## Findings\n\n"
        "| ID | Severity | Remediation Risk | Persona | Finding |\n"
        "|---|---|---|---|---|\n"
        "| F-01 | Low | Low | Correctness | Sample finding. |\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. Update `x.py`.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "- `python3 -m pytest tests/test_sample.py`\n\n"
        "## Spec / documentation sync\n\n"
        "- None required.\n\n"
        "## Open questions\n\n"
        "None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: Paste pytest output for `tests/test_sample.py`.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _add_plan(
    repo: Path,
    *,
    id6: str,
    order: int = 1,
    setid: str = "demo",
    status: str = "draft",
    item_deps: str = "none",
    slug: str = "sample",
    commit: bool = True,
    conformant: bool = False,
    date: str = "2026-12-15",
) -> Path:
    body = _conformant_plan_body(f"Plan {id6}") if conformant else "## Goal\ng\n"
    extra: dict[str, Any] = {}
    if conformant:
        extra["priority"] = "medium"
        extra["work_kind"] = "feature"
        extra["short_description"] = f"Sample plan {id6}"
        if status in ("reviewed", "approved"):
            extra["readiness"] = "go-pending-approval"
        if status == "approved":
            extra["approval"] = "maintainer 2026-12-15"
    p = Path(
        RecordBuilder(repo).plan(
            title=f"Plan {id6}",
            when=date,
            plan_role="child",
            scope_paths="x.py",
            item_dependencies=item_deps,
            status=status,
            set=setid,
            order=order,
            id6=id6,
            slug=slug,
            body=body,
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


def _add_spec(
    repo: Path,
    *,
    id6: str,
    status: str = "approved",
    slug: str = "contract",
    commit: bool = True,
) -> Path:
    p = Path(
        RecordBuilder(repo).spec(
            id6=id6,
            status=status,
            slug=slug,
            body="## Summary\nContract.\n",
        )
    )
    if commit:
        meta_log = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
        to_add = [str(p.relative_to(repo))]
        if meta_log.is_file():
            to_add.append(str(meta_log.relative_to(repo)))
        _git(repo, "add", *to_add)
        _git(repo, "commit", "-q", "-m", f"add spec {id6}")
    return p


def _register_peer(aw_home: Path, repo: Path, federation_name: str) -> str:
    pid = project_context._derive_project_id(project_context._canonical_path(repo))
    project_registry.register_or_update_project(
        repo_path=str(repo),
        aw_home=str(aw_home),
        project_id=pid,
        delivery_mode="tracked",
        records_backend="repository",
        enabled_hosts=["opencode", "claude", "antigravity"],
        federation_name=federation_name,
    )
    return pid


def _run_cli(
    argv: List[str], capsys: pytest.CaptureFixture[str]
) -> Tuple[int, str, str]:
    try:
        rc = cli.main(argv)
    except SystemExit as exc:
        rc = int(exc.code) if isinstance(exc.code, int) else 1
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


# --------------------------------------------------------------------------------------
# V-01: Qualified & Set-target grammar, canonicalization, round-trip, normalization, cycles
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_grammar_and_canonical_qualified_artifact_and_set_edges() -> None:
    """Qualified artifact edges and resolved OQ-02 Set targets parse, round-trip, and sort safely."""
    # All six shared rule constants exist with exact canonical strings.
    assert S.RULE_IPD_DEP_UNDECLARED_PEER == "check.ipd-dependency-undeclared-peer"
    assert S.RULE_IPD_DEP_PEER_UNAVAILABLE == "check.ipd-dependency-peer-unavailable"
    assert S.RULE_IPD_DEP_AMBIGUOUS_PEER == "check.ipd-dependency-ambiguous-peer"
    assert S.RULE_IPD_DEP_SELF_QUALIFIED == "check.ipd-dependency-self-qualified"
    assert S.RULE_FEDERATION_INVALID_CONFIG == "check.federation-invalid-config"
    assert (
        S.RULE_FEDERATION_UNSUPPORTED_BACKEND == "check.federation-unsupported-backend"
    )

    # 4-argument backward compatibility for ItemDependency callers.
    legacy_edge = S.ItemDependency("executed", "ipd", None, "abc123")
    assert legacy_edge.project is None
    assert legacy_edge.is_set_target is False
    assert legacy_edge.set_id is None
    assert legacy_edge.canonical() == "executed:abc123"

    # Valid edges across all kinds: unqualified, qualified, local Set, peer Set, singleton Set.
    valid_cases = [
        ("executed:abc123", "executed", "ipd", None, "abc123", None, False),
        (
            "executed:alpha/88nir-mam44",
            "executed",
            "ipd",
            None,
            "88nir-mam44",
            "alpha",
            False,
        ),
        ("exists:spec:abc123", "exists", "spec", None, "abc123", None, False),
        (
            "exists:spec:acelm/12bob-cat34",
            "exists",
            "spec",
            None,
            "12bob-cat34",
            "acelm",
            False,
        ),
        (
            "exists:backlog:alpha-web/abc123",
            "exists",
            "backlog",
            None,
            "abc123",
            "alpha-web",
            False,
        ),
        (
            "state:spec:implemented:acelm/12bob-cat34",
            "state",
            "spec",
            "implemented",
            "12bob-cat34",
            "acelm",
            False,
        ),
        (
            "state:backlog:graduated:alpha/abc123",
            "state",
            "backlog",
            "graduated",
            "abc123",
            "alpha",
            False,
        ),
        ("executed:set/awfed", "executed", "set", None, "awfed", None, True),
        (
            "executed:set/88nir-mam44",
            "executed",
            "set",
            None,
            "88nir-mam44",
            None,
            True,
        ),
        (
            "executed:alpha/set/awfed",
            "executed",
            "set",
            None,
            "awfed",
            "alpha",
            True,
        ),
        ("exists:set:set/awfed", "exists", "set", None, "awfed", None, True),
        (
            "exists:set:alpha/set/awfed",
            "exists",
            "set",
            None,
            "awfed",
            "alpha",
            True,
        ),
    ]
    for tok, kind, ttype, status, tid, proj, is_set in valid_cases:
        edge, err = S._parse_item_dependency_edge(tok)
        assert err is None, f"{tok} failed: {err}"
        assert edge is not None
        assert (
            edge.kind,
            edge.target_type,
            edge.status,
            edge.id6,
            edge.project,
            edge.is_set_target,
        ) == (kind, ttype, status, tid, proj, is_set)
        assert edge.set_id == (tid if is_set else None)
        assert edge.canonical() == tok

    # Round-trip through artifact_meta.parse_item_dependencies_field (string and stored-list).
    combined = (
        "state:spec:approved:acelm/12bob-cat34, executed:alpha/set/awfed, "
        "executed:abc123, exists:set:set/demo, executed:alpha/abc123"
    )
    decl, stored = artifact_meta.parse_item_dependencies_field(combined)
    assert decl == "listed"
    assert len(stored) == 5
    # Re-parse stored list directly (metadata log replay shape).
    decl2, stored2 = artifact_meta.parse_item_dependencies_field(stored)
    assert decl2 == "listed"
    assert stored2 == stored
    raw_joined = ", ".join(entry["raw"] for entry in stored2)
    canon_str, cerr = S.canonical_item_dependencies(raw_joined)
    assert cerr is None
    assert canon_str == raw_joined

    # None-safe deterministic sort order: unqualified edges keep exact existing order and
    # sort ahead of qualified edges without raising TypeError.
    edges, ready, perr = S.parse_item_dependencies(
        "executed:beta/aaa111, executed:zzz999, executed:aaa111, executed:alpha/zzz999, "
        "executed:set/demo, executed:alpha/set/demo"
    )
    assert perr is None and ready is True
    assert [e.canonical() for e in edges] == [
        "executed:aaa111",
        "executed:zzz999",
        "executed:alpha/zzz999",
        "executed:beta/aaa111",
        "executed:set/demo",
        "executed:alpha/set/demo",
    ]

    # Self-qualification normalization (D9) for artifact and Set targets.
    e_self = S.ItemDependency("executed", "ipd", None, "abc123", "alpha")
    assert S.normalize_self_qualified(e_self, "alpha") == S.ItemDependency(
        "executed", "ipd", None, "abc123", None
    )
    assert S.normalize_self_qualified(e_self, "beta") == e_self
    assert S.normalize_self_qualified(e_self, None) == e_self
    e_set_self = S.ItemDependency("executed", "set", None, "awfed", "alpha")
    assert S.normalize_self_qualified(e_set_self, "alpha") == S.ItemDependency(
        "executed", "set", None, "awfed", None
    )


@pytest.mark.core
def test_grammar_rejects_invalid_set_and_slash_forms() -> None:
    """Malformed qualifiers, state:set:..., type/target mismatches, and bad slash forms fail."""
    bad_tokens = [
        # state:set:... rejected per resolved OQ-02 Option 1
        "state:set:executed:set/awfed",
        "state:set:approved:alpha/set/awfed",
        "state:ipd:approved:set/awfed",
        "state:ipd:approved:alpha/set/awfed",
        # Type/target mismatches
        "exists:ipd:set/awfed",
        "exists:ipd:alpha/set/awfed",
        "exists:spec:set/awfed",
        "exists:set:abc123",
        "exists:set:alpha/abc123",
        # Legacy prefix syntax rejected
        "alpha/executed:abc123",
        # Malformed slash forms
        "executed:/abc123",
        "executed:alpha/",
        "executed:alpha//abc123",
        "executed:alpha/notset/awfed",
        "executed:alpha/set/awfed/extra",
        # Invalid federation name qualifier (uppercase, leading digit, underscore, newline)
        "executed:Alpha/abc123",
        "executed:1alpha/abc123",
        "executed:a_b/abc123",
        "executed:alpha\n/abc123",
        # Invalid setid (uppercase, traversal, whitespace, trailing newline)
        "executed:set/Awfed",
        "executed:set/..",
        "executed:alpha/set/bad_set",
        "executed:alpha/set/awfed\n",
        "exists:set:set/bad set",
        # Illegal state:ipd:executed remains rejected for qualified form too
        "state:ipd:executed:alpha/abc123",
    ]
    for tok in bad_tokens:
        edge, err = S._parse_item_dependency_edge(tok)
        assert edge is None and err is not None, f"Expected error for {tok!r}"


@pytest.mark.core
def test_cycle_detection_legacy_str_and_qualified_id() -> None:
    """item_dependency_cycles supports both bare str and QualifiedId(project, id6) graphs (D2)."""
    # Legacy Dict[str, List[str]]
    legacy_cycles = S.item_dependency_cycles(
        {"aaa111": ["bbb222"], "bbb222": ["aaa111"]}
    )
    assert len(legacy_cycles) == 1
    assert set(legacy_cycles[0]) == {"aaa111", "bbb222"}

    # QualifiedId graph with None project and colliding id6 across projects (acyclic!).
    Q = federation.QualifiedId
    acyclic_graph = {
        Q(None, "abc123"): [Q("alpha", "abc123")],
        Q("alpha", "abc123"): [Q("beta", "abc123")],
        Q("beta", "abc123"): [],
    }
    assert S.item_dependency_cycles(acyclic_graph) == []

    # Real cross-project cycle with None project mixed with named peer (None-safe sort!).
    cyclic_graph = {
        Q(None, "abc123"): [Q("alpha", "abc123")],
        Q("alpha", "abc123"): [Q(None, "abc123")],
    }
    q_cycles = S.item_dependency_cycles(cyclic_graph)
    assert len(q_cycles) == 1
    assert set(q_cycles[0]) == {Q(None, "abc123"), Q("alpha", "abc123")}


# --------------------------------------------------------------------------------------
# V-02: Shared check_engine verdicts, RULE_REGISTRY, collisions (D2), D4 & D8(b) config
# --------------------------------------------------------------------------------------


def test_check_engine_rule_registry_and_verdicts_d1_d5_d9(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify RULE_REGISTRY tiers, undeclared-peer, unavailable/require_peers, ambiguous-peer,
    worktree collapse, self-qualified warning, and local/peer Set targets."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    # RULE_REGISTRY severity and invariant registration.
    assert ce.RULE_REGISTRY[S.RULE_IPD_DEP_UNDECLARED_PEER].severity == "error"
    assert ce.RULE_REGISTRY[S.RULE_IPD_DEP_UNDECLARED_PEER].invariant == "I-08"
    assert ce.RULE_REGISTRY[S.RULE_IPD_DEP_AMBIGUOUS_PEER].severity == "error"
    assert ce.RULE_REGISTRY[S.RULE_IPD_DEP_AMBIGUOUS_PEER].invariant == "I-08"
    assert ce.RULE_REGISTRY[S.RULE_IPD_DEP_PEER_UNAVAILABLE].severity == "warning"
    assert ce.RULE_REGISTRY[S.RULE_IPD_DEP_PEER_UNAVAILABLE].invariant == "I-08"
    assert ce.RULE_REGISTRY[S.RULE_IPD_DEP_SELF_QUALIFIED].severity == "warning"
    assert ce.RULE_REGISTRY[S.RULE_IPD_DEP_SELF_QUALIFIED].invariant == "I-08"
    assert ce.RULE_REGISTRY[S.RULE_FEDERATION_INVALID_CONFIG].severity == "error"
    assert ce.RULE_REGISTRY[S.RULE_FEDERATION_INVALID_CONFIG].invariant == ""
    assert ce.RULE_REGISTRY[S.RULE_FEDERATION_UNSUPPORTED_BACKEND].severity == "error"
    assert ce.RULE_REGISTRY[S.RULE_FEDERATION_UNSUPPORTED_BACKEND].invariant == ""

    # Verify artifact_core.drift_exit_code contrast: warning & error -> 1, info -> 0.
    assert (
        artifact_core.drift_exit_code(
            [
                artifact_core.Drift(
                    "x", S.RULE_IPD_DEP_PEER_UNAVAILABLE, "w", severity="warning"
                )
            ]
        )
        == 1
    )
    assert (
        artifact_core.drift_exit_code(
            [
                artifact_core.Drift(
                    "x", S.RULE_IPD_DEP_PEER_UNAVAILABLE, "e", severity="error"
                )
            ]
        )
        == 1
    )
    assert (
        artifact_core.drift_exit_code(
            [artifact_core.Drift("x", "check.info-sample", "i", severity="info")]
        )
        == 0
    )

    # Create sibling repos alpha (present) and beta (consumer).
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    _add_plan(alpha, id6="aaa111", order=1, setid="aset", status="executed")
    _add_spec(alpha, id6="sss111", status="approved")
    alpha_head_before = _git(alpha, "rev-parse", "HEAD").stdout.strip()
    alpha_status_before = _git(alpha, "status", "--porcelain").stdout.strip()

    # D1: undeclared-peer is ALWAYS error whether peer is PRESENT or ABSENT on disk.
    beta_undec = _make_federated_repo(tmp_path / "beta-undec", "beta", peers=[])
    _add_plan(
        beta_undec,
        id6="bbb111",
        order=1,
        setid="bset",
        item_deps="executed:alpha/aaa111, executed:ghost/zzz999",
    )
    drifts_undec = ce.evaluate_ipd_dependencies(beta_undec, phase="check")
    undec_drifts = [d for d in drifts_undec if d.rule == S.RULE_IPD_DEP_UNDECLARED_PEER]
    assert len(undec_drifts) == 2
    assert all(d.severity == "error" for d in undec_drifts)

    # Declare alpha and ghost in beta; test ok, peer Set, local Set, singleton Set, self-qualified,
    # and unavailable (warning vs error under require_peers=True).
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha", "ghost"])
    _add_plan(beta, id6="bbb001", order=1, setid="bbb001", item_deps="none")
    _add_plan(
        beta,
        id6="bbb002",
        order=2,
        setid="bset",
        item_deps=(
            "executed:alpha/aaa111, exists:spec:alpha/sss111, "
            "executed:alpha/set/aset, exists:set:alpha/set/aset, "
            "executed:set/bbb001, exists:set:set/bbb001"
        ),
    )
    # Singleton Set target referencing own singleton setid must NOT trigger self-dependency.
    _add_plan(
        beta,
        id6="bbb003",
        order=1,
        setid="bbb003",
        item_deps="exists:set:set/bbb003",
    )
    drifts_clean = ce.evaluate_ipd_dependencies(beta, phase="check")
    dep_rules_clean = [d for d in drifts_clean if d.rule.startswith("check.ipd-")]
    assert dep_rules_clean == []

    # Peer dangling Set target and local dangling Set target.
    _add_plan(
        beta,
        id6="bbb004",
        order=4,
        setid="bset",
        item_deps="executed:alpha/set/nosuchset, exists:set:set/nolocalset",
    )
    drifts_dang_set = ce.evaluate_ipd_dependencies(beta, phase="check")
    dang_rules = [d for d in drifts_dang_set if d.rule == S.RULE_IPD_DEP_DANGLING]
    assert len(dang_rules) == 2

    # Unavailable peer: severity="warning" by default, severity="error" with require_peers=True.
    beta_unav = _make_federated_repo(tmp_path / "beta-unav", "beta", peers=["ghost"])
    _add_plan(
        beta_unav,
        id6="bbb010",
        order=1,
        setid="bset",
        item_deps="executed:ghost/zzz999",
    )
    d_default = ce.evaluate_ipd_dependencies(
        beta_unav, phase="check", require_peers=False
    )
    d_req = ce.evaluate_ipd_dependencies(beta_unav, phase="check", require_peers=True)
    assert len(d_default) == 1
    assert d_default[0].rule == S.RULE_IPD_DEP_PEER_UNAVAILABLE
    assert d_default[0].severity == "warning"
    assert len(d_req) == 1
    assert d_req[0].rule == S.RULE_IPD_DEP_PEER_UNAVAILABLE
    assert d_req[0].severity == "error"

    # Self-qualified edge emits RULE_IPD_DEP_SELF_QUALIFIED warning and resolves locally (D9).
    beta_self = _make_federated_repo(tmp_path / "beta-self", "beta", peers=["alpha"])
    _add_plan(beta_self, id6="bbb020", order=1, setid="bset", item_deps="none")
    _add_plan(
        beta_self,
        id6="bbb021",
        order=2,
        setid="bset",
        item_deps="executed:beta/bbb020",
    )
    d_self = ce.evaluate_ipd_dependencies(beta_self, phase="check")
    assert [d.rule for d in d_self] == [S.RULE_IPD_DEP_SELF_QUALIFIED]
    assert d_self[0].severity == "warning"
    assert "executed:bbb020" in d_self[0].detail

    # D5: two distinct registered repos for "dup" -> ambiguous-peer error; two worktrees of one repo -> ok.
    dup1 = _make_federated_repo(tmp_path / "dup-one", "dup")
    _add_plan(dup1, id6="ddd111", order=1, setid="dset", status="executed")
    dup2 = _make_federated_repo(tmp_path / "dup-two", "dup")
    _add_plan(dup2, id6="ddd111", order=1, setid="dset", status="executed")
    _register_peer(aw_home, dup1, "dup")
    _register_peer(aw_home, dup2, "dup")

    beta_amb = _make_federated_repo(tmp_path / "beta-amb", "beta", peers=["dup"])
    _add_plan(
        beta_amb, id6="bbb030", order=1, setid="bset", item_deps="executed:dup/ddd111"
    )
    d_amb = ce.evaluate_ipd_dependencies(beta_amb, phase="check")
    assert [d.rule for d in d_amb] == [S.RULE_IPD_DEP_AMBIGUOUS_PEER]
    assert d_amb[0].severity == "error"
    assert "local.json" in d_amb[0].detail
    assert str(dup1.resolve().as_posix()) in d_amb[0].detail
    assert str(dup2.resolve().as_posix()) in d_amb[0].detail

    # Same-repo worktrees collapse cleanly (no ambiguous-peer).
    wt_repo = _make_federated_repo(tmp_path / "single-peer", "single-peer")
    _add_plan(wt_repo, id6="www111", order=1, setid="wset", status="executed")
    wt_branch = tmp_path / "single-peer-wt"
    _git(wt_repo, "worktree", "add", "-b", "wt-branch", str(wt_branch), "main")
    _register_peer(aw_home, wt_repo, "single-peer")
    _register_peer(aw_home, wt_branch, "single-peer")

    beta_wt = _make_federated_repo(tmp_path / "beta-wt", "beta", peers=["single-peer"])
    _add_plan(
        beta_wt,
        id6="bbb031",
        order=1,
        setid="bset",
        item_deps="executed:single-peer/www111",
    )
    assert ce.evaluate_ipd_dependencies(beta_wt, phase="check") == []

    # R4.6: peer alpha was never mutated.
    assert _git(alpha, "status", "--porcelain").stdout.strip() == alpha_status_before
    assert _git(alpha, "rev-parse", "HEAD").stdout.strip() == alpha_head_before


def test_collision_d2_isolation_and_cross_project_cycles(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Deliberate id6 collision across sibling repos causes zero false self-dependency,
    retired-target, or local review-findings bleed, while real cross-project cycles are caught."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    shared_id = "12bob-cat34"

    # Peer alpha holds shared_id (live/executed), live_peer_id (live/executed), and ret111 (retired).
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha", peers=["beta"])
    _add_plan(alpha, id6=shared_id, order=1, setid="aset", status="executed")
    _add_plan(alpha, id6="ret111", order=2, setid="aset", status="superseded")
    _add_plan(alpha, id6="ret222", order=3, setid="aset", status="executed")

    # Local beta holds a plan with the EXACT SAME id6 depending on alpha/<shared_id>,
    # a locally retired plan ret222 (superseded locally while executed in alpha),
    # plus a local review finding on local shared_id that must NOT bleed onto alpha/<shared_id>.
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _add_plan(beta, id6="ret222", order=9, setid="bset", status="superseded")
    _add_plan(
        beta,
        id6=shared_id,
        order=1,
        setid="bset",
        status="approved",
        item_deps=f"executed:alpha/{shared_id}, executed:alpha/ret222",
    )
    # Write a genuine blocking review finding on beta's local shared_id and verify it does NOT
    # bleed onto executed:alpha/<shared_id>, while it DOES block a local edge to shared_id.
    RecordBuilder(beta).review(
        shared_id,
        when="2026-12-15",
        set="bset",
        order=1,
        slug="review",
        reviewer="test",
        verdict="REVIEWED - OPEN QUESTIONS",
        rounds=[
            rf.Round(
                1,
                (
                    rf.Finding(
                        "F-1",
                        "high",
                        "IN-SCOPE",
                        "rubric",
                        "x.py:1",
                        "Local blocking finding on beta's own plan",
                        "Overall:Low",
                        "open",
                        "pending fix",
                    ),
                ),
                (),
            )
        ],
    )
    assert len(ce._findings_blocks_for(beta, shared_id, None)) >= 1

    drifts = ce.evaluate_ipd_dependencies(beta, phase="check")
    rules = [d.rule for d in drifts]
    assert S.RULE_IPD_DEP_MALFORMED not in rules
    assert S.RULE_IPD_DEP_CYCLE not in rules
    assert S.RULE_IPD_DEP_RETIRED_TARGET not in rules
    assert ce._REVIEW_DEP_BLOCKED_RULE not in rules

    # Peer retired target IS caught against peer's PeerArtifact.
    _add_plan(
        beta,
        id6="bbb999",
        order=2,
        setid="bset",
        status="draft",
        item_deps="executed:alpha/ret111",
    )
    drifts_ret = ce.evaluate_ipd_dependencies(beta, phase="check")
    ret_findings = [d for d in drifts_ret if d.rule == S.RULE_IPD_DEP_RETIRED_TARGET]
    assert len(ret_findings) == 1
    assert "alpha/ret111" in ret_findings[0].detail

    # Real cross-project cycle: gamma -> beta2 -> alpha2 -> gamma (with colliding IDs!).
    alpha2 = _make_federated_repo(tmp_path / "alpha2", "alpha2", peers=["gamma"])
    beta2 = _make_federated_repo(tmp_path / "beta2", "beta2", peers=["alpha2"])
    gamma = _make_federated_repo(tmp_path / "gamma", "gamma", peers=["beta2"])
    _add_plan(
        alpha2,
        id6=shared_id,
        order=1,
        setid="aset",
        item_deps=f"executed:gamma/{shared_id}",
    )
    _add_plan(
        beta2,
        id6=shared_id,
        order=1,
        setid="bset",
        item_deps=f"executed:alpha2/{shared_id}",
    )
    _add_plan(
        gamma,
        id6=shared_id,
        order=1,
        setid="gset",
        item_deps=f"executed:beta2/{shared_id}",
    )
    drifts_cyc = ce.evaluate_ipd_dependencies(gamma, phase="check")
    cyc_findings = [d for d in drifts_cyc if d.rule == S.RULE_IPD_DEP_CYCLE]
    assert len(cyc_findings) == 1
    assert f"gamma/{shared_id}" in cyc_findings[0].detail
    assert f"beta2/{shared_id}" in cyc_findings[0].detail
    assert f"alpha2/{shared_id}" in cyc_findings[0].detail


def test_check_engine_d4_invalid_config_and_d8b_unsupported_backend(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D4 invalid federation config and D8(b) unsupported backends report expected rule IDs and tokens."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    # Single-project repo with no federation block is completely unchanged (0 federation findings).
    plain = _make_federated_repo(tmp_path / "plain", None)
    assert ce.check_federation_config(plain) == []

    # D4: missing federation.name, invalid peers, invalid ref, non-dict federation.
    bad_configs = [
        {"peers": ["alpha"]},
        {"name": "BadName", "peers": []},
        {"name": "alpha", "peers": "not-a-list"},
        {"name": "alpha", "peers": ["BadPeer"]},
        {"name": "alpha", "peers": [], "ref": "--option-inject"},
        "not-a-dict",
    ]
    for idx, bad_fed in enumerate(bad_configs):
        r = tmp_path / f"d4-bad-{idx}"
        _init_git_repo(r)
        _write_project_json(r, federation_block=bad_fed, include_federation_key=True)
        drifts = ce.check_federation_config(r)
        assert any(
            d.rule == S.RULE_FEDERATION_INVALID_CONFIG for d in drifts
        ), f"Expected RULE_FEDERATION_INVALID_CONFIG for {bad_fed!r}, got {drifts}"

    # D8(b): companion, home, and repository-untracked backends carrying a hand-written federation block.
    for backend_name, preset_name in (
        ("companion", "public-target-private-companion"),
        ("home", "local-only"),
        ("repository-untracked", "private-target"),
    ):
        r = _make_federated_repo(
            tmp_path / f"unsup-{backend_name}",
            f"proj-{backend_name}",
            records_backend=backend_name,
            preset=preset_name,
            commit=True,
        )
        # Also mirror project.json to ctx config_project for home backend (matching real `aw install --records-backend home`).
        if backend_name == "home":
            home_ctx = project_context.resolve_project_context(
                target_repo=str(r), aw_home=str(aw_home)
            )
            home_cfg = Path(home_ctx.physical_classes["config_project"])
            home_cfg.parent.mkdir(parents=True, exist_ok=True)
            home_cfg.write_text(
                (r / ".aw" / "config" / "project.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        drifts = ce.check_federation_config(r)
        unsup = [d for d in drifts if d.rule == S.RULE_FEDERATION_UNSUPPORTED_BACKEND]
        assert len(unsup) == 1
        assert f"federation-unsupported-backend:{backend_name}" in unsup[0].detail

        # Also verify check_types invokes check_federation_config ONCE (never double-reported).
        all_drifts = ce.check_types(r, ["all"])
        unsup_all = [
            d for d in all_drifts if d.rule == S.RULE_FEDERATION_UNSUPPORTED_BACKEND
        ]
        assert len(unsup_all) == 1

        # And a qualified edge to such a peer resolves unavailable naming federation-unsupported-backend:<backend>.
        consumer = _make_federated_repo(
            tmp_path / f"consumer-{backend_name}",
            f"consumer-{backend_name}",
            peers=[f"proj-{backend_name}"],
        )
        _register_peer(aw_home, r, f"proj-{backend_name}")
        _add_plan(
            consumer,
            id6="ccc111",
            order=1,
            setid="cset",
            item_deps=f"executed:proj-{backend_name}/aaa111",
        )
        c_drifts = ce.evaluate_ipd_dependencies(consumer, phase="check")
        assert len(c_drifts) == 1
        assert c_drifts[0].rule == S.RULE_IPD_DEP_PEER_UNAVAILABLE
        assert f"federation-unsupported-backend:{backend_name}" in c_drifts[0].detail


# --------------------------------------------------------------------------------------
# V-03: aw ipd lint, aw check --require-peers, and pre-commit dependency gate
# --------------------------------------------------------------------------------------


def test_lint_cli_and_require_peers_and_precommit_gate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify aw ipd lint (author & blocking phases), aw check --require-peers, and pre-commit hook."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    # 1. Unavailable peer in lint (--phase author and --phase pre-execution) vs --require-peers.
    beta = _make_federated_repo(tmp_path / "beta-lint", "beta", peers=["missing-peer"])
    p_unav = _add_plan(
        beta,
        id6="bbb101",
        order=1,
        setid="bset",
        status="approved",
        item_deps="executed:missing-peer/aaa111",
        conformant=True,
    )
    for phase in ("author", "pre-execution"):
        # Without --require-peers: always-visible advisory printed without --detail, exit 0.
        rc, out, err = _run_cli(["ipd", "lint", "--phase", phase, str(p_unav)], capsys)
        assert rc == 0, f"Expected exit 0 at phase {phase}: {out}\n{err}"
        assert S.RULE_IPD_DEP_PEER_UNAVAILABLE in out
        # With --require-peers: blocking error, exit 1.
        rc_req, out_req, err_req = _run_cli(
            ["ipd", "lint", "--phase", phase, "--require-peers", str(p_unav)], capsys
        )
        assert (
            rc_req == 1
        ), f"Expected exit 1 with --require-peers at {phase}: {out_req}\n{err_req}"
        assert S.RULE_IPD_DEP_PEER_UNAVAILABLE in (out_req + err_req)

    # 2. aw check honors --require-peers with warning vs error severity.
    rc_chk, out_chk, _err_chk = _run_cli(
        ["check", "plans", "--dir", str(beta), "--json"], capsys
    )
    assert rc_chk == 1
    payload_chk = json.loads(out_chk)
    unav_diags = [
        d
        for d in payload_chk.get("diagnostics", [])
        if d.get("rule") == S.RULE_IPD_DEP_PEER_UNAVAILABLE
    ]
    assert len(unav_diags) == 1
    assert unav_diags[0]["severity"] == "warning"
    rules_ev_chk = next(
        e["value"] for e in payload_chk.get("evidence", []) if e.get("key") == "rules"
    )
    assert rules_ev_chk["warnings"] >= 1
    assert rules_ev_chk["errors"] == 0

    rc_chk_req, out_chk_req, _err_chk_req = _run_cli(
        ["check", "plans", "--dir", str(beta), "--require-peers", "--json"], capsys
    )
    assert rc_chk_req == 1
    payload_chk_req = json.loads(out_chk_req)
    unav_diags_req = [
        d
        for d in payload_chk_req.get("diagnostics", [])
        if d.get("rule") == S.RULE_IPD_DEP_PEER_UNAVAILABLE
    ]
    assert len(unav_diags_req) == 1
    assert unav_diags_req[0]["severity"] == "error"
    rules_ev_req = next(
        e["value"]
        for e in payload_chk_req.get("evidence", [])
        if e.get("key") == "rules"
    )
    assert rules_ev_req["errors"] >= 1

    # 3. Self-qualified edge in lint: always-visible advisory without --detail, exit 0.
    beta_sq = _make_federated_repo(tmp_path / "beta-sq", "beta", peers=[])
    _add_plan(
        beta_sq, id6="bbb200", order=1, setid="bset", status="executed", conformant=True
    )
    p_sq = _add_plan(
        beta_sq,
        id6="bbb201",
        order=2,
        setid="bset",
        status="approved",
        item_deps="executed:beta/bbb200",
        conformant=True,
    )
    rc_sq, out_sq, _err_sq = _run_cli(["ipd", "lint", str(p_sq)], capsys)
    assert rc_sq == 0
    assert S.RULE_IPD_DEP_SELF_QUALIFIED in out_sq

    # 4. Undeclared peer in lint: ALWAYS exit 1 at default --phase author and blocking phases.
    p_undec = _add_plan(
        beta_sq,
        id6="bbb202",
        order=3,
        setid="bset",
        status="approved",
        item_deps="executed:undecl/aaa111",
        conformant=True,
    )
    for phase in ("author", "pre-execution"):
        rc_u, out_u, err_u = _run_cli(
            ["ipd", "lint", "--phase", phase, str(p_undec)], capsys
        )
        assert rc_u == 1
        assert S.RULE_IPD_DEP_UNDECLARED_PEER in (out_u + err_u)

    # 5. Ambiguous peer in lint: ALWAYS exit 1 at default --phase author and blocking phases.
    amb1 = _make_federated_repo(tmp_path / "lint-amb-1", "ambp")
    _add_plan(amb1, id6="aaa111", order=1, setid="aset", status="executed")
    amb2 = _make_federated_repo(tmp_path / "lint-amb-2", "ambp")
    _add_plan(amb2, id6="aaa111", order=1, setid="aset", status="executed")
    _register_peer(aw_home, amb1, "ambp")
    _register_peer(aw_home, amb2, "ambp")

    beta_amb = _make_federated_repo(tmp_path / "beta-lint-amb", "beta", peers=["ambp"])
    p_amb = _add_plan(
        beta_amb,
        id6="bbb301",
        order=1,
        setid="bset",
        status="approved",
        item_deps="executed:ambp/aaa111",
        conformant=True,
    )
    rc_a, out_a, err_a = _run_cli(["ipd", "lint", str(p_amb)], capsys)
    assert rc_a == 1
    assert S.RULE_IPD_DEP_AMBIGUOUS_PEER in (out_a + err_a)

    # 6. Pre-commit dependency gate: refuses staged undeclared-peer & ambiguous-peer,
    #    does NOT hard-refuse staged unavailable or self-qualified warnings.
    hook_repo = _make_federated_repo(
        tmp_path / "hook-repo", "hookproj", peers=["missing-peer", "ambp"]
    )
    _add_plan(
        hook_repo, id6="hhh000", order=1, setid="hset", status="executed", commit=True
    )

    # Staged unavailable peer -> exit 0 (not hard-refused).
    p_h_unav = _add_plan(
        hook_repo,
        id6="hhh001",
        order=2,
        setid="hset",
        item_deps="executed:missing-peer/aaa111",
        commit=False,
    )
    _git(
        hook_repo,
        "add",
        str(p_h_unav.relative_to(hook_repo)),
        ".aw/records/meta/hhh001.jsonl",
    )
    rc_h1, msgs_h1 = dep_hook.check(hook_repo)
    assert rc_h1 == 0, msgs_h1
    _git(hook_repo, "commit", "-q", "-m", "commit unav")

    # Staged self-qualified edge -> exit 0 (not hard-refused).
    p_h_sq = _add_plan(
        hook_repo,
        id6="hhh002",
        order=3,
        setid="hset",
        item_deps="executed:hookproj/hhh000",
        commit=False,
    )
    _git(
        hook_repo,
        "add",
        str(p_h_sq.relative_to(hook_repo)),
        ".aw/records/meta/hhh002.jsonl",
    )
    rc_h2, msgs_h2 = dep_hook.check(hook_repo)
    assert rc_h2 == 0, msgs_h2
    _git(hook_repo, "commit", "-q", "-m", "commit self-qual")

    # Staged undeclared-peer -> exit 1.
    p_h_undec = _add_plan(
        hook_repo,
        id6="hhh003",
        order=4,
        setid="hset",
        item_deps="executed:unknown/aaa111",
        commit=False,
    )
    _git(
        hook_repo,
        "add",
        str(p_h_undec.relative_to(hook_repo)),
        ".aw/records/meta/hhh003.jsonl",
    )
    rc_h3, msgs_h3 = dep_hook.check(hook_repo)
    assert rc_h3 == 1
    assert any(S.RULE_IPD_DEP_UNDECLARED_PEER in m for m in msgs_h3), msgs_h3
    _git(hook_repo, "reset", "-q", "HEAD")

    # Staged ambiguous-peer -> exit 1.
    p_h_amb = _add_plan(
        hook_repo,
        id6="hhh004",
        order=5,
        setid="hset",
        item_deps="executed:ambp/aaa111",
        commit=False,
    )
    _git(
        hook_repo,
        "add",
        str(p_h_amb.relative_to(hook_repo)),
        ".aw/records/meta/hhh004.jsonl",
    )
    rc_h4, msgs_h4 = dep_hook.check(hook_repo)
    assert rc_h4 == 1
    assert any(S.RULE_IPD_DEP_AMBIGUOUS_PEER in m for m in msgs_h4), msgs_h4


# --------------------------------------------------------------------------------------
# V-04: aw ipd dependencies set and aw ipd dependencies remove
# --------------------------------------------------------------------------------------


def test_dependencies_set_and_dependencies_remove_federated(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify aw ipd dependencies set/remove with qualified edges, Set targets, D9 normalization,
    undeclared/ambiguous unconditional refusal, and unavailable --allow-dangling."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    _add_plan(alpha, id6="aaa111", order=1, setid="aset", status="executed")
    _add_spec(alpha, id6="sss111", status="approved")

    dup1 = _make_federated_repo(tmp_path / "set-dup-1", "dupp")
    _add_plan(dup1, id6="ddd111", order=1, setid="dset", status="executed")
    dup2 = _make_federated_repo(tmp_path / "set-dup-2", "dupp")
    _add_plan(dup2, id6="ddd111", order=1, setid="dset", status="executed")
    _register_peer(aw_home, dup1, "dupp")
    _register_peer(aw_home, dup2, "dupp")

    beta = _make_federated_repo(
        tmp_path / "beta", "beta", peers=["alpha", "ghost", "dupp"]
    )
    _add_plan(beta, id6="bbb001", order=1, setid="bset", status="executed")
    p_target = _add_plan(
        beta, id6="bbb002", order=2, setid="bset", status="draft", item_deps="none"
    )

    # 1. Valid qualified artifact & Set targets succeed and persist cleanly into meta/<id6>.jsonl.
    rc, out, err = _run_cli(
        [
            "ipd",
            "dependencies",
            "set",
            "--dir",
            str(beta),
            "bbb002",
            "executed:alpha/aaa111",
            "exists:spec:alpha/sss111",
            "executed:alpha/set/aset",
            "exists:set:set/bset",
        ],
        capsys,
    )
    assert rc == 0, f"{out}\n{err}"
    st = artifact_meta.read(
        "bbb002",
        project_context=project_context.resolve_project_context(target_repo=str(beta)),
    )
    stored_val = status_set.read_item_dependencies_value(st)
    assert stored_val == (
        "executed:alpha/aaa111, executed:alpha/set/aset, "
        "exists:set:set/bset, exists:spec:alpha/sss111"
    )

    # 2. Self-qualified normalization, deduplication, and canonical sort (D9).
    rc_sq, out_sq, err_sq = _run_cli(
        [
            "ipd",
            "dependencies",
            "set",
            "--dir",
            str(beta),
            "bbb002",
            "executed:beta/bbb001",
            "executed:bbb001",
            "executed:alpha/aaa111",
        ],
        capsys,
    )
    assert rc_sq == 0, f"{out_sq}\n{err_sq}"
    assert "normalized self-qualified edge" in (out_sq + err_sq)
    st_sq = artifact_meta.read(
        "bbb002",
        project_context=project_context.resolve_project_context(target_repo=str(beta)),
    )
    assert (
        status_set.read_item_dependencies_value(st_sq)
        == "executed:bbb001, executed:alpha/aaa111"
    )

    # 3. Undeclared peer refused unconditionally (even with --allow-dangling).
    for extra_flags in ([], ["--allow-dangling"]):
        rc_u, out_u, err_u = _run_cli(
            [
                "ipd",
                "dependencies",
                "set",
                "--dir",
                str(beta),
                *extra_flags,
                "bbb002",
                "executed:undeclared/aaa111",
            ],
            capsys,
        )
        assert rc_u == 2
        assert "Refusing before making changes." in (out_u + err_u)

    # 4. Ambiguous peer refused unconditionally (even with --allow-dangling), naming candidates + local.json.
    for extra_flags in ([], ["--allow-dangling"]):
        rc_a, out_a, err_a = _run_cli(
            [
                "ipd",
                "dependencies",
                "set",
                "--dir",
                str(beta),
                *extra_flags,
                "bbb002",
                "executed:dupp/ddd111",
            ],
            capsys,
        )
        assert rc_a == 2
        combined_a = out_a + err_a
        assert "Refusing before making changes." in combined_a
        assert "local.json" in combined_a

    # 5. Unavailable peer refused by default (exit 2), admitted under --allow-dangling with warning.
    rc_unav_ref, out_unav_ref, err_unav_ref = _run_cli(
        [
            "ipd",
            "dependencies",
            "set",
            "--dir",
            str(beta),
            "bbb002",
            "executed:ghost/zzz999",
        ],
        capsys,
    )
    assert rc_unav_ref == 2
    assert "Refusing before making changes." in (out_unav_ref + err_unav_ref)

    rc_unav_ok, out_unav_ok, err_unav_ok = _run_cli(
        [
            "ipd",
            "dependencies",
            "set",
            "--dir",
            str(beta),
            "--allow-dangling",
            "bbb002",
            "executed:bbb001",
            "executed:alpha/aaa111",
            "executed:ghost/zzz999",
        ],
        capsys,
    )
    assert rc_unav_ok == 0, f"{out_unav_ok}\n{err_unav_ok}"
    combined_unav_ok = out_unav_ok + err_unav_ok
    assert S.RULE_IPD_DEP_PEER_UNAVAILABLE in combined_unav_ok
    assert "executed:ghost/zzz999" in combined_unav_ok

    # 6. aw ipd dependencies remove: removes normalized local edge via self-qualified spelling
    #    AND removes qualified peer edges cleanly.
    rc_rm1, out_rm1, err_rm1 = _run_cli(
        [
            "ipd",
            "dependencies",
            "remove",
            "--dir",
            str(beta),
            "bbb002",
            "executed:beta/bbb001",
        ],
        capsys,
    )
    assert rc_rm1 == 0, f"{out_rm1}\n{err_rm1}"
    st_rm1 = artifact_meta.read(
        "bbb002",
        project_context=project_context.resolve_project_context(target_repo=str(beta)),
    )
    assert (
        status_set.read_item_dependencies_value(st_rm1)
        == "executed:alpha/aaa111, executed:ghost/zzz999"
    )

    rc_rm2, out_rm2, err_rm2 = _run_cli(
        [
            "ipd",
            "dependencies",
            "remove",
            "--dir",
            str(beta),
            "bbb002",
            "executed:alpha/aaa111",
            "executed:ghost/zzz999",
        ],
        capsys,
    )
    assert rc_rm2 == 0, f"{out_rm2}\n{err_rm2}"
    st_rm2 = artifact_meta.read(
        "bbb002",
        project_context=project_context.resolve_project_context(target_repo=str(beta)),
    )
    assert status_set.read_item_dependencies_value(st_rm2) == "none"
    assert p_target.is_file()
