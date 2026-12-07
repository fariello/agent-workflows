"""Behavioral tests for spec 50wuq-buw14 worker role, attachment localization, summary visibility, and twin delegation.

Covers specification `50wuq-buw14` acceptance criteria:
  - A11 (R4.5): in-lane CLI subprocess invocation of `ipd begin` and `ipd finalize` via
    `tests/support.py::run_cli` with `AW_EXECUTION_ROLE=worker` (and no `AW_RUN_ID`) exits `2`,
    emits `AW-LIFECYCLE-ROLE-001`, leaves the plan in `pending/` with status `approved`, writes no
    begin receipt, and leaves `git status --porcelain` clean; non-worker callers are refused while
    a live `runner_shared.run_lock` holds the plan and succeed with matching `run_id` or when no
    live run holds the plan; both `runners.oc.run_opencode` and `runners.agy.run_agy_turn` export
    `AW_EXECUTION_ROLE="worker"` for isolated turns (`self_finalize=True`) and omit it for
    non-isolated turns.
  - A13 (R5.3): `runners.oc.run_opencode` localizes both runbook and plan `--file` attachments
    into the isolated lane (`len(attachment_values(argv)) >= 2`, `attachments_outside_lane == []`),
    with negative controls catching main-checkout and `..` traversal paths.
  - A15b (R5.6a): both `runners.oc.write_report` and `runners.agy.write_report` surface preserved
    lanes, branch name, untracked file detail, and `"unknown-untracked-file"` in
    `execution-report.md` without reading `events.jsonl`, omit the section when no lanes are
    preserved, and drop the section in an event-only negative control when `preserved_worktree` is
    removed from item state.
  - A5c (R2.6, P16): runtime spy/patch delegation proves both `runners.oc` and `runners.agy`
    delegate prompt path projection, isolation notice generation, and preserved-lane summary
    rendering to the single shared definitions in `agent_workflows/lane_containment.py`.
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import (
    artifact_meta,
    ipd_lifecycle,
    lane_containment,
    runner_shared,
    worktree_lease,
)
from agent_workflows.runners import agy as agy_runner
from agent_workflows.runners import oc as oc_runner
from tests import support
from tests.record_builder import RecordBuilder


def _write_ready_plan(repo: Path, *, plan_id: str = "a11abc") -> Path:
    body = (
        "## Goal\n\nDemo goal.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [x] E-01 Demo step\n"
        "  - Depends on: none\n"
        "  - Expected outcome: done\n"
        "  - Execution state: performed\n\n"
        "## Project conventions discovered (Step 0)\n\n- None.\n\n"
        "## Findings\n\nNone.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. Update demo files.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
        "## Required tests / validation\n\n- Run pytest.\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\n- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [x] V-01 validates E-01\n"
        "  - Required evidence: check.\n"
        "  - Observed evidence: done, verified.\n"
        "  - Result: pass\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )
    return Path(
        RecordBuilder(repo).plan(
            id6=plan_id,
            title=f"Demo {plan_id}",
            slug="worker-role-demo",
            when="2026-12-07",
            plan_role="child",
            set="demo",
            order=1,
            status="approved",
            disposition="pending",
            scope_paths="agent_workflows/demo.py, tests/test_demo.py",
            item_dependencies="none",
            priority="medium",
            work_kind="chore",
            author="tester",
            readiness="go-pending-approval",
            approval="2026-12-07, recorded via aw ipd set: status set to approved",
            highest_e_allocated="01",
            raw_fields={"Concern": "Demo concern.", "Scope": "Demo scope."},
            body=body,
        )
    )


def _init_repo_with_plan_and_lane(
    root: Path, *, plan_id: str = "a11abc"
) -> tuple[Path, Path, Path]:
    repo = root / "repo"
    support.clone_template_git_repo(repo)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/runs/\n.aw/worktrees/\n", encoding="utf-8"
    )
    plan_path = _write_ready_plan(repo, plan_id=plan_id)
    (repo / "agent_workflows").mkdir(parents=True, exist_ok=True)
    (repo / "tests").mkdir(parents=True, exist_ok=True)
    (repo / "agent_workflows" / "demo.py").write_text("# demo\n", encoding="utf-8")
    (repo / "tests" / "test_demo.py").write_text("# test\n", encoding="utf-8")
    git_env = support.clean_git_env()
    add_proc = support.git(repo, "add", "-A", env=git_env)
    assert add_proc.returncode == 0, add_proc.stderr
    commit_proc = support.git(repo, "commit", "-q", "-m", "seed plan", env=git_env)
    assert commit_proc.returncode == 0, commit_proc.stderr

    lane = repo / ".aw" / "worktrees" / plan_id
    lane.parent.mkdir(parents=True, exist_ok=True)
    wt_proc = support.git(
        repo,
        "worktree",
        "add",
        "-b",
        f"aw/lane/{plan_id}",
        str(lane),
        env=git_env,
    )
    assert wt_proc.returncode == 0, wt_proc.stderr
    return repo, lane, plan_path


class _DummyPopenProc:
    def __init__(self) -> None:
        self.stdout = io.StringIO("")
        self.stderr = io.StringIO("")
        self.returncode = 0

    def wait(self, timeout: float | None = None) -> int:
        return 0

    def poll(self) -> int:
        return 0


class WorkerRoleAndHolderGateTests(unittest.TestCase):
    """A11 (R4.5) in-lane CLI worker refusal, live-run holder gate, and driver env export."""

    def test_a11_in_lane_worker_cli_begin_and_finalize_refuse_with_no_state_change(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan_id = "a11abc"
            repo, lane, plan_path = _init_repo_with_plan_and_lane(
                Path(tmp), plan_id=plan_id
            )
            lane_plan = lane / plan_path.relative_to(repo)
            worker_env = support.clean_git_env()
            worker_env["AW_EXECUTION_ROLE"] = "worker"
            worker_env.pop("AW_RUN_ID", None)

            begin_proc = support.run_cli(
                "ipd",
                "begin",
                plan_id,
                "--actor",
                "worker-agent",
                cwd=lane,
                env=worker_env,
            )
            begin_out = begin_proc.stdout + begin_proc.stderr
            self.assertEqual(begin_proc.returncode, 2, begin_out)
            self.assertIn("AW-LIFECYCLE-ROLE-001", begin_out)

            finalize_proc = support.run_cli(
                "ipd",
                "finalize",
                plan_id,
                "--actor",
                "worker-agent",
                "-m",
                "should refuse",
                "--apply",
                cwd=lane,
                env=worker_env,
            )
            finalize_out = finalize_proc.stdout + finalize_proc.stderr
            self.assertEqual(finalize_proc.returncode, 2, finalize_out)
            self.assertIn("AW-LIFECYCLE-ROLE-001", finalize_out)

            # Plan remains in pending/ with status approved, no receipt written, git tree clean.
            self.assertTrue(lane_plan.is_file())
            self.assertEqual(
                artifact_meta.read_text(
                    lane_plan.read_text(encoding="utf-8"), record_type="ipd"
                ).status,
                "approved",
            )
            events = artifact_meta.history(
                plan_id, project_context=artifact_meta.legacy_context(lane)
            )
            self.assertFalse(
                any(
                    ev.get("op") == "transition" and ev.get("to") == "executed"
                    for ev in events
                ),
                f"Worker refusal must not record an executed transition: {events}",
            )
            self.assertFalse(
                (
                    lane / ".aw" / "records" / "plans" / "executed" / plan_path.name
                ).exists()
            )
            self.assertIsNone(ipd_lifecycle.read_receipt(lane, plan_id))
            self.assertIsNone(ipd_lifecycle.read_receipt(repo, plan_id))

            git_env = support.clean_git_env()
            lane_status = support.git(lane, "status", "--porcelain", env=git_env)
            self.assertEqual(lane_status.stdout.strip(), "")
            repo_status = support.git(repo, "status", "--porcelain", env=git_env)
            self.assertEqual(repo_status.stdout.strip(), "")

    def test_a11_non_worker_caller_respects_live_run_holder_gate_and_matching_run_id(
        self,
    ) -> None:
        """Non-tabular lifecycle-sequence test contrasting held, matching-run-id, and unheld callers."""
        with tempfile.TemporaryDirectory() as tmp:
            plan_id = "a11hld"
            repo, _, plan_path = _init_repo_with_plan_and_lane(
                Path(tmp), plan_id=plan_id
            )
            holder_run_id = "run-20261207T120000Z-333333"
            run_dir = repo / ".aw" / "runs" / holder_run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "state.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "run_id": holder_run_id,
                        "queue": [{"id6": plan_id, "status": "running"}],
                    }
                ),
                encoding="utf-8",
            )

            # While a live run holds the plan, a non-worker caller without run_id is refused.
            with runner_shared.run_lock(run_dir):
                refused = ipd_lifecycle.begin(
                    repo,
                    plan_path,
                    actor="human-caller",
                    timestamp="2026-12-07T12:00:00Z",
                    env={},
                )
                self.assertEqual(refused.exit_code, 2)
                self.assertIn(holder_run_id, refused.message)
                self.assertIn("is held by live run", refused.message)

                # Driver passing its matching run_id succeeds while the live lock is held.
                matched = ipd_lifecycle.begin(
                    repo,
                    plan_path,
                    actor="driver-caller",
                    timestamp="2026-12-07T12:00:00Z",
                    run_id=holder_run_id,
                    env={},
                )
                self.assertEqual(matched.exit_code, 0, matched.message)

            # Once no live run holds the plan, a non-worker caller without run_id succeeds.
            unheld = ipd_lifecycle.begin(
                repo,
                plan_path,
                actor="human-caller",
                timestamp="2026-12-07T12:05:00Z",
                env={},
            )
            self.assertEqual(unheld.exit_code, 0, unheld.message)

    def test_a11_both_drivers_export_worker_role_for_isolated_and_omit_for_non_isolated(
        self,
    ) -> None:
        """Non-tabular contrast test checking Popen env for isolated vs non-isolated turns across oc and agy."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            lane = root / "lane"
            run_dir = root / "run"
            repo.mkdir(parents=True, exist_ok=True)
            lane.mkdir(parents=True, exist_ok=True)
            for name in ("sessions", "outcomes", "prompts", "logs"):
                (run_dir / name).mkdir(parents=True, exist_ok=True)
            prompt = root / "prompt.txt"
            prompt.write_text("execute plan", encoding="utf-8")
            plan_path = lane / "plan.ipd.md"
            plan_path.write_text("# Plan\n", encoding="utf-8")
            item = {
                "position": 1,
                "id6": "a11env",
                "setid": "demo",
                "action": "execute",
                "attempts": [{"number": 1}],
            }

            # Capture oc.run_opencode env for isolated and non-isolated turns.
            # Run isolated under coordinator_role (ambient AW_EXECUTION_ROLE absent) so
            # asserting "worker" proves active export rather than env inheritance, and run
            # non-isolated under worker_role so asserting absence proves active stripping.
            oc_envs: dict[str, dict[str, str]] = {}
            for mode, work_dir, role_ctx in (
                ("isolated", str(lane), support.coordinator_role),
                ("non_isolated", None, support.worker_role),
            ):
                captured_env: dict[str, str] = {}

                def _fake_oc_popen(argv: list[str], **kwargs: Any) -> _DummyPopenProc:
                    captured_env.update(kwargs.get("env") or {})
                    return _DummyPopenProc()

                state = {
                    "run_id": "run-env-oc",
                    "repo": str(repo),
                    "session_id": None,
                    "set_sessions": {},
                    "session_turn_counts": {},
                    "options": {"opencode": "opencode", "self_finalize": True},
                }
                with role_ctx(), mock.patch.object(
                    oc_runner.subprocess, "Popen", side_effect=_fake_oc_popen
                ):
                    oc_runner.run_opencode(
                        state,
                        run_dir,
                        item,
                        plan_path,
                        prompt,
                        1,
                        work_dir=work_dir,
                    )
                oc_envs[mode] = captured_env

            self.assertEqual(oc_envs["isolated"].get("AW_EXECUTION_ROLE"), "worker")
            self.assertNotIn("AW_EXECUTION_ROLE", oc_envs["non_isolated"])

            # Capture agy.run_agy_turn env for isolated and non-isolated turns.
            agy_envs: dict[str, dict[str, str]] = {}
            for mode, work_dir, role_ctx in (
                ("isolated", str(lane), support.coordinator_role),
                ("non_isolated", None, support.worker_role),
            ):
                captured_env = {}

                def _fake_agy_popen(argv: list[str], **kwargs: Any) -> _DummyPopenProc:
                    captured_env.update(kwargs.get("env") or {})
                    return _DummyPopenProc()

                state = {
                    "run_id": "run-env-agy",
                    "repo": str(repo),
                    "options": {
                        "agy_executable": sys.executable,
                        "self_finalize": True,
                    },
                }
                with role_ctx(), mock.patch.object(
                    agy_runner.subprocess, "Popen", side_effect=_fake_agy_popen
                ):
                    agy_runner.run_agy_turn(
                        state,
                        run_dir,
                        item,
                        prompt,
                        1,
                        session_id=None,
                        use_continue=False,
                        work_dir=work_dir,
                    )
                agy_envs[mode] = captured_env

            self.assertEqual(agy_envs["isolated"].get("AW_EXECUTION_ROLE"), "worker")
            self.assertNotIn("AW_EXECUTION_ROLE", agy_envs["non_isolated"])


class AttachmentLocalizationTests(unittest.TestCase):
    """A13 (R5.3) end-to-end `--file` attachment localization and negative controls."""

    def test_a13_run_opencode_localizes_runbook_and_plan_attachments_inside_lane(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            main_checkout = root / "main"
            lane = root / "lane"
            run_dir = root / "run"
            main_checkout.mkdir(parents=True, exist_ok=True)
            lane.mkdir(parents=True, exist_ok=True)
            for name in ("sessions", "outcomes", "prompts", "logs"):
                (run_dir / name).mkdir(parents=True, exist_ok=True)

            outer_runbook = main_checkout / "runbook.md"
            outer_plan = main_checkout / "plan.ipd.md"
            outer_runbook.write_text("# Driver Runbook\n", encoding="utf-8")
            outer_plan.write_text("# Execution Plan\n", encoding="utf-8")
            prompt_path = run_dir / "prompts" / "01-a13abc-attempt-1.md"
            prompt_path.write_text("execute plan", encoding="utf-8")

            lane_containment.materialize_lane_inputs(
                lane_root=lane,
                plan_path=outer_plan,
                runbook_path=outer_runbook,
                revision=1,
            )

            captured: dict[str, list[str]] = {}

            def _capture_popen(argv: list[str], **_kwargs: Any) -> _DummyPopenProc:
                captured["argv"] = list(argv)
                return _DummyPopenProc()

            state = {
                "run_id": "run-a13-test",
                "repo": str(main_checkout),
                "runbook": str(outer_runbook),
                "session_id": None,
                "set_sessions": {},
                "session_turn_counts": {},
                "options": {"opencode": "opencode"},
            }
            item = {
                "position": 1,
                "id6": "a13abc",
                "setid": "demo",
                "action": "execute",
                "attempts": [{"number": 1, "lane_input_revision": 1}],
            }

            with mock.patch.object(
                oc_runner.subprocess, "Popen", side_effect=_capture_popen
            ):
                oc_runner.run_opencode(
                    state,
                    run_dir,
                    item,
                    outer_plan,
                    prompt_path,
                    1,
                    work_dir=str(lane),
                )

            argv = captured.get("argv") or []
            attachments = lane_containment.attachment_values(argv)
            self.assertGreaterEqual(len(attachments), 2)
            self.assertEqual(lane_containment.attachments_outside_lane(argv, lane), [])

            lane_resolved = lane.resolve()
            outer_resolved = {outer_plan.resolve(), outer_runbook.resolve()}
            for attached in attachments:
                attached_resolved = Path(attached).resolve()
                self.assertIn(lane_resolved, attached_resolved.parents)
                self.assertNotIn(attached_resolved, outer_resolved)

            # Negative controls: attachments_outside_lane catches both main-checkout and `..` traversal.
            main_checkout_argv = ["opencode", "run", "--file", str(outer_plan)]
            self.assertEqual(
                lane_containment.attachments_outside_lane(main_checkout_argv, lane),
                [str(outer_plan)],
            )
            traversal_target = str(lane / ".." / "main" / "plan.ipd.md")
            traversal_argv = ["opencode", "run", "--file", traversal_target]
            self.assertEqual(
                lane_containment.attachments_outside_lane(traversal_argv, lane),
                [traversal_target],
            )


class PreservedLaneSummaryVisibilityTests(unittest.TestCase):
    """A15b (R5.6a) preserved-lane summary visibility in both drivers' execution reports."""

    def _base_state(self, repo: Path, item: dict[str, Any]) -> dict[str, Any]:
        return {
            "run_id": "run-a15b-test",
            "repo": str(repo),
            "created_at": "2026-12-07T12:00:00Z",
            "updated_at": "2026-12-07T12:01:00Z",
            "selectors": ["demo"],
            "set_sessions": {},
            "options": {},
            "queue": [item],
        }

    def test_a15b_both_drivers_render_preserved_lanes_and_event_only_negative_control(
        self,
    ) -> None:
        """Non-tabular contrast test verifying preserved summary visibility, clean omission, and event-only negative control."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            lane = root / "lane-abc123"
            (lane / "work").mkdir(parents=True, exist_ok=True)
            (lane / "work" / "note.txt").write_text(
                "untracked note\n", encoding="utf-8"
            )
            repo.mkdir(parents=True, exist_ok=True)

            handle = worktree_lease.WorktreeHandle(
                lane_id="abc123",
                path=lane,
                branch="aw/lane/abc123",
                base_commit="deadbeef",
                disposition="created",
            )

            for driver_name, driver_mod in (("oc", oc_runner), ("agy", agy_runner)):
                run_dir = root / f"run-{driver_name}"
                run_dir.mkdir(parents=True, exist_ok=True)

                # Clean run with no preserved lanes emits no Preserved lanes section.
                clean_item: dict[str, Any] = {
                    "position": 1,
                    "id6": "abc123",
                    "setid": "demo",
                    "action": "execute",
                    "status": "executed",
                    "attempts": [],
                }
                clean_state = self._base_state(repo, clean_item)
                driver_mod.write_report(run_dir, clean_state)
                clean_report = (run_dir / "execution-report.md").read_text(
                    encoding="utf-8"
                )
                self.assertNotIn("Preserved lanes", clean_report)

                # Preserved lane recorded via record_lane_preserved appears in execution-report.md.
                preserved_item: dict[str, Any] = {
                    "position": 1,
                    "id6": "abc123",
                    "setid": "demo",
                    "action": "execute",
                    "status": "fail-gate",
                    "attempts": [],
                }
                lane_containment.record_lane_preserved(
                    run_dir=run_dir,
                    item=preserved_item,
                    handle=handle,
                    reason="unclassified untracked file: work/note.txt",
                    reason_codes=("unknown-untracked-file",),
                )
                preserved_state = self._base_state(repo, preserved_item)
                driver_mod.write_report(run_dir, preserved_state)
                report_text = (run_dir / "execution-report.md").read_text(
                    encoding="utf-8"
                )
                self.assertIn(
                    "Preserved lanes",
                    report_text,
                    f"{driver_name} report omitted Preserved lanes heading",
                )
                self.assertIn("aw/lane/abc123", report_text)
                self.assertIn("work/note.txt", report_text)
                self.assertIn("unknown-untracked-file", report_text)

                # Event-only negative control: events.jsonl stays on disk, but dropping
                # preserved_worktree from item state removes the Preserved lanes section.
                self.assertTrue((run_dir / "events.jsonl").is_file())
                preserved_item.pop("preserved_worktree", None)
                driver_mod.write_report(run_dir, preserved_state)
                event_only_report = (run_dir / "execution-report.md").read_text(
                    encoding="utf-8"
                )
                self.assertNotIn(
                    "Preserved lanes",
                    event_only_report,
                    f"{driver_name} report kept Preserved lanes after dropping item state",
                )


class TwinDriverDelegationTests(unittest.TestCase):
    """A5c (R2.6, P16) behavioral runtime spy/patch delegation proof across oc and agy."""

    def test_a5c_both_drivers_delegate_prompt_projection_and_isolation_notice_to_lane_containment(
        self,
    ) -> None:
        """Non-tabular spy/patch delegation test proving both drivers call lane_containment single definitions."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            lane = repo / ".aw" / "worktrees" / "a5c123"
            run_dir = repo / ".aw" / "runs" / "run-a5c-test"
            plan_path = (
                lane
                / ".aw"
                / "records"
                / "plans"
                / "pending"
                / "20261207-demo-01-a5c123-demo.ipd.md"
            )
            plan_path.parent.mkdir(parents=True, exist_ok=True)
            plan_path.write_text(
                "---\nid: a5c123\nstatus: approved\n---\n", encoding="utf-8"
            )
            run_dir.mkdir(parents=True, exist_ok=True)

            state = {"run_id": "run-a5c-test", "repo": str(repo), "options": {}}
            item = {
                "position": 1,
                "id6": "a5c123",
                "setid": "demo",
                "action": "execute",
                "attempts": [],
            }

            real_project = lane_containment.project_worker_paths
            real_notice = lane_containment.isolation_notice
            sentinel_notice = "\n## SENTINEL-ISOLATION-NOTICE-A5C\n"
            sentinel_sub_dir = ".aw/state/lane-submissions/sentinel-a5c"
            project_calls: list[str] = []
            notice_calls: list[Path | None] = []

            def _spy_project(**kwargs: Any) -> lane_containment.WorkerPaths:
                project_calls.append(str(kwargs.get("run_id")))
                base = real_project(**kwargs)
                return base._replace(
                    prompt_run_dir=sentinel_sub_dir,
                    prompt_decisions=f"{sentinel_sub_dir}/decisions-and-questions.md",
                    prompt_outcome=f"{sentinel_sub_dir}/outcomes/01-a5c123.json",
                )

            def _spy_notice(lane_root: Path | None) -> str:
                notice_calls.append(lane_root)
                _ = real_notice(lane_root)
                return sentinel_notice

            with mock.patch.object(
                lane_containment, "project_worker_paths", side_effect=_spy_project
            ), mock.patch.object(
                lane_containment, "isolation_notice", side_effect=_spy_notice
            ):
                oc_prompt = oc_runner.build_prompt(
                    item, state, run_dir, plan_path, recovery=False, lane_root=lane
                )
                agy_prompt = agy_runner.build_prompt(
                    item, state, run_dir, plan_path, recovery=False, lane_root=lane
                )

            self.assertEqual(len(project_calls), 2)
            self.assertEqual(len(notice_calls), 2)
            for label, rendered in (("oc", oc_prompt), ("agy", agy_prompt)):
                self.assertIn(
                    sentinel_notice.strip(),
                    rendered,
                    f"{label}.build_prompt did not reflect patched isolation_notice",
                )
                self.assertIn(
                    f"{sentinel_sub_dir}/outcomes/01-a5c123.json",
                    rendered,
                    f"{label}.build_prompt did not reflect patched project_worker_paths",
                )

    def test_a5c_both_drivers_delegate_preserved_lanes_formatting_to_lane_containment(
        self,
    ) -> None:
        """Non-tabular spy/patch delegation test proving patching format_preserved_lanes affects both drivers."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            lane = root / "lane-a5c123"
            repo.mkdir(parents=True, exist_ok=True)
            lane.mkdir(parents=True, exist_ok=True)

            item: dict[str, Any] = {
                "position": 1,
                "id6": "a5c123",
                "setid": "demo",
                "action": "execute",
                "status": "fail-gate",
                "attempts": [],
            }
            handle = worktree_lease.WorktreeHandle(
                lane_id="a5c123",
                path=lane,
                branch="aw/lane/a5c123",
                base_commit="deadbeef",
                disposition="created",
            )
            lane_containment.record_preserved_lane_state(
                item=item,
                handle=handle,
                reason="unclassified untracked file: work/note.txt",
                reason_codes=("unknown-untracked-file",),
            )
            state = {
                "run_id": "run-a5c-report",
                "repo": str(repo),
                "created_at": "2026-12-07T12:00:00Z",
                "updated_at": "2026-12-07T12:01:00Z",
                "selectors": ["demo"],
                "set_sessions": {},
                "options": {},
                "queue": [item],
            }

            oc_run_dir = root / "run-oc"
            agy_run_dir = root / "run-agy"
            oc_run_dir.mkdir(parents=True, exist_ok=True)
            agy_run_dir.mkdir(parents=True, exist_ok=True)

            # Patching format_preserved_lanes to [] silences the section in both drivers.
            with mock.patch.object(
                lane_containment, "format_preserved_lanes", return_value=[]
            ) as patched_fmt:
                oc_runner.write_report(oc_run_dir, state)
                agy_runner.write_report(agy_run_dir, state)
                self.assertEqual(patched_fmt.call_count, 2)

            self.assertNotIn(
                "Preserved lanes",
                (oc_run_dir / "execution-report.md").read_text(encoding="utf-8"),
            )
            self.assertNotIn(
                "Preserved lanes",
                (agy_run_dir / "execution-report.md").read_text(encoding="utf-8"),
            )

            # Restoring format_preserved_lanes restores the section in both drivers.
            oc_runner.write_report(oc_run_dir, state)
            agy_runner.write_report(agy_run_dir, state)
            self.assertIn(
                "Preserved lanes",
                (oc_run_dir / "execution-report.md").read_text(encoding="utf-8"),
            )
            self.assertIn(
                "Preserved lanes",
                (agy_run_dir / "execution-report.md").read_text(encoding="utf-8"),
            )


if __name__ == "__main__":
    unittest.main()
