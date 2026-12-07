"""Behavioral tests for `aw agy run audit` and shared audit-runner parity (52hoh-kes43, 27sum-pek43).

Covers:
1. End-to-end Antigravity audit persistence (`state.json`, verdict JSON, exit 0, plan byte-identity).
2. Worktree isolation default, preservation on exit, `--no-isolate-worktree`, and allocation-failure refusal.
3. Diff basis precedence (`--base` operator > surviving begin-receipt `base_head` > `none`) and
   audit prompt `diff_basis` schema bijection (`receipt|operator|none`, AC-3).
4. Missing-verdict handling (exit 1, `status="no-verdict"`).
5. `AGY_HOST_LABELS` audit prompt content, in-run byte-identity, and `TELEMETRY_PHASE_VALIDATE`.
6. Same-second run-directory collision handling.
7. `agy_runipd._audit_launch_options` profile resolution, cross-runner `verify_with` fallback,
   `agy_models.resolve_agy_default_model()` fallback, and `run_agy_turn` `--model` argv propagation.
8. CLI dispatch via `aw agy run audit`, `aw antigravity run audit`, and `aw agy runipd audit`.
9. OpenCode characterization parity and monkeypatch-seam preservation through `runner_shared`.
10. Single-composer verifier prompt delegation across `oc`, `agy`, and `kiro`, OpenCode in-run
    byte-identity parity, and verbatim shared-clause reuse between in-run and audit prompts (AC-7, AC-8).
"""

from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

from agent_workflows import (
    agy_models,
    cli,
    ipd_lifecycle,
    runner_profiles,
    runner_shared,
)
from agent_workflows.runners import (
    agy as agy_runipd,
    kiro as kiro_runipd,
    oc as oc_runipd,
)
from tests.record_builder import RecordBuilder
from tests.support import init_repo


def _init_repo_with_executed_plan(
    repo: Path,
    *,
    setid: str = "demo",
    id6: str = "ex0001",
    slug: str = "finished",
) -> Path:
    """Create a committed git repo containing one plan under `.aw/records/plans/executed/`."""
    init_repo(repo)
    (repo / ".gitignore").write_text(
        ".aw/state/\n.aw/worktrees/\n.aw/records/runs/\n", encoding="utf-8"
    )
    pending_path = RecordBuilder(repo).plan(
        id6=id6,
        set_name=setid,
        order=1,
        when="2026-09-08",
        slug=slug,
        title="Finished demo plan",
        status="executed",
        scope_paths="src/",
        author="test",
    )
    assert isinstance(pending_path, Path)
    executed_dir = repo / ".aw" / "records" / "plans" / "executed"
    executed_dir.mkdir(parents=True, exist_ok=True)
    executed_path = executed_dir / pending_path.name
    pending_path.rename(executed_path)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-qm", "initial executed plan"],
        cwd=repo,
        check=True,
        capture_output=True,
    )
    return executed_path


def _make_fake_agy_turn(
    *,
    verdict_payload: dict[str, Any] | None = None,
    write_in_worktree: bool = False,
    exit_code: int = 0,
    calls: list[dict[str, Any]] | None = None,
):
    """Build a recording stub for `agy_runipd.run_agy_turn`."""

    def _fake_turn(
        state: dict[str, Any],
        run_dir: Path,
        item: dict[str, Any],
        prompt_path: Path,
        attempt_no: int,
        session_id: str | None,
        use_continue: bool,
        log_suffix: str = "",
        label_suffix: str = "",
        work_dir: str | None = None,
        tracker: Any = None,
        telemetry_phase: str = runner_shared.TELEMETRY_PHASE_EXECUTE,
    ) -> tuple[int, str | None, Path, list[str]]:
        if calls is not None:
            calls.append(
                {
                    "state": state,
                    "run_dir": run_dir,
                    "item": item,
                    "prompt_path": prompt_path,
                    "prompt_text": prompt_path.read_text(encoding="utf-8"),
                    "attempt_no": attempt_no,
                    "session_id": session_id,
                    "use_continue": use_continue,
                    "log_suffix": log_suffix,
                    "label_suffix": label_suffix,
                    "work_dir": work_dir,
                    "telemetry_phase": telemetry_phase,
                }
            )
        log_path = run_dir / "sessions" / f"01-{item['id6']}-attempt1-audit.log"
        log_path.write_text("audit session log\n", encoding="utf-8")
        if verdict_payload is not None:
            verdict_path = run_dir / "outcomes" / f"01-{item['id6']}-verification.json"
            if write_in_worktree and work_dir:
                repo_root = Path(state["repo"])
                target_path = Path(work_dir) / verdict_path.relative_to(repo_root)
            else:
                target_path = verdict_path
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(json.dumps(verdict_payload), encoding="utf-8")
        return exit_code, "agy-session-1", log_path, ["agy", "-p", "..."]

    return _fake_turn


class AgyRunAuditBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp_dir.name)
        self.plan_path = _init_repo_with_executed_plan(
            self.repo, setid="reverify", id6="ex0001"
        )
        self.plan_bytes_before = self.plan_path.read_bytes()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_valid_executed_plan_audit_persists_state_verdict_and_preserves_plan_and_lane(
        self,
    ):
        calls: list[dict[str, Any]] = []
        verdict = {
            "schema_version": 1,
            "id6": "ex0001",
            "verdict": "VERIFIED",
            "summary": "All claims match repository state.",
            "evidence": ["checked files"],
            "tests_run": ["pytest"],
            "corrections_made": [],
            "findings_filed": ["abc123"],
            "diff_basis": "none",
        }
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(
                agy_runipd,
                "run_agy_turn",
                side_effect=_make_fake_agy_turn(verdict_payload=verdict, calls=calls),
            ),
            mock.patch.object(
                runner_shared,
                "teardown_isolation_worktree",
                side_effect=AssertionError("audit must never tear down its lane"),
            ),
            mock.patch.object(
                agy_runipd, "_audit_launch_options", return_value={"auto": True}
            ),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = agy_runipd.main(["audit", "ex0001", "--repo", os.fspath(self.repo)])

        self.assertEqual(rc, 0, f"stderr={err.getvalue()}")
        self.assertEqual(err.getvalue(), "")
        self.assertEqual(len(calls), 1)
        call = calls[0]
        self.assertEqual(call["attempt_no"], 1)
        self.assertIsNone(call["session_id"])
        self.assertFalse(call["use_continue"])
        self.assertEqual(call["log_suffix"], "audit")
        self.assertEqual(call["label_suffix"], "audit")
        self.assertEqual(
            call["telemetry_phase"], runner_shared.TELEMETRY_PHASE_VALIDATE
        )
        self.assertIsNotNone(call["work_dir"])
        lane_path = Path(call["work_dir"])
        self.assertTrue(lane_path.is_dir(), "isolated audit lane must be preserved")
        self.assertIn("lane preserved:", out.getvalue())
        self.assertIn("VERIFIED", out.getvalue())
        self.assertIn("findings filed: abc123", out.getvalue())

        run_dir = call["run_dir"]
        state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["kind"], "audit")
        self.assertEqual(state["queue"][0]["action"], "audit")
        self.assertEqual(state["queue"][0]["status"], "audited")
        self.assertEqual(state["audit"]["diff_basis"], "none")
        self.assertEqual(state["audit"]["verdict"]["verdict"], "VERIFIED")
        self.assertIsNotNone(state["audit"]["lane"])
        self.assertEqual(Path(state["audit"]["lane"]["path"]), lane_path)

        verdict_file = run_dir / "outcomes" / "01-ex0001-verification.json"
        self.assertTrue(verdict_file.is_file())
        self.assertEqual(
            json.loads(verdict_file.read_text(encoding="utf-8"))["verdict"], "VERIFIED"
        )
        self.assertEqual(
            self.plan_path.read_bytes(),
            self.plan_bytes_before,
            "audited plan document must remain byte-identical",
        )

    def test_worktree_relative_verdict_fallback_is_loaded(self):
        calls: list[dict[str, Any]] = []
        verdict = {
            "schema_version": 1,
            "id6": "ex0001",
            "verdict": "VERIFIED",
            "summary": "Written inside worktree.",
            "evidence": [],
            "tests_run": [],
            "corrections_made": [],
        }
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(
                agy_runipd,
                "run_agy_turn",
                side_effect=_make_fake_agy_turn(
                    verdict_payload=verdict, write_in_worktree=True, calls=calls
                ),
            ),
            mock.patch.object(
                agy_runipd, "_audit_launch_options", return_value={"auto": True}
            ),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = agy_runipd.main(["audit", "ex0001", "--repo", os.fspath(self.repo)])

        self.assertEqual(rc, 0, f"stderr={err.getvalue()}")
        state = json.loads((calls[0]["run_dir"] / "state.json").read_text("utf-8"))
        self.assertEqual(state["queue"][0]["status"], "audited")
        self.assertEqual(
            state["audit"]["verdict"]["summary"], "Written inside worktree."
        )

    def test_no_isolate_worktree_runs_with_work_dir_none(self):
        calls: list[dict[str, Any]] = []
        verdict = {
            "schema_version": 1,
            "id6": "ex0001",
            "verdict": "VERIFIED",
            "summary": "Shared checkout opt-out.",
            "evidence": [],
            "tests_run": [],
            "corrections_made": [],
        }
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(
                runner_shared,
                "allocate_isolation_worktree",
                side_effect=AssertionError(
                    "--no-isolate-worktree must not allocate a worktree"
                ),
            ),
            mock.patch.object(
                agy_runipd,
                "run_agy_turn",
                side_effect=_make_fake_agy_turn(verdict_payload=verdict, calls=calls),
            ),
            mock.patch.object(
                agy_runipd, "_audit_launch_options", return_value={"auto": True}
            ),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = agy_runipd.main(
                [
                    "audit",
                    "ex0001",
                    "--no-isolate-worktree",
                    "--repo",
                    os.fspath(self.repo),
                ]
            )

        self.assertEqual(rc, 0, f"stderr={err.getvalue()}")
        self.assertEqual(len(calls), 1)
        self.assertIsNone(calls[0]["work_dir"])
        self.assertIn("--no-isolate-worktree", out.getvalue())
        state = json.loads((calls[0]["run_dir"] / "state.json").read_text("utf-8"))
        self.assertIsNone(state["audit"]["lane"])

    def test_worktree_allocation_failure_refuses_without_launching_turn(self):
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(
                runner_shared,
                "allocate_isolation_worktree",
                side_effect=RuntimeError("simulated git worktree failure"),
            ),
            mock.patch.object(
                agy_runipd,
                "run_agy_turn",
                side_effect=AssertionError(
                    "must not launch audit turn in primary checkout on worktree failure"
                ),
            ),
            mock.patch.object(
                agy_runipd, "_audit_launch_options", return_value={"auto": True}
            ),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = agy_runipd.main(["audit", "ex0001", "--repo", os.fspath(self.repo)])

        self.assertEqual(rc, 1)
        self.assertIn("could not allocate an isolated worktree", err.getvalue())
        self.assertIn("simulated git worktree failure", err.getvalue())
        self.assertIn("--no-isolate-worktree", err.getvalue())

    def test_diff_basis_precedence_operator_over_receipt_over_none(self):
        verdict = {
            "schema_version": 1,
            "id6": "ex0001",
            "verdict": "VERIFIED",
            "summary": "ok",
            "evidence": [],
            "tests_run": [],
            "corrections_made": [],
        }

        # 1. Absent receipt and no --base -> none
        calls_none: list[dict[str, Any]] = []
        with (
            mock.patch.object(
                agy_runipd,
                "run_agy_turn",
                side_effect=_make_fake_agy_turn(
                    verdict_payload=verdict, calls=calls_none
                ),
            ),
            mock.patch.object(
                agy_runipd, "_audit_launch_options", return_value={"auto": True}
            ),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            rc = agy_runipd.main(
                [
                    "audit",
                    "ex0001",
                    "--no-isolate-worktree",
                    "--repo",
                    os.fspath(self.repo),
                ]
            )
        self.assertEqual(rc, 0)
        state_none = json.loads(
            (calls_none[0]["run_dir"] / "state.json").read_text("utf-8")
        )
        self.assertEqual(state_none["audit"]["diff_basis"], "none")
        self.assertIn("NONE. No begin receipt survives", calls_none[0]["prompt_text"])

        # 2. Surviving begin receipt -> receipt
        receipt_path = ipd_lifecycle.receipt_path_for(self.repo, "ex0001")
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(
            json.dumps({"id": "ex0001", "base_head": "deadbeef1234"}),
            encoding="utf-8",
        )
        calls_receipt: list[dict[str, Any]] = []
        with (
            mock.patch.object(
                agy_runipd,
                "run_agy_turn",
                side_effect=_make_fake_agy_turn(
                    verdict_payload=verdict, calls=calls_receipt
                ),
            ),
            mock.patch.object(
                agy_runipd, "_audit_launch_options", return_value={"auto": True}
            ),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            rc = agy_runipd.main(
                [
                    "audit",
                    "ex0001",
                    "--no-isolate-worktree",
                    "--repo",
                    os.fspath(self.repo),
                ]
            )
        self.assertEqual(rc, 0)
        state_receipt = json.loads(
            (calls_receipt[0]["run_dir"] / "state.json").read_text("utf-8")
        )
        self.assertEqual(state_receipt["audit"]["diff_basis"], "receipt")
        self.assertIn("deadbeef1234", state_receipt["audit"]["diff_basis_detail"])
        self.assertIn("deadbeef1234", calls_receipt[0]["prompt_text"])

        # 3. Both receipt and --base -> operator wins
        calls_op: list[dict[str, Any]] = []
        with (
            mock.patch.object(
                agy_runipd,
                "run_agy_turn",
                side_effect=_make_fake_agy_turn(
                    verdict_payload=verdict, calls=calls_op
                ),
            ),
            mock.patch.object(
                agy_runipd, "_audit_launch_options", return_value={"auto": True}
            ),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            rc = agy_runipd.main(
                [
                    "audit",
                    "ex0001",
                    "--base",
                    "HEAD~1",
                    "--no-isolate-worktree",
                    "--repo",
                    os.fspath(self.repo),
                ]
            )
        self.assertEqual(rc, 0)
        state_op = json.loads(
            (calls_op[0]["run_dir"] / "state.json").read_text("utf-8")
        )
        self.assertEqual(state_op["audit"]["diff_basis"], "operator")
        self.assertIn("HEAD~1", state_op["audit"]["diff_basis_detail"])
        self.assertIn("HEAD~1", calls_op[0]["prompt_text"])

    def test_missing_verdict_exits_one_and_marks_no_verdict(self):
        calls: list[dict[str, Any]] = []
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(
                agy_runipd,
                "run_agy_turn",
                side_effect=_make_fake_agy_turn(
                    verdict_payload=None, exit_code=0, calls=calls
                ),
            ),
            mock.patch.object(
                agy_runipd, "_audit_launch_options", return_value={"auto": True}
            ),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = agy_runipd.main(
                [
                    "audit",
                    "ex0001",
                    "--no-isolate-worktree",
                    "--repo",
                    os.fspath(self.repo),
                ]
            )

        self.assertEqual(rc, 1)
        self.assertIn("wrote no verdict", err.getvalue())
        state = json.loads((calls[0]["run_dir"] / "state.json").read_text("utf-8"))
        self.assertEqual(state["queue"][0]["status"], "no-verdict")

    def test_agy_audit_prompt_labels_prohibitions_and_in_run_byte_identity(self):
        run_dir = self.repo / ".aw" / "records" / "runs" / "run-prompt-check"
        run_dir.mkdir(parents=True, exist_ok=True)
        item = {"position": 1, "id6": "ex0001", "setid": "reverify"}
        state = {"run_id": "run-prompt-check", "options": {"self_finalize": True}}

        in_run_default = agy_runipd.build_verifier_prompt(
            item, state, run_dir, self.plan_path
        )
        in_run_explicit_false = agy_runipd.build_verifier_prompt(
            item, state, run_dir, self.plan_path, audit=False
        )
        in_run_shared = runner_shared.build_verifier_prompt(
            item,
            state,
            run_dir,
            self.plan_path,
            labels=runner_shared.AGY_HOST_LABELS,
        )
        self.assertEqual(in_run_default, in_run_explicit_false)
        self.assertEqual(in_run_default, in_run_shared)

        audit_prompt = agy_runipd.build_verifier_prompt(
            item,
            state,
            run_dir,
            self.plan_path,
            audit=True,
            diff_basis="OPERATOR-SUPPLIED revision `HEAD~2`",
        )
        self.assertIn("fresh Antigravity session", audit_prompt)
        self.assertIn("`run_command`", audit_prompt)
        self.assertIn(
            "Do NOT edit, re-status, move, or add any commit to the plan file itself",
            audit_prompt,
        )
        self.assertIn("aw backlog new", audit_prompt)
        self.assertIn("OPERATOR-SUPPLIED revision `HEAD~2`", audit_prompt)
        self.assertNotIn("Execution Outcome JSON:", audit_prompt)

    def test_two_consecutive_audits_within_one_second_mint_distinct_run_dirs(self):
        calls: list[dict[str, Any]] = []
        verdict = {
            "schema_version": 1,
            "id6": "ex0001",
            "verdict": "VERIFIED",
            "summary": "ok",
            "evidence": [],
            "tests_run": [],
            "corrections_made": [],
        }
        with (
            mock.patch.object(
                runner_shared, "new_run_id", return_value="run-20261204T000000Z-4242"
            ),
            mock.patch.object(
                agy_runipd,
                "run_agy_turn",
                side_effect=_make_fake_agy_turn(verdict_payload=verdict, calls=calls),
            ),
            mock.patch.object(
                agy_runipd, "_audit_launch_options", return_value={"auto": True}
            ),
            redirect_stdout(io.StringIO()),
            redirect_stderr(io.StringIO()),
        ):
            rc1 = agy_runipd.main(
                [
                    "audit",
                    "ex0001",
                    "--no-isolate-worktree",
                    "--repo",
                    os.fspath(self.repo),
                ]
            )
            rc2 = agy_runipd.main(
                [
                    "audit",
                    "ex0001",
                    "--no-isolate-worktree",
                    "--repo",
                    os.fspath(self.repo),
                ]
            )

        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)
        self.assertEqual(len(calls), 2)
        self.assertNotEqual(calls[0]["run_dir"], calls[1]["run_dir"])
        self.assertEqual(calls[0]["run_dir"].name, "run-20261204T000000Z-4242")
        self.assertEqual(calls[1]["run_dir"].name, "run-20261204T000000Z-4242-2")
        self.assertTrue((calls[0]["run_dir"] / "state.json").is_file())
        self.assertTrue((calls[1]["run_dir"] / "state.json").is_file())

    def test_cli_dispatch_spellings_reach_agy_audit(self):
        for prefix in (
            ["agy", "run"],
            ["antigravity", "run"],
            ["agy", "runipd"],
        ):
            with self.subTest(prefix=prefix):
                calls: list[dict[str, Any]] = []
                verdict = {
                    "schema_version": 1,
                    "id6": "ex0001",
                    "verdict": "VERIFIED",
                    "summary": "dispatched",
                    "evidence": [],
                    "tests_run": [],
                    "corrections_made": [],
                }
                with (
                    mock.patch.object(
                        agy_runipd,
                        "run_agy_turn",
                        side_effect=_make_fake_agy_turn(
                            verdict_payload=verdict, calls=calls
                        ),
                    ),
                    mock.patch.object(
                        agy_runipd, "_audit_launch_options", return_value={"auto": True}
                    ),
                    redirect_stdout(io.StringIO()),
                    redirect_stderr(io.StringIO()),
                ):
                    rc = cli.main(
                        [
                            *prefix,
                            "audit",
                            "ex0001",
                            "--no-isolate-worktree",
                            "--repo",
                            os.fspath(self.repo),
                        ]
                    )
                self.assertEqual(rc, 0)
                self.assertEqual(len(calls), 1)


class AgyAuditLaunchOptionsTests(unittest.TestCase):
    def test_resolves_agy_verify_with_profile_override(self):
        cfg = runner_profiles.from_document(
            {
                "schema_version": 3,
                "defaults": {"profiles": {"agy": "agy-exec"}},
                "profiles": {
                    "agy-exec": {
                        "runner": "agy",
                        "model": "gemini-4-flash",
                        "verify_with": "agy-verify",
                    },
                    "agy-verify": {
                        "runner": "agy",
                        "model": "gemini-4-neon",
                    },
                },
            }
        )
        args = argparse.Namespace(agy_executable="/usr/local/bin/agy", effort="high")
        with (
            mock.patch.object(runner_profiles, "load", return_value=cfg),
            mock.patch.object(
                agy_models,
                "resolve_agy_default_model",
                return_value=("settings-fallback", "settings.json"),
            ),
        ):
            opts = agy_runipd._audit_launch_options(args)

        self.assertEqual(opts["auto"], True)
        self.assertEqual(opts["model"], "gemini-4-neon")
        self.assertNotIn("explicit_model", opts)
        self.assertEqual(opts["agy_executable"], "/usr/local/bin/agy")
        self.assertEqual(opts["effort"], "high")

    def test_cross_runner_defaults_verify_with_falls_back_to_agy_default_profile(self):
        cfg = runner_profiles.from_document(
            {
                "schema_version": 3,
                "defaults": {
                    "profiles": {"agy": "agy-exec", "oc": "oc-exec"},
                    "verify_with": "oc-opus",
                },
                "profiles": {
                    "agy-exec": {"runner": "agy", "model": "gemini-4-exec"},
                    "oc-exec": {"runner": "oc", "model": "anthropic/claude-sonnet"},
                    "oc-opus": {"runner": "oc", "model": "anthropic/claude-opus"},
                },
            }
        )
        args = argparse.Namespace()
        with (
            mock.patch.object(runner_profiles, "load", return_value=cfg),
            mock.patch.object(
                agy_models,
                "resolve_agy_default_model",
                return_value=("settings-fallback", "settings.json"),
            ),
        ):
            opts = agy_runipd._audit_launch_options(args)

        self.assertEqual(opts["model"], "gemini-4-exec")
        self.assertNotIn("explicit_model", opts)

    def test_cross_runner_roles_verify_falls_back_to_agy_default_profile(self):
        cfg = runner_profiles.from_document(
            {
                "schema_version": 3,
                "defaults": {"profiles": {"agy": "agy-exec"}},
                "roles": {"verify": "oc-opus"},
                "profiles": {
                    "agy-exec": {"runner": "agy", "model": "gemini-4-exec"},
                    "oc-opus": {"runner": "oc", "model": "anthropic/claude-opus"},
                },
            }
        )
        args = argparse.Namespace()
        with (
            mock.patch.object(runner_profiles, "load", return_value=cfg),
            mock.patch.object(
                agy_models,
                "resolve_agy_default_model",
                return_value=("settings-fallback", "settings.json"),
            ),
        ):
            opts = agy_runipd._audit_launch_options(args)

        self.assertEqual(opts["model"], "gemini-4-exec")
        self.assertNotIn("explicit_model", opts)

    def test_falls_back_to_agy_models_default_and_passes_model_flag_to_run_agy_turn(
        self,
    ):
        empty_cfg = runner_profiles.empty_config()
        args = argparse.Namespace()
        with (
            mock.patch.object(runner_profiles, "load", return_value=empty_cfg),
            mock.patch.object(
                agy_models,
                "resolve_agy_default_model",
                return_value=("gemini-4-from-settings", "settings.json"),
            ),
        ):
            opts = agy_runipd._audit_launch_options(args)

        self.assertEqual(opts["model"], "gemini-4-from-settings")
        self.assertNotIn("explicit_model", opts)

        # Drive run_agy_turn with these options to confirm `--model` reaches subprocess argv.
        with tempfile.TemporaryDirectory() as tmp_dir:
            repo = Path(tmp_dir)
            init_repo(repo)
            run_dir = repo / ".aw" / "records" / "runs" / "run-model-flag"
            (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
            prompt_path = run_dir / "prompt.md"
            prompt_path.write_text("audit prompt body", encoding="utf-8")
            item = {
                "position": 1,
                "id6": "ex0001",
                "setid": "reverify",
                "action": "audit",
            }
            state = {"run_id": "run-model-flag", "repo": str(repo), "options": opts}

            captured_agy_argvs: list[list[str]] = []
            real_popen = subprocess.Popen

            class _FakeAgyPopen:
                def __init__(self, argv, **_kwargs):
                    captured_agy_argvs.append(list(argv))
                    self.stdout = io.StringIO("")
                    self.returncode = 0
                    self.pid = 99999

                def poll(self):
                    return 0

                def wait(self, timeout=None):
                    return 0

            def _dispatch_popen(argv, **kwargs):
                if isinstance(argv, (list, tuple)) and argv and argv[0] == "agy":
                    return _FakeAgyPopen(argv, **kwargs)
                return real_popen(argv, **kwargs)

            with (
                mock.patch.object(agy_runipd, "resolve_agy", return_value="agy"),
                mock.patch.object(subprocess, "Popen", side_effect=_dispatch_popen),
                redirect_stdout(io.StringIO()),
                redirect_stderr(io.StringIO()),
            ):
                rc, _session, _log_path, returned_argv = agy_runipd.run_agy_turn(
                    state,
                    run_dir,
                    item,
                    prompt_path,
                    1,
                    session_id=None,
                    use_continue=False,
                    log_suffix="audit",
                    label_suffix="audit",
                    work_dir=None,
                    telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
                )

            self.assertEqual(rc, 0)
            self.assertEqual(len(captured_agy_argvs), 1)
            captured_argv = captured_agy_argvs[0]
            self.assertIn("--model", captured_argv)
            model_idx = captured_argv.index("--model")
            self.assertEqual(captured_argv[model_idx + 1], "gemini-4-from-settings")
            self.assertEqual(returned_argv, captured_argv)


class OcAuditDelegationParityTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp_dir.name)
        self.plan_path = _init_repo_with_executed_plan(
            self.repo, setid="reverify", id6="ex0002"
        )

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_oc_handle_audit_delegates_to_runner_shared_and_preserves_monkeypatch_seams(
        self,
    ):
        prompt_calls: list[dict[str, Any]] = []
        mint_calls: list[Path] = []
        launch_calls: list[dict[str, Any]] = []

        real_build_prompt = oc_runipd.build_verifier_prompt

        def _spy_build_prompt(
            item: dict[str, Any],
            state: dict[str, Any],
            run_dir: Path,
            plan_path: Path,
            *,
            audit: bool = False,
            diff_basis: str = "",
        ) -> str:
            rendered = real_build_prompt(
                item, state, run_dir, plan_path, audit=audit, diff_basis=diff_basis
            )
            prompt_calls.append(
                {
                    "audit": audit,
                    "diff_basis": diff_basis,
                    "rendered": rendered,
                }
            )
            return rendered

        def _spy_fresh_dir(repo: Path) -> tuple[str, Path]:
            mint_calls.append(repo)
            run_id = "run-oc-parity-001"
            run_dir = repo / ".aw" / "records" / "runs" / run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            return run_id, run_dir

        def _fake_run_opencode(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            plan_path: Path | None = None,
            prompt_path: Path | None = None,
            attempt_no: int = 1,
            fresh_session: bool = False,
            log_suffix: str = "",
            label_suffix: str = "",
            tracker: Any = None,
            work_dir: str | None = None,
            use_verifier_launch: bool = False,
            telemetry_phase: str = runner_shared.TELEMETRY_PHASE_EXECUTE,
            **_extra: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            launch_calls.append(
                {
                    "state": state,
                    "run_dir": run_dir,
                    "item": item,
                    "plan_path": plan_path,
                    "prompt_path": prompt_path,
                    "attempt_no": attempt_no,
                    "fresh_session": fresh_session,
                    "log_suffix": log_suffix,
                    "label_suffix": label_suffix,
                    "work_dir": work_dir,
                    "use_verifier_launch": use_verifier_launch,
                    "telemetry_phase": telemetry_phase,
                }
            )
            verdict_path = run_dir / "outcomes" / f"01-{item['id6']}-verification.json"
            verdict_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "id6": item["id6"],
                        "verdict": "VERIFIED",
                        "summary": "OC audit verified.",
                        "evidence": [],
                        "tests_run": [],
                        "corrections_made": [],
                    }
                ),
                encoding="utf-8",
            )
            log_path = run_dir / "sessions" / f"01-{item['id6']}-attempt1-audit.log"
            log_path.write_text("oc log\n", encoding="utf-8")
            return 0, "oc-session-1", log_path, ["opencode", "run"]

        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(
                oc_runipd, "build_verifier_prompt", side_effect=_spy_build_prompt
            ),
            mock.patch.object(
                oc_runipd, "_fresh_audit_run_dir", side_effect=_spy_fresh_dir
            ),
            mock.patch.object(
                oc_runipd, "run_opencode", side_effect=_fake_run_opencode
            ),
            mock.patch.object(oc_runipd, "_audit_launch_options", return_value={}),
            mock.patch.object(
                runner_shared,
                "handle_audit_command",
                wraps=runner_shared.handle_audit_command,
            ) as shared_spy,
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = oc_runipd.main(
                [
                    "audit",
                    "ex0002",
                    "--no-isolate-worktree",
                    "--repo",
                    os.fspath(self.repo),
                ]
            )

        self.assertEqual(rc, 0, f"stderr={err.getvalue()}")
        self.assertEqual(shared_spy.call_count, 1)
        self.assertEqual(
            shared_spy.call_args.kwargs["labels"], runner_shared.OC_HOST_LABELS
        )
        self.assertEqual(len(mint_calls), 1)
        self.assertEqual(len(prompt_calls), 1)
        self.assertTrue(prompt_calls[0]["audit"])
        self.assertIn("fresh OpenCode session", prompt_calls[0]["rendered"])
        self.assertNotIn("`run_command`", prompt_calls[0]["rendered"])

        self.assertEqual(len(launch_calls), 1)
        lc = launch_calls[0]
        self.assertTrue(lc["fresh_session"])
        self.assertTrue(lc["use_verifier_launch"])
        self.assertEqual(lc["log_suffix"], "audit")
        self.assertEqual(lc["label_suffix"], "audit")
        self.assertEqual(lc["telemetry_phase"], runner_shared.TELEMETRY_PHASE_VALIDATE)
        self.assertEqual(lc["plan_path"].resolve(), self.plan_path.resolve())
        self.assertEqual(lc["state"]["options"]["opencode"], "opencode")
        self.assertTrue(lc["state"]["options"]["auto"])


class AuditPromptSchemaAndSingleComposerTests(unittest.TestCase):
    """Behavioral tests for spec 88xer-zeq68 AC-3 schema bijection and AC-8 single composer."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp_dir.name)
        self.plan_path = _init_repo_with_executed_plan(
            self.repo, setid="reverify", id6="ex0003"
        )
        self.run_dir = self.repo / ".aw" / "records" / "runs" / "run-single-composer"
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.item = {"position": 1, "id6": "ex0003", "setid": "reverify"}
        self.state = {
            "run_id": "run-single-composer",
            "options": {"self_finalize": True},
        }

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_audit_prompt_diff_basis_schema_bijection_on_oc_and_agy(self):
        expected_values = {
            runner_shared.AUDIT_BASIS_RECEIPT,
            runner_shared.AUDIT_BASIS_OPERATOR,
            runner_shared.AUDIT_BASIS_NONE,
        }
        for host_name, build_fn in (
            ("oc", oc_runipd.build_verifier_prompt),
            ("agy", agy_runipd.build_verifier_prompt),
        ):
            with self.subTest(host=host_name):
                rendered = build_fn(
                    self.item,
                    self.state,
                    self.run_dir,
                    self.plan_path,
                    audit=True,
                )
                self.assertIn('"diff_basis": "receipt|operator|none"', rendered)
                self.assertNotIn("lifecycle-commit", rendered)

                diff_basis_lines = [
                    line.strip()
                    for line in rendered.splitlines()
                    if '"diff_basis":' in line
                ]
                self.assertEqual(len(diff_basis_lines), 1)
                raw_key, raw_value = diff_basis_lines[0].rstrip(",").split(":", 1)
                self.assertEqual(json.loads(raw_key), "diff_basis")
                tokens = json.loads(raw_value).split("|")
                self.assertEqual(len(tokens), len(expected_values))
                self.assertEqual(set(tokens), expected_values)

    def test_single_composer_host_delegation_across_oc_agy_and_kiro(self):
        self.assertIs(
            oc_runipd.runner_shared.build_verifier_prompt,
            runner_shared.build_verifier_prompt,
        )
        self.assertIs(
            agy_runipd.runner_shared.build_verifier_prompt,
            runner_shared.build_verifier_prompt,
        )
        self.assertIs(
            kiro_runipd.runner_shared.build_verifier_prompt,
            runner_shared.build_verifier_prompt,
        )

        recorded: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

        def _spy(*args: Any, **kwargs: Any) -> str:
            recorded.append((args, kwargs))
            return "SENTINEL-VERIFIER-PROMPT"

        expected_pos = (self.item, self.state, self.run_dir, self.plan_path)
        with mock.patch.object(
            runner_shared, "build_verifier_prompt", side_effect=_spy
        ):
            results = [
                oc_runipd.build_verifier_prompt(*expected_pos),
                oc_runipd.build_verifier_prompt(
                    *expected_pos, audit=True, diff_basis="HEAD~2"
                ),
                agy_runipd.build_verifier_prompt(*expected_pos),
                agy_runipd.build_verifier_prompt(
                    *expected_pos, audit=True, diff_basis="HEAD~2"
                ),
                kiro_runipd.build_verifier_prompt(*expected_pos),
            ]

        self.assertEqual(results, ["SENTINEL-VERIFIER-PROMPT"] * 5)
        self.assertEqual(
            recorded,
            [
                (
                    expected_pos,
                    {
                        "labels": runner_shared.OC_HOST_LABELS,
                        "audit": False,
                        "diff_basis": "",
                    },
                ),
                (
                    expected_pos,
                    {
                        "labels": runner_shared.OC_HOST_LABELS,
                        "audit": True,
                        "diff_basis": "HEAD~2",
                    },
                ),
                (
                    expected_pos,
                    {
                        "labels": runner_shared.AGY_HOST_LABELS,
                        "audit": False,
                        "diff_basis": "",
                    },
                ),
                (
                    expected_pos,
                    {
                        "labels": runner_shared.AGY_HOST_LABELS,
                        "audit": True,
                        "diff_basis": "HEAD~2",
                    },
                ),
                (
                    expected_pos,
                    {"labels": kiro_runipd.KIRO_HOST_LABELS},
                ),
            ],
        )

    def test_oc_in_run_parity_and_verbatim_shared_clause_reuse_on_both_hosts(self):
        oc_default = oc_runipd.build_verifier_prompt(
            self.item, self.state, self.run_dir, self.plan_path
        )
        oc_explicit_false = oc_runipd.build_verifier_prompt(
            self.item, self.state, self.run_dir, self.plan_path, audit=False
        )
        oc_shared = runner_shared.build_verifier_prompt(
            self.item,
            self.state,
            self.run_dir,
            self.plan_path,
            labels=runner_shared.OC_HOST_LABELS,
        )
        self.assertEqual(oc_default, oc_explicit_false)
        self.assertEqual(oc_default, oc_shared)

        start_marker = "2. **Evidence Table (E-* and V-*)**:"
        end_marker = "\n\n5. **Write "
        r2_prohibition = (
            "Do NOT edit, re-status, move, or add any commit to the plan file itself"
        )

        for host_name, labels in (
            ("oc", runner_shared.OC_HOST_LABELS),
            ("agy", runner_shared.AGY_HOST_LABELS),
        ):
            with self.subTest(host=host_name):
                in_run = runner_shared.build_verifier_prompt(
                    self.item,
                    self.state,
                    self.run_dir,
                    self.plan_path,
                    labels=labels,
                    audit=False,
                )
                audit = runner_shared.build_verifier_prompt(
                    self.item,
                    self.state,
                    self.run_dir,
                    self.plan_path,
                    labels=labels,
                    audit=True,
                )

                in_run_start = in_run.index(start_marker)
                in_run_end = in_run.index(end_marker, in_run_start)
                audit_start = audit.index(start_marker)
                audit_end = audit.index(end_marker, audit_start)

                in_run_shared_block = in_run[in_run_start:in_run_end]
                audit_shared_block = audit[audit_start:audit_end]
                self.assertEqual(in_run_shared_block, audit_shared_block)

                for clause in (
                    "2. **Evidence Table (E-* and V-*)**:",
                    "3. **Run and Verify Test Suite**:",
                    "4. **In-Scope Fixes**:",
                    "aw commit <plan> -- <paths>",
                    "aw commit --no-plan -m <msg> -- <paths>",
                    "Never push.",
                ):
                    self.assertIn(clause, in_run_shared_block)
                    self.assertIn(clause, audit_shared_block)

                self.assertIn("Execution Outcome JSON:", in_run)
                self.assertNotIn("Execution Outcome JSON:", audit)

                self.assertNotIn(r2_prohibition, in_run)
                self.assertIn(r2_prohibition, audit)

                self.assertNotIn("aw backlog new", in_run)
                self.assertIn("aw backlog new", audit)


if __name__ == "__main__":
    unittest.main()
