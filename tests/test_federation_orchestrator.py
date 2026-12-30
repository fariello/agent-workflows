"""Behavioral tests for qualified orchestrator child rows across lint, IPD-S408,
coverage, aw ipd board, and aw ipd execute-set (Set awfed Order 04, IPD 92zed-meq66).

Covers backlog 41gun-meg27 requirements R5.1, R5.2, R4.6, decisions D1, D2, D3, D5, D6,
and acceptance step 4 through real git repositories, real metadata logs, and real CLI/API
invocations.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Optional, Sequence

import pytest

from agent_workflows import artifact_meta
from agent_workflows import cli
from agent_workflows import coverage_record
from agent_workflows import install_wizard
from agent_workflows import ipd_lint as lint
from agent_workflows import ipd_set_executor as set_exec
from agent_workflows import ipd_set_plan as set_plan
from agent_workflows import orchestrator_readiness as readiness
from agent_workflows import project_registry
from agent_workflows import runner_shared as rs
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


def _git_snapshot(repo: Path) -> tuple[str, str]:
    """Return (HEAD sha, git status --porcelain) for verifying zero peer mutation (R4.6)."""
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    status = _git(repo, "status", "--porcelain").stdout
    return head, status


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
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "README.md").write_text(
        "# Plans\n", encoding="utf-8"
    )
    (repo / ".aw" / ".gitignore").write_text(
        "/state/\n/config/local.json\n", encoding="utf-8"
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


def _child_plan_body(title: str = "Sample child plan") -> str:
    return (
        f"## Goal\n\n{title}.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: Core work\n\n"
        "- [ ] E-01 Perform sample action.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: Action completed.\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Standard repository layout.\n\n"
        "## Findings\n\n"
        "| ID | Severity | Remediation Risk | Persona | Finding |\n"
        "|---|---|---|---|---|\n"
        "| F-01 | Low | Low | Correctness | Sample finding. |\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. Update `sample.py`.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "- `python3 -m pytest`\n\n"
        "## Spec / documentation sync\n\n"
        "- None.\n\n"
        "## Open questions\n\n"
        "No open questions.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: Paste pytest output.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _create_plan(
    repo: Path,
    *,
    id6: str,
    set_id: str,
    order: int,
    status: str = "approved",
    disposition: str = "pending",
    plan_role: str = "child",
    slug: str = "sample",
    title: str = "Sample plan",
    body: Optional[str] = None,
    commit: bool = True,
) -> Path:
    rb = RecordBuilder(repo)
    plan_path = rb.plan(
        id6=id6,
        set=set_id,
        order=order,
        status=status,
        disposition=disposition,
        plan_role=plan_role,
        slug=slug,
        title=title,
        work_kind="feature",
        priority="medium",
        body=body if body is not None else _child_plan_body(title),
    )
    assert isinstance(plan_path, Path)
    if commit:
        rel_plan = plan_path.relative_to(repo).as_posix()
        rel_meta = f".aw/records/meta/{id6}.jsonl"
        add_paths = [rel_plan]
        if (repo / rel_meta).is_file():
            add_paths.append(rel_meta)
        _git(repo, "add", *add_paths)
        _git(repo, "commit", "-q", "-m", f"add plan {id6}")
    return plan_path


def _orchestrator_body(
    child_table_rows: Sequence[tuple[str, str, str, str, str]],
    checklist_rows: Sequence[str],
    *,
    goal: str = "Coordinate federated children.",
) -> str:
    table_lines = [
        "## Child IPDs, sequence, and dependencies",
        "",
        "| Order | Id | File | What it does | Depends on |",
        "|---|---|---|---|---|",
    ]
    for ord_tok, cid, fname, desc, deps in child_table_rows:
        table_lines.append(f"| {ord_tok} | {cid} | {fname} | {desc} | {deps} |")

    v_lines = []
    for idx in range(1, len(checklist_rows) + 1):
        v_lines.append(
            f"- [ ] V-{idx:02d} validates E-{idx:02d}\n"
            f"  - Required evidence: Paste `aw show` output.\n"
            f"  - Observed evidence:\n"
            f"  - Result: pending"
        )

    return "\n".join(
        [
            "## Goal",
            "",
            goal,
            "",
            "## Detailed Implementation Checklist (TODO)",
            "",
            *checklist_rows,
            "",
            *table_lines,
            "",
            "## Completion criteria (the whole Set is done only when)",
            "",
            "- All declared children are executed.",
            "",
            "## Cross-IPD validation",
            "",
            "- Validated across peers.",
            "",
            "## Deferred / out of scope (with reason)",
            "",
            "- None.",
            "",
            "## Scope check",
            "",
            "- Over-scope: none.",
            "- Under-scope: none.",
            "",
            "## Required tests / validation",
            "",
            "- `python3 -m pytest`",
            "",
            "## Open questions",
            "",
            "No open questions.",
            "",
            "## Validation and cross-check (verify before reporting the Set complete)",
            "",
            "\n\n".join(v_lines),
            "",
            "## Approval and execution gate",
            "",
            "- Size assessment: standard",
            "- Cohesion rationale: not required",
        ]
    )


def _stamp_passing_coverage(repo: Path, orch_path: Path, id6: str) -> None:
    """Record a valid passing coverage check in the orchestrator's metadata log."""
    coverage_record.write(orch_path, "pass", model="fixture", tool="test")


def _run_ipd_lint(
    args_list: Sequence[str],
) -> tuple[int, str]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cli.main(["ipd", "lint", *args_list])
    return rc, buf.getvalue()


def _run_ipd_board(
    repo: Path,
    extra_args: Sequence[str] = (),
) -> tuple[int, str]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cli.main(["ipd", "board", "--dir", str(repo), *extra_args])
    return rc, buf.getvalue()


def _run_execute_set(
    repo: Path,
    set_id: str,
    extra_args: Sequence[str] = (),
) -> tuple[int, str]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = cli.main(
            [
                "ipd",
                "execute-set",
                set_id,
                "--plan-only",
                "--dir",
                str(repo),
                *extra_args,
            ]
        )
    return rc, buf.getvalue()


# --------------------------------------------------------------------------------------
# E-01 / V-01: Qualified orchestrator row grammar, child table parsing, and probe prompt
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_row_grammar_accepts_qualified_and_unqualified_rows(tmp_path: Path) -> None:
    """Qualified CONFIRM <name>/<id6> rows and `<name>/<id6>` table cells pass IPD-S407."""
    # Verify 6-token grammar invariants remain intact.
    assert len(lint.ORCH_ROW_GRAMMAR) == 6
    assert lint.ORCH_ROW_GRAMMAR[2].rendered == " CONFIRM "
    assert lint.ORCH_ROW_GRAMMAR[3].rendered == "<child-id6>"

    q_row_legacy = lint.render_orchestrator_row(
        ident="E-01", child_id6="acelm-website/99mu2h", status="executed"
    )
    q_row_id10 = lint.render_orchestrator_row(
        ident="E-02", child_id6="alpha/12bab-def34", status="approved"
    )
    local_row = lint.render_orchestrator_row(
        ident="E-03", child_id6="loc001", status="executed"
    )
    body = _orchestrator_body(
        [
            (
                "01",
                "`acelm-website/99mu2h`",
                "remote-web.ipd.md",
                "Website task",
                "none",
            ),
            ("02", "alpha/12bab-def34", "remote-alpha.ipd.md", "Alpha task", "01"),
            ("03", "`loc001`", "local-child.ipd.md", "Local task", "02"),
        ],
        [
            f"{q_row_legacy}\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending",
            f"{q_row_id10}\n  - Depends on: E-01\n  - Expected outcome: done\n  - Execution state: pending",
            f"{local_row}\n  - Depends on: E-02\n  - Expected outcome: done\n  - Execution state: pending",
        ],
    )
    plan_path = RecordBuilder(tmp_path).plan(
        id6="orc001",
        title="Federated orchestrator",
        plan_role="orchestrator",
        order=0,
        set="fedset",
        body=body,
    )
    assert isinstance(plan_path, Path)
    text = plan_path.read_text(encoding="utf-8")
    st = artifact_meta.read(
        "orc001", project_context=artifact_meta.legacy_context(tmp_path)
    )
    res = lint.orchestrator_row_conformance(
        text, doc=lint.parse(text, state=st, path=plan_path)
    )
    assert res.applies is True
    assert res.conforming is True, f"Unexpected findings: {res.findings}"
    assert [(r.ident, r.child_id6, r.status, r.depends_on) for r in res.rows] == [
        ("E-01", "acelm-website/99mu2h", "executed", "none"),
        ("E-02", "alpha/12bab-def34", "approved", "E-01"),
        ("E-03", "loc001", "executed", "E-02"),
    ]

    # lint_text emits zero IPD-S407 diagnostics at blocking checkpoints.
    lres = lint.lint_text(
        text,
        checkpoint="review-finalize",
        directory="pending",
        state=st,
        path=plan_path,
    )
    assert [d for d in lres.diagnostics if d.code == lint.C_ORCH_ROW] == []


@pytest.mark.core
@pytest.mark.parametrize(
    "bad_row",
    [
        "- [ ] E-01 CONFIRM alpha/99mu2h REACHED executed trailing prose",
        "  - [ ] E-01 CONFIRM alpha/99mu2h REACHED executed",
        "- [ ] E-01 CONFIRM Alpha/99mu2h REACHED executed",
        "- [ ] E-01 CONFIRM 1alpha/99mu2h REACHED executed",
        "- [ ] E-01 CONFIRM alpha--b/99mu2h REACHED executed",
        "- [ ] E-01 CONFIRM alpha-/99mu2h REACHED executed",
        "- [ ] E-01 CONFIRM /99mu2h REACHED executed",
        "- [ ] E-01 CONFIRM a/b/99mu2h REACHED executed",
    ],
)
def test_row_grammar_rejects_trailing_prose_and_malformed_qualifiers(
    tmp_path: Path, bad_row: str
) -> None:
    """Trailing prose, leading indentation, and malformed qualifiers fail IPD-S407."""
    assert lint._ORCH_ROW_RE.match(bad_row) is None
    body = _orchestrator_body(
        [("01", "`alpha/99mu2h`", "remote.ipd.md", "Remote task", "none")],
        [
            f"{bad_row.lstrip()}\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending"
        ],
    )
    plan_path = RecordBuilder(tmp_path).plan(
        id6="orc002",
        title="Malformed orchestrator",
        plan_role="orchestrator",
        order=0,
        set="badset",
        body=body,
    )
    assert isinstance(plan_path, Path)
    text = plan_path.read_text(encoding="utf-8")
    st = artifact_meta.read(
        "orc002", project_context=artifact_meta.legacy_context(tmp_path)
    )
    if not bad_row.startswith("  "):
        res = lint.orchestrator_row_conformance(
            text, doc=lint.parse(text, state=st, path=plan_path)
        )
        assert res.conforming is False
        assert len(res.findings) == 1
        assert res.findings[0].reason == lint.ORCH_ROW_NOT_TYPED


@pytest.mark.core
def test_child_table_parsing_and_unauthored_failsafe(tmp_path: Path) -> None:
    """DeclaredChildRow carries project; prose words never forge IDs; find_unauthored_child_rows fails safe by default."""
    orch_text = _orchestrator_body(
        [
            ("01", "`alpha/99mu2h`", "remote.ipd.md", "Remote child", "none"),
            ("02", "`loc002`", "local.ipd.md", "Local child", "01"),
            (
                "03",
                "UNAUTHORED, must be written before this Set runs",
                "tbd.ipd.md",
                "Prose cell",
                "02",
            ),
            ("04", "pending/blocked", "bad.ipd.md", "Malformed slash prose", "03"),
            ("05", "`Alpha/99mu2h`", "bad2.ipd.md", "Uppercase qualifier", "04"),
        ],
        [
            "- [ ] E-01 CONFIRM alpha/99mu2h REACHED executed\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending"
        ],
    )
    rows, parsed = rs.parse_declared_child_rows(orch_text)
    assert parsed is True
    assert rows == (
        rs.DeclaredChildRow(order_token="01", id6="99mu2h", project="alpha"),
        rs.DeclaredChildRow(order_token="02", id6="loc002", project=None),
        rs.DeclaredChildRow(order_token="03", id6=None, project=None),
        rs.DeclaredChildRow(order_token="04", id6=None, project=None),
        rs.DeclaredChildRow(order_token="05", id6=None, project=None),
    )

    # Narrow cell extraction rejects prose and malformed qualifiers in _child_id6_index too.
    id_index, id_err = lint._child_id6_index(orch_text)
    assert id_err == ""
    assert id_index == frozenset({"alpha/99mu2h", "loc002"})

    # Even if local membership has a colliding ID `99mu2h` at order 1, find_unauthored_child_rows
    # refuses qualified row `01` by default (ignore_qualified=False) so evaluate_set_retirement fails safe.
    orch_only_valid = _orchestrator_body(
        [
            ("01", "`alpha/99mu2h`", "remote.ipd.md", "Remote child", "none"),
            ("02", "`loc002`", "local.ipd.md", "Local child", "01"),
        ],
        [
            "- [ ] E-01 CONFIRM alpha/99mu2h REACHED executed\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending",
            "- [ ] E-02 CONFIRM loc002 REACHED executed\n  - Depends on: E-01\n  - Expected outcome: done\n  - Execution state: pending",
        ],
    )
    membership = rs.SetMembership(
        setid="fedset",
        orchestrator=rs.SetMember(
            "orc001", 0, "orchestrator", "approved", tmp_path / "orc.md"
        ),
        children=(
            rs.SetMember("99mu2h", 1, "child", "executed", tmp_path / "collide.md"),
            rs.SetMember("loc002", 2, "child", "executed", tmp_path / "loc002.md"),
        ),
    )
    unauthored_default, parsed_def = rs.find_unauthored_child_rows(
        orch_only_valid, membership
    )
    assert parsed_def is True
    assert unauthored_default == ("01",)

    unauthored_ignored, parsed_ign = rs.find_unauthored_child_rows(
        orch_only_valid, membership, ignore_qualified=True
    )
    assert parsed_ign is True
    assert unauthored_ignored == ()


@pytest.mark.core
def test_probe_prompt_recognizes_qualified_child_assignments() -> None:
    """PROBE_PROMPT_TEMPLATE explicitly states that qualified `<name>/<id6>` assignments are covered (D3)."""
    rendered = rs.render_probe_prompt(
        "### Child IPDs table\n| 01 | `alpha/99mu2h` | remote | none |\n"
    )
    assert "<name>/<id6>" in rendered
    assert "alpha/<id6>" in rendered
    assert "COVERED" in rendered
    assert "Order number" in rendered


# --------------------------------------------------------------------------------------
# E-02 / V-02: IPD-S408 readiness, coverage, and lint info advisories
# --------------------------------------------------------------------------------------


def test_s408_and_coverage_qualified_peer_present_and_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Acceptance step 4: conforming when alpha is present; visible info advisory (exit 0) when alpha is absent."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])

    _create_plan(
        alpha,
        id6="99mu2h",
        set_id="aset",
        order=1,
        status="approved",
        disposition="pending",
        title="Alpha remote deliverable",
    )
    # Dirty alpha working tree with an uncommitted draft edit to prove D6/R4.6 reads integration ref only.
    alpha_plan = next(
        (alpha / ".aw" / "records" / "plans" / "pending").glob("*99mu2h*")
    )
    alpha_head_before, _ = _git_snapshot(alpha)
    orig_alpha_text = alpha_plan.read_text(encoding="utf-8")
    alpha_plan.write_text(
        orig_alpha_text.replace("status: approved", "status: draft"), encoding="utf-8"
    )

    orch_body = _orchestrator_body(
        [("01", "`alpha/99mu2h`", "alpha-plan.ipd.md", "Alpha work", "none")],
        [
            "- [ ] E-01 CONFIRM alpha/99mu2h REACHED executed\n"
            "  - Depends on: none\n"
            "  - Expected outcome: Alpha plan executed.\n"
            "  - Execution state: pending"
        ],
    )
    orch_path = _create_plan(
        beta,
        id6="orc101",
        set_id="bset",
        order=0,
        status="to-review",
        plan_role="orchestrator",
        slug="fed-orch",
        title="Beta federated orchestrator",
        body=orch_body,
    )
    _stamp_passing_coverage(beta, orch_path, "orc101")

    # 1. Alpha present and approved at integration ref -> ready=True, zero notes, lint exit 0.
    rr_present = readiness.review_readiness(beta, orch_path, ask=False)
    assert rr_present.applies is True
    assert rr_present.ready is True, f"Unexpected findings: {rr_present.findings}"
    assert rr_present.findings == ()
    assert rr_present.notes == ()

    rc_lint, out_lint = _run_ipd_lint([str(orch_path), "--phase", "review-finalize"])
    assert rc_lint == 0, out_lint
    assert "conforming" in out_lint.lower()
    assert "child-unauthored" not in out_lint

    # Restore clean working tree in alpha and confirm HEAD/status untouched by read-only inspection.
    alpha_plan.write_text(orig_alpha_text, encoding="utf-8")
    assert _git_snapshot(alpha) == (alpha_head_before, "")

    # 2. Move alpha away -> declared peer is unavailable -> info note only (NEVER child-unauthored), exit 0.
    moved_alpha = tmp_path / "alpha-moved-away"
    alpha.rename(moved_alpha)

    rr_unavail = readiness.review_readiness(beta, orch_path, ask=False)
    assert rr_unavail.applies is True
    assert (
        rr_unavail.ready is True
    ), f"Unavailable peer must not fail readiness: {rr_unavail.findings}"
    assert rr_unavail.findings == ()
    assert len(rr_unavail.notes) == 1
    assert "peer-unavailable: alpha/99mu2h" in rr_unavail.notes[0]

    human_ready = readiness.render_human(rr_unavail)
    assert "ready for review" in human_ready
    assert "Note:" in human_ready
    assert "peer-unavailable: alpha/99mu2h" in human_ready

    # Default human `aw ipd lint` prints the always-visible IPD-S408 advisory while exiting 0.
    rc_unavail, out_unavail = _run_ipd_lint(
        [str(orch_path), "--phase", "review-finalize", "--no-color"]
    )
    assert rc_unavail == 0, out_unavail
    assert "IPD-S408" in out_unavail
    assert "peer-unavailable: alpha/99mu2h" in out_unavail
    assert "child-unauthored" not in out_unavail

    # `--agent --verbose` JSON emits the advisory with severity=info and full detail, exit=0.
    rc_agent, out_agent = _run_ipd_lint(
        [str(orch_path), "--phase", "review-finalize", "--agent", "--verbose"]
    )
    assert rc_agent == 0, out_agent
    agent_rec = json.loads(out_agent.strip().splitlines()[-1])
    assert agent_rec["exit"] == 0
    assert agent_rec["findings_by_severity"]["info"] >= 1
    s408_info = [
        d
        for d in agent_rec.get("diagnostics", [])
        if d.get("rule") == "IPD-S408" and d.get("severity") == "info"
    ]
    assert any(
        "peer-unavailable: alpha/99mu2h" in d.get("detail", "") for d in s408_info
    )

    # `run_coverage` includes `notes` in JSON/agent `orch_data` and renders Note in human mode.
    cov_buf = io.StringIO()
    cov_args = argparse.Namespace(
        targets=[str(orch_path)],
        dir=str(beta),
        host="oc",
        model=None,
        no_commit=True,
        agent=True,
        json=False,
        fields=None,
        no_color=True,
    )
    with redirect_stdout(cov_buf):
        cov_rc = readiness.run_coverage(cov_args)
    assert cov_rc == 0, cov_buf.getvalue()
    cov_rec = json.loads(cov_buf.getvalue().strip().splitlines()[-1])
    orch_entries = cov_rec["data"]["orchestrators"]
    assert len(orch_entries) == 1
    assert any("peer-unavailable: alpha/99mu2h" in n for n in orch_entries[0]["notes"])
    assert any("peer-unavailable: alpha/99mu2h" in n for n in cov_rec["data"]["notes"])

    cov_human_buf = io.StringIO()
    cov_args.agent = False
    with redirect_stdout(cov_human_buf):
        cov_human_rc = readiness.run_coverage(cov_args)
    assert cov_human_rc == 0
    assert "peer-unavailable: alpha/99mu2h" in cov_human_buf.getvalue()


def test_s408_refuses_undeclared_ambiguous_missing_retired_and_draft_peer_children(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """IPD-S408 fails on undeclared-peer, ambiguous-peer, missing, retired, and draft peer children."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    # 1. Undeclared peer (D1): alpha exists as sibling, NOT in beta's federation.peers -> undeclared-peer.
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=[])
    _create_plan(alpha, id6="99mu2h", set_id="aset", order=1, status="approved")
    _create_plan(alpha, id6="drf001", set_id="aset", order=2, status="draft")
    _create_plan(
        alpha,
        id6="sup001",
        set_id="aset",
        order=3,
        status="superseded",
        disposition="superseded",
    )
    _create_plan(
        alpha,
        id6="nex001",
        set_id="aset",
        order=4,
        status="not-executed",
        disposition="not-executed",
    )
    alpha_snap = _git_snapshot(alpha)

    def _make_orch(orch_id: str, cid: str) -> Path:
        body = _orchestrator_body(
            [("01", f"`{cid}`", "remote.ipd.md", "Remote work", "none")],
            [
                f"- [ ] E-01 CONFIRM {cid} REACHED executed\n"
                "  - Depends on: none\n"
                "  - Expected outcome: done\n"
                "  - Execution state: pending"
            ],
        )
        p = _create_plan(
            beta,
            id6=orch_id,
            set_id=f"s{orch_id}",
            order=0,
            status="to-review",
            plan_role="orchestrator",
            slug=f"orch-{orch_id}",
            body=body,
        )
        _stamp_passing_coverage(beta, p, orch_id)
        return p

    orch_undec = _make_orch("orc201", "alpha/99mu2h")
    rr_undec = readiness.review_readiness(beta, orch_undec, ask=False)
    assert rr_undec.ready is False
    assert [f.code for f in rr_undec.findings] == [readiness.CODE_PEER_UNDECLARED]
    rc_undec, out_undec = _run_ipd_lint(
        [str(orch_undec), "--phase", "review-finalize", "--no-color"]
    )
    assert rc_undec == 1
    assert "undeclared-peer" in out_undec

    # Now declare `alpha` in beta's tracked federation.peers.
    _write_project_json(beta, federation_block={"name": "beta", "peers": ["alpha"]})
    _git(beta, "add", ".aw/config/project.json")
    _git(beta, "commit", "-q", "-m", "declare alpha peer")

    # 2. Missing peer child -> child-unauthored.
    orch_missing = _make_orch("orc202", "alpha/zzz999")
    rr_missing = readiness.review_readiness(beta, orch_missing, ask=False)
    assert rr_missing.ready is False
    assert [f.code for f in rr_missing.findings] == [readiness.CODE_CHILD_UNAUTHORED]

    # 3. Draft peer child -> child-status-not-ready.
    orch_draft = _make_orch("orc203", "alpha/drf001")
    rr_draft = readiness.review_readiness(beta, orch_draft, ask=False)
    assert rr_draft.ready is False
    assert [f.code for f in rr_draft.findings] == [readiness.CODE_CHILD_STATUS]

    # 4. Retired peer children (`superseded` and `not-executed`) -> child-terminal-status.
    for oid, target in (("orc204", "alpha/sup001"), ("orc205", "alpha/nex001")):
        orch_ret = _make_orch(oid, target)
        rr_ret = readiness.review_readiness(beta, orch_ret, ask=False)
        assert rr_ret.ready is False
        assert [f.code for f in rr_ret.findings] == [readiness.CODE_CHILD_TERMINAL]

    # 5. Ambiguous peer (D5): two distinct registered `alpha` repos -> ambiguous-peer naming candidates & pin remedy.
    alpha_dup = _make_federated_repo(tmp_path / "other-dir" / "alpha-copy", "alpha")
    project_registry.register_or_update_project(
        str(alpha),
        str(aw_home),
        project_id="alpha-one",
        delivery_mode="tracked",
        records_backend="repository",
        enabled_hosts=["opencode"],
        federation_name="alpha",
    )
    project_registry.register_or_update_project(
        str(alpha_dup),
        str(aw_home),
        project_id="alpha-two",
        delivery_mode="tracked",
        records_backend="repository",
        enabled_hosts=["opencode"],
        federation_name="alpha",
    )
    rr_ambig = readiness.review_readiness(beta, orch_undec, ask=False)
    assert rr_ambig.ready is False
    assert [f.code for f in rr_ambig.findings] == [readiness.CODE_PEER_AMBIGUOUS]
    ambig_finding = rr_ambig.findings[0]
    assert alpha.resolve().as_posix() in ambig_finding.detail
    assert alpha_dup.resolve().as_posix() in ambig_finding.detail
    assert "federation.paths.alpha" in ambig_finding.remedy

    # Zero mutation of alpha across all checks (R4.6).
    assert _git_snapshot(alpha) == alpha_snap


# --------------------------------------------------------------------------------------
# E-03 / V-03: aw ipd board peer child visibility and redaction
# --------------------------------------------------------------------------------------


def test_ipd_board_displays_qualified_peer_children_and_omits_peer_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """aw ipd board displays peer children in human/--json/--agent, omits raw peer_root, keeps single-project identical."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    # 1. Single-project repo baseline: no qualified rows -> zero peer_children key and clean output.
    solo = _make_federated_repo(tmp_path / "solo", None)
    _create_plan(solo, id6="sol001", set_id="solset", order=1, status="approved")
    solo_orch_body = _orchestrator_body(
        [("01", "`sol001`", "solo-child.ipd.md", "Solo child", "none")],
        [
            "- [ ] E-01 CONFIRM sol001 REACHED executed\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done\n"
            "  - Execution state: pending"
        ],
    )
    _create_plan(
        solo,
        id6="sol000",
        set_id="solset",
        order=0,
        status="approved",
        plan_role="orchestrator",
        slug="solo-orch",
        body=solo_orch_body,
    )
    rc_solo_h, out_solo_h = _run_ipd_board(solo, ["--no-color"])
    assert rc_solo_h == 0
    assert "[peer:" not in out_solo_h
    rc_solo_j, out_solo_j = _run_ipd_board(solo, ["--json"])
    assert rc_solo_j == 0
    solo_payload = json.loads(out_solo_j)
    for row in solo_payload["data"]["plans"]:
        assert "peer_children" not in row

    # 2. Federated repo with resolved peer child + undeclared peer child.
    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_plan(
        alpha,
        id6="99mu2h",
        set_id="aset",
        order=1,
        status="executed",
        disposition="executed",
        title="Alpha shipped plan",
    )
    alpha_snap = _git_snapshot(alpha)
    alpha_abs_str = str(alpha.resolve())

    fed_orch_body = _orchestrator_body(
        [
            ("01", "`alpha/99mu2h`", "alpha-plan.ipd.md", "Alpha plan", "none"),
            ("02", "`gamma/88ab12`", "gamma-plan.ipd.md", "Undeclared peer", "01"),
        ],
        [
            "- [ ] E-01 CONFIRM alpha/99mu2h REACHED executed\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done\n"
            "  - Execution state: pending",
            "- [ ] E-02 CONFIRM gamma/88ab12 REACHED executed\n"
            "  - Depends on: E-01\n"
            "  - Expected outcome: done\n"
            "  - Execution state: pending",
        ],
    )
    _create_plan(
        beta,
        id6="borc01",
        set_id="bset",
        order=0,
        status="approved",
        plan_role="orchestrator",
        slug="fed-board-orch",
        body=fed_orch_body,
    )

    rc_h, out_h = _run_ipd_board(beta, ["--no-color"])
    assert rc_h == 0, out_h
    assert "[peer:alpha] alpha/99mu2h" in out_h
    assert "peer=resolved" in out_h
    assert "status=executed" in out_h
    assert "source=sibling-dir" in out_h
    assert "[peer:gamma] gamma/88ab12" in out_h
    assert "peer=undeclared-peer" in out_h
    assert alpha_abs_str not in out_h

    rc_j, out_j = _run_ipd_board(beta, ["--json"])
    assert rc_j == 0, out_j
    assert alpha_abs_str not in out_j
    rec_j = json.loads(out_j)
    orch_rows = [p for p in rec_j["data"]["plans"] if "borc01" in p["path"]]
    assert len(orch_rows) == 1
    peer_kids = orch_rows[0]["peer_children"]
    assert len(peer_kids) == 2
    assert peer_kids[0]["project"] == "alpha"
    assert peer_kids[0]["id6"] == "99mu2h"
    assert peer_kids[0]["peer_status"] == "resolved"
    assert peer_kids[0]["target_status"] == "executed"
    assert peer_kids[0]["root_source"] == "sibling-dir"
    assert "peer_root" not in peer_kids[0]
    assert peer_kids[1]["project"] == "gamma"
    assert peer_kids[1]["peer_status"] == "undeclared-peer"

    rc_a, out_a = _run_ipd_board(beta, ["--agent"])
    assert rc_a == 0, out_a
    assert alpha_abs_str not in out_a
    rec_a = json.loads(out_a.strip())
    assert rec_a["exit"] == 0
    assert "peer_child:alpha/99mu2h:resolved:executed" in rec_a.get("evidence", [])
    assert "peer_child:gamma/88ab12:undeclared-peer" in rec_a.get("evidence", [])

    # 3. Ambiguous peer also omits raw candidate paths in board output.
    alpha_dup = _make_federated_repo(tmp_path / "dup-root" / "alpha-dup", "alpha")
    reg_path = project_registry.get_registry_path(str(aw_home))
    project_registry.register_or_update_project(
        str(alpha),
        str(aw_home),
        project_id="alpha-a",
        delivery_mode="tracked",
        records_backend="repository",
        enabled_hosts=["opencode"],
        federation_name="alpha",
    )
    project_registry.register_or_update_project(
        str(alpha_dup),
        str(aw_home),
        project_id="alpha-b",
        delivery_mode="tracked",
        records_backend="repository",
        enabled_hosts=["opencode"],
        federation_name="alpha",
    )
    rc_amb, out_amb = _run_ipd_board(beta, ["--no-color"])
    assert rc_amb == 0
    assert "peer=ambiguous-peer" in out_amb
    assert alpha_abs_str not in out_amb
    assert str(alpha_dup.resolve()) not in out_amb

    # 4. Unavailable peer (remove registry + move alpha away) displays peer=unavailable.
    Path(reg_path).unlink()
    alpha.rename(tmp_path / "alpha-gone")
    rc_un, out_un = _run_ipd_board(beta, ["--no-color"])
    assert rc_un == 0
    assert "[peer:alpha] alpha/99mu2h" in out_un
    assert "peer=unavailable" in out_un
    assert alpha_abs_str not in out_un

    rc_un_json, out_un_json = _run_ipd_board(beta, ["--json"])
    assert rc_un_json == 0
    rec_un = json.loads(out_un_json)
    orch_un = [p for p in rec_un["data"]["plans"] if "borc01" in p["path"]][0]
    assert orch_un["peer_children"][0]["peer_status"] == "unavailable"
    assert alpha_abs_str not in out_un_json

    rc_un_agent, out_un_agent = _run_ipd_board(beta, ["--agent"])
    assert rc_un_agent == 0
    rec_un_a = json.loads(out_un_agent.strip())
    assert "peer_child:alpha/99mu2h:unavailable" in rec_un_a.get("evidence", [])
    assert alpha_abs_str not in out_un_agent

    # Zero mutation of alpha before move (verified on moved path).
    assert _git_snapshot(tmp_path / "alpha-gone") == alpha_snap


# --------------------------------------------------------------------------------------
# E-04 / V-04: aw ipd execute-set peer child external gates, D2 collision safety, executor
# --------------------------------------------------------------------------------------


def test_execute_set_peer_gates_d2_collision_and_zero_peer_lanes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """aw ipd execute-set models peer children as read-only gates, avoids D2 collisions, and never schedules peer lanes."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])

    # D2 intentional ID collision: both alpha and beta have a plan with id6 `aaa111`!
    alpha_plan = _create_plan(
        alpha,
        id6="aaa111",
        set_id="aset",
        order=1,
        status="approved",
        disposition="pending",
        slug="alpha-collide",
        title="Alpha pending plan with colliding ID",
    )
    alpha_snap_pending = _git_snapshot(alpha)

    # Local children in beta:
    # - Order 01 (`aaa111`): local child sharing id6 with alpha/aaa111 (independent, approved)
    # - Order 02 (`alpha/aaa111`): qualified peer child in alpha (initially pending -> unsatisfied)
    # - Order 03 (`bbb222`): depends on peer child via qualified edge `executed:alpha/aaa111`
    # - Order 04 (`ccc333`): depends on Order 03 (`03`) -> transitively blocked by peer gate
    # - Order 05 (`ddd444`): depends on Order 02 (`02`) by peer row Order number -> peer-gated
    # - Order 06 (`eee555`): depends on `executed:alpha/zzz999` (out-of-table peer ID, even if
    #   unrelated local ID existed) and `none` local -> remains runnable!
    for oid, ord_n, slug in (
        ("aaa111", 1, "local-one"),
        ("bbb222", 3, "local-three"),
        ("ccc333", 4, "local-four"),
        ("ddd444", 5, "local-five"),
        ("eee555", 6, "local-six"),
    ):
        _create_plan(
            beta,
            id6=oid,
            set_id="fset",
            order=ord_n,
            status="approved",
            slug=slug,
            title=f"Local child {ord_n}",
        )

    orch_body = _orchestrator_body(
        [
            ("01", "`aaa111`", "local-one.ipd.md", "Local independent child", "none"),
            (
                "02",
                "`alpha/aaa111`",
                "alpha-collide.ipd.md",
                "Peer child in alpha",
                "none",
            ),
            (
                "03",
                "`bbb222`",
                "local-three.ipd.md",
                "Depends on peer by qualified edge",
                "`executed:alpha/aaa111`",
            ),
            ("04", "`ccc333`", "local-four.ipd.md", "Descendant of Order 03", "03"),
            (
                "05",
                "`ddd444`",
                "local-five.ipd.md",
                "Depends on peer by Order number",
                "02",
            ),
            (
                "06",
                "`eee555`",
                "local-six.ipd.md",
                "Depends on unrelated external peer edge",
                "`executed:alpha/zzz999`",
            ),
        ],
        [
            "- [ ] E-01 CONFIRM aaa111 REACHED executed\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending",
            "- [ ] E-02 CONFIRM alpha/aaa111 REACHED executed\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending",
            "- [ ] E-03 CONFIRM bbb222 REACHED executed\n  - Depends on: E-02\n  - Expected outcome: done\n  - Execution state: pending",
            "- [ ] E-04 CONFIRM ccc333 REACHED executed\n  - Depends on: E-03\n  - Expected outcome: done\n  - Execution state: pending",
            "- [ ] E-05 CONFIRM ddd444 REACHED executed\n  - Depends on: E-02\n  - Expected outcome: done\n  - Execution state: pending",
            "- [ ] E-06 CONFIRM eee555 REACHED executed\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending",
        ],
    )
    _create_plan(
        beta,
        id6="forc00",
        set_id="fset",
        order=0,
        status="approved",
        plan_role="orchestrator",
        slug="fed-set-orch",
        body=orch_body,
    )

    plans_dir = beta / ".aw" / "records" / "plans"
    inv = set_plan.resolve_set(plans_dir, "fset")

    # Orchestrator table is preserved (no legacy-inference fallback!).
    assert inv.cross_edges_source == "orchestrator-table"
    assert inv.cross_edges_fallback_reason is None
    # D2 check: bbb222 did NOT get misrouted to local child aaa111!
    assert inv.cross_edges["bbb222"] == ()
    assert inv.cross_edges["ccc333"] == ("bbb222",)
    assert inv.cross_edges["ddd444"] == ()
    assert inv.cross_edges["eee555"] == ()

    # Peer child is in peer_children ONLY, NEVER in inventory.children.
    assert len(inv.peer_children) == 1
    pg = inv.peer_children[0]
    assert pg.project == "alpha"
    assert pg.id6 == "aaa111"
    assert pg.peer_status == "resolved"
    assert pg.target_status == "approved"
    assert pg.satisfied is False
    assert all("/" not in c.plan_id for c in inv.children)
    assert [c.plan_id for c in inv.children] == [
        "aaa111",
        "bbb222",
        "ccc333",
        "ddd444",
        "eee555",
    ]

    # Peer gate blocks bbb222, ddd444 (direct) and ccc333 (transitive); aaa111 and eee555 stay runnable!
    assert inv.deferred_gates == ("bbb222", "ddd444")
    assert inv.blocked_children == ("bbb222", "ccc333", "ddd444")
    assert "alpha/aaa111" in inv.gate_reasons["bbb222"]
    assert "alpha/aaa111" in inv.gate_reasons["ddd444"]

    manifest = set_plan.compile_manifest(inv, plans_dir, base_head="deadbeef")
    # Zero peer lanes in manifest.nodes or ipd_set_executor.build_lanes!
    assert all("/" not in n.child_id for n in manifest.nodes)
    lanes = set_exec.build_lanes(manifest)
    assert all("/" not in ln.node_id for ln in lanes)

    ready = set_exec.ready_lanes(lanes, [])
    assert {ln.node_id for ln in ready} == {"aaa111:E-01", "eee555:E-01"}

    disps = {d.node_id: d for d in set_exec.disposition_pass(lanes, [])}
    assert disps["bbb222:E-01"].status == "blocked"
    assert "alpha/aaa111" in disps["bbb222:E-01"].reason
    assert disps["ccc333:E-01"].status == "blocked"
    assert "alpha/aaa111" in disps["ccc333:E-01"].reason
    assert disps["ddd444:E-01"].status == "blocked"
    assert "alpha/aaa111" in disps["ddd444:E-01"].reason

    # CLI `--plan-only` human and `--agent` outputs surface peer children and never leak peer_root.
    rc_h, out_h = _run_execute_set(beta, "fset")
    assert rc_h == 0, out_h
    assert "Peer children (external read-only gates):" in out_h
    assert "[peer:alpha] alpha/aaa111 [UNSATISFIED]" in out_h
    assert str(alpha.resolve()) not in out_h

    rc_a, out_a = _run_execute_set(beta, "fset", ["--agent"])
    assert rc_a == 0, out_a
    data_a = json.loads(out_a)
    assert data_a["cross_edges_source"] == "orchestrator-table"
    assert len(data_a["peer_children"]) == 1
    assert data_a["peer_children"][0]["qualified_id"] == "alpha/aaa111"
    assert data_a["peer_children"][0]["satisfied"] is False
    assert str(alpha.resolve()) not in out_a

    # Zero mutation of alpha (R4.6).
    assert _git_snapshot(alpha) == alpha_snap_pending

    # Uncommitted working-tree move in alpha does NOT satisfy the gate (D6).
    exec_dest = alpha / ".aw" / "records" / "plans" / "executed" / alpha_plan.name
    artifact_meta.append(
        "aaa111",
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": f"plans/executed/{alpha_plan.name}",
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
        ],
        project_context=artifact_meta.legacy_context(alpha),
        message="executed in alpha",
    )
    assert exec_dest.is_file()
    inv_uncommitted = set_plan.resolve_set(plans_dir, "fset")
    assert inv_uncommitted.peer_children[0].satisfied is False
    assert inv_uncommitted.deferred_gates == ("bbb222", "ddd444")

    # Committing the move + metadata event on alpha's integration ref (`main`) satisfies the gate!
    _git(alpha, "add", "-A", ".aw/records")
    _git(alpha, "commit", "-q", "-m", "execute aaa111 in alpha")
    alpha_snap_exec = _git_snapshot(alpha)

    inv_sat = set_plan.resolve_set(plans_dir, "fset")
    assert inv_sat.peer_children[0].satisfied is True
    assert inv_sat.peer_children[0].target_status == "executed"
    assert inv_sat.deferred_gates == ()
    assert inv_sat.blocked_children == ()

    rc_sat, out_sat = _run_execute_set(beta, "fset")
    assert rc_sat == 0
    assert "[peer:alpha] alpha/aaa111 [SATISFIED]" in out_sat
    assert _git_snapshot(alpha) == alpha_snap_exec

    # When alpha becomes unavailable, peer gate flips back to UNSATISFIED and blocks dependents cleanly.
    alpha.rename(tmp_path / "alpha-away")
    inv_unavail = set_plan.resolve_set(plans_dir, "fset")
    assert inv_unavail.cross_edges_source == "orchestrator-table"
    assert inv_unavail.peer_children[0].peer_status == "unavailable"
    assert inv_unavail.peer_children[0].satisfied is False
    assert inv_unavail.deferred_gates == ("bbb222", "ddd444")
    assert inv_unavail.blocked_children == ("bbb222", "ccc333", "ddd444")
    assert "unavailable" in inv_unavail.gate_reasons["bbb222"]


@pytest.mark.core
def test_execute_set_dep_tokens_qualified_d2_safety_and_single_project_render(
    tmp_path: Path,
) -> None:
    """_dep_tokens never matches a qualified edge against a bare local ID; single-project human render has no peer section."""
    order_to_id = {"1": "aaa111", "2": "alpha/aaa111"}
    assert set_plan._dep_tokens("executed:aaa111", order_to_id) == ["1"]
    assert set_plan._dep_tokens("executed:alpha/aaa111", order_to_id) == ["2"]
    assert set_plan._dep_tokens("alpha/aaa111", order_to_id) == ["2"]
    # Qualified edge to a peer plan not in the table must NOT match local `aaa111`.
    assert set_plan._dep_tokens("executed:beta/aaa111", order_to_id) == []

    # Single-project Set has empty peer_children and omits the peer section in human output.
    solo = _make_federated_repo(tmp_path / "solo", None)
    _create_plan(solo, id6="loc111", set_id="sset", order=1, status="approved")
    solo_orch = _orchestrator_body(
        [("01", "`loc111`", "loc111.ipd.md", "Local child", "none")],
        [
            "- [ ] E-01 CONFIRM loc111 REACHED executed\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done\n"
            "  - Execution state: pending"
        ],
    )
    _create_plan(
        solo,
        id6="sorc00",
        set_id="sset",
        order=0,
        status="approved",
        plan_role="orchestrator",
        slug="solo-orch",
        body=solo_orch,
    )
    plans_dir = solo / ".aw" / "records" / "plans"
    inv = set_plan.resolve_set(plans_dir, "sset")
    assert inv.peer_children == ()
    manifest = set_plan.compile_manifest(inv, plans_dir, base_head="12345678")
    human = set_plan.render_plan_only_human(manifest)
    assert "Peer children (external read-only gates):" not in human


@pytest.mark.core
def test_execute_set_preserves_transitive_local_dep_through_peer_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When local Order 03 depends on peer Order 02 which depends on local Order 01, local ordering 03 -> 01 is preserved."""
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir()
    monkeypatch.setenv("AW_HOME", str(aw_home))

    alpha = _make_federated_repo(tmp_path / "alpha", "alpha")
    beta = _make_federated_repo(tmp_path / "beta", "beta", peers=["alpha"])
    _create_plan(
        alpha,
        id6="rem201",
        set_id="aset",
        order=1,
        status="executed",
        disposition="executed",
        title="Alpha executed plan",
    )
    _create_plan(beta, id6="loc201", set_id="tset", order=1, status="approved")
    _create_plan(beta, id6="loc203", set_id="tset", order=3, status="approved")
    orch_body = _orchestrator_body(
        [
            ("01", "`loc201`", "loc201.ipd.md", "Local step 1", "none"),
            ("02", "`alpha/rem201`", "rem201.ipd.md", "Peer step 2", "01"),
            ("03", "`loc203`", "loc203.ipd.md", "Local step 3", "02"),
        ],
        [
            "- [ ] E-01 CONFIRM loc201 REACHED executed\n  - Depends on: none\n  - Expected outcome: done\n  - Execution state: pending",
            "- [ ] E-02 CONFIRM alpha/rem201 REACHED executed\n  - Depends on: E-01\n  - Expected outcome: done\n  - Execution state: pending",
            "- [ ] E-03 CONFIRM loc203 REACHED executed\n  - Depends on: E-02\n  - Expected outcome: done\n  - Execution state: pending",
        ],
    )
    _create_plan(
        beta,
        id6="torc00",
        set_id="tset",
        order=0,
        status="approved",
        plan_role="orchestrator",
        slug="trans-orch",
        body=orch_body,
    )
    plans_dir = beta / ".aw" / "records" / "plans"
    inv = set_plan.resolve_set(plans_dir, "tset")
    assert inv.cross_edges_source == "orchestrator-table"
    assert inv.peer_children[0].satisfied is True
    assert inv.cross_edges["loc203"] == ("loc201",)
    assert inv.deferred_gates == ()
    assert inv.blocked_children == ()
