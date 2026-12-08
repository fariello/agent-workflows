"""Behavioral regression tests for rename-source scope audit, bounded finalize history
messages, run-record scope reconciliation persistence, and tailored refusal remedies
(IPD 54zad-tiy67, backlog 52quj-hoy19).

All tests exercise live functions, git repositories, and CLI surfaces, asserting only on
observable behavior, outputs, exit codes, and durable files (GUIDING_PRINCIPLES.md P16).
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import (
    artifact_meta,
    attention_contract,
    cli,
    ipd_lifecycle as LC,
    project_context,
    runner_shared,
)
from agent_workflows.runners import (
    agy as agy_driver,
    kiro as kiro_driver,
    oc as oc_driver,
)
from tests import support
from tests.record_builder import RecordBuilder
from tests.test_ipd_lifecycle_cli import (
    _commit_all,
    _completed_plan_text,
    _init_git,
    _strip_leading_mirror,
)


def _git_run(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        text=True,
        capture_output=True,
        check=True,
    )
    return proc.stdout


def _read_meta_transition_message(repo: Path, plan_id: str) -> str:
    ctx = project_context.resolve_project_context(
        str(repo), records_backend="repository"
    )
    events = artifact_meta.history(plan_id, project_context=ctx)
    transitions = [
        ev
        for ev in events
        if ev.get("op") == "transition" and ev.get("to") == "executed"
    ]
    assert transitions, f"No executed transition event found for {plan_id}: {events}"
    return str(transitions[-1].get("message") or "")


def _clean_worker_env() -> dict[str, str]:
    return {
        k: v
        for k, v in os.environ.items()
        if k not in ("AW_EXECUTION_ROLE", "AW_RUN_ID", "AW_ITEM_ID6")
    }


def _setup_repo_with_plan(
    root: Path,
    *,
    plan_id: str,
    scope_paths: list[str],
    files: dict[str, str],
    git_init: bool = True,
) -> Path:
    if git_init:
        _init_git(root)
    else:
        (root / ".aw" / "records" / "plans" / "pending").mkdir(
            parents=True, exist_ok=True
        )
        (root / ".aw" / "records" / "plans" / "executed").mkdir(
            parents=True, exist_ok=True
        )
        (root / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    body_text = _completed_plan_text(
        plan_id=plan_id,
        scope_paths="src/placeholder.py",
    )
    plan = RecordBuilder(root).materialize(
        "ipd",
        id6=plan_id,
        destination=f"plans/pending/20261208-finscope-01-{plan_id}-demo.ipd.md",
        fields={
            "status": "approved",
            "plan_role": "child",
            "title": "demo",
            "author": "tester",
            "set": "finscope",
            "order": 1,
            "scope_paths": list(scope_paths),
            "item_dependencies": "none",
            "priority": "medium",
            "work_kind": "chore",
            "highest_e_allocated": "01",
            "approval": "2026-12-08, human: approved",
        },
        body=_strip_leading_mirror(body_text),
        events=[
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "observed_day": "2026-12-08",
                "reviewer": "tester",
                "message": "APPROVE",
            }
        ],
        overwrite=True,
    )
    if git_init:
        _commit_all(root, "init")
    return plan


class RenameSourceScopeAuditTests(unittest.TestCase):
    """V-01: git rename sources count as modified across files, directories, globs, and attribution."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        LC.clear_checkout_control_root_cache()

    def test_committed_bulk_file_renames_count_as_modified_in_finalize_and_driver(
        self,
    ) -> None:
        """Moving 46 declared literal files into archive/ reports in_scope_unmodified == [] and finalizes cleanly."""
        for use_driver in (False, True):
            with self.subTest(
                use_driver=use_driver
            ), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "repo"
                root.mkdir()
                file_paths = [f"docs/report_{i:02d}.md" for i in range(46)]
                files = {p: f"# Report {i}\n" for i, p in enumerate(file_paths)}
                plan = _setup_repo_with_plan(
                    root,
                    plan_id="ren001",
                    scope_paths=[*file_paths, "archive/"],
                    files=files,
                )
                b = LC.begin(
                    root,
                    plan,
                    "opencode/test",
                    timestamp="2026-12-08T00:00:00Z",
                    env={},
                )
                self.assertEqual(b.exit_code, LC.EXIT_OK, b.message)

                (root / "archive" / "docs").mkdir(parents=True, exist_ok=True)
                for p in file_paths:
                    _git_run(root, "mv", p, f"archive/{p}")
                _git_run(root, "commit", "-qm", "move 46 declared files to archive")

                ec, msg, evidence, findings = LC.finalize_precheck(root, plan)
                self.assertEqual(ec, LC.EXIT_OK, f"{msg} {findings}")
                audit = evidence["scope_audit"]
                self.assertEqual(audit["in_scope_unmodified"], [])
                self.assertEqual(audit["out_of_scope_paths"], [])

                if not use_driver:
                    res = LC.finalize(
                        root,
                        plan,
                        "opencode/test",
                        "archived 46 reports",
                        apply=True,
                        env={},
                    )
                    self.assertEqual(res.exit_code, LC.EXIT_OK, res.message)
                else:
                    ev_out: dict[str, Any] = {}
                    with mock.patch.dict(os.environ, _clean_worker_env(), clear=True):
                        rc, fin_msg = oc_driver.driver_finalize(
                            root,
                            plan,
                            "ren001",
                            "opencode/test",
                            "archived 46 reports",
                            evidence_out=ev_out,
                        )
                    self.assertEqual(rc, 0, fin_msg)
                    self.assertEqual(ev_out["scope_audit"]["in_scope_unmodified"], [])

    def test_committed_directory_and_glob_renames_count_as_modified(self) -> None:
        """Trailing-slash dir, nested dir, bare dir, and glob scopes count as modified when files move away."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            files = {
                "Deliverables/a.md": "deliverable a\n",
                "Deliverables/sub/b.md": "deliverable b\n",
                "Research/Data/bibliography-snapshot/refs.bib": "@article{k1}\n",
                "Prompts/p1.md": "prompt 1\n",
                "Notes/n1.md": "note 1\n",
                "Notes/n2.md": "note 2\n",
            }
            scope_paths = [
                "Deliverables/",
                "Research/Data/bibliography-snapshot/",
                "Prompts",
                "Notes/*.md",
                "archive/",
            ]
            plan = _setup_repo_with_plan(
                root,
                plan_id="ren002",
                scope_paths=scope_paths,
                files=files,
            )
            b = LC.begin(
                root, plan, "opencode/test", timestamp="2026-12-08T00:00:00Z", env={}
            )
            self.assertEqual(b.exit_code, LC.EXIT_OK, b.message)

            (root / "archive" / "Research" / "Data").mkdir(parents=True, exist_ok=True)
            (root / "archive" / "Notes").mkdir(parents=True, exist_ok=True)
            _git_run(root, "mv", "Deliverables", "archive/Deliverables")
            _git_run(
                root,
                "mv",
                "Research/Data/bibliography-snapshot",
                "archive/Research/Data/bibliography-snapshot",
            )
            _git_run(root, "mv", "Prompts", "archive/Prompts")
            _git_run(root, "mv", "Notes/n1.md", "archive/Notes/n1.md")
            _git_run(root, "mv", "Notes/n2.md", "archive/Notes/n2.md")
            _git_run(root, "commit", "-qm", "move directories and glob files")

            ec, msg, evidence, findings = LC.finalize_precheck(root, plan)
            self.assertEqual(ec, LC.EXIT_OK, f"{msg} {findings}")
            self.assertEqual(evidence["scope_audit"]["in_scope_unmodified"], [])
            self.assertEqual(evidence["scope_audit"]["out_of_scope_paths"], [])

    def test_staged_renames_copy_contrast_and_attribution_helpers_include_rename_sources(
        self,
    ) -> None:
        """Staged git mv includes both source and dest; C copy ignores untouched source; all 4 helpers see rename sources."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            plan = _setup_repo_with_plan(
                root,
                plan_id="ren003",
                scope_paths=["src/alpha.py", "src/beta.py", "archive/"],
                files={
                    "src/alpha.py": "alpha = 1\n",
                    "src/beta.py": "beta = 2\n",
                    "src/untouched.py": "untouched = 3\n",
                },
            )
            base_head = _git_run(root, "rev-parse", "HEAD").strip()

            # Staged uncommitted rename via git mv
            (root / "archive").mkdir(parents=True, exist_ok=True)
            _git_run(root, "mv", "src/alpha.py", "archive/alpha.py")
            sources = LC._changed_path_sources(root, base_head)
            self.assertIn("src/alpha.py", sources.working_tree)
            self.assertIn("archive/alpha.py", sources.working_tree)

            # Defensive porcelain parsing contrast: R includes source + dest; C includes only dest
            def _fake_git(
                _root: Path, args: list[str], **_kw: Any
            ) -> tuple[int, str, str]:
                if args and args[0] == "diff":
                    return 0, "", ""
                if args and args[0] == "status":
                    return (
                        0,
                        "R  src/moved.py -> archive/moved.py\n"
                        "C  src/copied_src.py -> archive/copied_dst.py\n",
                        "",
                    )
                return 0, "", ""

            with mock.patch.object(LC, "_git", side_effect=_fake_git):
                parsed = LC._changed_path_sources(root, base_head)
            self.assertIn("src/moved.py", parsed.working_tree)
            self.assertIn("archive/moved.py", parsed.working_tree)
            self.assertIn("archive/copied_dst.py", parsed.working_tree)
            self.assertNotIn("src/copied_src.py", parsed.working_tree)

            # Commit the rename with AW-Item trailer so all 4 committed-path helpers can observe it
            _git_run(
                root,
                "commit",
                "-m",
                "move alpha into archive\n\nAW-Item: ren003",
            )
            commit_sha = _git_run(root, "rev-parse", "HEAD").strip()

            # 1. _intervening_commits_touching
            intervening = LC._intervening_commits_touching(
                root, base_head, ["src/alpha.py"]
            )
            self.assertIn("src/alpha.py", intervening)

            # 2. _run_record_committed_paths
            outcomes_dir = root / ".aw" / "records" / "runs" / "run-ren" / "outcomes"
            outcomes_dir.mkdir(parents=True, exist_ok=True)
            (outcomes_dir / "01-ren003.json").write_text(
                json.dumps({"id6": "ren003", "commits": [commit_sha]}),
                encoding="utf-8",
            )
            rr_attr = LC._run_record_committed_paths(root, "ren003", base_head)
            self.assertTrue(rr_attr.anchored)
            self.assertIn("src/alpha.py", rr_attr.paths)
            self.assertIn("archive/alpha.py", rr_attr.paths)

            # 3. _execution_cohesive_committed_paths
            coh_attr = LC._execution_cohesive_committed_paths(
                root, base_head, ["src/alpha.py"]
            )
            self.assertTrue(coh_attr.anchored)
            self.assertIn("src/alpha.py", coh_attr.paths)
            self.assertIn("archive/alpha.py", coh_attr.paths)

            # 4. _trailer_owned_committed_paths
            tr_attr = LC._trailer_owned_committed_paths(root, base_head, "ren003")
            self.assertEqual(tr_attr.owned, 1)
            self.assertIn("src/alpha.py", tr_attr.paths)
            self.assertIn("archive/alpha.py", tr_attr.paths)
            self.assertTrue(plan.is_file())


class BoundedHistoryMessageTests(unittest.TestCase):
    """V-02: bound metadata transition history message to 4300 chars and preserve full commit body."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        LC.clear_checkout_control_root_cache()

    def test_high_volume_unmodified_finalize_and_driver_finalize_succeed_with_recorded_reduction(
        self,
    ) -> None:
        """52 genuinely unmodified declared paths summarize <= 4300 chars while lifecycle commit keeps all 52 verbatim."""
        for use_driver in (False, True):
            with self.subTest(
                use_driver=use_driver
            ), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "repo"
                root.mkdir()
                file_paths = [
                    f"docs/section_archive/document_entry_{i:02d}.md" for i in range(52)
                ]
                files = {p: f"content {i}\n" for i, p in enumerate(file_paths)}
                plan = _setup_repo_with_plan(
                    root,
                    plan_id="cap001",
                    scope_paths=file_paths,
                    files=files,
                )
                b = LC.begin(
                    root,
                    plan,
                    "opencode/test",
                    timestamp="2026-12-08T00:00:00Z",
                    env={},
                )
                self.assertEqual(b.exit_code, LC.EXIT_OK, b.message)

                if not use_driver:
                    acks = {
                        p: "declared-but-unmodified (auto-acknowledged by aw agy run)"
                        for p in file_paths
                    }
                    res = LC.finalize(
                        root,
                        plan,
                        "opencode/test",
                        "verified high-volume plan",
                        apply=True,
                        scope_acks=acks,
                        run_id="run-cap-001",
                        env={},
                    )
                    self.assertEqual(res.exit_code, LC.EXIT_OK, res.message)
                    scope_recon = res.evidence["scope_reconciliation"]
                else:
                    ev_out: dict[str, Any] = {}
                    with mock.patch.dict(os.environ, _clean_worker_env(), clear=True):
                        rc, fin_msg = agy_driver.driver_finalize(
                            root,
                            plan,
                            "cap001",
                            "antigravity/test",
                            "verified high-volume plan",
                            run_id="run-cap-001",
                            evidence_out=ev_out,
                        )
                    self.assertEqual(rc, 0, fin_msg)
                    scope_recon = ev_out["scope_reconciliation"]

                meta_msg = _read_meta_transition_message(root, "cap001")
                self.assertLessEqual(
                    len(meta_msg), attention_contract.MAX_PROSE_DESCRIPTIVE_LEN
                )
                self.assertIn("in-scope-unmodified=52", meta_msg)
                self.assertIn("4300-character cap", meta_msg)
                self.assertIn("omitted", meta_msg)
                self.assertIn("lifecycle commit message", meta_msg)
                self.assertIn("finalize evidence (scope_reconciliation)", meta_msg)
                self.assertIn("run record (run-cap-001)", meta_msg)
                self.assertNotIn("begin receipt", meta_msg.lower())
                self.assertNotIn("receipt", meta_msg.lower())

                self.assertTrue(scope_recon["history_message_reduced"])
                red = scope_recon["history_message_reduction"]
                self.assertGreater(red["original_length"], 4300)
                self.assertEqual(red["final_length"], len(meta_msg))
                self.assertEqual(red["cap"], 4300)
                self.assertEqual(
                    red["total_counts"],
                    {"out_of_scope": 0, "widened_scope": 0, "in_scope_unmodified": 52},
                )
                self.assertGreater(red["omitted_counts"]["in_scope_unmodified"], 0)
                self.assertEqual(
                    red["included_counts"]["in_scope_unmodified"]
                    + red["omitted_counts"]["in_scope_unmodified"],
                    52,
                )
                self.assertIn("lifecycle commit message", red["full_record_locations"])
                self.assertIn(
                    "finalize evidence (scope_reconciliation)",
                    red["full_record_locations"],
                )
                self.assertIn("run record (run-cap-001)", red["full_record_locations"])
                self.assertNotIn(
                    "meta log out_of_scope_paths/widened_paths",
                    red["full_record_locations"],
                )
                self.assertIn(str(red["original_length"]), meta_msg)

                commit_body = _git_run(root, "log", "-1", "--format=%B")
                for p in file_paths:
                    self.assertIn(p, commit_body)

    def test_mixed_out_of_scope_widened_and_unmodified_finalize_summarizes_and_preserves_commit(
        self,
    ) -> None:
        """Mixed out-of-scope, widened, and unmodified paths exceeding 4300 chars report all three category counts."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            declared = [f"pkg/mod_{i:02d}.py" for i in range(30)]
            extra_oos = [f"extra/oos_module_{i:02d}.py" for i in range(15)]
            widened_files = [f"pkg/widened_helper_{i:02d}.py" for i in range(10)]
            files = {p: "orig = 1\n" for p in declared + extra_oos + widened_files}
            plan = _setup_repo_with_plan(
                root,
                plan_id="cap002",
                scope_paths=declared,
                files=files,
            )
            b = LC.begin(
                root, plan, "opencode/test", timestamp="2026-12-08T00:00:00Z", env={}
            )
            self.assertEqual(b.exit_code, LC.EXIT_OK, b.message)

            # Edit one declared file, all extra_oos files, and all widened_files; widen Scope-Paths in meta log
            (root / declared[0]).write_text("orig = 2\n", encoding="utf-8")
            for p in extra_oos + widened_files:
                (root / p).write_text("changed = True\n", encoding="utf-8")
            ctx = project_context.resolve_project_context(
                str(root), records_backend="repository"
            )
            artifact_meta.append(
                "cap002",
                [
                    {
                        "op": "set",
                        "actor": {"tool": "test", "agent": "test"},
                        "fields": {"scope_paths": declared + widened_files},
                    }
                ],
                project_context=ctx,
            )
            _git_run(
                root,
                "add",
                declared[0],
                *extra_oos,
                *widened_files,
                ".aw/records/meta/cap002.jsonl",
            )
            _git_run(root, "commit", "-qm", "mixed work")

            reasons = {
                **{
                    p: "needed out-of-scope update for integration compatibility across modules"
                    for p in extra_oos
                },
                **{
                    p: "declared in Scope-Paths during execution because approved work required it"
                    for p in widened_files
                },
            }
            acks = {
                p: "declared-but-unmodified (auto-acknowledged by aw oc run)"
                for p in declared[1:]
            }
            res = LC.finalize(
                root,
                plan,
                "opencode/test",
                "mixed scope finalize",
                apply=True,
                scope_reasons=reasons,
                scope_acks=acks,
                env={},
            )
            self.assertEqual(res.exit_code, LC.EXIT_OK, res.message)
            meta_msg = _read_meta_transition_message(root, "cap002")
            self.assertLessEqual(
                len(meta_msg), attention_contract.MAX_PROSE_DESCRIPTIVE_LEN
            )
            self.assertIn("out-of-scope=15", meta_msg)
            self.assertIn("widened-scope=10", meta_msg)
            self.assertIn("in-scope-unmodified=29", meta_msg)
            self.assertIn("meta log out_of_scope_paths/widened_paths", meta_msg)
            self.assertNotIn("receipt", meta_msg.lower())

            red = res.evidence["scope_reconciliation"]["history_message_reduction"]
            self.assertEqual(
                red["total_counts"],
                {"out_of_scope": 15, "widened_scope": 10, "in_scope_unmodified": 29},
            )
            self.assertIn(
                "meta log out_of_scope_paths/widened_paths",
                red["full_record_locations"],
            )
            commit_body = _git_run(root, "log", "-1", "--format=%B")
            for p in extra_oos + widened_files + declared[1:]:
                self.assertIn(p, commit_body)

    def test_small_plan_preserves_verbatim_and_overlength_bare_message_refuses_fail_closed(
        self,
    ) -> None:
        """Small plans keep verbatim notes with history_message_reduced=False; bare >4300 caller message refuses."""
        # Small plan fast path
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            plan = _setup_repo_with_plan(
                root,
                plan_id="cap003",
                scope_paths=["src/a.py", "src/b.py"],
                files={"src/a.py": "a=1\n", "src/b.py": "b=1\n"},
            )
            b = LC.begin(
                root, plan, "opencode/test", timestamp="2026-12-08T00:00:00Z", env={}
            )
            self.assertEqual(b.exit_code, LC.EXIT_OK, b.message)
            (root / "src/a.py").write_text("a=2\n", encoding="utf-8")
            _git_run(root, "add", "src/a.py")
            _git_run(root, "commit", "-qm", "edit a")

            res = LC.finalize(
                root,
                plan,
                "opencode/test",
                "small finalize",
                apply=True,
                scope_acks={"src/b.py": "not needed"},
                env={},
            )
            self.assertEqual(res.exit_code, LC.EXIT_OK, res.message)
            self.assertFalse(
                res.evidence["scope_reconciliation"]["history_message_reduced"]
            )
            self.assertNotIn(
                "history_message_reduction", res.evidence["scope_reconciliation"]
            )
            meta_msg = _read_meta_transition_message(root, "cap003")
            self.assertEqual(
                meta_msg,
                "small finalize [Scope reconciliation - in-scope-unmodified src/b.py: not needed]",
            )

        # Bare over-length caller --message (> 4300 chars) still refuses fail-closed
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            plan = _setup_repo_with_plan(
                root,
                plan_id="cap004",
                scope_paths=["src/a.py"],
                files={"src/a.py": "a=1\n"},
            )
            b = LC.begin(
                root, plan, "opencode/test", timestamp="2026-12-08T00:00:00Z", env={}
            )
            self.assertEqual(b.exit_code, LC.EXIT_OK, b.message)
            (root / "src/a.py").write_text("a=2\n", encoding="utf-8")
            _git_run(root, "add", "src/a.py")
            _git_run(root, "commit", "-qm", "edit a")

            long_caller_msg = "x" * (attention_contract.MAX_PROSE_DESCRIPTIVE_LEN + 50)
            res = LC.finalize(
                root,
                plan,
                "opencode/test",
                long_caller_msg,
                apply=True,
                env={},
            )
            self.assertNotEqual(res.exit_code, LC.EXIT_OK)
            self.assertIn("exceeds maximum length of", res.message)
            self.assertIn("artifact_meta", res.message)

            # Near-cap caller message leaving insufficient room for minimal count-only summary also refuses
            composed = LC._compose_finalize_history_message(
                "m" * (attention_contract.MAX_PROSE_DESCRIPTIVE_LEN - 20),
                reasons={},
                acks={"src/a.py": "not needed"},
                widened=[],
                disregarded_paths=[],
                attribution_source=None,
                all_declared_unmodified=False,
                in_scope_unmodified=[],
                receiptless_note="",
                has_lifecycle_commit=True,
                run_id=None,
            )
            self.assertFalse(composed.reduced)
            self.assertGreater(
                len(composed.history_message),
                attention_contract.MAX_PROSE_DESCRIPTIVE_LEN,
            )

    def test_companion_lane_staged_or_nongit_reduced_finalize_omits_lifecycle_commit_location(
        self,
    ) -> None:
        """When storage_ctx.git_root is None (companion-lane-staged), lifecycle commit message is omitted from locations."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            file_paths = [f"docs/item_record_{i:02d}.md" for i in range(52)]
            files = {p: f"body {i}\n" for i, p in enumerate(file_paths)}
            plan = _setup_repo_with_plan(
                root,
                plan_id="cap005",
                scope_paths=file_paths,
                files=files,
            )
            b = LC.begin(
                root, plan, "opencode/test", timestamp="2026-12-08T00:00:00Z", env={}
            )
            self.assertEqual(b.exit_code, LC.EXIT_OK, b.message)

            rel_plan = plan.resolve().relative_to(root.resolve()).as_posix()
            staged_ctx = LC._PlanStorage(True, "companion-lane-staged", None, rel_plan)
            acks = {
                p: "declared-but-unmodified (auto-acknowledged by aw oc run)"
                for p in file_paths
            }
            with mock.patch.object(
                LC, "_plan_storage_context", return_value=staged_ctx
            ):
                res = LC.finalize(
                    root,
                    plan,
                    "opencode/test",
                    "staged finalize",
                    apply=True,
                    scope_acks=acks,
                    env={},
                )
            self.assertEqual(res.exit_code, LC.EXIT_OK, res.message)
            red = res.evidence["scope_reconciliation"]["history_message_reduction"]
            self.assertNotIn("lifecycle commit message", red["full_record_locations"])
            self.assertIn(
                "finalize evidence (scope_reconciliation)",
                red["full_record_locations"],
            )
            meta_msg = _read_meta_transition_message(root, "cap005")
            self.assertLessEqual(
                len(meta_msg), attention_contract.MAX_PROSE_DESCRIPTIVE_LEN
            )
            self.assertNotIn("lifecycle commit message", meta_msg)
            self.assertNotIn("receipt", meta_msg.lower())


class RunnerRunRecordPersistenceTests(unittest.TestCase):
    """V-03: evidence_out forwarding, staged fallback, and state.json/events.jsonl persistence."""

    def setUp(self) -> None:
        support.declare_execution_role(self)
        LC.clear_checkout_control_root_cache()

    def test_driver_finalize_wrappers_forward_and_clear_evidence_out_preserving_return_tuple(
        self,
    ) -> None:
        """oc, agy, kiro driver_finalize clear evidence_out at entry and populate it from --json output."""
        fake_payload = {
            "schema": "aw.agent/v1",
            "summary": "finalized tst001 -> executed",
            "diagnostics": [],
            "data": {
                "evidence": {
                    "scope_reconciliation": {
                        "reasons": {},
                        "acks": {"a.py": "ack"},
                        "widened_paths": [],
                        "history_message_reduced": False,
                    }
                }
            },
        }
        wrappers = [
            ("oc", oc_driver.driver_finalize),
            ("agy", agy_driver.driver_finalize),
            ("kiro", kiro_driver.driver_finalize),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            plan = repo / "plan.ipd.md"
            plan.write_text("dummy\n", encoding="utf-8")
            for host, fn in wrappers:
                with self.subTest(host=host):
                    completed = subprocess.CompletedProcess(
                        args=["aw"],
                        returncode=0,
                        stdout=json.dumps(fake_payload),
                        stderr="",
                    )
                    ev_out: dict[str, Any] = {"stale_key": "must_be_cleared"}
                    with (
                        mock.patch.object(
                            runner_shared,
                            "compute_scope_reconciliation",
                            return_value=runner_shared.ScopeReconciliation({}, {}, ()),
                        ),
                        mock.patch.object(
                            runner_shared.subprocess, "run", return_value=completed
                        ),
                    ):
                        ret = fn(
                            repo,
                            plan,
                            "tst001",
                            "opencode/test",
                            "done",
                            run_id="run-1",
                            evidence_out=ev_out,
                        )
                    self.assertIsInstance(ret, tuple)
                    self.assertEqual(len(ret), 2)
                    self.assertEqual(ret[0], 0)
                    self.assertNotIn("stale_key", ev_out)
                    self.assertEqual(
                        ev_out["scope_reconciliation"]["acks"], {"a.py": "ack"}
                    )

    def test_call_driver_finalize_and_contention_retry_staged_fallback_preserves_run_id(
        self,
    ) -> None:
        """Staged TypeError fallback keeps run_id for doubles without evidence_out and supports 5-arg doubles."""
        calls_run_id_only: list[tuple[Any, ...]] = []

        def _double_with_run_id(
            repo: Path,
            plan_path: Path,
            id6: str,
            actor: str,
            message: str,
            *,
            run_id: str | None = None,
        ) -> tuple[int, str]:
            calls_run_id_only.append((id6, run_id))
            return 0, "ok"

        calls_five_arg: list[tuple[Any, ...]] = []

        def _double_five_arg(
            repo: Path, plan_path: Path, id6: str, actor: str, message: str
        ) -> tuple[int, str]:
            calls_five_arg.append((id6, message))
            return 0, "ok5"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = root / "p.ipd.md"
            ev: dict[str, Any] = {}
            rc1, _ = runner_shared.finalize_with_contention_retry(
                _double_with_run_id,
                root,
                plan,
                "abc123",
                "actor/test",
                "msg",
                run_id="run-keep-id",
                evidence_out=ev,
                item={"id6": "abc123"},
                run_dir=root,
                append_jsonl=lambda _p, _d: None,
            )
            self.assertEqual(rc1, 0)
            self.assertEqual(calls_run_id_only, [("abc123", "run-keep-id")])

            rc2, _ = runner_shared.finalize_with_contention_retry(
                _double_five_arg,
                root,
                plan,
                "abc123",
                "actor/test",
                "msg5",
                run_id="run-5arg",
                evidence_out=ev,
                item={"id6": "abc123"},
                run_dir=root,
                append_jsonl=lambda _p, _d: None,
            )
            self.assertEqual(rc2, 0)
            self.assertEqual(calls_five_arg, [("abc123", "msg5")])

    def _assert_execute_item_core_persists_50_paths(
        self, *, isolate_worktree: bool
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            file_paths = [f"docs/batch_items/spec_note_{i:02d}.md" for i in range(50)]
            files = {p: f"text {i}\n" for i, p in enumerate(file_paths)}
            plan = _setup_repo_with_plan(
                root,
                plan_id="run050",
                scope_paths=file_paths,
                files=files,
            )

            run_dir = root / ".aw" / "records" / "runs" / "run-persist-50"
            for sub in ("prompts", "logs", "outcomes"):
                (run_dir / sub).mkdir(parents=True, exist_ok=True)
            item: dict[str, Any] = {
                "id6": "run050",
                "setid": "finscope",
                "position": 1,
                "action": "execute",
                "status": "queued",
                "configured_file": str(plan.relative_to(root)),
            }
            state: dict[str, Any] = {
                "repo": str(root),
                "run_id": "run-persist-50",
                "queue": [item],
                "options": {
                    "isolate_worktree": isolate_worktree,
                    "self_finalize": True,
                    "validate": False,
                    "no_verify": True,
                },
            }

            # Empty descriptor-only driver_module exercises the fallback driver_finalize lambda in execute_item_core.
            descriptor_only = types.SimpleNamespace()

            def _spawn_executor(
                *args: Any, **kwargs: Any
            ) -> tuple[int, str, Path, list[str]]:
                work_dir = Path(args[1]) if len(args) > 1 and args[1] else root
                if isolate_worktree:
                    outcome_path = (
                        work_dir
                        / ".aw/state/lane-submissions/run-persist-50/01-run050/attempt-1/outcomes/01-run050.json"
                    )
                else:
                    outcome_path = run_dir / "outcomes" / "01-run050.json"
                outcome_path.parent.mkdir(parents=True, exist_ok=True)
                outcome_path.write_text(
                    json.dumps(
                        {
                            "disposition": "executed",
                            "defect_report": {"state": "none-found", "findings": []},
                            "pushed": False,
                        }
                    ),
                    encoding="utf-8",
                )
                log_path = run_dir / "logs" / "turn.log"
                log_path.write_text("ok\n", encoding="utf-8")
                return 0, "sess-1", log_path, ["mock"]

            def _spawn_verifier(
                *args: Any, **kwargs: Any
            ) -> tuple[int, None, None, list[str]]:
                return 0, None, None, []

            # For lane arm, intentionally fail integration to prove attempt["scope_reconciliation"]
            # was saved immediately via save_state before integration.
            saved_before_integrate: list[dict[str, Any]] = []

            def _fake_integrate(
                _repo: Path, _handle: Any, _id6: str, _val: Any
            ) -> tuple[bool, str, str]:
                on_disk = json.loads(
                    (run_dir / "state.json").read_text(encoding="utf-8")
                )
                saved_before_integrate.append(on_disk)
                return (
                    False,
                    "simulated integration refusal",
                    runner_shared.INTEGRATION_REFUSAL_CONFLICT,
                )

            if isolate_worktree:
                descriptor_only.integrate_lane_branch = _fake_integrate

            def _passing_suite_check(*_a: Any, **_k: Any) -> Any:
                return types.SimpleNamespace(
                    passing=True,
                    exit_code=0,
                    summary="1 passed",
                    cwd=str(root),
                    timeout_seconds=60.0,
                    elapsed_seconds=0.1,
                    failures=(),
                    cached=False,
                    digest=None,
                )

            with (
                mock.patch.dict(os.environ, _clean_worker_env(), clear=True),
                mock.patch.object(
                    runner_shared,
                    "integration_is_earned",
                    return_value=types.SimpleNamespace(
                        earned=True, signal="ok", detail="earned"
                    ),
                ),
            ):
                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_spawn_executor,
                    spawn_verifier=_spawn_verifier,
                    raw_launcher=lambda *a, **k: None,
                    run_suite_check=_passing_suite_check,
                    process_backlog_close=lambda *a, **k: None,
                    driver_module=descriptor_only,
                )

            persisted_state = json.loads(
                (run_dir / "state.json").read_text(encoding="utf-8")
            )
            if isolate_worktree:
                self.assertTrue(
                    saved_before_integrate,
                    "Expected integrate_lane_branch to run after immediate save_state",
                )
                pre_integ_attempt = saved_before_integrate[0]["queue"][0]["attempts"][0]
                self.assertIn("scope_reconciliation", pre_integ_attempt)
                self.assertEqual(
                    len(pre_integ_attempt["scope_reconciliation"]["acks"]), 50
                )

            attempt_on_disk = persisted_state["queue"][0]["attempts"][0]
            sr = attempt_on_disk["scope_reconciliation"]
            self.assertEqual(len(sr["acks"]), 50)
            for p in file_paths:
                self.assertIn(p, sr["acks"])
            self.assertTrue(sr["history_message_reduced"])
            self.assertEqual(sr["history_message_reduction"]["cap"], 4300)
            self.assertEqual(
                sr["history_message_reduction"]["total_counts"]["in_scope_unmodified"],
                50,
            )

            events = [
                json.loads(line)
                for line in (run_dir / "events.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
                if line.strip()
            ]
            recon_events = [
                ev for ev in events if ev.get("event") == "ipd-scope-reconciliation"
            ]
            self.assertEqual(len(recon_events), 1)
            ev = recon_events[0]
            self.assertEqual(ev["id6"], "run050")
            self.assertEqual(ev["attempt"], 1)
            self.assertEqual(len(ev["acks"]), 50)
            self.assertTrue(ev["history_message_reduced"])
            self.assertIn("history_message_reduction", ev)
            self.assertEqual(ev["history_message_reduction"]["cap"], 4300)

    def test_execute_item_core_lane_arm_persists_50_path_scope_reconciliation(
        self,
    ) -> None:
        """Lane-worktree arm (descriptor-only fallback lambda) saves scope_reconciliation before integration."""
        self._assert_execute_item_core_persists_50_paths(isolate_worktree=True)

    def test_execute_item_core_non_lane_arm_persists_50_path_scope_reconciliation(
        self,
    ) -> None:
        """Non-lane arm (descriptor-only fallback lambda) persists scope_reconciliation in state.json and events.jsonl."""
        self._assert_execute_item_core_persists_50_paths(isolate_worktree=False)


class RefusalClassificationAndRemedyTests(unittest.TestCase):
    """V-04: table-driven refusal classification, non-retryability, cause tags, and live CLI remedy validation."""

    LENGTH_CAP_MSG = (
        "error: finalize mutation failed (artifact_meta: message exceeds maximum length of "
        "4300 characters (5090 > 4300)); rolled back to pre-finalize state."
    )
    GENERIC_MUTATION_MSG = (
        "error: finalize mutation failed (status_set: unexpected disk error); "
        "rolled back to pre-finalize state."
    )
    PRE_TRANSITION_MSG = (
        "refused: pre-transition lint is non-conforming; plan left unmoved.\n"
        "  IPD-FINALIZE IPD-E201 E-01 is pending"
    )

    def _assert_live_cli_command(self, cmd: str) -> None:
        """Verify that every backticked `aw ...` command routes to a valid live CLI subcommand."""
        tokens = cmd.split()
        self.assertGreaterEqual(len(tokens), 3, f"Too few tokens in command: {cmd!r}")
        self.assertEqual(tokens[0], "aw", f"Expected 'aw' prefix in {cmd!r}")
        # Probe the subcommand path with --help against live cli.main
        if (
            tokens[1] in ("oc", "agy", "kiro")
            and tokens[2] == "run"
            and len(tokens) >= 4
        ):
            probe = [tokens[1], tokens[2], tokens[3], "--help"]
        else:
            probe = [tokens[1], tokens[2], "--help"]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            with self.assertRaises(SystemExit) as cm:
                cli.main(probe)
        self.assertEqual(
            cm.exception.code,
            0,
            f"Live CLI rejected {probe!r} derived from {cmd!r}: {buf.getvalue()}",
        )

    def test_refusal_remedies_and_events_across_all_hosts_and_fallback(self) -> None:
        """Table-driven verification across oc, agy, kiro, and fallback None hosts."""
        hosts: list[tuple[str, runner_shared.HostLabels | None, str, str]] = [
            ("oc", runner_shared.OC_HOST_LABELS, "aw oc run", "aw oc integrate"),
            ("agy", runner_shared.AGY_HOST_LABELS, "aw agy run", "aw agy integrate"),
            (
                "kiro",
                runner_shared.KIRO_HOST_LABELS,
                "aw kiro run",
                "aw kiro integrate",
            ),
            ("fallback", None, "aw oc run", "aw oc integrate"),
        ]
        failures: list[str] = []

        for host_name, labels, expected_run_cmd, expected_integrate_cmd in hosts:
            # 1. Metadata message length cap refusal
            if runner_shared.finalize_refusal_is_retryable(self.LENGTH_CAP_MSG):
                failures.append(f"{host_name}: length-cap should not be retryable")
            if not runner_shared.finalize_refusal_is_message_length_cap(
                self.LENGTH_CAP_MSG
            ):
                failures.append(f"{host_name}: length-cap classifier returned False")

            len_remedy = runner_shared.finalize_retry_remedy(
                labels, "ixowuu", False, fin_msg=self.LENGTH_CAP_MSG
            )
            for required in (
                "character cap",
                "shorter",
                "--message",
                "--scope-ack",
                "--scope-reason",
                "aw ipd finalize ixowuu",
                f"{expected_integrate_cmd} ixowuu --run-id <run-id>",
                f"{expected_run_cmd} resume <run-id>",
                "repeat the same deterministic refusal",
            ):
                if required not in len_remedy:
                    failures.append(
                        f"{host_name}: length-cap remedy missing {required!r}: {len_remedy!r}"
                    )
            for forbidden in ("E-*", "V-*", "aw ipd lint"):
                if forbidden in len_remedy:
                    failures.append(
                        f"{host_name}: length-cap remedy must not contain {forbidden!r}: {len_remedy!r}"
                    )
            for cmd in re.findall(r"`(aw [^`]+)`", len_remedy):
                self._assert_live_cli_command(cmd)

            # Verify handle_finalize_refusal records retryable=False and cause=metadata-message-length-cap
            events: list[dict[str, Any]] = []
            item: dict[str, Any] = {"id6": "ixowuu", "attempts": [{}]}
            state: dict[str, Any] = {"options": {"retry_budget": 2}}
            with tempfile.TemporaryDirectory() as tmp:
                runner_shared.handle_finalize_refusal(
                    run_dir=Path(tmp),
                    state=state,
                    item=item,
                    attempt=item["attempts"][0],
                    fin_rc=2,
                    fin_msg=self.LENGTH_CAP_MSG,
                    disposition="fail-gate",
                    host_labels=labels,
                    save_state=lambda _rd, _st: None,
                    append_jsonl=lambda _p, ev: events.append(ev),
                )
            if not events or events[-1].get("retryable") is not False:
                failures.append(
                    f"{host_name}: length-cap event retryable != False: {events}"
                )
            if not events or events[-1].get("cause") != "metadata-message-length-cap":
                failures.append(
                    f"{host_name}: length-cap event cause mismatch: {events}"
                )

            # 2. Generic non-length-cap finalize mutation failure
            if runner_shared.finalize_refusal_is_retryable(self.GENERIC_MUTATION_MSG):
                failures.append(
                    f"{host_name}: generic mutation failure should not be retryable"
                )
            if runner_shared.finalize_refusal_is_message_length_cap(
                self.GENERIC_MUTATION_MSG
            ):
                failures.append(
                    f"{host_name}: generic mutation failure misclassified as length cap"
                )
            if not runner_shared.finalize_refusal_is_mutation_failure(
                self.GENERIC_MUTATION_MSG
            ):
                failures.append(
                    f"{host_name}: generic mutation classifier returned False"
                )

            mut_remedy = runner_shared.finalize_retry_remedy(
                labels, "ixowuu", False, fin_msg=self.GENERIC_MUTATION_MSG
            )
            for required in (
                "metadata mutation error",
                "aw ipd finalize ixowuu --apply",
                f"{expected_integrate_cmd} ixowuu --run-id <run-id>",
            ):
                if required not in mut_remedy:
                    failures.append(
                        f"{host_name}: mutation remedy missing {required!r}: {mut_remedy!r}"
                    )
            for forbidden in ("E-*", "V-*", "aw ipd lint"):
                if forbidden in mut_remedy:
                    failures.append(
                        f"{host_name}: mutation remedy must not contain {forbidden!r}: {mut_remedy!r}"
                    )
            for cmd in re.findall(r"`(aw [^`]+)`", mut_remedy):
                self._assert_live_cli_command(cmd)

            mut_events: list[dict[str, Any]] = []
            mut_item: dict[str, Any] = {"id6": "ixowuu", "attempts": [{}]}
            with tempfile.TemporaryDirectory() as tmp:
                runner_shared.handle_finalize_refusal(
                    run_dir=Path(tmp),
                    state={"options": {"retry_budget": 2}},
                    item=mut_item,
                    attempt=mut_item["attempts"][0],
                    fin_rc=2,
                    fin_msg=self.GENERIC_MUTATION_MSG,
                    disposition="fail-gate",
                    host_labels=labels,
                    save_state=lambda _rd, _st: None,
                    append_jsonl=lambda _p, ev: mut_events.append(ev),
                )
            if not mut_events or mut_events[-1].get("retryable") is not False:
                failures.append(
                    f"{host_name}: mutation event retryable != False: {mut_events}"
                )
            if (
                not mut_events
                or mut_events[-1].get("cause") != "finalize-mutation-failed"
            ):
                failures.append(
                    f"{host_name}: mutation event cause mismatch: {mut_events}"
                )

            # 3. Pre-transition lint refusal still returns the E-*/V-* bookkeeping remedy
            pre_remedy = runner_shared.finalize_retry_remedy(
                labels, "ixowuu", False, fin_msg=self.PRE_TRANSITION_MSG
            )
            for required in ("E-*", "V-*", "aw ipd lint ixowuu --phase pre-transition"):
                if required not in pre_remedy:
                    failures.append(
                        f"{host_name}: pre-transition remedy missing {required!r}: {pre_remedy!r}"
                    )

        self.assertEqual(failures, [], "\n".join(failures))


if __name__ == "__main__":
    unittest.main()
