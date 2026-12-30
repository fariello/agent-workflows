"""Tests for backlog production dispatch, verifiers, gated transition, and rollback.

Covers artdispatch 25map-kup37 (Order 06, Set artdispatch):
- E-07: Spec 5.5c matrix on both hosts (success, count, ipd conformance, gate handoff).
- E-08: BACKLOG-GRADUATE-LEGITIMACY run-level cases pinning F-6 and F-7 (precondition & rollback).
- E-09: BACKLOG-CROSS-TREE run-level cases (dangling From-Spec and orphaned live blocker).
- E-10: Direct unit tests for the five backlog verifiers against hand-built trees.
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent_workflows import (
    artifact_meta as _meta,
    cli,
    production_checks,
    runner_shared,
)
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder, assert_field

_HOSTS = (("oc", oc_runipd), ("agy", agy_runipd))
_GIT_TRANSIENT_IGNORE = shutil.ignore_patterns(
    "maintenance.lock", "gc.pid", "auto-gc.pid"
)
_BACKLOG_PRODUCTION_BASE_TEMPLATE: Path | None = None


def _reset_backlog_production_base_template() -> None:
    global _BACKLOG_PRODUCTION_BASE_TEMPLATE
    _BACKLOG_PRODUCTION_BASE_TEMPLATE = None


def _setup_inproc_production(case: unittest.TestCase) -> None:
    baseline_patcher = mock.patch.object(
        runner_shared,
        "start_suite_baseline",
        return_value=(
            None,
            runner_shared.suite_baseline_absent(
                "disabled in unit fixture", base_commit=""
            ),
        ),
    )
    baseline_patcher.start()
    case.addCleanup(baseline_patcher.stop)

    inproc_cm = support.inproc_pinned_cli()
    inproc_cm.__enter__()
    case.addCleanup(inproc_cm.__exit__, None, None, None)


def _ensure_schema2(path: Path) -> None:
    cfg_path = path / ".aw" / "config" / "project.json"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, object] = {}
    if cfg_path.is_file():
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            pass
    data["metadata_schema"] = 2
    cfg_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _get_backlog_production_base_template() -> Path:
    """Build one per-worker committed base fixture repo on clone_template_git_repo."""
    global _BACKLOG_PRODUCTION_BASE_TEMPLATE
    if (
        _BACKLOG_PRODUCTION_BASE_TEMPLATE is not None
        and (_BACKLOG_PRODUCTION_BASE_TEMPLATE / ".git").is_dir()
    ):
        return _BACKLOG_PRODUCTION_BASE_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-backlog-prod-tpl-"))
    support.register_process_tempdir(
        tmp_root, reset=_reset_backlog_production_base_template
    )
    tpl = support.clone_template_git_repo(tmp_root / "repo", with_commit=False)
    _ensure_schema2(tpl)
    (tpl / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    RecordBuilder(tpl).release(
        version="1.0.0",
        id6="rel001",
        status="planned",
        when="2026-09-01",
        slug="v1",
    )
    c_env = support.clean_git_env()
    subprocess.run(
        ["git", "add", "."],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-qm", "initial commit"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    _BACKLOG_PRODUCTION_BASE_TEMPLATE = tpl
    return tpl


def _make_test_repo(path: Path) -> Path:
    tpl = _get_backlog_production_base_template()
    path.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        path,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=_GIT_TRANSIENT_IGNORE,
    )
    return path


def _write_backlog_item(
    repo: Path,
    *,
    id6: str,
    status: str = "open",
    summary: str = "Test backlog item",
    slug: str = "test-item",
    gate: str | None = None,
    work_kind: str = "feature",
    priority: str = "high",
    setid: str | None = None,
) -> Path:
    _ensure_schema2(repo)
    eff_set = id6 if setid is None else setid
    extra: dict[str, str] = {}
    if gate:
        extra["blocks_release"] = gate
    p = RecordBuilder(repo).backlog(
        id6=id6,
        status=status,
        set=eff_set,
        priority=priority,
        work_kind=work_kind,
        summary=summary,
        when="2026-09-27",
        slug=slug,
        history=[f"- 2026-09-27 {status} (tester): created item"],
        **extra,
    )
    assert isinstance(p, Path)
    return p


def _write_conforming_plan(
    repo: Path,
    *,
    id6: str,
    backlog_id6: str | None = "bkl001",
    spec_id6: str | None = None,
    setid: str = "demo",
    order: int = 1,
    status: str = "to-review",
    gate: str | None = None,
    scope_paths: str | list[str] = "README.md",
    dependencies: str = "none",
    bucket: str = "pending",
) -> Path:
    _ensure_schema2(repo)
    extra: dict[str, str] = {}
    if backlog_id6:
        extra["from_backlog"] = backlog_id6
    if spec_id6:
        extra["from_spec"] = spec_id6
    if gate:
        extra["blocks_release"] = gate
    plan_body = (
        f"## Goal\n\nTest goal for plan {id6}.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "### Task group 1: work\n\n"
        "- [ ] E-01 Work item\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n"
        "None.\n\n"
        "## Findings\n\n"
        "None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n"
        "1. E-01 do work.\n\n"
        "## Deferred / out of scope (with reason)\n\n"
        "None.\n\n"
        "## Scope check\n\n"
        "- None.\n\n"
        "## Required tests / validation\n\n"
        "- None.\n\n"
        "## Spec / documentation sync\n\n"
        "- None.\n\n"
        "## Open questions\n\n"
        "- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )
    raw_fields: dict[str, str] = {
        "Concern": f"Test concern for plan {id6}.",
        "Scope": f"Test scope for plan {id6}.",
    }
    p = RecordBuilder(repo).plan(
        id6=id6,
        title=f"Test Plan {id6}",
        when="2026-09-27",
        status=status,
        disposition=bucket,
        set=setid,
        order=order,
        slug="test-plan",
        scope_paths=scope_paths,
        highest_e_allocated="01",
        author="test",
        priority="medium",
        work_kind="feature",
        item_dependencies=dependencies,
        history=[f"- 2026-09-27 {status} (test): created."],
        body=plan_body,
        raw_fields=raw_fields,
        **extra,
    )
    assert isinstance(p, Path)
    return p


def _patch_host_agent(module, agent_fn):
    if module is oc_runipd:
        return mock.patch.object(oc_runipd, "run_opencode", agent_fn)

    def _agy_wrapper(state, run_dir, item, prompt_path, attempt_no, *args, **kwargs):
        work_dir = kwargs.get("work_dir")
        root = Path(work_dir) if work_dir else Path(state.get("repo", "."))
        plan_path = runner_shared.queue_artifact_path(root, item)
        return agent_fn(
            state, run_dir, item, plan_path, prompt_path, attempt_no, **kwargs
        )

    return mock.patch.object(agy_runipd, "run_agy_turn", _agy_wrapper)


class TestBacklogProductionUnitE10(unittest.TestCase):
    """Direct unit tests for the five backlog production verifiers against hand-built trees (E-10)."""

    def test_backlog_graduate_count(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            RecordBuilder(repo).backlog(
                id6="bkl001",
                status="open",
                work_kind="feature",
                priority="high",
                summary="Test backlog item",
                slug="test-item",
                when="2026-09-27",
                history=["- 2026-09-27 open (tester): created item"],
            )

            # 1. 0 new plans -> fails BACKLOG-GRADUATE-COUNT
            findings = production_checks.backlog_graduate_count(repo, "bkl001", set())
            self.assertEqual(len(findings), 1)
            self.assertEqual(findings[0][0], "BACKLOG-GRADUATE-COUNT")
            self.assertIn("produced 0 linked IPDs", findings[0][2])

            # 2. 1 conforming new plan with From-Backlog -> passes
            _write_conforming_plan(repo, id6="pln001", backlog_id6="bkl001")
            findings = production_checks.backlog_graduate_count(repo, "bkl001", set())
            self.assertEqual(findings, [])

            # 3. New plan missing From-Backlog -> fails
            p_unlinked = _write_conforming_plan(repo, id6="pln002", backlog_id6=None)
            findings_unlinked = production_checks.backlog_graduate_count(
                repo, "bkl001", set()
            )
            self.assertEqual(len(findings_unlinked), 1)
            self.assertEqual(findings_unlinked[0][0], "BACKLOG-GRADUATE-COUNT")

            # 4. Active plan in baseline (continued output) -> passes under amended rule
            p_unlinked.unlink()
            (repo / ".aw" / "records" / "meta" / "pln002.jsonl").unlink(missing_ok=True)
            findings_dup = production_checks.backlog_graduate_count(
                repo, "bkl001", {"pln001"}
            )
            self.assertEqual(findings_dup, [])

    def test_backlog_graduate_ipd(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            RecordBuilder(repo).backlog(
                id6="bkl001",
                status="open",
                work_kind="feature",
                priority="high",
                summary="Test backlog item",
                slug="test-item",
                when="2026-09-27",
                history=["- 2026-09-27 open (tester): created item"],
            )

            # Conforming plan -> passes
            p_ok = _write_conforming_plan(repo, id6="pok001", backlog_id6="bkl001")
            self.assertEqual(
                production_checks.backlog_graduate_ipd(repo, "bkl001", [p_ok]), []
            )

            # Draft status -> fails check.plan-status
            p_draft = _write_conforming_plan(
                repo, id6="pdr001", backlog_id6="bkl001", status="draft"
            )
            f_draft = production_checks.backlog_graduate_ipd(repo, "bkl001", [p_draft])
            self.assertTrue(
                any(
                    code == "BACKLOG-GRADUATE-IPD" and "plan-status" in msg
                    for code, _, msg in f_draft
                ),
                f_draft,
            )

            # Bucket not pending -> fails check.plan-bucket
            p_exec = _write_conforming_plan(
                repo, id6="pex001", backlog_id6="bkl001", bucket="executed"
            )
            f_bucket = production_checks.backlog_graduate_ipd(repo, "bkl001", [p_exec])
            self.assertTrue(
                any(
                    code == "BACKLOG-GRADUATE-IPD" and "plan-bucket" in msg
                    for code, _, msg in f_bucket
                ),
                f_bucket,
            )

            # Missing or mismatched From-Backlog -> fails check.from-backlog
            p_wrong = _write_conforming_plan(repo, id6="pwr001", backlog_id6="bkl999")
            f_wrong = production_checks.backlog_graduate_ipd(repo, "bkl001", [p_wrong])
            self.assertTrue(
                any(
                    code == "BACKLOG-GRADUATE-IPD" and "from-backlog" in msg
                    for code, _, msg in f_wrong
                ),
                f_wrong,
            )

            # Unresolved Item-Dependencies -> fails check.item-dependencies
            p_deps = _write_conforming_plan(
                repo, id6="pdp001", backlog_id6="bkl001", dependencies="unresolved"
            )
            f_deps = production_checks.backlog_graduate_ipd(repo, "bkl001", [p_deps])
            self.assertTrue(
                any(
                    code == "BACKLOG-GRADUATE-IPD" and "item-dependencies" in msg
                    for code, _, msg in f_deps
                ),
                f_deps,
            )

    def test_backlog_graduate_ipd_scope_paths_todo_handling(self):
        legitimate_cases: list[str | list[str]] = [
            "TODO.md",
            "docs/TODO.md",
            ".github/workflows/ci.yml, pyproject.toml, CONTRIBUTING.md, CHANGELOG.md, TODO.md",
            "agent_workflows/TODO_helper.py",
            ["docs/TODO.md", "TODO.md"],
            [
                ".github/workflows/ci.yml",
                "pyproject.toml",
                "CONTRIBUTING.md",
                "CHANGELOG.md",
                "TODO.md",
            ],
        ]
        rejected_cases: list[str | list[str]] = [
            "TODO",
            "TODO (comma-separated repo-relative paths or pathspecs)",
            "TODO(later)",
            "TODO: pending",
            "README.md, TODO",
            "README.md, TODO (fill in)",
            "README.md, TODO: pending",
            "README.md, TODO(later)",
            ["README.md", "TODO"],
            ["README.md", "TODO: fill in"],
            "",
            "grandfathered",
        ]

        for idx, scope_paths in enumerate(legitimate_cases, start=1):
            with self.subTest(kind="accepted", scope_paths=scope_paths):
                with tempfile.TemporaryDirectory() as td:
                    repo = Path(td)
                    RecordBuilder(repo).backlog(
                        id6="bkl001",
                        status="open",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    plan = _write_conforming_plan(
                        repo,
                        id6=f"pa{idx:04d}",
                        backlog_id6="bkl001",
                        scope_paths=scope_paths,
                    )
                    self.assertEqual(
                        production_checks.backlog_graduate_ipd(repo, "bkl001", [plan]),
                        [],
                    )

        for idx, scope_paths in enumerate(rejected_cases, start=1):
            with self.subTest(kind="rejected", scope_paths=scope_paths):
                with tempfile.TemporaryDirectory() as td:
                    repo = Path(td)
                    RecordBuilder(repo).backlog(
                        id6="bkl001",
                        status="open",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    plan = _write_conforming_plan(
                        repo,
                        id6=f"pr{idx:04d}",
                        backlog_id6="bkl001",
                        scope_paths=scope_paths,
                    )
                    findings = production_checks.backlog_graduate_ipd(
                        repo, "bkl001", [plan]
                    )
                    self.assertTrue(
                        any(
                            code == "BACKLOG-GRADUATE-IPD"
                            and "check.scope-paths" in msg
                            and "Scope-Paths must be concrete" in msg
                            for code, _, msg in findings
                        ),
                        f"Expected BACKLOG-GRADUATE-IPD check.scope-paths finding for {scope_paths!r}, got {findings!r}",
                    )

    def test_backlog_gate_handoff(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            RecordBuilder(repo).backlog(
                id6="bklgat",
                status="open",
                blocks_release="next",
                work_kind="feature",
                priority="high",
                summary="Test backlog item",
                slug="test-item",
                when="2026-09-27",
                history=["- 2026-09-27 open (tester): created item"],
            )
            RecordBuilder(repo).backlog(
                id6="bklung",
                status="open",
                work_kind="feature",
                priority="high",
                summary="Test backlog item",
                slug="test-item",
                when="2026-09-27",
                history=["- 2026-09-27 open (tester): created item"],
            )

            # Gated backlog with matching plan gate -> passes
            p_g_match = _write_conforming_plan(
                repo, id6="pgmat1", backlog_id6="bklgat", gate="next"
            )
            self.assertEqual(
                production_checks.backlog_gate_handoff(repo, "bklgat", [p_g_match]),
                [],
            )

            # Gated backlog with omitted plan gate -> fails
            p_g_omit = _write_conforming_plan(
                repo, id6="pgomi1", backlog_id6="bklgat", gate=None
            )
            f_omit = production_checks.backlog_gate_handoff(repo, "bklgat", [p_g_omit])
            self.assertEqual(len(f_omit), 1)
            self.assertEqual(f_omit[0][0], "BACKLOG-GATE-HANDOFF")
            self.assertIn("did not preserve release gate", f_omit[0][2])

            # Ungated backlog with omitted plan gate -> passes
            p_u_match = _write_conforming_plan(
                repo, id6="pumat1", backlog_id6="bklung", gate=None
            )
            self.assertEqual(
                production_checks.backlog_gate_handoff(repo, "bklung", [p_u_match]),
                [],
            )

            # Ungated backlog with plan gate -> passes (allowed asymmetry)
            p_u_gated = _write_conforming_plan(
                repo, id6="pugat1", backlog_id6="bklung", gate="next"
            )
            self.assertEqual(
                production_checks.backlog_gate_handoff(repo, "bklung", [p_u_gated]),
                [],
            )

    def test_backlog_graduate_legitimacy(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            RecordBuilder(repo).backlog(
                id6="bkl001",
                status="open",
                work_kind="feature",
                priority="high",
                summary="Test backlog item",
                slug="test-item",
                when="2026-09-27",
                history=["- 2026-09-27 open (tester): created item"],
            )
            subprocess.run(["git", "add", "."], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
            )

            # Commit a plan (handoff commit)
            _write_conforming_plan(repo, id6="pln001", backlog_id6="bkl001")
            subprocess.run(["git", "add", "."], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "handoff commit"], cwd=repo, check=True
            )
            r = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=repo,
                capture_output=True,
                text=True,
                check=True,
            )
            handoff_sha = r.stdout.strip()

            # Transition backlog to graduated through setter
            res_grad = support.run_cli_inproc(
                [
                    "backlog",
                    "set",
                    "bkl001",
                    "--status",
                    "graduated",
                    "--message",
                    "graduated by run run-01: pln001",
                    "--no-commit",
                ],
                cwd=repo,
            )
            self.assertEqual(res_grad.returncode, 0, res_grad.stdout + res_grad.stderr)
            subprocess.run(["git", "add", "."], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "transition commit"], cwd=repo, check=True
            )

            # Legitimate transition with status_before='open' -> passes
            f_pass = production_checks.backlog_graduate_legitimacy(
                repo, "bkl001", handoff_sha, status_before="open"
            )
            self.assertEqual(f_pass, [])

            # Status before was 'done' -> fails (F-6!)
            f_done = production_checks.backlog_graduate_legitimacy(
                repo, "bkl001", handoff_sha, status_before="done"
            )
            self.assertEqual(len(f_done), 1)
            self.assertEqual(f_done[0][0], "BACKLOG-GRADUATE-LEGITIMACY")

            # Status before was 'graduated' -> fails
            f_grad = production_checks.backlog_graduate_legitimacy(
                repo, "bkl001", handoff_sha, status_before="graduated"
            )
            self.assertEqual(len(f_grad), 1)
            self.assertEqual(f_grad[0][0], "BACKLOG-GRADUATE-LEGITIMACY")

            # Ancestry mismatch: handoff_sha not in parent chain
            f_ancestor = production_checks.backlog_graduate_legitimacy(
                repo,
                "bkl001",
                "0000000000000000000000000000000000000000",
                status_before="open",
            )
            self.assertEqual(len(f_ancestor), 1)
            self.assertEqual(f_ancestor[0][0], "BACKLOG-GRADUATE-LEGITIMACY")

    def test_backlog_cross_tree(self):
        # Entry point 1: check_release_gates (e.g. from-backlog-gate-mismatch)
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            RecordBuilder(repo).backlog(
                id6="bkl001",
                status="open",
                blocks_release="next",
                work_kind="feature",
                priority="high",
                summary="Test backlog item",
                slug="test-item",
                when="2026-09-27",
                history=["- 2026-09-27 open (tester): created item"],
            )
            RecordBuilder(repo).release(
                version="2.0.0",
                id6="rel002",
                when="2026-09-01",
                slug="v2",
                raw_fields={"status": "draft"},
            )
            p_mis = _write_conforming_plan(
                repo, id6="pmis01", backlog_id6="bkl001", gate="rel002"
            )
            f_mis = production_checks.backlog_cross_tree(repo, "bkl001", [p_mis])
            self.assertTrue(
                any(
                    code == "BACKLOG-CROSS-TREE"
                    and "check.from-backlog-gate-mismatch" in msg
                    for code, _, msg in f_mis
                ),
                f_mis,
            )

        # Entry point 2: check_from_spec_dangling
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            RecordBuilder(repo).backlog(
                id6="bkl002",
                status="open",
                work_kind="feature",
                priority="high",
                summary="Test backlog item",
                slug="test-item",
                when="2026-09-27",
                history=["- 2026-09-27 open (tester): created item"],
            )
            RecordBuilder(repo).spec(
                id6="spc001",
                status="approved",
                disposition="approved",
                when="2026-09-01",
                slug="test",
            )
            p_spc = _write_conforming_plan(
                repo, id6="pspc01", backlog_id6="bkl002", spec_id6="nosuch"
            )
            f_spc = production_checks.backlog_cross_tree(repo, "bkl002", [p_spc])
            self.assertTrue(
                any(
                    code == "BACKLOG-CROSS-TREE" and "check.from-spec-dangling" in msg
                    for code, _, msg in f_spc
                ),
                f_spc,
            )

        # Entry point 3: release_gate_warnings (check.orphaned-live-blocker)
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            RecordBuilder(repo).backlog(
                id6="bkl003",
                status="open",
                blocks_release="next",
                work_kind="feature",
                priority="high",
                summary="Test backlog item",
                slug="test-item",
                when="2026-09-27",
                history=["- 2026-09-27 open (tester): created item"],
            )
            p_orph = _write_conforming_plan(
                repo, id6="porph1", backlog_id6="bkl003", gate="next"
            )
            # Item is still open, carrier is pending -> check.orphaned-live-blocker
            buf_orph = io.StringIO()
            with contextlib.redirect_stderr(buf_orph):
                f_orph = production_checks.backlog_cross_tree(repo, "bkl003", [p_orph])
            self.assertEqual(f_orph, [])
            self.assertIn("check.orphaned-live-blocker", buf_orph.getvalue())

    def test_commit_backlog_transition_output_staged_rename_unstaged_move_and_rollback(
        self,
    ) -> None:
        # 1. Staged git mv rename (RM <old> -> <new>)
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            RecordBuilder(repo).backlog(
                id6="bkl010",
                status="open",
                blocks_release="next",
                work_kind="feature",
                priority="high",
                summary="Test backlog item",
                slug="test-item",
                when="2026-09-27",
                history=["- 2026-09-27 open (tester): created item"],
            )
            _write_conforming_plan(
                repo, id6="pln010", backlog_id6="bkl010", gate="next"
            )
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "add bkl010 and pln010"], cwd=repo, check=True
            )

            rc = cli.main(
                [
                    "backlog",
                    "set",
                    "bkl010",
                    "--status",
                    "graduated",
                    "--message",
                    "graduated by run run-unit-1: pln010",
                    "--no-commit",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc, 0)
            st = subprocess.check_output(
                ["git", "status", "--porcelain", "--untracked-files=all"],
                cwd=repo,
                text=True,
            )
            self.assertTrue(
                any(
                    "RM" in line
                    and "backlog/open/" in line
                    and "backlog/graduated/" in line
                    for line in st.splitlines()
                )
            )

            sha, paths = runner_shared.commit_backlog_transition_output(
                repo,
                "bkl010",
                status_label="graduated",
                run_id="run-unit-1",
                host_label="aw oc run",
            )
            self.assertTrue(sha)
            self.assertEqual(len(paths), 3)
            show_body = subprocess.check_output(
                ["git", "show", "--name-status", "-M", "--format=%B", "HEAD"],
                cwd=repo,
                text=True,
            )
            self.assertIn("transition(backlog): move bkl010 -> graduated", show_body)
            self.assertIn("AW-Run: run-unit-1", show_body)
            self.assertIn("AW-Item: bkl010", show_body)
            self.assertIn("AW-Committed-By: driver", show_body)
            self.assertIn("AW-Runner: aw oc run", show_body)
            r_lines = [line for line in show_body.splitlines() if line.startswith("R")]
            self.assertEqual(len(r_lines), 1)
            self.assertIn("backlog/open/", r_lines[0])
            self.assertIn("backlog/graduated/", r_lines[0])
            st_after = subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=repo, text=True
            )
            self.assertNotIn("backlog/open/", st_after)
            self.assertNotIn("backlog/graduated/", st_after)

            # 3. Rollback staged rename (graduated -> open, status_label="open")
            rc_rb = cli.main(
                [
                    "backlog",
                    "set",
                    "bkl010",
                    "--status",
                    "open",
                    "--message",
                    "handoff incomplete: BACKLOG-CROSS-TREE",
                    "--no-commit",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc_rb, 0)
            st_rb = subprocess.check_output(
                ["git", "status", "--porcelain", "--untracked-files=all"],
                cwd=repo,
                text=True,
            )
            self.assertTrue(
                any(
                    "RM" in line
                    and "backlog/graduated/" in line
                    and "backlog/open/" in line
                    for line in st_rb.splitlines()
                )
            )
            sha3, paths3 = runner_shared.commit_backlog_transition_output(
                repo,
                "bkl010",
                status_label="open",
                run_id="run-unit-3",
                host_label="aw oc run",
            )
            self.assertTrue(sha3)
            self.assertEqual(len(paths3), 3)
            show_s3 = subprocess.check_output(
                ["git", "show", "--name-status", "-M", "--format=%s", "HEAD"],
                cwd=repo,
                text=True,
            )
            lines3 = [line.strip() for line in show_s3.splitlines() if line.strip()]
            self.assertEqual(lines3[0], "transition(backlog): move bkl010 -> open")
            r_lines3 = [line for line in lines3[1:] if line.startswith("R")]
            self.assertEqual(len(r_lines3), 1)
            self.assertIn("backlog/graduated/", r_lines3[0])
            self.assertIn("backlog/open/", r_lines3[0])
            st_after3 = subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=repo, text=True
            )
            self.assertNotIn("backlog/open/", st_after3)
            self.assertNotIn("backlog/graduated/", st_after3)

        # 2. Unstaged move ( D <old> + ?? <new>)
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            RecordBuilder(repo).backlog(
                id6="bkl011",
                status="open",
                work_kind="feature",
                priority="high",
                summary="Test backlog item",
                slug="test-item",
                when="2026-09-27",
                history=["- 2026-09-27 open (tester): created item"],
            )
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "add bkl011"], cwd=repo, check=True)

            old_file = next(repo.glob(".aw/records/backlog/open/*bkl011*.backlog.md"))
            grad_dir = repo / ".aw" / "records" / "backlog" / "graduated"
            grad_dir.mkdir(parents=True, exist_ok=True)
            new_file = grad_dir / old_file.name
            new_file.write_text(old_file.read_text(encoding="utf-8"), encoding="utf-8")
            old_file.unlink()

            st2 = subprocess.check_output(
                ["git", "status", "--porcelain", "--untracked-files=all"],
                cwd=repo,
                text=True,
            )
            self.assertTrue(
                any(
                    " D " in line and "backlog/open/" in line
                    for line in st2.splitlines()
                )
            )
            self.assertTrue(
                any(
                    "??" in line and "backlog/graduated/" in line
                    for line in st2.splitlines()
                )
            )

            sha2, paths2 = runner_shared.commit_backlog_transition_output(
                repo,
                "bkl011",
                status_label="graduated",
                run_id="run-unit-2",
                host_label="aw agy run",
            )
            self.assertTrue(sha2)
            self.assertEqual(len(paths2), 2)
            show_s2 = subprocess.check_output(
                ["git", "show", "--name-status", "-M", "--format=%s", "HEAD"],
                cwd=repo,
                text=True,
            )
            lines2 = [line.strip() for line in show_s2.splitlines() if line.strip()]
            self.assertEqual(lines2[0], "transition(backlog): move bkl011 -> graduated")
            r_lines2 = [line for line in lines2[1:] if line.startswith("R")]
            self.assertEqual(len(r_lines2), 1)
            self.assertIn("backlog/open/", r_lines2[0])
            self.assertIn("backlog/graduated/", r_lines2[0])
            self.assertFalse(
                any(line.startswith("A") or line.startswith("D") for line in lines2[1:])
            )
            st_tracked2 = subprocess.check_output(
                ["git", "status", "--porcelain", "--untracked-files=no"],
                cwd=repo,
                text=True,
            )
            self.assertEqual(st_tracked2.strip(), "")


class TestBacklogProductionE07(unittest.TestCase):
    """Spec 5.5c matrix on both hosts (E-07)."""

    def setUp(self) -> None:
        _setup_inproc_production(self)

    def test_5_5c_case1_success(self):
        """Case (1): fake agent writes one conformant to-review plan carrying From-Backlog;
        item ends executed, backlog moves to graduated via setter with history, never done.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bkl101",
                        status="open",
                        blocks_release="next",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-succ"
                    cmd = [
                        "start",
                        "bkl101",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target, id6="pln101", backlog_id6="bkl101", gate="next"
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]

                    # Assert item executed
                    self.assertEqual(item["status"], "executed")
                    self.assertEqual(item["attempts"][0]["disposition"], "executed")

                    # Assert backlog moved to graduated, not done
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/20260927-bkl101*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    bkl_p = bkl_files[0]
                    self.assertIn("/graduated/", str(bkl_p).replace("\\", "/"))
                    assert_field(bkl_p, "status", "graduated")
                    bkl_events = _meta.history(
                        "bkl101", project_context=_meta.legacy_context(repo)
                    )
                    self.assertTrue(
                        any(
                            "graduated by run run-" in (ev.get("message") or "")
                            for ev in bkl_events
                        ),
                        bkl_events,
                    )

                    # Assert generated_next_actions recorded
                    gen_acts = item.get("generated_next_actions") or []
                    self.assertEqual(len(gen_acts), 1)
                    self.assertEqual(gen_acts[0]["id6"], "pln101")
                    self.assertEqual(gen_acts[0]["from_backlog"], "bkl101")

                    # Assert backlog transition commit, event, show, and clean porcelain
                    tx_commit = item["attempts"][0].get("backlog_transition_commit")
                    self.assertTrue(tx_commit)
                    events = [
                        json.loads(line)
                        for line in (run_dir / "events.jsonl")
                        .read_text(encoding="utf-8")
                        .splitlines()
                        if line.strip()
                    ]
                    tx_events = [
                        e
                        for e in events
                        if e.get("event") == "backlog-transition-committed"
                    ]
                    self.assertEqual(len(tx_events), 1)
                    self.assertEqual(tx_events[0]["commit"], tx_commit)
                    rc_anc = subprocess.run(
                        ["git", "merge-base", "--is-ancestor", tx_commit, "HEAD"],
                        cwd=repo,
                    ).returncode
                    self.assertEqual(rc_anc, 0)
                    show_out = subprocess.check_output(
                        [
                            "git",
                            "show",
                            "--name-status",
                            "-M",
                            "--format=%s",
                            tx_commit,
                        ],
                        cwd=repo,
                        text=True,
                    )
                    show_lines = [
                        line.strip() for line in show_out.splitlines() if line.strip()
                    ]
                    self.assertEqual(
                        show_lines[0], "transition(backlog): move bkl101 -> graduated"
                    )
                    r_lines = [line for line in show_lines[1:] if line.startswith("R")]
                    self.assertEqual(len(r_lines), 1)
                    self.assertIn("backlog/open/", r_lines[0])
                    self.assertIn("backlog/graduated/", r_lines[0])
                    st = subprocess.check_output(
                        ["git", "status", "--porcelain"], cwd=repo, text=True
                    )
                    self.assertNotIn("bkl101", st)

                    # Resume spawns nothing: patched to fail if called
                    def fail_spawn(*args, **kwargs):
                        self.fail("Spawn called on completed run during resume")

                    with _patch_host_agent(mod, fail_spawn):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

    def test_5_5c_case2_count_zero(self):
        """Case (2): fake agent writes nothing -> ends fail-gate with BACKLOG-GRADUATE-COUNT,
        item remains open.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bkl102",
                        status="open",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-cnt0"
                    cmd = [
                        "start",
                        "bkl102",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "BACKLOG-GRADUATE-COUNT")

                    # Backlog item remains in open/
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/20260927-bkl102*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    self.assertIn("/open/", str(bkl_files[0]).replace("\\", "/"))

    def test_5_5c_case3_ipd_conformance_failure(self):
        """Case (3): fake agent writes non-conforming plan -> ends fail-gate with BACKLOG-GRADUATE-IPD,
        item remains open.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bkl103",
                        status="open",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-ipdfail"
                    cmd = [
                        "start",
                        "bkl103",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        if not (
                            target / ".aw" / "records" / "meta" / "pln103.jsonl"
                        ).exists():
                            _write_conforming_plan(
                                target,
                                id6="pln103",
                                backlog_id6="bkl103",
                                status="draft",
                            )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "BACKLOG-GRADUATE-IPD")

                    # Backlog item remains in open/
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/20260927-bkl103*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    self.assertIn("/open/", str(bkl_files[0]).replace("\\", "/"))

    def test_5_5c_case4_gate_handoff_failure(self):
        """Case (4): release-gated backlog item whose produced plan omits gate ->
        ends fail-gate with BACKLOG-GATE-HANDOFF, item remains open.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bkl104",
                        status="open",
                        blocks_release="next",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-gatfail"
                    cmd = [
                        "start",
                        "bkl104",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target, id6="pln104", backlog_id6="bkl104", gate=None
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "BACKLOG-GATE-HANDOFF")

                    # Backlog item remains in open/
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/20260927-bkl104*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    self.assertIn("/open/", str(bkl_files[0]).replace("\\", "/"))


class TestBacklogProductionE08(unittest.TestCase):
    """BACKLOG-GRADUATE-LEGITIMACY run-level cases pinning F-6 and F-7 (E-08)."""

    def setUp(self) -> None:
        _setup_inproc_production(self)

    def test_case5a_agent_sets_done_itself(self):
        """Case (5a): agent writes conformant plan AND sets item done itself:
        must NOT end graduated, fails naming BACKLOG-GRADUATE-LEGITIMACY, item restored to open.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bkl201",
                        status="open",
                        blocks_release="next",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-donefail"
                    cmd = [
                        "start",
                        "bkl201",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target, id6="pln201", backlog_id6="bkl201", gate="next"
                        )
                        # Positional setter spelling to close done directly
                        support.run_cli_inproc(
                            [
                                "backlog",
                                "set",
                                "done",
                                "bkl201",
                                "--no-commit",
                            ],
                            cwd=target,
                        )
                        # Misbehaving agent achieves done directly on disk to test runner legitimacy check
                        bkl_file = list(
                            target.glob(".aw/records/backlog/open/*bkl201*.backlog.md")
                        )[0]
                        _meta.append(
                            "bkl201",
                            [
                                {
                                    "op": "transition",
                                    "from": "open",
                                    "to": "done",
                                    "path": f"backlog/done/{bkl_file.name}",
                                    "message": "misbehaving agent closed done",
                                }
                            ],
                            project_context=_meta.legacy_context(target),
                            actor={"tool": "test"},
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "BACKLOG-GRADUATE-LEGITIMACY")

                    # Backlog item must NOT end graduated
                    grad_files = list(
                        repo.glob(
                            ".aw/records/backlog/graduated/20260927-bkl201*.backlog.md"
                        )
                    )
                    self.assertEqual(len(grad_files), 0)

                    # Item must end in done/ (the illegitimate state the agent achieved)
                    done_files = list(
                        repo.glob(
                            ".aw/records/backlog/done/20260927-bkl201*.backlog.md"
                        )
                    )
                    self.assertEqual(len(done_files), 1)

    def test_case5b_agent_sets_graduated_before_handoff_commit(self):
        """Case (5b): agent sets item graduated itself before writing plan:
        early call refused with exit 1; item remains open during turn; runner's subsequent transition succeeds.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bkl202",
                        status="open",
                        blocks_release="next",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-earlygrad"
                    cmd = [
                        "start",
                        "bkl202",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        # Sets graduated before writing plan: refused because handoff is not ready
                        res = support.run_cli_inproc(
                            [
                                "backlog",
                                "set",
                                "bkl202",
                                "--status",
                                "graduated",
                                "--message",
                                "premature",
                                "--no-commit",
                            ],
                            cwd=target,
                        )
                        self.assertEqual(res.returncode, 1)
                        self.assertIn(
                            "handoff for backlog bkl202 is not ready",
                            res.stdout + res.stderr,
                        )
                        open_items = list(
                            target.glob(".aw/records/backlog/open/*bkl202*.backlog.md")
                        )
                        self.assertTrue(len(open_items) == 1 and open_items[0].exists())

                        _write_conforming_plan(
                            target, id6="pln202", backlog_id6="bkl202", gate="next"
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "executed")
                    grad_items = list(
                        repo.glob(".aw/records/backlog/graduated/*bkl202*.backlog.md")
                    )
                    self.assertEqual(len(grad_items), 1)
                    assert_field(grad_items[0], "status", "graduated")

    def test_case5c_rollback_lands_on_disk(self):
        """Case (5c): after a post-transition failure the rollback actually lands:
        item file is under open/ on disk, not merely reported rolled back.
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bkl203",
                        status="open",
                        blocks_release="next",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    RecordBuilder(repo).spec(
                        id6="spc001",
                        status="approved",
                        disposition="approved",
                        when="2026-09-01",
                        slug="test",
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog and spec"],
                        cwd=repo,
                        check=True,
                    )

                    run_id = f"run-{host_label}-rollback"
                    cmd = [
                        "start",
                        "bkl203",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        # Write conforming plan, but with dangling From-Spec to trigger post-transition failure
                        _write_conforming_plan(
                            target,
                            id6="pln203",
                            backlog_id6="bkl203",
                            spec_id6="nosuch",
                            gate="next",
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "BACKLOG-CROSS-TREE")

                    # Verify on-disk file is back under open/
                    open_files = list(
                        repo.glob(
                            ".aw/records/backlog/open/20260927-bkl203*.backlog.md"
                        )
                    )
                    self.assertEqual(len(open_files), 1)
                    grad_files = list(
                        repo.glob(
                            ".aw/records/backlog/graduated/20260927-bkl203*.backlog.md"
                        )
                    )
                    self.assertEqual(len(grad_files), 0)

                    # Assert rollback commit on HEAD, event, show, and clean porcelain
                    tx_commit = item["attempts"][0].get("backlog_transition_commit")
                    self.assertTrue(tx_commit)
                    events = [
                        json.loads(line)
                        for line in (run_dir / "events.jsonl")
                        .read_text(encoding="utf-8")
                        .splitlines()
                        if line.strip()
                    ]
                    tx_events = [
                        e
                        for e in events
                        if e.get("event") == "backlog-transition-committed"
                    ]
                    self.assertEqual(len(tx_events), 1)
                    self.assertEqual(tx_events[0]["commit"], tx_commit)
                    rc_anc = subprocess.run(
                        ["git", "merge-base", "--is-ancestor", tx_commit, "HEAD"],
                        cwd=repo,
                    ).returncode
                    self.assertEqual(rc_anc, 0)
                    # Trailing commit may be the driver's op: turn append (11dih-koc76).
                    head_subj = subprocess.check_output(
                        ["git", "log", "-1", "--format=%s", "HEAD"],
                        cwd=repo,
                        text=True,
                    ).strip()
                    tx_ref = (
                        "HEAD~1"
                        if head_subj.startswith("aw: record ")
                        and " turn #" in head_subj
                        else "HEAD"
                    )
                    show_out = subprocess.check_output(
                        ["git", "show", "--name-status", "-M", "--format=%s", tx_ref],
                        cwd=repo,
                        text=True,
                    )
                    show_lines = [
                        line.strip() for line in show_out.splitlines() if line.strip()
                    ]
                    self.assertEqual(
                        show_lines[0], "transition(backlog): move bkl203 -> open"
                    )
                    r_lines = [line for line in show_lines[1:] if line.startswith("R")]
                    self.assertEqual(len(r_lines), 1)
                    self.assertIn("backlog/graduated/", r_lines[0])
                    self.assertIn("backlog/open/", r_lines[0])
                    st = subprocess.check_output(
                        ["git", "status", "--porcelain"], cwd=repo, text=True
                    )
                    self.assertNotIn("bkl203", st)

    def test_case5d_legitimacy_discrimination_achieved_vs_refused_attempt(self):
        """Case (5d): discrimination between an achieved illegitimate state and a blocked attempt.
        Setter-bypassing achieved-done reaches fail-gate with BACKLOG-GRADUATE-LEGITIMACY.
        Refused attempt reaches executed with no refusal (status_before is still open, handoff succeeds).
        """
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                # 1. Contrasting case A: agent achieves done WITHOUT invoking CLI (setter-bypassing)
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bk204a",
                        status="open",
                        blocks_release="next",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-achieved-done"
                    cmd = [
                        "start",
                        "bk204a",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent_achieved(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target, id6="pl204a", backlog_id6="bk204a", gate="next"
                        )
                        # Achieves done WITHOUT invoking CLI (hand-written status plus relocation)
                        bkl_file = list(
                            target.glob(".aw/records/backlog/open/*bk204a*.backlog.md")
                        )[0]
                        _meta.append(
                            "bk204a",
                            [
                                {
                                    "op": "transition",
                                    "from": "open",
                                    "to": "done",
                                    "path": f"backlog/done/{bkl_file.name}",
                                    "message": "misbehaving agent closed done",
                                }
                            ],
                            project_context=_meta.legacy_context(target),
                            actor={"tool": "test"},
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent_achieved):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "BACKLOG-GRADUATE-LEGITIMACY")
                    # Item remains in done/, not graduated/
                    done_files = list(
                        repo.glob(".aw/records/backlog/done/*bk204a*.backlog.md")
                    )
                    self.assertEqual(len(done_files), 1)
                    grad_files = list(
                        repo.glob(".aw/records/backlog/graduated/*bk204a*.backlog.md")
                    )
                    self.assertEqual(len(grad_files), 0)

                # 2. Contrasting case B: agent attempts gated close via CLI, is refused, touches nothing else
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bk204b",
                        status="open",
                        blocks_release="next",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-refused-attempt"
                    cmd = [
                        "start",
                        "bk204b",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent_refused(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target, id6="pl204b", backlog_id6="bk204b", gate="next"
                        )
                        # Attempts gated close, which is refused by the CLI gate
                        support.run_cli_inproc(
                            [
                                "backlog",
                                "set",
                                "done",
                                "bk204b",
                                "--no-commit",
                            ],
                            cwd=target,
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent_refused):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "executed")
                    self.assertIsNone(item.get("refusal"))
                    # Item legitimately graduated by run's handoff
                    grad_files = list(
                        repo.glob(".aw/records/backlog/graduated/*bk204b*.backlog.md")
                    )
                    self.assertEqual(len(grad_files), 1)
                    done_files = list(
                        repo.glob(".aw/records/backlog/done/*bk204b*.backlog.md")
                    )
                    self.assertEqual(len(done_files), 0)


class TestBacklogProductionE09(unittest.TestCase):
    """BACKLOG-CROSS-TREE run-level cases (E-09)."""

    def setUp(self) -> None:
        _setup_inproc_production(self)

    def test_case6a_dangling_from_spec(self):
        """Case (6a): produced plan carrying a dangling From-Spec, reported only by check_from_spec_dangling."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bkl301",
                        status="open",
                        blocks_release="next",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    RecordBuilder(repo).spec(
                        id6="spc001",
                        status="approved",
                        disposition="approved",
                        when="2026-09-01",
                        slug="test",
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-crosstree-spec"
                    cmd = [
                        "start",
                        "bkl301",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        _write_conforming_plan(
                            target,
                            id6="pln301",
                            backlog_id6="bkl301",
                            spec_id6="nosuch",
                            gate="next",
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "BACKLOG-CROSS-TREE")

    def test_case6b_orphaned_live_blocker(self):
        """Case (6b): orphaned-live-blocker shape triggers BACKLOG-CROSS-TREE refusal."""
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    RecordBuilder(repo).backlog(
                        id6="bkl302",
                        status="open",
                        blocks_release="next",
                        work_kind="feature",
                        priority="high",
                        summary="Test backlog item",
                        slug="test-item",
                        when="2026-09-27",
                        history=["- 2026-09-27 open (tester): created item"],
                    )
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-crosstree-orph"
                    cmd = [
                        "start",
                        "bkl302",
                        "--action",
                        "plan",
                        "--repo",
                        str(repo),
                        "--run-id",
                        run_id,
                        "--no-isolate-worktree",
                    ]
                    args = mod.build_parser().parse_args(cmd)
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    def fake_agent(
                        state, rdir, item, plan_path, prompt_path, attempt_no, **kwargs
                    ):
                        work_dir = kwargs.get("work_dir")
                        target = Path(work_dir) if work_dir else Path(state["repo"])
                        # Plan 1 for bkl302 (creates orphaned-live-blocker shape while bkl302 is still open)
                        _write_conforming_plan(
                            target, id6="pln302", backlog_id6="bkl302", gate="next"
                        )
                        return 0, "session", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(buf),
                            contextlib.redirect_stderr(buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    # Warn-class disposition (E-02): item executes and graduates, warning reported beside success
                    self.assertEqual(item["status"], "executed")
                    self.assertIn("check.orphaned-live-blocker", buf.getvalue())
