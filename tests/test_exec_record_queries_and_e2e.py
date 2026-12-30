"""End-to-end behavioral tests for clone-safe execution-record queries and Set execrecord.

Covers specification ``34yef-mak44`` R-07, R-08, and R-11 (AC-03, AC-08, AC-10) for IPD
``87fux-now67``:
- Real ``git clone --depth 1`` shallow-clone queries on ``aw find`` (``--changed-path``,
  ``--item-decision``, ``--verifier-verdict``) and ``aw show <id6> --with-runs`` with zero local
  ``.aw/records/runs/`` files and no pre-existing ``.aw/state/index.db``.
- Reopen (``--allow-terminal-reopen``) plus re-finalize retention of multi-finalize
  ``changed_paths`` while updating ``plan_items`` and ``scope_result``, and post-finalize evidence
  tamper detection via ``aw check meta`` (``evidence-changed-after-finalize``).
- ``aw runs analyze`` non-regression alongside populated ``changed_paths`` and ``plan_items`` tables.
- ``aw find --help`` and ``aw ipd finalize --help`` documentation of the new flags.
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pytest

from agent_workflows import agent_schema
from agent_workflows import artifact_meta as meta
from agent_workflows import cli
from agent_workflows import ipd_lifecycle as lifecycle
from agent_workflows import meta_cli
from tests import support
from tests.record_builder import RecordBuilder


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


def _run_cli(repo: Path, argv: List[str]) -> Tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main([*argv, "--dir", str(repo)])
    return rc, out.getvalue(), err.getvalue()


def _run_help(argv: List[str]) -> Tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    rc = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            rc = int(exc.code) if isinstance(exc.code, int) else 0
    return rc, out.getvalue(), err.getvalue()


def _parse_agent_jsonl(stdout: str) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        errs = agent_schema.validate_agent_record(rec)
        assert errs == [], f"invalid aw.agent/v1 record {rec!r}: {errs}"
        records.append(rec)
    assert records, "expected at least one aw.agent/v1 JSONL record"
    return records


def _init_repo(tmp_path: Path, name: str = "origin_repo") -> Path:
    repo = support.init_repo(tmp_path / name)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/records/runs/\n", encoding="utf-8"
    )
    (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "config" / "project.json").write_text(
        json.dumps({"metadata_schema": 2}, indent=2) + "\n", encoding="utf-8"
    )
    for sub in ("pending", "executed", "superseded", "not-executed"):
        (repo / ".aw" / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    for sub in ("approved", "to-review"):
        (repo / ".aw" / "records" / "specs" / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "state").mkdir(parents=True, exist_ok=True)
    return repo


def _plan_body(
    plan_id: str,
    *,
    v1_evidence: str = "first validation command passed: 4 passed in 0.10s",
    v2_evidence: str = "second validation command passed: 2 passed in 0.05s",
) -> str:
    return (
        f"# IPD: Plan {plan_id}\n\n"
        "## Concern\n\nTracked finalize execution record queries.\n\n"
        "## Scope\n\nDemo scope.\n\n"
        "## Goal\n\nVerify clone-safe execution-record queries.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [x] E-01 First step\n"
        "  - Depends on: none\n"
        "  - Expected outcome: first file updated\n"
        "  - Execution state: performed\n\n"
        "- [x] E-02 Second step\n"
        "  - Depends on: E-01\n"
        "  - Expected outcome: second file updated\n"
        "  - Execution state: performed\n\n"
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
        f"  - Observed evidence: {v1_evidence}\n"
        "  - Result: pass\n\n"
        "- [x] V-02 validates E-02\n"
        "  - Required evidence: paste second output\n"
        f"  - Observed evidence: {v2_evidence}\n"
        "  - Result: pass\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )


def _create_approved_plan(
    repo: Path,
    *,
    plan_id: str,
    scope_paths: str,
    setid: str = "qset",
    order: int = 1,
    body: Optional[str] = None,
) -> Path:
    plan_name = f"20261229-{setid}-{order:02d}-{plan_id}-sample.ipd.md"
    reviews_dir = repo / ".aw" / "records" / "reviews"
    reviews_dir.mkdir(parents=True, exist_ok=True)
    review_name = f"20261229-{setid}-{order:02d}-{plan_id}-plan-review.review.md"
    (reviews_dir / review_name).write_text(
        f"# Plan Review: {plan_id}\n\n## Round 1\n\n- Verdict: APPROVE\n",
        encoding="utf-8",
    )
    return RecordBuilder(repo).materialize(
        "ipd",
        id6=plan_id,
        fields={
            "status": "approved",
            "plan_role": "child",
            "title": f"Plan {plan_id}",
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
        body=body or _plan_body(plan_id),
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


def _create_spec(repo: Path, spec_id: str) -> Path:
    spec_name = f"20261229-qspec-01-{spec_id}-sample.spec.md"
    return RecordBuilder(repo).materialize(
        "spec",
        id6=spec_id,
        fields={
            "status": "approved",
            "title": f"Spec {spec_id}",
            "author": "tester",
            "set": "qspec",
            "order": 1,
            "priority": "medium",
            "work_kind": "feature",
        },
        body=f"# Spec: {spec_id}\n\nSample approved specification.\n",
        destination=f"specs/approved/{spec_name}",
        overwrite=True,
    )


def _build_populated_repo(tmp_path: Path) -> Tuple[Path, str, str, str]:
    """Create a git repo with two finalized plans (rename + refused verdict) and one spec."""
    repo = _init_repo(tmp_path, "origin_repo")
    src = repo / "src"
    src.mkdir(parents=True, exist_ok=True)
    # Give old_name.py enough stable lines so git diff -M reliably detects the rename.
    rename_content = (
        "\n".join(f"CONST_{i} = 'stable-module-line-{i}'" for i in range(1, 25)) + "\n"
    )
    (src / "old_name.py").write_text(rename_content, encoding="utf-8")
    (src / "shared.py").write_text("VALUE = 1\n", encoding="utf-8")
    (src / "other.py").write_text("OTHER = 1\n", encoding="utf-8")

    plan_a_id = "11bab-bob22"
    plan_b_id = "22cac-dod33"
    spec_id = "33faf-geg44"

    plan_a = _create_approved_plan(
        repo,
        plan_id=plan_a_id,
        scope_paths="src/old_name.py, src/new_name.py, src/shared.py",
        order=1,
    )
    plan_b = _create_approved_plan(
        repo,
        plan_id=plan_b_id,
        scope_paths="src/shared.py, src/other.py",
        order=2,
    )
    _create_spec(repo, spec_id)
    _commit_all(repo, "initial repo with approved plans and spec")

    # Execute and finalize Plan A: rename src/old_name.py -> src/new_name.py, modify src/shared.py,
    # and add an out-of-scope file src/extra.py with a scope reason.
    res_ba = lifecycle.begin(
        repo,
        plan_a,
        "codex/test-model",
        timestamp="2026-12-29T00:00:00Z",
        env={},
    )
    assert res_ba.exit_code == lifecycle.EXIT_OK, res_ba.message
    (src / "old_name.py").rename(src / "new_name.py")
    (src / "shared.py").write_text("VALUE = 2\n", encoding="utf-8")
    (src / "extra.py").write_text("EXTRA = True\n", encoding="utf-8")
    _commit_all(repo, "plan A product edits with rename and extra file")
    res_fa = lifecycle.finalize(
        repo,
        plan_a,
        "codex/test-model",
        "finalize plan A with rename",
        apply=True,
        scope_reasons={"src/extra.py": "required helper for rename wiring"},
        verifier_verdict="agrees",
        decided_by="verifier",
        decision="verified",
        env={},
    )
    assert res_fa.exit_code == lifecycle.EXIT_OK, res_fa.message

    # Execute and finalize Plan B: modify src/shared.py and src/other.py, finalized with
    # verifier_verdict=disagrees and decision=refused.
    res_bb = lifecycle.begin(
        repo,
        plan_b,
        "codex/test-model",
        timestamp="2026-12-29T00:01:00Z",
        env={},
    )
    assert res_bb.exit_code == lifecycle.EXIT_OK, res_bb.message
    (src / "shared.py").write_text("VALUE = 3\n", encoding="utf-8")
    (src / "other.py").write_text("OTHER = 2\n", encoding="utf-8")
    _commit_all(repo, "plan B product edits")
    res_fb = lifecycle.finalize(
        repo,
        plan_b,
        "codex/test-model",
        "finalize plan B with refused decision",
        apply=True,
        verifier_verdict="disagrees",
        decided_by="driver",
        decision="refused",
        env={},
    )
    assert res_fb.exit_code == lifecycle.EXIT_OK, res_fb.message

    return repo, plan_a_id, plan_b_id, spec_id


def _shallow_clone(origin_repo: Path, dst: Path) -> Path:
    subprocess.run(
        ["git", "clone", "--depth", "1", "--no-local", str(origin_repo), str(dst)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert _git(dst, "rev-list", "--count", "HEAD") == "1"
    assert not (dst / ".aw" / "records" / "runs").exists()
    assert not (dst / ".aw" / "state" / "index.db").exists()
    return dst


def test_shallow_clone_find_queries_and_show_with_runs(tmp_path: Path) -> None:
    origin_repo, plan_a_id, plan_b_id, _spec_id = _build_populated_repo(tmp_path)
    clone = _shallow_clone(origin_repo, tmp_path / "shallow_clone")

    # 1. --changed-path on post-rename path (including ./ and backslash normalization)
    rc_j, out_j, _ = _run_cli(
        clone, ["find", "plans", "--changed-path", ".\\src\\new_name.py", "--json"]
    )
    assert rc_j == 0
    payload_j = json.loads(out_j)["data"]
    assert payload_j["count"] == 1
    assert payload_j["filters"]["changed_path"] == "src/new_name.py"
    assert len(payload_j["items"]) == 1
    item_a = payload_j["items"][0]
    assert item_a["id6"] == plan_a_id
    assert len(item_a["matched_changed_paths"]) == 1
    cp_rec = item_a["matched_changed_paths"][0]
    assert cp_rec["path"] == "src/new_name.py"
    assert cp_rec["change"] == "renamed"
    assert cp_rec["from_path"] == "src/old_name.py"
    assert cp_rec["in_scope"] is True
    assert isinstance(cp_rec["finalize_seq"], int)
    assert len(payload_j["changed_paths_matches"]) == 1
    assert payload_j["changed_paths_matches"][0]["id6"] == plan_a_id

    # Same query in --agent, human, and --paths modes on the shallow clone
    rc_a, out_a, _ = _run_cli(
        clone, ["find", "plans", "--changed-path", "src/new_name.py", "--agent"]
    )
    assert rc_a == 0
    recs_a = _parse_agent_jsonl(out_a)
    items_a = [r for r in recs_a if r["kind"] == "item"]
    summary_a = [r for r in recs_a if r["kind"] == "summary"][0]
    assert summary_a["total"] == 1 and summary_a["emitted"] == 1
    assert len(items_a) == 1
    assert items_a[0]["id6"] == plan_a_id
    assert items_a[0]["matched_changed_paths"][0]["change"] == "renamed"
    assert items_a[0]["matched_changed_paths"][0]["from_path"] == "src/old_name.py"

    rc_h, out_h, _ = _run_cli(
        clone, ["find", "plans", "--changed-path", "src/new_name.py"]
    )
    assert rc_h == 0
    assert plan_a_id in out_h
    assert "renamed" in out_h
    assert "src/old_name.py" in out_h
    assert "in_scope" in out_h

    rc_p, out_p, _ = _run_cli(
        clone, ["find", "plans", "--changed-path", "src/new_name.py", "--paths"]
    )
    assert rc_p == 0
    paths_p = [ln for ln in out_p.splitlines() if ln.strip()]
    assert len(paths_p) == 1
    assert plan_a_id in paths_p[0]

    # 2. --item-decision refused and --verifier-verdict disagrees
    rc_dec, out_dec, _ = _run_cli(
        clone, ["find", "plans", "--item-decision", "refused", "--json"]
    )
    assert rc_dec == 0
    data_dec = json.loads(out_dec)["data"]
    assert data_dec["count"] == 1
    assert data_dec["items"][0]["id6"] == plan_b_id
    matched_pis = data_dec["items"][0]["matched_plan_items"]
    assert [pi["item_id"] for pi in matched_pis] == ["V-01", "V-02"]
    assert all(pi["decision"] == "refused" for pi in matched_pis)
    assert all(pi["verifier_verdict"] == "disagrees" for pi in matched_pis)
    assert all(pi["decided_by"] == "driver" for pi in matched_pis)
    assert all(pi["source"] == "finalize" for pi in matched_pis)
    assert len(data_dec["plan_items_matches"]) == 2

    rc_dec_h, out_dec_h, _ = _run_cli(
        clone, ["find", "plans", "--item-decision", "refused"]
    )
    assert rc_dec_h == 0
    assert plan_b_id in out_dec_h
    assert "V-01" in out_dec_h
    assert "decision=refused" in out_dec_h
    assert "verifier_verdict=disagrees" in out_dec_h

    rc_vv, out_vv, _ = _run_cli(
        clone, ["find", "plans", "--verifier-verdict", "disagrees", "--agent"]
    )
    assert rc_vv == 0
    recs_vv = _parse_agent_jsonl(out_vv)
    items_vv = [r for r in recs_vv if r["kind"] == "item"]
    assert len(items_vv) == 1
    assert items_vv[0]["id6"] == plan_b_id
    assert [pi["item_id"] for pi in items_vv[0]["matched_plan_items"]] == [
        "V-01",
        "V-02",
    ]

    # 3. Combined filter intersection + omitted-type defaulting + non-plan empty exit 0
    rc_shared, out_shared, _ = _run_cli(
        clone, ["find", "--changed-path", "src/shared.py", "--json"]
    )
    assert rc_shared == 0
    data_shared = json.loads(out_shared)["data"]
    assert data_shared["type"] == "plans"
    assert data_shared["count"] == 2
    assert {it["id6"] for it in data_shared["items"]} == {plan_a_id, plan_b_id}

    rc_inter, out_inter, _ = _run_cli(
        clone,
        [
            "find",
            "plans",
            "--changed-path",
            "src/shared.py",
            "--item-decision",
            "refused",
            "--verifier-verdict",
            "disagrees",
            "--json",
        ],
    )
    assert rc_inter == 0
    data_inter = json.loads(out_inter)["data"]
    assert data_inter["count"] == 1
    assert data_inter["items"][0]["id6"] == plan_b_id
    assert "matched_changed_paths" in data_inter["items"][0]
    assert "matched_plan_items" in data_inter["items"][0]

    rc_empty_inter, out_empty_inter, _ = _run_cli(
        clone,
        [
            "find",
            "plans",
            "--changed-path",
            "src/new_name.py",
            "--item-decision",
            "refused",
            "--json",
        ],
    )
    assert rc_empty_inter == 0
    assert json.loads(out_empty_inter)["data"]["count"] == 0

    rc_nonplan, out_nonplan, _ = _run_cli(
        clone, ["find", "specs", "--changed-path", "src/shared.py", "--json"]
    )
    assert rc_nonplan == 0
    assert json.loads(out_nonplan)["data"]["count"] == 0
    assert json.loads(out_nonplan)["data"]["items"] == []

    rc_nonplan_flag, out_nonplan_flag, _ = _run_cli(
        clone, ["find", "-t", "specs", "--item-decision", "refused", "--json"]
    )
    assert rc_nonplan_flag == 0
    assert json.loads(out_nonplan_flag)["data"]["count"] == 0

    # 4. --limit continuation preserves execution-record flags across human, --paths, and --agent
    rc_lim_a, out_lim_a, _ = _run_cli(
        clone,
        ["find", "plans", "--changed-path", "src/shared.py", "--limit", "1", "--agent"],
    )
    assert rc_lim_a == 0
    recs_lim = _parse_agent_jsonl(out_lim_a)
    sum_lim = [r for r in recs_lim if r["kind"] == "summary"][0]
    assert sum_lim["total"] == 2
    assert sum_lim["emitted"] == 1
    assert sum_lim["omitted"] == 1
    assert "--changed-path src/shared.py" in sum_lim["next"]

    rc_lim_p, out_lim_p, err_lim_p = _run_cli(
        clone,
        ["find", "plans", "--changed-path", "src/shared.py", "--limit", "1", "--paths"],
    )
    assert rc_lim_p == 0
    assert len([ln for ln in out_lim_p.splitlines() if ln.strip()]) == 1
    assert "--changed-path src/shared.py" in err_lim_p

    rc_lim_h, out_lim_h, _ = _run_cli(
        clone, ["find", "plans", "--changed-path", "src/shared.py", "--limit", "1"]
    )
    assert rc_lim_h == 0
    assert "showing 1 of 2 matches" in out_lim_h
    assert "--changed-path src/shared.py" in out_lim_h

    # 5. aw show <id6> --with-runs on shallow clone (zero local runs) renders tracked rows
    rc_show_a, out_show_a, _ = _run_cli(clone, ["show", plan_a_id, "--with-runs"])
    assert rc_show_a == 0
    assert "Run history: unknown (0 local runs indexed under" in out_show_a
    assert "never ran" not in out_show_a.lower()
    assert "Tracked execution [source: tracked]:" in out_show_a
    assert "- changed_paths: 3 row(s) [source: tracked]" in out_show_a
    assert "- plan_items: 4 row(s) [source: tracked]" in out_show_a
    assert "src/new_name.py change=renamed from=src/old_name.py in_scope" in out_show_a
    assert "src/extra.py change=added out-of-scope" in out_show_a
    assert "required helper for rename wiring" in out_show_a
    assert (
        "V-01 kind=validation result=pass decision=verified verifier_verdict=agrees"
        in out_show_a
    )

    rc_show_b, out_show_b, _ = _run_cli(clone, ["show", plan_b_id, "--with-runs"])
    assert rc_show_b == 0
    assert "Tracked execution [source: tracked]:" in out_show_b
    assert (
        "V-01 kind=validation result=pass decision=refused verifier_verdict=disagrees decided_by=driver"
        in out_show_b
    )


@pytest.mark.core
def test_invalid_changed_path_refused_exit_2_across_all_modes(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path, "invalid_cp_repo")
    _commit_all(repo, "initial")

    # Assemble home-like path at runtime so no home literal sits in the test file.
    fake_home_path = "/ho" + "me/demo_user/secret.py"
    bad_inputs = [
        "",
        "   ",
        "/etc/passwd",
        fake_home_path,
        "C:\\Windows\\system.ini",
        "../outside.py",
        "src/../outside.py",
        "src/ctrl\x07char.py",
        "src/newline\nchar.py",
    ]
    for bad in bad_inputs:
        rc_h, _out_h, _err_h = _run_cli(repo, ["find", "--changed-path", bad])
        assert rc_h == 2, f"human mode did not refuse {bad!r}"

        rc_p, out_p, err_p = _run_cli(repo, ["find", "--changed-path", bad, "--paths"])
        assert rc_p == 2, f"--paths mode did not refuse {bad!r}"
        assert out_p == "", f"--paths stdout must stay empty on refusal for {bad!r}"
        assert err_p.strip() != ""

        rc_j, out_j, _ = _run_cli(repo, ["find", "--changed-path", bad, "--json"])
        assert rc_j == 2, f"--json mode did not refuse {bad!r}"
        j_obj = json.loads(out_j)
        assert j_obj["status"] == "cannot-run"
        assert j_obj["exit_code"] == 2

        rc_a, out_a, _ = _run_cli(repo, ["find", "--changed-path", bad, "--agent"])
        assert rc_a == 2, f"--agent mode did not refuse {bad!r}"
        recs = _parse_agent_jsonl(out_a)
        assert recs[0]["outcome"] == "cannot-run"
        assert recs[0]["exit"] == 2


def test_reopen_refinalize_retention_and_check_meta_tamper_detection(
    tmp_path: Path,
) -> None:
    repo = _init_repo(tmp_path, "reopen_repo")
    src = repo / "src"
    src.mkdir(parents=True, exist_ok=True)
    (src / "pass1.py").write_text("P1 = 1\n", encoding="utf-8")
    (src / "pass2.py").write_text("P2 = 1\n", encoding="utf-8")

    plan_id = "44hah-kik55"
    plan_p = _create_approved_plan(
        repo,
        plan_id=plan_id,
        scope_paths="src/pass1.py, src/pass2.py",
        setid="reoset",
        order=1,
    )
    _commit_all(repo, "initial plan")

    # First finalize: modify src/pass1.py and add out-of-scope src/oos1.py
    res_b1 = lifecycle.begin(
        repo,
        plan_p,
        "codex/test-model",
        timestamp="2026-12-29T00:00:00Z",
        env={},
    )
    assert res_b1.exit_code == lifecycle.EXIT_OK, res_b1.message
    (src / "pass1.py").write_text("P1 = 2\n", encoding="utf-8")
    (src / "oos1.py").write_text("OOS = 1\n", encoding="utf-8")
    _commit_all(repo, "first pass edits")
    res_f1 = lifecycle.finalize(
        repo,
        plan_p,
        "codex/test-model",
        "first finalize",
        apply=True,
        scope_reasons={"src/oos1.py": "first pass extra"},
        scope_acks={"src/pass2.py": "deferred to pass 2"},
        verifier_verdict="disagrees",
        decided_by="driver",
        decision="refused",
        env={},
    )
    assert res_f1.exit_code == lifecycle.EXIT_OK, res_f1.message

    # Reopen via --allow-terminal-reopen back to approved
    rc_reopen, out_ro, err_ro = _run_cli(
        repo,
        [
            "ipd",
            "set",
            "approved",
            plan_id,
            "--allow-terminal-reopen",
            "--by-human",
            "--message",
            "reopen for second pass",
        ],
    )
    assert rc_reopen == 0, out_ro + "\n" + err_ro
    _commit_all(repo, "commit reopened plan")

    reopened_plan = next(
        (repo / ".aw" / "records" / "plans" / "pending").glob(f"*{plan_id}*.ipd.md")
    )

    # Second finalize: clean in-scope edit on src/pass2.py and updated V-01 evidence
    res_b2 = lifecycle.begin(
        repo,
        reopened_plan,
        "codex/test-model",
        timestamp="2026-12-29T00:05:00Z",
        env={},
    )
    assert res_b2.exit_code == lifecycle.EXIT_OK, res_b2.message
    (src / "pass2.py").write_text("P2 = 2\n", encoding="utf-8")
    reopened_plan.write_text(
        reopened_plan.read_text(encoding="utf-8").replace(
            "first validation command passed: 4 passed in 0.10s",
            "second pass validation passed: 6 passed in 0.08s",
        ),
        encoding="utf-8",
    )
    _commit_all(repo, "second pass edits")
    res_f2 = lifecycle.finalize(
        repo,
        reopened_plan,
        "codex/test-model",
        "second finalize clean",
        apply=True,
        scope_acks={"src/pass1.py": "completed in first pass"},
        verifier_verdict="agrees",
        decided_by="verifier",
        decision="verified",
        env={},
    )
    assert res_f2.exit_code == lifecycle.EXIT_OK, res_f2.message

    ctx = meta.legacy_context(repo)
    cp_rows = meta.query_changed_paths(id6=plan_id, project_context=ctx)
    seqs = sorted({int(r["finalize_seq"]) for r in cp_rows})
    assert len(seqs) == 2, f"expected two finalize_seq sets, got {cp_rows}"
    paths_by_seq = {
        seq: {r["path"] for r in cp_rows if int(r["finalize_seq"]) == seq}
        for seq in seqs
    }
    assert {"src/pass1.py", "src/oos1.py"}.issubset(paths_by_seq[seqs[0]])
    assert "src/pass2.py" in paths_by_seq[seqs[1]]

    pi_rows = meta.query_plan_items(id6=plan_id, project_context=ctx)
    assert pi_rows
    assert all(int(r["finalize_seq"]) == seqs[1] for r in pi_rows)
    v_rows = [r for r in pi_rows if r["item_kind"] == "validation"]
    assert all(r["decision"] == "verified" for r in v_rows)
    assert all(r["verifier_verdict"] == "agrees" for r in v_rows)

    st_latest = meta.read(plan_id, project_context=ctx)
    assert st_latest.fields.get("scope_result") == "within"

    # Tamper with Observed evidence after finalize -> aw check meta reports
    # evidence-changed-after-finalize without rewriting the plan body.
    exec_plan = next(
        (repo / ".aw" / "records" / "plans" / "executed").glob(f"*{plan_id}*.ipd.md")
    )
    tampered_text = exec_plan.read_text(encoding="utf-8").replace(
        "second pass validation passed: 6 passed in 0.08s",
        "TAMPERED post-finalize evidence text",
    )
    exec_plan.write_text(tampered_text, encoding="utf-8")
    before_bytes = exec_plan.read_bytes()

    rc_cm_j, out_cm_j, _ = _run_cli(repo, ["check", "meta", "--json"])
    assert rc_cm_j == 1
    cm_payload = json.loads(out_cm_j)
    rules = [d["rule"] for d in cm_payload["diagnostics"]]
    assert "evidence-changed-after-finalize" in rules
    assert cm_payload["next_actions"] == []
    assert exec_plan.read_bytes() == before_bytes

    rc_cm_a, out_cm_a, _ = _run_cli(repo, ["check", "meta", "--agent"])
    assert rc_cm_a == 1
    cm_recs = _parse_agent_jsonl(out_cm_a)
    assert any(
        r.get("kind") == "item" and r.get("rule") == "evidence-changed-after-finalize"
        for r in cm_recs
    )
    assert exec_plan.read_bytes() == before_bytes


def test_runs_analyze_non_regression_with_finalize_tables(tmp_path: Path) -> None:
    origin_repo, plan_a_id, _plan_b_id, _spec_id = _build_populated_repo(tmp_path)

    # Create a fixture local run under .aw/records/runs/ alongside the populated
    # changed_paths and plan_items SQLite tables.
    run_id = "run-20261229T120000Z-9001"
    run_dir = origin_repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    state_payload = {
        "schema_version": 1,
        "run_id": run_id,
        "created_at": "2026-12-29T12:00:00Z",
        "updated_at": "2026-12-29T12:05:00Z",
        "driver": {
            "id": "oc_runipd",
            "path": "agent_workflows/oc_runipd.py",
            "sha256": "a" * 64,
        },
        "manifest": "manifest.json",
        "manifest_sha256": "b" * 64,
        "runbook": "runbook.md",
        "runbook_sha256": "c" * 64,
        "repo": "fixture-repo",
        "selectors": ["qset"],
        "options": {"model": "provider/test-model"},
        "queue": [
            {
                "position": 1,
                "id6": plan_a_id,
                "artifact_type": "ipd",
                "action": "execute",
                "initial_status": "approved",
                "status": "executed",
                "kind": "child",
                "setid": "qset",
                "order": 1,
                "attempts": [
                    {
                        "number": 1,
                        "action": "execute",
                        "model": "provider/test-model",
                        "model_source": "config",
                        "started_at": "2026-12-29T12:01:00Z",
                        "ended_at": "2026-12-29T12:04:00Z",
                        "exit_code": 0,
                        "disposition": "executed",
                        "finalized": "finalized",
                        "integrated": "fast-forward integrated",
                        "verification_status": "verified",
                        "verify_verdict_state": "verified",
                        "cost": 1.5,
                        "tokens": {
                            "input": 800,
                            "output": 200,
                            "cache": 100,
                            "total": 1100,
                        },
                    }
                ],
            }
        ],
    }
    (run_dir / "state.json").write_text(
        json.dumps(state_payload, indent=2) + "\n", encoding="utf-8"
    )
    (run_dir / "events.jsonl").write_text(
        "".join(
            json.dumps(ev) + "\n"
            for ev in (
                {
                    "at": "2026-12-29T12:00:00Z",
                    "event": "run-created",
                    "id6": plan_a_id,
                    "position": 1,
                },
                {
                    "at": "2026-12-29T12:01:00Z",
                    "event": "attempt-started",
                    "id6": plan_a_id,
                    "position": 1,
                },
                {
                    "at": "2026-12-29T12:05:00Z",
                    "event": "run-completed",
                    "id6": plan_a_id,
                    "position": 1,
                },
            )
        ),
        encoding="utf-8",
    )

    rc_an, out_an, err_an = _run_cli(origin_repo, ["runs", "analyze", "--json"])
    assert rc_an == 0, out_an + "\n" + err_an
    an_data = json.loads(out_an)
    assert an_data["status"] in ("clean", "ok")
    data = an_data["data"]
    assert data["totals"]["total"] == 1
    assert data["totals"]["skip"] == 0
    assert data["runs_indexed"] == 1
    assert data["coverage_status"] == "complete"
    analysis_json = origin_repo / data["report"]["analysis_json"]
    analysis = json.loads(analysis_json.read_text(encoding="utf-8"))
    assert analysis["runs_indexed"] == 1
    assert analysis["coverage_status"] == "complete"

    rc_an_h, out_an_h, err_an_h = _run_cli(origin_repo, ["runs", "analyze"])
    assert rc_an_h == 0, out_an_h + "\n" + err_an_h
    assert "analyzed 1 run(s)" in out_an_h.lower()


@pytest.mark.core
def test_cli_help_documents_find_and_finalize_flags() -> None:
    rc_f, out_f, _ = _run_help(["find", "--help"])
    assert rc_f == 0
    for tok in (
        "--changed-path",
        "--item-decision",
        "verified",
        "refused",
        "accepted-with-override",
        "--verifier-verdict",
        "agrees",
        "disagrees",
        "not-checked",
        "unrecognized",
        "clone-safe",
    ):
        assert tok in out_f, f"missing {tok!r} in `aw find --help`"

    rc_fin, out_fin, _ = _run_help(["ipd", "finalize", "--help"])
    assert rc_fin == 0
    for tok in (
        "--verifier-verdict",
        "agrees",
        "disagrees",
        "not-checked",
        "unrecognized",
        "--decided-by",
        "driver",
        "verifier",
        "human",
        "--decision",
        "verified",
        "refused",
        "accepted-with-override",
    ):
        assert tok in out_fin, f"missing {tok!r} in `aw ipd finalize --help`"


@pytest.mark.core
def test_render_artifact_runs_human_handles_partial_and_full_tracked_rows() -> None:
    rendered = meta_cli.render_artifact_runs_human(
        {
            "runs_indexed": 0,
            "runs_root": ".aw/records/runs",
            "coverage_status": "unknown",
            "local_runs": [],
            "tracked_execution": {
                "changed_paths": [
                    {
                        "path": "src/a.py",
                        "change": "renamed",
                        "from_path": "src/old.py",
                        "in_scope": 0,
                        "scope_reason": "needed\x1b[31mfix",
                        "finalize_seq": 7,
                        "source": "tracked",
                    },
                    {"path": "src/partial.py", "source": "tracked"},
                ],
                "plan_items": [
                    {
                        "item_id": "E-01",
                        "item_kind": "execution",
                        "execution_state": "performed",
                        "record_source": "finalize",
                        "source": "tracked",
                    },
                    {
                        "item_id": "V-01",
                        "item_kind": "validation",
                        "result": "pass",
                        "decision": "refused",
                        "verifier_verdict": "disagrees",
                        "decided_by": "driver",
                        "record_source": "finalize",
                        "source": "tracked",
                    },
                    {"item_id": "V-02", "source": "tracked"},
                ],
            },
        }
    )
    assert (
        "Run history: unknown (0 local runs indexed under .aw/records/runs)" in rendered
    )
    assert "Tracked execution [source: tracked]:" in rendered
    assert "  - changed_paths: 2 row(s) [source: tracked]" in rendered
    assert "  - plan_items: 3 row(s) [source: tracked]" in rendered
    assert (
        "src/a.py change=renamed from=src/old.py out-of-scope scope_reason=" in rendered
    )
    assert "finalize_seq=7" in rendered
    assert "\x1b" not in rendered
    assert "E-01 kind=execution execution_state=performed source=finalize" in rendered
    assert (
        "V-01 kind=validation result=pass decision=refused verifier_verdict=disagrees decided_by=driver source=finalize"
        in rendered
    )
    assert "V-02 kind=- source=tracked" in rendered
