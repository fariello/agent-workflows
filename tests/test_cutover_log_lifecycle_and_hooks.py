"""Core behavioral tests for log-aware ipd_lifecycle, partition, plans, untooled checks, hooks, and meta_repair (otin36)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from agent_workflows import (
    artifact_meta as meta,
    attention,
    check_engine,
    ipd_lifecycle,
    meta_cli,
    partition,
    plans,
)
from agent_workflows.hooks import (
    backlog_blocking_close_gate,
    executed_transition_gate,
)

pytestmark = pytest.mark.core

_TEST_ACTOR = {"tool": "antigravity", "model": "gemini"}


def _init_repo(
    tmp_path: Path,
    *,
    name: str = "repo",
    git: bool = True,
    schema_version: int | None = 2,
) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    if git:
        subprocess.run(["git", "init", "-b", "main", "-q"], cwd=repo, check=True)
        subprocess.run(
            ["git", "config", "user.name", "Test User"], cwd=repo, check=True
        )
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"], cwd=repo, check=True
        )
        subprocess.run(
            ["git", "config", "commit.gpgsign", "false"], cwd=repo, check=True
        )
        (repo / ".gitignore").write_text(
            ".aw/state/\n.aw/worktrees/\n.aw/runs/\n", encoding="utf-8"
        )
    for sub in (
        "meta",
        "plans/pending",
        "plans/executed",
        "backlog/open",
        "backlog/done",
        "releases",
        "specs",
    ):
        (repo / ".aw" / "records" / sub).mkdir(parents=True, exist_ok=True)
    if schema_version is not None:
        (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
        (repo / ".aw" / "config" / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "delivery_mode": "tracked",
                    "records_backend": "repository",
                    "metadata_schema": schema_version,
                }
            )
            + "\n",
            encoding="utf-8",
        )
    return repo


def _git_commit_all(repo: Path, msg: str = "commit") -> str:
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", msg], cwd=repo, check=True)
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()


def _git_write_tree(repo: Path) -> str:
    return subprocess.check_output(["git", "write-tree"], cwd=repo, text=True).strip()


def _child_plan_body(
    title: str,
    *,
    exec_done: bool = False,
    valid_pass: bool = False,
) -> str:
    e_box = "x" if exec_done else " "
    e_state = "performed" if exec_done else "pending"
    v_box = "x" if valid_pass else " "
    v_res = "pass" if valid_pass else "pending"
    v_ev = "pytest passed (1 passed)" if valid_pass else ""
    return (
        f"# IPD: {title}\n\n"
        "## Concern\n\n"
        "Implement the declared feature cleanly.\n\n"
        "## Scope\n\n"
        "Edit `src/feature.py` only.\n\n"
        "## Goal\n\n"
        "Deliver the feature with verified output.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        f"- [{e_box}] E-01 Update `src/feature.py` to implement the feature.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: `src/feature.py` returns the updated greeting.\n"
        f"  - Execution state: {e_state}\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Follow repository testing and commit conventions.\n\n"
        "## Findings\n\n"
        "| Id | Evidence | Finding |\n"
        "|---|---|---|\n"
        "| F-01 | `src/feature.py` | Verified current baseline. |\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. E-01: Update `src/feature.py`.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "- Verify `src/feature.py` returns the updated greeting (V-01).\n\n"
        "## Spec / documentation sync\n\n"
        "No spec change needed.\n\n"
        "## Open questions\n\n"
        "None open.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        f"- [{v_box}] V-01 validates E-01\n"
        "  - Required evidence: paste the test output confirming the updated greeting.\n"
        f"  - Observed evidence: {v_ev}\n"
        f"  - Result: {v_res}\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "Execute after human approval.\n"
    )


def _create_log_child_plan(
    repo: Path,
    id6: str,
    *,
    setid: str = "demo",
    order: int = 1,
    slug: str = "feature",
    status: str = "approved",
    scope_paths: list[str] | None = None,
    item_dependencies: Any = None,
    disposition: str = "pending",
    exec_done: bool = False,
    valid_pass: bool = False,
    project_context: Any = None,
) -> Path:
    ctx = project_context or meta.legacy_context(repo)
    records_root = Path(ctx.logical_roots["records"])
    set_slug = setid.split("(", 1)[0].strip().split()[0]
    rel_dest = (
        f"plans/{disposition}/20261126-{set_slug}-{order:02d}-{id6}-{slug}.ipd.md"
    )
    initial_status = "to-review" if status in ("reviewed", "approved") else status
    fields: dict[str, Any] = {
        "status": initial_status,
        "title": f"Feature {id6}",
        "author": "antigravity/gemini",
        "plan_role": "child",
        "set": setid,
        "order": order,
        "scope_paths": scope_paths if scope_paths is not None else ["src/feature.py"],
        "highest_e_allocated": 1,
        "review_depth": "standard",
        "work_kind": "feature",
        "priority": "medium",
    }
    if item_dependencies is not None:
        fields["item_dependencies"] = item_dependencies
    meta.create(
        id6,
        "ipd",
        fields,
        _child_plan_body(f"Feature {id6}", exec_done=exec_done, valid_pass=valid_pass),
        destination=rel_dest,
        project_context=ctx,
    )
    if status in ("reviewed", "approved"):
        meta.append(
            id6,
            [
                {
                    "op": "review",
                    "review_kind": "gate",
                    "round": 1,
                    "verdict": "APPROVE",
                    "readiness": "go-pending-approval",
                    "reviewer": "antigravity/gemini",
                    "message": "reviewed",
                },
                {
                    "op": "transition",
                    "from": "to-review",
                    "to": "reviewed",
                    "message": "reviewed",
                },
            ],
            project_context=ctx,
            actor=_TEST_ACTOR,
        )
        if status == "approved":
            meta.append(
                id6,
                [
                    {
                        "op": "transition",
                        "from": "reviewed",
                        "to": "approved",
                        "message": "approved",
                    },
                    {
                        "op": "set",
                        "fields": {
                            "approval": "2026-11-26, recorded via aw ipd set: approved"
                        },
                    },
                ],
                project_context=ctx,
                actor=_TEST_ACTOR,
                by_human=True,
            )
    return records_root / rel_dest


def _create_log_orchestrator_plan(
    repo: Path,
    id6: str,
    *,
    setid: str = "alpha",
    status: str = "approved",
    child_rows: list[tuple[int, str, str]],
) -> Path:
    ctx = meta.legacy_context(repo)
    rel_dest = f"plans/pending/20261126-{setid}-00-{id6}-orchestrator.ipd.md"
    table_lines = [
        "| Order | Id | Plan | Summary | Item-Dependencies |",
        "|---|---|---|---|---|",
    ]
    e_lines: list[str] = []
    v_lines: list[str] = []
    for idx, (ord_n, cid, cname) in enumerate(child_rows, start=1):
        table_lines.append(
            f"| {ord_n:02d} | `{cid}` | `{cname}` | Child {cid}. | none |"
        )
        e_lines.append(
            f"- [ ] E-{idx:02d} CONFIRM {cid} REACHED executed\n"
            "  - Depends on: none\n"
            f"  - Expected outcome: `{cid}` is under `executed/`.\n"
            "  - Execution state: pending\n"
        )
        v_lines.append(
            f"- [ ] V-{idx:02d} validates E-{idx:02d}\n"
            f"  - Required evidence: paste `aw find plans {cid}` showing `executed/`.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n"
        )
    body = (
        f"# IPD: Orchestrator {setid}\n\n"
        "## Concern\n\n"
        f"Coordinate Set `{setid}`.\n\n"
        "## Scope\n\n"
        "Orchestrator bookkeeping only.\n\n"
        "## Goal\n\n"
        f"Retire once every child of Set `{setid}` is executed.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        + "\n".join(e_lines)
        + "\n## Child IPDs, sequence, and dependencies\n\n"
        + "\n".join(table_lines)
        + "\n\n## Completion criteria (the whole Set is done only when)\n\n"
        "- Every child IPD reaches executed.\n\n"
        "## Cross-IPD validation\n\n"
        "- Child execution verified across the Set.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "- Child execution verified.\n\n"
        "## Open questions\n\n"
        "None open.\n\n"
        "## Validation and cross-check (verify before reporting the Set complete)\n\n"
        + "\n".join(v_lines)
        + "\n## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n\n"
        "Retire automatically when all children are executed.\n"
    )
    meta.create(
        id6,
        "ipd",
        {
            "status": "to-review",
            "title": f"Orchestrator {setid}",
            "author": "antigravity/gemini",
            "plan_role": "orchestrator",
            "set": setid,
            "order": 0,
            "scope_paths": ["grandfathered"],
            "highest_e_allocated": max(1, len(child_rows)),
            "review_depth": "standard",
            "work_kind": "chore",
            "priority": "medium",
        },
        body,
        destination=rel_dest,
        project_context=ctx,
    )
    if status in ("reviewed", "approved"):
        meta.append(
            id6,
            [
                {
                    "op": "review",
                    "review_kind": "gate",
                    "round": 1,
                    "verdict": "APPROVE",
                    "readiness": "go-pending-approval",
                    "reviewer": "antigravity/gemini",
                    "message": "reviewed",
                },
                {
                    "op": "transition",
                    "from": "to-review",
                    "to": "reviewed",
                    "message": "reviewed",
                },
            ],
            project_context=ctx,
            actor=_TEST_ACTOR,
        )
        if status == "approved":
            meta.append(
                id6,
                [
                    {
                        "op": "transition",
                        "from": "reviewed",
                        "to": "approved",
                        "message": "approved",
                    },
                    {
                        "op": "set",
                        "fields": {"approval": "2026-11-26, human"},
                    },
                ],
                project_context=ctx,
                actor=_TEST_ACTOR,
                by_human=True,
            )
    return repo / ".aw" / "records" / rel_dest


# --------------------------------------------------------------------------------------
# 1. ipd_lifecycle: begin, finalize_precheck, finalize, retire_orchestrator, rollback
# --------------------------------------------------------------------------------------


def test_ipd_lifecycle_begin_finalize_and_legacy_parity(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    src_dir = repo / "src"
    src_dir.mkdir(parents=True, exist_ok=True)
    (src_dir / "feature.py").write_text("VALUE = 1\n", encoding="utf-8")

    plan_path = _create_log_child_plan(
        repo, "pl0001", setid="demo", order=1, scope_paths=["src/feature.py"]
    )
    _git_commit_all(repo, "initial log-format plan")

    # 1. begin succeeds and freezes log-stored Scope-Paths
    beg = ipd_lifecycle.begin(
        repo,
        plan_path,
        "antigravity/gemini",
        timestamp="2026-11-27T12:00:00Z",
    )
    assert beg.exit_code == ipd_lifecycle.EXIT_OK, (beg.message, beg.findings)
    assert beg.receipt is not None
    assert beg.receipt["plan_id"] == "pl0001"
    assert beg.receipt["scope_paths"] == ["src/feature.py"]

    # 2. Execute in-scope change + one out-of-scope change, update E/V evidence, commit work
    (src_dir / "feature.py").write_text("VALUE = 2\n", encoding="utf-8")
    (src_dir / "extra.py").write_text("EXTRA = True\n", encoding="utf-8")
    orig_txt = plan_path.read_text(encoding="utf-8")
    updated_txt = (
        orig_txt.replace("- [ ] E-01", "- [x] E-01")
        .replace("Execution state: pending", "Execution state: performed")
        .replace("- [ ] V-01", "- [x] V-01")
        .replace("Observed evidence:", "Observed evidence: pytest passed (1 passed)")
        .replace("Result: pending", "Result: pass")
    )
    plan_path.write_text(updated_txt, encoding="utf-8")
    _git_commit_all(repo, "implement pl0001")

    # 3. finalize_precheck reconciles frozen log-stored Scope-Paths
    rc_pre, msg_pre, ev_pre, find_pre = ipd_lifecycle.finalize_precheck(repo, plan_path)
    assert rc_pre == ipd_lifecycle.EXIT_OK, (msg_pre, find_pre)
    assert ev_pre["plan_id"] == "pl0001"
    assert ev_pre["scope_paths"] == ["src/feature.py"]
    assert "src/extra.py" in ev_pre["scope_audit"]["out_of_scope_paths"]

    # 4. finalize commits BOTH moved plan file and companion meta/pl0001.jsonl with executed status
    fin = ipd_lifecycle.finalize(
        repo,
        plan_path,
        "antigravity/gemini",
        "implemented feature",
        apply=True,
        scope_reasons={"src/extra.py": "supporting helper needed"},
    )
    assert fin.exit_code == ipd_lifecycle.EXIT_OK, (fin.message, fin.findings)
    assert fin.commit
    exec_plan = repo / ".aw" / "records" / "plans" / "executed" / plan_path.name
    assert exec_plan.is_file()
    assert not plan_path.exists()

    committed = subprocess.check_output(
        ["git", "show", "--name-only", "--format=", "HEAD"],
        cwd=repo,
        text=True,
    ).splitlines()
    assert f".aw/records/plans/executed/{plan_path.name}" in committed
    assert ".aw/records/meta/pl0001.jsonl" in committed

    ctx = meta.legacy_context(repo)
    st_after = meta.read("pl0001", project_context=ctx)
    assert st_after.status == "executed"

    # 5. Legacy bullet-format parity: begin still works without companion log
    leg_src = src_dir / "legacy_mod.py"
    leg_src.write_text("X = 1\n", encoding="utf-8")
    leg_plan = (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261126-demo-02-lg0002-legacy.ipd.md"
    )
    leg_plan.parent.mkdir(parents=True, exist_ok=True)
    leg_plan.write_text(
        "# IPD: Legacy Plan\n\n"
        "- Date: 2026-11-26\n"
        "- Kind: child\n"
        "- Concern: Legacy bullet format parity check.\n"
        "- Scope: Edit src/legacy_mod.py.\n"
        "- Scope-Paths: src/legacy_mod.py\n"
        "- Status: approved\n"
        "- Review-Depth: standard\n"
        "- Readiness: go-pending-approval\n"
        "- Work-Kind: feature\n"
        "- Priority: medium\n"
        "- Set: demo\n"
        "- Order: 02\n"
        "- Highest E allocated: 01\n"
        "- Author: antigravity/gemini\n"
        "- Id: lg0002\n"
        "- Approval: 2026-11-26, human\n\n"
        "## Workflow history\n\n"
        "- 2026-11-26 approved (aw set): approved\n"
        "- 2026-11-26 /plan-review (antigravity/gemini): APPROVE\n"
        "- 2026-11-26 draft (test): created\n\n"
        "## Goal\n\n"
        "Check legacy parity.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [ ] E-01 Edit `src/legacy_mod.py`.\n"
        "  - Depends on: none\n"
        "  - Expected outcome: updated.\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "- Legacy parity.\n\n"
        "## Findings\n\n"
        "| Id | Evidence | Finding |\n"
        "|---|---|---|\n"
        "| F-01 | `src/legacy_mod.py` | Baseline. |\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. E-01.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "- None.\n\n"
        "## Scope check\n\n"
        "- Over-scope: none.\n"
        "- Under-scope: none.\n\n"
        "## Required tests / validation\n\n"
        "- Verify edit.\n\n"
        "## Spec / documentation sync\n\n"
        "None.\n\n"
        "## Open questions\n\n"
        "None open.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: paste result.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n",
        encoding="utf-8",
    )
    _git_commit_all(repo, "add legacy bullet plan")
    beg_leg = ipd_lifecycle.begin(
        repo, leg_plan, "antigravity/gemini", timestamp="2026-11-27T12:05:00Z"
    )
    assert beg_leg.exit_code == ipd_lifecycle.EXIT_OK, (
        beg_leg.message,
        beg_leg.findings,
    )
    assert beg_leg.receipt is not None
    assert beg_leg.receipt["scope_paths"] == ["src/legacy_mod.py"]


def test_ipd_lifecycle_retire_orchestrator_dirty_log_and_commit(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)
    child_path = _create_log_child_plan(
        repo,
        "ch0001",
        setid="alpha",
        order=1,
        slug="child-one",
        status="executed",
        disposition="executed",
        exec_done=True,
        valid_pass=True,
    )
    orch_path = _create_log_orchestrator_plan(
        repo,
        "or0000",
        setid="alpha",
        status="approved",
        child_rows=[(1, "ch0001", child_path.name)],
    )
    _git_commit_all(repo, "add alpha set with executed child")

    # Dirty companion log (valid uncommitted event append while .ipd.md is clean)
    # must be refused before rollup mutation.
    orch_log = repo / ".aw" / "records" / "meta" / "or0000.jsonl"
    clean_log_bytes = orch_log.read_text(encoding="utf-8")
    meta.append(
        "or0000",
        [{"op": "note", "message": "uncommitted peer note"}],
        project_context=ctx,
        actor=_TEST_ACTOR,
    )
    assert orch_log.read_text(encoding="utf-8") != clean_log_bytes

    refused = ipd_lifecycle.retire_orchestrator(
        repo, orch_path, "antigravity/gemini", setid="alpha", apply=True
    )
    assert refused.exit_code == ipd_lifecycle.EXIT_FINDINGS, (
        refused.message,
        refused.findings,
    )
    assert ipd_lifecycle.ROLLUP_REFUSED_UNOWNED_EDIT in refused.findings
    assert "meta/or0000.jsonl" in refused.message

    # Clean companion log allows rollup retirement and commits both moved plan and meta log
    orch_log.write_text(clean_log_bytes, encoding="utf-8")
    retired = ipd_lifecycle.retire_orchestrator(
        repo, orch_path, "antigravity/gemini", setid="alpha", apply=True
    )
    assert retired.exit_code == ipd_lifecycle.EXIT_OK, (
        retired.message,
        retired.findings,
    )
    assert retired.commit
    exec_orch = repo / ".aw" / "records" / "plans" / "executed" / orch_path.name
    assert exec_orch.is_file()
    assert not orch_path.exists()

    committed = subprocess.check_output(
        ["git", "show", "--name-only", "--format=", "HEAD"],
        cwd=repo,
        text=True,
    ).splitlines()
    assert f".aw/records/plans/executed/{orch_path.name}" in committed
    assert ".aw/records/meta/or0000.jsonl" in committed
    assert meta.read("or0000", project_context=ctx).status == "executed"


def test_ipd_lifecycle_nongit_precommit_fault_restores_companion_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Configure external unversioned `home` records backend so `_finalize_transaction` takes
    # the direct-mutation non-git branch (`storage_ctx.git_root is None`).
    aw_home = tmp_path / "aw_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AW_HOME", str(aw_home))

    repo = _init_repo(tmp_path, name="ext_repo", schema_version=None)
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "delivery_mode": "clean-delta",
                "records_backend": "home",
                "metadata_schema": 2,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    src_dir = repo / "src"
    src_dir.mkdir(parents=True, exist_ok=True)
    (src_dir / "feature.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git_commit_all(repo, "base commit")

    ctx = meta.legacy_context(repo)
    ext_records = Path(ctx.logical_roots["records"])
    for sub in ("meta", "plans/pending", "plans/executed"):
        (ext_records / sub).mkdir(parents=True, exist_ok=True)

    plan_path = _create_log_child_plan(
        repo,
        "pl0009",
        setid="demo",
        order=1,
        slug="ext-rollback",
        status="approved",
        scope_paths=["src/feature.py"],
        exec_done=True,
        valid_pass=True,
        project_context=ctx,
    )
    meta_log = ext_records / "meta" / "pl0009.jsonl"
    assert plan_path.is_file()
    assert meta_log.is_file()

    # Verify this plan resolves to the non-git direct-mutation branch (`git_root is None`)
    storage_ctx = ipd_lifecycle._plan_storage_context(repo, plan_path)
    assert storage_ctx.mode == "external-unversioned"
    assert storage_ctx.git_root is None

    from agent_workflows import status_set as _ss

    rec = _ss.read_artifact_record(plan_path, repo, default_type="plans")
    assert rec is not None

    pre_plan_bytes = plan_path.read_text(encoding="utf-8")
    pre_log_bytes = meta_log.read_text(encoding="utf-8")

    # Inject pre-commit fault right after move + companion log append in `_finalize_transaction`
    fin = ipd_lifecycle._finalize_transaction(
        repo,
        plan_path,
        storage_ctx.plan_git_rel,
        "pl0009",
        rec,
        "antigravity/gemini",
        "fault test",
        {"scope_audit": {"out_of_scope_paths": [], "in_scope_unmodified": []}},
        "after_move",
    )
    assert fin.exit_code != ipd_lifecycle.EXIT_OK
    assert "rolled back" in fin.message.lower()
    assert (
        meta_log.is_file()
    ), "pre-existing companion meta log must never be deleted on rollback"
    assert meta_log.read_text(encoding="utf-8") == pre_log_bytes
    assert plan_path.is_file()
    assert plan_path.read_text(encoding="utf-8") == pre_plan_bytes
    assert not (ext_records / "plans" / "executed" / plan_path.name).exists()


def test_ipd_lifecycle_early_recovery_recognizes_log_format_plan(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path)
    plan_path = _create_log_child_plan(
        repo, "pl0012", setid="demo", order=1, slug="early-rec", status="approved"
    )
    _git_commit_all(repo, "add log plan for early recovery")

    # 1. PHASE_UNKNOWN_OUTCOME must fail closed on finalize preview (apply=False)
    ipd_lifecycle._write_finalize_journal(
        repo,
        {
            "schema_version": ipd_lifecycle.FINALIZE_JOURNAL_SCHEMA_VERSION,
            "plan_id": "pl0012",
            "phase": ipd_lifecycle.PHASE_UNKNOWN_OUTCOME,
            "findings": ["PRIOR_AMBIGUOUS"],
        },
    )
    res_unknown = ipd_lifecycle.finalize(
        repo, plan_path, "antigravity/gemini", "retry", apply=False
    )
    assert res_unknown.exit_code == ipd_lifecycle.EXIT_CANNOT_RUN
    assert "unknown-outcome" in res_unknown.message
    assert "PRIOR_AMBIGUOUS" in res_unknown.findings

    # 2. PHASE_COMMITTED_INCOMPLETE must report WOULD RESUME on preview (apply=False)
    ipd_lifecycle._write_finalize_journal(
        repo,
        {
            "schema_version": ipd_lifecycle.FINALIZE_JOURNAL_SCHEMA_VERSION,
            "plan_id": "pl0012",
            "phase": ipd_lifecycle.PHASE_COMMITTED_INCOMPLETE,
            "lifecycle_commit": "deadbeef1234",
        },
    )
    res_inc = ipd_lifecycle.finalize(
        repo, plan_path, "antigravity/gemini", "retry", apply=False
    )
    assert res_inc.exit_code == ipd_lifecycle.EXIT_OK
    assert "WOULD RESUME" in res_inc.message
    assert (
        ipd_lifecycle.FINDING_FINALIZE_JOURNAL_COMMITTED_INCOMPLETE in res_inc.findings
    )


# --------------------------------------------------------------------------------------
# 2. partition and plans: log-aware status, plan_role, set, order, item_dependencies
# --------------------------------------------------------------------------------------


def test_partition_and_plans_log_aware_readers(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, git=False)
    ch1 = _create_log_child_plan(
        repo, "ch0001", setid="beta", order=1, slug="first", status="approved"
    )
    ch2 = _create_log_child_plan(
        repo,
        "ch0002",
        setid="beta",
        order=2,
        slug="second",
        status="approved",
        item_dependencies="executed:zz9999",
    )
    orch = _create_log_orchestrator_plan(
        repo,
        "or0001",
        setid="beta",
        status="approved",
        child_rows=[(1, "ch0001", ch1.name), (2, "ch0002", ch2.name)],
    )

    # plans.read_set directly on log-format files (including descriptive "<id> (<desc>)")
    assert plans.read_set(ch1) == ("beta", 1)
    assert plans.read_set(ch2) == ("beta", 2)
    assert plans.read_set(orch) == ("beta", None)
    desc_plan = _create_log_child_plan(
        repo,
        "ch0003",
        setid="delta (Delta description)",
        order=3,
        slug="desc-set",
        status="approved",
    )
    assert plans.read_set(desc_plan) == ("delta", 3)

    # plans.scan reads log-stored status, set_id, and order
    scanned = plans.scan(repo, include_prompts=False)
    by_name = {r.path.name: r for r in scanned}
    assert by_name[ch1.name].status == "approved"
    assert by_name[ch1.name].set_id == "beta"
    assert by_name[ch1.name].order == 1
    assert by_name[ch2.name].status == "approved"
    assert by_name[ch2.name].set_id == "beta"
    assert by_name[ch2.name].order == 2
    assert by_name[orch.name].status == "approved"
    assert by_name[orch.name].set_id == "beta"
    assert by_name[orch.name].order is None
    assert by_name[desc_plan.name].status == "approved"
    assert by_name[desc_plan.name].set_id == "delta"
    assert by_name[desc_plan.name].order == 3

    # partition._is_orchestrator_plan reads log-stored plan_role
    att_items, _ = attention.scan(repo, type_filters=("plans",))
    att_by_id = {it.id: it for it in att_items}
    assert partition._is_orchestrator_plan(att_by_id["or0001"], repo) is True
    assert partition._is_orchestrator_plan(att_by_id["ch0001"], repo) is False
    assert partition._is_orchestrator_plan(att_by_id["ch0002"], repo) is False

    # partition.classify_sets resolves log-stored set id AND falls back to log-stored
    # item_dependencies for Set members absent from pre_max_candidates (cand_by_id).
    ch2_without_cached_deps = att_by_id["ch0002"]._replace(item_dependencies=None)
    classifications = partition.classify_sets(
        repo,
        candidates=[att_by_id["or0001"], att_by_id["ch0001"], ch2_without_cached_deps],
        pre_max_candidates=[att_by_id["or0001"], att_by_id["ch0001"]],
        include_active=True,
    )
    assert "beta" in classifications
    cs = classifications["beta"]
    assert cs.orchestrator_id == "or0001"
    unsat = [
        b
        for b in cs.blocked
        if b.id6 == "ch0002" and b.cause == "unsatisfied-dependency"
    ]
    assert len(unsat) == 1
    assert unsat[0].unsatisfied_dependencies == ("zz9999",)

    # partition.expand_candidates_with_dependencies resolves prerequisite Set from log
    consumer = _create_log_child_plan(
        repo,
        "co0001",
        setid="gamma",
        order=1,
        slug="consumer",
        status="approved",
        item_dependencies="executed:ch0001",
    )
    assert consumer.is_file()
    att_items2, _ = attention.scan(repo, type_filters=("plans",))
    att_by_id2 = {it.id: it for it in att_items2}
    expanded = partition.expand_candidates_with_dependencies(
        repo, [att_by_id2["co0001"]], include_active=True
    )
    expanded_ids = {it.id for it in expanded}
    assert {"co0001", "or0001", "ch0001", "ch0002"}.issubset(expanded_ids)


# --------------------------------------------------------------------------------------
# 3. check_engine: check_status_untooled and check_status_untooled_range mirror flips
# --------------------------------------------------------------------------------------


def test_check_status_untooled_and_range_detect_mirror_flips(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path)
    ctx = meta.legacy_context(repo)
    plan_path = _create_log_child_plan(
        repo, "pl0010", setid="demo", order=1, slug="mirror-test", status="to-review"
    )
    base_sha = _git_commit_all(repo, "add pl0010 at to-review")

    # 1. Hand-edited YAML mirror intermediate flip (`to-review` -> `reviewed`) without log append
    orig = plan_path.read_text(encoding="utf-8")
    plan_path.write_text(
        orig.replace("status: to-review", "status: reviewed", 1), encoding="utf-8"
    )
    subprocess.run(["git", "add", str(plan_path)], cwd=repo, check=True)
    staged_drift = check_engine.check_status_untooled(repo)
    assert [d.rule for d in staged_drift] == ["check.status-untooled"]

    bad_mid_sha = _git_commit_all(repo, "hand-edit mirror to reviewed")
    range_mid_drift = check_engine.check_status_untooled_range(
        repo, base_sha, bad_mid_sha
    )
    assert [d.rule for d in range_mid_drift] == ["check.status-untooled"]

    # 2. Hand-edited YAML mirror `executed` flip without log append
    subprocess.run(["git", "reset", "--hard", "-q", base_sha], cwd=repo, check=True)
    plan_path.write_text(
        orig.replace("status: to-review", "status: executed", 1), encoding="utf-8"
    )
    subprocess.run(["git", "add", str(plan_path)], cwd=repo, check=True)
    assert [d.rule for d in check_engine.check_status_untooled(repo)] == [
        "check.status-untooled"
    ]
    bad_exec_sha = _git_commit_all(repo, "hand-edit mirror to executed")
    assert [
        d.rule
        for d in check_engine.check_status_untooled_range(repo, base_sha, bad_exec_sha)
    ] == ["check.status-untooled"]

    # 3. Tooled transition via artifact_meta.append updates both log and mirror -> clean
    subprocess.run(["git", "reset", "--hard", "-q", base_sha], cwd=repo, check=True)
    res = meta.append(
        "pl0010",
        [
            {
                "op": "transition",
                "from": "to-review",
                "to": "reviewed",
                "message": "reviewed by tool",
            }
        ],
        project_context=ctx,
        actor=_TEST_ACTOR,
    )
    assert res["committed"] is True
    subprocess.run(
        ["git", "add", str(plan_path), str(repo / ".aw/records/meta/pl0010.jsonl")],
        cwd=repo,
        check=True,
    )
    assert check_engine.check_status_untooled(repo) == []
    good_sha = _git_commit_all(repo, "tooled transition to reviewed")
    assert check_engine.check_status_untooled_range(repo, base_sha, good_sha) == []

    # 4. Already-executed plan mirror flip is caught BEFORE is_in_executed early return
    exec_plan = _create_log_child_plan(
        repo,
        "pl0011",
        setid="demo",
        order=2,
        slug="already-exec",
        status="executed",
        disposition="executed",
        exec_done=True,
        valid_pass=True,
    )
    exec_base = _git_commit_all(repo, "add already-executed plan")
    exec_orig = exec_plan.read_text(encoding="utf-8")
    exec_plan.write_text(
        exec_orig.replace("status: executed", "status: approved", 1), encoding="utf-8"
    )
    subprocess.run(["git", "add", str(exec_plan)], cwd=repo, check=True)
    assert [d.rule for d in check_engine.check_status_untooled(repo)] == [
        "check.status-untooled"
    ]
    exec_flip_sha = _git_commit_all(repo, "hand-edit executed plan mirror")
    assert [
        d.rule
        for d in check_engine.check_status_untooled_range(
            repo, exec_base, exec_flip_sha
        )
    ] == ["check.status-untooled"]

    # 5. Corrupt log in check_status_untooled_range emits check.status-untooled fail-closed
    subprocess.run(["git", "reset", "--hard", "-q", good_sha], cwd=repo, check=True)
    (repo / ".aw" / "records" / "meta" / "pl0010.jsonl").write_text(
        "{not valid json\n", encoding="utf-8"
    )
    plan_path.write_text(
        plan_path.read_text(encoding="utf-8") + "\n<!-- touch -->\n", encoding="utf-8"
    )
    corrupt_sha = _git_commit_all(repo, "corrupt log")
    corrupt_drift = check_engine.check_status_untooled_range(
        repo, good_sha, corrupt_sha
    )
    assert [d.rule for d in corrupt_drift] == ["check.status-untooled"]


# --------------------------------------------------------------------------------------
# 4. Pre-commit hooks: m0001 migration marker on unstamped legacy repo & schema-2 refusals
# --------------------------------------------------------------------------------------


def test_migration_marker_hooks_legacy_short_circuit_and_schema2_refusal(
    tmp_path: Path,
) -> None:
    # Part A: unstamped legacy repo (schema 1) with valid m0001 terminal commit marker
    leg_repo = _init_repo(tmp_path, name="legacy_repo", schema_version=None)
    leg_plan = (
        leg_repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261126-leg-01-lg0001-plan.ipd.md"
    )
    leg_plan.write_text(
        "# IPD: Legacy\n\n- Id: lg0001\n- Status: approved\n", encoding="utf-8"
    )
    leg_bklg = (
        leg_repo
        / ".aw"
        / "records"
        / "backlog"
        / "open"
        / "20261126-bk0001-01-bk0001-blocker.backlog.md"
    )
    leg_bklg.write_text(
        "# Backlog: Blocker\n\n- Id: bk0001\n- Status: open\n- Blocks-Release: next\n",
        encoding="utf-8",
    )
    _git_commit_all(leg_repo, "legacy baseline")

    # Stage raw moves to executed/ and backlog/done/
    leg_exec = leg_repo / ".aw" / "records" / "plans" / "executed" / leg_plan.name
    leg_plan.rename(leg_exec)
    leg_exec.write_text(
        "# IPD: Legacy\n\n- Id: lg0001\n- Status: executed\n", encoding="utf-8"
    )
    leg_done = leg_repo / ".aw" / "records" / "backlog" / "done" / leg_bklg.name
    leg_bklg.rename(leg_done)
    leg_done.write_text(
        "# Backlog: Blocker\n\n- Id: bk0001\n- Status: done\n- Blocks-Release: next\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "-A"], cwd=leg_repo, check=True)
    staged_tree = _git_write_tree(leg_repo)

    marker_dir = leg_repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
    marker_dir.mkdir(parents=True, exist_ok=True)
    marker_file = marker_dir / "terminal_commit_marker.json"
    marker_file.write_text(
        json.dumps({"migration_id": "m0001", "tree_id": staged_tree}) + "\n",
        encoding="utf-8",
    )

    rc_exec, msgs_exec = executed_transition_gate.check(leg_repo)
    assert (rc_exec, msgs_exec) == (0, [])
    rc_bklg, msgs_bklg = backlog_blocking_close_gate.check(leg_repo)
    assert (rc_bklg, msgs_bklg) == (0, [])

    # Part B: schema-2 log-format repo refuses unmarkered, mismatched, wrong-id, corrupt markers
    s2_repo = _init_repo(tmp_path, name="schema2_repo", schema_version=2)
    ctx = meta.legacy_context(s2_repo)
    s2_plan = _create_log_child_plan(
        s2_repo, "pl0020", setid="demo", order=1, slug="gated", status="approved"
    )
    meta.create(
        "bk0020",
        "backlog",
        {
            "status": "open",
            "title": "Release Blocker",
            "priority": "high",
            "work_kind": "bug",
            "blocks_release": "next",
        },
        "# Backlog: Release Blocker\n",
        destination="backlog/open/20261126-bk0020-01-bk0020-blocker.backlog.md",
        project_context=ctx,
    )
    _git_commit_all(s2_repo, "schema-2 baseline")

    # Stage raw violations (plan mirror flipped to executed; backlog moved/closed without gate)
    s2_exec = s2_repo / ".aw" / "records" / "plans" / "executed" / s2_plan.name
    s2_plan.rename(s2_exec)
    s2_exec.write_text(
        s2_exec.read_text(encoding="utf-8").replace(
            "status: approved", "status: executed", 1
        ),
        encoding="utf-8",
    )
    meta.append(
        "bk0020",
        [
            {
                "op": "transition",
                "from": "open",
                "to": "done",
                "path": "backlog/done/20261126-bk0020-01-bk0020-blocker.backlog.md",
                "message": "raw close",
            }
        ],
        project_context=ctx,
        actor=_TEST_ACTOR,
    )
    subprocess.run(["git", "add", "-A"], cwd=s2_repo, check=True)

    # 1. Unmarkered -> refused
    assert executed_transition_gate.check(s2_repo)[0] == 1
    assert backlog_blocking_close_gate.check(s2_repo)[0] == 1

    # 2. Mismatched tree_id -> refused
    s2_marker_dir = s2_repo / ".aw" / "state" / "durable" / "migrations" / "m0001"
    s2_marker_dir.mkdir(parents=True, exist_ok=True)
    s2_marker = s2_marker_dir / "terminal_commit_marker.json"
    s2_marker.write_text(
        json.dumps({"migration_id": "m0001", "tree_id": "0" * 40}) + "\n",
        encoding="utf-8",
    )
    assert executed_transition_gate.check(s2_repo)[0] == 1
    assert backlog_blocking_close_gate.check(s2_repo)[0] == 1

    # 3. Wrong migration_id -> refused
    s2_tree = _git_write_tree(s2_repo)
    s2_marker.write_text(
        json.dumps({"migration_id": "m9999", "tree_id": s2_tree}) + "\n",
        encoding="utf-8",
    )
    assert executed_transition_gate.check(s2_repo)[0] == 1
    assert backlog_blocking_close_gate.check(s2_repo)[0] == 1

    # 4. Corrupt JSON marker -> refused
    s2_marker.write_text("{corrupt json", encoding="utf-8")
    assert executed_transition_gate.check(s2_repo)[0] == 1
    assert backlog_blocking_close_gate.check(s2_repo)[0] == 1


# --------------------------------------------------------------------------------------
# 5. meta_cli.meta_repair: structured exit-2 refusal on unmigrated legacy repo
# --------------------------------------------------------------------------------------


def test_meta_repair_unmigrated_legacy_repo_returns_structured_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from agent_workflows.migrations.chain import MetadataSchemaError

    repo = _init_repo(tmp_path, name="unmigrated_repo", git=False, schema_version=None)
    leg_plan = (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / "20261126-leg-01-lg0005-legacy.ipd.md"
    )
    leg_plan.write_text(
        "# IPD: Legacy\n\n- Id: lg0005\n- Status: draft\n", encoding="utf-8"
    )

    # Path 1: real unmigrated legacy repo -> `_meta.resolve` raises MetadataSchemaError -> caught
    res_resolve = meta_cli.meta_repair(repo, "lg0005")
    assert res_resolve.command == "meta repair"
    assert res_resolve.status == "cannot-run"
    assert res_resolve.exit_code == 2
    assert "aw migrate metadata" in res_resolve.summary
    assert any(a.command == "aw migrate metadata" for a in res_resolve.next_actions)

    # Path 2: `_meta.repair` raising MetadataSchemaError is also caught cleanly as exit 2
    j_dir = meta._journal_dir(repo / ".aw" / "state")
    j_dir.mkdir(parents=True, exist_ok=True)
    (j_dir / "lg0005.json").write_text(
        json.dumps(
            {
                "op": "create",
                "id6": "lg0005",
                "destination": "plans/pending/20261126-leg-01-lg0005-legacy.ipd.md",
                "body": "# IPD: Legacy\n",
            }
        ),
        encoding="utf-8",
    )

    def _raise_schema(*_a: Any, **_kw: Any) -> Any:
        raise MetadataSchemaError(
            "repository metadata schema 1 lags behind required schema 2; run `aw migrate metadata`"
        )

    monkeypatch.setattr(meta, "repair", _raise_schema)
    res_repair = meta_cli.meta_repair(repo, "lg0005", apply=True)
    assert res_repair.command == "meta repair"
    assert res_repair.status == "cannot-run"
    assert res_repair.exit_code == 2
    assert "aw migrate metadata" in res_repair.summary
    assert any(a.command == "aw migrate metadata" for a in res_repair.next_actions)
