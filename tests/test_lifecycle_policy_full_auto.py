"""Behavioral tests for perform_policy_transition and --full-auto across runner hosts.

Validates plan 39jox-yih87 (Set lifepol Order 03) and specification 96neb-muh63 Sections 3.1,
5.2, 5.4, 7.3, 7.4, 8.3, and Criteria 1, 2, 4, 7, 8, 11.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import artifact_meta, config
from agent_workflows import lifecycle_policy as lp
from agent_workflows import runner_shared
from agent_workflows.runners import agy as agy_runner
from agent_workflows.runners import codex as codex_runner
from agent_workflows.runners import kiro as kiro_runner
from agent_workflows.runners import oc as oc_runner
from tests.record_builder import RecordBuilder

REPO_ROOT = Path(__file__).resolve().parent.parent


def _clean_env() -> dict[str, str]:
    return {
        k: v
        for k, v in os.environ.items()
        if k not in ("AW_EXECUTION_ROLE", "AW_RUN_ID", "AW_ITEM_ID6")
    }


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _init_git_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "config", "user.email", "test@example.com")
    (repo / "README.md").write_text("# Test repo\n", encoding="utf-8")
    (repo / "file.txt").write_text("seed\n", encoding="utf-8")
    _git(repo, "add", "README.md", "file.txt")
    _git(repo, "commit", "-m", "initial commit")
    return repo


def _write_plan(
    repo: Path,
    id6: str,
    *,
    status: str = "reviewed",
    readiness: str | None = "go-pending-approval",
    create_review_record: bool = True,
) -> Path:
    meta_log = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    if meta_log.exists():
        meta_log.unlink()
    written = RecordBuilder(repo).plan(
        title=f"Plan {id6}",
        when="2026-12-10",
        id6=id6,
        set="test",
        order=1,
        slug=f"plan-{id6}",
        status=status,
        readiness=readiness,
        scope_paths="file.txt",
        history=(
            ["- 2026-12-10 /plan-review (reviewer): APPROVE WITH REVISIONS APPLIED"]
            if status == "reviewed"
            else []
        ),
    )
    plan_path = Path(written)
    if create_review_record and status == "reviewed":
        RecordBuilder(repo).review(
            subject=id6,
            subject_type="ipd",
            when="2026-12-10",
            set="test",
            order=1,
            slug=f"plan-{id6}",
            verdict="APPROVE WITH REVISIONS APPLIED",
            reviewer="reviewer",
            readiness=readiness or "go-pending-approval",
        )
    return plan_path


def _write_policy(
    repo: Path,
    *,
    transitions: dict[str, str] | None = None,
    conditions: dict[str, str] | None = None,
) -> Path:
    cfg_dir = repo / ".aw" / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "project.json"
    payload: dict[str, Any] = {
        config.LIFECYCLE_AUTOMATION_POLICY_KEY: {
            "transitions": dict(transitions or {}),
            "conditions": dict(conditions or {}),
        }
    }
    cfg_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return cfg_path


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def _record_status(repo: Path, id6: str) -> str:
    ctx = artifact_meta.legacy_context(repo)
    st = artifact_meta.read(id6, project_context=ctx)
    return str(st.status or "")


def _record_fields(repo: Path, id6: str) -> dict[str, Any]:
    ctx = artifact_meta.legacy_context(repo)
    st = artifact_meta.read(id6, project_context=ctx)
    return dict(st.fields or {})


def _latest_transition_event(repo: Path, id6: str) -> dict[str, Any]:
    meta_path = repo / ".aw" / "records" / "meta" / f"{id6}.jsonl"
    events = _read_jsonl(meta_path)
    transition_events = [e for e in events if e.get("op") == "transition"]
    assert transition_events, f"No transition events found in {meta_path}: {events}"
    return transition_events[-1]


def _event_actor_text(ev: dict[str, Any]) -> str:
    actor = ev.get("actor")
    if isinstance(actor, dict):
        return str(actor.get("tool") or actor.get("raw") or "")
    return str(actor or "")


def _drive_post_review_turn(
    repo: Path,
    plan_path: Path,
    id6: str,
    *,
    driver_module: Any,
    host_labels: runner_shared.HostLabels,
    full_auto: bool = True,
) -> tuple[dict[str, Any], dict[str, Any], Path]:
    run_dir = repo / ".aw" / "runs" / "run-fullauto-test"
    for sub in ("prompts", "logs", "outcomes"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    item: dict[str, Any] = {
        "id6": id6,
        "setid": "test",
        "position": 1,
        "action": "review",
        "status": "queued",
        "configured_file": str(plan_path.relative_to(repo)),
    }
    state: dict[str, Any] = {
        "repo": str(repo),
        "run_id": "run-fullauto-test",
        "queue": [item],
        "options": {
            "isolate_worktree": False,
            "isolate_review": False,
            "self_finalize": False,
            "full_auto": full_auto,
            "validate": False,
            "no_verify": True,
        },
    }
    log_path = run_dir / "logs" / "review.log"
    outcome_path = run_dir / "outcomes" / f"01-{id6}.json"

    def review_executor(*args: Any, **kwargs: Any) -> tuple[int, str, Path, list[str]]:
        del args, kwargs
        log_path.write_text("review log", encoding="utf-8")
        outcome_path.write_text(
            json.dumps(
                {
                    "disposition": "reviewed",
                    "verdict": "APPROVE WITH REVISIONS APPLIED",
                    "pushed": False,
                }
            ),
            encoding="utf-8",
        )
        if plan_path.exists():
            plan_path.unlink()
        _write_plan(
            repo,
            id6,
            status="reviewed",
            readiness="go-pending-approval",
            create_review_record=True,
        )
        _git(repo, "add", ".aw/records")
        _git(repo, "commit", "-m", f"review {id6}")
        return 0, "sess-review-1", log_path, ["mock-review"]

    def default_verifier(
        *args: Any, **kwargs: Any
    ) -> tuple[int, None, None, list[str]]:
        del args, kwargs
        return 0, None, None, []

    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=False,
            host_labels=host_labels,
            spawn_executor=review_executor,
            spawn_verifier=default_verifier,
            raw_launcher=lambda *a, **k: None,
            run_suite_check=lambda p, s: None,
            process_backlog_close=lambda *a, **k: None,
            driver_module=driver_module,
        )
    return state, item, run_dir


class PerformPolicyTransitionTests(unittest.TestCase):
    """Unit and behavioral tests for lifecycle_policy.perform_policy_transition (E-01 / V-01)."""

    def test_unregistered_site_id_refuses_fail_closed_without_subprocess(self) -> None:
        calls: list[list[str]] = []
        with tempfile.TemporaryDirectory() as td:
            outcome = lp.perform_policy_transition(
                "unregistered.site_bypass",
                Path(td),
                "ipd",
                "reviewed",
                "auto-approved",
                "pln001",
                actor="aw oc run --full-auto",
                message="auto-approved",
                condition_state=lp.ConditionState(is_automated=True),
                argv_builder=lambda args: ["aw", *args],
                run_checked=lambda argv, cwd=None: calls.append(list(argv)),
            )
        self.assertFalse(outcome.permitted)
        self.assertEqual(outcome.closure_kind, "invalid-input")
        self.assertEqual(outcome.verdict.verdict, lp.REFUSE)
        self.assertIn("unregistered", outcome.reason.lower())
        self.assertIsNone(outcome.command)
        self.assertEqual(calls, [])

    def test_refused_transition_runs_no_subprocess(self) -> None:
        calls: list[list[str]] = []
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write_policy(repo, transitions={"ipd:reviewed->auto-approved": "deny"})
            outcome = lp.perform_policy_transition(
                "full_auto.set_plan_approved",
                repo,
                "ipd",
                "reviewed",
                "auto-approved",
                "pln001",
                actor="aw oc run --full-auto",
                message="auto-approved",
                condition_state=lp.ConditionState(is_automated=True),
                argv_builder=lambda args: ["aw", *args],
                run_checked=lambda argv, cwd=None: calls.append(list(argv)),
            )
        self.assertFalse(outcome.permitted)
        self.assertEqual(outcome.closure_kind, "policy-closed")
        self.assertEqual(outcome.verdict.verdict, lp.REFUSE)
        self.assertEqual(
            outcome.remedy_flag, "--policy-allow ipd:reviewed->auto-approved"
        )
        self.assertIsNone(outcome.command)
        self.assertEqual(calls, [])

    def test_contract_closed_refuses_even_with_override_and_runs_no_subprocess(
        self,
    ) -> None:
        calls: list[list[str]] = []
        with tempfile.TemporaryDirectory() as td:
            outcome = lp.perform_policy_transition(
                "full_auto.set_plan_approved",
                Path(td),
                "ipd",
                "reviewed",
                "approved",
                "pln001",
                actor="aw oc run --full-auto",
                message="attempt human approved",
                condition_state=lp.ConditionState(is_automated=True),
                override=lp.PolicyOverride(allow=("ipd:reviewed->approved",)),
                argv_builder=lambda args: ["aw", *args],
                run_checked=lambda argv, cwd=None: calls.append(list(argv)),
            )
        self.assertFalse(outcome.permitted)
        self.assertEqual(outcome.closure_kind, "contract-closed")
        self.assertEqual(outcome.verdict.verdict, lp.REFUSE)
        self.assertEqual(calls, [])

    def test_tightening_override_refuses_under_default_policy(self) -> None:
        calls: list[list[str]] = []
        with tempfile.TemporaryDirectory() as td:
            outcome = lp.perform_policy_transition(
                "full_auto.set_plan_approved",
                Path(td),
                "ipd",
                "reviewed",
                "auto-approved",
                "pln001",
                actor="aw oc run --full-auto",
                message="auto-approved",
                condition_state=lp.ConditionState(is_automated=True),
                override=lp.PolicyOverride(deny=("ipd:reviewed->auto-approved",)),
                argv_builder=lambda args: ["aw", *args],
                run_checked=lambda argv, cwd=None: calls.append(list(argv)),
            )
        self.assertFalse(outcome.permitted)
        self.assertEqual(outcome.closure_kind, "policy-closed")
        self.assertEqual(calls, [])

    def test_command_prefix_builds_canonical_argv_for_order03_and_order04_verbs(
        self,
    ) -> None:
        cases = [
            (
                "full_auto.set_plan_approved",
                "ipd",
                "reviewed",
                "auto-approved",
                None,
                ["set", "auto-approved", "pln001", "--actor", "aw oc run --full-auto"],
                "-m",
            ),
            (
                "runner.promote_reviewed_plan",
                "ipd",
                "to-review",
                "reviewed",
                ("ipd", "set"),
                ["ipd", "set", "reviewed", "pln001", "--actor", "aw oc run model=test"],
                "-m",
            ),
            (
                "runner.driver_finalize",
                "ipd",
                "approved",
                "executed",
                ("ipd", "finalize"),
                ["ipd", "finalize", "pln001", "--actor", "aw oc run model=test"],
                "-m",
            ),
            (
                "runner.spec_implementing",
                "spec",
                "approved",
                "implementing",
                ("specs", "set"),
                ["specs", "set", "pln001", "--status", "implementing", "--yes"],
                "--message",
            ),
            (
                "runner.close_backlog_item",
                "backlog",
                "graduated",
                "done",
                ("backlog", "set"),
                ["backlog", "set", "pln001", "--status", "done", "--yes"],
                "--message",
            ),
        ]
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            for (
                site_id,
                atype,
                old,
                new,
                prefix,
                expected_head,
                msg_flag,
            ) in cases:
                seen: list[list[str]] = []
                actor = (
                    "aw oc run --full-auto"
                    if site_id == "full_auto.set_plan_approved"
                    else "aw oc run model=test"
                )
                outcome = lp.perform_policy_transition(
                    site_id,
                    repo,
                    atype,
                    old,
                    new,
                    "pln001",
                    actor=actor,
                    message="transition note",
                    condition_state=lp.ConditionState(is_automated=True),
                    argv_builder=lambda sub: ["PIN", *sub],
                    run_checked=lambda argv, cwd=None: (seen.append(list(argv)), "ok")[
                        1
                    ],
                    command_prefix=prefix,
                    extra_args=("--json",),
                    commit_flag="--no-commit"
                    if prefix != ("ipd", "finalize")
                    else None,
                )
                self.assertTrue(outcome.permitted, site_id)
                self.assertEqual(outcome.result, "ok")
                self.assertEqual(len(seen), 1, site_id)
                argv = seen[0]
                self.assertEqual(argv[0], "PIN")
                self.assertEqual(
                    argv[1 : 1 + len(expected_head)], expected_head, site_id
                )
                self.assertIn(msg_flag, argv, site_id)
                self.assertEqual(argv[argv.index(msg_flag) + 1], "transition note")
                self.assertEqual(argv[-1], "--json")

    def test_console_script_fallback_preserves_sub_args_and_raises_when_missing(
        self,
    ) -> None:
        for exc_cls in (FileNotFoundError, OSError):
            calls: list[list[str]] = []

            def fake_run(argv: list[str], cwd: Any = None) -> str:
                del cwd
                calls.append(list(argv))
                if argv[0] == "PIN":
                    raise exc_cls("pinned binary failed")
                return "fallback-ok"

            with (
                tempfile.TemporaryDirectory() as td,
                mock.patch.object(lp.shutil, "which", return_value="/usr/bin/aw"),
            ):
                outcome = lp.perform_policy_transition(
                    "full_auto.set_plan_approved",
                    Path(td),
                    "ipd",
                    "reviewed",
                    "auto-approved",
                    "pln001",
                    actor="aw agy run --full-auto",
                    message=runner_shared.FULL_AUTO_APPROVAL_MESSAGE,
                    condition_state=lp.ConditionState(is_automated=True),
                    argv_builder=lambda sub: ["PIN", *sub],
                    run_checked=fake_run,
                    commit_flag="--no-commit",
                    allow_console_fallback=True,
                )
            self.assertTrue(outcome.permitted)
            self.assertTrue(outcome.used_console_fallback)
            self.assertEqual(outcome.result, "fallback-ok")
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0][0], "PIN")
            self.assertEqual(calls[1][0], "aw")
            self.assertEqual(calls[0][1:], calls[1][1:])

        # When `aw` is not on PATH, set_plan_approved surfaces DriverError.
        with (
            tempfile.TemporaryDirectory() as td,
            mock.patch.object(lp.shutil, "which", return_value=None),
        ):
            with self.assertRaises(runner_shared.DriverError) as ctx:
                runner_shared.set_plan_approved(
                    Path(td),
                    "pln001",
                    runner_shared.FULL_AUTO_APPROVAL_MESSAGE,
                    labels=runner_shared.OC_HOST_LABELS,
                    argv_builder=lambda sub: ["PIN", *sub],
                    run_checked=lambda argv, cwd=None: (_ for _ in ()).throw(
                        FileNotFoundError("no python")
                    ),
                )
            self.assertIn("aw command not available", str(ctx.exception))

    def test_fresh_subprocess_import_loads_zero_runner_modules_or_status_set(
        self,
    ) -> None:
        script = (
            "import json, sys; "
            "import agent_workflows.lifecycle_policy as lp; "
            "assert callable(lp.perform_policy_transition); "
            "loaded = sorted(m for m in sys.modules if m.startswith('agent_workflows')); "
            "print(json.dumps(loaded))"
        )
        proc = subprocess.run(
            [sys.executable, "-c", script],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        loaded = json.loads(proc.stdout)
        forbidden = [
            m
            for m in loaded
            if any(
                part == "runner_shared"
                or part == "runners"
                or part == "status_set"
                or part.startswith("run_")
                for part in m.split(".")
            )
        ]
        self.assertEqual(
            forbidden,
            [],
            f"lifecycle_policy imported forbidden modules: {forbidden} (all loaded: {loaded})",
        )


class MultiHostFullAutoDefaultParityTests(unittest.TestCase):
    """Criterion 2 & 8: --full-auto stays unchanged under default policy across all hosts."""

    def _assert_host_wrapper_routes_through_perform_policy_transition(
        self, host_mod: Any, labels: runner_shared.HostLabels, id6: str
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_git_repo(Path(td))
            plan_path = _write_plan(
                repo, id6, status="reviewed", readiness="go-pending-approval"
            )
            _git(repo, "add", ".aw/records")
            _git(repo, "commit", "-m", f"add reviewed {id6}")

            with mock.patch.dict(os.environ, _clean_env(), clear=True):
                outcome = host_mod.set_plan_approved(repo, id6)

            self.assertIsInstance(outcome, lp.TransitionOutcome)
            self.assertTrue(outcome.permitted, host_mod.__name__)
            self.assertEqual(outcome.site_id, "full_auto.set_plan_approved")
            self.assertEqual(outcome.effective_target_status, "auto-approved")
            self.assertIsNotNone(outcome.command)
            assert outcome.command is not None
            self.assertNotIn("--by-human", outcome.command)
            self.assertIn("-m", outcome.command)
            self.assertEqual(
                outcome.command[outcome.command.index("-m") + 1],
                runner_shared.FULL_AUTO_APPROVAL_MESSAGE,
            )

            self.assertEqual(_record_status(repo, id6), "auto-approved")
            self.assertIsNone(_record_fields(repo, id6).get("Approval"))
            self.assertNotIn("Approval:", plan_path.read_text(encoding="utf-8"))

            ev = _latest_transition_event(repo, id6)
            self.assertEqual(ev.get("to"), "auto-approved")
            self.assertEqual(_event_actor_text(ev), labels.full_auto_actor)
            self.assertIn(
                runner_shared.FULL_AUTO_APPROVAL_MESSAGE,
                ev.get("message", ""),
            )
            self.assertNotIn("--by-human", _event_actor_text(ev))
            self.assertEqual(
                _git(
                    repo,
                    "status",
                    "--porcelain",
                    "--",
                    str(plan_path.relative_to(repo)),
                ),
                "",
            )
            self.assertEqual(_git(repo, "diff", "--name-only"), "")

    def test_oc_wrapper_routes_through_perform_policy_transition(self) -> None:
        self._assert_host_wrapper_routes_through_perform_policy_transition(
            oc_runner, runner_shared.OC_HOST_LABELS, "fa0001"
        )

    def test_agy_wrapper_routes_through_perform_policy_transition(self) -> None:
        self._assert_host_wrapper_routes_through_perform_policy_transition(
            agy_runner, runner_shared.AGY_HOST_LABELS, "fa0002"
        )

    def test_kiro_wrapper_routes_through_perform_policy_transition(self) -> None:
        self._assert_host_wrapper_routes_through_perform_policy_transition(
            kiro_runner, runner_shared.KIRO_HOST_LABELS, "fa0003"
        )

    def test_codex_wrapper_routes_through_perform_policy_transition(self) -> None:
        self._assert_host_wrapper_routes_through_perform_policy_transition(
            codex_runner, runner_shared.CODEX_HOST_LABELS, "fa0004"
        )

    def _assert_queue_build_clear_unchanged(
        self, host_mod: Any, labels: runner_shared.HostLabels
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_git_repo(Path(td))
            id6 = "qb0001"
            plan_path = _write_plan(
                repo, id6, status="reviewed", readiness="go-pending-approval"
            )
            _git(repo, "add", ".aw/records")
            _git(repo, "commit", "-m", "add reviewed plan")

            args = host_mod.build_parser().parse_args(
                [
                    "start",
                    id6,
                    "--full-auto",
                    "--prepare-only",
                    "--repo",
                    str(repo),
                ]
            )
            with mock.patch.dict(os.environ, _clean_env(), clear=True):
                run_dir = host_mod.initialize_run(args)

            state = runner_shared.load_state(run_dir)
            self.assertEqual(len(state["queue"]), 1)
            q_item = state["queue"][0]
            self.assertEqual(q_item["id6"], id6)
            self.assertEqual(q_item["initial_status"], "auto-approved")
            self.assertEqual(q_item["action"], "execute")
            self.assertEqual(q_item["status"], "queued")
            self.assertFalse(q_item.get(runner_shared.NEEDS_INPUT_KEY))

            ev = _latest_transition_event(repo, id6)
            self.assertEqual(ev.get("to"), "auto-approved")
            self.assertEqual(_event_actor_text(ev), labels.full_auto_actor)
            self.assertNotIn("Approval:", plan_path.read_text(encoding="utf-8"))

    def test_queue_build_clear_unchanged_under_default_policy_on_oc(self) -> None:
        self._assert_queue_build_clear_unchanged(
            oc_runner, runner_shared.OC_HOST_LABELS
        )

    def test_queue_build_clear_unchanged_under_default_policy_on_agy(self) -> None:
        self._assert_queue_build_clear_unchanged(
            agy_runner, runner_shared.AGY_HOST_LABELS
        )

    def _assert_post_review_clear_and_redispatch_unchanged(
        self, host_mod: Any, labels: runner_shared.HostLabels
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_git_repo(Path(td))
            id6 = "pr0001"
            plan_path = _write_plan(
                repo,
                id6,
                status="to-review",
                readiness=None,
                create_review_record=False,
            )
            _git(repo, "add", ".aw/records")
            _git(repo, "commit", "-m", "add to-review plan")

            state, item, run_dir = _drive_post_review_turn(
                repo,
                plan_path,
                id6,
                driver_module=host_mod,
                host_labels=labels,
                full_auto=True,
            )

            self.assertEqual(item["action"], "execute", host_mod.__name__)
            self.assertEqual(item["status"], "queued", host_mod.__name__)
            self.assertTrue(item.get("auto_approved"), host_mod.__name__)
            self.assertFalse(item.get(runner_shared.NEEDS_INPUT_KEY))

            ev = _latest_transition_event(repo, id6)
            self.assertEqual(ev.get("to"), "auto-approved")
            self.assertEqual(_event_actor_text(ev), labels.full_auto_actor)
            self.assertNotIn("Approval:", plan_path.read_text(encoding="utf-8"))

            run_events = _read_jsonl(run_dir / "events.jsonl")
            event_names = [e.get("event") for e in run_events]
            self.assertIn("ipd-auto-approved", event_names)
            self.assertNotIn("ipd-auto-approve-refused", event_names)

    def test_post_review_clear_and_redispatch_unchanged_under_default_policy_on_oc(
        self,
    ) -> None:
        self._assert_post_review_clear_and_redispatch_unchanged(
            oc_runner, runner_shared.OC_HOST_LABELS
        )

    def test_post_review_clear_and_redispatch_unchanged_under_default_policy_on_agy(
        self,
    ) -> None:
        self._assert_post_review_clear_and_redispatch_unchanged(
            agy_runner, runner_shared.AGY_HOST_LABELS
        )


class MultiHostFullAutoPolicyClosedAndOverrideTests(unittest.TestCase):
    """Policy-closed refusal, non-re-dispatch, single override recording, and test-double compat."""

    def _assert_policy_closed_queue_build_refuses(self, host_mod: Any) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_git_repo(Path(td))
            id6 = "qb0002"
            _write_plan(repo, id6, status="reviewed", readiness="go-pending-approval")
            _write_policy(repo, transitions={"ipd:reviewed->auto-approved": "deny"})
            _git(repo, "add", ".aw/records", ".aw/config")
            _git(repo, "commit", "-m", "add reviewed plan and closed policy")
            head_before = _git(repo, "rev-parse", "HEAD")

            args = host_mod.build_parser().parse_args(
                [
                    "start",
                    id6,
                    "--full-auto",
                    "--prepare-only",
                    "--repo",
                    str(repo),
                ]
            )
            with (
                mock.patch.dict(os.environ, _clean_env(), clear=True),
                mock.patch.object(runner_shared, "integration_lock") as mock_lock,
            ):
                run_dir = host_mod.initialize_run(args)

            non_turn_lock_calls = [
                c
                for c in mock_lock.call_args_list
                if not str(c.kwargs.get("holder_label") or "").startswith(
                    "turn-recording:"
                )
            ]
            self.assertEqual(non_turn_lock_calls, [])
            self.assertEqual(_git(repo, "rev-parse", "HEAD"), head_before)
            self.assertEqual(_record_status(repo, id6), "reviewed")

            state = runner_shared.load_state(run_dir)
            q_item = state["queue"][0]
            self.assertEqual(q_item["initial_status"], "reviewed")
            self.assertEqual(q_item["status"], "reviewed")
            self.assertTrue(q_item.get(runner_shared.NEEDS_INPUT_KEY))
            refusal = q_item.get("auto_approve_refused")
            self.assertIsInstance(refusal, dict)
            assert isinstance(refusal, dict)
            self.assertEqual(refusal.get("site_id"), "full_auto.set_plan_approved")
            self.assertEqual(refusal.get("closure_kind"), "policy-closed")
            self.assertIn(
                "policy-closed", q_item.get("policy_refusal_reason", "").lower()
            )

            refused_events = [
                e
                for e in _read_jsonl(run_dir / "events.jsonl")
                if e.get("event") == "ipd-auto-approve-refused"
            ]
            self.assertEqual(len(refused_events), 1)
            self.assertEqual(refused_events[0]["id6"], id6)
            self.assertEqual(
                refused_events[0]["site_id"], "full_auto.set_plan_approved"
            )
            self.assertEqual(refused_events[0]["closure_kind"], "policy-closed")

    def test_policy_closed_queue_build_refuses_without_lock_or_git_mutation_on_oc(
        self,
    ) -> None:
        self._assert_policy_closed_queue_build_refuses(oc_runner)

    def test_policy_closed_queue_build_refuses_without_lock_or_git_mutation_on_agy(
        self,
    ) -> None:
        self._assert_policy_closed_queue_build_refuses(agy_runner)

    def _assert_policy_closed_post_review_refuses(
        self, host_mod: Any, labels: runner_shared.HostLabels
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_git_repo(Path(td))
            id6 = "pr0002"
            plan_path = _write_plan(
                repo,
                id6,
                status="to-review",
                readiness=None,
                create_review_record=False,
            )
            _write_policy(repo, transitions={"ipd:reviewed->auto-approved": "deny"})
            _git(repo, "add", ".aw/records", ".aw/config")
            _git(repo, "commit", "-m", "add to-review plan and closed policy")

            with mock.patch.object(runner_shared, "integration_lock") as mock_lock:
                state, item, run_dir = _drive_post_review_turn(
                    repo,
                    plan_path,
                    id6,
                    driver_module=host_mod,
                    host_labels=labels,
                    full_auto=True,
                )

            non_turn_lock_calls = [
                c
                for c in mock_lock.call_args_list
                if not str(c.kwargs.get("holder_label") or "").startswith(
                    "turn-recording:"
                )
            ]
            self.assertEqual(non_turn_lock_calls, [])
            self.assertEqual(_record_status(repo, id6), "reviewed")

            # Must NOT re-dispatch to execute/queued.
            self.assertEqual(item["action"], "review", host_mod.__name__)
            self.assertEqual(item["status"], "reviewed", host_mod.__name__)
            self.assertFalse(item.get("auto_approved", False))
            self.assertTrue(item.get(runner_shared.NEEDS_INPUT_KEY))

            persisted = runner_shared.load_state(run_dir)["queue"][0]
            self.assertEqual(persisted["action"], "review")
            self.assertEqual(persisted["status"], "reviewed")
            self.assertTrue(persisted.get(runner_shared.NEEDS_INPUT_KEY))

            run_events = _read_jsonl(run_dir / "events.jsonl")
            refused_events = [
                e for e in run_events if e.get("event") == "ipd-auto-approve-refused"
            ]
            self.assertEqual(len(refused_events), 1, host_mod.__name__)
            self.assertEqual(refused_events[0]["id6"], id6)
            self.assertEqual(
                refused_events[0]["site_id"], "full_auto.set_plan_approved"
            )
            self.assertEqual(refused_events[0]["closure_kind"], "policy-closed")
            self.assertTrue(refused_events[0]["reason"].strip())
            self.assertNotIn("ipd-auto-approved", [e.get("event") for e in run_events])

    def test_policy_closed_post_review_refuses_without_redispatch_on_oc(self) -> None:
        self._assert_policy_closed_post_review_refuses(
            oc_runner, runner_shared.OC_HOST_LABELS
        )

    def test_policy_closed_post_review_refuses_without_redispatch_on_agy(self) -> None:
        self._assert_policy_closed_post_review_refuses(
            agy_runner, runner_shared.AGY_HOST_LABELS
        )

    def _assert_loosening_override_reopens_and_records_once(
        self, host_mod: Any, labels: runner_shared.HostLabels
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = _init_git_repo(Path(td))
            id6 = "ov0001"
            plan_path = _write_plan(
                repo, id6, status="reviewed", readiness="go-pending-approval"
            )
            _write_policy(repo, transitions={"ipd:reviewed->auto-approved": "deny"})
            _git(repo, "add", ".aw/records", ".aw/config")
            _git(repo, "commit", "-m", "add reviewed plan and closed policy")

            override = lp.PolicyOverride(allow=("ipd:reviewed->auto-approved",))
            with mock.patch.dict(os.environ, _clean_env(), clear=True):
                outcome = host_mod.set_plan_approved(
                    repo, id6, policy_override=override
                )

            self.assertTrue(outcome.permitted)
            self.assertEqual(
                outcome.effective_overrides, ("ipd:reviewed->auto-approved",)
            )
            self.assertEqual(_record_status(repo, id6), "auto-approved")
            self.assertNotIn("Approval:", plan_path.read_text(encoding="utf-8"))

            ev = _latest_transition_event(repo, id6)
            self.assertEqual(_event_actor_text(ev), labels.full_auto_actor)
            self.assertIn("policy-allow", ev.get("overrides") or [])
            self.assertEqual(
                (ev.get("overrides") or []).count("policy-allow"),
                1,
                f"override was double-recorded in event overrides: {ev!r}",
            )
            msg = ev.get("message", "")
            self.assertEqual(
                msg.count(
                    "[lifecycle policy override: --policy-allow ipd:reviewed->auto-approved]"
                ),
                1,
                f"override note was double-appended in message: {msg!r}",
            )
            # Verify the serialized transition event carries the override token once.
            serialized = json.dumps(ev, sort_keys=True)
            self.assertEqual(
                serialized.count("--policy-allow ipd:reviewed->auto-approved"),
                1,
                f"override was double-appended in transition event: {serialized!r}",
            )
            # Verify the CLI argv itself passed base actor (not double-appended) + one --policy-allow.
            assert outcome.command is not None
            actor_arg = outcome.command[outcome.command.index("--actor") + 1]
            self.assertEqual(actor_arg, labels.full_auto_actor)
            self.assertEqual(outcome.command.count("--policy-allow"), 1)

    def test_loosening_override_reopens_and_records_actor_once_on_oc(self) -> None:
        self._assert_loosening_override_reopens_and_records_once(
            oc_runner, runner_shared.OC_HOST_LABELS
        )

    def test_loosening_override_reopens_and_records_actor_once_on_agy(self) -> None:
        self._assert_loosening_override_reopens_and_records_once(
            agy_runner, runner_shared.AGY_HOST_LABELS
        )

    def test_legacy_none_returning_set_plan_approved_double_stays_compatible(
        self,
    ) -> None:
        # 1. Queue-build site with legacy fake returning None.
        with tempfile.TemporaryDirectory() as td:
            repo = _init_git_repo(Path(td))
            id6 = "lg0001"
            _write_plan(repo, id6, status="reviewed", readiness="go-pending-approval")
            _git(repo, "add", ".aw/records")
            _git(repo, "commit", "-m", "add reviewed plan")

            seen_calls: list[tuple[Path, str]] = []

            orig_set_plan_approved = oc_runner.set_plan_approved

            def legacy_none_approve(r: Path, i: str) -> None:
                seen_calls.append((r, i))
                orig_set_plan_approved(r, i)
                return None

            args = oc_runner.build_parser().parse_args(
                ["start", id6, "--full-auto", "--prepare-only", "--repo", str(repo)]
            )
            with (
                mock.patch.dict(os.environ, _clean_env(), clear=True),
                mock.patch.object(
                    oc_runner, "set_plan_approved", side_effect=legacy_none_approve
                ),
            ):
                run_dir = oc_runner.initialize_run(args)

            self.assertEqual(len(seen_calls), 1)
            q_item = runner_shared.load_state(run_dir)["queue"][0]
            self.assertEqual(q_item["initial_status"], "auto-approved")
            self.assertEqual(q_item["action"], "execute")
            self.assertEqual(q_item["status"], "queued")

        # 2. Post-review site with legacy fake returning None.
        with tempfile.TemporaryDirectory() as td:
            repo = _init_git_repo(Path(td))
            id6 = "lg0002"
            plan_path = _write_plan(
                repo,
                id6,
                status="to-review",
                readiness=None,
                create_review_record=False,
            )
            _git(repo, "add", ".aw/records")
            _git(repo, "commit", "-m", "add to-review plan")

            fake_mod = types.ModuleType("legacy_driver")
            fake_mod.set_plan_approved = lambda r, i: None

            _, item, _ = _drive_post_review_turn(
                repo,
                plan_path,
                id6,
                driver_module=fake_mod,
                host_labels=runner_shared.OC_HOST_LABELS,
                full_auto=True,
            )
            self.assertEqual(item["action"], "execute")
            self.assertEqual(item["status"], "queued")
            self.assertTrue(item.get("auto_approved"))


if __name__ == "__main__":
    unittest.main()
