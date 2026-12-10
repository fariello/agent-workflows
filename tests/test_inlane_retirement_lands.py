"""An execute turn that RETIRES its plan in-lane is a success that LANDS on main (no finalize).

Measured incident (run `run-20260927T174659Z-293992`, plan `30kov-nac14`): the plan's E-01 stop condition
fired, the agent correctly moved the plan to `superseded/` in its lane, the verifier said VERIFIED,
and the runner still scored it `fail-gate`, tried to FINALIZE a superseded plan into `executed/`
(refused), and stranded the retirement on the lane. These tests pin the corrected behavior on both
hosts through the real `execute_item` path.
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import artifact_meta, runner_shared, worktree_lease
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder
from tests.repo_template import copy_template_repo

_HOSTS = (("oc", oc_runipd, "run_opencode"), ("agy", agy_runipd, "run_agy_turn"))

_CONFORMING_BODY = (
    "## Goal\n\n"
    "Demo goal sentence.\n\n"
    "## Detailed Implementation Checklist (TODO)\n\n"
    "Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation.\n\n"
    "### Task group 1: demo\n\n"
    "- [x] E-01 Create the demo file.\n"
    "  - Depends on: none\n"
    "  - Expected outcome: the demo file exists.\n"
    "  - Execution state: performed\n\n"
    "## Project conventions discovered (Step 0)\n\n"
    "- demo convention.\n\n"
    "## Findings\n\n"
    "demo findings.\n\n"
    "## Proposed changes (ordered, validatable)\n\n"
    "1. src/demo.txt: create it.\n\n"
    "## Deferred / out of scope (with reason)\n\n"
    "none.\n\n"
    "## Scope check\n\n"
    "- Over-scope: none.\n"
    "- Under-scope: none.\n\n"
    "## Required tests / validation\n\n"
    "Manual check that src/demo.txt exists.\n\n"
    "## Spec / documentation sync\n\n"
    "N/A: demo only.\n\n"
    "## Open questions\n\n"
    "### OQ-01: none?\n\n"
    "- Blocking: no\n"
    "- Status: resolved\n"
    "- Owner: none\n"
    "- Resolution or deferral rationale: none.\n\n"
    "## Validation and cross-check (verify before reporting done)\n\n"
    "Validation-state rule: inspect evidence in a separate pass.\n\n"
    "- [x] V-01 validates E-01\n"
    "  - Required evidence: src/demo.txt present.\n"
    "  - Observed evidence: src/demo.txt present.\n"
    "  - Result: pass\n\n"
    "## Approval and execution gate\n\n"
    "- Size assessment: standard\n"
    "- Cohesion rationale: not required\n\n"
    "Execution contract: commit path-scoped; do not push."
)


def _write_conforming_plan(
    repo: Path,
    *,
    id6: str = "slf001",
    order: int = 1,
    status: str = "approved",
    disposition: str = "pending",
    from_backlog: str | None = None,
) -> Path:
    extra: dict[str, Any] = {}
    if from_backlog is not None:
        extra["from_backlog"] = from_backlog
    return Path(
        RecordBuilder(repo).plan(
            title="Demo self-finalize",
            when="2026-08-28",
            plan_role="child",
            scope_paths="src/",
            item_dependencies="none",
            status=status,
            disposition=disposition,
            set="demo",
            order=order,
            slug="demo",
            highest_e_allocated="01",
            priority="medium",
            work_kind="chore",
            author="test",
            id6=id6,
            approval="2026-08-28, recorded via aw ipd set: status set to approved",
            readiness="go-pending-approval",
            body=_CONFORMING_BODY,
            **extra,
        )
    )


def _init_repo_with_conforming_plan(repo: Path, id6: str = "slf001") -> Path:
    """Create a git repo (with .aw/state gitignored) holding one approved, lint-conforming plan."""
    copy_template_repo(repo)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    plan = _write_conforming_plan(repo, id6=id6)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "initial"], cwd=repo, check=True)
    return plan


def _git_out(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()


def _repo_with_pending_plan(root: Path, id6: str) -> Path:
    """A throwaway repo holding one pending log-format plan for `id6`."""
    repo = copy_template_repo(root / "repo")
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    RecordBuilder(repo).plan(
        title="demo",
        id6=id6,
        when="2026-09-06",
        set="demo",
        order=1,
        slug="demo",
        status="approved",
        disposition="pending",
    )
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "initial"], cwd=repo, check=True)
    return repo


def _verified_lane(
    repo: Path,
    root: Path,
    id6: str,
    *,
    branch_suffix: str = "",
    commit: bool = True,
) -> dict:
    lane_id = f"{id6}{branch_suffix}"
    branch = f"aw/lane/{lane_id}"
    lane_dir = root / f"lane-{lane_id}"
    base = _git_out(repo, "rev-parse", "HEAD")
    subprocess.run(
        ["git", "worktree", "add", "-q", "-b", branch, str(lane_dir), base],
        cwd=repo,
        check=True,
    )
    if commit:
        (lane_dir / "src").mkdir(parents=True, exist_ok=True)
        (lane_dir / "src" / f"{id6}.txt").write_text("lane work\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=lane_dir, check=True)
        subprocess.run(
            ["git", "commit", "-qm", f"{id6}: lane work"], cwd=lane_dir, check=True
        )
    return {
        "id6": id6,
        "lane_id": lane_id,
        "branch": branch,
        "worktree": str(lane_dir),
        "base_commit": base,
    }


def _write_run_state(repo: Path, state: dict, run_id: str = "run-fixture") -> Path:
    run_dir = runner_shared.state_root(repo) / run_id
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)
    state = dict(state)
    state.setdefault("run_id", run_id)
    (run_dir / "state.json").write_text(
        json.dumps(state, indent=2, sort_keys=True), encoding="utf-8"
    )
    return run_dir


def _stranded_item(lane: dict, status: str = "merge-needs-human") -> dict:
    return {
        "id6": lane["id6"],
        "position": 1,
        "setid": "demo",
        "status": status,
        "configured_file": f".aw/records/plans/pending/20260906-demo-01-{lane['id6']}-demo.ipd.md",
        "preserved_lane_id": lane["lane_id"],
        "preserved_branch": lane["branch"],
        "preserved_base": lane["base_commit"],
        "preserved_worktree": lane["worktree"],
        "attempts": [{"number": 1, "disposition": status}],
    }


class _SuiteResult:
    def __init__(self, passing: bool, reason: str = "suite (fake)") -> None:
        self.passing = passing
        self.reason = reason


def _passing_suite(*_a: Any, **_k: Any) -> _SuiteResult:
    return _SuiteResult(True, "suite passed (fake)")


def _insert_after_mirror(text: str, note: str) -> str:
    """Insert `note` into the markdown body after the leading YAML mirror and managed banner."""
    lines = text.splitlines(keepends=True)
    idx = 0
    if lines and lines[0].strip() == "---":
        idx = 1
        while idx < len(lines) and lines[idx].strip() != "---":
            idx += 1
        if idx < len(lines):
            idx += 1
    while idx < len(lines) and (
        not lines[idx].strip() or lines[idx].lstrip().startswith("<!-- aw-managed:")
    ):
        idx += 1
    return "".join(lines[:idx]) + note + "".join(lines[idx:])


def _state_and_item(repo: Path, plan: Path) -> tuple[dict, dict]:
    item = {
        "position": 1,
        "id6": "ret001",
        "setid": "demo",
        "status": "queued",
        "configured_file": str(plan.relative_to(repo)),
        "action": "execute",
    }
    state = {
        "run_id": "run-test",
        "created_at": "2026-08-28T00:00:00+00:00",
        "updated_at": "2026-08-28T00:00:00+00:00",
        "selectors": ["demo"],
        "repo": str(repo),
        "queue": [item],
        "set_sessions": {},
        "session_id": None,
        "options": {
            "opencode": "/bin/true",
            "agy": "/bin/true",
            "model": "opus",
            "self_finalize": True,
            "isolate_worktree": True,
            "no_audit": False,
        },
    }
    return state, item


def _fake_agent_retires_in_lane(
    run_dir: Path, *, verdict: str = "VERIFIED", tooled: bool = True
):
    """Execute turn: `git mv` the plan to superseded/ (status bumped) and commit in the LANE, then
    self-report `blocked` exactly as the real agent did. Verify turn: record `verdict`.

    `tooled=True` appends a matching `## Workflow history` line for superseded (aw ipd set superseded),
    while `tooled=False` simulates a hand-edited retirement without history line (IPD 18fuk-faj77).
    """

    def fake_run(state, rd, item, *_args, **kwargs):
        # oc: run_opencode(state, rd, item, plan_path, prompt_path, attempt_no, fresh_session=...)
        # agy: run_agy_turn(state, rd, item, prompt_path, attempt_no, ..., log_suffix="verify")
        if kwargs.get("fresh_session") or kwargs.get("log_suffix") == "verify":
            (
                run_dir
                / "outcomes"
                / f"{item['position']:02d}-{item['id6']}-verification.json"
            ).write_text(
                json.dumps({"verdict": verdict, "tests_run": ["python3 -m pytest"]}),
                encoding="utf-8",
            )
            return 0, "vses", str(run_dir / "vlog"), ["x"]
        wt = Path(kwargs["work_dir"])
        pending = next((wt / ".aw" / "records" / "plans" / "pending").glob("*ret001*"))
        sup = wt / ".aw" / "records" / "plans" / "superseded"
        sup.mkdir(parents=True, exist_ok=True)
        dest = sup / pending.name
        if tooled:
            artifact_meta.append(
                "ret001",
                [
                    {
                        "op": "transition",
                        "from": "approved",
                        "to": "superseded",
                        "path": f"plans/superseded/{pending.name}",
                        "message": "premise spent",
                    },
                    {"op": "unset", "fields": ["approval"]},
                ],
                dry_run=False,
                project_context=artifact_meta.legacy_context(wt),
                actor={"tool": "aw set"},
            )
            text = dest.read_text(encoding="utf-8")
            dest.write_text(
                _insert_after_mirror(text, "RETIRED 2026-09-27: premise spent.\n\n"),
                encoding="utf-8",
            )
        else:
            # Hand-edited retirement: flip only the in-file YAML mirror without appending to the log.
            text = pending.read_text(encoding="utf-8")
            text = text.replace("status: approved", "status: superseded", 1)
            pending.write_text(
                _insert_after_mirror(text, "RETIRED 2026-09-27: premise spent.\n\n"),
                encoding="utf-8",
            )
            subprocess.run(["git", "mv", str(pending), str(dest)], cwd=wt, check=True)
        subprocess.run(["git", "add", "-A"], cwd=wt, check=True)
        subprocess.run(["git", "commit", "-qm", "retire ret001"], cwd=wt, check=True)
        (
            run_dir / "outcomes" / f"{item['position']:02d}-{item['id6']}.json"
        ).write_text(
            json.dumps(
                {
                    "disposition": "blocked",
                    "pushed": False,
                    "defect_report": {"state": "none-found", "findings": []},
                }
            ),
            encoding="utf-8",
        )
        return 0, "ses1", str(run_dir / "log"), ["x"]

    return fake_run


class InLaneRetirementLandsTests(unittest.TestCase):
    def setUp(self) -> None:
        support.declare_execution_role(self)

    def _run(self, mod, spawn_name, *, verdict="VERIFIED"):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        repo = Path(temp.name) / "repo"
        plan = _init_repo_with_conforming_plan(repo, "ret001")
        run_dir = repo / ".aw" / "records" / "runs" / "run-test"
        (run_dir / "outcomes").mkdir(parents=True)
        (run_dir / "prompts").mkdir(parents=True)
        state, item = _state_and_item(repo, plan)
        finalize_calls: list = []
        real_finalize = mod.driver_finalize

        def spy_finalize(*a, **k):
            finalize_calls.append(a)
            return real_finalize(*a, **k)

        with (
            mock.patch.object(
                mod, spawn_name, _fake_agent_retires_in_lane(run_dir, verdict=verdict)
            ),
            mock.patch.object(mod, "driver_finalize", spy_finalize),
        ):
            mod.execute_item(run_dir, state, item, recovery=False)
        return repo, plan, item, finalize_calls

    def test_verified_retirement_lands_on_main_without_finalize(self):
        for label, mod, spawn in _HOSTS:
            with self.subTest(host=label):
                repo, plan, item, finalize_calls = self._run(mod, spawn)
                self.assertEqual(item["status"], runner_shared.RETIRED_STATUS)
                self.assertEqual(
                    finalize_calls, [], "a retired plan must never be finalized"
                )
                sup = repo / ".aw" / "records" / "plans" / "superseded" / plan.name
                self.assertTrue(sup.is_file(), "the retirement must land on main")
                self.assertFalse(plan.is_file())
                self.assertFalse(
                    (repo / ".aw" / "records" / "plans" / "executed").exists()
                )
                self.assertTrue(runner_shared.item_reached_success(item))
                self.assertNotIn(item["status"], runner_shared.EXECUTION_SUCCESS_STATES)

    def test_unverified_retirement_does_not_land(self):
        for label, mod, spawn in _HOSTS:
            with self.subTest(host=label):
                repo, plan, item, finalize_calls = self._run(
                    mod, spawn, verdict="CORRECTION_REQUIRED"
                )
                self.assertNotEqual(item["status"], runner_shared.RETIRED_STATUS)
                self.assertFalse(runner_shared.item_reached_success(item))
                self.assertTrue(
                    plan.is_file(), "an unverified retirement must not reach main"
                )

    def test_retired_never_satisfies_an_executed_edge(self):
        self.assertNotIn("retired", runner_shared.EXECUTION_SUCCESS_STATES)
        self.assertEqual(
            runner_shared.outcome_precedence_disposition(
                "superseded", {"disposition": "blocked"}
            ),
            runner_shared.RETIRED_STATUS,
        )
        self.assertEqual(
            runner_shared.outcome_precedence_disposition("not-executed", None),
            runner_shared.RETIRED_STATUS,
        )

    def test_hand_retirement_receives_fix_it_turn(self):
        for label, mod, spawn in _HOSTS:
            with self.subTest(host=label):
                temp = tempfile.TemporaryDirectory()
                self.addCleanup(temp.cleanup)
                repo = Path(temp.name) / "repo"
                plan = _init_repo_with_conforming_plan(repo, "ret001")
                run_dir = repo / ".aw" / "records" / "runs" / "run-test"
                (run_dir / "outcomes").mkdir(parents=True)
                (run_dir / "prompts").mkdir(parents=True)
                state, item = _state_and_item(repo, plan)

                with mock.patch.object(
                    mod, spawn, _fake_agent_retires_in_lane(run_dir, tooled=False)
                ):
                    mod.execute_item(run_dir, state, item, recovery=False)

                self.assertEqual(item["status"], "queued")
                self.assertTrue(item.get("recovery_next"))
                self.assertEqual(
                    item.get("refusal", {}).get("code"),
                    runner_shared.UNTOOLED_STATUS_REFUSAL_CODE,
                )
                self.assertIn(
                    "in-file mirror", str(item.get("untooled_status_refusal") or "")
                )


class RetiredLaneReintegrationTests(unittest.TestCase):
    """`aw <host> run integrate <id6>` lands a lane whose turn RETIRED its plan (measured: `30kov-nac14`
    was refused as 'not finalized'), and still refuses a lane whose plan is merely pending."""

    def _retired_lane(self, bucket: str):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        repo = _repo_with_pending_plan(root, "rr0001")
        lane = _verified_lane(repo, root, "rr0001")
        lane_dir = Path(lane["worktree"])
        name = "20260906-demo-01-rr0001-demo.ipd.md"
        artifact_meta.append(
            "rr0001",
            [
                {
                    "op": "transition",
                    "from": "approved",
                    "to": bucket,
                    "path": f"plans/{bucket}/{name}",
                    "message": "retire rr0001",
                }
            ],
            project_context=artifact_meta.legacy_context(lane_dir),
            actor={"tool": "aw set"},
        )
        subprocess.run(["git", "add", "-A"], cwd=lane_dir, check=True)
        subprocess.run(
            ["git", "commit", "-qm", "retire rr0001"], cwd=lane_dir, check=True
        )
        _write_run_state(
            repo, {"repo": str(repo), "queue": [_stranded_item(lane, "fail-gate")]}
        )
        return repo, name

    def _integrate(self, repo, handle, id6, validation_runner):
        return oc_runipd.integrate_lane_branch(repo, handle, id6, validation_runner)

    def test_retired_lane_reintegrates_and_is_marked_retired(self):
        for bucket in ("superseded", "not-executed"):
            with self.subTest(bucket=bucket):
                repo, name = self._retired_lane(bucket)
                outcome = runner_shared.reintegrate_lane(
                    repo,
                    "rr0001",
                    integrate=self._integrate,
                    suite_check=_passing_suite,
                )
                self.assertTrue(outcome.integrated, outcome.reason)
                self.assertTrue(outcome.retired)
                self.assertTrue(
                    (repo / ".aw" / "records" / "plans" / bucket / name).is_file(),
                    "the retirement must land on main",
                )
                self.assertFalse(
                    (repo / ".aw" / "records" / "plans" / "executed" / name).exists()
                )

    def test_finish_records_retired_not_executed(self):
        item = {
            "id6": "rr0001",
            "status": "fail-gate",
            "attempts": [{"disposition": "fail-gate"}],
        }
        state = {"queue": [item]}
        outcome = runner_shared.ReintegrationOutcome(
            integrated=True,
            code=runner_shared.REINTEGRATE_OK,
            reason="ff",
            retired=True,
        )
        events: list = []
        with tempfile.TemporaryDirectory() as d:
            runner_shared.finish_reintegrated_item(
                repo=Path(d),
                run_dir=Path(d),
                state=state,
                item=item,
                outcome=outcome,
                save_state=lambda *a, **k: None,
                append_jsonl=lambda _p, e: events.append(e),
            )
        self.assertEqual(item["status"], runner_shared.RETIRED_STATUS)
        self.assertEqual(
            item["attempts"][-1]["disposition"], runner_shared.RETIRED_STATUS
        )
        self.assertEqual(events[0]["event"], "ipd-retired-integrated")


class InLaneRetirementBacklogCloseTests(unittest.TestCase):
    """reattclose-02 (`19vun-mab33`) E-02: retired-lane backlog close lands safely in a coordinator worktree and is guarded."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def _setup_repo_and_carriers(
        self, repo: Path, *, bstatus: str = "graduated"
    ) -> tuple[Path, Path, Path]:
        repo.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@example.invalid"],
            cwd=repo,
            check=True,
        )
        subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
        (repo / ".gitignore").write_text(
            ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
        )

        bitem = Path(
            RecordBuilder(repo).backlog(
                id6="bg0001",
                status=bstatus,
                disposition=bstatus,
                when="2026-09-28",
                set="1200",
                order=1,
                slug="test",
                priority="medium",
                work_kind="chore",
            )
        )

        plan1 = _write_conforming_plan(
            repo,
            id6="ret001",
            order=1,
            status="approved",
            disposition="pending",
            from_backlog="bg0001",
        )

        plan2 = _write_conforming_plan(
            repo,
            id6="ret002",
            order=2,
            status="executed",
            disposition="executed",
            from_backlog="bg0001",
        )

        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-qm", "initial"], cwd=repo, check=True)

        return plan1, plan2, bitem

    def _agent(self, run_dir: Path, *, detach: bool = True):
        base = _fake_agent_retires_in_lane(run_dir)

        def run(state, rd, item, *args, **kwargs):
            if (
                not kwargs.get("fresh_session")
                and kwargs.get("log_suffix") != "verify"
                and detach
            ):
                wt = Path(kwargs["work_dir"])
                artifact_meta.append(
                    "ret001",
                    [{"op": "unset", "fields": ["from_backlog"]}],
                    dry_run=False,
                    project_context=artifact_meta.legacy_context(wt),
                    actor={"tool": "aw set"},
                )
            return base(state, rd, item, *args, **kwargs)

        return run

    def test_case_1_success_arm(self):
        for label, mod, spawn in _HOSTS:
            with self.subTest(host=label):
                with tempfile.TemporaryDirectory() as d:
                    repo = Path(d) / "repo"
                    p1, p2, bitem = self._setup_repo_and_carriers(repo)
                    run_dir = repo / ".aw" / "records" / "runs" / "run-test"
                    (run_dir / "outcomes").mkdir(parents=True)
                    (run_dir / "prompts").mkdir(parents=True)
                    state, item = _state_and_item(repo, p1)
                    item["from_backlog"] = "bg0001"
                    state["queue"].append(
                        {
                            "position": 2,
                            "id6": "ret002",
                            "setid": "demo",
                            "status": "executed",
                            "earned_paths": [str(p2.relative_to(repo))],
                        }
                    )
                    with mock.patch.object(
                        mod, spawn, self._agent(run_dir, detach=True)
                    ):
                        mod.execute_item(run_dir, state, item, recovery=False)

                    self.assertEqual(item["status"], runner_shared.RETIRED_STATUS)
                    close_rec = item.get("backlog_close") or {}
                    self.assertTrue(
                        close_rec.get("closed"),
                        f"expected closed: True, got {close_rec}",
                    )
                    self.assertEqual(close_rec.get("wrote_in"), "coordinator_worktree")
                    porcelain = subprocess.run(
                        [
                            "git",
                            "status",
                            "--porcelain",
                            "-uall",
                            "--",
                            ".aw/records/backlog",
                        ],
                        cwd=repo,
                        capture_output=True,
                        text=True,
                    ).stdout.strip()
                    self.assertEqual(
                        porcelain, "", "working tree under backlog must be clean"
                    )
                    self.assertTrue(
                        (
                            repo / ".aw" / "records" / "backlog" / "done" / bitem.name
                        ).is_file()
                    )
                    self.assertFalse(
                        (
                            repo
                            / ".aw"
                            / "records"
                            / "backlog"
                            / "graduated"
                            / bitem.name
                        ).exists()
                    )

    def test_case_2_failure_arm(self):
        for label, mod, spawn in _HOSTS:
            with self.subTest(host=label):
                with tempfile.TemporaryDirectory() as d:
                    repo = Path(d) / "repo"
                    p1, p2, bitem = self._setup_repo_and_carriers(repo)
                    hooks_dir = repo / ".git" / "hooks"
                    hooks_dir.mkdir(parents=True, exist_ok=True)
                    hook = hooks_dir / "pre-commit"
                    hook.write_text(
                        "#!/bin/sh\nif git diff --cached --name-only | grep -q 'backlog'; then exit 1; fi\nexit 0\n",
                        encoding="utf-8",
                    )
                    os.chmod(hook, 0o755)

                    run_dir = repo / ".aw" / "records" / "runs" / "run-test"
                    (run_dir / "outcomes").mkdir(parents=True)
                    (run_dir / "prompts").mkdir(parents=True)
                    state, item = _state_and_item(repo, p1)
                    item["from_backlog"] = "bg0001"
                    state["queue"].append(
                        {
                            "position": 2,
                            "id6": "ret002",
                            "setid": "demo",
                            "status": "executed",
                            "earned_paths": [str(p2.relative_to(repo))],
                        }
                    )
                    with mock.patch.object(
                        mod, spawn, self._agent(run_dir, detach=True)
                    ):
                        mod.execute_item(run_dir, state, item, recovery=False)

                    self.assertEqual(item["status"], runner_shared.RETIRED_STATUS)
                    close_rec = item.get("backlog_close") or {}
                    self.assertFalse(close_rec.get("closed"))
                    porcelain = subprocess.run(
                        [
                            "git",
                            "status",
                            "--porcelain",
                            "-uall",
                            "--",
                            ".aw/records/backlog",
                        ],
                        cwd=repo,
                        capture_output=True,
                        text=True,
                    ).stdout.strip()
                    self.assertEqual(
                        porcelain,
                        "",
                        "main's backlog working tree must be left clean on failure",
                    )
                    self.assertEqual(close_rec.get("wrote_in"), "coordinator_worktree")

    def test_case_3_missing_guard(self):
        for label, mod, spawn in _HOSTS:
            with self.subTest(host=label):
                with tempfile.TemporaryDirectory() as d:
                    repo = Path(d) / "repo"
                    p1, p2, bitem = self._setup_repo_and_carriers(repo, bstatus="done")
                    run_dir = repo / ".aw" / "records" / "runs" / "run-test"
                    (run_dir / "outcomes").mkdir(parents=True)
                    (run_dir / "prompts").mkdir(parents=True)
                    state, item = _state_and_item(repo, p1)
                    item["from_backlog"] = "bg0001"
                    initial_close = {
                        "closed": True,
                        "commit": "abc123def456",
                        "wrote_in": "coordinator_worktree",
                        "landing": {"status": "reconciled", "detail": "ff"},
                    }
                    item["backlog_close"] = copy.deepcopy(initial_close)

                    close_calls: list = []
                    real_close = mod.process_backlog_close

                    def spy_close(*a, **k):
                        close_calls.append((a, k))
                        return real_close(*a, **k)

                    perf_calls: list = []
                    real_perf = runner_shared.perform_coordinator_backlog_close

                    def spy_perf(*a, **k):
                        perf_calls.append((a, k))
                        return real_perf(*a, **k)

                    with (
                        mock.patch.object(
                            mod, spawn, self._agent(run_dir, detach=True)
                        ),
                        mock.patch.object(mod, "process_backlog_close", spy_close),
                        mock.patch.object(
                            runner_shared, "perform_coordinator_backlog_close", spy_perf
                        ),
                    ):
                        mod.execute_item(run_dir, state, item, recovery=False)

                    self.assertEqual(
                        close_calls,
                        [],
                        "close performer must not be called when already closed",
                    )
                    self.assertEqual(
                        perf_calls,
                        [],
                        "coordinator performer must not be called when already closed",
                    )
                    self.assertEqual(
                        item["backlog_close"],
                        initial_close,
                        "backlog_close record must survive byte-for-byte",
                    )

    def test_case_4_refusing_shape_unchanged(self):
        for label, mod, spawn in _HOSTS:
            with self.subTest(host=label):
                with tempfile.TemporaryDirectory() as d:
                    repo = Path(d) / "repo"
                    p1, p2, bitem = self._setup_repo_and_carriers(repo)
                    run_dir = repo / ".aw" / "records" / "runs" / "run-test"
                    (run_dir / "outcomes").mkdir(parents=True)
                    (run_dir / "prompts").mkdir(parents=True)
                    state, item = _state_and_item(repo, p1)
                    item["from_backlog"] = "bg0001"
                    state["queue"].append(
                        {
                            "position": 2,
                            "id6": "ret002",
                            "setid": "demo",
                            "status": "executed",
                            "earned_paths": [str(p2.relative_to(repo))],
                        }
                    )
                    with mock.patch.object(
                        mod, spawn, self._agent(run_dir, detach=False)
                    ):
                        mod.execute_item(run_dir, state, item, recovery=False)

                    self.assertEqual(item["status"], runner_shared.RETIRED_STATUS)
                    close_rec = item.get("backlog_close") or {}
                    self.assertFalse(close_rec.get("closed"))
                    self.assertIn(
                        "IPD carrier(s) not executed", close_rec.get("reason", "")
                    )
                    porcelain = subprocess.run(
                        [
                            "git",
                            "status",
                            "--porcelain",
                            "-uall",
                            "--",
                            ".aw/records/backlog",
                        ],
                        cwd=repo,
                        capture_output=True,
                        text=True,
                    ).stdout.strip()
                    self.assertEqual(
                        porcelain, "", "main backlog working tree must be clean"
                    )
                    self.assertTrue(
                        (
                            repo
                            / ".aw"
                            / "records"
                            / "backlog"
                            / "graduated"
                            / bitem.name
                        ).is_file()
                    )


class IntegrateRetiredLaneBoundEnvTests(unittest.TestCase):
    """Regression tests for pinned_child_env binding in runner_shared.integrate_retired_lane (backlog 97gag-fem33)."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def _retire_plan_in_lane(self, wt_path: Path, plan_name: str) -> None:
        sup_dir = wt_path / ".aw" / "records" / "plans" / "superseded"
        sup_dir.mkdir(parents=True, exist_ok=True)
        artifact_meta.append(
            "ret001",
            [
                {
                    "op": "transition",
                    "from": "approved",
                    "to": "superseded",
                    "path": f"plans/superseded/{plan_name}",
                    "message": "retire ret001 in isolated lane",
                },
                {"op": "unset", "fields": ["approval"]},
            ],
            dry_run=False,
            project_context=artifact_meta.legacy_context(wt_path),
            actor={"tool": "aw set"},
        )
        dest = sup_dir / plan_name
        dest.write_text(
            _insert_after_mirror(
                dest.read_text(encoding="utf-8"),
                "RETIRED 2026-12-10: retired in lane for bound env_builder regression test.\n\n",
            ),
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "-A"], cwd=wt_path, check=True)
        subprocess.run(
            ["git", "commit", "-qm", "retire ret001"], cwd=wt_path, check=True
        )

    def test_direct_integrate_lane_branch_fallback_uses_bound_pinned_child_env(
        self,
    ) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        repo = Path(temp.name) / "repo"
        plan = _init_repo_with_conforming_plan(repo, id6="ret001")
        wt_handle = worktree_lease.allocate_worktree(repo, "ret001")
        self._retire_plan_in_lane(wt_handle.path, plan.name)

        pre_merge_head = _git_out(repo, "rev-parse", "HEAD")
        run_dir = repo / ".aw" / "records" / "runs" / "run-test"
        run_dir.mkdir(parents=True, exist_ok=True)
        state, item = _state_and_item(repo, plan)
        attempt: dict[str, Any] = {}

        real_run_checked = runner_shared.run_checked
        observed: list[
            tuple[list[str], dict[str, Any], str | None, BaseException | None]
        ] = []

        def spy_run_checked(argv: Any, *args: Any, **kwargs: Any) -> str:
            try:
                out = real_run_checked(argv, *args, **kwargs)
            except BaseException as exc:
                observed.append((list(argv), dict(kwargs), None, exc))
                raise
            observed.append((list(argv), dict(kwargs), out, None))
            return out

        with mock.patch.object(
            runner_shared, "run_checked", side_effect=spy_run_checked
        ):
            disposition = runner_shared.integrate_retired_lane(
                repo=repo,
                run_dir=run_dir,
                state=state,
                item=item,
                attempt=attempt,
                wt_handle=wt_handle,
                work_dir=wt_handle.path,
                host_labels=runner_shared.OC_HOST_LABELS,
                save_state=runner_shared.save_state,
                append_jsonl=runner_shared.append_jsonl,
                integrate_lane_branch=runner_shared.integrate_lane_branch,
                make_validation_runner=runner_shared.make_integration_validation_runner,
                run_suite_check=_passing_suite,
                process_backlog_close=lambda *a, **k: None,
                git_head=lambda p: _git_out(p, "rev-parse", "HEAD"),
                git_status=lambda p: _git_out(p, "status", "--porcelain"),
            )

        self.assertEqual(disposition, runner_shared.RETIRED_STATUS)
        self.assertEqual(item["status"], runner_shared.RETIRED_STATUS)
        self.assertEqual(attempt["disposition"], runner_shared.RETIRED_STATUS)

        serialization = item.get("integration_serialization") or {}
        self.assertIs(serialization.get("acquired"), True)
        main_tip = str(serialization.get("main_tip_in_lock") or "")
        self.assertEqual(main_tip, pre_merge_head)
        self.assertEqual(len(main_tip), 40)
        self.assertTrue(all(ch in "0123456789abcdef" for ch in main_tip))

        type_errors = [rec for rec in observed if isinstance(rec[3], TypeError)]
        self.assertEqual(type_errors, [])

        rev_parse_head_calls = [
            rec
            for rec in observed
            if rec[0] == ["git", "rev-parse", "HEAD"]
            and rec[1].get("env_builder") is runner_shared.pinned_child_env
            and rec[3] is None
            and (rec[2] or "").strip() == pre_merge_head
        ]
        self.assertTrue(
            rev_parse_head_calls,
            f"expected bound rev-parse HEAD call returning {pre_merge_head}, got {observed}",
        )

        branch_rev_parse_calls = [
            rec
            for rec in observed
            if rec[0] == ["git", "rev-parse", wt_handle.branch]
            and rec[1].get("env_builder") is runner_shared.pinned_child_env
            and rec[3] is None
        ]
        self.assertTrue(
            branch_rev_parse_calls,
            f"expected bound build_lane_outcome git rev-parse {wt_handle.branch} call, got {observed}",
        )

        diff_range = f"{wt_handle.base_commit}..{wt_handle.branch}"
        diff_name_only_calls = [
            rec
            for rec in observed
            if rec[0] == ["git", "diff", "--name-only", diff_range]
            and rec[1].get("env_builder") is runner_shared.pinned_child_env
            and rec[3] is None
        ]
        diff_full_calls = [
            rec
            for rec in observed
            if rec[0] == ["git", "diff", diff_range]
            and rec[1].get("env_builder") is runner_shared.pinned_child_env
            and rec[3] is None
        ]
        self.assertTrue(
            diff_name_only_calls,
            f"expected bound build_lane_outcome git diff --name-only call, got {observed}",
        )
        self.assertTrue(
            diff_full_calls,
            f"expected bound build_lane_outcome git diff call, got {observed}",
        )

        sup_path = repo / ".aw" / "records" / "plans" / "superseded" / plan.name
        pending_path = repo / ".aw" / "records" / "plans" / "pending" / plan.name
        executed_path = repo / ".aw" / "records" / "plans" / "executed" / plan.name
        self.assertTrue(sup_path.is_file(), "retired plan must land in superseded/")
        self.assertFalse(
            pending_path.exists(), "retired plan must not remain in pending/"
        )
        self.assertFalse(
            executed_path.exists(), "retired plan must not appear in executed/"
        )
        self.assertFalse(
            wt_handle.path.exists(), "lane worktree directory must be torn down"
        )

    def test_four_arg_host_wrapper_resolves_main_tip_via_bound_pinned_child_env(
        self,
    ) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        repo = Path(temp.name) / "repo"
        plan = _init_repo_with_conforming_plan(repo, id6="ret001")
        wt_handle = worktree_lease.allocate_worktree(repo, "ret001")

        pre_merge_head = _git_out(repo, "rev-parse", "HEAD")
        run_dir = repo / ".aw" / "records" / "runs" / "run-test"
        run_dir.mkdir(parents=True, exist_ok=True)
        state, item = _state_and_item(repo, plan)
        attempt: dict[str, Any] = {}

        wrapper_calls: list[tuple[Path, Any, str, Any]] = []

        def host_wrapper_integrate(
            target_repo: Path, handle: Any, id6: str, val_runner: Any
        ) -> tuple[bool, str, str]:
            wrapper_calls.append((target_repo, handle, id6, val_runner))
            return (True, "ff", "integrated")

        real_run_checked = runner_shared.run_checked
        observed: list[
            tuple[list[str], dict[str, Any], str | None, BaseException | None]
        ] = []

        def spy_run_checked(argv: Any, *args: Any, **kwargs: Any) -> str:
            try:
                out = real_run_checked(argv, *args, **kwargs)
            except BaseException as exc:
                observed.append((list(argv), dict(kwargs), None, exc))
                raise
            observed.append((list(argv), dict(kwargs), out, None))
            return out

        with mock.patch.object(
            runner_shared, "run_checked", side_effect=spy_run_checked
        ):
            disposition = runner_shared.integrate_retired_lane(
                repo=repo,
                run_dir=run_dir,
                state=state,
                item=item,
                attempt=attempt,
                wt_handle=wt_handle,
                work_dir=wt_handle.path,
                host_labels=runner_shared.OC_HOST_LABELS,
                save_state=runner_shared.save_state,
                append_jsonl=runner_shared.append_jsonl,
                integrate_lane_branch=host_wrapper_integrate,
                make_validation_runner=runner_shared.make_integration_validation_runner,
                run_suite_check=_passing_suite,
                process_backlog_close=lambda *a, **k: None,
                git_head=lambda p: _git_out(p, "rev-parse", "HEAD"),
                git_status=lambda p: _git_out(p, "status", "--porcelain"),
            )

        self.assertEqual(disposition, runner_shared.RETIRED_STATUS)
        self.assertEqual(len(wrapper_calls), 1)
        serialization = item.get("integration_serialization") or {}
        self.assertIs(serialization.get("acquired"), True)
        self.assertEqual(serialization.get("main_tip_in_lock"), pre_merge_head)

        type_errors = [rec for rec in observed if isinstance(rec[3], TypeError)]
        self.assertEqual(type_errors, [])

        rev_parse_head_calls = [
            rec
            for rec in observed
            if rec[0] == ["git", "rev-parse", "HEAD"]
            and rec[1].get("env_builder") is runner_shared.pinned_child_env
            and rec[3] is None
            and (rec[2] or "").strip() == pre_merge_head
        ]
        self.assertTrue(
            rev_parse_head_calls,
            f"expected bound rev-parse HEAD call returning {pre_merge_head}, got {observed}",
        )


if __name__ == "__main__":
    unittest.main()
