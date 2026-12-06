"""Behavioral regression tests for --full-auto commit cleanliness and review-sweep diff isolation."""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from agent_workflows import (
    artifact_meta,
    coverage_record,
    run_viewer,
    runner_shared,
)
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from agent_workflows.render_stream import (
    Palette,
    _strip_ansi,
    render_run_summary_table,
)
from tests.record_builder import RecordBuilder, assert_field


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True)
    (repo / ".aw" / "records" / "reviews").mkdir(parents=True)
    (repo / ".aw" / "records" / "runs").mkdir(parents=True)
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "init")
    return repo


def _write_ipd(
    repo: Path,
    id6: str,
    *,
    set_name: str = "sample",
    slug: str = "sample",
    status: str,
    readiness: str | None = None,
    deferred_body: str = "None.",
) -> Path:
    history_entries: list[str] = []
    if readiness:
        history_entries.append(
            f"- 2026-11-21 /plan-review (test): APPROVE; review record .aw/records/reviews/20261121-{set_name}-01-{id6}-{slug}.review.md"
        )
    history_entries.append(f"- 2026-11-21 {status} (Test): ready.")
    plan_path = (
        repo
        / ".aw"
        / "records"
        / "plans"
        / "pending"
        / f"20261121-{set_name}-01-{id6}-{slug}.ipd.md"
    )
    meta_log = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    if meta_log.exists():
        meta_log.unlink()
    if plan_path.exists():
        plan_path.unlink()
    return Path(
        RecordBuilder(repo).plan(
            title=f"Sample plan {id6}",
            when="2026-11-21",
            plan_role="child",
            scope_paths=f"README.md, .aw/records/plans/pending/20261121-{set_name}-01-{id6}-{slug}.ipd.md",
            item_dependencies="none",
            status=status,
            readiness=readiness,
            short_description=f"Sample plan {id6}",
            work_kind="bug",
            priority="high",
            set=set_name,
            order=1,
            slug=slug,
            highest_e_allocated="01",
            author="Test",
            id6=id6,
            history=history_entries,
            raw_fields={"Concern": "sample", "Scope": "`README.md`"},
            body=(
                "## Goal\n\n"
                f"Verify {id6} cleanly.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "### Task group 1: Update\n\n"
                "- [ ] E-01 Update README.md\n"
                "  - Depends on: none\n"
                "  - Expected outcome: README.md updated.\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\n"
                "- Standard repo conventions.\n\n"
                "## Findings\n\n"
                "None.\n\n"
                "## Proposed changes (ordered, validatable)\n\n"
                "1. Edit README.md.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                f"{deferred_body}\n\n"
                "## Scope check\n\n"
                "- Over-scope: none.\n"
                "- Under-scope: none.\n\n"
                "## Required tests / validation\n\n"
                "- Run targeted tests.\n\n"
                "## Spec / documentation sync\n\n"
                "- N/A: test fixture.\n\n"
                "## Open questions\n\n"
                "None.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: Pasted git diff of README.md.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n\n"
                "Approve before execution."
            ),
        )
    )


class FullAutoAndReviewSweepFixTests(unittest.TestCase):
    def test_set_plan_approved_commits_on_git_repo_leaving_main_clean(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            plan = _write_ipd(
                repo, "fa0001", status="reviewed", readiness="go-pending-approval"
            )
            _git(repo, "add", ".aw/records")
            _git(repo, "commit", "-m", "add reviewed plan")
            before_head = _git(repo, "rev-parse", "HEAD")

            runner_shared.set_plan_approved(
                repo,
                "fa0001",
                runner_shared.FULL_AUTO_APPROVAL_MESSAGE,
                labels=runner_shared.AGY_HOST_LABELS,
                argv_builder=runner_shared.pinned_module_argv,
                run_checked=agy_runipd.run_checked,
            )

            after_head = _git(repo, "rev-parse", "HEAD")
            self.assertNotEqual(
                after_head,
                before_head,
                "set_plan_approved must commit auto-approved on a Git repo so main does not stay dirty",
            )
            self.assertEqual(
                _git(repo, "status", "--porcelain", "--", str(plan.relative_to(repo))),
                "",
            )
            self.assertEqual(_git(repo, "diff", "--name-only"), "")
            assert_field(plan, "status", "auto-approved")

    def test_set_plan_approved_uses_no_commit_outside_git_repo(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            non_git = Path(td) / "plain"
            non_git.mkdir()
            captured: list[list[str]] = []

            def fake_run_checked(
                argv: list[str], cwd: Path | None = None, **kwargs: object
            ) -> str:
                captured.append(list(argv))
                return ""

            runner_shared.set_plan_approved(
                non_git,
                "fa0002",
                runner_shared.FULL_AUTO_APPROVAL_MESSAGE,
                labels=runner_shared.AGY_HOST_LABELS,
                argv_builder=lambda args: ["aw", *args],
                run_checked=fake_run_checked,
            )
            self.assertEqual(len(captured), 1)
            self.assertIn("--no-commit", captured[0])

    def test_review_integration_ignores_unrelated_broken_plan_already_on_main(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            plan_ok = _write_ipd(repo, "rv0001", status="to-review")
            _git(repo, "add", ".aw/records")
            _git(repo, "commit", "-m", "add valid plan rv0001")
            sweep_start_base = _git(repo, "rev-parse", "HEAD")

            # Allocate a shared review-sweep lane at sweep_start_base.
            run_dir = repo / ".aw" / "records" / "runs" / "run-test-sweep"
            run_dir.mkdir(parents=True, exist_ok=True)
            state: dict[str, object] = {"run_id": "run-test-sweep"}
            handle, _ = runner_shared.acquire_review_sweep_lane(
                repo, run_dir, state, save_state=lambda _rd, _st: None
            )
            self.assertEqual(handle.base_commit, sweep_start_base)

            # Simulate an unrelated commit landing on main with an uncarried obligation in another plan.
            _write_ipd(
                repo,
                "bad999",
                set_name="other",
                slug="other",
                status="to-review",
                deferred_body="- Follow-up work with no carrier at all.",
            )
            _git(repo, "add", ".aw/records/plans", ".aw/records/meta")
            _git(
                repo,
                "commit",
                "-m",
                "unrelated main commit with uncarried obligation in bad999",
            )
            new_main_head = _git(repo, "rev-parse", "HEAD")

            # 1. Re-acquiring the shared sweep lane refreshes base_commit to current main.
            refreshed_handle, refresh = runner_shared.acquire_review_sweep_lane(
                repo, run_dir, state, save_state=lambda _rd, _st: None
            )
            self.assertIsNotNone(refresh)
            assert refresh is not None
            self.assertTrue(refresh.refreshed)
            self.assertEqual(refreshed_handle.base_commit, new_main_head)

            # 2. Commit a clean review of rv0001 on the sweep branch, then integrate even if a
            # caller passes a STALE base_commit pointing before bad999 landed on main.
            wt = Path(refreshed_handle.path)
            _write_ipd(wt, "rv0001", status="reviewed", readiness="go")
            wt_review = Path(
                RecordBuilder(wt).review(
                    subject="rv0001",
                    subject_type="ipd",
                    when="2026-11-21",
                    set="sample",
                    order=1,
                    slug="sample",
                    verdict="APPROVE",
                    reviewer="test",
                    readiness="go",
                )
            )
            _git(
                wt,
                "add",
                str(plan_ok.relative_to(repo)),
                ".aw/records/meta/rv0001.jsonl",
                str(wt_review.relative_to(wt)),
            )
            _git(wt, "commit", "-m", "plan-review: rv0001 reviewed")

            stale_handle = SimpleNamespace(
                lane_id=refreshed_handle.lane_id,
                branch=refreshed_handle.branch,
                path=refreshed_handle.path,
                base_commit=sweep_start_base,
            )
            integrated, reason, kind = agy_runipd.integrate_review_lane_branch(
                repo, stale_handle, "rv0001"
            )
            self.assertTrue(
                integrated,
                f"expected clean review to integrate, got: {kind} / {reason}",
            )
            self.assertEqual(kind, "integrated")
            assert_field(plan_ok, "status", "reviewed")

            # 3. Conversely, if a review branch ITSELF introduces an uncarried obligation,
            # integration MUST still refuse it.
            _write_ipd(
                wt,
                "rv0001",
                status="reviewed",
                readiness="go",
                deferred_body="- Uncarried follow-up introduced by this review itself.",
            )
            _git(
                wt,
                "add",
                str(plan_ok.relative_to(repo)),
                ".aw/records/meta/rv0001.jsonl",
            )
            _git(wt, "commit", "-m", "plan-review: introduce uncarried obligation")
            integrated_bad, reason_bad, _kind_bad = (
                agy_runipd.integrate_review_lane_branch(
                    repo, refreshed_handle, "rv0001"
                )
            )
            self.assertFalse(integrated_bad)
            self.assertIn("uncarried obligation", reason_bad)

    def test_full_auto_review_stop_preserves_phase_summary_and_audit(self) -> None:
        """95bof-wov89 V-02: end-to-end oc_runipd.execute_item review -> auto-approved handoff."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            plan_path = _write_ipd(
                repo,
                "fa0009",
                set_name="72qay-veg68",
                slug="handoff",
                status="to-review",
            )
            _git(repo, "add", ".aw/records")
            _git(repo, "commit", "-m", "add to-review plan fa0009")

            run_dir = repo / ".aw" / "records" / "runs" / "run-test-fullauto-handoff"
            run_dir.mkdir(parents=True, exist_ok=True)
            item: dict[str, object] = {
                "position": 1,
                "id6": "fa0009",
                "setid": "72qay-veg68",
                "configured_file": str(plan_path.relative_to(repo)),
                "artifact_type": "ipd",
                "action": "review",
                "initial_status": "to-review",
                "status": "queued",
                "review_handler": "plan-review",
                "attempts": [],
            }
            state: dict[str, object] = {
                "run_id": "run-test-fullauto-handoff",
                "repo": str(repo),
                "options": {
                    "full_auto": True,
                    "isolate_worktree": False,
                },
                "queue": [item],
            }

            def fake_run(st, rd, it, p_rec, prompt_file, att_no, *a, **kw):
                ctx = artifact_meta.legacy_context(Path(st["repo"]))
                artifact_meta.append(
                    it["id6"],
                    [
                        {
                            "op": "review",
                            "round": 1,
                            "review_kind": "gate",
                            "verdict": "APPROVE",
                            "readiness": "go-pending-approval",
                        },
                        {
                            "op": "transition",
                            "from": "to-review",
                            "to": "reviewed",
                            "message": "/plan-review: APPROVE",
                        },
                    ],
                    dry_run=False,
                    project_context=ctx,
                    actor={"tool": "opencode"},
                )
                RecordBuilder(repo).review(
                    subject="fa0009",
                    subject_type="ipd",
                    when="2026-11-21",
                    set="72qay-veg68",
                    order=1,
                    slug="handoff",
                    verdict="APPROVE",
                    reviewer="test",
                    readiness="go-pending-approval",
                )
                return 0, "ses-handoff", str(rd / "log"), ["oc"]

            with mock.patch.object(oc_runipd, "run_opencode", fake_run):
                oc_runipd.execute_item(run_dir, state, item, recovery=False)

            saved_state = json.loads(
                (run_dir / "state.json").read_text(encoding="utf-8")
            )
            saved_item = saved_state["queue"][0]
            self.assertEqual(saved_item["action"], "execute")
            self.assertEqual(saved_item["status"], "queued")
            self.assertTrue(saved_item.get("auto_approved"))
            self.assertEqual(saved_item["run_state_position"], "runnable")
            self.assertEqual(saved_item["run_state_violations"], [])
            self.assertEqual(
                saved_item["run_state_check"],
                {
                    "outcome": "phase-advance",
                    "source": None,
                    "target": "runnable",
                    "source_status": "reviewed",
                    "target_status": "queued",
                    "phase": "review -> execute",
                },
            )

            # AW RUN SUMMARY surfaces the completed review handoff.
            summary_plain = _strip_ansi(
                render_run_summary_table(saved_state, pal=Palette(False))
            )
            row = next(line for line in summary_plain.splitlines() if "fa0009" in line)
            self.assertIn("review -> execute", row)
            self.assertIn("reviewed -> queued", row)
            self.assertIn("1 reviewed -> queued", summary_plain)
            self.assertIn("Total (1/1 items run)", summary_plain)

            # aw runs viewer accepts the on-disk auto-approved plan with no status disagreement.
            run_summary = run_viewer.load_run_summary(run_dir, repo_root=repo)
            self.assertIsNotNone(run_summary)
            assert run_summary is not None
            self.assertEqual(len(run_summary.steps), 1)
            step = run_summary.steps[0]
            audit = run_viewer.audit_step_artifact(step, repo_root=repo)
            reasons = run_viewer.step_issue_reasons(audit, step)
            self.assertFalse(audit.status_mismatch)
            self.assertFalse(audit.has_discrepancy)
            self.assertEqual(audit.difference_class, "unchanged")
            self.assertEqual(audit.expected_status, "auto-approved")
            self.assertNotIn("on-disk status disagrees with the run record", reasons)


def _init_routing_repo(root: Path) -> Path:
    repo = _init_repo(root)
    (repo / ".gitignore").write_text(".aw/records/runs/\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-m", "ignore run records")
    return repo


def _write_ready_orchestrator_set(
    repo: Path,
    *,
    orch_id6: str,
    child_id6: str,
    set_name: str = "orcrout",
    orch_status: str = "to-review",
    child_status: str = "executed",
    child_bucket: str = "executed",
) -> tuple[Path, Path]:
    """Create a committed ready orchestrator + child Set in a git repo."""
    (repo / ".aw" / "records" / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    child_path = Path(
        RecordBuilder(repo).plan(
            title=f"Child plan {child_id6}",
            when="2026-11-21",
            plan_role="child",
            scope_paths="README.md",
            item_dependencies="none",
            status=child_status,
            disposition=child_bucket,
            short_description=f"Child plan {child_id6}",
            work_kind="bug",
            priority="high",
            set=set_name,
            order=1,
            slug="child-work",
            highest_e_allocated="01",
            author="Test",
            id6=child_id6,
            raw_fields={"Concern": "child concern", "Scope": "`README.md`"},
            body=(
                "## Goal\n\n"
                f"Deliver child {child_id6}.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "### Task group 1: Child work\n\n"
                "- [x] E-01 Update README.md\n"
                "  - Depends on: none\n"
                "  - Expected outcome: README.md updated.\n"
                "  - Execution state: performed\n\n"
                "## Project conventions discovered (Step 0)\n\n"
                "- Standard repo conventions.\n\n"
                "## Findings\n\n"
                "None.\n\n"
                "## Proposed changes (ordered, validatable)\n\n"
                "1. Update README.md.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                "None.\n\n"
                "## Scope check\n\n"
                "- Over-scope: none.\n"
                "- Under-scope: none.\n\n"
                "## Required tests / validation\n\n"
                "- Targeted pytest.\n\n"
                "## Spec / documentation sync\n\n"
                "- N/A: test fixture.\n\n"
                "## Open questions\n\n"
                "No open questions.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [x] V-01 validates E-01\n"
                "  - Required evidence: diff.\n"
                "  - Observed evidence: applied.\n"
                "  - Result: pass\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n\n"
                "Approve before execution."
            ),
        )
    )
    child_rel = child_path.relative_to(repo).as_posix()
    orch_path = Path(
        RecordBuilder(repo).plan(
            title=f"Orchestrator plan {orch_id6}",
            when="2026-11-21",
            plan_role="orchestrator",
            scope_paths="none",
            item_dependencies="none",
            status=orch_status,
            disposition="pending",
            short_description=f"Orchestrator plan {orch_id6}",
            work_kind="bug",
            priority="high",
            set=set_name,
            order=0,
            slug="orchestrator",
            highest_e_allocated="01",
            author="Test",
            id6=orch_id6,
            raw_fields={
                "Concern": "orchestrator concern",
                "Scope": "orchestrator scope",
            },
            body=(
                "## Goal\n\n"
                f"Coordinate Set {set_name} until child {child_id6} reaches executed.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                f"- [ ] E-01 CONFIRM {child_id6} REACHED executed\n"
                "  - Depends on: none\n"
                f"  - Expected outcome: {child_id6} reads status executed on disk.\n"
                "  - Execution state: pending\n\n"
                "## Child IPDs, sequence, and dependencies\n\n"
                "| Order | Id | Status | Plan | Depends on |\n"
                "|---|---|---|---|---|\n"
                f"| 01 | {child_id6} | {child_status} | {child_rel} | none |\n\n"
                "## Completion criteria (the whole Set is done only when)\n\n"
                f"- Child {child_id6} is executed.\n\n"
                "## Cross-IPD validation\n\n"
                "- None.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                "None.\n\n"
                "## Scope check\n\n"
                "- Over-scope: none.\n"
                "- Under-scope: none.\n\n"
                "## Required tests / validation\n\n"
                "- Targeted pytest.\n\n"
                "## Open questions\n\n"
                "No open questions.\n\n"
                "## Validation and cross-check (verify before reporting the Set complete)\n\n"
                "- [ ] V-01 validates E-01\n"
                f"  - Required evidence: {child_id6} in executed/.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n\n"
                "Approve before execution."
            ),
        )
    )
    coverage_record.write(
        orch_path, verdict=coverage_record.COVERAGE_PASS, commit=False
    )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", f"add ready orchestrator set {set_name}")
    return orch_path, child_path


def _write_standard_ipd(
    repo: Path,
    id6: str,
    *,
    set_name: str = "stdset",
    slug: str = "stdplan",
    status: str = "to-review",
) -> Path:
    """Create a committed standard IPD with no plan_role / - Kind: field."""
    plan_path = Path(
        RecordBuilder(repo).plan(
            title=f"Standard plan {id6}",
            when="2026-11-21",
            plan_role="child",
            scope_paths="README.md",
            item_dependencies="none",
            status=status,
            short_description=f"Standard plan {id6}",
            work_kind="bug",
            priority="high",
            set=set_name,
            order=1,
            slug=slug,
            highest_e_allocated="01",
            author="Test",
            id6=id6,
            raw_fields={"Concern": "sample", "Scope": "`README.md`", "Kind": None},
            body=(
                "## Goal\n\n"
                f"Verify {id6} cleanly.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "### Task group 1: Update\n\n"
                "- [ ] E-01 Update README.md\n"
                "  - Depends on: none\n"
                "  - Expected outcome: README.md updated.\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\n\n"
                "- Standard repo conventions.\n\n"
                "## Findings\n\n"
                "None.\n\n"
                "## Proposed changes (ordered, validatable)\n\n"
                "1. Edit README.md.\n\n"
                "## Deferred / out of scope (with reason)\n\n"
                "None.\n\n"
                "## Scope check\n\n"
                "- Over-scope: none.\n"
                "- Under-scope: none.\n\n"
                "## Required tests / validation\n\n"
                "- Run targeted tests.\n\n"
                "## Spec / documentation sync\n\n"
                "- N/A: test fixture.\n\n"
                "## Open questions\n\n"
                "No open questions.\n\n"
                "## Validation and cross-check (verify before reporting done)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: Pasted git diff of README.md.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required\n\n"
                "Approve before execution."
            ),
        )
    )
    _git(repo, "add", ".aw/records")
    _git(repo, "commit", "-m", f"add standard plan {id6}")
    return plan_path


def _record_gate_review_approve(
    repo: Path, id6: str, *, tool: str = "opencode"
) -> None:
    """Append a metadata-v2 gate review APPROVE and to-review -> reviewed transition."""
    ctx = artifact_meta.legacy_context(repo)
    artifact_meta.append(
        id6,
        [
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
            },
            {
                "op": "transition",
                "from": "to-review",
                "to": "reviewed",
                "message": "/plan-review: APPROVE",
            },
        ],
        dry_run=False,
        project_context=ctx,
        actor={"tool": tool},
    )


def _read_events(run_dir: Path) -> list[dict[str, object]]:
    events_path = run_dir / "events.jsonl"
    if not events_path.exists():
        return []
    return [
        json.loads(line)
        for line in events_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class FullAutoOrchestratorRoutingTests(unittest.TestCase):
    """Behavioral regression tests for --full-auto post-review action derivation (85guy-hag49 / 16vaf-yaj82)."""

    def _run_single_review_item(
        self,
        repo: Path,
        plan_path: Path,
        *,
        id6: str,
        setid: str,
        item_kind: str | None,
        include_kind_key: bool = True,
        run_action: str | None = None,
    ) -> tuple[dict[str, object], Path, str, str]:
        run_dir = repo / ".aw" / "records" / "runs" / f"run-test-{id6}"
        run_dir.mkdir(parents=True, exist_ok=True)
        item: dict[str, object] = {
            "position": 1,
            "id6": id6,
            "setid": setid,
            "configured_file": str(plan_path.relative_to(repo)),
            "artifact_type": "ipd",
            "action": "review",
            "status": "queued",
            "review_handler": "plan-review",
            "attempts": [],
        }
        if include_kind_key and item_kind is not None:
            item["kind"] = item_kind
        options: dict[str, object] = {
            "full_auto": True,
            "isolate_worktree": False,
        }
        if run_action is not None:
            options["action"] = run_action
        state: dict[str, object] = {
            "run_id": f"run-test-{id6}",
            "repo": str(repo),
            "options": options,
            "queue": [item],
        }

        def fake_run(st, rd, it, p_rec, prompt_file, att_no, *a, **kw):
            _record_gate_review_approve(Path(st["repo"]), str(it["id6"]))
            return 0, "ses-1", rd / "turn.log", ["opencode"]

        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with (
            mock.patch.object(oc_runipd, "run_opencode", fake_run),
            contextlib.redirect_stdout(out_buf),
            contextlib.redirect_stderr(err_buf),
        ):
            oc_runipd.execute_item(run_dir, state, item, recovery=False)
        return item, run_dir, out_buf.getvalue(), err_buf.getvalue()

    @pytest.mark.core
    def test_execute_item_core_orchestrator_with_kind_routes_to_orchestrate(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_routing_repo(Path(td))
            orch_path, _ = _write_ready_orchestrator_set(
                repo, orch_id6="orc001", child_id6="chd001", set_name="orcs01"
            )
            item, run_dir, stdout, stderr = self._run_single_review_item(
                repo,
                orch_path,
                id6="orc001",
                setid="orcs01",
                item_kind="orchestrator",
                include_kind_key=True,
            )

            self.assertNotIn("Failed to auto-approve", stderr)
            self.assertNotIn("Failed to auto-approve", stdout)
            self.assertEqual(item["action"], "orchestrate")
            self.assertEqual(item["status"], "queued")
            self.assertTrue(item.get("auto_approved"))
            assert_field(orch_path, "status", "auto-approved")
            st = artifact_meta.read(
                "orc001", project_context=artifact_meta.legacy_context(repo)
            )
            self.assertEqual(st.status, "auto-approved")
            events = _read_events(run_dir)
            self.assertTrue(
                any(
                    ev.get("event") == "ipd-auto-approved" and ev.get("id6") == "orc001"
                    for ev in events
                )
            )
            self.assertIn("progressing to orchestrator retirement", stdout)
            self.assertNotIn("progressing to execution", stdout)

    @pytest.mark.core
    def test_execute_item_core_orchestrator_without_kind_falls_back_to_plan_file(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_routing_repo(Path(td))
            orch_path, _ = _write_ready_orchestrator_set(
                repo, orch_id6="orc002", child_id6="chd002", set_name="orcs02"
            )
            item, run_dir, stdout, stderr = self._run_single_review_item(
                repo,
                orch_path,
                id6="orc002",
                setid="orcs02",
                item_kind=None,
                include_kind_key=False,
            )

            self.assertNotIn("kind", item)
            self.assertNotIn("Failed to auto-approve", stderr)
            self.assertNotIn("Failed to auto-approve", stdout)
            self.assertEqual(item["action"], "orchestrate")
            self.assertEqual(item["status"], "queued")
            self.assertTrue(item.get("auto_approved"))
            assert_field(orch_path, "status", "auto-approved")
            events = _read_events(run_dir)
            self.assertTrue(
                any(
                    ev.get("event") == "ipd-auto-approved" and ev.get("id6") == "orc002"
                    for ev in events
                )
            )
            self.assertIn("progressing to orchestrator retirement", stdout)
            self.assertNotIn("progressing to execution", stdout)

    @pytest.mark.core
    def test_execute_item_core_child_routes_to_execute(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_routing_repo(Path(td))
            child_path = _write_ipd(
                repo, "chd003", set_name="chds03", slug="child", status="to-review"
            )
            _git(repo, "add", ".aw/records")
            _git(repo, "commit", "-m", "add child plan chd003")

            item, run_dir, stdout, stderr = self._run_single_review_item(
                repo,
                child_path,
                id6="chd003",
                setid="chds03",
                item_kind="child",
                include_kind_key=True,
            )
            self.assertNotIn("Failed to auto-approve", stderr)
            self.assertNotIn("Failed to auto-approve", stdout)
            self.assertEqual(item["action"], "execute")
            self.assertEqual(item["status"], "queued")
            self.assertTrue(item.get("auto_approved"))
            assert_field(child_path, "status", "auto-approved")
            events = _read_events(run_dir)
            self.assertTrue(
                any(
                    ev.get("event") == "ipd-auto-approved" and ev.get("id6") == "chd003"
                    for ev in events
                )
            )
            self.assertIn("progressing to execution", stdout)
            self.assertNotIn("progressing to orchestrator retirement", stdout)

    @pytest.mark.core
    def test_execute_item_core_standard_routes_to_execute(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_routing_repo(Path(td))
            std_path = _write_standard_ipd(
                repo, "std003", set_name="stds03", slug="std", status="to-review"
            )

            item, run_dir, stdout, stderr = self._run_single_review_item(
                repo,
                std_path,
                id6="std003",
                setid="stds03",
                item_kind=None,
                include_kind_key=False,
            )
            self.assertNotIn("kind", item)
            self.assertNotIn("Failed to auto-approve", stderr)
            self.assertNotIn("Failed to auto-approve", stdout)
            self.assertEqual(item["action"], "execute")
            self.assertEqual(item["status"], "queued")
            self.assertTrue(item.get("auto_approved"))
            assert_field(std_path, "status", "auto-approved")
            events = _read_events(run_dir)
            self.assertTrue(
                any(
                    ev.get("event") == "ipd-auto-approved" and ev.get("id6") == "std003"
                    for ev in events
                )
            )
            self.assertIn("progressing to execution", stdout)
            self.assertNotIn("progressing to orchestrator retirement", stdout)

    @pytest.mark.core
    def test_execute_item_core_orchestrator_action_review_holds_at_auto_approved(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_routing_repo(Path(td))
            orch_path, _ = _write_ready_orchestrator_set(
                repo, orch_id6="orc004", child_id6="chd004", set_name="orcs04"
            )
            item, run_dir, stdout, stderr = self._run_single_review_item(
                repo,
                orch_path,
                id6="orc004",
                setid="orcs04",
                item_kind="orchestrator",
                include_kind_key=True,
                run_action="review",
            )

            self.assertNotIn("Failed to auto-approve", stderr)
            self.assertNotIn("Failed to auto-approve", stdout)
            self.assertEqual(item["action"], "review")
            self.assertEqual(item["status"], "reviewed")
            self.assertTrue(item.get("auto_approved"))
            assert_field(orch_path, "status", "auto-approved")
            events = _read_events(run_dir)
            self.assertTrue(
                any(
                    ev.get("event") == "ipd-auto-approved" and ev.get("id6") == "orc004"
                    for ev in events
                )
            )
            self.assertIn("holding at auto-approved (--action review)", stdout)
            self.assertNotIn("progressing to execution", stdout)
            self.assertNotIn("progressing to orchestrator retirement", stdout)

    def _drive_full_auto_orchestrator_retirement(
        self,
        *,
        host_name: str,
        module: object,
        spawn_attr: str,
        orch_id6: str,
        child_id6: str,
        set_name: str,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_routing_repo(Path(td))
            orch_path, _ = _write_ready_orchestrator_set(
                repo,
                orch_id6=orch_id6,
                child_id6=child_id6,
                set_name=set_name,
                orch_status="to-review",
                child_status="executed",
                child_bucket="executed",
            )
            run_id = f"run-e2e-{host_name}-{orch_id6}"
            run_dir = repo / ".aw" / "records" / "runs" / run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            queue_item: dict[str, object] = {
                "position": 1,
                "id6": orch_id6,
                "setid": set_name,
                "configured_file": str(orch_path.relative_to(repo)),
                "artifact_type": "ipd",
                "kind": "orchestrator",
                "action": "review",
                "status": "queued",
                "review_handler": "plan-review",
                "dependencies": [],
                "attempts": [],
            }
            state: dict[str, object] = {
                "schema_version": 1,
                "run_id": run_id,
                "repo": str(repo),
                "created_at": "2026-11-21T00:00:00+00:00",
                "updated_at": "2026-11-21T00:00:00+00:00",
                "selectors": [set_name],
                "options": {
                    "full_auto": True,
                    "isolate_worktree": False,
                },
                "set_sessions": {},
                "queue": [queue_item],
            }
            (run_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")

            review_calls: list[str] = []
            non_review_calls: list[tuple[str, str]] = []

            def fake_spawn(st, rd, it, *args, **kwargs):
                act = str(it.get("action") or "")
                it_id = str(it.get("id6") or "")
                if act != "review":
                    non_review_calls.append((it_id, act))
                    raise AssertionError(
                        f"unexpected non-review spawn on {host_name} for {it_id}: action={act}"
                    )
                review_calls.append(it_id)
                _record_gate_review_approve(Path(st["repo"]), it_id, tool=host_name)
                return 0, f"ses-{host_name}-1", Path(rd) / "turn.log", [host_name]

            buf = io.StringIO()
            with (
                mock.patch.object(module, spawn_attr, fake_spawn),
                contextlib.redirect_stdout(buf),
                contextlib.redirect_stderr(buf),
            ):
                rc = module.run_queue(run_dir, retry_incomplete=False)

            output = buf.getvalue()
            self.assertEqual(rc, 0, f"{host_name} run_queue failed:\n{output}")
            self.assertEqual(non_review_calls, [])
            self.assertEqual(review_calls, [orch_id6])

            final_state = json.loads(
                (run_dir / "state.json").read_text(encoding="utf-8")
            )
            final_item = final_state["queue"][0]
            self.assertEqual(final_item["action"], "orchestrate")
            self.assertEqual(final_item["status"], "executed")
            self.assertTrue(final_item.get("auto_approved"))

            events = _read_events(run_dir)
            event_names = [
                ev.get("event") for ev in events if ev.get("id6") == orch_id6
            ]
            self.assertIn("ipd-auto-approved", event_names)
            self.assertIn("orchestrator-finalized", event_names)

            self.assertFalse(orch_path.exists())
            executed_path = (
                repo / ".aw" / "records" / "plans" / "executed" / orch_path.name
            )
            self.assertTrue(
                executed_path.is_file(),
                f"expected retired orchestrator at {executed_path}",
            )
            assert_field(executed_path, "status", "executed")
            final_meta = artifact_meta.read(
                orch_id6, project_context=artifact_meta.legacy_context(repo)
            )
            self.assertEqual(final_meta.status, "executed")

    @pytest.mark.core
    def test_oc_run_queue_full_auto_retires_reviewed_orchestrator_without_execute_turn(
        self,
    ) -> None:
        self._drive_full_auto_orchestrator_retirement(
            host_name="opencode",
            module=oc_runipd,
            spawn_attr="run_opencode",
            orch_id6="orc101",
            child_id6="chd101",
            set_name="e2eoc1",
        )

    @pytest.mark.core
    def test_agy_run_queue_full_auto_retires_reviewed_orchestrator_without_execute_turn(
        self,
    ) -> None:
        self._drive_full_auto_orchestrator_retirement(
            host_name="agy",
            module=agy_runipd,
            spawn_attr="run_agy_turn",
            orch_id6="orc102",
            child_id6="chd102",
            set_name="e2eagy",
        )


if __name__ == "__main__":
    unittest.main()
