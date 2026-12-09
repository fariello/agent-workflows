"""Behavioral tests for worktree-relative drift matching and shared runner preflight.

Covers IPD 91caz-qon19 (Set runpreflight, Order 01):
- E-01 / V-01: `production_checks.drift_location_rel_to_repo` and worktree-relative
  matching + `'next'` release-sentinel attribution in `production_checks.backlog_cross_tree`.
- E-02 / V-02: Category A (`SCOPE_REPO`), Category B (`SCOPE_ITEM`), and Category C
  (agent-satisfied / non-gating advisory exclusions) in `run_preflight`.
- E-03 / V-03: `evaluate_queue_preflight`, `evaluate_dispatch_preflight`,
  companion-records handling, and `format_preflight_findings`.

All tests exercise real temporary Git repositories, real Git worktrees, and
real on-disk artifacts without inspecting production source code (P16).
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

from agent_workflows import (
    check_engine,
    ipd_lifecycle,
    open_questions,
    production_checks,
    run_preflight,
)
from tests.record_builder import RecordBuilder
from tests.test_companion_runner_integration import (
    _patched_env,
    _provision_companion_repos,
)


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=check,
    )


def _ensure_schema2(repo: Path) -> None:
    cfg_path = repo / ".aw" / "config" / "project.json"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {}
    if cfg_path.is_file():
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            pass
    data["metadata_schema"] = 2
    cfg_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _make_repo(root: Path, *, with_planned_release: bool = True) -> Path:
    from tests.repo_template import copy_template_repo

    copy_template_repo(root)
    _ensure_schema2(root)
    (root / "README.md").write_text("# Preflight Test Repo\n", encoding="utf-8")
    if with_planned_release:
        RecordBuilder(root).release(
            version="1.0.0",
            id6="rel001",
            status="planned",
            when="2026-09-01",
            slug="v1",
        )
    _git(root, "add", ".")
    _git(root, "commit", "-qm", "initial commit")
    return root


def _commit_all(repo: Path, msg: str) -> None:
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", msg)


def _add_backlog(
    repo: Path,
    *,
    id6: str,
    status: str = "open",
    work_kind: str = "feature",
    blocks_release: str | None = None,
    exempt_kind: str | None = None,
    exempt_ref: str | None = None,
    setid: str | None = None,
    slug: str = "item",
    summary: str = "Test backlog item",
) -> Path:
    _ensure_schema2(repo)
    extra: dict[str, str] = {}
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    if exempt_kind is not None:
        extra["release_exempt_kind"] = exempt_kind
    if exempt_ref is not None:
        extra["release_exempt_ref"] = exempt_ref
    p = RecordBuilder(repo).backlog(
        id6=id6,
        status=status,
        set=id6 if setid is None else setid,
        priority="high",
        work_kind=work_kind,
        summary=summary,
        when="2026-10-15",
        slug=slug,
        history=[f"- 2026-10-15 {status} (tester): created"],
        **extra,
    )
    assert isinstance(p, Path)
    return p


def _add_spec(
    repo: Path,
    *,
    id6: str,
    status: str = "approved",
    blocks_release: str | None = None,
    slug: str = "spec",
) -> Path:
    _ensure_schema2(repo)
    extra: dict[str, str] = {}
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    p = RecordBuilder(repo).spec(
        id6=id6,
        title=f"Spec {id6}",
        status=status,
        set=id6,
        when="2026-10-15",
        slug=slug,
        history=[f"- 2026-10-15 {status} (tester): created"],
        body="## Goals\n\nTest spec goal.\n\n## Requirements\n\n- R-01: Test requirement.\n",
        **extra,
    )
    assert isinstance(p, Path)
    return p


def _plan_body(
    id6: str,
    *,
    deferred_section: str = "None.",
    open_questions_section: str = "- None.",
) -> str:
    return (
        f"## Goal\n\nGoal for plan {id6}.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: work\n\n"
        "- [ ] E-01 Do work\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "None.\n\n"
        "## Findings\n\n"
        "None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. E-01 do work.\n\n"
        f"## Deferred / out of scope (with reason)\n\n{deferred_section}\n\n"
        "## Scope check\n\n"
        "- None.\n\n"
        "## Required tests / validation\n\n"
        "- None.\n\n"
        "## Spec / documentation sync\n\n"
        "- None.\n\n"
        f"## Open questions\n\n{open_questions_section}\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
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
    status: str = "approved",
    disposition: str = "pending",
    plan_role: str = "child",
    setid: str = "demoset",
    order: int = 1,
    when: str = "2026-10-15",
    slug: str = "plan",
    from_backlog: str | None = None,
    from_spec: str | None = None,
    blocks_release: str | None = None,
    deferred_section: str = "None.",
    open_questions_section: str = "- None.",
) -> Path:
    _ensure_schema2(repo)
    extra: dict[str, str] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    if from_spec is not None:
        extra["from_spec"] = from_spec
    if blocks_release is not None:
        extra["blocks_release"] = blocks_release
    body = _plan_body(
        id6,
        deferred_section=deferred_section,
        open_questions_section=open_questions_section,
    )
    p = RecordBuilder(repo).plan(
        id6=id6,
        title=f"Plan {id6}",
        when=when,
        status=status,
        disposition=disposition,
        plan_role=plan_role,
        set=setid,
        order=order,
        slug=slug,
        scope_paths="README.md",
        highest_e_allocated="01",
        author="tester",
        priority="medium",
        work_kind="feature",
        item_dependencies="none",
        readiness="go-pending-approval" if status == "approved" else None,
        approval=f"{when}, human: approved" if status == "approved" else None,
        history=[f"- {when} {status} (tester): created"],
        body=body,
        raw_fields={"Concern": f"Concern {id6}", "Scope": f"Scope {id6}"},
        **extra,
    )
    assert isinstance(p, Path)
    return p


def _queue_entry(
    repo: Path,
    *,
    id6: str,
    artifact_type: str,
    action: str,
    path: Path | None = None,
    status: str = "queued",
) -> dict[str, Any]:
    conf = ""
    if path is not None:
        conf = production_checks.drift_location_rel_to_repo(str(path), repo)
    return {
        "id6": id6,
        "artifact_type": artifact_type,
        "action": action,
        "status": status,
        "configured_file": conf,
    }


def _v2_question_payload(artifact_id: str, set_id: str = "demoset") -> dict[str, Any]:
    return {
        "schema": "aw.question/v2",
        "qid": "OQ-01",
        "artifact_id": artifact_id,
        "set_id": set_id,
        "question_kind": "choice",
        "subject_and_purpose": (
            f"Plan {artifact_id} has an open design choice that must be decided or carried."
        ),
        "evidence": ["Verified in repository fixture."],
        "options": [
            {"label": "Option A", "description": "Take path A with standard behavior."},
            {"label": "Option B", "description": "Take path B with fallback behavior."},
        ],
        "recommendation": {
            "option": 1,
            "reason": "Option A matches repository defaults.",
            "strength": "medium",
        },
        "uncertainty": None,
        "blocking": False,
        "allow_free_text": True,
        "clarifies_question_id": None,
    }


class TestBacklogCrossTreeWorktreeMatching(unittest.TestCase):
    """V-01: Worktree-relative drift matching and sentinel attribution in backlog_cross_tree."""

    def test_backlog_cross_tree_worktree_clean_feature_ignores_sibling_ungated_bug(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            _add_backlog(
                repo,
                id6="ftr001",
                status="open",
                work_kind="feature",
                slug="clean-feature",
            )
            _add_backlog(
                repo,
                id6="bug001",
                status="open",
                work_kind="bug",
                blocks_release=None,
                slug="ungated-sibling-bug",
            )
            _commit_all(repo, "add feature and ungated sibling bug")

            wt = repo / ".aw" / "worktrees" / "ftr001"
            wt.parent.mkdir(parents=True, exist_ok=True)
            _git(repo, "worktree", "add", "-b", "lane/ftr001", str(wt), "HEAD")

            # Verify drift_location_rel_to_repo strips the worktree directory prefix.
            bug_in_wt = next(
                (wt / ".aw" / "records" / "backlog" / "open").glob("*bug001*")
            )
            rel = production_checks.drift_location_rel_to_repo(str(bug_in_wt), wt)
            self.assertTrue(rel.startswith(".aw/records/backlog/open/"), rel)
            self.assertIn("bug001", rel)
            self.assertNotIn("ftr001", rel)

            # Clean feature in .aw/worktrees/ftr001/ must NOT be blamed for sibling bug001.
            produced = _add_plan(
                wt,
                id6="pln001",
                status="to-review",
                from_backlog="ftr001",
                setid="ftr001",
            )
            findings = production_checks.backlog_cross_tree(
                wt, "ftr001", [produced], host="oc"
            )
            self.assertEqual(findings, [])

            # Targeting bug001 itself in the same worktree MUST still report check.live-bug-ungated.
            bug_findings = production_checks.backlog_cross_tree(
                wt, "bug001", [], host="oc"
            )
            self.assertEqual(len(bug_findings), 1)
            self.assertEqual(bug_findings[0][0], "BACKLOG-CROSS-TREE")
            self.assertIn("check.live-bug-ungated", bug_findings[0][2])

    def test_backlog_cross_tree_worktree_reports_broken_next_sentinel(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=False)
            _add_backlog(
                repo,
                id6="ftr001",
                status="open",
                work_kind="feature",
                blocks_release="next",
                slug="gated-feature",
            )
            _add_backlog(
                repo,
                id6="ftr002",
                status="open",
                work_kind="feature",
                blocks_release=None,
                slug="plan-gated-feature",
            )
            _add_backlog(
                repo,
                id6="ftr003",
                status="open",
                work_kind="feature",
                blocks_release=None,
                slug="ungated-feature",
            )
            _commit_all(repo, "add features without planned release")

            wt = repo / ".aw" / "worktrees" / "ftr001"
            wt.parent.mkdir(parents=True, exist_ok=True)
            _git(repo, "worktree", "add", "-b", "lane/ftr001", str(wt), "HEAD")

            # Backlog item itself declares Blocks-Release: next -> sentinel absent reported.
            f1 = production_checks.backlog_cross_tree(wt, "ftr001", [], host="oc")
            self.assertTrue(
                any("check.release-sentinel-absent" in msg for _, _, msg in f1), f1
            )

            # Produced plan declares Blocks-Release: next -> sentinel absent reported.
            pln2 = _add_plan(
                wt,
                id6="pln002",
                status="to-review",
                from_backlog="ftr002",
                blocks_release="next",
                setid="ftr002",
            )
            f2 = production_checks.backlog_cross_tree(wt, "ftr002", [pln2], host="oc")
            self.assertTrue(
                any("check.release-sentinel-absent" in msg for _, _, msg in f2), f2
            )

            # Unrelated clean feature with neither item nor plan declaring 'next' stays clean.
            pln3 = _add_plan(
                wt,
                id6="pln003",
                status="to-review",
                from_backlog="ftr003",
                blocks_release=None,
                setid="ftr003",
            )
            f3 = production_checks.backlog_cross_tree(wt, "ftr003", [pln3], host="oc")
            self.assertEqual(f3, [])

    def test_backlog_cross_tree_keeps_orphaned_live_blocker_advisory(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            _add_backlog(
                repo,
                id6="ftr010",
                status="open",
                work_kind="feature",
                blocks_release="next",
                slug="orphaned-blocker",
            )
            _add_plan(
                repo,
                id6="pln010",
                status="executed",
                disposition="executed",
                from_backlog="ftr010",
                blocks_release="next",
                setid="ftr010",
            )
            _commit_all(repo, "add open blocker with executed carrier plan")

            stderr_buf = io.StringIO()
            with contextlib.redirect_stderr(stderr_buf):
                findings = production_checks.backlog_cross_tree(
                    repo, "ftr010", [], host="oc"
                )
            self.assertEqual(findings, [])
            self.assertIn("check.orphaned-live-blocker", stderr_buf.getvalue())


class TestRunPreflightCategoryA(unittest.TestCase):
    """V-02 / V-03: Category A (repo-wide, SCOPE_REPO) preflight checks."""

    def test_repo_preflight_mixed_set_3_ungated_bugs_and_3_features(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            queue: list[dict[str, Any]] = []
            for idx in range(1, 4):
                p = _add_backlog(
                    repo,
                    id6=f"bug00{idx}",
                    status="open",
                    work_kind="bug",
                    blocks_release=None,
                    setid="mixedset",
                    slug=f"bug-{idx}",
                )
                queue.append(
                    _queue_entry(
                        repo,
                        id6=f"bug00{idx}",
                        artifact_type="backlog",
                        action="plan",
                        path=p,
                    )
                )
            for idx in range(1, 4):
                p = _add_backlog(
                    repo,
                    id6=f"ftr00{idx}",
                    status="open",
                    work_kind="feature",
                    blocks_release=None,
                    setid="mixedset",
                    slug=f"ftr-{idx}",
                )
                queue.append(
                    _queue_entry(
                        repo,
                        id6=f"ftr00{idx}",
                        artifact_type="backlog",
                        action="plan",
                        path=p,
                    )
                )
            _commit_all(repo, "add 3 ungated bugs and 3 clean features")

            q_report = run_preflight.evaluate_queue_preflight(repo, queue, host="agy")
            self.assertFalse(q_report.ok)
            self.assertEqual(len(q_report.repo_findings), 3)
            self.assertEqual(q_report.item_findings, ())
            for f in q_report.repo_findings:
                self.assertEqual(f.scope, run_preflight.SCOPE_REPO)
                self.assertEqual(f.rule, "check.live-bug-ungated")
                self.assertEqual(f.item_id, "")
                self.assertIn("aw backlog set", f.remedy)

            # Dispatch preflight for item 1 circuit-breaks with the same SCOPE_REPO findings.
            d_report = run_preflight.evaluate_dispatch_preflight(
                repo, queue[0], queue=queue, host="agy"
            )
            self.assertFalse(d_report.ok)
            self.assertEqual(len(d_report.repo_findings), 3)
            self.assertEqual(d_report.item_findings, ())

            # Single clean feature queued alone while sibling bugs remain ungated on main.
            single_ftr = queue[3]
            s_report = run_preflight.evaluate_queue_preflight(
                repo, [single_ftr], host="oc"
            )
            self.assertFalse(s_report.ok)
            self.assertEqual(len(s_report.repo_findings), 3)
            self.assertEqual(s_report.item_findings, ())

            sd_report = run_preflight.evaluate_dispatch_preflight(
                repo, single_ftr, host="oc"
            )
            self.assertFalse(sd_report.ok)
            self.assertEqual(len(sd_report.repo_findings), 3)

    def test_repo_preflight_release_sentinel_absent_and_ambiguous(self) -> None:
        # Case 1: 0 planned releases -> check.release-sentinel-absent.
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=False)
            bkl_p = _add_backlog(
                repo,
                id6="ftr001",
                status="open",
                work_kind="feature",
                blocks_release="next",
            )
            spc_p = _add_spec(
                repo, id6="spc001", status="approved", blocks_release="next"
            )
            spc_no_next = _add_spec(
                repo, id6="spc002", status="approved", blocks_release=None
            )
            _commit_all(
                repo, "add next-gated backlog and specs with no planned release"
            )

            bkl_entry = _queue_entry(
                repo, id6="ftr001", artifact_type="backlog", action="plan", path=bkl_p
            )
            spc_entry = _queue_entry(
                repo, id6="spc001", artifact_type="spec", action="plan", path=spc_p
            )
            spc_clean = _queue_entry(
                repo,
                id6="spc002",
                artifact_type="spec",
                action="plan",
                path=spc_no_next,
            )

            rep_bkl = run_preflight.evaluate_queue_preflight(repo, [bkl_entry])
            self.assertEqual(
                [f.rule for f in rep_bkl.repo_findings],
                ["check.release-sentinel-absent"],
            )
            self.assertIn("aw releases new", rep_bkl.repo_findings[0].remedy)

            rep_spc = run_preflight.evaluate_queue_preflight(repo, [spc_entry])
            self.assertEqual(
                [f.rule for f in rep_spc.repo_findings],
                ["check.release-sentinel-absent"],
            )
            self.assertIn("aw check release-gates", rep_spc.repo_findings[0].detail)
            self.assertNotIn("SPEC-PLAN-GATE-CARRY", rep_spc.repo_findings[0].detail)

            rep_spc_clean = run_preflight.evaluate_queue_preflight(repo, [spc_clean])
            self.assertTrue(rep_spc_clean.ok, rep_spc_clean)

        # Case 2: 2 planned releases -> check.release-sentinel-ambiguous.
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            RecordBuilder(repo).release(
                version="2.0.0",
                id6="rel002",
                status="planned",
                when="2026-10-01",
                slug="v2",
            )
            bkl_p = _add_backlog(
                repo,
                id6="ftr001",
                status="open",
                work_kind="feature",
                blocks_release="next",
            )
            spc_p = _add_spec(
                repo, id6="spc001", status="approved", blocks_release="next"
            )
            _commit_all(repo, "add two planned releases and next-gated items")

            rep_bkl = run_preflight.evaluate_queue_preflight(
                repo,
                [
                    _queue_entry(
                        repo,
                        id6="ftr001",
                        artifact_type="backlog",
                        action="plan",
                        path=bkl_p,
                    )
                ],
            )
            self.assertEqual(
                [f.rule for f in rep_bkl.repo_findings],
                ["check.release-sentinel-ambiguous"],
            )

            rep_spc = run_preflight.evaluate_queue_preflight(
                repo,
                [
                    _queue_entry(
                        repo,
                        id6="spc001",
                        artifact_type="spec",
                        action="plan",
                        path=spc_p,
                    )
                ],
            )
            self.assertEqual(
                [f.rule for f in rep_spc.repo_findings],
                ["check.release-sentinel-ambiguous"],
            )
            self.assertIn("aw check release-gates", rep_spc.repo_findings[0].detail)
            self.assertNotIn("SPEC-PLAN-GATE-CARRY", rep_spc.repo_findings[0].detail)

    def test_repo_preflight_spec_release_gate_wording_and_gate_carry_boundary(
        self,
    ) -> None:
        # Case 1: Zero planned releases, spec and produced IPD both carry 'next'.
        # spec_plan_gate_carry passes (exact copy), while preflight refuses with
        # check.release-sentinel-absent citing aw check release-gates.
        with tempfile.TemporaryDirectory() as td:
            repo_next = _make_repo(Path(td) / "repo_next", with_planned_release=False)
            spc_p = _add_spec(
                repo_next, id6="spc001", status="approved", blocks_release="next"
            )
            ipd_p = _add_plan(
                repo_next,
                id6="pln001",
                status="to-review",
                setid="planset",
                from_spec="spc001",
                blocks_release="next",
            )
            _commit_all(
                repo_next,
                "add next-gated spec and copied IPD with zero planned releases",
            )

            self.assertEqual(
                production_checks.spec_plan_gate_carry(repo_next, "spc001", [ipd_p]),
                [],
            )

            rep_next = run_preflight.evaluate_queue_preflight(
                repo_next,
                [
                    _queue_entry(
                        repo_next,
                        id6="spc001",
                        artifact_type="spec",
                        action="plan",
                        path=spc_p,
                    )
                ],
            )
            self.assertEqual(
                [f.rule for f in rep_next.repo_findings],
                ["check.release-sentinel-absent"],
            )
            self.assertIn("aw check release-gates", rep_next.repo_findings[0].detail)
            self.assertNotIn("SPEC-PLAN-GATE-CARRY", rep_next.repo_findings[0].detail)

        # Case 2: Dangling concrete Blocks-Release ('bogus9') copied from spec to IPD.
        # spec_plan_gate_carry passes (exact copy), while preflight refuses with
        # check.blocks-release-dangling citing aw check release-gates.
        with tempfile.TemporaryDirectory() as td:
            repo_dangling = _make_repo(
                Path(td) / "repo_dangling", with_planned_release=True
            )
            spc_p = _add_spec(
                repo_dangling,
                id6="spc001",
                status="approved",
                blocks_release="bogus9",
            )
            ipd_p = _add_plan(
                repo_dangling,
                id6="pln001",
                status="to-review",
                setid="planset",
                from_spec="spc001",
                blocks_release="bogus9",
            )
            _commit_all(
                repo_dangling,
                "add dangling concrete Blocks-Release spec and copied IPD",
            )

            self.assertEqual(
                production_checks.spec_plan_gate_carry(
                    repo_dangling, "spc001", [ipd_p]
                ),
                [],
            )

            rep_dangling = run_preflight.evaluate_queue_preflight(
                repo_dangling,
                [
                    _queue_entry(
                        repo_dangling,
                        id6="spc001",
                        artifact_type="spec",
                        action="plan",
                        path=spc_p,
                    )
                ],
            )
            self.assertEqual(rep_dangling.repo_findings, ())
            self.assertEqual(
                [(f.scope, f.rule, f.item_id) for f in rep_dangling.item_findings],
                [(run_preflight.SCOPE_ITEM, "check.blocks-release-dangling", "spc001")],
            )
            self.assertIn(
                "aw check release-gates", rep_dangling.item_findings[0].detail
            )
            self.assertNotIn(
                "SPEC-PLAN-GATE-CARRY", rep_dangling.item_findings[0].detail
            )

    def test_repo_preflight_foreign_merge_in_progress(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            plan_p = _add_plan(repo, id6="pln001", status="approved")
            (repo / "conflict.txt").write_text("base\n", encoding="utf-8")
            _commit_all(repo, "add base conflict file and plan")

            _git(repo, "checkout", "-b", "side")
            (repo / "conflict.txt").write_text("side-change\n", encoding="utf-8")
            _commit_all(repo, "side edit")
            side_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            _git(repo, "checkout", "main")
            (repo / "conflict.txt").write_text("main-change\n", encoding="utf-8")
            _commit_all(repo, "main edit")

            merge_res = _git(repo, "merge", "side", check=False)
            self.assertNotEqual(merge_res.returncode, 0)

            entry = _queue_entry(
                repo, id6="pln001", artifact_type="ipd", action="execute", path=plan_p
            )

            q_report = run_preflight.evaluate_queue_preflight(repo, [entry], host="oc")
            self.assertEqual(
                [f.rule for f in q_report.repo_findings], ["preflight.foreign-merge"]
            )
            self.assertIn(side_sha, q_report.repo_findings[0].detail)

            # Standalone dispatch preflight with default queue=() also catches MERGE_HEAD.
            d_report = run_preflight.evaluate_dispatch_preflight(repo, entry, host="oc")
            self.assertEqual(
                [f.rule for f in d_report.repo_findings], ["preflight.foreign-merge"]
            )

    def test_repo_preflight_does_not_drop_non_dangling_cross_tree_drifts_named_after_queued_backlog(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            bkl_p = _add_backlog(
                repo,
                id6="ftr120",
                status="open",
                work_kind="feature",
                blocks_release="next",
                slug="gated-feature",
            )
            # Existing pending plan named with setid == queued backlog id6, missing
            # Blocks-Release: next -> triggers check.from-backlog-gate-mismatch.
            _add_plan(
                repo,
                id6="pln120",
                status="to-review",
                from_backlog="ftr120",
                blocks_release=None,
                setid="ftr120",
            )
            # Unrelated clean plan queued alongside to verify dispatch_preflight
            # still evaluates repo gates for entry when queue omits entry.
            unrelated_plan = _add_plan(
                repo,
                id6="pln121",
                status="approved",
                setid="other",
            )
            _commit_all(repo, "add gated backlog with mismatched From-Backlog plan")

            bkl_entry = _queue_entry(
                repo, id6="ftr120", artifact_type="backlog", action="plan", path=bkl_p
            )
            ipd_entry = _queue_entry(
                repo,
                id6="pln121",
                artifact_type="ipd",
                action="execute",
                path=unrelated_plan,
            )

            q_report = run_preflight.evaluate_queue_preflight(
                repo, [bkl_entry], host="oc"
            )
            self.assertFalse(q_report.ok)
            self.assertEqual(
                [(f.scope, f.rule) for f in q_report.repo_findings],
                [(run_preflight.SCOPE_REPO, "check.from-backlog-gate-mismatch")],
            )

            # Dispatch preflight when queue omits the backlog entry still evaluates
            # Category A repo-wide gates for that entry.
            d_report = run_preflight.evaluate_dispatch_preflight(
                repo, bkl_entry, queue=[ipd_entry], host="oc"
            )
            self.assertFalse(d_report.ok)
            self.assertEqual(
                [(f.scope, f.rule) for f in d_report.repo_findings],
                [(run_preflight.SCOPE_REPO, "check.from-backlog-gate-mismatch")],
            )


class TestRunPreflightCategoryB(unittest.TestCase):
    """V-02 / V-03: Category B (item-level, SCOPE_ITEM) preflight checks."""

    def test_item_preflight_standalone_ungated_bug_and_valid_gates(self) -> None:
        # With planned release present.
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            ungated = _add_backlog(
                repo, id6="bug001", work_kind="bug", blocks_release=None
            )
            gated = _add_backlog(
                repo, id6="bug002", work_kind="bug", blocks_release="next"
            )
            exempt = _add_backlog(
                repo,
                id6="bug003",
                work_kind="bug",
                blocks_release=None,
                exempt_kind="decision",
                exempt_ref="D1",
            )
            _commit_all(repo, "add ungated, gated, and exempt bugs")

            f_ungated = run_preflight.evaluate_item_preflight(
                repo,
                _queue_entry(
                    repo,
                    id6="bug001",
                    artifact_type="backlog",
                    action="plan",
                    path=ungated,
                ),
            )
            self.assertEqual(len(f_ungated), 1)
            self.assertEqual(f_ungated[0].scope, run_preflight.SCOPE_ITEM)
            self.assertEqual(f_ungated[0].rule, "check.live-bug-ungated")
            self.assertEqual(f_ungated[0].item_id, "bug001")

            f_gated = run_preflight.evaluate_item_preflight(
                repo,
                _queue_entry(
                    repo,
                    id6="bug002",
                    artifact_type="backlog",
                    action="plan",
                    path=gated,
                ),
            )
            self.assertEqual(f_gated, ())

            f_exempt = run_preflight.evaluate_item_preflight(
                repo,
                _queue_entry(
                    repo,
                    id6="bug003",
                    artifact_type="backlog",
                    action="plan",
                    path=exempt,
                ),
            )
            self.assertEqual(f_exempt, ())

        # Without planned release present.
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=False)
            ungated = _add_backlog(
                repo, id6="bug010", work_kind="bug", blocks_release=None
            )
            _commit_all(repo, "add ungated bug with no planned release")

            f_ungated = run_preflight.evaluate_item_preflight(
                repo,
                _queue_entry(
                    repo,
                    id6="bug010",
                    artifact_type="backlog",
                    action="plan",
                    path=ungated,
                ),
            )
            self.assertEqual(len(f_ungated), 1)
            self.assertEqual(f_ungated[0].scope, run_preflight.SCOPE_ITEM)
            self.assertEqual(f_ungated[0].rule, "check.live-bug-ungated")

    def test_item_preflight_dangling_concrete_blocks_release_backlog_and_spec(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo_bkl = _make_repo(Path(td) / "repo_bkl", with_planned_release=True)
            bkl_p = _add_backlog(
                repo_bkl, id6="ftr001", work_kind="feature", blocks_release="bogus9"
            )
            _commit_all(repo_bkl, "add backlog with dangling concrete release")

            rep_bkl = run_preflight.evaluate_queue_preflight(
                repo_bkl,
                [
                    _queue_entry(
                        repo_bkl,
                        id6="ftr001",
                        artifact_type="backlog",
                        action="plan",
                        path=bkl_p,
                    )
                ],
            )
            self.assertEqual(rep_bkl.repo_findings, ())
            self.assertEqual(
                [(f.scope, f.rule, f.item_id) for f in rep_bkl.item_findings],
                [(run_preflight.SCOPE_ITEM, "check.blocks-release-dangling", "ftr001")],
            )

        with tempfile.TemporaryDirectory() as td:
            repo_spc = _make_repo(Path(td) / "repo_spc", with_planned_release=True)
            spc_p = _add_spec(
                repo_spc, id6="spc001", status="approved", blocks_release="bogus9"
            )
            _commit_all(repo_spc, "add spec with dangling concrete release")

            rep_spc = run_preflight.evaluate_queue_preflight(
                repo_spc,
                [
                    _queue_entry(
                        repo_spc,
                        id6="spc001",
                        artifact_type="spec",
                        action="plan",
                        path=spc_p,
                    )
                ],
            )
            self.assertEqual(rep_spc.repo_findings, ())
            self.assertEqual(
                [(f.scope, f.rule, f.item_id) for f in rep_spc.item_findings],
                [(run_preflight.SCOPE_ITEM, "check.blocks-release-dangling", "spc001")],
            )
            self.assertIn("aw check release-gates", rep_spc.item_findings[0].detail)
            self.assertNotIn("SPEC-PLAN-GATE-CARRY", rep_spc.item_findings[0].detail)

    def test_item_preflight_execute_durable_carrier_and_exclusions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)

            # Carrier targets in various dispositions/statuses.
            _add_plan(
                repo,
                id6="sup001",
                status="superseded",
                disposition="superseded",
                setid="carriers",
                order=1,
            )
            _add_plan(
                repo,
                id6="nex001",
                status="not-executed",
                disposition="not-executed",
                setid="carriers",
                order=2,
            )
            _add_backlog(repo, id6="prk001", status="parked", work_kind="feature")
            _add_backlog(repo, id6="don001", status="done", work_kind="feature")
            _add_plan(
                repo,
                id6="exe001",
                status="executed",
                disposition="executed",
                setid="carriers",
                order=3,
            )

            # (a) Uncarried deferred row.
            p_missing = _add_plan(
                repo,
                id6="pln001",
                status="approved",
                setid="s1",
                deferred_section="- Follow-up telemetry export left for later.",
            )
            # (b) Dangling carrier.
            p_dangling = _add_plan(
                repo,
                id6="pln002",
                status="approved",
                setid="s2",
                deferred_section="- Follow-up work.\n  - Carrier: nope99",
            )
            # (c) Abandoned terminal carriers: superseded plan, not-executed plan, parked backlog.
            p_sup = _add_plan(
                repo,
                id6="pln003",
                status="approved",
                setid="s3",
                deferred_section="- Follow-up work.\n  - Carrier: sup001",
            )
            p_nex = _add_plan(
                repo,
                id6="pln004",
                status="approved",
                setid="s4",
                deferred_section="- Follow-up work.\n  - Carrier: nex001",
            )
            p_prk = _add_plan(
                repo,
                id6="pln005",
                status="approved",
                setid="s5",
                deferred_section="- Follow-up work.\n  - Carrier: prk001",
            )
            # (d) Structured aw.question/v2 open question with no carrier.
            p_v2q = _add_plan(
                repo,
                id6="pln006",
                status="approved",
                setid="s6",
            )
            open_questions.add_question(
                repo, "pln006", _v2_question_payload("pln006", "s6"), actor="tester"
            )
            # (e) Finished carriers (done backlog + executed plan) -> info-only advisory, must pass.
            p_fin_done = _add_plan(
                repo,
                id6="pln007",
                status="approved",
                setid="s7",
                deferred_section="- Follow-up work.\n  - Carrier: don001",
            )
            p_fin_exe = _add_plan(
                repo,
                id6="pln008",
                status="approved",
                setid="s8",
                deferred_section="- Follow-up work.\n  - Carrier: exe001",
            )
            # (f) Grandfathered pre-cutover IPD -> info-only advisory, must pass.
            p_precut = _add_plan(
                repo,
                id6="pln009",
                status="approved",
                setid="s9",
                when="2026-01-01",
                deferred_section="- Legacy deferred row without carrier.",
            )
            # (g) to-review IPD queued for review -> Category C, must pass.
            p_review = _add_plan(
                repo,
                id6="pln010",
                status="to-review",
                setid="s10",
                deferred_section="- Uncarried row to be handled during review.",
            )
            _commit_all(repo, "add carrier test fixtures")

            for pid, ppath in (
                ("pln001", p_missing),
                ("pln002", p_dangling),
                ("pln003", p_sup),
                ("pln004", p_nex),
                ("pln005", p_prk),
                ("pln006", p_v2q),
            ):
                rep = run_preflight.evaluate_queue_preflight(
                    repo,
                    [
                        _queue_entry(
                            repo,
                            id6=pid,
                            artifact_type="ipd",
                            action="execute",
                            path=ppath,
                        )
                    ],
                )
                self.assertEqual(rep.repo_findings, (), pid)
                self.assertEqual(len(rep.item_findings), 1, (pid, rep))
                f = rep.item_findings[0]
                self.assertEqual(f.scope, run_preflight.SCOPE_ITEM)
                self.assertEqual(f.rule, "check.ipd-uncarried-obligation")
                self.assertEqual(f.item_id, pid)
                self.assertTrue(
                    "Carrier" in f.remedy or "Carrier-Evidence" in f.remedy,
                    (pid, f.remedy),
                )

            # Advisory finished carriers, grandfathered pre-cutover, and review action MUST pass.
            for pid, ppath, action in (
                ("pln007", p_fin_done, "execute"),
                ("pln008", p_fin_exe, "execute"),
                ("pln009", p_precut, "execute"),
                ("pln010", p_review, "review"),
            ):
                rep = run_preflight.evaluate_queue_preflight(
                    repo,
                    [
                        _queue_entry(
                            repo,
                            id6=pid,
                            artifact_type="ipd",
                            action=action,
                            path=ppath,
                        )
                    ],
                )
                self.assertTrue(rep.ok, (pid, action, rep))

    def test_item_preflight_wedged_finalize_journal(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            p_exec = _add_plan(repo, id6="pln001", status="approved", setid="s1")
            p_orch = _add_plan(
                repo,
                id6="orc001",
                status="approved",
                plan_role="orchestrator",
                setid="s2",
                order=0,
            )
            _commit_all(repo, "add plans for wedged journal test")

            for pid in ("pln001", "orc001"):
                jpath = ipd_lifecycle.finalize_journal_path(repo, pid)
                jpath.parent.mkdir(parents=True, exist_ok=True)
                jpath.write_text(
                    json.dumps(
                        {
                            "plan_id": pid,
                            "phase": ipd_lifecycle.PHASE_UNKNOWN_OUTCOME,
                        }
                    ),
                    encoding="utf-8",
                )

            rep_exec = run_preflight.evaluate_queue_preflight(
                repo,
                [
                    _queue_entry(
                        repo,
                        id6="pln001",
                        artifact_type="ipd",
                        action="execute",
                        path=p_exec,
                    )
                ],
            )
            self.assertEqual(
                [(f.scope, f.rule, f.item_id) for f in rep_exec.item_findings],
                [
                    (
                        run_preflight.SCOPE_ITEM,
                        "preflight.finalize-journal-wedged",
                        "pln001",
                    )
                ],
            )
            self.assertIn(
                ipd_lifecycle.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME,
                rep_exec.item_findings[0].detail,
            )

            rep_orch = run_preflight.evaluate_queue_preflight(
                repo,
                [
                    _queue_entry(
                        repo,
                        id6="orc001",
                        artifact_type="ipd",
                        action="orchestrate",
                        path=p_orch,
                    )
                ],
            )
            self.assertEqual(
                [(f.scope, f.rule, f.item_id) for f in rep_orch.item_findings],
                [
                    (
                        run_preflight.SCOPE_ITEM,
                        "preflight.finalize-journal-wedged",
                        "orc001",
                    )
                ],
            )

    def test_item_preflight_duplicate_id6_across_backlog_spec_ipd(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            bkl_p = _add_backlog(repo, id6="dup001", work_kind="feature")
            spc_p = _add_spec(repo, id6="dup002", status="approved")
            ipd_p = _add_plan(repo, id6="dup003", status="approved", setid="dupset")

            # Write colliding duplicate files carrying the same id6.
            bkl_dup = bkl_p.with_name(
                bkl_p.name.replace(".backlog.md", "-copy.backlog.md")
                if bkl_p.name.endswith(".backlog.md")
                else f"{bkl_p.stem}-copy{bkl_p.suffix}"
            )
            self.assertNotEqual(bkl_dup, bkl_p)
            bkl_dup.write_text(bkl_p.read_text(encoding="utf-8"), encoding="utf-8")

            spc_dup = spc_p.with_name(spc_p.name.replace(".spec.md", "-copy.spec.md"))
            self.assertNotEqual(spc_dup, spc_p)
            spc_dup.write_text(spc_p.read_text(encoding="utf-8"), encoding="utf-8")

            ipd_dup = ipd_p.with_name(ipd_p.name.replace(".ipd.md", "-copy.ipd.md"))
            self.assertNotEqual(ipd_dup, ipd_p)
            ipd_dup.write_text(ipd_p.read_text(encoding="utf-8"), encoding="utf-8")

            _commit_all(repo, "add duplicate id6 files")

            for atype, action, eid, epath in (
                ("backlog", "plan", "dup001", bkl_p),
                ("spec", "plan", "dup002", spc_p),
                ("ipd", "execute", "dup003", ipd_p),
            ):
                rep = run_preflight.evaluate_queue_preflight(
                    repo,
                    [
                        _queue_entry(
                            repo,
                            id6=eid,
                            artifact_type=atype,
                            action=action,
                            path=epath,
                        )
                    ],
                )
                rules = [f.rule for f in rep.item_findings]
                self.assertIn("preflight.duplicate-id", rules, (atype, rep))
                dup_f = next(
                    f for f in rep.item_findings if f.rule == "preflight.duplicate-id"
                )
                self.assertEqual(dup_f.scope, run_preflight.SCOPE_ITEM)
                self.assertEqual(dup_f.item_id, eid)

    def test_item_preflight_orchestrator_dirty_file_and_meta_log(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            orch_p = _add_plan(
                repo,
                id6="orc010",
                status="approved",
                plan_role="orchestrator",
                setid="orchset",
                order=0,
            )
            _commit_all(repo, "commit clean orchestrator")

            entry = _queue_entry(
                repo,
                id6="orc010",
                artifact_type="ipd",
                action="orchestrate",
                path=orch_p,
            )

            # Clean orchestrator passes.
            self.assertTrue(run_preflight.evaluate_queue_preflight(repo, [entry]).ok)

            # Uncommitted edit to plan file triggers preflight.orchestrator-dirty-file.
            orig_plan = orch_p.read_text(encoding="utf-8")
            orch_p.write_text(orig_plan + "\n<!-- dirty edit -->\n", encoding="utf-8")
            rep_dirty_plan = run_preflight.evaluate_queue_preflight(repo, [entry])
            self.assertEqual(
                [(f.scope, f.rule, f.item_id) for f in rep_dirty_plan.item_findings],
                [
                    (
                        run_preflight.SCOPE_ITEM,
                        "preflight.orchestrator-dirty-file",
                        "orc010",
                    )
                ],
            )

            # Restore plan file, dirty the companion metadata log -> still caught.
            orch_p.write_text(orig_plan, encoding="utf-8")
            meta_log = repo / ".aw" / "records" / "meta" / "orc010.jsonl"
            self.assertTrue(meta_log.is_file())
            orig_meta = meta_log.read_text(encoding="utf-8")
            meta_log.write_text(orig_meta + "\n", encoding="utf-8")
            rep_dirty_meta = run_preflight.evaluate_queue_preflight(repo, [entry])
            self.assertEqual(
                [(f.scope, f.rule, f.item_id) for f in rep_dirty_meta.item_findings],
                [
                    (
                        run_preflight.SCOPE_ITEM,
                        "preflight.orchestrator-dirty-file",
                        "orc010",
                    )
                ],
            )

    def test_dispatch_preflight_live_status_drifted_backlog_and_spec(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            bkl_p = _add_backlog(
                repo, id6="ftr020", status="graduated", work_kind="feature"
            )
            spc_draft = _add_spec(repo, id6="spc020", status="draft")
            spc_impl = _add_spec(repo, id6="spc021", status="implementing")
            _commit_all(repo, "add drifted backlog and specs")

            bkl_entry = _queue_entry(
                repo, id6="ftr020", artifact_type="backlog", action="plan", path=bkl_p
            )
            spc_draft_entry = _queue_entry(
                repo,
                id6="spc020",
                artifact_type="spec",
                action="plan",
                path=spc_draft,
            )
            spc_impl_entry = _queue_entry(
                repo,
                id6="spc021",
                artifact_type="spec",
                action="plan",
                path=spc_impl,
            )

            # evaluate_dispatch_preflight checks live status on disk.
            rep_bkl = run_preflight.evaluate_dispatch_preflight(repo, bkl_entry)
            self.assertEqual(
                [(f.scope, f.rule, f.item_id) for f in rep_bkl.item_findings],
                [
                    (
                        run_preflight.SCOPE_ITEM,
                        "preflight.backlog-status-drifted",
                        "ftr020",
                    )
                ],
            )

            rep_spc_draft = run_preflight.evaluate_dispatch_preflight(
                repo, spc_draft_entry
            )
            self.assertEqual(
                [(f.scope, f.rule, f.item_id) for f in rep_spc_draft.item_findings],
                [
                    (
                        run_preflight.SCOPE_ITEM,
                        "preflight.spec-status-drifted",
                        "spc020",
                    )
                ],
            )

            # Spec in implementing status is valid for spec production.
            rep_spc_impl = run_preflight.evaluate_dispatch_preflight(
                repo, spc_impl_entry
            )
            self.assertTrue(rep_spc_impl.ok, rep_spc_impl)


class TestRunPreflightCategoryC(unittest.TestCase):
    """V-02: Category C agent-satisfied checks and non-gating advisories must NOT block."""

    def test_category_c_agent_satisfied_and_non_gating_advisories_pass_cleanly(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            # Ensure .aw/system/layout.json is absent (a non-gating aw check all warning).
            layout_json = repo / ".aw" / "system" / "layout.json"
            if layout_json.exists():
                layout_json.unlink()

            # Clean open feature with zero linked plans yet.
            bkl_ftr = _add_backlog(
                repo,
                id6="ftr050",
                status="open",
                work_kind="feature",
            )
            # Sibling open blocker with executed carrier -> advisory check.orphaned-live-blocker.
            _add_backlog(
                repo,
                id6="ftr051",
                status="open",
                work_kind="feature",
                blocks_release="next",
                slug="orphaned-sibling",
            )
            _add_plan(
                repo,
                id6="pln051",
                status="executed",
                disposition="executed",
                from_backlog="ftr051",
                blocks_release="next",
                setid="ftr051",
            )
            # Clean approved spec with zero linked plans yet.
            spc_clean = _add_spec(repo, id6="spc050", status="approved")
            # Clean to-review IPD with uncarried deferred row and no review record.
            ipd_review = _add_plan(
                repo,
                id6="rev050",
                status="to-review",
                setid="catc1",
                deferred_section="- Deferred item awaiting reviewer disposition.",
            )
            # Finished carrier for execute plan -> advisory check.ipd-carrier-finished-unverified.
            _add_backlog(repo, id6="don050", status="done", work_kind="feature")
            # Clean approved execute IPD with all E-*/V-* pending and finished carrier advisory.
            ipd_exec = _add_plan(
                repo,
                id6="exe050",
                status="approved",
                setid="catc2",
                deferred_section="- Follow-up work.\n  - Carrier: don050",
            )
            _commit_all(repo, "add category C fixtures")

            # Confirm both advisory rules actually fire on this fixture.
            self.assertTrue(
                any(
                    d.rule == "check.orphaned-live-blocker"
                    for d in check_engine.release_gate_warnings(repo)
                )
            )
            self.assertTrue(
                any(
                    d.rule == "check.ipd-carrier-finished-unverified"
                    for d in check_engine.evaluate_durable_carrier(
                        repo,
                        plan_path=ipd_exec,
                        plan_text=ipd_exec.read_text(encoding="utf-8"),
                    )
                )
            )

            queue = [
                _queue_entry(
                    repo,
                    id6="ftr050",
                    artifact_type="backlog",
                    action="plan",
                    path=bkl_ftr,
                ),
                _queue_entry(
                    repo,
                    id6="spc050",
                    artifact_type="spec",
                    action="plan",
                    path=spc_clean,
                ),
                _queue_entry(
                    repo,
                    id6="rev050",
                    artifact_type="ipd",
                    action="review",
                    path=ipd_review,
                ),
                _queue_entry(
                    repo,
                    id6="exe050",
                    artifact_type="ipd",
                    action="execute",
                    path=ipd_exec,
                ),
            ]
            rep = run_preflight.evaluate_queue_preflight(repo, queue, host="oc")
            self.assertTrue(rep.ok, rep)


class TestRunPreflightCompanionAndFormatting(unittest.TestCase):
    """V-03: Companion-records repository handling and format_preflight_findings."""

    def test_companion_records_preflight_orchestrator_and_carrier(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target_repo, companion_repo, env = _provision_companion_repos(td_path)
            with _patched_env(env):
                records_root = companion_repo / "records"
                # Write companion orchestrator and execute IPD directly via target_repo context.
                orch_p = RecordBuilder(target_repo).plan(
                    id6="corc01",
                    title="Companion Orchestrator",
                    when="2026-10-15",
                    status="approved",
                    disposition="pending",
                    plan_role="orchestrator",
                    set="cmpset",
                    order=0,
                    slug="comp-orch",
                    scope_paths="README.md",
                    highest_e_allocated="01",
                    author="tester",
                    priority="medium",
                    work_kind="chore",
                    item_dependencies="none",
                    readiness="go-pending-approval",
                    approval="2026-10-15, human: approved",
                    history=["- 2026-10-15 approved (tester): created"],
                    body=_plan_body("corc01"),
                    raw_fields={"Concern": "Comp", "Scope": "Comp"},
                )
                assert isinstance(orch_p, Path)
                self.assertTrue(
                    str(orch_p.resolve()).startswith(str(records_root.resolve())),
                    orch_p,
                )

                exec_p = RecordBuilder(target_repo).plan(
                    id6="cexe01",
                    title="Companion Execute",
                    when="2026-10-15",
                    status="approved",
                    disposition="pending",
                    plan_role="child",
                    set="cmpset",
                    order=1,
                    slug="comp-exec",
                    scope_paths="README.md",
                    highest_e_allocated="01",
                    author="tester",
                    priority="medium",
                    work_kind="feature",
                    item_dependencies="none",
                    readiness="go-pending-approval",
                    approval="2026-10-15, human: approved",
                    history=["- 2026-10-15 approved (tester): created"],
                    body=_plan_body(
                        "cexe01",
                        deferred_section="- Uncarried companion deferred work.",
                    ),
                    raw_fields={"Concern": "Comp", "Scope": "Comp"},
                )
                assert isinstance(exec_p, Path)

                # Verify drift_location_rel_to_repo normalizes companion records paths.
                rel_orch = production_checks.drift_location_rel_to_repo(
                    str(orch_p), target_repo
                )
                self.assertTrue(
                    rel_orch.startswith(".aw/records/plans/pending/"), rel_orch
                )

                _commit_all(
                    companion_repo, "commit companion orchestrator and execute plan"
                )

                orch_entry = {
                    "id6": "corc01",
                    "artifact_type": "ipd",
                    "action": "orchestrate",
                    "status": "queued",
                    "configured_file": rel_orch,
                }
                exec_entry = {
                    "id6": "cexe01",
                    "artifact_type": "ipd",
                    "action": "execute",
                    "status": "queued",
                    "configured_file": production_checks.drift_location_rel_to_repo(
                        str(exec_p), target_repo
                    ),
                }

                # Clean companion orchestrator passes.
                self.assertTrue(
                    run_preflight.evaluate_queue_preflight(target_repo, [orch_entry]).ok
                )

                # Dirtying the orchestrator file in the companion repo is caught.
                orig_orch = orch_p.read_text(encoding="utf-8")
                orch_p.write_text(orig_orch + "\n<!-- dirty -->\n", encoding="utf-8")
                rep_dirty = run_preflight.evaluate_queue_preflight(
                    target_repo, [orch_entry]
                )
                self.assertEqual(
                    [(f.scope, f.rule, f.item_id) for f in rep_dirty.item_findings],
                    [
                        (
                            run_preflight.SCOPE_ITEM,
                            "preflight.orchestrator-dirty-file",
                            "corc01",
                        )
                    ],
                )

                # Restore plan file, dirty companion meta log -> caught in companion git root.
                orch_p.write_text(orig_orch, encoding="utf-8")
                comp_meta = records_root / "meta" / "corc01.jsonl"
                self.assertTrue(comp_meta.is_file())
                comp_meta.write_text(
                    comp_meta.read_text(encoding="utf-8") + "\n", encoding="utf-8"
                )
                rep_dirty_meta = run_preflight.evaluate_queue_preflight(
                    target_repo, [orch_entry]
                )
                self.assertEqual(
                    [
                        (f.scope, f.rule, f.item_id)
                        for f in rep_dirty_meta.item_findings
                    ],
                    [
                        (
                            run_preflight.SCOPE_ITEM,
                            "preflight.orchestrator-dirty-file",
                            "corc01",
                        )
                    ],
                )

                # Companion execute IPD with uncarried deferred row is caught.
                rep_exec = run_preflight.evaluate_queue_preflight(
                    target_repo, [exec_entry]
                )
                self.assertEqual(
                    [(f.scope, f.rule, f.item_id) for f in rep_exec.item_findings],
                    [
                        (
                            run_preflight.SCOPE_ITEM,
                            "check.ipd-uncarried-obligation",
                            "cexe01",
                        )
                    ],
                )

    def test_format_preflight_findings_grouping_and_color(self) -> None:
        empty = run_preflight.PreflightReport(findings=())
        self.assertEqual(
            run_preflight.format_preflight_findings(empty, host="oc", color=False),
            [],
        )

        report = run_preflight.PreflightReport(
            findings=(
                run_preflight.PreflightFinding(
                    scope=run_preflight.SCOPE_REPO,
                    rule="check.live-bug-ungated",
                    item_id="",
                    location=".aw/records/backlog/open/20261015-bug001-01-bug001-bug.md",
                    detail="Bug bug001 has no Blocks-Release. Dispatching guarantees BACKLOG-CROSS-TREE fail-gate.",
                    remedy="aw backlog set open bug001 --blocks-release next",
                ),
                run_preflight.PreflightFinding(
                    scope=run_preflight.SCOPE_REPO,
                    rule="preflight.foreign-merge",
                    item_id="",
                    location="",
                    detail="Active MERGE_HEAD guarantees integration refusal.",
                    remedy="Finish or abort the merge on main.",
                ),
                run_preflight.PreflightFinding(
                    scope=run_preflight.SCOPE_ITEM,
                    rule="check.ipd-uncarried-obligation",
                    item_id="pln001",
                    location=".aw/records/plans/pending/20261015-s1-01-pln001-plan.ipd.md",
                    detail="1 obligation names no durable carrier. Dispatching guarantees finalize fail-gate.",
                    remedy="Record `- Carrier: <id6>` on the deferred item.",
                ),
                run_preflight.PreflightFinding(
                    scope=run_preflight.SCOPE_ITEM,
                    rule="preflight.finalize-journal-wedged",
                    item_id="pln001",
                    location=".aw/state/runtime/transactions/ipd_finalize_pln001.json",
                    detail="Finalize journal is wedged in unknown-outcome.",
                    remedy="Inspect git history and remove the wedged journal.",
                ),
            )
        )

        plain_blocks = run_preflight.format_preflight_findings(
            report, host="agy", color=False
        )
        # Repo-wide block is separate from item-level block.
        self.assertEqual(len(plain_blocks), 2)
        repo_block, item_block = plain_blocks
        self.assertTrue(repo_block.startswith(run_preflight.RUN_PREFLIGHT_GATE_TAG))
        self.assertIn("Repository preflight failed", repo_block)
        self.assertIn("check.live-bug-ungated", repo_block)
        self.assertIn("preflight.foreign-merge", repo_block)
        self.assertIn("aw backlog set open bug001 --blocks-release next", repo_block)
        self.assertNotIn("\033[", repo_block)

        self.assertTrue(item_block.startswith(run_preflight.RUN_PREFLIGHT_GATE_TAG))
        self.assertIn("Item pln001", item_block)
        self.assertIn("check.ipd-uncarried-obligation", item_block)
        self.assertIn("preflight.finalize-journal-wedged", item_block)
        self.assertIn("Record `- Carrier: <id6>`", item_block)
        self.assertNotIn("\033[", item_block)

        colored_blocks = run_preflight.format_preflight_findings(
            report, host="agy", color=True
        )
        self.assertEqual(len(colored_blocks), 2)
        self.assertIn("\033[", colored_blocks[1])
        self.assertIn("pln001", colored_blocks[1])
        self.assertIn(run_preflight.RUN_PREFLIGHT_GATE_TAG, colored_blocks[1])

        # Single repo finding + single item finding formatting.
        single_report = run_preflight.PreflightReport(
            findings=(report.findings[0], report.findings[2])
        )
        single_blocks = run_preflight.format_preflight_findings(
            single_report, host="oc", color=False
        )
        self.assertEqual(len(single_blocks), 2)
        self.assertIn("Target:", single_blocks[0])
        self.assertIn("Problem:", single_blocks[0])
        self.assertIn("Next:", single_blocks[0])
        self.assertIn("Item pln001", single_blocks[1])
        self.assertIn("check.ipd-uncarried-obligation", single_blocks[1])

    def test_queue_preflight_dedupes_and_orders_repo_before_item(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_repo(Path(td) / "repo", with_planned_release=True)
            bug_p = _add_backlog(
                repo, id6="bug099", status="open", work_kind="bug", blocks_release=None
            )
            bkl_bad = _add_backlog(
                repo,
                id6="ftr099",
                status="open",
                work_kind="feature",
                blocks_release="bogus9",
            )
            bkl_done = _add_backlog(
                repo,
                id6="ftr098",
                status="done",
                work_kind="feature",
            )
            _commit_all(repo, "add queue ordering and dedup fixtures")

            e_bug = _queue_entry(
                repo, id6="bug099", artifact_type="backlog", action="plan", path=bug_p
            )
            e_bad = _queue_entry(
                repo, id6="ftr099", artifact_type="backlog", action="plan", path=bkl_bad
            )
            e_done = _queue_entry(
                repo,
                id6="ftr098",
                artifact_type="backlog",
                action="plan",
                path=bkl_done,
                status="executed",
            )

            # Duplicate entry and non-queued entry in queue: deduped and repo findings precede item findings.
            rep = run_preflight.evaluate_queue_preflight(
                repo, [e_bad, e_bad, e_bug, e_done], host="oc"
            )
            self.assertEqual(len(rep.repo_findings), 1)
            self.assertEqual(len(rep.item_findings), 1)
            self.assertEqual(rep.findings[0].scope, run_preflight.SCOPE_REPO)
            self.assertEqual(rep.findings[0].rule, "check.live-bug-ungated")
            self.assertEqual(rep.findings[1].scope, run_preflight.SCOPE_ITEM)
            self.assertEqual(rep.findings[1].rule, "check.blocks-release-dangling")
            self.assertEqual(rep.findings[1].item_id, "ftr099")

            # Dispatch preflight with explicit queue vs default queue=() both order repo before item.
            d_with_q = run_preflight.evaluate_dispatch_preflight(
                repo, e_bad, queue=[e_bad, e_bug], host="oc"
            )
            d_default_q = run_preflight.evaluate_dispatch_preflight(
                repo, e_bad, host="oc"
            )
            for d_rep in (d_with_q, d_default_q):
                self.assertEqual(
                    [(f.scope, f.rule) for f in d_rep.findings],
                    [
                        (run_preflight.SCOPE_REPO, "check.live-bug-ungated"),
                        (run_preflight.SCOPE_ITEM, "check.blocks-release-dangling"),
                    ],
                )


if __name__ == "__main__":
    unittest.main()
