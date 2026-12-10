"""Behavioral tests for BACKLOG-GRADUATE-IPD bounded correction turns and BACKLOG-GRADUATE remedies.

Covers IPD 35bis-yuz15 (backlog 64nov-jep56):
- format_backlog_graduate_ipd_remedy and backlog_graduate_ipd lane normalization (never '.'),
  --retry-incomplete, and single-item re-run instructions;
- backlog_graduate_count split zero-IPD vs unlinked-plan messaging;
- build_production_set_correction_prompt for BACKLOG-GRADUATE-IPD-only and mixed Set+IPD findings;
- commit_backlog_production_output Pass 2 metadata-only (.jsonl) commit admission for newly produced
  and continued pending IPDs;
- end-to-end bounded correction turns across both oc and agy hosts in isolated lane worktrees:
  - check.scope-paths repaired via real `aw ipd scope set` (metadata-only .jsonl fix);
  - check.plan-status repaired via real `aw ipd set to-review`;
  - exhaustion preserving the lane with aligned reason/remedy/stderr (no '.' and no absolute path leaks);
  - --retry-budget 0 failing with zero correction turns;
  - BACKLOG-GRADUATE-COUNT remaining non-retryable with zero correction turns.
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
from unittest import mock

from agent_workflows import (
    artifact_meta as _meta,
    cli,
    production_checks,
    runner_shared as rs,
)
from agent_workflows.migrations import chain as _chain
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests.record_builder import RecordBuilder, assert_field

_HOSTS = (("oc", oc_runipd), ("agy", agy_runipd))


def _make_test_repo(path: Path) -> Path:
    from tests.repo_template import copy_template_repo

    copy_template_repo(path)
    _chain.write_metadata_schema(path, 2)
    (path / ".gitignore").write_text(
        ".aw/state/\n.aw/records/runs/\n.aw/worktrees/\n",
        encoding="utf-8",
    )
    (path / "README.md").write_text("# Test Repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=path, check=True)
    subprocess.run(["git", "commit", "-qm", "initial commit"], cwd=path, check=True)
    return path


def _write_backlog(
    repo: Path,
    *,
    id6: str,
    setid: str = "fixset",
    status: str = "open",
) -> Path:
    p = RecordBuilder(repo).backlog(
        id6=id6,
        status=status,
        set_name=setid,
        when="2026-12-10",
        summary=f"Backlog item {id6}",
        slug=f"item-{id6}",
        work_kind="feature",
        priority="medium",
    )
    assert isinstance(p, Path)
    return p


def _write_child_plan(
    repo: Path,
    *,
    id6: str,
    backlog_id6: str | None,
    setid: str = "fixset",
    order: int = 1,
    status: str = "to-review",
    scope_paths: str = "README.md",
    dependencies: str = "none",
) -> Path:
    body = (
        f"## Goal\n\nImplement child plan {id6}.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "Execution-state rule: mark performed only after doing it.\n\n"
        "### Task group 1: work\n\n"
        "- [ ] E-01 Perform scoped change\n"
        "  - Depends on: none\n"
        "  - Expected outcome: README updated.\n"
        "  - Execution state: pending\n\n"
        "## Project conventions discovered (Step 0)\n\n- None.\n\n"
        "## Findings\n\n- None.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. Update README.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- None.\n\n"
        "## Required tests / validation\n\n- None.\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\n- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "Validation-state rule: inspect evidence.\n\n"
        "- [ ] V-01 validates E-01\n"
        "  - Required evidence: Pasted diff output.\n"
        "  - Observed evidence:\n"
        "  - Result: pending\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )
    built = RecordBuilder(repo).plan(
        id6=id6,
        plan_role="child",
        title=f"Child Plan {id6}",
        author="test",
        when="2026-12-10",
        set_name=setid,
        order=order,
        status=status,
        scope_paths=scope_paths,
        item_dependencies=dependencies,
        priority="medium",
        work_kind="feature",
        slug=f"child-{id6}",
        from_backlog=backlog_id6,
        history=[f"- 2026-12-10 {status} (test): created."],
        raw_fields={"Concern": f"Concern {id6}", "Scope": f"Scope {id6}"},
        body=body,
    )
    assert isinstance(built, Path)
    return built


def _patch_host_agent(module: Any, agent_fn: Any) -> Any:
    if module is oc_runipd:
        return mock.patch.object(oc_runipd, "run_opencode", agent_fn)

    def _agy_wrapper(
        state: Any,
        run_dir: Any,
        item: Any,
        prompt_path: Any,
        attempt_no: Any,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        work_dir = kwargs.get("work_dir")
        root = Path(work_dir) if work_dir else Path(state.get("repo", "."))
        plan_path = rs.queue_artifact_path(root, item)
        return agent_fn(
            state, run_dir, item, plan_path, prompt_path, attempt_no, **kwargs
        )

    return mock.patch.object(agy_runipd, "run_agy_turn", _agy_wrapper)


class TestBacklogGraduateRemediesAndMessages(unittest.TestCase):
    """Unit and behavioral tests for production_checks and runner_shared helpers."""

    def test_backlog_graduate_count_zero_ipd_vs_unlinked_messages(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            _write_backlog(repo, id6="bkl001")

            # (a) Zero IPDs authored at all
            f_zero = production_checks.backlog_graduate_count(
                repo, "bkl001", set(), host="agy"
            )
            self.assertEqual(len(f_zero), 1)
            code, subj, msg = f_zero[0]
            self.assertEqual(code, "BACKLOG-GRADUATE-COUNT")
            self.assertEqual(subj, "bkl001")
            self.assertIn("produced 0 linked IPDs", msg)
            self.assertIn("carrying From-Backlog", msg)
            self.assertIn("inspect the turn log", msg)
            self.assertIn("aw agy run bkl001", msg)
            self.assertNotIn("Quarantine the action", msg)
            self.assertNotIn("reconcile them", msg)
            self.assertNotIn("run aw check all", msg)

            # (b) Zero linked IPDs because unlinked/mislinked plans were written
            _write_child_plan(repo, id6="unl002", backlog_id6=None, order=2)
            _write_child_plan(repo, id6="unl001", backlog_id6="bkl999", order=1)
            f_unlinked = production_checks.backlog_graduate_count(
                repo, "bkl001", set(), host="oc"
            )
            self.assertEqual(len(f_unlinked), 1)
            code_u, subj_u, msg_u = f_unlinked[0]
            self.assertEqual(code_u, "BACKLOG-GRADUATE-COUNT")
            self.assertEqual(subj_u, "bkl001")
            self.assertIn("produced 0 linked IPDs", msg_u)
            self.assertIn("unl001, unl002", msg_u)
            self.assertIn("carrying From-Backlog", msg_u)
            self.assertIn("Quarantine the action", msg_u)
            self.assertIn("reconcile them", msg_u)
            self.assertIn("run aw check all", msg_u)
            self.assertIn("aw oc run bkl001", msg_u)

    def test_backlog_graduate_ipd_remedy_formatting_and_lane_normalization(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            lane_wt = repo / ".aw" / "worktrees" / "bkl010"
            lane_wt.mkdir(parents=True, exist_ok=True)
            _write_backlog(lane_wt, id6="bkl010")
            bad_plan = _write_child_plan(
                lane_wt,
                id6="pln010",
                backlog_id6="bkl010",
                scope_paths="TODO",
            )

            # Isolated call passing lane_wt as repo and main repo as base_repo
            findings = production_checks.backlog_graduate_ipd(
                lane_wt,
                "bkl010",
                [bad_plan],
                host="agy",
                run_id="run-123",
                lane_worktree=lane_wt,
                base_repo=repo,
                host_command="aw agy run",
            )
            self.assertGreaterEqual(len(findings), 1)
            self.assertTrue(
                any("check.scope-paths" in msg for _c, _s, msg in findings),
                findings,
            )
            for code, subj, msg in findings:
                self.assertEqual(code, "BACKLOG-GRADUATE-IPD")
                self.assertEqual(subj, "pln010")
                self.assertIn("preserved lane worktree .aw/worktrees/bkl010", msg)
                self.assertNotIn("worktree .,", msg)
                self.assertNotIn(str(repo), msg)
                self.assertIn("aw agy run resume run-123 --retry-incomplete", msg)
                self.assertIn("or re-run single item: aw agy run bkl010", msg)

            # Already-relative path preserved
            rel_rem = production_checks.format_backlog_graduate_ipd_remedy(
                repo,
                "bkl010",
                host="oc",
                run_id="run-456",
                lane_worktree=".aw/worktrees/bkl010",
            )
            self.assertEqual(
                rel_rem,
                "Fix it in preserved lane worktree .aw/worktrees/bkl010, then: "
                "aw oc run resume run-456 --retry-incomplete "
                "(or re-run single item: aw oc run bkl010)",
            )

            # Never emits "." when relative "." is passed
            dot_rem = production_checks.format_backlog_graduate_ipd_remedy(
                repo,
                "bkl010",
                host="oc",
                run_id="",
                lane_worktree=".",
            )
            self.assertEqual(dot_rem, "Fix it, then: aw oc run bkl010")
            self.assertNotIn("worktree .", dot_rem)

            # Equal repo path falls back to non-dot string rather than emitting "."
            eq_rem = production_checks.format_backlog_graduate_ipd_remedy(
                repo,
                "bkl010",
                host="oc",
                run_id="run-789",
                lane_worktree=repo,
            )
            self.assertNotIn("worktree .,", eq_rem)
            self.assertIn("aw oc run resume run-789 --retry-incomplete", eq_rem)

    def test_correction_prompt_backlog_graduate_ipd_only_and_mixed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            decision = rs.ProductionSetRetryDecision(
                retry=True,
                exhausted=False,
                reason="retry",
                attempts=0,
                budget=2,
                key="bkl020:production-set-attempt-1",
            )

            # 1. BACKLOG-GRADUATE-IPD only
            ipd_findings = [
                (
                    "BACKLOG-GRADUATE-IPD",
                    "pln020",
                    "[BACKLOG-GRADUATE-IPD] IPD pln020 generated from backlog bkl020 fails check.scope-paths: Scope-Paths must be concrete.",
                )
            ]
            prompt_ipd = rs.build_production_set_correction_prompt(
                {"id6": "bkl020"},
                ipd_findings,
                repo,
                attempt_no=1,
                decision=decision,
            )
            self.assertIn(
                "# Correction Turn: Production IPD Conformance for bkl020", prompt_ipd
            )
            self.assertIn("### Plan `pln020` (BACKLOG-GRADUATE-IPD)", prompt_ipd)
            self.assertIn("check.scope-paths", prompt_ipd)
            self.assertIn("aw ipd scope set", prompt_ipd)
            self.assertIn("aw ipd dependencies set", prompt_ipd)
            self.assertIn("aw ipd set to-review", prompt_ipd)
            self.assertIn("aw ipd lint --phase review-finalize <plan>", prompt_ipd)
            self.assertNotIn(
                "Assign the quoted obligation by id6 to a child in the table",
                prompt_ipd,
            )
            self.assertEqual(prompt_ipd.count(rs.FIX_IT_RULE_TEXT), 1)

            # 2. Mixed BACKLOG-GRADUATE-SET + BACKLOG-GRADUATE-IPD
            mixed_findings = [
                (
                    "BACKLOG-GRADUATE-SET",
                    "orc020",
                    "[BACKLOG-GRADUATE-SET] Orchestrator orc020 not ready",
                ),
                (
                    "BACKLOG-GRADUATE-IPD",
                    "pln020",
                    "[BACKLOG-GRADUATE-IPD] IPD pln020 fails check.plan-status: draft",
                ),
            ]
            prompt_mixed = rs.build_production_set_correction_prompt(
                {"id6": "bkl020"},
                mixed_findings,
                repo,
                attempt_no=1,
                decision=decision,
            )
            self.assertIn(
                "# Correction Turn: Production Set Verification for bkl020",
                prompt_mixed,
            )
            self.assertIn(
                "Every whole-Set obligation must name the child that performs it",
                prompt_mixed,
            )
            self.assertIn("never delete the checklist", prompt_mixed)
            self.assertIn(
                "### Orchestrator `orc020` (BACKLOG-GRADUATE-SET)", prompt_mixed
            )
            self.assertIn("### Plan `pln020` (BACKLOG-GRADUATE-IPD)", prompt_mixed)
            self.assertIn("aw ipd scope set", prompt_mixed)
            self.assertEqual(prompt_mixed.count(rs.FIX_IT_RULE_TEXT), 1)

    def test_scope_paths_retry_commits_metadata_only_fix_for_new_and_continued_plans(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _make_test_repo(Path(td))
            _write_backlog(repo, id6="bkl030")
            # Pre-existing continued plan and unrelated baseline plan
            _write_child_plan(
                repo,
                id6="cnt030",
                backlog_id6="bkl030",
                scope_paths="TODO",
                order=1,
            )
            _write_child_plan(
                repo,
                id6="bas030",
                backlog_id6="bkl999",
                scope_paths="README.md",
                order=2,
            )
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "baseline plans"], cwd=repo, check=True
            )
            baseline_ids = {"cnt030", "bas030"}
            continued_ids = {"cnt030"}

            # Turn 1 creates a new plan with Scope-Paths: TODO and commits it
            _write_child_plan(
                repo,
                id6="new030",
                backlog_id6="bkl030",
                scope_paths="TODO",
                order=3,
            )
            sha1, committed1, oos1 = rs.commit_backlog_production_output(
                repo,
                "bkl030",
                baseline_ids,
                host_label="aw oc run",
                run_id="run-meta-1",
                continued_plan_ids=continued_ids,
            )
            self.assertIsNotNone(sha1)
            self.assertEqual(oos1, ())
            self.assertTrue(any("new030" in p for p in committed1))

            # Turn 2 fixes Scope-Paths via real CLI with --agent (leaves ONLY .aw/records/meta/*.jsonl dirty)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc1 = cli.main(
                    [
                        "ipd",
                        "scope",
                        "set",
                        "new030",
                        "README.md",
                        "--agent",
                        "--dir",
                        str(repo),
                    ]
                )
                rc2 = cli.main(
                    [
                        "ipd",
                        "scope",
                        "set",
                        "cnt030",
                        "README.md",
                        "--agent",
                        "--dir",
                        str(repo),
                    ]
                )
            self.assertEqual(rc1, 0)
            self.assertEqual(rc2, 0)

            # Confirm only .jsonl files are dirty
            porcelain = subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=repo, text=True
            )
            self.assertIn(".aw/records/meta/new030.jsonl", porcelain)
            self.assertIn(".aw/records/meta/cnt030.jsonl", porcelain)
            self.assertNotIn(".ipd.md", porcelain)

            sha2, committed2, oos2 = rs.commit_backlog_production_output(
                repo,
                "bkl030",
                baseline_ids,
                host_label="aw oc run",
                run_id="run-meta-1",
                continued_plan_ids=continued_ids,
            )
            self.assertIsNotNone(sha2)
            self.assertEqual(oos2, ())
            self.assertIn(".aw/records/meta/new030.jsonl", committed2)
            self.assertIn(".aw/records/meta/cnt030.jsonl", committed2)

            # Negative control: unrelated baseline plan meta log stays out_of_scope
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc3 = cli.main(
                    [
                        "ipd",
                        "scope",
                        "set",
                        "bas030",
                        "README.md",
                        "--agent",
                        "--dir",
                        str(repo),
                    ]
                )
            self.assertEqual(rc3, 0)
            sha3, committed3, oos3 = rs.commit_backlog_production_output(
                repo,
                "bkl030",
                baseline_ids,
                host_label="aw oc run",
                run_id="run-meta-1",
                continued_plan_ids=continued_ids,
            )
            self.assertIsNone(sha3)
            self.assertEqual(committed3, ())
            self.assertIn(".aw/records/meta/bas030.jsonl", oos3)


class TestBacklogGraduateIpdRetryEndToEnd(unittest.TestCase):
    """End-to-end bounded correction and remedy alignment tests across oc and agy."""

    def test_scope_paths_retry_isolated_fixed_on_first_correction_both_hosts(
        self,
    ) -> None:
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog(repo, id6="bkl101", setid="fixsc1")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-scope-fix"
                    args = mod.build_parser().parse_args(
                        [
                            "start",
                            "bkl101",
                            "--action",
                            "plan",
                            "--repo",
                            str(repo),
                            "--run-id",
                            run_id,
                            "--retry-budget",
                            "2",
                        ]
                    )
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    turn_counter = [0]
                    captured_prompts: list[str] = []

                    def fake_agent(
                        state: Any,
                        rdir: Any,
                        item: Any,
                        plan_path: Any,
                        prompt_path: Any,
                        attempt_no: Any,
                        **kwargs: Any,
                    ) -> tuple[int, str, Path, list[str]]:
                        turn_counter[0] += 1
                        captured_prompts.append(
                            Path(prompt_path).read_text(encoding="utf-8")
                        )
                        target = Path(kwargs.get("work_dir") or state["repo"])
                        if turn_counter[0] == 1:
                            _write_child_plan(
                                target,
                                id6="pln101",
                                backlog_id6="bkl101",
                                setid="fixsc1",
                                scope_paths="TODO",
                            )
                        else:
                            # Metadata-only repair via real `aw ipd scope set --agent`
                            # so only `.aw/records/meta/pln101.jsonl` is dirty for the driver to commit.
                            rc = cli.main(
                                [
                                    "ipd",
                                    "scope",
                                    "set",
                                    "pln101",
                                    "README.md",
                                    "--agent",
                                    "--dir",
                                    str(target),
                                ]
                            )
                            self.assertEqual(rc, 0)
                            dirty_after = subprocess.check_output(
                                ["git", "status", "--porcelain"],
                                cwd=target,
                                text=True,
                            )
                            self.assertIn(".aw/records/meta/pln101.jsonl", dirty_after)
                            self.assertNotIn(".ipd.md", dirty_after)
                        return 0, f"sess-{host_label}-1", rdir / "log.txt", ["cmd"]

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
                    self.assertEqual(item["status"], "executed", buf.getvalue())
                    self.assertEqual(turn_counter[0], 2)
                    self.assertEqual(rs.production_set_retry_attempts(item), 1)
                    self.assertIn(
                        "Correction Turn: Production IPD Conformance for bkl101",
                        captured_prompts[1],
                    )
                    self.assertIn("check.scope-paths", captured_prompts[1])
                    self.assertIn("aw ipd scope set", captured_prompts[1])

                    # Integrated onto main: backlog graduated and plan carries concrete Scope-Paths
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/20261210-fixsc1*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    self.assertIn("/graduated/", str(bkl_files[0]).replace("\\", "/"))
                    assert_field(bkl_files[0], "status", "graduated")
                    st_pln = _meta.read(
                        "pln101", project_context=_meta.legacy_context(repo)
                    )
                    self.assertEqual(st_pln.fields.get("scope_paths"), ["README.md"])

    def test_plan_status_retry_isolated_fixed_on_first_correction_both_hosts(
        self,
    ) -> None:
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog(repo, id6="bkl102", setid="fixst1")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-status-fix"
                    args = mod.build_parser().parse_args(
                        [
                            "start",
                            "bkl102",
                            "--action",
                            "plan",
                            "--repo",
                            str(repo),
                            "--run-id",
                            run_id,
                            "--retry-budget",
                            "2",
                        ]
                    )
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    turn_counter = [0]

                    def fake_agent(
                        state: Any,
                        rdir: Any,
                        item: Any,
                        plan_path: Any,
                        prompt_path: Any,
                        attempt_no: Any,
                        **kwargs: Any,
                    ) -> tuple[int, str, Path, list[str]]:
                        turn_counter[0] += 1
                        target = Path(kwargs.get("work_dir") or state["repo"])
                        if turn_counter[0] == 1:
                            _write_child_plan(
                                target,
                                id6="pln102",
                                backlog_id6="bkl102",
                                setid="fixst1",
                                status="draft",
                            )
                        else:
                            rc = cli.main(
                                [
                                    "ipd",
                                    "set",
                                    "to-review",
                                    "pln102",
                                    "--message",
                                    "ready for review",
                                    "--yes",
                                    "--no-commit",
                                    "--dir",
                                    str(target),
                                ]
                            )
                            self.assertEqual(rc, 0)
                        return 0, f"sess-{host_label}-2", rdir / "log.txt", ["cmd"]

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
                    self.assertEqual(item["status"], "executed", buf.getvalue())
                    self.assertEqual(turn_counter[0], 2)
                    self.assertEqual(rs.production_set_retry_attempts(item), 1)

                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/20261210-fixst1*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    self.assertIn("/graduated/", str(bkl_files[0]).replace("\\", "/"))
                    pln_files = list(
                        repo.glob(".aw/records/plans/pending/*pln102*.ipd.md")
                    )
                    self.assertEqual(len(pln_files), 1)
                    assert_field(pln_files[0], "status", "to-review")

    def test_backlog_graduate_ipd_exhausted_isolated_aligned_remedies_both_hosts(
        self,
    ) -> None:
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog(repo, id6="bkl103", setid="fixex1")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-ipd-exh"
                    args = mod.build_parser().parse_args(
                        [
                            "start",
                            "bkl103",
                            "--action",
                            "plan",
                            "--repo",
                            str(repo),
                            "--run-id",
                            run_id,
                            "--retry-budget",
                            "2",
                        ]
                    )
                    out_buf = io.StringIO()
                    err_buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(out_buf),
                        contextlib.redirect_stderr(err_buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    turn_counter = [0]

                    def fake_agent(
                        state: Any,
                        rdir: Any,
                        item: Any,
                        plan_path: Any,
                        prompt_path: Any,
                        attempt_no: Any,
                        **kwargs: Any,
                    ) -> tuple[int, str, Path, list[str]]:
                        turn_counter[0] += 1
                        target = Path(kwargs.get("work_dir") or state["repo"])
                        if turn_counter[0] == 1:
                            _write_child_plan(
                                target,
                                id6="pln103",
                                backlog_id6="bkl103",
                                setid="fixex1",
                                scope_paths="TODO",
                            )
                        return 0, f"sess-{host_label}-3", rdir / "log.txt", ["cmd"]

                    with _patch_host_agent(mod, fake_agent):
                        with (
                            contextlib.redirect_stdout(out_buf),
                            contextlib.redirect_stderr(err_buf),
                        ):
                            mod.run_queue(run_dir, retry_incomplete=False)

                    state = json.loads(
                        (run_dir / "state.json").read_text(encoding="utf-8")
                    )
                    item = state["queue"][0]
                    self.assertEqual(item["status"], "fail-gate")
                    self.assertEqual(turn_counter[0], 3)
                    self.assertEqual(rs.production_set_retry_attempts(item), 2)

                    # Preserved isolated lane worktree exists on disk under .aw/worktrees/
                    self.assertEqual(item.get("preserved_lane_id"), "bkl103", item)
                    self.assertTrue(item.get("preserved_worktree"), item)
                    lane_dir = repo / ".aw" / "worktrees" / "bkl103"
                    self.assertTrue(
                        lane_dir.is_dir(),
                        list((repo / ".aw" / "worktrees").iterdir()),
                    )

                    expected_cmd = f"aw {host_label} run"
                    expected_lane_rel = ".aw/worktrees/bkl103"
                    expected_remedy = (
                        f"Fix it in preserved lane worktree {expected_lane_rel}, then: "
                        f"{expected_cmd} resume {run_id} --retry-incomplete "
                        f"(or re-run single item: {expected_cmd} bkl103)"
                    )

                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "BACKLOG-GRADUATE-IPD")
                    reason = str(refusal.get("reason") or "")
                    remedy = str(refusal.get("remedy") or "")
                    stderr_text = err_buf.getvalue()

                    self.assertEqual(remedy, expected_remedy)
                    self.assertIn(
                        "correction budget exhausted (2 correction turns spent)", reason
                    )
                    self.assertTrue(reason.endswith(expected_remedy), reason)
                    self.assertIn(expected_remedy, stderr_text)

                    # No "." placeholder and no absolute host path leaks
                    for surface in (reason, remedy, stderr_text):
                        self.assertNotIn("worktree .,", surface)
                    for surface in (reason, remedy):
                        self.assertNotIn(str(repo), surface)
                        self.assertNotIn(str(repo.resolve()), surface)

                    # Backlog item remains open
                    bkl_files = list(
                        repo.glob(".aw/records/backlog/**/20261210-fixex1*.backlog.md")
                    )
                    self.assertEqual(len(bkl_files), 1)
                    self.assertIn("/open/", str(bkl_files[0]).replace("\\", "/"))

    def test_backlog_graduate_ipd_retry_budget_zero_no_correction_both_hosts(
        self,
    ) -> None:
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog(repo, id6="bkl104", setid="fixb00")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-ipd-b0"
                    args = mod.build_parser().parse_args(
                        [
                            "start",
                            "bkl104",
                            "--action",
                            "plan",
                            "--repo",
                            str(repo),
                            "--run-id",
                            run_id,
                            "--retry-budget",
                            "0",
                            "--no-isolate-worktree",
                        ]
                    )
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    turn_counter = [0]

                    def fake_agent(
                        state: Any,
                        rdir: Any,
                        item: Any,
                        plan_path: Any,
                        prompt_path: Any,
                        attempt_no: Any,
                        **kwargs: Any,
                    ) -> tuple[int, str, Path, list[str]]:
                        turn_counter[0] += 1
                        target = Path(kwargs.get("work_dir") or state["repo"])
                        _write_child_plan(
                            target,
                            id6="pln104",
                            backlog_id6="bkl104",
                            setid="fixb00",
                            scope_paths="TODO",
                        )
                        return 0, f"sess-{host_label}-4", rdir / "log.txt", ["cmd"]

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
                    self.assertEqual(turn_counter[0], 1)
                    self.assertEqual(rs.production_set_retry_attempts(item), 0)
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "BACKLOG-GRADUATE-IPD")
                    self.assertIn(
                        "--retry-incomplete", str(refusal.get("remedy") or "")
                    )

    def test_backlog_graduate_count_remains_non_retryable_both_hosts(self) -> None:
        for host_label, mod in _HOSTS:
            with self.subTest(host=host_label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _make_test_repo(Path(td))
                    _write_backlog(repo, id6="bkl105", setid="fixcnt")
                    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                    subprocess.run(
                        ["git", "commit", "-qm", "add backlog"], cwd=repo, check=True
                    )

                    run_id = f"run-{host_label}-cnt-noret"
                    args = mod.build_parser().parse_args(
                        [
                            "start",
                            "bkl105",
                            "--action",
                            "plan",
                            "--repo",
                            str(repo),
                            "--run-id",
                            run_id,
                            "--retry-budget",
                            "2",
                            "--no-isolate-worktree",
                        ]
                    )
                    buf = io.StringIO()
                    with (
                        contextlib.redirect_stdout(buf),
                        contextlib.redirect_stderr(buf),
                    ):
                        run_dir = mod.initialize_run(args)

                    turn_counter = [0]

                    def fake_agent(
                        state: Any,
                        rdir: Any,
                        item: Any,
                        plan_path: Any,
                        prompt_path: Any,
                        attempt_no: Any,
                        **kwargs: Any,
                    ) -> tuple[int, str, Path, list[str]]:
                        turn_counter[0] += 1
                        return 0, f"sess-{host_label}-5", rdir / "log.txt", ["cmd"]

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
                    self.assertEqual(turn_counter[0], 1)
                    self.assertEqual(rs.production_set_retry_attempts(item), 0)
                    refusal = item.get("refusal") or {}
                    self.assertEqual(refusal.get("code"), "BACKLOG-GRADUATE-COUNT")
                    reason = str(refusal.get("reason") or "")
                    self.assertIn("produced 0 linked IPDs", reason)
                    self.assertIn("inspect the turn log", reason)
                    self.assertNotIn("Quarantine the action", reason)
                    self.assertNotIn("reconcile them", reason)


if __name__ == "__main__":
    unittest.main()
