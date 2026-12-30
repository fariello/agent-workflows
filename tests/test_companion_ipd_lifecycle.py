"""Behavioral end-to-end tests for IPD lifecycle verbs on companion-records repos.

Covers:
  1. `aw ipd begin` from a public target repo for a plan living in its companion repo
     (and still refusing an unrelated external plan outside both target and companion).
  2. Direct `aw ipd finalize --apply` from a public target repo: audits target code diff,
     lands the lifecycle move + commit in the companion repo, leaves target git free of
     `.aw/records/**`, consumes the target receipt, and reports already-finalized on retry.
  3. Isolated companion execute lane end-to-end: `driver_begin(isolated=True)` -> stage
     plan into lane -> agent edits target code + staged lane plan -> `driver_finalize`
     moves staged plan on disk inside `.aw/records/` with zero target-branch record commits
     -> `integrate_lane_branch` merges code into target `main` and atomically commits the
     executed plan into the companion repo.
  4. `ipd_lifecycle.retire_orchestrator` on a companion-records repo: retires an Order-0
     orchestrator cleanly into the companion repo without touching target git history.
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any


from agent_workflows import ipd_lifecycle, lane_containment, runner_shared
from agent_workflows.runners import oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder, assert_field
from tests.test_companion_runner_integration import (
    _add_lane_worktree,
    _git_head,
    _passing_validation_runner,
    _patched_env,
    _provision_companion_repos,
)


def _conforming_plan_text(
    *,
    id6: str,
    setid: str = "cmpset",
    status: str = "approved",
    performed: bool = False,
    evidence_line: str = "",
) -> str:
    text = support.ready_plan_text(
        plan_id=id6,
        scope_paths="app.py",
        status=status,
    )
    text = text.replace("- Set: demo\n", f"- Set: {setid} (Companion test set)\n", 1)
    if performed:
        ev = evidence_line or "done, verified."
        text = text.replace("- [ ] E-01 ", "- [x] E-01 ", 1).replace(
            "  - Execution state: pending", "  - Execution state: performed", 1
        )
        text = (
            text.replace("- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1)
            .replace("  - Observed evidence:\n", f"  - Observed evidence: {ev}\n", 1)
            .replace("  - Result: pending", "  - Result: pass", 1)
        )
    return text


def _orchestrator_plan_text(*, id6: str, child_id6: str, setid: str = "cmporch") -> str:
    text = str(
        RecordBuilder().plan(
            plan_role="orchestrator",
            title=f"Companion orchestrator {id6}",
            author="tester",
            when="2026-11-24",
            set=setid,
            order=0,
            id6=id6,
            status="approved",
            scope_paths="grandfathered",
            item_dependencies="none",
            priority="medium",
            work_kind="chore",
            approval="2026-11-24, human: approved",
            readiness="go-pending-approval",
            text_only=True,
        )
    )
    text = text.replace("c0ch01", child_id6).replace(
        "TODO child plan filename",
        f"20261124-{setid}-01-{child_id6}-child.ipd.md",
    )
    return text


def _write_conforming_plan(
    repo: Path,
    *,
    id6: str,
    setid: str = "cmpset",
    order: int = 1,
    slug: str = "sample",
    status: str = "approved",
    disposition: str = "pending",
    performed: bool = False,
    evidence_line: str = "",
) -> Path:
    approval = "2026-11-24, human: approved" if status == "approved" else None
    readiness = (
        "go-pending-approval"
        if status in ("reviewed", "approved", "executed")
        else None
    )
    p = Path(
        RecordBuilder(repo).plan(
            title=f"Companion plan {id6}",
            author="tester",
            when="2026-11-24",
            set=setid,
            order=order,
            slug=slug,
            id6=id6,
            status=status,
            disposition=disposition,
            scope_paths="app.py",
            item_dependencies="none",
            priority="medium",
            work_kind="chore",
            approval=approval,
            readiness=readiness,
            history=[
                "- 2026-11-24 /plan-review (tester): APPROVED",
                "- 2026-11-24 draft (tester): created.",
            ],
        )
    )
    if performed:
        ev = evidence_line or "done, verified."
        text = p.read_text(encoding="utf-8")
        text = text.replace("- [ ] E-01 ", "- [x] E-01 ", 1).replace(
            "  - Execution state: pending", "  - Execution state: performed", 1
        )
        text = (
            text.replace("- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1)
            .replace("  - Observed evidence:\n", f"  - Observed evidence: {ev}\n", 1)
            .replace("  - Result: pending", "  - Result: pass", 1)
        )
        p.write_text(text, encoding="utf-8")
    return p


def _write_orchestrator_plan(
    repo: Path, *, id6: str, child_id6: str, setid: str = "cmporch", slug: str = "orch"
) -> Path:
    p = Path(
        RecordBuilder(repo).plan(
            plan_role="orchestrator",
            title=f"Companion orchestrator {id6}",
            author="tester",
            when="2026-11-24",
            set=setid,
            order=0,
            slug=slug,
            id6=id6,
            status="approved",
            scope_paths="grandfathered",
            item_dependencies="none",
            priority="medium",
            work_kind="chore",
            approval="2026-11-24, human: approved",
            readiness="go-pending-approval",
        )
    )
    text = p.read_text(encoding="utf-8")
    text = text.replace("c0ch01", child_id6).replace(
        "TODO child plan filename",
        f"20261124-{setid}-01-{child_id6}-child.ipd.md",
    )
    p.write_text(text, encoding="utf-8")
    return p


def _commit_in_repo(
    repo: Path, rel_paths: list[str], message: str, env: dict[str, str]
) -> str:
    subprocess.run(
        ["git", "-C", str(repo), "add", "--", *rel_paths],
        env=env,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", message],
        env=env,
        check=True,
        capture_output=True,
    )
    return _git_head(repo, env)


def _target_has_aw_records(repo: Path, env: dict[str, str]) -> bool:
    tree = subprocess.run(
        ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", "HEAD"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return any(p == ".aw/records" or p.startswith(".aw/records/") for p in tree)


class TestCompanionIpdLifecycle(unittest.TestCase):
    def test_begin_succeeds_for_companion_plan_and_refuses_unrelated_external_plan(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            with _patched_env(env):
                plan_path = _write_conforming_plan(
                    target, id6="cmp101", slug="sample", status="approved"
                )
                plan_name = plan_path.name
                _commit_in_repo(
                    companion,
                    [
                        f"records/plans/pending/{plan_name}",
                        "records/meta/cmp101.jsonl",
                    ],
                    "seed approved companion plan",
                    env,
                )

                # Create an unrelated external repository with its own plan.
                unrelated = td_path / "unrelated_repo"
                support.init_repo(unrelated)
                ext_plan = _write_conforming_plan(
                    unrelated,
                    id6="ext999",
                    setid="extset",
                    slug="foreign",
                    status="approved",
                )

                rc, msg = oc_runipd.driver_begin(
                    target, "cmp101", "aw agy run model=test", isolated=True
                )
                self.assertEqual(rc, 0, msg)
                rcpt = ipd_lifecycle.read_receipt(target, "cmp101")
                self.assertIsNotNone(rcpt)
                assert rcpt is not None
                self.assertEqual(rcpt["plan_id"], "cmp101")
                self.assertEqual(rcpt["base_head"], _git_head(target, env))
                self.assertFalse(_target_has_aw_records(target, env))

                # Unrelated external plan must still be refused by the containment guard.
                rc_ext, msg_ext = oc_runipd.driver_begin(
                    target, str(ext_plan), "aw agy run model=test", isolated=False
                )
                self.assertEqual(rc_ext, ipd_lifecycle.EXIT_CANNOT_RUN, msg_ext)
                self.assertIn("not inside repo root", msg_ext)
                self.assertIsNone(ipd_lifecycle.read_receipt(target, "ext999"))

    def test_direct_finalize_commits_lifecycle_to_companion_and_keeps_target_clean(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"
            with _patched_env(env):
                pending_path = _write_conforming_plan(
                    target, id6="cmp201", slug="direct", status="approved"
                )
                plan_name = pending_path.name
                comp_head_before = _commit_in_repo(
                    companion,
                    [
                        f"records/plans/pending/{plan_name}",
                        "records/meta/cmp201.jsonl",
                    ],
                    "seed cmp201",
                    env,
                )

                rc_begin, msg_begin = oc_runipd.driver_begin(
                    target, "cmp201", "test-agent", isolated=False
                )
                self.assertEqual(rc_begin, 0, msg_begin)

                # Commit target code change and update companion plan evidence (left uncommitted
                # in companion to also verify uncommitted evidence rides the coordinator worktree).
                (target / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
                target_code_head = _commit_in_repo(
                    target, ["app.py"], "work(cmp201): set VALUE = 2", env
                )
                txt = pending_path.read_text(encoding="utf-8")
                txt = (
                    txt.replace("- [ ] E-01 ", "- [x] E-01 ", 1)
                    .replace(
                        "  - Execution state: pending",
                        "  - Execution state: performed",
                        1,
                    )
                    .replace(
                        "- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1
                    )
                    .replace(
                        "  - Observed evidence:\n",
                        "  - Observed evidence: python3 verified VALUE == 2 (exit 0)\n",
                        1,
                    )
                    .replace("  - Result: pending", "  - Result: pass", 1)
                )
                pending_path.write_text(txt, encoding="utf-8")

                cmd = runner_shared.pinned_module_argv(
                    [
                        "ipd",
                        "finalize",
                        "cmp201",
                        "--actor",
                        "test-agent",
                        "--message",
                        "Completed cmp201",
                        "--apply",
                        "--dir",
                        str(target),
                    ]
                )
                proc = subprocess.run(
                    cmd,
                    cwd=str(target),
                    env=env,
                    text=True,
                    capture_output=True,
                )
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"stdout={proc.stdout}\nstderr={proc.stderr}",
                )

                executed_path = records_root / "plans" / "executed" / plan_name
                self.assertTrue(executed_path.is_file())
                self.assertFalse(pending_path.exists())
                assert_field(executed_path, "status", "executed")
                exec_text = executed_path.read_text(encoding="utf-8")
                self.assertIn("python3 verified VALUE == 2", exec_text)

                # Companion advanced with a lifecycle commit; target did not gain any records commit.
                comp_head_after = _git_head(companion, env)
                self.assertNotEqual(comp_head_after, comp_head_before)
                comp_subject = subprocess.run(
                    ["git", "-C", str(companion), "log", "-1", "--format=%s"],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.strip()
                self.assertTrue(
                    comp_subject.startswith("lifecycle(cmp201): finalize"),
                    comp_subject,
                )
                self.assertEqual(_git_head(target, env), target_code_head)
                self.assertFalse(_target_has_aw_records(target, env))
                self.assertIsNone(ipd_lifecycle.read_receipt(target, "cmp201"))

                # Already-finalized predicate finds the companion lifecycle commit.
                verdict = ipd_lifecycle.plan_already_finalized(
                    target, executed_path, "cmp201"
                )
                self.assertTrue(verdict.already)
                self.assertEqual(verdict.lifecycle_commit, comp_head_after)

    def test_isolated_companion_lane_begin_self_finalize_and_integrate_end_to_end(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                pending_src = _write_conforming_plan(
                    target, id6="cmp301", slug="isolated", status="approved"
                )
                plan_name = pending_src.name
                comp_head_before = _commit_in_repo(
                    companion,
                    [
                        f"records/plans/pending/{plan_name}",
                        "records/meta/cmp301.jsonl",
                    ],
                    "seed cmp301",
                    env,
                )

                # 1. Begin on target main under isolated baseline.
                rc_begin, msg_begin = oc_runipd.driver_begin(
                    target, "cmp301", "aw agy run model=test", isolated=True
                )
                self.assertEqual(rc_begin, 0, msg_begin)

                # 2. Allocate isolated lane worktree and stage the companion plan inside it.
                wt, handle = _add_lane_worktree(target, "cmp301", env)
                staged = lane_containment.stage_companion_lane_artifact(
                    wt, pending_src, records_root
                )
                self.assertTrue(staged.is_file())

                # 3. Simulate agent committing code in lane + writing E/V evidence to staged plan.
                (wt / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
                lane_code_head = _commit_in_repo(
                    wt, ["app.py"], "work(cmp301): update VALUE = 2", env
                )
                staged_txt = staged.read_text(encoding="utf-8")
                staged_txt = (
                    staged_txt.replace("- [ ] E-01 ", "- [x] E-01 ", 1)
                    .replace(
                        "  - Execution state: pending",
                        "  - Execution state: performed",
                        1,
                    )
                    .replace(
                        "- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1
                    )
                    .replace(
                        "  - Observed evidence:\n",
                        "  - Observed evidence: lane verification passed (VALUE == 2)\n",
                        1,
                    )
                    .replace("  - Result: pending", "  - Result: pass", 1)
                )
                staged.write_text(staged_txt, encoding="utf-8")

                # 4. Driver self-finalize inside the lane worktree.
                runner_shared.sync_receipt_into_worktree(target, wt, "cmp301")
                resolved_for_fin = ipd_lifecycle._resolve_staged_companion_lane_plan(
                    wt, pending_src
                )
                self.assertEqual(resolved_for_fin.resolve(), staged.resolve())

                fin_rc, fin_msg = oc_runipd.driver_finalize(
                    wt,
                    resolved_for_fin,
                    "cmp301",
                    "aw agy run model=test",
                    "verified in isolated companion lane",
                )
                self.assertEqual(fin_rc, 0, fin_msg)

                # Staged plan moved inside gitignored wt/.aw/records/, zero commits added to wt,
                # and companion repo untouched until integration succeeds.
                lane_exec = wt / ".aw" / "records" / "plans" / "executed" / plan_name
                self.assertTrue(lane_exec.is_file())
                self.assertFalse(staged.exists())
                self.assertIn("status: executed", lane_exec.read_text(encoding="utf-8"))
                self.assertEqual(_git_head(wt, env), lane_code_head)
                self.assertFalse(_target_has_aw_records(wt, env))
                self.assertTrue(pending_src.is_file())
                self.assertEqual(_git_head(companion, env), comp_head_before)

                # Re-running driver_finalize on the already-finalized lane is idempotent (exit 0).
                resolved_again = ipd_lifecycle._resolve_staged_companion_lane_plan(
                    wt, pending_src
                )
                self.assertEqual(resolved_again.resolve(), lane_exec.resolve())
                fin_rc_2, fin_msg_2 = oc_runipd.driver_finalize(
                    wt,
                    resolved_again,
                    "cmp301",
                    "aw agy run model=test",
                    "verified in isolated companion lane",
                )
                self.assertEqual(fin_rc_2, 0, fin_msg_2)

                # 5. Integrate lane: merges code to target main and routes executed plan to companion.
                ok, reason, kind = oc_runipd.integrate_lane_branch(
                    target, handle, "cmp301", _passing_validation_runner
                )
                self.assertTrue(ok, reason)
                self.assertEqual(kind, "integrated")

                self.assertEqual(
                    (target / "app.py").read_text(encoding="utf-8"), "VALUE = 2\n"
                )
                self.assertFalse(_target_has_aw_records(target, env))

                comp_exec = records_root / "plans" / "executed" / plan_name
                self.assertTrue(comp_exec.is_file())
                self.assertFalse(pending_src.exists())
                assert_field(comp_exec, "status", "executed")
                comp_exec_text = comp_exec.read_text(encoding="utf-8")
                self.assertIn("lane verification passed (VALUE == 2)", comp_exec_text)
                self.assertNotEqual(_git_head(companion, env), comp_head_before)

    def test_retire_orchestrator_commits_to_companion_repo(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                child_exec = _write_conforming_plan(
                    target,
                    id6="cmp401",
                    setid="cmporch",
                    order=1,
                    slug="child",
                    status="executed",
                    disposition="executed",
                    performed=True,
                    evidence_line="child verified",
                )
                orch_pending = _write_orchestrator_plan(
                    target,
                    id6="cmp400",
                    child_id6="cmp401",
                    setid="cmporch",
                    slug="orch",
                )
                child_name = child_exec.name
                orch_name = orch_pending.name
                comp_head_before = _commit_in_repo(
                    companion,
                    [
                        f"records/plans/executed/{child_name}",
                        f"records/plans/pending/{orch_name}",
                        "records/meta/cmp401.jsonl",
                        "records/meta/cmp400.jsonl",
                    ],
                    "seed orchestrator and executed child",
                    env,
                )
                target_head_before = _git_head(target, env)

                res = ipd_lifecycle.retire_orchestrator(
                    target,
                    orch_pending,
                    "aw agy run model=test",
                    setid="cmporch",
                    run_id="run-companion-test",
                    apply=True,
                )
                self.assertEqual(res.exit_code, 0, res.message)
                self.assertIsNotNone(res.commit)

                orch_exec = records_root / "plans" / "executed" / orch_name
                self.assertTrue(orch_exec.is_file())
                self.assertFalse(orch_pending.exists())
                assert_field(orch_exec, "status", "executed")
                orch_text = orch_exec.read_text(encoding="utf-8")
                self.assertIn(ipd_lifecycle.ROLLUP_SUPERSEDED_STATEMENT, orch_text)

                self.assertNotEqual(_git_head(companion, env), comp_head_before)
                self.assertEqual(_git_head(target, env), target_head_before)
                self.assertFalse(_target_has_aw_records(target, env))

    def test_companion_backlog_and_spec_pass_structure_preflight_and_initialize_run(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)

            with _patched_env(env):
                b1 = Path(
                    RecordBuilder(target).backlog(
                        title="Sample companion backlog one",
                        when="2026-11-24",
                        id6="bkl101",
                        set="bkl101",
                        slug="sample-one",
                        status="open",
                        priority="medium",
                    )
                )
                b2 = Path(
                    RecordBuilder(target).backlog(
                        title="Sample companion backlog two",
                        when="2026-11-24",
                        id6="bkl102",
                        set="bkl102",
                        slug="sample-two",
                        status="open",
                        priority="low",
                    )
                )
                s1 = Path(
                    RecordBuilder(target).spec(
                        title="Sample companion spec",
                        when="2026-11-24",
                        id6="spc101",
                        set="spc101",
                        slug="sample-spec",
                        status="to-review",
                        disposition="to-review",
                    )
                )
                b1_name = b1.name
                b2_name = b2.name
                s1_name = s1.name
                _commit_in_repo(
                    companion,
                    [
                        f"records/backlog/open/{b1_name}",
                        f"records/backlog/open/{b2_name}",
                        f"records/specs/to-review/{s1_name}",
                        "records/meta/bkl101.jsonl",
                        "records/meta/bkl102.jsonl",
                        "records/meta/spc101.jsonl",
                    ],
                    "seed companion backlog and spec items",
                    env,
                )

                manifest = runner_shared.build_dynamic_manifest(
                    target, runner_shared.discover_plans(target)
                )
                b_map = runner_shared.populate_manifest_backlog(manifest, target)
                self.assertEqual(
                    b_map["bkl101"]["file"], f".aw/records/backlog/open/{b1_name}"
                )
                s_map = runner_shared.populate_manifest_specs(manifest, target)
                self.assertEqual(
                    s_map["spc101"]["file"], f".aw/records/specs/to-review/{s1_name}"
                )

                # Full `aw oc run --action plan bkl101 bkl102 --prepare-only` initializes cleanly
                # without RUN-NOT-FOUND in RUN-STRUCTURE-PREFLIGHT.
                parser = oc_runipd.build_parser()
                args = parser.parse_args(
                    [
                        "start",
                        "--repo",
                        str(target),
                        "--action",
                        "plan",
                        "--prepare-only",
                        "bkl101",
                        "bkl102",
                    ]
                )
                run_dir = oc_runipd.initialize_run(args)
                self.assertTrue(run_dir.is_dir())
                state = oc_runipd.load_state(run_dir)
                self.assertEqual(
                    [it["id6"] for it in state["queue"]], ["bkl101", "bkl102"]
                )
                self.assertEqual(
                    [it["action"] for it in state["queue"]], ["plan", "plan"]
                )

                # Companion spec also passes freeze-time structure preflight.
                runner_shared.enforce_freeze_time_refusal(
                    [
                        {
                            "id6": "spc101",
                            "artifact_type": "spec",
                            "initial_status": "to-review",
                            "status": "queued",
                            "action": "review",
                            "configured_file": s_map["spc101"]["file"],
                            "dependencies": [],
                        }
                    ],
                    repo=target,
                    host="oc",
                )

                # A genuinely missing backlog file still refuses with RUN-NOT-FOUND.
                with self.assertRaises(runner_shared.DriverError) as ctx:
                    runner_shared.enforce_freeze_time_refusal(
                        [
                            {
                                "id6": "ghost9",
                                "artifact_type": "backlog",
                                "initial_status": "open",
                                "status": "queued",
                                "action": "plan",
                                "configured_file": ".aw/records/backlog/open/nonexistent.backlog.md",
                                "dependencies": [],
                            }
                        ],
                        repo=target,
                        host="oc",
                    )
                self.assertIn("RUN-NOT-FOUND", str(ctx.exception))


class CompanionPlanProductionTests(unittest.TestCase):
    """End-to-end companion-records tests for `--action plan` (backlog and spec production)."""

    def test_backlog_production_in_isolated_companion_lane_discovers_graduates_and_routes(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            bkl_name = "20261124-mux2cz-01-mux2cz-fix-pytest-import-order.backlog.md"
            with _patched_env(env):
                bkl_path = Path(
                    RecordBuilder(target).backlog(
                        title="Fix pytest import order",
                        id6="mux2cz",
                        set="mux2cz",
                        slug="fix-pytest-import-order",
                        when="2026-11-24",
                        status="open",
                        priority="medium",
                        work_kind="chore",
                    )
                )
                bkl_name = bkl_path.name
                bkl_rel = f"records/backlog/open/{bkl_name}"
                comp_head_before = _commit_in_repo(
                    companion,
                    [bkl_rel, "records/meta/mux2cz.jsonl"],
                    "seed companion backlog mux2cz",
                    env,
                )
                main_head_before = _git_head(target, env)

                run_dir = td_path / "run-20261124T151000Z-5555"
                run_dir.mkdir(parents=True, exist_ok=True)
                item: dict[str, object] = {
                    "position": 1,
                    "id6": "mux2cz",
                    "setid": "mux2cz",
                    "action": "plan",
                    "artifact_type": "backlog",
                    "initial_status": "open",
                    "configured_file": f".aw/records/backlog/open/{bkl_name}",
                    "status": "queued",
                    "attempts": [],
                }
                state: dict[str, object] = {
                    "run_id": run_dir.name,
                    "repo": str(target),
                    "queue": [item],
                    "options": {
                        "isolate_worktree": True,
                        "self_finalize": True,
                    },
                }
                observed: dict[str, object] = {}

                def _fake_spawn_backlog_producer(
                    prompt_path: Path,
                    work_dir: Path | None,
                    _tracker: object,
                    _plan_path: Path,
                    _attempt_no: int,
                    _session_id: str | None,
                    _use_continue: bool,
                ) -> tuple[int, str | None, Path, list[str]]:
                    assert work_dir is not None
                    wt = Path(work_dir)
                    prompt_text = Path(prompt_path).read_text(encoding="utf-8")
                    observed["outside"] = lane_containment.absolute_paths_outside_lane(
                        prompt_text, wt
                    )
                    observed["staged_bkl_exists"] = (
                        wt / ".aw" / "records" / "backlog" / "open" / bkl_name
                    ).is_file()

                    # Verify `aw ipd scaffold` writes into the lane's `.aw/records/plans/pending/`,
                    # NOT outside the lane into the live companion repo.
                    scaffold_proc = subprocess.run(
                        [
                            "python3",
                            "-m",
                            "agent_workflows",
                            "ipd",
                            "scaffold",
                            "--title",
                            "Make pytest import checkout source",
                            "--author",
                            "tester",
                            "--set",
                            "compprod",
                            "--order",
                            "1",
                            "--from-backlog",
                            "mux2cz",
                            "--kind",
                            "child",
                            "--priority",
                            "medium",
                            "--work-kind",
                            "chore",
                            "--apply",
                        ],
                        cwd=str(wt),
                        env=env,
                        capture_output=True,
                        text=True,
                    )
                    observed["scaffold_rc"] = scaffold_proc.returncode
                    observed["scaffold_stderr"] = scaffold_proc.stderr
                    lane_pending = wt / ".aw" / "records" / "plans" / "pending"
                    scaffolded = sorted(lane_pending.glob("*.ipd.md"))
                    observed["scaffolded_count"] = len(scaffolded)
                    observed["companion_plans_during_turn"] = list(
                        (records_root / "plans" / "pending").glob("*.ipd.md")
                    )
                    assert len(scaffolded) == 1, (
                        scaffold_proc.stdout + scaffold_proc.stderr
                    )
                    plan_file = scaffolded[0]
                    plan_id = plan_file.stem.split("-")[3]
                    observed["produced_id6"] = plan_id

                    # Fill the scaffolded plan with conforming to-review content linked to mux2cz
                    # and update its lane-staged metadata log.
                    from agent_workflows import artifact_meta as _meta
                    from agent_workflows import status_set as _ss

                    plan_text = _conforming_plan_text(
                        id6=plan_id, setid="compprod", status="to-review"
                    )
                    plan_file.write_text(plan_text, encoding="utf-8")
                    lane_meta_ctx = _ss._meta_context_for_record_path(wt, plan_file)
                    res = _meta.append(
                        plan_id,
                        [
                            {"op": "transition", "from": "draft", "to": "to-review"},
                            {
                                "op": "set",
                                "fields": {
                                    "scope_paths": "app.py",
                                    "item_dependencies": "none",
                                    "from_backlog": "mux2cz",
                                },
                            },
                        ],
                        project_context=lane_meta_ctx,
                        actor={"tool": "test"},
                    )
                    assert res.get("committed"), res

                    log_p = run_dir / "mux2cz.log"
                    log_p.write_text("produced plan\n", encoding="utf-8")
                    return 0, "sess-mux2cz", log_p, ["fake-host"]

                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_fake_spawn_backlog_producer,
                    spawn_verifier=_fake_spawn_backlog_producer,
                    raw_launcher=lambda *_a, **_kw: (0, None, run_dir / "raw.log", []),
                    run_suite_check=lambda _p, _l: None,
                    process_backlog_close=lambda *_a, **_kw: None,
                    driver_module=oc_runipd,
                )

                self.assertEqual(observed.get("outside"), [])
                self.assertTrue(observed.get("staged_bkl_exists"))
                self.assertEqual(
                    observed.get("scaffold_rc"), 0, observed.get("scaffold_stderr")
                )
                self.assertEqual(observed.get("scaffolded_count"), 1)
                self.assertEqual(observed.get("companion_plans_during_turn"), [])
                self.assertEqual(item.get("status"), "executed", item)
                self.assertTrue(item.get("prod_integrated"), item)

                # Public target repo stays completely untouched and free of `.aw/records/**`.
                self.assertEqual(_git_head(target, env), main_head_before)
                self.assertFalse(_target_has_aw_records(target, env))

                # Companion working tree must have zero pending record or state/lock mutations
                # (ignoring runtime `records/runs/` created by the lock/runner).
                comp_status_lines = [
                    line
                    for line in subprocess.run(
                        ["git", "-C", str(companion), "status", "--porcelain"],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.splitlines()
                    if line.strip() and not line.strip().endswith("records/runs/")
                ]
                self.assertEqual(comp_status_lines, [], comp_status_lines)

                # Companion repo received ONE clean commit with the new plan AND graduated backlog move.
                self.assertNotEqual(_git_head(companion, env), comp_head_before)
                self.assertFalse(bkl_path.exists())
                grad_bkl = records_root / "backlog" / "graduated" / bkl_name
                self.assertTrue(grad_bkl.is_file())
                assert_field(grad_bkl, "status", "graduated")
                assert_field(grad_bkl, "graduated_to", "compprod")
                produced_id6 = str(observed["produced_id6"])
                self.assertIn(
                    produced_id6,
                    (records_root / "meta" / "mux2cz.jsonl").read_text(
                        encoding="utf-8"
                    ),
                )
                comp_plans = list(
                    (records_root / "plans" / "pending").glob(
                        f"*{produced_id6}*.ipd.md"
                    )
                )
                self.assertEqual(len(comp_plans), 1)
                assert_field(comp_plans[0], "from_backlog", "mux2cz")

    def test_spec_production_in_isolated_companion_lane_discovers_transitions_and_routes(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"

            with _patched_env(env):
                spec_path = Path(
                    RecordBuilder(target).spec(
                        title="Companion spec production",
                        id6="spc777",
                        set="spc777",
                        slug="companion-spec-prod",
                        when="2026-11-24",
                        status="approved",
                        disposition="approved",
                    )
                )
                spec_name = spec_path.name
                spec_rel = f"records/specs/approved/{spec_name}"
                comp_head_before = _commit_in_repo(
                    companion,
                    [spec_rel, "records/meta/spc777.jsonl"],
                    "seed companion approved spec spc777",
                    env,
                )
                main_head_before = _git_head(target, env)

                run_dir = td_path / "run-20261124T152000Z-6666"
                run_dir.mkdir(parents=True, exist_ok=True)
                item: dict[str, object] = {
                    "position": 1,
                    "id6": "spc777",
                    "setid": "spc777",
                    "action": "plan",
                    "artifact_type": "spec",
                    "initial_status": "approved",
                    "configured_file": f".aw/records/specs/approved/{spec_name}",
                    "status": "queued",
                    "attempts": [],
                }
                state: dict[str, object] = {
                    "run_id": run_dir.name,
                    "repo": str(target),
                    "queue": [item],
                    "options": {
                        "isolate_worktree": True,
                        "self_finalize": True,
                    },
                }

                def _fake_spawn_spec_producer(
                    _prompt_path: Path,
                    work_dir: Path | None,
                    _tracker: object,
                    _plan_path: Path,
                    _attempt_no: int,
                    _session_id: str | None,
                    _use_continue: bool,
                ) -> tuple[int, str | None, Path, list[str]]:
                    assert work_dir is not None
                    wt = Path(work_dir)
                    from agent_workflows import artifact_meta as _meta
                    from agent_workflows import status_set as _ss

                    plan_rel = "plans/pending/20261124-spc777-01-pln777-implement-companion-spec.ipd.md"
                    plan_path = wt / ".aw" / "records" / plan_rel
                    plan_path.parent.mkdir(parents=True, exist_ok=True)
                    lane_meta_ctx = _ss._meta_context_for_record_path(wt, plan_path)
                    raw_body = _conforming_plan_text(
                        id6="pln777", setid="spc777", status="to-review"
                    )
                    # Strip leading frontmatter/banner so artifact_meta.create renders cleanly
                    h1_idx = raw_body.find("# IPD:")
                    body = raw_body[h1_idx:] if h1_idx >= 0 else raw_body
                    _meta.create(
                        "pln777",
                        "ipd",
                        {
                            "status": "to-review",
                            "title": "Implement companion spec",
                            "plan_role": "child",
                            "set": "spc777",
                            "order": 1,
                            "work_kind": "chore",
                            "priority": "medium",
                            "scope_paths": "app.py",
                            "item_dependencies": "none",
                            "from_spec": "spc777",
                            "author": "tester",
                            "highest_e_allocated": "01",
                        },
                        body,
                        destination=plan_rel,
                        project_context=lane_meta_ctx,
                        actor={"tool": "test"},
                        message="created.",
                    )
                    log_p = run_dir / "spc777.log"
                    log_p.write_text("produced spec plan\n", encoding="utf-8")
                    return 0, "sess-spc777", log_p, ["fake-host"]

                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_fake_spawn_spec_producer,
                    spawn_verifier=_fake_spawn_spec_producer,
                    raw_launcher=lambda *_a, **_kw: (0, None, run_dir / "raw.log", []),
                    run_suite_check=lambda _p, _l: None,
                    process_backlog_close=lambda *_a, **_kw: None,
                    driver_module=oc_runipd,
                )

                self.assertEqual(item.get("status"), "executed", item)
                self.assertTrue(item.get("prod_integrated"), item)
                self.assertEqual(_git_head(target, env), main_head_before)
                self.assertFalse(_target_has_aw_records(target, env))
                self.assertNotEqual(_git_head(companion, env), comp_head_before)

                comp_status_lines = [
                    line
                    for line in subprocess.run(
                        ["git", "-C", str(companion), "status", "--porcelain"],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.splitlines()
                    if line.strip() and not line.strip().endswith("records/runs/")
                ]
                self.assertEqual(comp_status_lines, [], comp_status_lines)

                self.assertFalse(spec_path.exists())
                impl_spec = records_root / "specs" / "implementing" / spec_name
                self.assertTrue(impl_spec.is_file())
                assert_field(impl_spec, "status", "implementing")
                self.assertTrue(
                    (
                        records_root
                        / "plans"
                        / "pending"
                        / "20261124-spc777-01-pln777-implement-companion-spec.ipd.md"
                    ).is_file()
                )

    def test_resolve_companion_lane_path_does_not_resurrect_moved_baseline_artifact(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_companion_repos(td_path)
            wt, _handle = _add_lane_worktree(target, "mov001", env)
            records_root = companion / "records"
            plan_src = (
                records_root
                / "plans"
                / "pending"
                / "20261124-cmpset-01-mov001-move-test.ipd.md"
            )
            plan_src.write_text(_conforming_plan_text(id6="mov001"), encoding="utf-8")

            with _patched_env(env):
                staged = lane_containment.resolve_companion_lane_path(
                    wt, plan_src, repo=target, overwrite=False
                )
                assert staged is not None and staged.is_file()
                moved = wt / ".aw" / "records" / "plans" / "executed" / plan_src.name
                moved.parent.mkdir(parents=True, exist_ok=True)
                staged.rename(moved)
                self.assertFalse(staged.exists())

                # Post-turn non-overwriting lookup (such as collect_lane_submissions) must NOT
                # copy the old pending/ file back from companion.
                again = lane_containment.resolve_companion_lane_path(
                    wt, plan_src, repo=target, overwrite=False
                )
                self.assertEqual(again, staged)
                self.assertFalse(staged.exists())
                self.assertTrue(moved.is_file())


def _provision_custom_unregistered_companion(
    td_path: Path,
) -> tuple[Path, Path, dict[str, str]]:
    """Provision a target repo and an unregistered, non-sibling custom companion repo."""
    import json
    from tests.test_companion_runner_integration import _make_env

    env = _make_env(td_path)
    target = td_path / "target_app"
    custom_comp = td_path / "elsewhere" / "custom_companion_store"
    target.mkdir(parents=True, exist_ok=True)
    custom_comp.mkdir(parents=True, exist_ok=True)

    for repo, email, name in (
        (target, "target-dev@example.com", "Target Dev"),
        (custom_comp, "comp-dev@example.com", "Companion Dev"),
    ):
        subprocess.run(["git", "-C", str(repo), "init", "-q"], env=env, check=True)
        subprocess.run(
            ["git", "-C", str(repo), "config", "user.email", email],
            env=env,
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(repo), "config", "user.name", name],
            env=env,
            check=True,
        )

    (target / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (target / ".aw" / ".gitignore").write_text(
        "/config/local.json\n/state/\n/records/\n", encoding="utf-8"
    )
    (target / ".aw" / "config" / "project.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "preset": "public-target-private-companion",
                "delivery_mode": "tracked",
                "records_backend": "companion",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (target / ".aw" / "config" / "local.json").write_text(
        json.dumps(
            {
                "schema_version": 2,
                "companion_dir": str(custom_comp),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    _commit_in_repo(
        target,
        ["app.py", ".aw/.gitignore", ".aw/config/project.json"],
        "init target with custom companion",
        env,
    )

    (custom_comp / ".gitignore").write_text(".aw/state/runtime/\n", encoding="utf-8")
    (custom_comp / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (custom_comp / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (custom_comp / "records" / ".gitkeep").write_text("", encoding="utf-8")
    _commit_in_repo(
        custom_comp,
        [".gitignore", "records/.gitkeep"],
        "init custom companion",
        env,
    )
    return target, custom_comp, env


class TestCompanionMetadataSelectorsAndLocking(unittest.TestCase):
    """Fast behavioral tests for IPD 15nar-jad44 across companion repos and commit containment."""

    def test_custom_companion_self_commit_mixed_partition_and_out_of_repo_refusal(
        self,
    ) -> None:
        import argparse
        import contextlib
        import io
        import os
        from agent_workflows import (
            cli,
            commit_lock,
            git_commit_helper,
            project_context,
            status_set,
        )

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, custom_comp, env = _provision_custom_unregistered_companion(td_path)
            unrelated_cwd = td_path / "unrelated_cwd"
            unrelated_cwd.mkdir()
            with _patched_env(env):
                plan_path = _write_conforming_plan(
                    target, id6="cst101", slug="custom-self-commit", status="reviewed"
                )
                self.assertTrue(plan_path.resolve().is_relative_to(custom_comp))
                _commit_in_repo(
                    custom_comp,
                    [
                        f"records/plans/pending/{plan_path.name}",
                        "records/meta/cst101.jsonl",
                    ],
                    "seed reviewed custom companion plan",
                    env,
                )

                # Confirm custom non-sibling companion is genuinely unregistered from unrelated cwd.
                prev_cwd = os.getcwd()
                try:
                    os.chdir(unrelated_cwd)
                    self.assertIsNone(project_context.record_owner_root(plan_path))
                    target_head_before = _git_head(target, env)
                    comp_head_before = _git_head(custom_comp, env)

                    out_buf, err_buf = io.StringIO(), io.StringIO()
                    with (
                        contextlib.redirect_stdout(out_buf),
                        contextlib.redirect_stderr(err_buf),
                    ):
                        rc = cli.main(
                            [
                                "ipd",
                                "set",
                                "approved",
                                "cst101",
                                "--by-human",
                                "--yes",
                                "--dir",
                                str(target),
                            ]
                        )
                    self.assertEqual(rc, 0, out_buf.getvalue() + err_buf.getvalue())
                    self.assertEqual(_git_head(target, env), target_head_before)
                    self.assertNotEqual(_git_head(custom_comp, env), comp_head_before)
                    comp_status = subprocess.run(
                        ["git", "-C", str(custom_comp), "status", "--porcelain"],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.strip()
                    self.assertEqual(comp_status, "", comp_status)
                finally:
                    os.chdir(prev_cwd)

                # Mixed-repo batch: one target-repo file and one custom-companion file commit independently.
                target_note = target / "mixed_note.txt"
                target_note.write_text("target side\n", encoding="utf-8")
                comp_note = custom_comp / "records" / "mixed_comp.txt"
                comp_note.write_text("companion side\n", encoding="utf-8")
                t_before = _git_head(target, env)
                c_before = _git_head(custom_comp, env)
                out_mix = io.StringIO()
                with contextlib.redirect_stdout(out_mix):
                    status_set._offer_self_commit(
                        argparse.Namespace(
                            commit=True,
                            yes=False,
                            no_commit=False,
                            agent=False,
                            json=False,
                            as_agent=False,
                        ),
                        target,
                        ["mixed_note.txt", str(comp_note)],
                        "approved",
                        "plans",
                    )
                self.assertNotEqual(_git_head(target, env), t_before)
                self.assertNotEqual(_git_head(custom_comp, env), c_before)
                self.assertEqual(
                    subprocess.run(
                        ["git", "-C", str(target), "status", "--porcelain"],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.strip(),
                    "",
                )
                self.assertEqual(
                    subprocess.run(
                        ["git", "-C", str(custom_comp), "status", "--porcelain"],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.strip(),
                    "",
                )

                # Direct out-of-repo absolute path and '..' traversal refusal in offer_commit & commit_isolated.
                outside_file = td_path / "outside_secret.txt"
                outside_file.write_text("outside\n", encoding="utf-8")
                t_head = _git_head(target, env)
                before_siblings = {p.name for p in target.parent.iterdir()}

                for bad_path in (str(outside_file), "../outside_secret.txt"):
                    oc_res = git_commit_helper.offer_commit(
                        target, [bad_path], message="bad", assume_yes=True
                    )
                    self.assertEqual(oc_res.status, git_commit_helper.STATUS_ERROR)
                    self.assertIn("outside repository", oc_res.message)

                    iso_res = commit_lock.commit_isolated(
                        target, [bad_path], message="bad"
                    )
                    self.assertEqual(iso_res.status, commit_lock.ISO_ERROR)
                    self.assertIn("outside repository", iso_res.detail)

                self.assertEqual(_git_head(target, env), t_head)
                self.assertEqual(
                    subprocess.run(
                        ["git", "-C", str(target), "diff", "--cached", "--name-only"],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.strip(),
                    "",
                )
                self.assertEqual(
                    {p.name for p in target.parent.iterdir()}, before_siblings
                )

    def test_companion_writer_lock_vs_finalize_and_retire_orchestrator_contention(
        self,
    ) -> None:
        import json
        import sys
        from unittest import mock
        from agent_workflows import commit_lock

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            with _patched_env(env):
                # Seed child plan (executed) + orchestrator (approved) + another child (approved).
                child_done = _write_conforming_plan(
                    target,
                    id6="lck001",
                    setid="lckset",
                    order=1,
                    slug="child-done",
                    status="executed",
                    disposition="executed",
                    performed=True,
                )
                orch_path = _write_orchestrator_plan(
                    target,
                    id6="lck000",
                    child_id6="lck001",
                    setid="lckset",
                    slug="orch",
                )
                plan_path = _write_conforming_plan(
                    target,
                    id6="lck002",
                    setid="lckrun",
                    order=1,
                    slug="finalize-target",
                    status="approved",
                    performed=True,
                )
                _commit_in_repo(
                    companion,
                    [
                        f"records/plans/executed/{child_done.name}",
                        "records/meta/lck001.jsonl",
                        f"records/plans/pending/{orch_path.name}",
                        "records/meta/lck000.jsonl",
                        f"records/plans/pending/{plan_path.name}",
                        "records/meta/lck002.jsonl",
                    ],
                    "seed lock contention fixtures",
                    env,
                )

                rc_begin, msg_begin = oc_runipd.driver_begin(
                    target, "lck002", "test-agent", isolated=False
                )
                self.assertEqual(rc_begin, 0, msg_begin)
                (target / "app.py").write_text("VALUE = 9\n", encoding="utf-8")
                _commit_in_repo(target, ["app.py"], "work(lck002): update app", env)

                # Verify canonical sorted lock roots ordering.
                expected_order = sorted(
                    {target.resolve(), companion.resolve()}, key=lambda p: p.as_posix()
                )
                self.assertEqual(
                    ipd_lifecycle._finalize_lock_roots(target, companion),
                    expected_order,
                )

                # Hold the shared companion writer lock from a distinct live PID.
                sleeper = subprocess.Popen(
                    [sys.executable, "-c", "import time; time.sleep(30)"]
                )
                comp_lock = commit_lock.lock_path(companion)
                target_lock = commit_lock.lock_path(target)
                try:
                    comp_lock.parent.mkdir(parents=True, exist_ok=True)
                    comp_lock.write_text(
                        json.dumps(
                            {
                                "owner": "git_commit_helper.offer_commit",
                                "pid": sleeper.pid,
                                "timestamp": "2026-11-24T00:00:00+00:00",
                            }
                        ),
                        encoding="utf-8",
                    )

                    with (
                        mock.patch.object(
                            ipd_lifecycle, "FINALIZE_LOCK_WAIT_SECONDS", 0.05
                        ),
                        mock.patch.object(
                            ipd_lifecycle, "FINALIZE_LOCK_POLL_SECONDS", 0.01
                        ),
                    ):
                        res_fin = ipd_lifecycle.finalize(
                            target,
                            plan_path,
                            "test/model",
                            "blocked finalize",
                            apply=True,
                            env=env,
                        )
                        self.assertEqual(
                            res_fin.exit_code, ipd_lifecycle.EXIT_CANNOT_RUN
                        )
                        self.assertIn(str(sleeper.pid), res_fin.message)
                        # Any target lock acquired before companion lock failed must be rolled back.
                        self.assertFalse(target_lock.exists())
                        self.assertTrue(comp_lock.exists())

                        res_ret = ipd_lifecycle.retire_orchestrator(
                            target,
                            orch_path,
                            "test/model",
                            setid="lckset",
                            apply=True,
                            env=env,
                        )
                        self.assertEqual(
                            res_ret.exit_code, ipd_lifecycle.EXIT_CANNOT_RUN
                        )
                        self.assertIn(str(sleeper.pid), res_ret.message)
                        self.assertFalse(target_lock.exists())
                        self.assertTrue(comp_lock.exists())
                finally:
                    sleeper.terminate()
                    sleeper.wait(timeout=5)
                    if comp_lock.exists():
                        comp_lock.unlink()

                # Once the companion writer lock is released, finalize succeeds and releases both locks.
                res_ok = ipd_lifecycle.finalize(
                    target,
                    plan_path,
                    "test/model",
                    "unblocked finalize",
                    apply=True,
                    env=env,
                )
                self.assertEqual(
                    res_ok.exit_code, ipd_lifecycle.EXIT_OK, res_ok.message
                )
                self.assertFalse(target_lock.exists())
                self.assertFalse(comp_lock.exists())

    def test_delegate_plan_executed_routes_to_staged_companion_lane_plan(self) -> None:
        import contextlib
        import io
        from agent_workflows import cli

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            with _patched_env(env):
                plan_path = _write_conforming_plan(
                    target, id6="dlg101", slug="delegated-lane", status="approved"
                )
                comp_head_before = _commit_in_repo(
                    companion,
                    [
                        f"records/plans/pending/{plan_path.name}",
                        "records/meta/dlg101.jsonl",
                    ],
                    "seed dlg101",
                    env,
                )

                rc_begin, msg_begin = oc_runipd.driver_begin(
                    target, "dlg101", "test-agent", isolated=True
                )
                self.assertEqual(rc_begin, 0, msg_begin)

                wt, _handle = _add_lane_worktree(target, "dlg101", env)
                staged_plan = lane_containment.resolve_companion_lane_path(
                    wt, plan_path, repo=target, overwrite=True
                )
                self.assertIsNotNone(staged_plan)
                assert staged_plan is not None
                self.assertTrue(staged_plan.is_file())

                # Edit target code in lane and mark only the staged lane copy performed/pass.
                (wt / "app.py").write_text("VALUE = 42\n", encoding="utf-8")
                _commit_in_repo(wt, ["app.py"], "work(dlg101): set VALUE = 42", env)
                txt = staged_plan.read_text(encoding="utf-8")
                txt = (
                    txt.replace("- [ ] E-01 ", "- [x] E-01 ", 1)
                    .replace(
                        "  - Execution state: pending",
                        "  - Execution state: performed",
                        1,
                    )
                    .replace(
                        "- [ ] V-01 validates E-01", "- [x] V-01 validates E-01", 1
                    )
                    .replace(
                        "  - Observed evidence:\n",
                        "  - Observed evidence: verified in lane.\n",
                        1,
                    )
                    .replace("  - Result: pending", "  - Result: pass", 1)
                )
                staged_plan.write_text(txt, encoding="utf-8")

                out_buf, err_buf = io.StringIO(), io.StringIO()
                with (
                    contextlib.redirect_stdout(out_buf),
                    contextlib.redirect_stderr(err_buf),
                ):
                    rc = cli.main(
                        [
                            "ipd",
                            "set",
                            "executed",
                            "dlg101",
                            "--actor",
                            "test/model",
                            "--message",
                            "delegated lane finalize",
                            "--dir",
                            str(wt),
                        ]
                    )
                self.assertEqual(rc, 0, out_buf.getvalue() + err_buf.getvalue())

                # Staged lane copy moved to executed/, while live companion repo stayed untouched.
                staged_exec = (
                    wt / ".aw" / "records" / "plans" / "executed" / plan_path.name
                )
                self.assertTrue(staged_exec.is_file())
                self.assertFalse(staged_plan.exists())
                assert_field(staged_exec, "status", "executed")
                self.assertTrue(plan_path.is_file())
                self.assertEqual(_git_head(companion, env), comp_head_before)

    def test_finalize_transaction_target_allowlist_companion_identity_and_run_record_exact(
        self,
    ) -> None:
        import json

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            # Configure distinct git identities in target vs companion, and strip GIT_* overrides
            # so agent_commit_identity reads git config from tx_git_root.
            subprocess.run(
                ["git", "-C", str(target), "config", "user.name", "Target Maintainer"],
                env=env,
                check=True,
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(target),
                    "config",
                    "user.email",
                    "target-id@example.com",
                ],
                env=env,
                check=True,
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(companion),
                    "config",
                    "user.name",
                    "Companion Maintainer",
                ],
                env=env,
                check=True,
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(companion),
                    "config",
                    "user.email",
                    "companion-id@example.com",
                ],
                env=env,
                check=True,
            )

            # Put a target-only leak allowlist entry permitting a synthetic username token
            # that leak_sanitizer auto-flags via USER env when unallowlisted.
            fin_env = dict(env)
            for k in (
                "GIT_AUTHOR_NAME",
                "GIT_AUTHOR_EMAIL",
                "GIT_COMMITTER_NAME",
                "GIT_COMMITTER_EMAIL",
            ):
                fin_env.pop(k, None)
            sentinel_user = "xcompallowuser99"
            fin_env["USER"] = sentinel_user
            allowlist_file = target / ".aw" / "config" / "local-leaks-allowlist.toml"
            allowlist_file.write_text(
                f'allow_line_substrings = ["{sentinel_user}"]\n', encoding="utf-8"
            )
            _commit_in_repo(
                target,
                [".aw/config/local-leaks-allowlist.toml"],
                "add target leak allowlist",
                env,
            )

            import os
            from unittest import mock

            with mock.patch.dict(os.environ, fin_env, clear=True):
                plan_path = _write_conforming_plan(
                    target,
                    id6="fin301",
                    slug="ctx-identity-runs",
                    status="approved",
                    performed=True,
                )
                _commit_in_repo(
                    companion,
                    [
                        f"records/plans/pending/{plan_path.name}",
                        "records/meta/fin301.jsonl",
                    ],
                    "seed fin301",
                    env,
                )

                rc_begin, msg_begin = oc_runipd.driver_begin(
                    target, "fin301", "test-agent", isolated=False
                )
                self.assertEqual(rc_begin, 0, msg_begin)

                # Our commit modifies app.py; a peer commit modifies both app.py and foreign.py.
                (target / "app.py").write_text("VALUE = 10\n", encoding="utf-8")
                own_sha = _commit_in_repo(
                    target, ["app.py"], "work(fin301): set VALUE = 10", env
                )
                (target / "app.py").write_text("VALUE = 11\n", encoding="utf-8")
                (target / "foreign.py").write_text("PEER = True\n", encoding="utf-8")
                _commit_in_repo(
                    target,
                    ["app.py", "foreign.py"],
                    "peer commit touching shared file",
                    env,
                )

                # Write run outcome under companion/records/runs/ (absent under target/.aw/records/runs/).
                outcomes_dir = (
                    companion
                    / "records"
                    / "runs"
                    / "run-20261124T120000Z-301"
                    / "outcomes"
                )
                outcomes_dir.mkdir(parents=True, exist_ok=True)
                (outcomes_dir / "01-fin301.json").write_text(
                    json.dumps(
                        {
                            "id6": "fin301",
                            "commits": [own_sha],
                        }
                    ),
                    encoding="utf-8",
                )
                self.assertFalse((target / ".aw" / "records" / "runs").exists())

                res = ipd_lifecycle.finalize(
                    target,
                    plan_path,
                    "test/model",
                    f"finalized for {sentinel_user}",
                    apply=True,
                    env=fin_env,
                )
                self.assertEqual(res.exit_code, ipd_lifecycle.EXIT_OK, res.message)
                self.assertEqual(
                    res.evidence.get("attribution_source"), "run-record-exact"
                )

                # Companion commit must use companion git identity (+aw tagged), not target identity.
                ce = subprocess.run(
                    ["git", "-C", str(companion), "log", "-1", "--format=%ce"],
                    env=fin_env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.strip()
                self.assertEqual(ce, "companion-id+aw@example.com")
                self.assertFalse(_target_has_aw_records(target, fin_env))

    def test_dirty_companion_orchestrator_refusal_and_orch_log_self_commit(
        self,
    ) -> None:
        import contextlib
        import io
        from agent_workflows import artifact_meta, cli

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"
            with _patched_env(env):
                c1 = _write_conforming_plan(
                    target, id6="chd101", setid="orcset", order=1, slug="c1"
                )
                c2 = _write_conforming_plan(
                    target, id6="chd102", setid="orcset", order=2, slug="c2"
                )
                c3 = _write_conforming_plan(
                    target, id6="chd103", setid="orcset", order=3, slug="c3"
                )
                orch = _write_orchestrator_plan(
                    target,
                    id6="orc101",
                    child_id6="chd101",
                    setid="orcset",
                    slug="orch",
                )
                _commit_in_repo(
                    companion,
                    [
                        f"records/plans/pending/{c1.name}",
                        "records/meta/chd101.jsonl",
                        f"records/plans/pending/{c2.name}",
                        "records/meta/chd102.jsonl",
                        f"records/plans/pending/{c3.name}",
                        "records/meta/chd103.jsonl",
                        f"records/plans/pending/{orch.name}",
                        "records/meta/orc101.jsonl",
                    ],
                    "seed companion orchestrator and children",
                    env,
                )
                orch_log = records_root / "meta" / "orc101.jsonl"
                orch_log_baseline = orch_log.read_text(encoding="utf-8")

                # 1. Dirty orchestrator .ipd.md file in companion repo -> skip orchestrator update.
                orig_orch_text = orch.read_text(encoding="utf-8")
                orch.write_text(orig_orch_text + "\n<!-- dirty -->\n", encoding="utf-8")
                out1 = io.StringIO()
                with contextlib.redirect_stdout(out1):
                    rc1 = cli.main(
                        [
                            "ipd",
                            "set",
                            "superseded",
                            "chd101",
                            "--message",
                            "retire c1",
                            "--no-commit",
                            "--dir",
                            str(target),
                        ]
                    )
                self.assertEqual(rc1, 0, out1.getvalue())
                self.assertIn("has uncommitted changes", out1.getvalue())
                self.assertEqual(
                    orch_log.read_text(encoding="utf-8"), orch_log_baseline
                )
                orch.write_text(orig_orch_text, encoding="utf-8")

                # 2. Dirty orchestrator meta/<id6>.jsonl log in companion repo -> skip orchestrator update.
                dirty_res = artifact_meta.append(
                    "orc101",
                    [{"op": "note", "message": "dirty uncommitted log entry"}],
                    project_context=artifact_meta.legacy_context(target),
                    actor={"tool": "test"},
                )
                self.assertTrue(dirty_res.get("committed"), dirty_res)
                orch_log_dirty = orch_log.read_text(encoding="utf-8")
                out2 = io.StringIO()
                with contextlib.redirect_stdout(out2):
                    rc2 = cli.main(
                        [
                            "ipd",
                            "set",
                            "not-executed",
                            "chd102",
                            "--message",
                            "retire c2",
                            "--no-commit",
                            "--dir",
                            str(target),
                        ]
                    )
                self.assertEqual(rc2, 0, out2.getvalue())
                self.assertIn("has uncommitted changes", out2.getvalue())
                self.assertEqual(orch_log.read_text(encoding="utf-8"), orch_log_dirty)
                orch_log.write_text(orch_log_baseline, encoding="utf-8")

                # Clean out c1/c2 uncommitted moves in companion before testing clean self-commit on c3.
                subprocess.run(
                    ["git", "-C", str(companion), "add", "-A"], env=env, check=True
                )
                subprocess.run(
                    ["git", "-C", str(companion), "commit", "-m", "checkpoint c1 c2"],
                    env=env,
                    check=True,
                )

                # 3. Clean companion orchestrator + --yes -> note appended AND meta/orc101.jsonl self-committed.
                out3 = io.StringIO()
                with contextlib.redirect_stdout(out3):
                    rc3 = cli.main(
                        [
                            "ipd",
                            "set",
                            "superseded",
                            "chd103",
                            "--message",
                            "retire c3",
                            "--yes",
                            "--dir",
                            str(target),
                        ]
                    )
                self.assertEqual(rc3, 0, out3.getvalue())
                self.assertNotIn("has uncommitted changes", out3.getvalue())
                self.assertIn("chd103", orch_log.read_text(encoding="utf-8"))
                committed_files = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(companion),
                        "show",
                        "--format=",
                        "--name-only",
                        "HEAD",
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.splitlines()
                self.assertIn("records/meta/orc101.jsonl", committed_files)
                self.assertEqual(
                    subprocess.run(
                        ["git", "-C", str(companion), "status", "--porcelain"],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.strip(),
                    "",
                )
                _ = artifact_meta.history(
                    "orc101", project_context=artifact_meta.legacy_context(target)
                )

    def test_companion_rewrite_citations_custom_staleness_and_head_probe(self) -> None:
        import argparse
        import contextlib
        import io
        import os
        from agent_workflows import artifact_meta, cli, status_set

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, custom_comp, env = _provision_custom_unregistered_companion(td_path)
            unrelated_cwd = td_path / "other_cwd"
            unrelated_cwd.mkdir()
            with _patched_env(env):
                # 1. --rewrite-citations rewrites logical .aw/records/... Scope-Paths in companion plans.
                plan_a = _write_conforming_plan(
                    target, id6="cit101", setid="citset", order=1, slug="cited-plan"
                )
                plan_b = Path(
                    RecordBuilder(target).plan(
                        title="Citing plan",
                        author="tester",
                        when="2026-11-24",
                        set="citset",
                        order=2,
                        slug="citing-plan",
                        id6="cit102",
                        status="draft",
                        scope_paths=f"app.py, .aw/records/plans/pending/{plan_a.name}",
                        item_dependencies="none",
                        priority="medium",
                        work_kind="chore",
                    )
                )
                _commit_in_repo(
                    custom_comp,
                    [
                        f"records/plans/pending/{plan_a.name}",
                        "records/meta/cit101.jsonl",
                        f"records/plans/pending/{plan_b.name}",
                        "records/meta/cit102.jsonl",
                    ],
                    "seed citation pair",
                    env,
                )

                out_cit = io.StringIO()
                with contextlib.redirect_stdout(out_cit):
                    rc_cit = cli.main(
                        [
                            "ipd",
                            "set",
                            "superseded",
                            "cit101",
                            "--rewrite-citations",
                            "--no-commit",
                            "--dir",
                            str(target),
                        ]
                    )
                self.assertEqual(rc_cit, 0, out_cit.getvalue())
                st_b = artifact_meta.read(
                    "cit102", project_context=artifact_meta.legacy_context(target)
                )
                scope_b = st_b.fields.get("scope_paths") or []
                self.assertIn(f".aw/records/plans/superseded/{plan_a.name}", scope_b)

                # 2. Custom non-sibling companion review staleness evaluated against custom_comp git root.
                plan_s = _write_conforming_plan(
                    target,
                    id6="stl101",
                    setid="stlset",
                    order=1,
                    slug="stale-custom",
                    status="reviewed",
                )
                review_sha = _commit_in_repo(
                    custom_comp,
                    [
                        f"records/plans/pending/{plan_s.name}",
                        "records/meta/stl101.jsonl",
                    ],
                    "plan-review: stl101",
                    env,
                )
                plan_s.write_text(
                    plan_s.read_text(encoding="utf-8").replace(
                        "- [ ] E-01 ", "- [ ] E-01 Substantively revised step: ", 1
                    ),
                    encoding="utf-8",
                )
                _commit_in_repo(
                    custom_comp,
                    [f"records/plans/pending/{plan_s.name}"],
                    "edit stl101 after review",
                    env,
                )

                # 3. Same-status HEAD probe on custom companion uses git-relative rel against custom_comp.
                plan_h = _write_conforming_plan(
                    target,
                    id6="hed101",
                    setid="hedset",
                    order=1,
                    slug="head-probe",
                    status="to-review",
                )
                _commit_in_repo(
                    custom_comp,
                    [
                        f"records/plans/pending/{plan_h.name}",
                        "records/meta/hed101.jsonl",
                    ],
                    "commit hed101 at to-review",
                    env,
                )
                # Untooled edit on disk: mirror status changed to reviewed while HEAD still says to-review.
                plan_h.write_text(
                    plan_h.read_text(encoding="utf-8").replace(
                        "status: to-review", "status: reviewed", 1
                    ),
                    encoding="utf-8",
                )

                prev_cwd = os.getcwd()
                try:
                    os.chdir(unrelated_cwd)
                    rec_s = status_set.read_artifact_record(
                        plan_s, target, default_type="plans"
                    )
                    assert rec_s is not None
                    prep_s = status_set._prepare_status_change(
                        rec_s,
                        "approved",
                        target,
                        argparse.Namespace(by_human=True, message="approve"),
                        quiet=True,
                    )
                    self.assertIsNotNone(prep_s.demotion_warning)
                    assert prep_s.demotion_warning is not None
                    self.assertIn(
                        "review may be stale for stl101", prep_s.demotion_warning
                    )
                    self.assertIn(review_sha[:8], prep_s.demotion_warning)

                    rec_h = status_set.ArtifactRecord(
                        path=plan_h,
                        record_type="plans",
                        id6="hed101",
                        set_id="hedset",
                        status="reviewed",
                        raw_text=plan_h.read_text(encoding="utf-8"),
                    )
                    prep_h = status_set._prepare_status_change(
                        rec_h,
                        "reviewed",
                        target,
                        argparse.Namespace(by_human=False, message=None),
                        quiet=True,
                    )
                    # Because HEAD has to-review while disk has reviewed, untooled_transition triggers.
                    self.assertEqual(prep_h.message, "status set to reviewed")
                    self.assertTrue(prep_h.write_history_anyway)
                finally:
                    os.chdir(prev_cwd)

    def test_companion_records_relative_selectors_and_git_target_root(self) -> None:
        import os
        from agent_workflows import artifact_meta, commit_lock, selectors, status_set

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, custom_comp, env = _provision_custom_unregistered_companion(td_path)
            unrelated_cwd = td_path / "sel_cwd"
            unrelated_cwd.mkdir()
            with _patched_env(env):
                plan_path = _write_conforming_plan(
                    target, id6="sel101", setid="selset", order=1, slug="rel-sel"
                )
                _commit_in_repo(
                    custom_comp,
                    [
                        f"records/plans/pending/{plan_path.name}",
                        "records/meta/sel101.jsonl",
                    ],
                    "seed sel101",
                    env,
                )

                # Create an outside file and a symlink inside records/ pointing outside.
                outside_md = td_path / "outside_escape.ipd.md"
                outside_md.write_text("# Outside\n", encoding="utf-8")
                escape_link = (
                    custom_comp / "records" / "plans" / "pending" / "escape_link.ipd.md"
                )
                escape_link.symlink_to(outside_md)

                prev_cwd = os.getcwd()
                try:
                    os.chdir(unrelated_cwd)
                    all_recs = status_set.inventory_all_artifacts(target)
                    for token in (
                        f"plans/pending/{plan_path.name}",
                        f"records/plans/pending/{plan_path.name}",
                        f".aw/records/plans/pending/{plan_path.name}",
                    ):
                        res = selectors.resolve(target, "plans", token)
                        self.assertEqual(res.kind, selectors.MATCH_PATH, token)
                        self.assertEqual(res.paths, [plan_path.resolve()], token)
                        matched = status_set.match_selector(
                            token, all_recs, target, scoped_type="plans"
                        )
                        self.assertEqual(
                            [r.path.resolve() for r in matched],
                            [plan_path.resolve()],
                            token,
                        )

                    # Traversal and symlink escape tokens must be refused.
                    for bad_token in (
                        "plans/pending/../../../outside_escape.ipd.md",
                        "records/../../outside_escape.ipd.md",
                        ".aw/records/../outside_escape.ipd.md",
                        "plans/pending/escape_link.ipd.md",
                        "records/plans/pending/escape_link.ipd.md",
                    ):
                        res_bad = selectors.resolve(target, "plans", bad_token)
                        self.assertEqual(res_bad.paths, [], bad_token)
                        self.assertEqual(
                            status_set.match_selector(
                                bad_token, all_recs, target, scoped_type="plans"
                            ),
                            [],
                            bad_token,
                        )

                    # artifact_meta._git_target_root resolves custom companion and coordinator worktrees.
                    self.assertEqual(
                        artifact_meta._git_target_root(plan_path, target).resolve(),
                        custom_comp.resolve(),
                    )
                    with commit_lock.coordinator_worktree(
                        custom_comp, label="gtrcomp"
                    ) as coord_comp:
                        wt_plan = (
                            coord_comp.path
                            / "records"
                            / "plans"
                            / "pending"
                            / plan_path.name
                        )
                        self.assertEqual(
                            artifact_meta._git_target_root(wt_plan, target).resolve(),
                            coord_comp.path.resolve(),
                        )
                    with commit_lock.coordinator_worktree(
                        target, label="gtrtgt"
                    ) as coord_tgt:
                        wt_in_tree = (
                            coord_tgt.path
                            / ".aw"
                            / "records"
                            / "plans"
                            / "pending"
                            / "dummy.ipd.md"
                        )
                        wt_in_tree.parent.mkdir(parents=True, exist_ok=True)
                        wt_in_tree.write_text("# dummy\n", encoding="utf-8")
                        self.assertEqual(
                            artifact_meta._git_target_root(
                                wt_in_tree, target
                            ).resolve(),
                            coord_tgt.path.resolve(),
                        )
                finally:
                    os.chdir(prev_cwd)


class TestUntooledExecutedMoveGate(unittest.TestCase):
    """Behavioral tests for E-02: plan_already_finalized receipt check and untooled staged moves."""

    def test_plan_already_finalized_checks_unconsumed_receipt_and_external_lane_containment(
        self,
    ) -> None:
        import json
        from agent_workflows import ipd_lifecycle

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            target, companion, env = _provision_companion_repos(td_path)
            records_root = companion / "records"
            plan_name = "20261124-unt-01-unt001-receipt-gate.ipd.md"
            exec_plan = records_root / "plans" / "executed" / plan_name
            exec_plan.parent.mkdir(parents=True, exist_ok=True)
            exec_plan.write_text(
                _conforming_plan_text(
                    id6="unt001", setid="unt", status="executed", performed=True
                ),
                encoding="utf-8",
            )
            _commit_in_repo(
                companion,
                [f"records/plans/executed/{plan_name}"],
                "hand move unt001 into executed",
                env,
            )

            with _patched_env(env):
                # Unconsumed begin receipt on disk -> NOT already finalized
                r_path = ipd_lifecycle.receipt_path_for(target, "unt001")
                r_path.parent.mkdir(parents=True, exist_ok=True)
                r_path.write_text(
                    json.dumps(
                        {
                            "plan_id": "unt001",
                            "plan_path": str(exec_plan),
                            "frozen_region_digest": "abc123",
                        }
                    ),
                    encoding="utf-8",
                )
                verdict_unconsumed = ipd_lifecycle.plan_already_finalized(
                    target, exec_plan, "unt001"
                )
                self.assertFalse(verdict_unconsumed.already)
                self.assertEqual(verdict_unconsumed.bucket, "executed")
                self.assertFalse(
                    runner_shared.finalize_already_done(target, exec_plan, "unt001")
                )
                rc_refused, _msg = runner_shared.finalize_outcome(
                    target, exec_plan, "unt001", 1, "refused"
                )
                self.assertEqual(rc_refused, 1)

                # Once finalize consumes the receipt -> already finalized returns True
                ipd_lifecycle.receipt_path_for(target, "unt001").unlink()
                verdict_consumed = ipd_lifecycle.plan_already_finalized(
                    target, exec_plan, "unt001"
                )
                self.assertTrue(verdict_consumed.already)
                self.assertTrue(
                    runner_shared.finalize_already_done(target, exec_plan, "unt001")
                )
                rc_ok, _msg_ok = runner_shared.finalize_outcome(
                    target, exec_plan, "unt001", 1, "refused"
                )
                self.assertEqual(rc_ok, 0)

                # External-lane containment guard: live companion executed/ file must NOT satisfy
                # finalize_already_done when `wt` is a staged lane with companion-staged-baseline.json.
                wt, _handle = _add_lane_worktree(target, "unt001", env)
                lane_containment.write_companion_staged_baseline(wt, {})
                self.assertFalse(
                    runner_shared.finalize_already_done(wt, exec_plan, "unt001")
                )

    def _run_untooled_lane_case(self, backend: str, mode: str) -> None:
        import json
        from agent_workflows import (
            artifact_meta,
            ipd_lifecycle,
            project_context,
            project_registry,
            status_set,
        )
        from tests.test_companion_runner_integration import _make_env

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            if backend == "companion":
                target, companion, env = _provision_companion_repos(td_path)
                records_root = companion / "records"
            else:
                env = _make_env(td_path)
                target = td_path / "home_target"
                target.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    ["git", "-C", str(target), "init", "-q"], env=env, check=True
                )
                subprocess.run(
                    ["git", "-C", str(target), "config", "user.email", "t@e.com"],
                    env=env,
                    check=True,
                )
                subprocess.run(
                    ["git", "-C", str(target), "config", "user.name", "Tester"],
                    env=env,
                    check=True,
                )
                (target / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
                (target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
                (target / ".aw" / ".gitignore").write_text(
                    "/config/local.json\n/state/\n/records/\n", encoding="utf-8"
                )
                (target / ".aw" / "config" / "project.json").write_text(
                    json.dumps(
                        {
                            "schema_version": 2,
                            "metadata_schema": 2,
                            "delivery_mode": "tracked",
                            "records_backend": "home",
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
                _commit_in_repo(
                    target,
                    ["app.py", ".aw/.gitignore", ".aw/config/project.json"],
                    "init home target",
                    env,
                )
                with _patched_env(env):
                    project_registry.register_or_update_project(
                        str(target), env["AW_HOME"]
                    )
                    project_context._RESOLVE_CTX_CACHE.clear()
                    project_context._resolve_stored_physical_classes_cached.cache_clear()
                    records_root = project_context.project_records_dir(target)

            with _patched_env(env):
                id6 = "unt002"
                plan_name = f"20261124-unt-01-{id6}-hand-edit.ipd.md"
                plan_rel = f"plans/pending/{plan_name}"
                plan_src = records_root / plan_rel
                plan_src.parent.mkdir(parents=True, exist_ok=True)
                raw_body = _conforming_plan_text(
                    id6=id6, setid="unt", status="approved", performed=True
                )
                body = raw_body[raw_body.find("# IPD:") :]
                meta_ctx = artifact_meta.legacy_context(target)
                artifact_meta.create(
                    id6,
                    "ipd",
                    {
                        "status": "approved",
                        "title": "Hand edit test",
                        "plan_role": "child",
                        "set": "unt",
                        "order": 1,
                        "work_kind": "chore",
                        "priority": "medium",
                        "scope_paths": "app.py",
                        "item_dependencies": "none",
                        "author": "tester",
                        "highest_e_allocated": "01",
                        "approval": "2026-11-24, recorded via aw ipd set: approved",
                        "readiness": "go-pending-approval",
                    },
                    body,
                    destination=plan_rel,
                    project_context=meta_ctx,
                    actor={"tool": "test"},
                    message="created.",
                )
                artifact_meta.append(
                    id6,
                    [
                        {
                            "op": "review",
                            "review_kind": "gate",
                            "reviewer": "test",
                            "round": 1,
                            "verdict": "APPROVE",
                            "readiness": "go-pending-approval",
                            "message": "APPROVED",
                        }
                    ],
                    project_context=meta_ctx,
                    actor={"tool": "test"},
                )
                if backend == "companion":
                    _commit_in_repo(
                        companion,
                        [f"records/{plan_rel}", f"records/meta/{id6}.jsonl"],
                        "add approved plan unt002",
                        env,
                    )

                run_dir = records_root / "runs" / f"run-unt-{backend}-{mode}"
                run_dir.mkdir(parents=True, exist_ok=True)
                item: dict[str, Any] = {
                    "position": 1,
                    "id6": id6,
                    "setid": "unt",
                    "action": "execute",
                    "configured_file": f".aw/records/{plan_rel}",
                    "status": "queued",
                    "attempts": [],
                }
                state: dict[str, Any] = {
                    "run_id": run_dir.name,
                    "repo": str(target),
                    "queue": [item],
                    "options": {
                        "isolate_worktree": True,
                        "self_finalize": True,
                        "retry_budget": 1,
                    },
                }

                def _fake_worker(
                    _prompt_path: Path,
                    work_dir: Path | None,
                    _tracker: object,
                    _plan_path: Path,
                    _attempt_no: int,
                    _session_id: str | None,
                    _use_continue: bool,
                ) -> tuple[int, str | None, Path, list[str]]:
                    assert work_dir is not None
                    wt = Path(work_dir)
                    # Leave target-repo git HEAD untouched (lane_base == lane_head)
                    staged = wt / ".aw" / "records" / plan_rel
                    assert staged.is_file()
                    assert ipd_lifecycle.receipt_path_for(target, id6).is_file()
                    if mode == "move-to-executed":
                        dest = wt / ".aw" / "records" / "plans" / "executed" / plan_name
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        staged.rename(dest)
                    elif mode == "frontmatter-done":
                        txt = staged.read_text(encoding="utf-8")
                        staged.write_text(
                            txt.replace("status: approved", "status: done", 1),
                            encoding="utf-8",
                        )
                    elif mode == "meta-log-executed":
                        lane_ctx = status_set._meta_context_for_record_path(wt, staged)
                        artifact_meta.append(
                            id6,
                            [
                                {
                                    "op": "transition",
                                    "from": "approved",
                                    "to": "executed",
                                    "message": "hand edit",
                                },
                                {
                                    "op": "finalize",
                                    "changed_paths": [],
                                    "scope_result": "within",
                                    "out_of_scope_paths": [],
                                    "widened_paths": [],
                                    "items": [],
                                    "turns": [],
                                },
                                {
                                    "op": "unset",
                                    "fields": ["approval"],
                                },
                            ],
                            project_context=lane_ctx,
                            actor={"tool": "test"},
                        )
                    log_p = run_dir / f"{id6}.log"
                    log_p.write_text("worker ran\n", encoding="utf-8")
                    return 0, "sess-unt", log_p, ["fake-host"]

                runner_shared.execute_item_core(
                    run_dir,
                    state,
                    item,
                    recovery=False,
                    host_labels=runner_shared.OC_HOST_LABELS,
                    spawn_executor=_fake_worker,
                    spawn_verifier=_fake_worker,
                    raw_launcher=lambda *_a, **_kw: (
                        0,
                        None,
                        run_dir / "raw.log",
                        [],
                    ),
                    run_suite_check=lambda _p, _l: None,
                    process_backlog_close=lambda *_a, **_kw: None,
                    driver_module=oc_runipd,
                )

                refusal = item.get("refusal") or {}
                self.assertEqual(
                    refusal.get("code"),
                    runner_shared.UNTOOLED_STATUS_REFUSAL_CODE,
                    item,
                )
                self.assertEqual(item.get("status"), "queued")
                self.assertTrue(item.get("recovery_next"))
                self.assertFalse(
                    (records_root / "plans" / "executed" / plan_name).exists()
                )

    def test_untooled_companion_hand_move_to_executed_zero_commits_refused(
        self,
    ) -> None:
        self._run_untooled_lane_case("companion", "move-to-executed")

    def test_untooled_companion_frontmatter_done_zero_commits_refused(self) -> None:
        self._run_untooled_lane_case("companion", "frontmatter-done")

    def test_untooled_companion_meta_log_executed_zero_commits_refused(self) -> None:
        self._run_untooled_lane_case("companion", "meta-log-executed")

    def test_untooled_home_hand_move_to_executed_zero_commits_refused(self) -> None:
        self._run_untooled_lane_case("home", "move-to-executed")

    def test_untooled_home_meta_log_executed_zero_commits_refused(self) -> None:
        self._run_untooled_lane_case("home", "meta-log-executed")


if __name__ == "__main__":
    unittest.main()
