"""Behavioral tests for ``op: finalize`` emission in ``aw ipd finalize`` and ``retire_orchestrator``.

Covers spec ``34yef-mak44`` AC-01, AC-02, and AC-09 (R-01, R-02, R-09, R-11, R-12) for IPD
``40tan-yut50`` without inspecting production source code.
"""

from __future__ import annotations

import hashlib
import json
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import cli
from agent_workflows import command_surface
from agent_workflows import ipd_lifecycle as lifecycle
from agent_workflows.hooks import executed_transition_gate
from tests import support
from tests.record_builder import RecordBuilder


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _commit_all(repo: Path, msg: str) -> str:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", msg], cwd=repo, check=True)
    return _git(repo, "rev-parse", "HEAD")


def _init_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = support.init_repo(tmp_path / name)
    (repo / ".gitignore").write_text(".aw/state/\n", encoding="utf-8")
    for sub in ("pending", "executed", "superseded", "not-executed"):
        (repo / ".aw" / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "state").mkdir(parents=True, exist_ok=True)
    return repo


def _log_path(repo: Path, plan_id: str) -> Path:
    return repo / ".aw" / "records" / "meta" / f"{plan_id}.jsonl"


def _read_log_events(repo: Path, plan_id: str) -> List[Dict[str, Any]]:
    raw = _log_path(repo, plan_id).read_text(encoding="utf-8")
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def _child_plan_body(
    plan_id: str,
    *,
    e2_state: str = "performed",
    v1_evidence: str = "  - Observed evidence:\n    ```text\n    line one   \n    line two\t\n    ```",
    v2_evidence: str = "  - Observed evidence: second check ok",
    v2_result: str = "pass",
) -> str:
    return (
        f"# IPD: Child {plan_id}\n\n"
        "## Concern\n\nFinalize record emission.\n\n"
        "## Scope\n\nDemo scope.\n\n"
        "## Goal\n\nRecord op: finalize cleanly.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [x] E-01 First work item\n"
        "  - Depends on: none\n"
        "  - Expected outcome: first item done\n"
        "  - Execution state: performed\n\n"
        "- [x] E-02 Second work item\n"
        "  - Depends on: E-01\n"
        "  - Expected outcome: second item done\n"
        f"  - Execution state: {e2_state}\n\n"
        "## Project conventions discovered (Step 0)\n\nNone.\n\n"
        "## Findings\n\nNone.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. E-01.\n2. E-02.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- None.\n\n"
        "## Required tests / validation\n\n- None.\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\n- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [x] V-01 validates E-01\n"
        "  - Required evidence: paste first output\n"
        f"{v1_evidence}\n"
        "  - Result: pass\n\n"
        "- [x] V-02 validates E-02\n"
        "  - Required evidence: paste second output\n"
        f"{v2_evidence}\n"
        f"  - Result: {v2_result}\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _create_child_plan(
    repo: Path,
    *,
    plan_id: str,
    scope_paths: str = "a_added.py, b_modified.py, c_deleted.py, d_old.py, d_renamed.py",
    body: Optional[str] = None,
    setid: str = "finset",
    order: int = 1,
) -> Path:
    plan_name = f"20261229-{setid}-{order:02d}-{plan_id}-sample.ipd.md"
    return RecordBuilder(repo).materialize(
        "ipd",
        id6=plan_id,
        fields={
            "status": "approved",
            "plan_role": "child",
            "title": f"Child {plan_id}",
            "author": "tester",
            "set": setid,
            "order": order,
            "scope_paths": scope_paths,
            "item_dependencies": "none",
            "priority": "medium",
            "work_kind": "feature",
            "highest_e_allocated": "02",
            "approval": "2026-12-29, recorded via aw ipd set: approved",
        },
        body=body or _child_plan_body(plan_id),
        destination=f"plans/pending/{plan_name}",
        events=[
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "observed_day": "2026-12-29",
                "reviewer": "tester",
                "message": "APPROVE",
            }
        ],
        overwrite=True,
    )


def _create_orchestrator_plan(
    repo: Path,
    *,
    orch_id: str,
    child_id: str,
    setid: str = "orcset",
    include_plan_role: bool = True,
    completed_for_hand_finalize: bool = False,
) -> tuple[Path, Path]:
    child_name = f"20261229-{setid}-01-{child_id}-child.ipd.md"
    child_path = RecordBuilder(repo).materialize(
        "ipd",
        id6=child_id,
        fields={
            "status": "executed",
            "plan_role": "child",
            "title": f"Child {child_id}",
            "author": "tester",
            "set": setid,
            "order": 1,
            "scope_paths": "src/a.py",
            "item_dependencies": "none",
            "priority": "medium",
            "work_kind": "feature",
            "highest_e_allocated": "01",
            "readiness": "go",
        },
        body=(
            f"# IPD: Child {child_id}\n\n"
            "## Goal\n\nChild goal.\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            "- [x] E-01 Child done\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done\n"
            "  - Execution state: performed\n\n"
            "## Validation and cross-check (verify before reporting done)\n\n"
            "- [x] V-01 validates E-01\n"
            "  - Required evidence: check\n"
            "  - Observed evidence: child verified\n"
            "  - Result: pass\n"
        ),
        destination=f"plans/executed/{child_name}",
        overwrite=True,
    )

    date_prefix = "20261229" if include_plan_role else "20260701"
    orch_name = f"{date_prefix}-{setid}-00-{orch_id}-orch.ipd.md"
    orch_fields: Dict[str, Any] = {
        "status": "approved",
        "title": f"Orchestrator {orch_id}",
        "author": "tester",
        "set": setid,
        "order": 0,
        "scope_paths": "grandfathered",
        "item_dependencies": "none",
        "priority": "medium",
        "work_kind": "feature",
        "highest_e_allocated": "01",
        "approval": "2026-12-29, recorded via aw ipd set: approved",
    }
    if include_plan_role:
        orch_fields["plan_role"] = "orchestrator"
    else:
        # Legacy-shaped Order-0 orchestrator predating the Kind cutover (2026-08-02).
        orch_fields["created_day"] = "2026-07-01"

    e_mark = "x" if completed_for_hand_finalize else " "
    e_state = "performed" if completed_for_hand_finalize else "pending"
    v_mark = "x" if completed_for_hand_finalize else " "
    v_ev = f" {child_id} verified executed" if completed_for_hand_finalize else ""
    v_res = "pass" if completed_for_hand_finalize else "pending"

    if include_plan_role:
        orch_body = (
            f"# IPD: Orchestrator {orch_id}\n\n"
            "## Concern\n\nCoordinate set completion.\n\n"
            "## Scope\n\nCoordinate child plans.\n\n"
            "## Goal\n\nOrchestrator goal.\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            f"- [{e_mark}] E-01 CONFIRM {child_id} REACHED executed\n"
            "  - Depends on: none\n"
            f"  - Expected outcome: {child_id} reached executed\n"
            f"  - Execution state: {e_state}\n\n"
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | Child | Depends on |\n"
            "|---|---|---|---|\n"
            f"| 01 | {child_id} | child 01 | none |\n\n"
            "## Completion criteria (the whole Set is done only when)\n\n"
            f"- `{child_id}` is executed.\n\n"
            "## Cross-IPD validation\n\nRun child validation.\n\n"
            "## Deferred / out of scope (with reason)\n\nNone.\n\n"
            "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
            "## Required tests / validation\n\nCore tests pass.\n\n"
            "## Open questions\n\nNone.\n\n"
            "## Validation and cross-check (verify before reporting the Set complete)\n\n"
            f"- [{v_mark}] V-01 validates E-01\n"
            f"  - Required evidence: {child_id} reached executed\n"
            f"  - Observed evidence:{v_ev}\n"
            f"  - Result: {v_res}\n\n"
            "## Approval and execution gate\n\n"
            "- Size assessment: standard\n"
            "- Cohesion rationale: not required\n"
        )
    else:
        orch_body = (
            f"# IPD: Orchestrator {orch_id}\n\n"
            "## Concern\n\nCoordinate set completion.\n\n"
            "## Scope\n\nCoordinate child plans.\n\n"
            "## Goal\n\nOrchestrator goal.\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            f"- [{e_mark}] E-01 CONFIRM {child_id} REACHED executed\n"
            "  - Depends on: none\n"
            f"  - Expected outcome: {child_id} reached executed\n"
            f"  - Execution state: {e_state}\n\n"
            "## Project conventions discovered (Step 0)\n\nNone.\n\n"
            "## Findings\n\nNone.\n\n"
            "## Proposed changes (ordered, validatable)\n\n1. Coordinate children.\n\n"
            "## Child IPDs, sequence, and dependencies\n\n"
            "| Order | Id | Child | Depends on |\n"
            "|---|---|---|---|\n"
            f"| 01 | {child_id} | child 01 | none |\n\n"
            "## Deferred / out of scope (with reason)\n\nNone.\n\n"
            "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
            "## Required tests / validation\n\nCore tests pass.\n\n"
            "## Spec / documentation sync\n\nNone.\n\n"
            "## Open questions\n\nNone.\n\n"
            "## Validation and cross-check (verify before reporting done)\n\n"
            f"- [{v_mark}] V-01 validates E-01\n"
            f"  - Required evidence: {child_id} reached executed\n"
            f"  - Observed evidence:{v_ev}\n"
            f"  - Result: {v_res}\n\n"
            "## Approval and execution gate\n\n"
            "- Size assessment: standard\n"
            "- Cohesion rationale: not required\n"
        )
    orch_path = RecordBuilder(repo).materialize(
        "ipd",
        id6=orch_id,
        fields=orch_fields,
        body=orch_body,
        destination=f"plans/pending/{orch_name}",
        events=[
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "observed_day": "2026-12-29",
                "reviewer": "tester",
                "message": "APPROVE",
            }
        ],
        overwrite=True,
    )
    return orch_path, child_path


# --------------------------------------------------------------------------------------
# AC-01 & AC-02: child finalize with changed_paths, renames, exclusions, items[], digests
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_child_finalize_emits_op_finalize_with_renames_exclusions_uncommitted_evidence_and_no_prose(
    tmp_path: Path,
) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        repo = _init_repo(tmp_path, "child_fin")
        plan_id = "fin001"
        (repo / "b_modified.py").write_text("x = 1\n", encoding="utf-8")
        (repo / "c_deleted.py").write_text("gone = True\n", encoding="utf-8")
        (repo / "d_old.py").write_text(
            "\n".join(f"line_{i} = {i}" for i in range(20)) + "\n",
            encoding="utf-8",
        )
        plan_path = _create_child_plan(repo, plan_id=plan_id)
        _commit_all(repo, "init child plan and files")

        ctx = meta.legacy_context(repo)
        with support.coordinator_role():
            b_res = lifecycle.begin(
                repo, plan_path, "tester", timestamp="2026-12-29T00:00:00Z"
            )
            assert b_res.exit_code == lifecycle.EXIT_OK, b_res.message

            # Make added, modified, deleted, and renamed changes plus an extra out-of-scope file.
            (repo / "a_added.py").write_text("added = 1\n", encoding="utf-8")
            (repo / "b_modified.py").write_text("x = 2\n", encoding="utf-8")
            (repo / "c_deleted.py").unlink()
            subprocess.run(
                ["git", "mv", "d_old.py", "d_renamed.py"], cwd=repo, check=True
            )
            (repo / "z_extra.py").write_text("extra = 1\n", encoding="utf-8")

            # Also commit a note to the plan's own meta log and touch the plan file before finalize
            # to prove BOTH the plan .md and meta/<plan_id>.jsonl are excluded from changed_paths.
            meta.append(
                plan_id,
                [{"op": "note", "message": "mid-execution note"}],
                actor={"tool": "test"},
                project_context=ctx,
            )
            _commit_all(repo, "work changes and meta note")

            # Add an UNCOMMITTED Observed evidence edit carried into the lifecycle commit.
            secret_sentinel = "UNIQUE-UNCOMMITTED-EVIDENCE-SENTINEL-9942"
            uncommitted_v1_block = (
                f"    ```text\n    {secret_sentinel}   \n    passed 42 tests\t\n    ```"
            )
            updated_body = _child_plan_body(
                plan_id,
                v1_evidence="  - Observed evidence:\n" + uncommitted_v1_block,
                v2_evidence="  - Observed evidence: V2-PROSE-SENTINEL-7731",
            )
            plan_text = plan_path.read_text(encoding="utf-8")
            # Preserve two-key YAML front matter while replacing body.
            fm_prefix = plan_text.split("# IPD:", 1)[0]
            plan_path.write_text(fm_prefix + updated_body, encoding="utf-8")

            f_res = lifecycle.finalize(
                repo,
                plan_path,
                "tester",
                "done with all changes",
                apply=True,
                scope_reasons={"z_extra.py": "added helper module"},
                env={},
            )
        assert f_res.exit_code == lifecycle.EXIT_OK, f_res.message

        events = _read_log_events(repo, plan_id)
        fin_evs = [ev for ev in events if ev.get("op") == "finalize"]
        assert len(fin_evs) == 1
        fin_ev = fin_evs[0]

        trans_evs = [
            ev
            for ev in events
            if ev.get("op") == "transition" and ev.get("to") == "executed"
        ]
        assert len(trans_evs) == 1
        assert fin_ev["append"] == trans_evs[0]["append"]
        assert not any(
            ev.get("op") == "set" and "scope_result" in (ev.get("fields") or {})
            for ev in events
        )

        # Verify git-computed changed_paths (sorted, renames with from_path, plan & meta excluded).
        assert fin_ev["changed_paths"] == [
            {"path": "a_added.py", "change": "added"},
            {"path": "b_modified.py", "change": "modified"},
            {"path": "c_deleted.py", "change": "deleted"},
            {"path": "d_renamed.py", "change": "renamed", "from_path": "d_old.py"},
            {"path": "z_extra.py", "change": "added"},
        ]
        assert fin_ev["scope_result"] == "exceeded"
        assert fin_ev["out_of_scope_paths"] == [
            {"path": "z_extra.py", "reason": "added helper module"}
        ]
        assert fin_ev["widened_paths"] == []
        assert fin_ev["turns"] == []

        # Verify body-ordered closed-key items[] and exact digests of uncommitted edits.
        items = fin_ev["items"]
        assert [it["item_id"] for it in items] == ["E-01", "E-02", "V-01", "V-02"]
        assert set(items[0].keys()) == {"item_id", "item_kind", "execution_state"}
        assert items[0] == {
            "item_id": "E-01",
            "item_kind": "execution",
            "execution_state": "performed",
        }
        assert set(items[1].keys()) == {"item_id", "item_kind", "execution_state"}
        assert items[1] == {
            "item_id": "E-02",
            "item_kind": "execution",
            "execution_state": "performed",
        }

        expected_v1_digest = meta.observed_evidence_digest(uncommitted_v1_block)
        expected_v2_digest = meta.observed_evidence_digest("V2-PROSE-SENTINEL-7731")
        assert expected_v1_digest is not None and len(expected_v1_digest) == 64
        assert expected_v2_digest is not None and len(expected_v2_digest) == 64

        assert set(items[2].keys()) == {
            "item_id",
            "item_kind",
            "validates",
            "result",
            "verification",
        }
        assert items[2] == {
            "item_id": "V-01",
            "item_kind": "validation",
            "validates": ["E-01"],
            "result": "pass",
            "verification": {
                "evidence_present": True,
                "evidence_digest": expected_v1_digest,
                "verifier_verdict": "not-checked",
                "decided_by": "human",
                "decision": "verified",
            },
        }
        assert items[3] == {
            "item_id": "V-02",
            "item_kind": "validation",
            "validates": ["E-02"],
            "result": "pass",
            "verification": {
                "evidence_present": True,
                "evidence_digest": expected_v2_digest,
                "verifier_verdict": "not-checked",
                "decided_by": "human",
                "decision": "verified",
            },
        }

        # Zero Observed evidence prose in the JSONL log (R-02, R-12, AC-02, AC-09).
        raw_log = _log_path(repo, plan_id).read_text(encoding="utf-8")
        assert secret_sentinel not in raw_log
        assert "V2-PROSE-SENTINEL-7731" not in raw_log
        assert "passed 42 tests" not in raw_log

        # SQLite cache query helpers project changed_paths and plan_items cleanly.
        cp_rows = meta.query_changed_paths(path="d_renamed.py", project_context=ctx)
        assert len(cp_rows) == 1
        assert cp_rows[0]["id6"] == plan_id
        assert cp_rows[0]["change"] == "renamed"
        assert cp_rows[0]["from_path"] == "d_old.py"
        assert cp_rows[0]["in_scope"] == 1

        pi_rows = meta.query_plan_items(id6=plan_id, project_context=ctx)
        assert [r["item_id"] for r in pi_rows] == ["E-01", "E-02", "V-01", "V-02"]
        assert all(r["source"] == "finalize" for r in pi_rows)
    finally:
        lifecycle.clear_checkout_control_root_cache()


# --------------------------------------------------------------------------------------
# AC-01 (OQ-29): hand-finalized orchestrator emits op: finalize; retire_orchestrator does not
# --------------------------------------------------------------------------------------


def test_hand_finalized_orchestrator_emits_op_finalize(tmp_path: Path) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        repo = _init_repo(tmp_path, "hand_orch")
        from agent_workflows import coverage_record as cov_rec

        orch_path, _child_path = _create_orchestrator_plan(
            repo,
            orch_id="orc101",
            child_id="chd101",
            setid="hndset",
            include_plan_role=True,
            completed_for_hand_finalize=True,
        )
        cov_res = cov_rec.write(
            orch_path,
            "pass",
            quotes=[],
            model="claude-opus-4-6",
            tool="aw ipd coverage",
            commit=False,
            repo=repo,
        )
        assert cov_res.written is True, cov_res.detail
        _commit_all(repo, "init orchestrator")

        with support.coordinator_role():
            b_res = lifecycle.begin(
                repo, orch_path, "tester", timestamp="2026-12-29T00:00:00Z"
            )
            assert b_res.exit_code == lifecycle.EXIT_OK, b_res.message

            f_res = lifecycle.finalize(
                repo,
                orch_path,
                "tester",
                "hand finalized orchestrator",
                apply=True,
                env={},
            )
        assert f_res.exit_code == lifecycle.EXIT_OK, f_res.message

        events = _read_log_events(repo, "orc101")
        fin_evs = [ev for ev in events if ev.get("op") == "finalize"]
        assert len(fin_evs) == 1
        trans_evs = [
            ev
            for ev in events
            if ev.get("op") == "transition" and ev.get("to") == "executed"
        ]
        assert len(trans_evs) == 1
        assert fin_evs[0]["append"] == trans_evs[0]["append"]
        assert fin_evs[0]["changed_paths"] == []
        assert fin_evs[0]["scope_result"] == "within"
        assert fin_evs[0]["turns"] == []
        assert [it["item_id"] for it in fin_evs[0]["items"]] == ["E-01", "V-01"]
    finally:
        lifecycle.clear_checkout_control_root_cache()


@pytest.mark.parametrize(
    "include_plan_role,orch_id,child_id,setid",
    [
        (True, "orc201", "chd201", "ret1"),
        (False, "orc202", "chd202", "ret2"),
    ],
    ids=["explicit-orchestrator-role", "absent-plan-role-order-0"],
)
def test_retire_orchestrator_emits_transition_with_path_and_no_op_finalize(
    tmp_path: Path,
    include_plan_role: bool,
    orch_id: str,
    child_id: str,
    setid: str,
) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        repo = _init_repo(tmp_path, f"retire_{setid}")
        orch_path, _child_path = _create_orchestrator_plan(
            repo,
            orch_id=orch_id,
            child_id=child_id,
            setid=setid,
            include_plan_role=include_plan_role,
            completed_for_hand_finalize=False,
        )
        _commit_all(repo, "init rollup orchestrator")

        res = lifecycle.retire_orchestrator(
            repo,
            orch_path,
            actor="aw agy run model=claude-opus-4-6",
            setid=setid,
            run_id="run-20261229T000000Z-1",
            apply=True,
            env={},
        )
        if include_plan_role:
            assert res.exit_code == lifecycle.EXIT_OK, res.message
        else:
            # Post-transition lint flags IPD-M101 when Kind is absent, but retire_orchestrator
            # accepts absent plan_role + order 0 as an orchestrator and commits the rollup transition.
            assert res.commit is not None, res.message
            assert lifecycle.ROLLUP_REFUSED_NOT_ORCHESTRATOR not in res.findings
            assert (
                repo / ".aw" / "records" / "plans" / "executed" / orch_path.name
            ).is_file()

        events = _read_log_events(repo, orch_id)
        assert not any(ev.get("op") == "finalize" for ev in events)
        trans_evs = [
            ev
            for ev in events
            if ev.get("op") == "transition" and ev.get("to") == "executed"
        ]
        assert len(trans_evs) == 1
        assert trans_evs[0].get("path") == f"plans/executed/{orch_path.name}"

        ctx = meta.legacy_context(repo)
        assert meta.query_changed_paths(id6=orch_id, project_context=ctx) == []
        pi_rows = meta.query_plan_items(id6=orch_id, project_context=ctx)
        assert pi_rows and all(r["source"] == "body" for r in pi_rows)
    finally:
        lifecycle.clear_checkout_control_root_cache()


# --------------------------------------------------------------------------------------
# AC-01 (R-02): missing begin receipt or invalid/missing base commit refuses finalize
# --------------------------------------------------------------------------------------


def test_missing_receipt_refuses_finalize_without_partial_event(tmp_path: Path) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        repo = _init_repo(tmp_path, "no_rcpt")
        plan_id = "norcp1"
        plan_path = _create_child_plan(repo, plan_id=plan_id, scope_paths="src/a.py")
        (repo / "src").mkdir(parents=True)
        (repo / "src" / "a.py").write_text("v1\n", encoding="utf-8")
        # Set cutover date prior to plan date so missing receipt is refused.
        cfg_dir = repo / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps({"cutovers": {"ipd_begin_receipt": "2026-01-01"}}),
            encoding="utf-8",
        )
        _commit_all(repo, "init without begin receipt")
        log_before = _sha256(_log_path(repo, plan_id))

        with support.coordinator_role():
            res = lifecycle.finalize(
                repo, plan_path, "tester", "should refuse", apply=True, env={}
            )
        assert res.exit_code == lifecycle.EXIT_FINDINGS
        assert plan_path.is_file()
        assert _sha256(_log_path(repo, plan_id)) == log_before
        assert not any(
            ev.get("op") == "finalize" for ev in _read_log_events(repo, plan_id)
        )
    finally:
        lifecycle.clear_checkout_control_root_cache()


@pytest.mark.parametrize(
    "bad_base",
    [
        "deadbeef" * 5,
        "",
        "unversioned",
        "not-a-valid-ref-at-all",
    ],
    ids=["missing-sha", "empty", "unversioned", "bogus-ref"],
)
def test_invalid_or_missing_base_commit_refuses_finalize_fail_closed(
    tmp_path: Path, bad_base: str
) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        repo = _init_repo(tmp_path, "bad_base")
        plan_id = "badbs1"
        plan_path = _create_child_plan(repo, plan_id=plan_id, scope_paths="src/a.py")
        (repo / "src").mkdir(parents=True)
        (repo / "src" / "a.py").write_text("v1\n", encoding="utf-8")
        _commit_all(repo, "init")

        with support.coordinator_role():
            b_res = lifecycle.begin(
                repo, plan_path, "tester", timestamp="2026-12-29T00:00:00Z"
            )
            assert b_res.exit_code == lifecycle.EXIT_OK, b_res.message

            # Tamper the receipt's base_head with an invalid/unresolvable commit.
            rcpt_path = lifecycle.receipt_path_for(repo, plan_id)
            rcpt_data = json.loads(rcpt_path.read_text(encoding="utf-8"))
            rcpt_data["base_head"] = bad_base
            rcpt_path.write_text(json.dumps(rcpt_data, indent=2), encoding="utf-8")

            log_before = _sha256(_log_path(repo, plan_id))
            head_before = _git(repo, "rev-parse", "HEAD")

            f_res = lifecycle.finalize(
                repo, plan_path, "tester", "should refuse bad base", apply=True, env={}
            )
        assert f_res.exit_code == lifecycle.EXIT_CANNOT_RUN, f_res.message
        assert "finalize_changed_paths" not in f_res.evidence
        assert plan_path.is_file()
        assert _sha256(_log_path(repo, plan_id)) == log_before
        assert _git(repo, "rev-parse", "HEAD") == head_before
        assert not any(
            ev.get("op") == "finalize" for ev in _read_log_events(repo, plan_id)
        )
    finally:
        lifecycle.clear_checkout_control_root_cache()


# --------------------------------------------------------------------------------------
# AC-02 & R-11: CLI verification flags, invalid-value refusal, absent evidence, command surface
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "verdict,decided_by,decision",
    [
        ("agrees", "verifier", "verified"),
        ("disagrees", "driver", "refused"),
        ("unrecognized", "driver", "accepted-with-override"),
    ],
    ids=["verifier-agrees", "driver-refused", "unrecognized-override"],
)
def test_cli_verification_flags_propagate_to_op_finalize(
    tmp_path: Path, verdict: str, decided_by: str, decision: str
) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        repo = _init_repo(tmp_path, f"vflags_{verdict}")
        plan_id = "vflg01"
        (repo / "mod.py").write_text("v = 1\n", encoding="utf-8")
        plan_path = _create_child_plan(repo, plan_id=plan_id, scope_paths="mod.py")
        _commit_all(repo, "init")

        with support.coordinator_role():
            b_res = lifecycle.begin(
                repo, plan_path, "tester", timestamp="2026-12-29T00:00:00Z"
            )
            assert b_res.exit_code == lifecycle.EXIT_OK, b_res.message

            (repo / "mod.py").write_text("v = 2\n", encoding="utf-8")
            _commit_all(repo, "edit mod.py")

            rc = cli.main(
                [
                    "ipd",
                    "finalize",
                    plan_id,
                    "--actor",
                    "aw agy run model=claude-opus-4-6",
                    "-m",
                    "verified by driver",
                    "--verifier-verdict",
                    verdict,
                    "--decided-by",
                    decided_by,
                    "--decision",
                    decision,
                    "--apply",
                    "--dir",
                    str(repo),
                ]
            )
        assert rc == 0

        events = _read_log_events(repo, plan_id)
        fin_ev = next(ev for ev in events if ev.get("op") == "finalize")
        v_items = [it for it in fin_ev["items"] if it["item_kind"] == "validation"]
        assert len(v_items) == 2
        for vi in v_items:
            assert vi["verification"]["verifier_verdict"] == verdict
            assert vi["verification"]["decided_by"] == decided_by
            assert vi["verification"]["decision"] == decision
    finally:
        lifecycle.clear_checkout_control_root_cache()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"verifier_verdict": "bogus"},
        {"decided_by": "robot"},
        {"decision": "maybe"},
    ],
    ids=["invalid-verifier-verdict", "invalid-decided-by", "invalid-decision"],
)
def test_invalid_verification_args_refuse_exit_2_before_mutation(
    tmp_path: Path, kwargs: Dict[str, str]
) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        repo = _init_repo(tmp_path, "bad_vargs")
        plan_id = "badv01"
        (repo / "mod.py").write_text("v = 1\n", encoding="utf-8")
        plan_path = _create_child_plan(repo, plan_id=plan_id, scope_paths="mod.py")
        _commit_all(repo, "init")

        with support.coordinator_role():
            b_res = lifecycle.begin(
                repo, plan_path, "tester", timestamp="2026-12-29T00:00:00Z"
            )
            assert b_res.exit_code == lifecycle.EXIT_OK, b_res.message

            (repo / "mod.py").write_text("v = 2\n", encoding="utf-8")
            _commit_all(repo, "edit mod.py")

            plan_before = _sha256(plan_path)
            log_before = _sha256(_log_path(repo, plan_id))
            head_before = _git(repo, "rev-parse", "HEAD")

            res = lifecycle.finalize(
                repo,
                plan_path,
                "tester",
                "should refuse invalid verification arg",
                apply=True,
                env={},
                **kwargs,
            )
        assert res.exit_code == lifecycle.EXIT_CANNOT_RUN
        assert plan_path.is_file()
        assert _sha256(plan_path) == plan_before
        assert _sha256(_log_path(repo, plan_id)) == log_before
        assert _git(repo, "rev-parse", "HEAD") == head_before
        assert lifecycle.receipt_path_for(repo, plan_id).is_file()
    finally:
        lifecycle.clear_checkout_control_root_cache()


def test_cli_invalid_verification_flag_exits_2_and_command_surface_declares_flags(
    capsys: pytest.CaptureFixture[str],
) -> None:
    parser = cli._build_parser()
    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(
            [
                "ipd",
                "finalize",
                "abc123",
                "--actor",
                "tester",
                "-m",
                "msg",
                "--verifier-verdict",
                "not-a-choice",
            ]
        )
    assert exc_info.value.code == 2
    capsys.readouterr()

    decl = next(
        d for d in command_surface.get_all_declarations() if d.command == "ipd finalize"
    )
    assert "--verifier-verdict" in decl.legacy_flags
    assert "--decided-by" in decl.legacy_flags
    assert "--decision" in decl.legacy_flags


@pytest.mark.core
def test_absent_observed_evidence_sets_evidence_present_false_and_digest_null() -> None:
    plan_text = _child_plan_body(
        "absev1",
        v1_evidence="  - Observed evidence: present output",
        v2_evidence="  - Observed evidence:",
        v2_result="pending",
    )
    evidence: Dict[str, Any] = {
        "finalize_changed_paths": [{"path": "mod.py", "change": "modified"}],
        "scope_reconciliation": {"reasons": {}, "widened_paths": []},
    }
    _ns, extra_events = lifecycle._build_finalize_transition_inputs(
        "tester",
        "finalize with absent evidence",
        evidence,
        plan_text=plan_text,
    )
    assert extra_events is not None and len(extra_events) == 1
    fin_ev = extra_events[0]
    assert fin_ev["op"] == "finalize"
    by_id = {it["item_id"]: it for it in fin_ev["items"]}
    assert by_id["V-01"]["verification"]["evidence_present"] is True
    assert by_id["V-01"]["verification"][
        "evidence_digest"
    ] == meta.observed_evidence_digest("present output")
    assert by_id["V-02"]["verification"]["evidence_present"] is False
    assert by_id["V-02"]["verification"]["evidence_digest"] is None
    assert by_id["V-02"]["verification"]["verifier_verdict"] == "not-checked"
    assert by_id["V-02"]["verification"]["decided_by"] == "human"
    assert by_id["V-02"]["verification"]["decision"] == "verified"


# --------------------------------------------------------------------------------------
# AC-09 (R-12): leak-sanitizer and unsafe-path checks reject tainted --scope-reason
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "tainted_reason",
    [
        "copied from /" + "home/alice/private_notes.txt",
        "debugged in session " + "ses_" + "0" * 20,
    ],
    ids=["absolute-path-in-reason", "session-id-leak-in-reason"],
)
def test_tainted_scope_reason_rejected_and_rolled_back(
    tmp_path: Path, tainted_reason: str
) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        repo = _init_repo(tmp_path, "tainted_reason")
        plan_id = "tnt001"
        (repo / "mod.py").write_text("v = 1\n", encoding="utf-8")
        plan_path = _create_child_plan(repo, plan_id=plan_id, scope_paths="mod.py")
        _commit_all(repo, "init")

        with support.coordinator_role():
            b_res = lifecycle.begin(
                repo, plan_path, "tester", timestamp="2026-12-29T00:00:00Z"
            )
            assert b_res.exit_code == lifecycle.EXIT_OK, b_res.message

            (repo / "mod.py").write_text("v = 2\n", encoding="utf-8")
            (repo / "extra.py").write_text("e = 1\n", encoding="utf-8")
            _commit_all(repo, "edit mod and extra")

            plan_before = _sha256(plan_path)
            log_before = _sha256(_log_path(repo, plan_id))
            head_before = _git(repo, "rev-parse", "HEAD")

            f_res = lifecycle.finalize(
                repo,
                plan_path,
                "tester",
                "finalize with tainted reason",
                apply=True,
                scope_reasons={"extra.py": tainted_reason},
                env={},
            )
        assert f_res.exit_code != lifecycle.EXIT_OK
        assert plan_path.is_file()
        assert _sha256(plan_path) == plan_before
        assert _sha256(_log_path(repo, plan_id)) == log_before
        assert _git(repo, "rev-parse", "HEAD") == head_before
        assert not any(
            ev.get("op") == "finalize" for ev in _read_log_events(repo, plan_id)
        )
    finally:
        lifecycle.clear_checkout_control_root_cache()


# --------------------------------------------------------------------------------------
# AC-01 & R-09: executed_transition_gate accepts staged op: finalize commits
# --------------------------------------------------------------------------------------


def test_executed_transition_gate_accepts_live_op_finalize_pre_commit_hook(
    tmp_path: Path,
) -> None:
    lifecycle.clear_checkout_control_root_cache()
    try:
        repo = _init_repo(tmp_path, "hook_e2e")
        plan_id = "hok001"
        (repo / "mod.py").write_text("v = 1\n", encoding="utf-8")
        plan_path = _create_child_plan(repo, plan_id=plan_id, scope_paths="mod.py")
        _commit_all(repo, "init")

        # Install real git pre-commit hook running executed_transition_gate against this checkout.
        repo_src = Path(__file__).resolve().parents[1]
        hook_path = repo / ".git" / "hooks" / "pre-commit"
        hook_path.write_text(
            f"#!/bin/sh\n"
            f'PYTHONPATH="{repo_src}" "{sys.executable}" -m agent_workflows ipd-executed-gate\n',
            encoding="utf-8",
        )
        hook_path.chmod(hook_path.stat().st_mode | stat.S_IEXEC)

        with support.coordinator_role():
            b_res = lifecycle.begin(
                repo, plan_path, "tester", timestamp="2026-12-29T00:00:00Z"
            )
            assert b_res.exit_code == lifecycle.EXIT_OK, b_res.message

            (repo / "mod.py").write_text("v = 2\n", encoding="utf-8")
            _commit_all(repo, "edit mod.py")

            f_res = lifecycle.finalize(
                repo,
                plan_path,
                "tester",
                "finalize through live executed_transition_gate hook",
                apply=True,
                env={},
            )
        assert f_res.exit_code == lifecycle.EXIT_OK, f_res.message
        assert (
            repo / ".aw" / "records" / "plans" / "executed" / plan_path.name
        ).is_file()
        events = _read_log_events(repo, plan_id)
        assert any(ev.get("op") == "finalize" for ev in events)
    finally:
        lifecycle.clear_checkout_control_root_cache()


def test_executed_transition_gate_check_accepts_staged_op_finalize_directly(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path, "hook_direct")
    plan_id = "hok002"
    plan_path = _create_child_plan(repo, plan_id=plan_id, scope_paths="mod.py")
    _commit_all(repo, "init")

    ctx = meta.legacy_context(repo)
    dest_rel = f"plans/executed/{plan_path.name}"
    meta.append(
        plan_id,
        [
            {
                "op": "transition",
                "from": "approved",
                "to": "executed",
                "path": dest_rel,
                "message": "direct staged finalize",
            },
            {"op": "unset", "fields": ["approval"]},
            {
                "op": "finalize",
                "changed_paths": [{"path": "mod.py", "change": "modified"}],
                "scope_result": "within",
                "out_of_scope_paths": [],
                "widened_paths": [],
                "items": [
                    {
                        "item_id": "E-01",
                        "item_kind": "execution",
                        "execution_state": "performed",
                    }
                ],
                "turns": [],
            },
        ],
        actor={"tool": "aw ipd finalize"},
        project_context=ctx,
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    rc, msgs = executed_transition_gate.check(repo)
    assert rc == 0, msgs
    assert msgs == []


# --------------------------------------------------------------------------------------
# Direct helper coverage: _collect_prior_turn_seqs (no index.db) & C* copy handling
# --------------------------------------------------------------------------------------


@pytest.mark.core
def test_collect_prior_turn_seqs_reads_jsonl_directly_without_index_db(
    tmp_path: Path,
) -> None:
    log_file = tmp_path / "trn001.jsonl"
    lines = [
        json.dumps(
            {"seq": 0, "append": 0, "op": "create", "path": "plans/pending/a.ipd.md"}
        ),
        json.dumps({"seq": 5, "append": 2, "op": "turn"}),
        json.dumps({"seq": 2, "append": 1, "op": "turn"}),
        json.dumps({"seq": 3, "append": 1, "op": "note", "message": "hi"}),
        json.dumps({"seq": 5, "append": 2, "op": "turn"}),
    ]
    log_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    assert lifecycle._collect_prior_turn_seqs(log_file) == [2, 5]
    assert lifecycle._collect_prior_turn_seqs(tmp_path / "missing.jsonl") == []
    assert lifecycle._collect_prior_turn_seqs(None) == []
    assert not (tmp_path / "index.db").exists()


@pytest.mark.core
def test_compute_finalize_changed_paths_handles_copy_records_and_meta_log_exclusion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _init_repo(tmp_path, "cp_parse")
    (repo / "init.txt").write_text("hello\n", encoding="utf-8")
    base = _commit_all(repo, "init")

    plan_id = "cph001"
    plan_rel = f".aw/records/plans/pending/20261229-demo-01-{plan_id}-sample.ipd.md"
    exec_rel = f".aw/records/plans/executed/20261229-demo-01-{plan_id}-sample.ipd.md"
    meta_rel = f".aw/records/meta/{plan_id}.jsonl"

    synthetic_z = (
        f"C100\0src/orig.py\0src/copied.py\0"
        f"T\0src/link.py\0"
        f"R100\0{plan_rel}\0{exec_rel}\0"
        f"R100\0{meta_rel}\0other/moved.jsonl\0"
        f"M\0{meta_rel}\0"
        f"A\0src/new.py\0"
    )
    orig_git = lifecycle._git

    def _fake_git(r: Path, args: List[str], *, env=None):
        if "diff" in args and "-z" in args:
            return 0, synthetic_z, ""
        return orig_git(r, args, env=env)

    monkeypatch.setattr(lifecycle, "_git", _fake_git)

    cp, err = lifecycle._compute_finalize_changed_paths(
        repo,
        base,
        plan_rel=plan_rel,
        plan_id=plan_id,
        exclude_paths={plan_rel, exec_rel},
    )
    assert err is None
    assert cp == [
        {"path": "src/copied.py", "change": "added"},
        {"path": "src/link.py", "change": "modified"},
        {"path": "src/new.py", "change": "added"},
    ]
