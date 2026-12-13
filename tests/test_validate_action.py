"""Behavioral tests for standalone `--action validate` (`/aw-verify-execution`) in the runner engine.

Covers IPD `40cuq-xux97` (Set `awvalidate` Order 01):
- Selection policy (`ACTION_VALIDATE`, `is_validatable_plan`) and untouched `ACTION_SKIP` default.
- Preflight legality, status-selector refusal (even on empty repos), non-executed/non-IPD refusal
  at exit 2 before creating any run directory, and `--prepare-only` queue construction across hosts.
- `build_validate_prompt` pure-ASCII output, projected paths, `AuditTarget` baseline hints,
  isolation notice, canonical `paths.prompt_outcome`, and `/aw-verify-execution` boundaries.
- End-to-end `execute_item_core` in temporary git repositories covering clean `MATCHES`/`GO`,
  `DIVERGES`/`INCOMPLETE` with conforming/non-conforming corrective IPDs, locked integration,
  run-record preservation and lane cleanup, disallowed mutation refusals, contradictory commits,
  missing/malformed outcomes, non-isolated execution, and `format_generated_next_actions_section`.
- Host driver parser help parity (`oc`, `agy`, `kiro`, `codex`) and `lifecycle_style` mapping.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    ipd_lifecycle,
    lane_containment,
    lifecycle_style,
    run_selection_policy,
    runner_shared,
)
from agent_workflows.runners import (
    agy as agy_runipd,
    codex as codex_runipd,
    kiro as kiro_runipd,
    oc as oc_runipd,
)
from tests.record_builder import RecordBuilder
from tests.support import init_repo

pytestmark = pytest.mark.core


def _git_commit_all(repo: Path, message: str) -> str:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-qm", message], cwd=repo, check=True, capture_output=True
    )
    res = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


def _init_validate_repo(repo: Path) -> Path:
    init_repo(repo)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/workflow-artifacts/\n.aw/worktrees/\n.aw/records/runs/\n",
        encoding="utf-8",
    )
    (repo / "src").mkdir(parents=True, exist_ok=True)
    (repo / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git_commit_all(repo, "init validate fixture repo")
    return repo


def _add_executed_plan(
    repo: Path,
    *,
    id6: str,
    set_name: str = "demo",
    order: int = 1,
    slug: str = "finished",
    title: str = "Finished plan",
    item_dependencies: str = "none",
    open_questions: str | None = None,
    plan_role: str = "child",
) -> Path:
    p = RecordBuilder(repo).plan(
        id6=id6,
        set_name=set_name,
        order=order,
        when="2026-10-01",
        slug=slug,
        title=title,
        status="executed",
        disposition="executed",
        plan_role=plan_role,
        scope_paths="src/app.py",
        item_dependencies=item_dependencies,
        open_questions=open_questions,
        author="tester",
    )
    assert isinstance(p, Path)
    return p


def _add_pending_plan(
    repo: Path,
    *,
    id6: str,
    status: str,
    set_name: str = "demo",
    order: int = 2,
    slug: str = "pending-item",
    disposition: str = "pending",
) -> Path:
    p = RecordBuilder(repo).plan(
        id6=id6,
        set_name=set_name,
        order=order,
        when="2026-10-02",
        slug=slug,
        title=f"Plan {id6}",
        status=status,
        disposition=disposition,
        scope_paths="src/app.py",
        approval="2026-10-02, human: approved" if status == "approved" else None,
        readiness="go-pending-approval" if status in ("reviewed", "approved") else None,
        author="tester",
    )
    assert isinstance(p, Path)
    return p


def _run_dir_names(repo: Path) -> list[str]:
    runs = repo / ".aw" / "records" / "runs"
    return sorted(p.name for p in runs.iterdir()) if runs.is_dir() else []


def _make_validate_run_state(
    repo: Path,
    plan_path: Path,
    *,
    id6: str,
    setid: str = "demo",
    isolate: bool = True,
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    run_id = "run-20261211T010000Z-9001"
    run_dir = repo / ".aw" / "records" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    rel_plan = plan_path.relative_to(repo).as_posix()
    item: dict[str, Any] = {
        "position": 1,
        "id6": id6,
        "setid": setid,
        "configured_file": rel_plan,
        "artifact_type": "ipd",
        "dependencies": [],
        "kind": "child",
        "order": 1,
        "from_backlog": None,
        "initial_status": "executed",
        "action": "validate",
        "status": "queued",
        "review_handler": None,
        "attempts": [],
        runner_shared.NEEDS_INPUT_KEY: False,
    }
    state: dict[str, Any] = {
        "schema_version": 1,
        "run_id": run_id,
        "repo": str(repo),
        "created_at": "2026-12-11T01:00:00Z",
        "updated_at": "2026-12-11T01:00:00Z",
        "selectors": [id6],
        "set_sessions": {},
        "options": {
            "isolate_worktree": isolate,
            "isolate_validate": isolate,
            "model": "test-model",
            "self_finalize": True,
        },
        "queue": [item],
    }
    runner_shared.save_state(
        run_dir,
        state,
        write_report=lambda rd, st: runner_shared.write_report(
            rd, st, labels=runner_shared.OC_HOST_LABELS
        ),
    )
    return run_dir, state, item


def _make_conforming_corrective_ipd(
    lane_root: Path, *, corr_id6: str = "55cor-fix11"
) -> Path:
    """Create a conforming pending corrective IPD with companion meta log in `lane_root`."""
    p = RecordBuilder(lane_root).plan(
        id6=corr_id6,
        set_name="corrfix",
        order=1,
        when="2026-12-11",
        slug="fix-missed-check",
        title="Corrective fix for missed requirement",
        status="to-review",
        disposition="pending",
        scope_paths="src/app.py",
        item_dependencies="none",
        author="verify-execution",
    )
    assert isinstance(p, Path)
    return p


class SelectionPolicyAndLifecycleTests(unittest.TestCase):
    """Selection policy helpers, success states, and lifecycle_style mappings."""

    def test_selection_policy_validate_helper_and_default_skip_preserved(self) -> None:
        self.assertEqual(run_selection_policy.ACTION_VALIDATE, "validate")
        self.assertTrue(run_selection_policy.is_validatable_plan("ipd", "executed"))
        self.assertTrue(run_selection_policy.is_validatable_plan(" IPD ", " EXECUTED "))
        for spec_type, status in (
            ("ipd", "approved"),
            ("ipd", "to-review"),
            ("ipd", "draft"),
            ("ipd", "reviewed"),
            ("ipd", "superseded"),
            ("ipd", "not-executed"),
            ("spec", "executed"),
            ("spec", "implemented"),
            ("backlog", "done"),
            ("prompt", "executed"),
            (None, "executed"),
            ("ipd", None),
        ):
            with self.subTest(spec_type=spec_type, status=status):
                self.assertFalse(
                    run_selection_policy.is_validatable_plan(spec_type, status)
                )

        # Ordinary runs without --action validate still skip executed IPDs.
        self.assertEqual(
            run_selection_policy.action_for_status("ipd", "executed"),
            run_selection_policy.ACTION_SKIP,
        )
        self.assertEqual(
            run_selection_policy.runner_action("ipd", "executed"),
            run_selection_policy.ACTION_SKIP,
        )

    def test_initial_queue_status_and_success_states_for_validate(self) -> None:
        self.assertEqual(
            runner_shared.initial_queue_status("executed", action="validate"), "queued"
        )
        self.assertEqual(
            runner_shared.initial_queue_status("executed", action="skip"), "executed"
        )
        self.assertEqual(
            runner_shared.VALIDATE_REPORTING_SUCCESS_STATES, frozenset({"executed"})
        )
        self.assertEqual(
            runner_shared.success_states_for_action("validate"),
            frozenset({"executed"}),
        )

    def test_lifecycle_style_maps_validate_and_validating_to_verifying(self) -> None:
        self.assertEqual(
            lifecycle_style.ACTIVITY_FROM_ACTION["validate"], lifecycle_style.VERIFYING
        )
        self.assertEqual(
            lifecycle_style.ACTIVITY_FROM_ACTION["validating"],
            lifecycle_style.VERIFYING,
        )
        resolved = lifecycle_style.resolve(
            lifecycle_style.FAMILY_RUNNER_ITEM, "running", activity="validate"
        )
        self.assertEqual(resolved.stage, lifecycle_style.VERIFYING)
        resolved_ing = lifecycle_style.resolve(
            lifecycle_style.FAMILY_RUNNER_ITEM, "running", activity="validating"
        )
        self.assertEqual(resolved_ing.stage, lifecycle_style.VERIFYING)

    def test_all_four_host_parsers_expose_validate_action_and_help(self) -> None:
        for host_name, mod in (
            ("oc", oc_runipd),
            ("agy", agy_runipd),
            ("kiro", kiro_runipd),
            ("codex", codex_runipd),
        ):
            with self.subTest(host=host_name):
                parser = mod.build_parser()
                sub = next(
                    a
                    for a in parser._actions
                    if isinstance(a, argparse._SubParsersAction)
                )
                start_parser = sub.choices["start"]
                action_arg = next(
                    a for a in start_parser._actions if a.dest == "action"
                )
                self.assertEqual(
                    tuple(action_arg.choices or ()),
                    ("review", "plan", "execute", "validate"),
                )
                rendered = re.sub(r"\s+", " ", start_parser.format_help())
                self.assertIn("validate", rendered)
                if host_name in ("oc", "agy"):
                    self.assertIn(
                        "'review', 'plan', 'execute', and 'validate' are implemented.",
                        rendered,
                    )
                    self.assertIn("/aw-verify-execution", rendered)

    def test_format_generated_next_actions_section_renders_corrective_ipds(
        self,
    ) -> None:
        state_corr = {
            "queue": [
                {
                    "id6": "52val-div01",
                    "generated_next_actions": [
                        {
                            "id6": "55cor-fix11",
                            "path": ".aw/records/plans/pending/20261211-corrfix-01-55cor-fix11-fix.ipd.md",
                            "corrective_for": "52val-div01",
                            "status": "to-review",
                        },
                        {
                            "id6": "55cor-fix12",
                            "path": ".aw/records/plans/pending/20261211-corrfix-02-55cor-fix12-auto.ipd.md",
                            "corrective_for": "52val-div01",
                            "status": "auto-approved",
                        },
                    ],
                }
            ]
        }
        rendered = "\n".join(
            runner_shared.format_generated_next_actions_section(
                state_corr, host_command="aw oc run"
            )
        )
        self.assertIn("post-execution validation", rendered)
        self.assertNotIn("produced from approved specs", rendered)
        self.assertIn(
            "(corrective IPD for executed plan `52val-div01`, status `to-review`)",
            rendered,
        )
        self.assertIn("Review command: `aw oc run 55cor-fix11`", rendered)
        self.assertIn(
            "(corrective IPD for executed plan `52val-div01`, status `auto-approved`)",
            rendered,
        )
        self.assertIn("Execute command: `aw oc run 55cor-fix12`", rendered)


class ValidatePreflightAndSelectionTests(unittest.TestCase):
    """Selection, `--prepare-only`, and fail-closed exit-2 refusals across hosts."""

    def _run_driver_main(
        self, driver_mod: Any, argv: list[str]
    ) -> tuple[int, str, str]:
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                rc = driver_mod.main(argv)
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 1
        return rc, out.getvalue(), err.getvalue()

    def test_prepare_only_accepts_single_multi_executed_set_and_filtered_mixed_set(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_validate_repo(Path(td) / "repo")
            _add_executed_plan(
                repo,
                id6="11bab-cac11",
                set_name="doneonly",
                order=1,
                slug="first",
                item_dependencies="executed:99dad-faf11",
                open_questions="### OQ-01: Historical question?\n- Blocking: yes\n- Status: open\n",
            )
            _add_executed_plan(
                repo,
                id6="11bab-cac12",
                set_name="doneonly",
                order=2,
                slug="second",
            )
            _add_executed_plan(
                repo,
                id6="22bab-cac21",
                set_name="mixedset",
                order=1,
                slug="done-part",
            )
            _add_pending_plan(
                repo,
                id6="22bab-cac22",
                status="approved",
                set_name="mixedset",
                order=2,
                slug="pending-part",
            )
            _git_commit_all(repo, "add executed and mixed sets")

            cases = [
                ("oc-single", oc_runipd, ["11bab-cac11"], ["11bab-cac11"]),
                (
                    "agy-multi",
                    agy_runipd,
                    ["11bab-cac11", "11bab-cac12"],
                    ["11bab-cac11", "11bab-cac12"],
                ),
                (
                    "oc-executed-set",
                    oc_runipd,
                    ["doneonly"],
                    ["11bab-cac11", "11bab-cac12"],
                ),
                (
                    "agy-mixed-set-filtered",
                    agy_runipd,
                    ["mixedset", "-s", "executed"],
                    ["22bab-cac21"],
                ),
            ]
            for label, mod, sel_args, expected_ids in cases:
                with self.subTest(case=label):
                    before_runs = set(_run_dir_names(repo))
                    rc, stdout, stderr = self._run_driver_main(
                        mod,
                        [
                            "start",
                            *sel_args,
                            "--action",
                            "validate",
                            "--repo",
                            str(repo),
                            "--prepare-only",
                        ],
                    )
                    self.assertEqual(rc, 0, stdout + stderr)
                    after_runs = set(_run_dir_names(repo))
                    new_runs = sorted(after_runs - before_runs)
                    self.assertEqual(len(new_runs), 1)
                    state = runner_shared.load_state(
                        repo / ".aw" / "records" / "runs" / new_runs[0]
                    )
                    self.assertEqual([it["id6"] for it in state["queue"]], expected_ids)
                    for it in state["queue"]:
                        self.assertEqual(it["action"], "validate")
                        self.assertEqual(it["status"], "queued")
                        self.assertEqual(it["dependencies"], [])
                        self.assertFalse(it[runner_shared.NEEDS_INPUT_KEY])

    def test_refuses_non_executed_non_ipd_status_selectors_and_bare_calls_exit_2(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_validate_repo(Path(td) / "repo")
            _add_executed_plan(
                repo, id6="31bab-cac11", set_name="mixref", order=1, slug="done"
            )
            _add_pending_plan(
                repo,
                id6="31bab-cac12",
                status="approved",
                set_name="mixref",
                order=2,
                slug="appr",
            )
            _add_pending_plan(
                repo,
                id6="31bab-cac13",
                status="to-review",
                set_name="other1",
                order=1,
                slug="torev",
            )
            _add_pending_plan(
                repo,
                id6="31bab-cac14",
                status="draft",
                set_name="other2",
                order=1,
                slug="drf",
            )
            _add_pending_plan(
                repo,
                id6="31bab-cac15",
                status="reviewed",
                set_name="other3",
                order=1,
                slug="rev",
            )
            _add_pending_plan(
                repo,
                id6="31bab-cac16",
                status="superseded",
                disposition="superseded",
                set_name="other4",
                order=1,
                slug="sup",
            )
            _add_pending_plan(
                repo,
                id6="31bab-cac17",
                status="not-executed",
                disposition="not-executed",
                set_name="other5",
                order=1,
                slug="nex",
            )
            # Status-drifted plan: status=executed sitting in plans/pending/
            _add_pending_plan(
                repo,
                id6="31bab-cac18",
                status="executed",
                disposition="pending",
                set_name="other6",
                order=1,
                slug="drifted",
            )
            RecordBuilder(repo).spec(
                id6="31bab-cac19",
                title="Demo Spec",
                status="approved",
                set_name="specset",
            )
            RecordBuilder(repo).backlog(
                id6="31bab-cac20",
                summary="Demo backlog",
                status="open",
                set_name="bklset",
            )
            RecordBuilder(repo).prompt(
                id6="31bab-cac21",
                status="pending",
                set_name="prmset",
            )
            _git_commit_all(repo, "add illegal validate targets")

            refusal_cases = [
                ("bare", []),
                ("approved-ipd", ["31bab-cac12"]),
                ("to-review-ipd", ["31bab-cac13"]),
                ("draft-ipd", ["31bab-cac14"]),
                ("reviewed-ipd", ["31bab-cac15"]),
                ("superseded-ipd", ["31bab-cac16"]),
                ("not-executed-ipd", ["31bab-cac17"]),
                ("drifted-executed-in-pending", ["31bab-cac18"]),
                ("mixed-set-unfiltered", ["mixref"]),
                ("status-all", ["all"]),
                ("status-reviews", ["reviews"]),
                ("status-review", ["review"]),
                ("status-to-review", ["to-review"]),
                ("spec", ["31bab-cac19"]),
                ("backlog", ["31bab-cac20"]),
                ("prompt", ["31bab-cac21"]),
            ]
            for host_name, mod in (("oc", oc_runipd), ("agy", agy_runipd)):
                for label, sel in refusal_cases:
                    with self.subTest(host=host_name, case=label):
                        rc, stdout, stderr = self._run_driver_main(
                            mod,
                            [
                                "start",
                                *sel,
                                "--action",
                                "validate",
                                "--repo",
                                str(repo),
                                "--prepare-only",
                            ],
                        )
                        self.assertEqual(
                            rc,
                            2,
                            f"{host_name}/{label} expected exit 2, got {rc}: {stdout}{stderr}",
                        )
                        self.assertEqual(
                            _run_dir_names(repo),
                            [],
                            f"{host_name}/{label} must not create any run dir",
                        )

    def test_status_selectors_refuse_exit_2_even_with_zero_pending_plans(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_validate_repo(Path(td) / "repo")
            _add_executed_plan(repo, id6="41bab-cac11", set_name="onlydone", order=1)
            _git_commit_all(repo, "repo with zero pending or to-review plans")

            for sel in ("all", "reviews", "review", "to-review"):
                with self.subTest(selector=sel):
                    rc, stdout, stderr = self._run_driver_main(
                        oc_runipd,
                        [
                            "start",
                            sel,
                            "--action",
                            "validate",
                            "--repo",
                            str(repo),
                            "--prepare-only",
                        ],
                    )
                    self.assertEqual(rc, 2, stdout + stderr)
                    self.assertIn("--action validate", stderr)
                    self.assertEqual(_run_dir_names(repo), [])

    def test_mixed_set_refusal_mentions_s_executed_and_executed_orchestrator_queues(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_validate_repo(Path(td) / "repo")
            _add_executed_plan(
                repo,
                id6="44bab-cac11",
                set_name="orchdone",
                order=0,
                slug="orch",
                plan_role="orchestrator",
            )
            _add_executed_plan(
                repo, id6="44bab-cac12", set_name="mixmsg", order=1, slug="done"
            )
            _add_pending_plan(
                repo,
                id6="44bab-cac13",
                status="approved",
                set_name="mixmsg",
                order=2,
                slug="pending",
            )
            _git_commit_all(repo, "add executed orchestrator and mixed set")

            # Mixed set without -s executed fails closed with actionable guidance.
            rc, _out, err = self._run_driver_main(
                oc_runipd,
                [
                    "start",
                    "mixmsg",
                    "--action",
                    "validate",
                    "--repo",
                    str(repo),
                    "--prepare-only",
                ],
            )
            self.assertEqual(rc, 2)
            self.assertIn("44bab-cac13", err)
            self.assertIn("plans/executed/", err)
            self.assertIn("No run was started", err)
            self.assertIn("-s executed", err)
            self.assertEqual(_run_dir_names(repo), [])

            # Executed orchestrator bypasses enforce_orchestrator_shape_gate under --action validate.
            rc2, out2, err2 = self._run_driver_main(
                oc_runipd,
                [
                    "start",
                    "44bab-cac11",
                    "--action",
                    "validate",
                    "--repo",
                    str(repo),
                    "--prepare-only",
                ],
            )
            self.assertEqual(rc2, 0, out2 + err2)
            runs = _run_dir_names(repo)
            self.assertEqual(len(runs), 1)
            state = runner_shared.load_state(
                repo / ".aw" / "records" / "runs" / runs[0]
            )
            self.assertEqual(state["queue"][0]["id6"], "44bab-cac11")
            self.assertEqual(state["queue"][0]["action"], "validate")
            self.assertEqual(state["queue"][0]["status"], "queued")


class ValidatePromptTests(unittest.TestCase):
    """Tests for `runner_shared.build_validate_prompt` and audit target coexistence."""

    def test_prompt_ascii_baseline_hints_isolation_and_boundaries(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_validate_repo(Path(td) / "repo")
            plan_path = _add_executed_plan(
                repo, id6="42bab-cac11", set_name="valprm", order=1, slug="target"
            )
            base_sha = _git_commit_all(repo, "add executed plan")
            run_dir, state, item = _make_validate_run_state(
                repo, plan_path, id6="42bab-cac11", setid="valprm"
            )
            lane_root = repo / ".aw" / "worktrees" / "lane-42bab-cac11"
            lane_plan = lane_root / plan_path.relative_to(repo)
            lane_plan.parent.mkdir(parents=True, exist_ok=True)
            lane_plan.write_text(
                plan_path.read_text(encoding="utf-8"), encoding="utf-8"
            )

            # 1. Without begin receipt (AUDIT_BASIS_NONE) and isolated
            prompt_none = runner_shared.build_validate_prompt(
                item, state, run_dir, lane_plan, repo, lane_root=lane_root
            )
            bad_chars = sorted({c for c in prompt_none if ord(c) > 127})
            self.assertEqual(bad_chars, [])
            rel_plan = plan_path.relative_to(repo).as_posix()
            self.assertEqual(
                prompt_none.splitlines()[0], f"/aw-verify-execution {rel_plan}"
            )
            self.assertIn("basis: none", prompt_none)
            self.assertIn("git log", prompt_none)
            self.assertIn("aw show 42bab-cac11 --history", prompt_none)
            self.assertIn("ISOLATED GIT WORKTREE", prompt_none)
            self.assertIn("outcomes/01-42bab-cac11.json", prompt_none)
            self.assertIn("NEVER modify the executed plan", prompt_none)
            self.assertIn(".aw/records/meta/42bab-cac11.jsonl", prompt_none)
            self.assertIn(
                "NEVER edit application code, tests, or configuration", prompt_none
            )

            # Existing plan_audit_target stays intact and reports AUDIT_BASIS_NONE.
            audit_target_none = runner_shared.plan_audit_target(repo, "42bab-cac11")
            self.assertEqual(audit_target_none.basis, runner_shared.AUDIT_BASIS_NONE)
            self.assertEqual(audit_target_none.refusal, "")

            # 2. With surviving begin receipt (AUDIT_BASIS_RECEIPT) and non-isolated
            receipt_path = ipd_lifecycle.receipt_path_for(repo, "42bab-cac11")
            receipt_path.parent.mkdir(parents=True, exist_ok=True)
            receipt_path.write_text(
                json.dumps(
                    {
                        "id": "42bab-cac11",
                        "base_head": base_sha,
                        "started_at": "2026-10-01T00:00:00Z",
                    }
                ),
                encoding="utf-8",
            )
            prompt_rcpt = runner_shared.build_validate_prompt(
                item, state, run_dir, plan_path, repo, lane_root=None
            )
            self.assertEqual(sorted({c for c in prompt_rcpt if ord(c) > 127}), [])
            self.assertEqual(
                prompt_rcpt.splitlines()[0], f"/aw-verify-execution {rel_plan}"
            )
            self.assertIn("basis: receipt", prompt_rcpt)
            self.assertIn(base_sha, prompt_rcpt)
            self.assertNotIn("ISOLATED GIT WORKTREE", prompt_rcpt)
            self.assertIn(
                str(run_dir / "outcomes" / "01-42bab-cac11.json"), prompt_rcpt
            )


class ValidateExecutionEndToEndTests(unittest.TestCase):
    """End-to-end `execute_item_core` tests for standalone `--action validate`."""

    def _run_validate_item(
        self,
        repo: Path,
        run_dir: Path,
        state: dict[str, Any],
        item: dict[str, Any],
        spawn_fn: Any,
    ) -> None:
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=False,
            host_labels=runner_shared.OC_HOST_LABELS,
            spawn_executor=spawn_fn,
            spawn_verifier=lambda *a, **kw: (_ for _ in ()).throw(
                AssertionError(
                    "in-run spawn_verifier must not run for --action validate"
                )
            ),
            raw_launcher=lambda *a, **kw: None,
            run_suite_check=lambda *a, **kw: None,
            process_backlog_close=lambda *a, **kw: None,
        )

    def _write_lane_outcome(
        self,
        lane_root: Path,
        run_id: str,
        item: dict[str, Any],
        payload: dict[str, Any] | str,
        *,
        attempt_no: int = 1,
    ) -> Path:
        out_path = (
            lane_root
            / lane_containment.LANE_SUBMISSION_SUBDIR
            / run_id
            / lane_containment.item_slug(item)
            / f"attempt-{attempt_no}"
            / "outcomes"
            / f"{lane_containment.item_slug(item)}.json"
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(payload, str):
            out_path.write_text(payload, encoding="utf-8")
        else:
            out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return out_path

    def test_clean_matches_go_preserves_run_record_tears_down_lane_and_exits_0(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_validate_repo(Path(td) / "repo")
            plan_path = _add_executed_plan(repo, id6="51bab-cac11", set_name="valok")
            _git_commit_all(repo, "add executed plan")
            run_dir, state, item = _make_validate_run_state(
                repo, plan_path, id6="51bab-cac11", setid="valok", isolate=True
            )
            seen_lane: list[Path] = []
            seen_sessions: list[tuple[Any, bool]] = []

            def fake_spawn(
                prompt_path: Path,
                work_dir: str | None,
                tracker: Any,
                p_path: Path,
                attempt_no: int,
                session_id: str | None,
                use_continue: bool,
            ) -> tuple[int, str | None, Path, list[str]]:
                assert work_dir is not None
                lane = Path(work_dir)
                seen_lane.append(lane)
                seen_sessions.append((session_id, use_continue))
                rec_dir = (
                    lane
                    / ".aw"
                    / "workflow-artifacts"
                    / "verify-execution"
                    / "20261211-010500"
                )
                rec_dir.mkdir(parents=True, exist_ok=True)
                (rec_dir / "report.md").write_text("MATCHES report\n", encoding="utf-8")
                self._write_lane_outcome(
                    lane,
                    state["run_id"],
                    item,
                    {
                        "schema_version": 1,
                        "id6": "51bab-cac11",
                        "verdict": "MATCHES",
                        "fidelity": "FIDELITY_EXEMPLARY",
                        "readiness": "GO",
                        "summary": "All items verified with passing tests.",
                        "run_record_path": ".aw/workflow-artifacts/verify-execution/20261211-010500/",
                        "corrective_ipd": None,
                        "tests_run": [
                            {
                                "command": "python3 -m pytest",
                                "exit_code": 0,
                                "summary": "10 passed",
                            }
                        ],
                    },
                    attempt_no=attempt_no,
                )
                log_p = run_dir / "turn.log"
                log_p.write_text("ok\n", encoding="utf-8")
                return 0, "sess-val-1", log_p, ["fake", "validate"]

            self._run_validate_item(repo, run_dir, state, item, fake_spawn)

            self.assertEqual(seen_sessions, [(None, False)])
            self.assertEqual(item["status"], "executed")
            self.assertEqual(item["verification_status"], "verified")
            self.assertEqual(item["validate_verdict"]["verdict"], "MATCHES")
            self.assertEqual(
                item["attempts"][-1]["validate_verdict"]["readiness"], "GO"
            )
            copied = (
                repo
                / ".aw"
                / "workflow-artifacts"
                / "verify-execution"
                / "20261211-010500"
                / "report.md"
            )
            self.assertTrue(copied.is_file())
            self.assertEqual(copied.read_text(encoding="utf-8"), "MATCHES report\n")
            self.assertFalse(seen_lane[0].exists())
            self.assertNotIn("preserved_worktree", item)
            self.assertTrue((run_dir / "outcomes" / "01-51bab-cac11.json").is_file())
            self.assertEqual(
                runner_shared.run_exit_code(state["queue"], stopped=False, state=state),
                0,
            )

    def test_diverges_with_conforming_corrective_ipd_lands_renders_report_and_exits_1(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_validate_repo(Path(td) / "repo")
            plan_path = _add_executed_plan(repo, id6="52bab-cac11", set_name="valdv")
            _git_commit_all(repo, "add executed plan")
            run_dir, state, item = _make_validate_run_state(
                repo, plan_path, id6="52bab-cac11", setid="valdv", isolate=True
            )
            seen_lane: list[Path] = []
            corr_rel_holder: list[str] = []

            def fake_spawn(
                prompt_path: Path,
                work_dir: str | None,
                tracker: Any,
                p_path: Path,
                attempt_no: int,
                session_id: str | None,
                use_continue: bool,
            ) -> tuple[int, str | None, Path, list[str]]:
                assert work_dir is not None
                lane = Path(work_dir)
                seen_lane.append(lane)
                corr_path = _make_conforming_corrective_ipd(
                    lane, corr_id6="55cor-fix11"
                )
                corr_rel = corr_path.relative_to(lane).as_posix()
                corr_rel_holder.append(corr_rel)
                _git_commit_all(lane, "add corrective IPD 55cor-fix11")
                rec_dir = (
                    lane
                    / ".aw"
                    / "workflow-artifacts"
                    / "verify-execution"
                    / "20261211-011000"
                )
                rec_dir.mkdir(parents=True, exist_ok=True)
                (rec_dir / "report.md").write_text(
                    "INCOMPLETE report\n", encoding="utf-8"
                )
                self._write_lane_outcome(
                    lane,
                    state["run_id"],
                    item,
                    {
                        "schema_version": 1,
                        "id6": "52bab-cac11",
                        "verdict": "INCOMPLETE",
                        "fidelity": "FIDELITY_PARTIAL",
                        "readiness": "NO-GO",
                        "summary": "E-02 edge case missing.",
                        "run_record_path": ".aw/workflow-artifacts/verify-execution/20261211-011000/",
                        "corrective_ipd": corr_rel,
                        "tests_run": [
                            {
                                "command": "python3 -m pytest",
                                "exit_code": 1,
                                "summary": "1 failed",
                            }
                        ],
                    },
                    attempt_no=attempt_no,
                )
                log_p = run_dir / "turn.log"
                log_p.write_text("ok\n", encoding="utf-8")
                return 0, "sess-val-2", log_p, ["fake", "validate"]

            with mock.patch.object(
                runner_shared,
                "integrate_under_repository_lock",
                wraps=runner_shared.integrate_under_repository_lock,
            ) as lock_spy:
                self._run_validate_item(repo, run_dir, state, item, fake_spawn)
                self.assertEqual(lock_spy.call_count, 1)

            self.assertEqual(item["status"], "fail-verify")
            self.assertEqual(item["verification_status"], "failed")
            self.assertEqual(item["validate_verdict"]["verdict"], "INCOMPLETE")
            corr_rel = corr_rel_holder[0]
            self.assertTrue((repo / corr_rel).is_file())
            self.assertTrue(
                (repo / ".aw" / "records" / "meta" / "55cor-fix11.jsonl").is_file()
            )
            self.assertFalse(seen_lane[0].exists())
            self.assertTrue(
                (
                    repo
                    / ".aw"
                    / "workflow-artifacts"
                    / "verify-execution"
                    / "20261211-011000"
                    / "report.md"
                ).is_file()
            )
            self.assertEqual(len(item["corrective_ipds"]), 1)
            self.assertEqual(item["corrective_ipds"][0]["id6"], "55cor-fix11")
            self.assertEqual(
                item["corrective_ipds"][0]["corrective_for"], "52bab-cac11"
            )
            self.assertEqual(
                item["generated_next_actions"][0]["corrective_for"], "52bab-cac11"
            )

            report_text = (run_dir / "execution-report.md").read_text(encoding="utf-8")
            self.assertIn("## Generated next actions", report_text)
            self.assertIn(
                "(corrective IPD for executed plan `52bab-cac11`, status `to-review`)",
                report_text,
            )
            self.assertNotIn("from spec `52bab-cac11`", report_text)
            self.assertNotIn("produced from approved specs", report_text)
            self.assertEqual(
                runner_shared.run_exit_code(state["queue"], stopped=False, state=state),
                1,
            )

    def test_nonconforming_corrective_ipd_refuses_integration_and_preserves_lane(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_validate_repo(Path(td) / "repo")
            plan_path = _add_executed_plan(repo, id6="52bab-cac22", set_name="valnc")
            head_before = _git_commit_all(repo, "add executed plan")
            run_dir, state, item = _make_validate_run_state(
                repo, plan_path, id6="52bab-cac22", setid="valnc", isolate=True
            )
            seen_lane: list[Path] = []

            def fake_spawn(
                prompt_path: Path,
                work_dir: str | None,
                tracker: Any,
                p_path: Path,
                attempt_no: int,
                session_id: str | None,
                use_continue: bool,
            ) -> tuple[int, str | None, Path, list[str]]:
                assert work_dir is not None
                lane = Path(work_dir)
                seen_lane.append(lane)
                bad_ipd = (
                    lane
                    / ".aw"
                    / "records"
                    / "plans"
                    / "pending"
                    / "20261211-corrfix-01-55cor-bad11-broken.ipd.md"
                )
                bad_ipd.parent.mkdir(parents=True, exist_ok=True)
                bad_ipd.write_text(
                    "---\nid: 55cor-bad11\nstatus: to-review\n---\n# Broken plan\n",
                    encoding="utf-8",
                )
                _git_commit_all(lane, "add nonconforming corrective IPD")
                self._write_lane_outcome(
                    lane,
                    state["run_id"],
                    item,
                    {
                        "schema_version": 1,
                        "id6": "52bab-cac22",
                        "verdict": "DIVERGES",
                        "fidelity": "FIDELITY_DIVERGED",
                        "readiness": "NO-GO",
                        "summary": "Diverged implementation.",
                        "run_record_path": ".aw/workflow-artifacts/verify-execution/20261211-011500/",
                        "corrective_ipd": bad_ipd.relative_to(lane).as_posix(),
                        "tests_run": [{"command": "python3 -m pytest", "exit_code": 1}],
                    },
                    attempt_no=attempt_no,
                )
                log_p = run_dir / "turn.log"
                log_p.write_text("ok\n", encoding="utf-8")
                return 0, "sess-ncf", log_p, ["fake", "validate"]

            self._run_validate_item(repo, run_dir, state, item, fake_spawn)

            self.assertEqual(item["status"], "fail-verify")
            self.assertEqual(item["verification_status"], "failed")
            self.assertTrue(seen_lane[0].exists())
            self.assertIn("preserved_worktree", item)
            head_after = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=repo,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            self.assertEqual(head_after, head_before)

    def test_disallowed_mutations_and_contradictory_commits_refuse_integration_and_preserve_lane(
        self,
    ) -> None:
        scenarios = (
            "app-code-edit",
            "executed-plan-edit",
            "executed-meta-edit",
            "contradictory-matches-go",
        )
        for scenario in scenarios:
            with self.subTest(scenario=scenario):
                with tempfile.TemporaryDirectory() as td:
                    repo = _init_validate_repo(Path(td) / "repo")
                    plan_path = _add_executed_plan(
                        repo, id6="53bab-cac11", set_name="valmu"
                    )
                    head_before = _git_commit_all(repo, "add executed plan")
                    run_dir, state, item = _make_validate_run_state(
                        repo, plan_path, id6="53bab-cac11", setid="valmu", isolate=True
                    )
                    seen_lane: list[Path] = []

                    def fake_spawn(
                        prompt_path: Path,
                        work_dir: str | None,
                        tracker: Any,
                        p_path: Path,
                        attempt_no: int,
                        session_id: str | None,
                        use_continue: bool,
                        _scenario: str = scenario,
                        _plan_rel: str = plan_path.relative_to(repo).as_posix(),
                    ) -> tuple[int, str | None, Path, list[str]]:
                        assert work_dir is not None
                        lane = Path(work_dir)
                        seen_lane.append(lane)
                        if _scenario == "app-code-edit":
                            (lane / "src" / "app.py").write_text(
                                "VALUE = 999\n", encoding="utf-8"
                            )
                            _git_commit_all(lane, "illegal app edit")
                            verdict, fidelity, readiness = (
                                "DIVERGES",
                                "FIDELITY_DIVERGED",
                                "NO-GO",
                            )
                        elif _scenario == "executed-plan-edit":
                            lane_plan = lane / _plan_rel
                            lane_plan.write_text(
                                lane_plan.read_text(encoding="utf-8")
                                + "\n# tampered\n",
                                encoding="utf-8",
                            )
                            _git_commit_all(lane, "illegal executed plan edit")
                            verdict, fidelity, readiness = (
                                "DIVERGES",
                                "FIDELITY_DIVERGED",
                                "NO-GO",
                            )
                        elif _scenario == "executed-meta-edit":
                            meta_p = (
                                lane / ".aw" / "records" / "meta" / "53bab-cac11.jsonl"
                            )
                            meta_p.write_text(
                                meta_p.read_text(encoding="utf-8") + "{}\n",
                                encoding="utf-8",
                            )
                            _git_commit_all(lane, "illegal meta edit")
                            verdict, fidelity, readiness = (
                                "DIVERGES",
                                "FIDELITY_DIVERGED",
                                "NO-GO",
                            )
                        else:
                            _make_conforming_corrective_ipd(
                                lane, corr_id6="55cor-bad99"
                            )
                            _git_commit_all(lane, "contradictory corrective commit")
                            verdict, fidelity, readiness = (
                                "MATCHES",
                                "FIDELITY_EXEMPLARY",
                                "GO",
                            )
                        self._write_lane_outcome(
                            lane,
                            state["run_id"],
                            item,
                            {
                                "schema_version": 1,
                                "id6": "53bab-cac11",
                                "verdict": verdict,
                                "fidelity": fidelity,
                                "readiness": readiness,
                                "summary": "Scenario test",
                                "run_record_path": ".aw/workflow-artifacts/verify-execution/20261211-012000/",
                                "corrective_ipd": None,
                                "tests_run": [
                                    {"command": "python3 -m pytest", "exit_code": 0}
                                ],
                            },
                            attempt_no=attempt_no,
                        )
                        log_p = run_dir / "turn.log"
                        log_p.write_text("ok\n", encoding="utf-8")
                        return 0, "sess-mut", log_p, ["fake", "validate"]

                    self._run_validate_item(repo, run_dir, state, item, fake_spawn)

                    self.assertEqual(item["status"], "fail-verify")
                    self.assertEqual(item["verification_status"], "failed")
                    self.assertTrue(seen_lane[0].exists())
                    self.assertIn("preserved_worktree", item)
                    head_after = subprocess.run(
                        ["git", "rev-parse", "HEAD"],
                        cwd=repo,
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout.strip()
                    self.assertEqual(head_after, head_before)
                    self.assertEqual(
                        (repo / "src" / "app.py").read_text(encoding="utf-8"),
                        "VALUE = 1\n",
                    )

    def test_missing_or_malformed_outcome_sets_unverified_and_cleans_empty_lane(
        self,
    ) -> None:
        cases = (
            ("missing", None, 0),
            ("malformed-json", "{not-json", 0),
            (
                "empty-tests-run",
                {
                    "schema_version": 1,
                    "id6": "54bab-cac11",
                    "verdict": "MATCHES",
                    "fidelity": "FIDELITY_EXEMPLARY",
                    "readiness": "GO",
                    "summary": "No tests run",
                    "run_record_path": ".aw/workflow-artifacts/verify-execution/20261211-013000/",
                    "corrective_ipd": None,
                    "tests_run": [],
                },
                0,
            ),
            (
                "go-with-diverges",
                {
                    "schema_version": 1,
                    "id6": "54bab-cac11",
                    "verdict": "DIVERGES",
                    "fidelity": "FIDELITY_DIVERGED",
                    "readiness": "GO",
                    "summary": "Invalid GO on DIVERGES",
                    "run_record_path": ".aw/workflow-artifacts/verify-execution/20261211-013000/",
                    "corrective_ipd": None,
                    "tests_run": [{"command": "python3 -m pytest", "exit_code": 0}],
                },
                0,
            ),
            (
                "nonzero-exit",
                {
                    "schema_version": 1,
                    "id6": "54bab-cac11",
                    "verdict": "MATCHES",
                    "fidelity": "FIDELITY_EXEMPLARY",
                    "readiness": "GO",
                    "summary": "Exited nonzero",
                    "run_record_path": ".aw/workflow-artifacts/verify-execution/20261211-013000/",
                    "corrective_ipd": None,
                    "tests_run": [{"command": "python3 -m pytest", "exit_code": 0}],
                },
                1,
            ),
        )
        for label, payload, rc_val in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as td:
                    repo = _init_validate_repo(Path(td) / "repo")
                    plan_path = _add_executed_plan(
                        repo, id6="54bab-cac11", set_name="valuv"
                    )
                    _git_commit_all(repo, "add executed plan")
                    run_dir, state, item = _make_validate_run_state(
                        repo, plan_path, id6="54bab-cac11", setid="valuv", isolate=True
                    )
                    seen_lane: list[Path] = []

                    def fake_spawn(
                        prompt_path: Path,
                        work_dir: str | None,
                        tracker: Any,
                        p_path: Path,
                        attempt_no: int,
                        session_id: str | None,
                        use_continue: bool,
                        _payload: Any = payload,
                        _rc: int = rc_val,
                    ) -> tuple[int, str | None, Path, list[str]]:
                        assert work_dir is not None
                        lane = Path(work_dir)
                        seen_lane.append(lane)
                        if _payload is not None:
                            self._write_lane_outcome(
                                lane,
                                state["run_id"],
                                item,
                                _payload,
                                attempt_no=attempt_no,
                            )
                        log_p = run_dir / "turn.log"
                        log_p.write_text("done\n", encoding="utf-8")
                        return _rc, "sess-uv", log_p, ["fake", "validate"]

                    self._run_validate_item(repo, run_dir, state, item, fake_spawn)

                    self.assertEqual(item["status"], "fail-verify")
                    self.assertEqual(item["verification_status"], "unverified")
                    self.assertFalse(seen_lane[0].exists())
                    self.assertEqual(
                        runner_shared.run_exit_code(
                            state["queue"], stopped=False, state=state
                        ),
                        1,
                    )

    def test_non_isolated_validate_executes_and_reads_driver_side_outcome(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_validate_repo(Path(td) / "repo")
            plan_path = _add_executed_plan(repo, id6="55bab-cac11", set_name="valni")
            _git_commit_all(repo, "add executed plan")
            run_dir, state, item = _make_validate_run_state(
                repo, plan_path, id6="55bab-cac11", setid="valni", isolate=False
            )

            def fake_spawn(
                prompt_path: Path,
                work_dir: str | None,
                tracker: Any,
                p_path: Path,
                attempt_no: int,
                session_id: str | None,
                use_continue: bool,
            ) -> tuple[int, str | None, Path, list[str]]:
                self.assertIsNone(work_dir)
                out_path = run_dir / "outcomes" / "01-55bab-cac11.json"
                out_path.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "id6": "55bab-cac11",
                            "verdict": "MATCHES",
                            "fidelity": "FIDELITY_EXEMPLARY",
                            "readiness": "GO",
                            "summary": "Verified without worktree isolation.",
                            "run_record_path": ".aw/workflow-artifacts/verify-execution/20261211-014000/",
                            "corrective_ipd": None,
                            "tests_run": [
                                {"command": "python3 -m pytest", "exit_code": 0}
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                log_p = run_dir / "turn.log"
                log_p.write_text("ok\n", encoding="utf-8")
                return 0, "sess-ni", log_p, ["fake", "validate"]

            self._run_validate_item(repo, run_dir, state, item, fake_spawn)

            self.assertEqual(item["status"], "executed")
            self.assertEqual(item["verification_status"], "verified")
            self.assertEqual(
                runner_shared.run_exit_code(state["queue"], stopped=False, state=state),
                0,
            )

    def test_unverified_turn_with_unlanded_commit_preserves_lane(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_validate_repo(Path(td) / "repo")
            plan_path = _add_executed_plan(repo, id6="56bab-cac11", set_name="valun")
            head_before = _git_commit_all(repo, "add executed plan")
            run_dir, state, item = _make_validate_run_state(
                repo, plan_path, id6="56bab-cac11", setid="valun", isolate=True
            )
            seen_lane: list[Path] = []

            def fake_spawn(
                prompt_path: Path,
                work_dir: str | None,
                tracker: Any,
                p_path: Path,
                attempt_no: int,
                session_id: str | None,
                use_continue: bool,
            ) -> tuple[int, str | None, Path, list[str]]:
                assert work_dir is not None
                lane = Path(work_dir)
                seen_lane.append(lane)
                _make_conforming_corrective_ipd(lane, corr_id6="56cor-fix11")
                _git_commit_all(lane, "unlanded corrective commit before crash")
                log_p = run_dir / "turn.log"
                log_p.write_text("crashed\n", encoding="utf-8")
                return 1, "sess-crash", log_p, ["fake", "validate"]

            self._run_validate_item(repo, run_dir, state, item, fake_spawn)

            self.assertEqual(item["status"], "fail-verify")
            self.assertEqual(item["verification_status"], "unverified")
            self.assertTrue(seen_lane[0].exists())
            self.assertIn("preserved_worktree", item)
            head_after = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=repo,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
            self.assertEqual(head_after, head_before)


if __name__ == "__main__":
    unittest.main()
