"""Tests for freeze-time whole-run refusal gate (spec 52zoy-zeg35 1.3, 1.4, 1.7; plan 43dok-caf63).

Validates:
E-07 / V-07: The three refusal classes (5.1 undetermined, 5.2 malformed, 5.3 unsatisfiable dep)
             and the two preserved-behavior cases (5.3a failure cascade and in-batch proceed).
E-08 / V-08: The three predicate-boundary cases (a, b, c) and review-consumer relaxation.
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
from typing import Any
from unittest import mock

from agent_workflows import host_sandbox_profile, runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from tests import support
from tests.record_builder import RecordBuilder

BOTH_HOSTS = (
    ("oc", oc_runipd, "run_opencode"),
    ("agy", agy_runipd, "run_agy_turn"),
)

_GIT_TRANSIENT_IGNORE = shutil.ignore_patterns(
    "maintenance.lock", "gc.pid", "auto-gc.pid"
)
_FREEZE_REFUSAL_BASE_TEMPLATE: Path | None = None
_ORIG_DETECT_HOST_CAPABILITIES = host_sandbox_profile.detect_host_capabilities
_WORKER_HOST_CAPABILITIES_CACHE: dict[
    tuple[str, str | None], host_sandbox_profile.HostSandboxCapabilities
] = {}


def _reset_freeze_refusal_base_template() -> None:
    global _FREEZE_REFUSAL_BASE_TEMPLATE
    _FREEZE_REFUSAL_BASE_TEMPLATE = None


def _cached_detect_host_capabilities(
    host: str,
    platform_name: str | None = None,
    *,
    kiro_registry: Any = None,
    kiro_version_runner: Any = None,
    now: Any = None,
) -> host_sandbox_profile.HostSandboxCapabilities:
    """Memoize real OS sandbox capability probes once per worker, returning a fresh copy."""
    if kiro_registry is not None or kiro_version_runner is not None or now is not None:
        return _ORIG_DETECT_HOST_CAPABILITIES(
            host,
            platform_name,
            kiro_registry=kiro_registry,
            kiro_version_runner=kiro_version_runner,
            now=now,
        )
    key = (host, platform_name)
    cached = _WORKER_HOST_CAPABILITIES_CACHE.get(key)
    if cached is None:
        cached = _ORIG_DETECT_HOST_CAPABILITIES(host, platform_name)
        _WORKER_HOST_CAPABILITIES_CACHE[key] = cached
    return host_sandbox_profile.HostSandboxCapabilities.from_dict(cached.to_dict())


class _FreezeRefusalTestCase(unittest.TestCase):
    """Shared unittest base enabling in-process pinned CLI and cached worker probes."""

    def setUp(self) -> None:
        super().setUp()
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
        self.addCleanup(baseline_patcher.stop)

        hsp_caps_patcher = mock.patch.object(
            host_sandbox_profile,
            "detect_host_capabilities",
            _cached_detect_host_capabilities,
        )
        hsp_caps_patcher.start()
        self.addCleanup(hsp_caps_patcher.stop)

        oc_caps_patcher = mock.patch.object(
            oc_runipd,
            "detect_host_capabilities",
            _cached_detect_host_capabilities,
        )
        oc_caps_patcher.start()
        self.addCleanup(oc_caps_patcher.stop)

        inproc_cm = support.inproc_pinned_cli()
        inproc_cm.__enter__()
        self.addCleanup(inproc_cm.__exit__, None, None, None)


def _get_freeze_refusal_base_template() -> Path:
    """Build one worker-cached committed base repo on clone_template_git_repo."""
    global _FREEZE_REFUSAL_BASE_TEMPLATE
    if (
        _FREEZE_REFUSAL_BASE_TEMPLATE is not None
        and (_FREEZE_REFUSAL_BASE_TEMPLATE / ".git").is_dir()
    ):
        return _FREEZE_REFUSAL_BASE_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-freeze-refusal-tpl-"))
    support.register_process_tempdir(
        tmp_root, reset=_reset_freeze_refusal_base_template
    )
    tpl = support.clone_template_git_repo(tmp_root / "repo", with_commit=False)
    (tpl / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    for d in (
        tpl / ".aw" / "records" / "plans" / "pending",
        tpl / ".aw" / "records" / "plans" / "executed",
        tpl / ".aw" / "records" / "specs" / "approved",
        tpl / ".aw" / "records" / "specs" / "draft",
        tpl / ".aw" / "records" / "specs" / "to-review",
        tpl / ".aw" / "records" / "specs" / "reviewed",
        tpl / ".aw" / "records" / "specs" / "implementing",
        tpl / ".aw" / "records" / "backlog" / "open",
    ):
        d.mkdir(parents=True, exist_ok=True)
    (tpl / "README.md").write_text("initial\n", encoding="utf-8")
    c_env = support.clean_git_env()
    subprocess.run(
        ["git", "add", "-A"], cwd=tpl, env=c_env, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "commit", "-qm", "initial"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    _FREEZE_REFUSAL_BASE_TEMPLATE = tpl
    return tpl


def _init_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        _get_freeze_refusal_base_template(),
        repo,
        symlinks=True,
        dirs_exist_ok=True,
        copy_function=shutil.copy,
        ignore=_GIT_TRANSIENT_IGNORE,
    )
    return repo


def _write_plan(
    repo: Path,
    id6: str,
    *,
    status: str = "approved",
    dependencies: list[str] | None = None,
    order: int = 1,
    setid: str = "demo",
    readiness: str | None = None,
    approval: str | None = None,
    raw_content: str | None = None,
) -> Path:
    if raw_content is not None:
        pending = repo / ".aw" / "records" / "plans" / "pending"
        plan_path = pending / f"20260927-{setid}-{order:02d}-{id6}-plan.ipd.md"
        plan_path.write_text(raw_content, encoding="utf-8")
        return plan_path

    # rdyreq (`75zux-dap64`, IPD-M113): a reviewed/ready-to-execute plan must carry `- Readiness:`, so a
    # gated status defaults to the review output, attested by a /plan-review history line (IPD-M107).
    gated = status in ("reviewed", "approved", "auto-approved")
    eff_readiness = (
        "go-pending-approval" if (readiness is None and gated) else readiness
    )
    if approval is None:
        eff_approval: str | None = "2026-09-27, test" if status == "approved" else None
    else:
        eff_approval = approval or None

    history = [
        f"- 2026-09-27 {status} (tester): {status if status != 'reviewed' else 'APPROVE'}"
    ]
    if gated:
        history.append("- 2026-09-27 /plan-review (tester): APPROVE")

    return Path(
        RecordBuilder(repo).plan(
            id6=id6,
            title=f"Plan {id6}",
            when="2026-09-27",
            set=setid,
            order=order,
            slug="plan",
            status=status,
            scope_paths="README.md, src/demo.txt",
            item_dependencies=", ".join(dependencies) if dependencies else "none",
            priority="medium",
            work_kind="feature",
            readiness=eff_readiness,
            approval=eff_approval,
            history=history,
            body=(
                f"## Goal\nGoal for {id6}.\n\n"
                "## Detailed Implementation Checklist (TODO)\n"
                "### Task group 1: work\n"
                "- [ ] E-01 Step 1\n"
                "  - Depends on: none\n"
                "  - Expected outcome: done\n"
                "  - Execution state: pending\n\n"
                "## Project conventions discovered (Step 0)\nNone.\n\n"
                "## Findings\nNone.\n\n"
                "## Proposed changes (ordered, validatable)\nNone.\n\n"
                "## Deferred / out of scope (with reason)\nNone.\n\n"
                "## Scope check\nNone.\n\n"
                "## Required tests / validation\nNone.\n\n"
                "## Spec / documentation sync\nNone.\n\n"
                "## Open questions\nNone.\n\n"
                "## Validation and cross-check (verify before reporting done)\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: done\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n"
                "- Size assessment: standard\n"
                "- Cohesion rationale: not required"
            ),
        )
    )


def _assert_no_durable_state(
    test_case: unittest.TestCase, repo: Path, valid_plan_path: Path
) -> None:
    # 1. Zero run directories created under state_root
    state_dir = runner_shared.state_root(repo)
    if state_dir.exists():
        run_dirs = [
            d for d in state_dir.iterdir() if d.is_dir() and d.name.startswith("run-")
        ]
        test_case.assertEqual(run_dirs, [], f"Expected no run dir, found: {run_dirs}")

    # 2. No lane worktrees created
    proc = subprocess.run(
        ["git", "worktree", "list", "--porcelain"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    worktree_lines = [
        line for line in proc.stdout.splitlines() if line.startswith("worktree ")
    ]
    test_case.assertEqual(
        len(worktree_lines),
        1,
        f"Expected exactly 1 worktree (main repo), found: {worktree_lines}",
    )

    # 3. Valid plan in the same selection did not run
    text = valid_plan_path.read_text(encoding="utf-8")
    test_case.assertIn("Execution state: pending", text)


class TestRefusalClassCases(_FreezeRefusalTestCase):
    """E-07 (1), (2), (3): The three freeze-time refusal classes on both hosts."""

    def test_5_1_undetermined_action_refuses_at_freeze(self):
        """5.1: an `implementing` spec (undetermined row) plus a valid plan refuses at freeze."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                val_plan = _write_plan(repo, "val001", status="approved")
                RecordBuilder(repo).spec(
                    id6="spc001",
                    title="Spec spc001",
                    when="2026-09-27",
                    status="implementing",
                    slug="spec",
                    history=["- 2026-09-27 implementing (tester): set status"],
                    body="## 1. Overview\nOverview of spec spc001.",
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add artifacts"], cwd=repo, check=True
                )

                parser = module.build_parser()
                args = parser.parse_args(
                    [
                        "start",
                        "val001",
                        "spc001",
                        "--prepare-only",
                        "--repo",
                        str(repo),
                        "--allow-mixed",
                    ]
                )
                with self.assertRaises(runner_shared.DriverError) as cm:
                    module.initialize_run(args)

                exc_msg = str(cm.exception)
                self.assertIn("[RUN-UNDETERMINED-ACTION]", exc_msg)
                self.assertIn("spec spc001", exc_msg)
                self.assertIn(
                    "has status implementing, for which no action is defined", exc_msg
                )
                self.assertIn(
                    "No work started, and nothing durable was created.", exc_msg
                )

                _assert_no_durable_state(self, repo, val_plan)

    def test_5_2_malformed_plan_refuses_at_freeze(self):
        """5.2: a malformed plan plus a valid plan refuses at freeze."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                val_plan = _write_plan(repo, "val001", status="approved")
                RecordBuilder(repo).plan(
                    title="Bad plan",
                    when="2026-09-27",
                    set="demo",
                    order=2,
                    slug="bad-plan",
                    status="approved",
                    id6="bad001",
                    scope_paths="TODO",
                    approval="2026-09-27, test",
                    readiness="go-pending-approval",
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add artifacts"], cwd=repo, check=True
                )

                parser = module.build_parser()
                args = parser.parse_args(
                    ["start", "val001", "bad001", "--prepare-only", "--repo", str(repo)]
                )
                with self.assertRaises(runner_shared.DriverError) as cm:
                    module.initialize_run(args)

                exc_msg = str(cm.exception)
                self.assertIn("[RUN-STRUCTURE-PREFLIGHT]", exc_msg)
                self.assertIn("bad001", exc_msg)
                self.assertIn(
                    "No work started, and nothing durable was created.", exc_msg
                )

                _assert_no_durable_state(self, repo, val_plan)

    def test_5_2_malformed_spec_refuses_at_freeze(self):
        """5.2: a malformed spec plus a valid plan refuses at freeze (proves severity != 'info' fires, F-8)."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                val_plan = _write_plan(repo, "val001", status="approved")
                RecordBuilder(repo).spec(
                    id6="badspc",
                    title="Malformed spec badspc",
                    when="2026-09-27",
                    status="to-review",
                    slug="spec",
                    raw_fields={"priority": "bogus"},
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add artifacts"], cwd=repo, check=True
                )

                parser = module.build_parser()
                args = parser.parse_args(
                    [
                        "start",
                        "val001",
                        "badspc",
                        "--prepare-only",
                        "--repo",
                        str(repo),
                        "--allow-mixed",
                    ]
                )
                with self.assertRaises(runner_shared.DriverError) as cm:
                    module.initialize_run(args)

                exc_msg = str(cm.exception)
                self.assertIn("[RUN-STRUCTURE-PREFLIGHT]", exc_msg)
                self.assertIn("spec badspc", exc_msg)
                self.assertIn("spec.priority-invalid", exc_msg)
                self.assertIn(
                    "No work started, and nothing durable was created.", exc_msg
                )

                _assert_no_durable_state(self, repo, val_plan)

    def test_5_2_malformed_backlog_item_refuses_at_freeze(self):
        """5.2: a malformed backlog item plus a valid plan refuses at freeze (proves severity != 'info' fires, F-8)."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                val_plan = _write_plan(repo, "val001", status="approved")
                RecordBuilder(repo).backlog(
                    id6="badbkg",
                    status="open",
                    when="2026-09-27",
                    set="demo",
                    slug="item",
                    raw_fields={"priority": None},
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add artifacts"], cwd=repo, check=True
                )

                parser = module.build_parser()
                args = parser.parse_args(
                    [
                        "start",
                        "val001",
                        "badbkg",
                        "--prepare-only",
                        "--repo",
                        str(repo),
                        "--allow-mixed",
                    ]
                )
                with self.assertRaises(runner_shared.DriverError) as cm:
                    module.initialize_run(args)

                exc_msg = str(cm.exception)
                self.assertIn("[RUN-STRUCTURE-PREFLIGHT]", exc_msg)
                self.assertIn("backlog badbkg", exc_msg)
                self.assertIn("backlog.priority-invalid", exc_msg)
                self.assertIn(
                    "No work started, and nothing durable was created.", exc_msg
                )

                _assert_no_durable_state(self, repo, val_plan)

    def test_5_3_unsatisfiable_dependency_refuses_at_freeze(self):
        """5.3: `efg456` + `ind789` refuses naming `executed:abc123` when abc123 is absent from run and not executed on disk."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                _write_plan(repo, "abc123", status="approved", order=1)
                _write_plan(
                    repo,
                    "efg456",
                    status="approved",
                    dependencies=["executed:abc123"],
                    order=2,
                )
                ind_plan = _write_plan(repo, "ind789", status="approved", order=3)
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add artifacts"], cwd=repo, check=True
                )

                parser = module.build_parser()
                args = parser.parse_args(
                    ["start", "efg456", "ind789", "--prepare-only", "--repo", str(repo)]
                )
                with self.assertRaises(runner_shared.DriverError) as cm:
                    module.initialize_run(args)

                exc_msg = str(cm.exception)
                self.assertIn("[RUN-DEPENDENCY-UNSATISFIABLE]", exc_msg)
                self.assertIn("efg456 requires executed:abc123", exc_msg)
                self.assertIn("abc123 is approved and is not in this run", exc_msg)
                self.assertIn(
                    "No work started, and nothing durable was created.", exc_msg
                )

                _assert_no_durable_state(self, repo, ind_plan)


class TestPreservedBehaviorCases(_FreezeRefusalTestCase):
    """E-07 (4), (5): The two preserved-behavior cases on both hosts."""

    def test_5_3a_in_run_failure_cascades_fail_depend_and_independent_item_completes(
        self,
    ):
        """5.3a: abc123, efg456, ind789 all in batch; abc123 fails, efg456 ends fail-depend, ind789 completes."""
        for host, module, launcher_attr in BOTH_HOSTS:
            with self.subTest(host=host), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                _write_plan(repo, "abc123", status="approved", order=1)
                _write_plan(
                    repo,
                    "efg456",
                    status="approved",
                    dependencies=["executed:abc123"],
                    order=2,
                )
                _write_plan(repo, "ind789", status="approved", order=3)
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add plans"], cwd=repo, check=True
                )

                def make_fake_run():
                    def fake_run(*args, **kwargs):
                        rd = args[1]
                        itm = args[2]
                        work_dir = kwargs.get("work_dir") or repo
                        if itm["id6"] == "abc123":
                            # Force abc123 host spawn to exit nonzero
                            return 1, None, str(rd / "log"), [host]
                        elif itm["id6"] == "ind789":
                            if (
                                kwargs.get("fresh_session")
                                or kwargs.get("log_suffix") == "verify"
                            ):
                                (
                                    rd
                                    / "outcomes"
                                    / f"{itm['position']:02d}-{itm['id6']}-verification.json"
                                ).write_text(
                                    json.dumps(
                                        {
                                            "verdict": "VERIFIED",
                                            "tests_run": ["pytest tests/"],
                                        }
                                    ),
                                    encoding="utf-8",
                                )
                                return 0, "vses", str(rd / "vlog"), [host]
                            wt = Path(work_dir)
                            (wt / "src").mkdir(parents=True, exist_ok=True)
                            (wt / "src" / "demo.txt").write_text(
                                "demo\n", encoding="utf-8"
                            )
                            pfile = next(
                                wt.glob(".aw/records/plans/pending/*ind789*.ipd.md")
                            )
                            txt = pfile.read_text(encoding="utf-8")
                            txt = txt.replace(
                                "Execution state: pending", "Execution state: performed"
                            )
                            txt = txt.replace("- [ ] E-01", "- [x] E-01")
                            txt = txt.replace("Result: pending", "Result: pass")
                            txt = txt.replace("- [ ] V-01", "- [x] V-01")
                            txt = txt.replace(
                                "Observed evidence:", "Observed evidence: observed pass"
                            )
                            pfile.write_text(txt, encoding="utf-8")
                            subprocess.run(
                                ["git", "add", "src/demo.txt", str(pfile)],
                                cwd=wt,
                                check=True,
                            )
                            subprocess.run(
                                ["git", "commit", "-qm", "complete ind789"],
                                cwd=wt,
                                check=True,
                            )
                            (
                                rd
                                / "outcomes"
                                / f"{itm['position']:02d}-{itm['id6']}.json"
                            ).write_text(
                                json.dumps(
                                    {
                                        "disposition": "executed",
                                        "pushed": False,
                                        "defect_report": {
                                            "state": "none-found",
                                            "findings": [],
                                        },
                                    }
                                ),
                                encoding="utf-8",
                            )
                            return 0, "ses-ind", str(rd / "log"), [host]
                        return 0, "ses", str(rd / "log"), [host]

                    return fake_run

                with (
                    support.coordinator_role(),
                    mock.patch.object(module, launcher_attr, make_fake_run()),
                    mock.patch(
                        "agent_workflows.runner_shared.run_suite_check",
                        return_value=(True, "1 passed"),
                    ),
                ):
                    module.main(
                        [
                            "start",
                            "abc123",
                            "efg456",
                            "ind789",
                            "--repo",
                            str(repo),
                            "--unattended",
                            "--validate",
                            "--quiet",
                        ]
                    )

                runs = list((runner_shared.state_root(repo)).glob("run-*"))
                self.assertEqual(len(runs), 1)
                st = runner_shared.load_state(runs[0])
                statuses = {itm["id6"]: itm["status"] for itm in st["queue"]}
                self.assertIn("fail", statuses["abc123"])
                self.assertEqual(statuses["efg456"], "fail-depend")
                self.assertEqual(statuses["ind789"], "executed")

    def test_5_in_batch_proceeds_with_dependency_ordered_first(self):
        """5: `efg456` + `abc123` in batch proceeds at freeze with `abc123` ordered first."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                _write_plan(repo, "abc123", status="approved", order=1)
                _write_plan(
                    repo,
                    "efg456",
                    status="approved",
                    dependencies=["executed:abc123"],
                    order=2,
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add plans"], cwd=repo, check=True
                )

                parser = module.build_parser()
                # Pass efg456 before abc123 in command line
                args = parser.parse_args(
                    ["start", "efg456", "abc123", "--prepare-only", "--repo", str(repo)]
                )
                run_dir = module.initialize_run(args)
                self.assertTrue(run_dir.exists())

                st = runner_shared.load_state(run_dir)
                executed_order = st.get("run_order", {}).get("executed", [])
                self.assertEqual(executed_order, ["abc123", "efg456"])


class TestPredicateBoundaryCases(_FreezeRefusalTestCase):
    """E-08: The three predicate-boundary cases (a, b, c) and review-consumer relaxation."""

    def test_boundary_a_in_batch_execute_target_frozen_in_terminal_status_refuses(self):
        """(a): in-batch execute-action target frozen in terminal status (reviewed) is refused at freeze."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                # abc123 has Status: reviewed and Readiness: go-pending-approval, so action is execute,
                # but without --full-auto initial queue status is 'reviewed' (needs_input=True)
                _write_plan(
                    repo,
                    "abc123",
                    status="reviewed",
                    readiness="go-pending-approval",
                    order=1,
                )
                _write_plan(
                    repo,
                    "efg456",
                    status="approved",
                    dependencies=["executed:abc123"],
                    order=2,
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add plans"], cwd=repo, check=True
                )

                parser = module.build_parser()
                args = parser.parse_args(
                    ["start", "abc123", "efg456", "--prepare-only", "--repo", str(repo)]
                )
                with self.assertRaises(runner_shared.DriverError) as cm:
                    module.initialize_run(args)

                exc_msg = str(cm.exception)
                self.assertIn("[RUN-DEPENDENCY-UNSATISFIABLE]", exc_msg)
                self.assertIn("efg456 requires executed:abc123", exc_msg)
                self.assertIn(
                    "is frozen in status 'reviewed' awaiting approval and will not be dispatched",
                    exc_msg,
                )

    def test_boundary_b_in_batch_execute_target_promoted_under_full_auto_admits(self):
        """(b): the same selection with --full-auto promotes target to auto-approved and admits at freeze."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                _write_plan(
                    repo,
                    "abc123",
                    status="reviewed",
                    readiness="go-pending-approval",
                    order=1,
                )
                _write_plan(
                    repo,
                    "efg456",
                    status="approved",
                    dependencies=["executed:abc123"],
                    order=2,
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add plans"], cwd=repo, check=True
                )

                parser = module.build_parser()
                args = parser.parse_args(
                    [
                        "start",
                        "abc123",
                        "efg456",
                        "--prepare-only",
                        "--repo",
                        str(repo),
                        "--full-auto",
                    ]
                )
                run_dir = module.initialize_run(args)
                self.assertTrue(run_dir.exists())

                st = runner_shared.load_state(run_dir)
                queue = st["queue"]
                self.assertEqual(len(queue), 2)
                self.assertEqual(queue[0]["id6"], "abc123")
                self.assertEqual(queue[0]["status"], "queued")
                self.assertEqual(queue[0]["initial_status"], "auto-approved")

    def test_boundary_c_in_batch_to_review_target_under_decision_a(self):
        """(c): an in-batch to-review target of an executed: edge behaves per Decision (A).

        Decision (A) treats a review-action in-batch target as satisfiable only under --full-auto,
        refusing otherwise. Motivated by live corpus edges: 27def-mim45 -> executed:43dok-caf63,
        85niz-xez46 -> executed:27def-mim45, and 25map-kup37 -> executed:85niz-xez46.
        """
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                # Target abc123 is to-review (action: review)
                _write_plan(repo, "abc123", status="to-review", order=1)
                # Dependent efg456 is approved (action: execute), requiring executed:abc123
                _write_plan(
                    repo,
                    "efg456",
                    status="approved",
                    dependencies=["executed:abc123"],
                    order=2,
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add plans"], cwd=repo, check=True
                )

                parser = module.build_parser()

                # Without --full-auto -> REFUSED
                args_no_auto = parser.parse_args(
                    ["start", "abc123", "efg456", "--prepare-only", "--repo", str(repo)]
                )
                with self.assertRaises(runner_shared.DriverError) as cm:
                    module.initialize_run(args_no_auto)

                exc_msg = str(cm.exception)
                self.assertIn("[RUN-DEPENDENCY-UNSATISFIABLE]", exc_msg)
                self.assertIn("efg456 requires executed:abc123", exc_msg)
                self.assertIn(
                    "is queued for review only and this run is not --full-auto", exc_msg
                )

                # With --full-auto -> ADMITTED
                args_auto = parser.parse_args(
                    [
                        "start",
                        "abc123",
                        "efg456",
                        "--prepare-only",
                        "--repo",
                        str(repo),
                        "--full-auto",
                    ]
                )
                run_dir = module.initialize_run(args_auto)
                self.assertTrue(run_dir.exists())

    def test_review_consumer_relaxation_admitted(self):
        """Review consumer relaxation: efg456 at to-review consuming executed:abc123 with abc123 at to-review is admitted."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                _write_plan(repo, "abc123", status="to-review", order=1)
                _write_plan(
                    repo,
                    "efg456",
                    status="to-review",
                    dependencies=["executed:abc123"],
                    order=2,
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add plans"], cwd=repo, check=True
                )

                parser = module.build_parser()
                args = parser.parse_args(
                    ["start", "abc123", "efg456", "--prepare-only", "--repo", str(repo)]
                )
                run_dir = module.initialize_run(args)
                self.assertTrue(run_dir.exists())

    def test_review_consumer_relaxation_admitted_for_state_spec_edge(self):
        """Review consumer relaxation: efg456 at to-review consuming state:spec:approved:spc001 with spc001 at to-review is admitted."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                RecordBuilder(repo).spec(
                    id6="spc001",
                    title="Spec spc001",
                    when="2026-09-27",
                    status="to-review",
                    slug="spec",
                    history=["- 2026-09-27 to-review (tester): set status"],
                    body="## 1. Overview\nOverview of spec spc001.",
                )
                _write_plan(
                    repo,
                    "efg456",
                    status="to-review",
                    dependencies=["state:spec:approved:spc001"],
                    order=1,
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add spec and plan"], cwd=repo, check=True
                )

                parser = module.build_parser()
                args = parser.parse_args(
                    ["start", "efg456", "--prepare-only", "--repo", str(repo)]
                )
                run_dir = module.initialize_run(args)
                self.assertTrue(run_dir.exists())

    def test_execute_consumer_refuses_unsatisfied_state_spec_edge(self):
        """Execute consumer: efg456 at approved consuming state:spec:approved:spc001 with spc001 at to-review refuses."""
        for label, module, _ in BOTH_HOSTS:
            with self.subTest(host=label), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                RecordBuilder(repo).spec(
                    id6="spc001",
                    title="Spec spc001",
                    when="2026-09-27",
                    status="to-review",
                    slug="spec",
                    history=["- 2026-09-27 to-review (tester): set status"],
                    body="## 1. Overview\nOverview of spec spc001.",
                )
                _write_plan(
                    repo,
                    "efg456",
                    status="approved",
                    dependencies=["state:spec:approved:spc001"],
                    order=1,
                )
                subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", "add spec and plan"], cwd=repo, check=True
                )

                parser = module.build_parser()
                args = parser.parse_args(
                    ["start", "efg456", "--prepare-only", "--repo", str(repo)]
                )
                with self.assertRaises(runner_shared.DriverError) as cm:
                    module.initialize_run(args)
                exc_msg = str(cm.exception)
                self.assertIn("[RUN-DEPENDENCY-UNSATISFIABLE]", exc_msg)
                self.assertIn("efg456 requires state:spec:approved:spc001", exc_msg)
                self.assertIn("spc001 is to-review", exc_msg)
                self.assertIn("needs exactly 'approved'", exc_msg)


class TestFreezeRefusalColorStyling(_FreezeRefusalTestCase):
    """Verify that freeze-time refusals format id6 references in bold yellow when color is active."""

    def test_unsatisfiable_dependency_refusal_styles_id6_bold_yellow_when_color_active(
        self,
    ):
        queue = [
            {
                "id6": "76tix-qaq65",
                "artifact_type": "ipd",
                "status": "approved",
                "action": "execute",
                "dependencies": ["executed:78tem-cud62"],
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            with self.assertRaises(runner_shared.DriverError) as cm_colored:
                runner_shared.enforce_freeze_time_refusal(
                    queue, repo=repo, host="agy", color=True
                )
            msg_colored = str(cm_colored.exception)
            self.assertIn("[RUN-DEPENDENCY-UNSATISFIABLE]", msg_colored)
            self.assertIn(
                "\033[1;33m76tix-qaq65\033[0m requires executed:\033[1;36m78tem-cud62\033[0m",
                msg_colored,
            )
            self.assertIn("\033[1;36m78tem-cud62\033[0m is absent", msg_colored)
            self.assertIn("ipd \033[1;33m76tix-qaq65\033[0m at", msg_colored)
            self.assertIn("then: aw agy run \033[1;33m76tix-qaq65\033[0m", msg_colored)

            with self.assertRaises(runner_shared.DriverError) as cm_plain:
                runner_shared.enforce_freeze_time_refusal(
                    queue, repo=repo, host="agy", color=False
                )
            msg_plain = str(cm_plain.exception)
            self.assertIn("76tix-qaq65 requires executed:78tem-cud62", msg_plain)
            self.assertIn("78tem-cud62 is absent", msg_plain)
            self.assertNotIn("\033[", msg_plain)

    def test_undetermined_action_styles_id6_bold_yellow_when_color_active(self):
        queue = [
            {
                "id6": "und123",
                "artifact_type": "ipd",
                "status": "draft",
                "action": "undetermined",
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            with self.assertRaises(runner_shared.DriverError) as cm:
                runner_shared.enforce_freeze_time_refusal(
                    queue, repo=repo, host="oc", color=True
                )
            msg = str(cm.exception)
            self.assertIn("[RUN-UNDETERMINED-ACTION]", msg)
            self.assertIn("ipd \033[1;33mund123\033[0m", msg)
            self.assertIn("then: aw oc run \033[1;33mund123\033[0m", msg)

    def test_structure_preflight_styles_id6_bold_yellow_when_color_active(self):
        queue = [
            {
                "id6": "notfnd",
                "artifact_type": "ipd",
                "status": "approved",
                "action": "execute",
                "configured_file": "missing.ipd.md",
            }
        ]
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            with self.assertRaises(runner_shared.DriverError) as cm:
                runner_shared.enforce_freeze_time_refusal(
                    queue, repo=repo, host="oc", color=True
                )
            msg = str(cm.exception)
            self.assertIn("[RUN-STRUCTURE-PREFLIGHT]", msg)
            self.assertIn("ipd \033[1;33mnotfnd\033[0m", msg)
            self.assertIn("run aw check all \033[1;33mnotfnd\033[0m", msg)
            self.assertIn("then: aw oc run \033[1;33mnotfnd\033[0m", msg)

    def test_structure_preflight_highlights_id6_inside_s408_and_omits_duplicate_remedy(
        self,
    ):
        from agent_workflows import ipd_lint, orchestrator_readiness

        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            plan = TestGroupedPreflightDiagnostics._write_orchestrator(
                repo, "orc63i", setid="demo", child_ids=["chd001"]
            )
            fake_readiness = orchestrator_readiness.ReviewReadiness(
                applies=True,
                ready=False,
                findings=(
                    orchestrator_readiness.Finding(
                        code=orchestrator_readiness.CODE_COVERAGE_STALE,
                        subject="orc63i",
                        detail="plan changed since the check on 2026-11-13 (fingerprint mismatch); run `aw ipd coverage orc63i`",
                        remedy=orchestrator_readiness.REMEDY_COVERAGE_RECORD,
                    ),
                ),
                id6="orc63i",
                setid="demo",
            )
            with mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ):
                merged = ipd_lint.lint_file(plan, checkpoint="pre-execution")
            s408_diags = [d for d in merged.diagnostics if d.code == "IPD-S408"]
            self.assertEqual(len(s408_diags), 1)
            self.assertNotIn(
                "remedy: run `aw ipd coverage <id6>`", s408_diags[0].message
            )
            self.assertIn("run `aw ipd coverage orc63i`", s408_diags[0].message)

            queue = [
                {
                    "id6": "orc63i",
                    "artifact_type": "ipd",
                    "status": "approved",
                    "action": "orchestrate",
                    "configured_file": str(plan.relative_to(repo)),
                }
            ]
            with mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ):
                with self.assertRaises(runner_shared.DriverError) as cm:
                    runner_shared.enforce_freeze_time_refusal(
                        queue, repo=repo, host="agy", color=True
                    )
            msg = str(cm.exception)
            self.assertIn("[RUN-STRUCTURE-PREFLIGHT]", msg)
            self.assertIn("ipd \033[1;33morc63i\033[0m", msg)
            self.assertIn("coverage-record-stale (\033[1;33morc63i\033[0m)", msg)
            self.assertIn("aw ipd coverage \033[1;33morc63i\033[0m", msg)
            self.assertNotIn("remedy: run `aw ipd coverage <id6>`", msg)
            self.assertIn("run aw check plans \033[1;33morc63i\033[0m", msg)
            self.assertIn("then: aw agy run \033[1;33morc63i\033[0m", msg)

    def test_initialize_run_uses_color_override_not_raw_false_default(self):
        """Regression: default args.color=False must not disable TTY color on freeze-time refusal."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            RecordBuilder(repo).plan(
                title="Bad plan",
                when="2026-09-27",
                set="demo",
                order=1,
                slug="plan",
                status="approved",
                id6="clr001",
                scope_paths="TODO",
                approval="2026-09-27, test",
                readiness="go-pending-approval",
            )
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "add bad plan"], cwd=repo, check=True
            )

            parser = agy_runipd.build_parser()
            args = parser.parse_args(
                ["start", "clr001", "--prepare-only", "--repo", str(repo)]
            )
            # Mirror cli.py's --color / --no-color store_true defaults (both False when omitted).
            args.color = False
            args.no_color = False
            with mock.patch(
                "agent_workflows.runner_shared.should_color", return_value=True
            ):
                with self.assertRaises(runner_shared.DriverError) as cm:
                    agy_runipd.initialize_run(args)
            self.assertIn("ipd \033[1;33mclr001\033[0m", str(cm.exception))

    def test_review_action_accepts_external_auto_approved_dependency(self):
        """Regression: review preflight accepts an external auto-approved dependency, while execute refuses it."""
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            _write_plan(
                repo,
                "depaa1",
                status="auto-approved",
                order=1,
            )
            consumer_path = _write_plan(
                repo,
                "rev001",
                status="to-review",
                dependencies=["executed:depaa1"],
                order=2,
            )
            exec_consumer_path = _write_plan(
                repo,
                "exe001",
                status="approved",
                dependencies=["executed:depaa1"],
                order=3,
            )
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", "add auto-approved dep and consumers"],
                cwd=repo,
                check=True,
            )

            review_queue = [
                {
                    "id6": "rev001",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "to-review",
                    "action": "review",
                    "dependencies": ["executed:depaa1"],
                    "configured_file": str(consumer_path.relative_to(repo)),
                }
            ]
            # Must not raise DriverError: an auto-approved prerequisite satisfies a review consumer.
            runner_shared.enforce_freeze_time_refusal(
                review_queue, repo=repo, host="agy", color=False
            )

            exec_queue = [
                {
                    "id6": "exe001",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "dependencies": ["executed:depaa1"],
                    "configured_file": str(exec_consumer_path.relative_to(repo)),
                }
            ]
            with self.assertRaises(runner_shared.DriverError) as cm:
                runner_shared.enforce_freeze_time_refusal(
                    exec_queue, repo=repo, host="agy", color=False
                )
            msg = str(cm.exception)
            self.assertIn("[RUN-DEPENDENCY-UNSATISFIABLE]", msg)
            self.assertIn("exe001 requires executed:depaa1", msg)
            self.assertIn("depaa1 is auto-approved and is not in this run", msg)


class TestGroupedPreflightDiagnostics(_FreezeRefusalTestCase):
    """Behavioral tests for grouped IPD-M113 and collapsed IPD-S408 freeze-time preflight (IPD 45tiw-wus51 E-03, E-04)."""

    @staticmethod
    def _strip_readiness_line(path: Path) -> None:
        lines = [
            ln
            for ln in path.read_text(encoding="utf-8").splitlines()
            if not ln.startswith("- Readiness:")
        ]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        # Also remove readiness from the companion metadata log so log-format lint emits IPD-M113.
        parts = path.resolve().parts
        if "records" in parts:
            rec_idx = len(parts) - 1 - parts[::-1].index("records")
            records_root = Path(*parts[: rec_idx + 1])
            stem_parts = path.name.split("-")
            if len(stem_parts) >= 4:
                id6 = stem_parts[3]
                log_path = records_root / "meta" / f"{id6}.jsonl"
                if log_path.is_file():
                    kept: list[str] = []
                    for raw_ln in log_path.read_text(encoding="utf-8").splitlines():
                        if not raw_ln.strip():
                            continue
                        ev = json.loads(raw_ln)
                        if ev.get("op") == "review" and "readiness" in ev:
                            ev.pop("readiness", None)
                        fields = ev.get("fields")
                        if isinstance(fields, dict):
                            fields.pop("readiness", None)
                        kept.append(
                            json.dumps(ev, sort_keys=True, separators=(",", ":"))
                        )
                    log_path.write_text("\n".join(kept) + "\n", encoding="utf-8")

    @staticmethod
    def _write_orchestrator(
        repo: Path,
        id6: str,
        *,
        setid: str,
        child_ids: list[str],
        with_readiness: bool = True,
    ) -> Path:
        rows = "\n".join(
            f"| {i:02d} | {cid} | pending | .aw/records/plans/pending/20260927-{setid}-{i:02d}-{cid}-plan.ipd.md | none |"
            for i, cid in enumerate(child_ids, start=1)
        )
        e_items = "\n".join(
            f"- [ ] E-{i:02d} CONFIRM {cid} REACHED executed\n"
            "  - Depends on: none\n"
            "  - Expected outcome: done\n"
            "  - Execution state: pending"
            for i, cid in enumerate(child_ids, start=1)
        )
        v_items = "\n\n".join(
            f"- [ ] V-{i:02d} validates E-{i:02d}\n"
            "  - Required evidence: done\n"
            "  - Observed evidence:\n"
            "  - Result: pending"
            for i, _cid in enumerate(child_ids, start=1)
        )
        body = (
            f"## Goal\nOrchestrate {setid}.\n\n"
            f"## Detailed Implementation Checklist (TODO)\n{e_items}\n\n"
            f"## Child IPDs, sequence, and dependencies\n"
            f"| Order | Id | Status | Plan | Depends on |\n"
            f"|---|---|---|---|---|\n{rows}\n\n"
            "## Completion criteria (the whole Set is done only when)\n- None.\n\n"
            "## Cross-IPD validation\n- None.\n\n"
            "## Deferred / out of scope (with reason)\n- None.\n\n"
            "## Scope check\n- None.\n\n"
            "## Required tests / validation\n- None.\n\n"
            "## Open questions\n- None.\n\n"
            f"## Validation and cross-check (verify before reporting the Set complete)\n{v_items}\n\n"
            "## Approval and execution gate\n"
            "- Size assessment: standard\n"
            "- Cohesion rationale: not required"
        )
        p = Path(
            RecordBuilder(repo).plan(
                id6=id6,
                plan_role="orchestrator",
                title=f"Orchestrator {id6}",
                when="2026-09-27",
                set=setid,
                order=0,
                slug="orch",
                status="approved",
                scope_paths="none",
                item_dependencies="none",
                priority="medium",
                work_kind="feature",
                readiness="go-pending-approval" if with_readiness else None,
                approval="2026-09-27, test",
                highest_e_allocated=f"{len(child_ids):02d}",
                history=[
                    "- 2026-09-27 approved (tester): approved",
                    "- 2026-09-27 /plan-review (tester): APPROVE",
                ],
                raw_fields={"Concern": "Test.", "Scope": "Test."},
                body=body,
            )
        )
        from agent_workflows import coverage_record

        coverage_record.write(p, "pass", model="fixture", tool="test")
        return p

    def test_multi_plan_ipd_m113_grouped_including_mixed_case_status(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            p1 = _write_plan(repo, "m11301", status="approved", order=1, setid="m113s")
            p2 = _write_plan(repo, "m11302", status="approved", order=2, setid="m113s")
            p3 = _write_plan(repo, "m11303", status="approved", order=3, setid="m113s")
            for p in (p1, p2, p3):
                self._strip_readiness_line(p)
            # Queue carries mixed-case APPROVED for p2 to prove grouping normalizes (code, status.lower()).
            queue = [
                {
                    "id6": "m11301",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "configured_file": str(p1.relative_to(repo)),
                },
                {
                    "id6": "m11302",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "APPROVED",
                    "action": "execute",
                    "configured_file": str(p2.relative_to(repo)),
                },
                {
                    "id6": "m11303",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "configured_file": str(p3.relative_to(repo)),
                },
            ]
            for host in ("oc", "agy"):
                for color in (False, True):
                    with self.subTest(host=host, color=color):
                        with self.assertRaises(runner_shared.DriverError) as cm:
                            runner_shared.enforce_freeze_time_refusal(
                                queue, repo=repo, host=host, color=color
                            )
                        msg = str(cm.exception)
                        self.assertEqual(msg.count("[RUN-STRUCTURE-PREFLIGHT]"), 1)
                        self.assertIn(
                            "3 ipd plan(s) in status approved violate IPD-M113", msg
                        )
                        if color:
                            ids_csv = "\033[1;33mm11301\033[0m, \033[1;33mm11302\033[0m, \033[1;33mm11303\033[0m"
                            ids_cmd = "\033[1;33mm11301\033[0m \033[1;33mm11302\033[0m \033[1;33mm11303\033[0m"
                        else:
                            ids_csv = "m11301, m11302, m11303"
                            ids_cmd = "m11301 m11302 m11303"
                            self.assertNotIn("\033[", msg)
                        self.assertIn(f"Plans:   {ids_csv}", msg)
                        self.assertIn(
                            f'aw set plan to-review {ids_cmd} -m "needs /aw-plan-review before approval"',
                            msg,
                        )
                        self.assertIn(f"aw {host} review {ids_cmd}", msg)
                        self.assertNotIn("fix the issue above", msg)

    def test_single_plan_ipd_m113_emits_actionable_recovery_commands(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            p1 = _write_plan(repo, "sg1131", status="approved", order=1, setid="sg113")
            self._strip_readiness_line(p1)
            queue = [
                {
                    "id6": "sg1131",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "configured_file": str(p1.relative_to(repo)),
                }
            ]
            for host in ("oc", "agy"):
                for color in (False, True):
                    with self.subTest(host=host, color=color):
                        with self.assertRaises(runner_shared.DriverError) as cm:
                            runner_shared.enforce_freeze_time_refusal(
                                queue, repo=repo, host=host, color=color
                            )
                        msg = str(cm.exception)
                        self.assertEqual(msg.count("[RUN-STRUCTURE-PREFLIGHT]"), 1)
                        tok = "\033[1;33msg1131\033[0m" if color else "sg1131"
                        self.assertIn(f"ipd {tok} (", msg)
                        self.assertIn("violates IPD-M113:", msg)
                        self.assertIn(
                            f'aw set plan to-review {tok} -m "needs /aw-plan-review before approval"',
                            msg,
                        )
                        self.assertIn(f"aw {host} review {tok}", msg)
                        self.assertNotIn("fix the issue above", msg)

    def test_orchestrator_s408_child_lint_collapses_after_children_even_when_orch_first(
        self,
    ):
        from agent_workflows import orchestrator_readiness

        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = self._write_orchestrator(
                repo,
                "orc900",
                setid="clps1",
                child_ids=["chd901", "chd902"],
                with_readiness=False,
            )
            c1 = _write_plan(repo, "chd901", status="approved", order=1, setid="clps1")
            c2 = _write_plan(repo, "chd902", status="approved", order=2, setid="clps1")
            self._strip_readiness_line(c1)
            self._strip_readiness_line(c2)
            fake_readiness = orchestrator_readiness.ReviewReadiness(
                applies=True,
                ready=False,
                findings=(
                    orchestrator_readiness.Finding(
                        code=orchestrator_readiness.CODE_CHILD_LINT,
                        subject="chd901",
                        detail="child chd901 fails author lint: IPD-M113 missing Readiness",
                        remedy=orchestrator_readiness.REMEDY_CHILD_LINT,
                    ),
                    orchestrator_readiness.Finding(
                        code=orchestrator_readiness.CODE_CHILD_LINT,
                        subject="chd902",
                        detail="child chd902 fails author lint: IPD-M113 missing Readiness",
                        remedy=orchestrator_readiness.REMEDY_CHILD_LINT,
                    ),
                ),
                id6="orc900",
                setid="clps1",
            )
            # Place orchestrator FIRST in queue to verify collapsed summary still emits AFTER child findings.
            queue = [
                {
                    "id6": "orc900",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "orchestrate",
                    "configured_file": str(orch.relative_to(repo)),
                },
                {
                    "id6": "chd901",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "configured_file": str(c1.relative_to(repo)),
                },
                {
                    "id6": "chd902",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "configured_file": str(c2.relative_to(repo)),
                },
            ]
            for color in (False, True):
                with self.subTest(color=color):
                    with mock.patch(
                        "agent_workflows.orchestrator_readiness.review_readiness",
                        return_value=fake_readiness,
                    ):
                        with self.assertRaises(runner_shared.DriverError) as cm:
                            runner_shared.enforce_freeze_time_refusal(
                                queue, repo=repo, host="agy", color=color
                            )
                    msg = str(cm.exception)
                    # Exactly 2 blocks total: 1 grouped IPD-M113 + 1 collapsed IPD-S408
                    self.assertEqual(msg.count("[RUN-STRUCTURE-PREFLIGHT]"), 2)
                    m113_pos = msg.index("violate IPD-M113")
                    s408_pos = msg.index("violates IPD-S408:")
                    self.assertLess(m113_pos, s408_pos)
                    if color:
                        self.assertIn(
                            "child-lint-failing for 2 child plan(s) already reported above (\033[1;33mchd901\033[0m, \033[1;33mchd902\033[0m).",
                            msg,
                        )
                        self.assertIn(
                            "resolve the child plan findings above, then re-run: aw agy run \033[1;33morc900\033[0m",
                            msg,
                        )
                    else:
                        self.assertIn(
                            "child-lint-failing for 2 child plan(s) already reported above (chd901, chd902).",
                            msg,
                        )
                        self.assertIn(
                            "resolve the child plan findings above, then re-run: aw agy run orc900",
                            msg,
                        )

    def test_standalone_s408_preserved_for_coverage_stale_and_out_of_queue_child(self):
        from agent_workflows import orchestrator_readiness

        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = self._write_orchestrator(
                repo,
                "orc910",
                setid="stnd1",
                child_ids=["inq911", "out912"],
                with_readiness=True,
            )
            in_q = _write_plan(
                repo, "inq911", status="approved", order=1, setid="stnd1"
            )
            self._strip_readiness_line(in_q)
            fake_readiness = orchestrator_readiness.ReviewReadiness(
                applies=True,
                ready=False,
                findings=(
                    orchestrator_readiness.Finding(
                        code=orchestrator_readiness.CODE_COVERAGE_STALE,
                        subject="orc910",
                        detail="plan changed since check; run `aw ipd coverage orc910`",
                        remedy=orchestrator_readiness.REMEDY_COVERAGE_RECORD,
                    ),
                    orchestrator_readiness.Finding(
                        code=orchestrator_readiness.CODE_CHILD_LINT,
                        subject="out912",
                        detail="child out912 fails author lint: IPD-M113 missing Readiness",
                        remedy=orchestrator_readiness.REMEDY_CHILD_LINT,
                    ),
                    orchestrator_readiness.Finding(
                        code=orchestrator_readiness.CODE_CHILD_LINT,
                        subject="inq911",
                        detail="child inq911 fails author lint: IPD-M113 missing Readiness",
                        remedy=orchestrator_readiness.REMEDY_CHILD_LINT,
                    ),
                ),
                id6="orc910",
                setid="stnd1",
            )
            queue = [
                {
                    "id6": "orc910",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "orchestrate",
                    "configured_file": str(orch.relative_to(repo)),
                },
                {
                    "id6": "inq911",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "configured_file": str(in_q.relative_to(repo)),
                },
            ]
            with mock.patch(
                "agent_workflows.orchestrator_readiness.review_readiness",
                return_value=fake_readiness,
            ):
                with self.assertRaises(runner_shared.DriverError) as cm:
                    runner_shared.enforce_freeze_time_refusal(
                        queue, repo=repo, host="oc", color=False
                    )
            msg = str(cm.exception)
            # 4 blocks: standalone coverage-record-stale, standalone out912 child-lint-failing,
            # single inq911 IPD-M113, and collapsed IPD-S408 summary for inq911 last.
            self.assertEqual(msg.count("[RUN-STRUCTURE-PREFLIGHT]"), 4)
            self.assertIn("coverage-record-stale (orc910):", msg)
            self.assertIn("child-lint-failing (out912):", msg)
            self.assertIn(
                "child-lint-failing for 1 child plan(s) already reported above (inq911).",
                msg,
            )
            self.assertLess(
                msg.index("violates IPD-M113:"),
                msg.index("already reported above (inq911)"),
            )

    def test_other_identical_ipd_diagnostics_group_across_multiple_plans(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            p1 = _write_plan(repo, "grp801", status="approved", order=1, setid="grpd1")
            p2 = _write_plan(repo, "grp802", status="approved", order=2, setid="grpd1")
            for pid in ("grp801", "grp802"):
                log_path = repo / ".aw" / "records" / "meta" / f"{pid}.jsonl"
                kept: list[str] = []
                for raw_ln in log_path.read_text(encoding="utf-8").splitlines():
                    if not raw_ln.strip():
                        continue
                    ev = json.loads(raw_ln)
                    fields = ev.get("fields")
                    if isinstance(fields, dict):
                        fields.pop("priority", None)
                    kept.append(json.dumps(ev, sort_keys=True, separators=(",", ":")))
                log_path.write_text("\n".join(kept) + "\n", encoding="utf-8")
            queue = [
                {
                    "id6": "grp801",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "configured_file": str(p1.relative_to(repo)),
                },
                {
                    "id6": "grp802",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "configured_file": str(p2.relative_to(repo)),
                },
            ]
            with self.assertRaises(runner_shared.DriverError) as cm:
                runner_shared.enforce_freeze_time_refusal(
                    queue, repo=repo, host="oc", color=False
                )
            msg = str(cm.exception)
            self.assertEqual(msg.count("[RUN-STRUCTURE-PREFLIGHT]"), 1)
            self.assertIn("2 ipd plan(s) in status approved violate IPD-M110:", msg)
            self.assertIn("Plans:   grp801, grp802", msg)
            self.assertIn(
                "fix the issue above, run aw check plans grp801 grp802, then: aw oc run grp801 grp802",
                msg,
            )


class TestUnfinishedSetStaleCoverageDeferral(_FreezeRefusalTestCase):
    """Behavioral tests for unfinished-set CODE_COVERAGE_STALE deferral in enforce_freeze_time_refusal."""

    @staticmethod
    def _commit_all(repo: Path) -> None:
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-qm", "add fixtures"], cwd=repo, check=True)

    @staticmethod
    def _make_stale_orchestrator(
        repo: Path,
        id6: str,
        *,
        setid: str,
        child_ids: list[str],
    ) -> Path:
        orch = TestGroupedPreflightDiagnostics._write_orchestrator(
            repo, id6, setid=setid, child_ids=child_ids, with_readiness=True
        )
        # Mutate the child table after writing Coverage: pass so the coverage fingerprint is stale.
        text = orch.read_text(encoding="utf-8")
        orch.write_text(
            text.replace("| pending |", "| approved |"),
            encoding="utf-8",
        )
        return orch

    def test_unfinished_set_defers_stale_coverage_with_dispatchable_child_and_emits_stderr_notice(
        self,
    ):
        for color in (False, True):
            with self.subTest(color=color), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                orch = self._make_stale_orchestrator(
                    repo, "orc701", setid="defset", child_ids=["chd701"]
                )
                child = _write_plan(
                    repo, "chd701", status="approved", order=1, setid="defset"
                )
                self._commit_all(repo)
                queue = [
                    {
                        "id6": "orc701",
                        "artifact_type": "ipd",
                        "status": "queued",
                        "initial_status": "approved",
                        "action": "orchestrate",
                        "setid": "defset",
                        "configured_file": str(orch.relative_to(repo)),
                    },
                    {
                        "id6": "chd701",
                        "artifact_type": "ipd",
                        "status": "queued",
                        "initial_status": "approved",
                        "action": "execute",
                        "setid": "defset",
                        "configured_file": str(child.relative_to(repo)),
                    },
                ]
                buf = io.StringIO()
                with contextlib.redirect_stderr(buf):
                    runner_shared.enforce_freeze_time_refusal(
                        queue, repo=repo, host="oc", color=color
                    )
                err = buf.getvalue()
                lines = [ln for ln in err.splitlines() if ln.strip()]
                self.assertEqual(
                    len(lines), 1, f"Expected 1 stderr notice, got: {err!r}"
                )
                expected_orch = "\033[1;33morc701\033[0m" if color else "orc701"
                self.assertIn(
                    f"note: orchestrator {expected_orch} (set defset)", lines[0]
                )
                self.assertIn("has a stale coverage record", lines[0])
                self.assertIn("aw ipd coverage orc701", lines[0])

    def test_direct_stale_orchestrator_alone_still_refuses_with_s408(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = self._make_stale_orchestrator(
                repo, "orc702", setid="dirsq1", child_ids=["chd702"]
            )
            _write_plan(repo, "chd702", status="approved", order=1, setid="dirsq1")
            self._commit_all(repo)
            queue = [
                {
                    "id6": "orc702",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "orchestrate",
                    "setid": "dirsq1",
                    "configured_file": str(orch.relative_to(repo)),
                }
            ]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                with self.assertRaises(runner_shared.DriverError) as cm:
                    runner_shared.enforce_freeze_time_refusal(
                        queue, repo=repo, host="oc", color=False
                    )
            msg = str(cm.exception)
            self.assertIn("IPD-S408", msg)
            self.assertIn("coverage-record-stale", msg)
            self.assertEqual(buf.getvalue(), "")

    def test_ready_to_retire_set_with_all_executed_children_still_refuses_stale_coverage(
        self,
    ):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = self._make_stale_orchestrator(
                repo, "orc703", setid="rtrset", child_ids=["chd703"]
            )
            exec_child = Path(
                RecordBuilder(repo).plan(
                    disposition="executed",
                    id6="chd703",
                    title="Executed child chd703",
                    when="2026-09-27",
                    set="rtrset",
                    order=1,
                    slug="plan",
                    status="executed",
                    scope_paths="README.md",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="feature",
                    readiness="go-pending-approval",
                    approval="2026-09-27, test",
                    history=[
                        "- 2026-09-27 approved (tester): approved",
                        "- 2026-09-27 executed (tester): executed",
                    ],
                    body=(
                        "## Goal\nDone.\n\n"
                        "## Detailed Implementation Checklist (TODO)\n"
                        "- [x] E-01 Step 1\n"
                        "  - Depends on: none\n"
                        "  - Expected outcome: done\n"
                        "  - Execution state: performed\n\n"
                        "## Project conventions discovered (Step 0)\nNone.\n\n"
                        "## Findings\nNone.\n\n"
                        "## Proposed changes (ordered, validatable)\nNone.\n\n"
                        "## Deferred / out of scope (with reason)\nNone.\n\n"
                        "## Scope check\nNone.\n\n"
                        "## Required tests / validation\nNone.\n\n"
                        "## Spec / documentation sync\nNone.\n\n"
                        "## Open questions\nNone.\n\n"
                        "## Validation and cross-check (verify before reporting done)\n"
                        "- [x] V-01 validates E-01\n"
                        "  - Required evidence: done\n"
                        "  - Observed evidence: verified\n"
                        "  - Result: pass\n\n"
                        "## Approval and execution gate\n"
                        "- Size assessment: standard\n"
                        "- Cohesion rationale: not required"
                    ),
                )
            )
            self.assertTrue(
                runner_shared.evaluate_set_retirement(repo, "rtrset").eligible
            )
            self._commit_all(repo)
            # Even if the executed child is placed in the queue with action="execute",
            # retirement eligibility must keep CODE_COVERAGE_STALE as a hard refusal.
            queue = [
                {
                    "id6": "orc703",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "orchestrate",
                    "setid": "rtrset",
                    "configured_file": str(orch.relative_to(repo)),
                },
                {
                    "id6": "chd703",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "executed",
                    "action": "execute",
                    "setid": "rtrset",
                    "configured_file": str(exec_child.relative_to(repo)),
                },
            ]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                with self.assertRaises(runner_shared.DriverError) as cm:
                    runner_shared.enforce_freeze_time_refusal(
                        queue, repo=repo, host="oc", color=False
                    )
            msg = str(cm.exception)
            self.assertIn("IPD-S408", msg)
            self.assertIn("coverage-record-stale", msg)
            self.assertEqual(buf.getvalue(), "")

    def test_stale_orchestrator_with_only_frozen_reviewed_child_still_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = self._make_stale_orchestrator(
                repo, "orc704", setid="frzset", child_ids=["chd704"]
            )
            child = _write_plan(
                repo,
                "chd704",
                status="reviewed",
                readiness="go-pending-approval",
                order=1,
                setid="frzset",
            )
            self._commit_all(repo)
            queue = [
                {
                    "id6": "orc704",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "orchestrate",
                    "setid": "frzset",
                    "configured_file": str(orch.relative_to(repo)),
                },
                {
                    "id6": "chd704",
                    "artifact_type": "ipd",
                    "status": "reviewed",
                    "initial_status": "reviewed",
                    "needs_input": True,
                    "action": "execute",
                    "setid": "frzset",
                    "configured_file": str(child.relative_to(repo)),
                },
            ]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                with self.assertRaises(runner_shared.DriverError) as cm:
                    runner_shared.enforce_freeze_time_refusal(
                        queue, repo=repo, host="oc", color=False
                    )
            msg = str(cm.exception)
            self.assertIn("IPD-S408", msg)
            self.assertIn("coverage-record-stale", msg)
            self.assertEqual(buf.getvalue(), "")

    def test_non_stale_s408_findings_still_refuse_alongside_dispatchable_child(self):
        from agent_workflows import orchestrator_readiness

        cases = [
            (
                orchestrator_readiness.CODE_COVERAGE_ABSENT,
                "orc705",
                "plan has no coverage record (never checked); run `aw ipd coverage orc705`",
                orchestrator_readiness.REMEDY_COVERAGE_RECORD,
            ),
            (
                orchestrator_readiness.CODE_COVERAGE_FAIL,
                "orc705",
                "uncovered obligation: ship feature X",
                orchestrator_readiness.REMEDY_COVERAGE_FAIL,
            ),
            (
                orchestrator_readiness.CODE_ROW_NONCONFORMING,
                "E-01",
                "untyped prose item without CONFIRM",
                orchestrator_readiness.REMEDY_ROW_NONCONFORMING,
            ),
        ]
        for code, subject, detail, remedy in cases:
            with self.subTest(code=code), tempfile.TemporaryDirectory() as td:
                repo = _init_repo(Path(td))
                orch = TestGroupedPreflightDiagnostics._write_orchestrator(
                    repo, "orc705", setid="nstset", child_ids=["chd705"]
                )
                child = _write_plan(
                    repo, "chd705", status="approved", order=1, setid="nstset"
                )
                self._commit_all(repo)
                fake_readiness = orchestrator_readiness.ReviewReadiness(
                    applies=True,
                    ready=False,
                    findings=(
                        orchestrator_readiness.Finding(
                            code=code,
                            subject=subject,
                            detail=detail,
                            remedy=remedy,
                        ),
                    ),
                    id6="orc705",
                    setid="nstset",
                )
                queue = [
                    {
                        "id6": "orc705",
                        "artifact_type": "ipd",
                        "status": "queued",
                        "initial_status": "approved",
                        "action": "orchestrate",
                        "setid": "nstset",
                        "configured_file": str(orch.relative_to(repo)),
                    },
                    {
                        "id6": "chd705",
                        "artifact_type": "ipd",
                        "status": "queued",
                        "initial_status": "approved",
                        "action": "execute",
                        "setid": "nstset",
                        "configured_file": str(child.relative_to(repo)),
                    },
                ]
                buf = io.StringIO()
                with (
                    contextlib.redirect_stderr(buf),
                    mock.patch(
                        "agent_workflows.orchestrator_readiness.review_readiness",
                        return_value=fake_readiness,
                    ),
                ):
                    with self.assertRaises(runner_shared.DriverError) as cm:
                        runner_shared.enforce_freeze_time_refusal(
                            queue, repo=repo, host="oc", color=False
                        )
                msg = str(cm.exception)
                self.assertIn("IPD-S408", msg)
                self.assertIn(code, msg)
                self.assertEqual(buf.getvalue(), "")

    def test_stale_orchestrator_with_only_lint_failing_child_still_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _init_repo(Path(td))
            orch = self._make_stale_orchestrator(
                repo, "orc706", setid="badchd", child_ids=["chd706"]
            )
            child = _write_plan(
                repo, "chd706", status="approved", order=1, setid="badchd"
            )
            TestGroupedPreflightDiagnostics._strip_readiness_line(child)
            self._commit_all(repo)
            queue = [
                {
                    "id6": "orc706",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "orchestrate",
                    "setid": "badchd",
                    "configured_file": str(orch.relative_to(repo)),
                },
                {
                    "id6": "chd706",
                    "artifact_type": "ipd",
                    "status": "queued",
                    "initial_status": "approved",
                    "action": "execute",
                    "setid": "badchd",
                    "configured_file": str(child.relative_to(repo)),
                },
            ]
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                with self.assertRaises(runner_shared.DriverError) as cm:
                    runner_shared.enforce_freeze_time_refusal(
                        queue, repo=repo, host="oc", color=False
                    )
            msg = str(cm.exception)
            self.assertIn("IPD-M113", msg)
            self.assertIn("IPD-S408", msg)
            self.assertIn("coverage-record-stale", msg)
            self.assertEqual(buf.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
