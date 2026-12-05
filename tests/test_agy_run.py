#!/usr/bin/env python3
"""Tests for the graduated agy_run runner and tools/antigravity_execute_ipd.py.

Relocated from tools/ to tests/ under plan 5s31xp. The runner logic was
graduated (runnernorm follow-up puot79e04) into the packaged core
``agent_workflows.agy_run`` (exposed as ``aw agy exec``); ``tools/agy_run.py`` is
now a thin compat shim that re-exports it. These tests exercise the PACKAGED surface
(``agent_workflows.agy_run``) - the canonical implementation - so that mock patches
land on the real functions the runner calls. They also retain coverage that
``tools/antigravity_execute_ipd.py`` (which does ``import agy_run`` off ``tools/``)
still resolves its re-exported symbols and delegates through the shim.
"""

from __future__ import annotations

import contextlib
import datetime
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest

# The runner is now the packaged core; import it as the canonical surface under test.
from agent_workflows import agy_run  # noqa: E402

# Ensure the repo's tools/ directory is on sys.path so the tools/ compat shims
# (antigravity_execute_ipd, agy_sessions) resolve when imported by name below.
TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import antigravity_execute_ipd  # noqa: E402


def init_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "-C", str(path), "init", "-q"], check=True)
    subprocess.run(
        ["git", "-C", str(path), "config", "user.email", "test@test.local"], check=True
    )
    subprocess.run(
        ["git", "-C", str(path), "config", "user.name", "Test Runner"], check=True
    )
    return path


class AgyRunArgParseTests(unittest.TestCase):
    """Verify CLI argument parsing across all supported modes and flags."""

    def test_default_options(self):
        args = agy_run.parse_args(["7cvh9t"])
        self.assertEqual(args.target, "7cvh9t")
        self.assertIsNone(args.model)
        self.assertEqual(args.timeout, "480m")
        self.assertFalse(args.new_session)
        self.assertTrue(args.continue_session)
        self.assertFalse(args.no_audit)
        self.assertFalse(args.audit_only)

    def test_explicit_model(self):
        args = agy_run.parse_args(["7cvh9t", "--model", "gemini-3.8-flash-high"])
        self.assertEqual(args.model, "gemini-3.8-flash-high")

    def test_explicit_ipd_mode(self):
        args = agy_run.parse_args(["--ipd", "20260816-test-01-abc123-test.md"])
        self.assertEqual(args.ipd_target, "20260816-test-01-abc123-test.md")

    def test_explicit_spec_mode(self):
        args = agy_run.parse_args(["--spec", ".agents/docs/specs/test.spec.md"])
        self.assertEqual(args.spec_target, ".agents/docs/specs/test.spec.md")

    def test_explicit_file_mode(self):
        args = agy_run.parse_args(["--file", ".agents/prompts/local/brief.md"])
        self.assertEqual(args.file_target, ".agents/prompts/local/brief.md")
        args_short = agy_run.parse_args(["-f", ".agents/prompts/local/brief.md"])
        self.assertEqual(args_short.file_target, ".agents/prompts/local/brief.md")

    def test_explicit_prompt_mode(self):
        args_long = agy_run.parse_args(["--prompt", "refactor test runner"])
        self.assertEqual(args_long.prompt_target, "refactor test runner")

    def test_session_continuity_flags(self):
        # Specific session ID
        args_s = agy_run.parse_args(["-s", "conv-12345", "--prompt", "test"])
        self.assertEqual(args_s.session_id, "conv-12345")
        args_c = agy_run.parse_args(["-c", "conv-67890", "--prompt", "test"])
        self.assertEqual(args_c.session_id, "conv-67890")
        args_long = agy_run.parse_args(
            ["--session-id", "conv-abcde", "--prompt", "test"]
        )
        self.assertEqual(args_long.session_id, "conv-abcde")

        # New session isolation
        args_new = agy_run.parse_args(["--new-session", "7cvh9t"])
        self.assertTrue(args_new.new_session)
        args_n = agy_run.parse_args(["-n", "7cvh9t"])
        self.assertTrue(args_n.new_session)

    def test_runtime_and_model_options(self):
        args = agy_run.parse_args(
            [
                "--model",
                "gemini-1.5-pro",
                "--timeout",
                "60m",
                "--dangerously-skip-permissions",
                "--prompt",
                "test",
            ]
        )
        self.assertEqual(args.model, "gemini-1.5-pro")
        self.assertEqual(args.timeout, "60m")
        self.assertTrue(args.dangerous)

    def test_dangerous_and_add_dirs_flags(self):
        # Test --dangerous flag
        args_d1 = agy_run.parse_args(["--dangerous", "--prompt", "test"])
        self.assertTrue(args_d1.dangerous)

        # Test --dangerously-skip-permissions (plural) flag
        args_d_plur = agy_run.parse_args(
            ["--dangerously-skip-permissions", "--prompt", "test"]
        )
        self.assertTrue(args_d_plur.dangerous)

        # Test --dangerously-skip-permission (singular) flag
        args_d_sing = agy_run.parse_args(
            ["--dangerously-skip-permission", "--prompt", "test"]
        )
        self.assertTrue(args_d_sing.dangerous)

        # Test --add-dir repeatable
        args_dirs = agy_run.parse_args(
            ["--add-dir", "/tmp/extra1", "--add-dir", "/opt/extra2", "--prompt", "test"]
        )
        self.assertEqual(args_dirs.add_dirs, ["/tmp/extra1", "/opt/extra2"])

    def test_validation_turn_controls(self):
        args_no_verify = agy_run.parse_args(["--no-verify", "--prompt", "test"])
        self.assertTrue(args_no_verify.no_audit)

        args_skip_verify = agy_run.parse_args(["--skip-verify", "--prompt", "test"])
        self.assertTrue(args_skip_verify.no_audit)

        args_no_audit = agy_run.parse_args(["--no-audit", "--prompt", "test"])
        self.assertTrue(args_no_audit.no_audit)

        args_skip_audit = agy_run.parse_args(["--skip-audit", "--prompt", "test"])
        self.assertTrue(args_skip_audit.no_audit)

        args_verify_only = agy_run.parse_args(
            ["--verify-only", "--session-id", "conv-1", "--ipd", "7cvh9t"]
        )
        self.assertTrue(args_verify_only.audit_only)

        args_audit_only = agy_run.parse_args(
            ["--audit-only", "--session-id", "conv-1", "--ipd", "7cvh9t"]
        )
        self.assertTrue(args_audit_only.audit_only)


class AgyRunTargetResolutionTests(unittest.TestCase):
    """Verify target resolution and auto-detection across repository structures."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = init_repo(Path(self._tmp.name).resolve() / "repo")
        (self.root / ".agents" / "plans" / "pending").mkdir(parents=True)
        (self.root / ".agents" / "plans" / "executed").mkdir(parents=True)
        (self.root / ".agents" / "docs" / "specs").mkdir(parents=True)
        (self.root / ".agents" / "prompts" / "local").mkdir(parents=True)

        # Plant fixtures
        self.ipd_file = (
            self.root
            / ".agents"
            / "plans"
            / "pending"
            / "20260816-test-01-ab12cd-test-plan.md"
        )
        self.ipd_file.write_text("# Test IPD\n", encoding="utf-8")

        self.spec_file = (
            self.root / ".agents" / "docs" / "specs" / "20260810-01-feature.spec.md"
        )
        self.spec_file.write_text("# Feature Spec\n", encoding="utf-8")

        self.prompt_file = self.root / ".agents" / "prompts" / "local" / "brief.md"
        self.prompt_file.write_text("Do something useful.\n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_resolve_ipd_by_id6(self):
        resolved = agy_run.resolve_ipd(self.root, "ab12cd", ("pending",))
        self.assertEqual(resolved, self.ipd_file)

    def test_resolve_ipd_by_filename(self):
        resolved = agy_run.resolve_ipd(
            self.root, "20260816-test-01-ab12cd-test-plan.md", ("pending",)
        )
        self.assertEqual(resolved, self.ipd_file)

    def test_resolve_ipd_by_path(self):
        resolved = agy_run.resolve_ipd(
            self.root,
            ".agents/plans/pending/20260816-test-01-ab12cd-test-plan.md",
            ("pending",),
        )
        self.assertEqual(resolved, self.ipd_file)

    def test_resolve_spec_by_path_and_name(self):
        resolved = agy_run.resolve_spec(
            self.root, ".agents/docs/specs/20260810-01-feature.spec.md"
        )
        self.assertEqual(resolved, self.spec_file)
        resolved_name = agy_run.resolve_spec(self.root, "20260810-01-feature.spec.md")
        self.assertEqual(resolved_name, self.spec_file)

    def test_resolve_prompt_file(self):
        resolved = agy_run.resolve_prompt_file(
            self.root, ".agents/prompts/local/brief.md"
        )
        self.assertEqual(resolved, self.prompt_file)

    def test_auto_detect_ipd_by_id6(self):
        args = agy_run.parse_args(["ab12cd"])
        mode, target, extra = agy_run.resolve_mode_and_target(self.root, args)
        self.assertEqual(mode, "ipd")
        self.assertEqual(
            target, ".agents/plans/pending/20260816-test-01-ab12cd-test-plan.md"
        )

    def test_auto_detect_spec_file(self):
        args = agy_run.parse_args([str(self.spec_file)])
        mode, target, extra = agy_run.resolve_mode_and_target(self.root, args)
        self.assertEqual(mode, "spec")
        self.assertEqual(target, ".agents/docs/specs/20260810-01-feature.spec.md")

    def test_auto_detect_prompt_file(self):
        args = agy_run.parse_args([str(self.prompt_file)])
        mode, target, extra = agy_run.resolve_mode_and_target(self.root, args)
        self.assertEqual(mode, "file")
        self.assertEqual(target, ".agents/prompts/local/brief.md")

    def test_auto_detect_raw_prompt_string(self):
        args = agy_run.parse_args(["implement feature X in engine.py"])
        mode, target, extra = agy_run.resolve_mode_and_target(self.root, args)
        self.assertEqual(mode, "prompt")
        self.assertEqual(target, "implement feature X in engine.py")


class AgyRunPromptBuilderTests(unittest.TestCase):
    """Verify prompt synthesis and preamble loading across all modes."""

    def test_build_turn1_prompt_ipd(self):
        prompt = agy_run.build_turn1_prompt("ipd", ".agents/plans/pending/test.md")
        self.assertIn("read and execute `.agents/plans/pending/test.md`", prompt)
        self.assertIn("Implement real behavior", prompt)

    def test_build_turn1_prompt_spec(self):
        prompt = agy_run.build_turn1_prompt("spec", ".agents/docs/specs/test.spec.md")
        self.assertIn("Author a conformant Implementation Plan Document (IPD)", prompt)
        self.assertIn(".agents/docs/specs/test.spec.md", prompt)

    def test_build_turn1_prompt_file(self):
        prompt = agy_run.build_turn1_prompt("file", ".agents/prompts/local/brief.md")
        self.assertIn("read and execute `.agents/prompts/local/brief.md`", prompt)

    def test_build_turn1_prompt_raw(self):
        prompt = agy_run.build_turn1_prompt("prompt", "refactor test runner")
        self.assertIn("refactor test runner", prompt)

    def test_build_turn2_prompt_ipd(self):
        prompt = agy_run.build_turn2_prompt("ipd", ".agents/plans/executed/test.md")
        self.assertIn(".agents/plans/executed/test.md", prompt)
        self.assertIn("evidence table", prompt.lower())

    def test_build_turn2_prompt_spec(self):
        prompt = agy_run.build_turn2_prompt(
            "spec", ".agents/plans/pending/test.md", ".agents/docs/specs/test.spec.md"
        )
        self.assertIn(".agents/plans/pending/test.md", prompt)
        self.assertIn(".agents/docs/specs/test.spec.md", prompt)


class AgyRunExecutionEngineTests(unittest.TestCase):
    """Verify two-turn headless execution, progress filtering, and error handling."""

    def test_compact_string_truncation(self):
        short = agy_run._compact("simple string")
        self.assertEqual(short, "simple string")
        long_str = "x" * 200
        compacted = agy_run._compact(long_str, limit=50)
        self.assertTrue(compacted.endswith("..."))
        self.assertEqual(len(compacted), 50)

    def test_is_test_command_detection(self):
        self.assertTrue(agy_run._is_test_command("python3 -m unittest tests.test_cli"))
        self.assertTrue(agy_run._is_test_command("pytest tests/"))
        self.assertTrue(agy_run._is_test_command("cargo test"))
        self.assertFalse(agy_run._is_test_command("git status"))
        self.assertFalse(agy_run._is_test_command("ls -la"))

    def test_progress_messages_parsing(self):
        # init event
        init_msgs = agy_run._progress_messages({"event": "init"}, "execution")
        self.assertEqual(init_msgs, [("init", "[execution] Antigravity initialized")])

        # tool event with test command
        step_event = {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "state": "ACTIVE",
                "tool_info": {
                    "name": "run_command",
                    "parameters": {"command": "python3 -m unittest tests.test_cli"},
                },
            },
        }
        step_msgs = agy_run._progress_messages(step_event, "execution")
        self.assertEqual(len(step_msgs), 1)
        self.assertIn("tests started", step_msgs[0][1])

        # result event
        res_msgs = agy_run._progress_messages(
            {"event": "result", "result": {"status": "SUCCESS"}}, "audit"
        )
        self.assertEqual(res_msgs, [("result:SUCCESS", "[audit] completed: SUCCESS")])

    def test_two_turn_execution_flow_mock(self):
        # Create temporary repo
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = init_repo(Path(tmp_dir) / "repo")
            (root / ".agents" / "plans" / "pending").mkdir(parents=True)
            plan_file = (
                root
                / ".agents"
                / "plans"
                / "pending"
                / "20260816-test-01-ab12cd-test.md"
            )
            plan_file.write_text("# Plan\n", encoding="utf-8")

            # Mock run_agy to return AgyResult
            mock_turn1 = agy_run.AgyResult(
                conversation_id="conv-42", response="Turn 1 done", status="SUCCESS"
            )
            mock_turn2 = agy_run.AgyResult(
                conversation_id="conv-42",
                response="Turn 2 audit PASS",
                status="SUCCESS",
            )

            with mock.patch.object(
                agy_run, "run_agy", side_effect=[mock_turn1, mock_turn2]
            ) as mock_run:
                with mock.patch.object(agy_run, "resolve_agy", return_value="/bin/agy"):
                    with mock.patch.object(
                        agy_run, "repository_root", return_value=root
                    ):
                        exit_code = agy_run.run(["ab12cd"])
                        self.assertEqual(exit_code, 0)
                        self.assertEqual(mock_run.call_count, 2)
                        # Turn 1 called with phase="execution"
                        self.assertEqual(
                            mock_run.call_args_list[0].kwargs["phase"], "execution"
                        )
                        # Turn 2 called with phase="audit" and session_id="conv-42"
                        self.assertEqual(
                            mock_run.call_args_list[1].kwargs["phase"], "audit"
                        )
                        self.assertEqual(
                            mock_run.call_args_list[1].kwargs["session_id"], "conv-42"
                        )

    def test_turn1_failure_halts_immediately(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = init_repo(Path(tmp_dir) / "repo")
            with mock.patch.object(
                agy_run, "run_agy", side_effect=agy_run.ScriptError("Turn 1 failed")
            ):
                with mock.patch.object(agy_run, "resolve_agy", return_value="/bin/agy"):
                    with mock.patch.object(
                        agy_run, "repository_root", return_value=root
                    ):
                        with self.assertRaises(agy_run.ScriptError):
                            agy_run.run(["--prompt", "bad prompt"])

    def test_dangerous_and_add_dirs_passed_to_run_agy(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = init_repo(Path(tmp_dir) / "repo")
            mock_res = agy_run.AgyResult(
                conversation_id="conv-99", response="Done", status="SUCCESS"
            )
            with mock.patch.object(
                agy_run, "run_agy", return_value=mock_res
            ) as mock_run:
                with mock.patch.object(agy_run, "resolve_agy", return_value="/bin/agy"):
                    with mock.patch.object(
                        agy_run, "repository_root", return_value=root
                    ):
                        rc = agy_run.run(
                            [
                                "--dangerous",
                                "--add-dir",
                                "/tmp/extra",
                                "--prompt",
                                "hello",
                            ]
                        )
                        self.assertEqual(rc, 0)
                        self.assertEqual(mock_run.call_count, 2)
                        for call_kwargs in (
                            mock_run.call_args_list[0].kwargs,
                            mock_run.call_args_list[1].kwargs,
                        ):
                            self.assertTrue(call_kwargs["skip_permissions"])
                            self.assertEqual(call_kwargs["add_dirs"], ["/tmp/extra"])

    def test_run_agy_command_construction(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            with mock.patch("subprocess.Popen") as mock_popen:
                mock_proc = mock.MagicMock()
                mock_proc.stdout = iter(
                    [
                        json.dumps({"event": "init"}) + "\n",
                        json.dumps(
                            {
                                "event": "result",
                                "result": {
                                    "status": "SUCCESS",
                                    "conversation_id": "c-123",
                                    "response": "ok",
                                },
                            }
                        )
                        + "\n",
                    ]
                )
                mock_proc.wait.return_value = 0
                mock_popen.return_value = mock_proc

                res = agy_run.run_agy(
                    executable="/bin/agy",
                    root=root,
                    prompt="test prompt",
                    phase="execution",
                    session_id=None,
                    use_continue=False,
                    timeout="30m",
                    skip_permissions=True,
                    add_dirs=["/tmp/dir1", "/opt/dir2"],
                    model="gemini-3.7-flash-high",
                )
                self.assertEqual(res.conversation_id, "c-123")
                called_cmd = mock_popen.call_args[0][0]
                self.assertIn("--dangerously-skip-permissions", called_cmd)
                self.assertIn("--add-dir", called_cmd)
                self.assertIn("/tmp/dir1", called_cmd)
                self.assertIn("/opt/dir2", called_cmd)
                self.assertIn("--model", called_cmd)
                self.assertIn("gemini-3.7-flash-high", called_cmd)


class AntigravityExecuteIpdCompatibilityTests(unittest.TestCase):
    """Verify backwards compatibility of tools/antigravity_execute_ipd.py."""

    def test_re_exports_and_interface_parity(self):
        proc = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "antigravity_execute_ipd.py"), "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("usage: agy_run.py", proc.stdout)

    def test_delegation_to_agy_run(self):
        # antigravity_execute_ipd delegates to the agy_run module it imported off tools/
        # (the compat shim). Patch on THAT module object so the delegation is observed.
        with mock.patch.object(
            antigravity_execute_ipd.agy_run, "run", return_value=0
        ) as mock_run:
            rc = antigravity_execute_ipd.run(["7cvh9t"])
            self.assertEqual(rc, 0)
            mock_run.assert_called_once_with(["7cvh9t"])

    def test_delegates_through_compat_shim_to_packaged_core(self):
        # The tools/ agy_run that antigravity_execute_ipd imports is the compat shim, and the
        # shim re-exports the packaged core's symbols (proving the import chain resolves through
        # the graduation without editing antigravity_execute_ipd.py).
        self.assertIs(antigravity_execute_ipd.agy_run.ScriptError, agy_run.ScriptError)
        self.assertIs(antigravity_execute_ipd.agy_run.resolve_ipd, agy_run.resolve_ipd)
        self.assertIs(antigravity_execute_ipd.agy_run.run_agy, agy_run.run_agy)
        self.assertIs(antigravity_execute_ipd.resolve_ipd, agy_run.resolve_ipd)
        self.assertIs(antigravity_execute_ipd.run_agy, agy_run.run_agy)


class AgySessionsTests(unittest.TestCase):
    """Verify session discovery, active detection, and formatting in agy_sessions.py."""

    def test_format_duration(self):
        import agy_sessions

        dt1 = datetime.datetime(2026, 8, 16, 10, 0, 0)
        dt2 = datetime.datetime(2026, 8, 16, 10, 15, 30)
        dt3 = datetime.datetime(2026, 8, 16, 12, 15, 30)

        self.assertEqual(agy_sessions._format_duration(dt1, dt2), "15m 30s")
        self.assertEqual(agy_sessions._format_duration(dt1, dt3), "2h 15m 30s")
        self.assertEqual(agy_sessions._format_duration(None, dt2), "-")

    def test_get_sessions_with_fixtures(self):
        import agy_sessions

        with tempfile.TemporaryDirectory() as tmp_app_dir:
            app_dir = Path(tmp_app_dir)
            presence_dir = app_dir / "presence"
            presence_dir.mkdir(parents=True)
            brain_dir = app_dir / "brain"
            brain_dir.mkdir(parents=True)

            # Create history.jsonl
            hist_file = app_dir / "history.jsonl"
            hist_entry = {
                "workspace": "/fake/workspace",
                "timestamp": 1786930000000,
                "conversationId": "fake-conv-12345",
                "display": "Run tests and verify",
            }
            hist_file.write_text(json.dumps(hist_entry) + "\n", encoding="utf-8")

            # Create transcript in brain dir
            t_log_dir = brain_dir / "fake-conv-12345" / ".system_generated" / "logs"
            t_log_dir.mkdir(parents=True)
            t_file = t_log_dir / "transcript.jsonl"
            t_file.write_text(
                json.dumps({"created_at": "2026-08-16T10:00:00Z", "content": "step 1"})
                + "\n"
                + json.dumps(
                    {"created_at": "2026-08-16T10:20:00Z", "content": "step 2"}
                )
                + "\n",
                encoding="utf-8",
            )

            # Retrieve sessions
            sessions = agy_sessions.get_sessions(
                workspace_filter="/fake/workspace", app_data_dir=app_dir
            )
            self.assertEqual(len(sessions), 1)
            s = sessions[0]
            self.assertEqual(s.conversation_id, "fake-conv-12345")
            self.assertEqual(s.duration_str, "20m 00s")
            self.assertEqual(s.step_count, 2)
            self.assertFalse(s.is_active)


class AgyRunSandboxedWriteRejectionTests(unittest.TestCase):
    """Verify detection, classification, and safe downgrade of sandboxed write_to_file rejections."""

    def test_preambles_contain_repo_write_instruction(self):
        """V-01 / E-01: Steering preambles and audit prompts explicitly forbid write_to_file on repo paths."""
        ipd_preamble = agy_run._load_prompt_file(agy_run._IPD_EXECUTION_PREAMBLE_FILE)
        self.assertIsNotNone(ipd_preamble)
        self.assertIn("Write target-repo files via `run_command` ONLY", ipd_preamble)
        self.assertIn("never call `write_to_file` on a target-repo path", ipd_preamble)

        ipd_audit = agy_run._load_prompt_file(agy_run._IPD_SELF_AUDIT_PROMPT_FILE)
        self.assertIsNotNone(ipd_audit)
        self.assertIn("Write target-repo files via `run_command` ONLY", ipd_audit)
        self.assertIn("never call `write_to_file` on a target-repo path", ipd_audit)

        gen_preamble = agy_run._load_prompt_file(agy_run._GENERAL_PREAMBLE_FILE)
        self.assertIsNotNone(gen_preamble)
        self.assertIn("Write target-repo files via `run_command` ONLY", gen_preamble)
        self.assertIn("never call `write_to_file` on a target-repo path", gen_preamble)

        gen_audit = agy_run._load_prompt_file(agy_run._GENERAL_AUDIT_PROMPT_FILE)
        self.assertIsNotNone(gen_audit)
        self.assertIn("Write target-repo files via `run_command` ONLY", gen_audit)
        self.assertIn("never call `write_to_file` on a target-repo path", gen_audit)

        spec_preamble = agy_run._load_prompt_file(agy_run._SPEC_PREAMBLE_FILE)
        self.assertIsNotNone(spec_preamble)
        self.assertIn("Write target-repo files via `run_command` ONLY", spec_preamble)
        self.assertIn("never call `write_to_file` on a target-repo path", spec_preamble)

        spec_audit = agy_run._load_prompt_file(agy_run._SPEC_AUDIT_PROMPT_FILE)
        self.assertIsNotNone(spec_audit)
        self.assertIn("Write target-repo files via `run_command` ONLY", spec_audit)
        self.assertIn("never call `write_to_file` on a target-repo path", spec_audit)

    def test_captured_rejection_predicate_real_payloads(self):
        """E-02: Predicate matches actual captured error strings from real Antigravity runs."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            target_file = root / "tools" / "awphysical" / "aw_layout_inventory.py"
            target_file.parent.mkdir(parents=True)
            target_file.write_text("# inventory\n", encoding="utf-8")

            # Real captured error 1:
            err1 = (
                f"declaring permissions: cortex tool write_to_file: convert tool call for permissions: "
                f"model output error: invalid tool call error (invalid_args) {target_file} "
                f"is not a valid artifact path; artifacts must be in /home/user/.gemini/antigravity-cli/brain/f619bdbd/"
            )
            matched = agy_run._is_sandboxed_repo_write_rejection(err1, root)
            self.assertEqual(matched, target_file.resolve())

            # Real captured error 2:
            target_file2 = root / "agent_workflows" / "benchmark_runners.py"
            target_file2.parent.mkdir(parents=True)
            target_file2.write_text("# benchmark\n", encoding="utf-8")
            err2 = (
                f"declaring permissions: cortex tool write_to_file: convert tool call for permissions: "
                f"model output error: invalid tool call error (invalid_args) {target_file2} "
                f"is not a valid artifact path; artifacts must be in /home/user/.gemini/antigravity-cli/brain/1a623b96/"
            )
            matched2 = agy_run._is_sandboxed_repo_write_rejection(err2, root)
            self.assertEqual(matched2, target_file2.resolve())

    def test_sandboxed_write_to_file_repo_path_downgraded_to_success_with_warning(self):
        """E-02 / E-03 / V-02 / V-03: Benign write_to_file rejection on repo path downgrades to SUCCESS with visible warning."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            committed_file = root / "agent_workflows" / "example.py"
            committed_file.parent.mkdir(parents=True)
            committed_file.write_text("print('hello')\n", encoding="utf-8")

            rejection_error = (
                f"declaring permissions: cortex tool write_to_file: convert tool call for permissions: "
                f"model output error: invalid tool call error (invalid_args) {committed_file} "
                f"is not a valid artifact path; artifacts must be in /home/user/.gemini/antigravity-cli/brain/c-123/"
            )

            with mock.patch("subprocess.Popen") as mock_popen:
                mock_proc = mock.MagicMock()
                mock_proc.stdout = iter(
                    [
                        json.dumps({"event": "init"}) + "\n",
                        json.dumps(
                            {
                                "event": "result",
                                "result": {
                                    "status": "ERROR",
                                    "conversation_id": "c-123",
                                    "response": "Execution completed and committed via git.",
                                    "error": rejection_error,
                                },
                            }
                        )
                        + "\n",
                    ]
                )
                mock_proc.wait.return_value = 0
                mock_popen.return_value = mock_proc

                with mock.patch("sys.stderr", new_callable=io.StringIO) as mock_stderr:
                    res = agy_run.run_agy(
                        executable="/bin/agy",
                        root=root,
                        prompt="test prompt",
                        phase="execution",
                        session_id=None,
                        use_continue=False,
                        timeout="30m",
                        skip_permissions=True,
                    )
                    self.assertEqual(res.status, "SUCCESS")
                    self.assertEqual(res.conversation_id, "c-123")
                    self.assertIn("Execution completed", res.response)

                    # Assert visible warning emitted on stderr
                    stderr_output = mock_stderr.getvalue()
                    self.assertIn(
                        "Warning: downgraded benign sandboxed write_to_file rejection",
                        stderr_output,
                    )
                    self.assertIn("agent_workflows/example.py", stderr_output)
                    self.assertIn("run_command", stderr_output)

    def test_sandboxed_write_to_file_missing_target_file_raises_scripterror(self):
        """E-02 / E-03 / V-03: Rejection for file NOT on disk fails closed as ERROR (ScriptError)."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            missing_file = root / "agent_workflows" / "nonexistent.py"

            rejection_error = (
                f"declaring permissions: cortex tool write_to_file: convert tool call for permissions: "
                f"model output error: invalid tool call error (invalid_args) {missing_file} "
                f"is not a valid artifact path; artifacts must be in /home/user/.gemini/antigravity-cli/brain/c-123/"
            )

            with mock.patch("subprocess.Popen") as mock_popen:
                mock_proc = mock.MagicMock()
                mock_proc.stdout = iter(
                    [
                        json.dumps(
                            {
                                "event": "result",
                                "result": {
                                    "status": "ERROR",
                                    "conversation_id": "c-123",
                                    "response": "failed to write",
                                    "error": rejection_error,
                                },
                            }
                        )
                        + "\n",
                    ]
                )
                mock_proc.wait.return_value = 0
                mock_popen.return_value = mock_proc

                with self.assertRaises(agy_run.ScriptError) as ctx:
                    agy_run.run_agy(
                        executable="/bin/agy",
                        root=root,
                        prompt="test prompt",
                        phase="execution",
                        session_id=None,
                        use_continue=False,
                        timeout="30m",
                        skip_permissions=True,
                    )
                self.assertIn("Antigravity ended with status ERROR", str(ctx.exception))
                self.assertIn("nonexistent.py", str(ctx.exception))

    def test_sandboxed_write_to_file_outside_repo_raises_scripterror(self):
        """E-02 / E-03 / V-03: Rejection on path outside repo root fails closed as ERROR (ScriptError)."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir) / "repo"
            root.mkdir()
            outside_file = Path(tmp_dir) / "external_file.py"
            outside_file.write_text("external\n", encoding="utf-8")

            rejection_error = (
                f"declaring permissions: cortex tool write_to_file: convert tool call for permissions: "
                f"model output error: invalid tool call error (invalid_args) {outside_file} "
                f"is not a valid artifact path; artifacts must be in /home/user/.gemini/antigravity-cli/brain/c-123/"
            )

            with mock.patch("subprocess.Popen") as mock_popen:
                mock_proc = mock.MagicMock()
                mock_proc.stdout = iter(
                    [
                        json.dumps(
                            {
                                "event": "result",
                                "result": {
                                    "status": "ERROR",
                                    "conversation_id": "c-123",
                                    "response": "failed",
                                    "error": rejection_error,
                                },
                            }
                        )
                        + "\n",
                    ]
                )
                mock_proc.wait.return_value = 0
                mock_popen.return_value = mock_proc

                with self.assertRaises(agy_run.ScriptError) as ctx:
                    agy_run.run_agy(
                        executable="/bin/agy",
                        root=root,
                        prompt="test prompt",
                        phase="execution",
                        session_id=None,
                        use_continue=False,
                        timeout="30m",
                        skip_permissions=True,
                    )
                self.assertIn("Antigravity ended with status ERROR", str(ctx.exception))

    def test_unrelated_tool_error_raises_scripterror(self):
        """E-03 / V-03: Unrelated tool error fails closed as ERROR (ScriptError)."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            with mock.patch("subprocess.Popen") as mock_popen:
                mock_proc = mock.MagicMock()
                mock_proc.stdout = iter(
                    [
                        json.dumps(
                            {
                                "event": "result",
                                "result": {
                                    "status": "ERROR",
                                    "conversation_id": "c-123",
                                    "response": "command failed",
                                    "error": "cortex tool run_command: command exited with code 1: syntax error",
                                },
                            }
                        )
                        + "\n",
                    ]
                )
                mock_proc.wait.return_value = 0
                mock_popen.return_value = mock_proc

                with self.assertRaises(agy_run.ScriptError) as ctx:
                    agy_run.run_agy(
                        executable="/bin/agy",
                        root=root,
                        prompt="test prompt",
                        phase="execution",
                        session_id=None,
                        use_continue=False,
                        timeout="30m",
                        skip_permissions=True,
                    )
                self.assertIn("Antigravity ended with status ERROR", str(ctx.exception))
                self.assertIn("syntax error", str(ctx.exception))

    def test_nonzero_exit_code_with_rejection_raises_scripterror(self):
        """E-02: Nonzero process returncode fails closed even if error text matches rejection."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            committed_file = root / "agent_workflows" / "example.py"
            committed_file.parent.mkdir(parents=True)
            committed_file.write_text("print('hello')\n", encoding="utf-8")

            rejection_error = (
                f"declaring permissions: cortex tool write_to_file: convert tool call for permissions: "
                f"model output error: invalid tool call error (invalid_args) {committed_file} "
                f"is not a valid artifact path; artifacts must be in /home/user/.gemini/antigravity-cli/brain/c-123/"
            )

            with mock.patch("subprocess.Popen") as mock_popen:
                mock_proc = mock.MagicMock()
                mock_proc.stdout = iter(
                    [
                        json.dumps(
                            {
                                "event": "result",
                                "result": {
                                    "status": "ERROR",
                                    "conversation_id": "c-123",
                                    "response": "crashed",
                                    "error": rejection_error,
                                },
                            }
                        )
                        + "\n",
                    ]
                )
                mock_proc.wait.return_value = 1
                mock_popen.return_value = mock_proc

                with self.assertRaises(agy_run.ScriptError) as ctx:
                    agy_run.run_agy(
                        executable="/bin/agy",
                        root=root,
                        prompt="test prompt",
                        phase="execution",
                        session_id=None,
                        use_continue=False,
                        timeout="30m",
                        skip_permissions=True,
                    )
                self.assertIn("exit 1", str(ctx.exception))


@pytest.mark.core
class PromptFlagTests(unittest.TestCase):
    """e36q6r E-03 / V-03: aw agy exec accepts --prompt and refuses -p with exit 2."""

    def test_prompt_long_flag_accepted_and_short_p_rejected(self) -> None:
        args = agy_run.parse_args(["--prompt", "x"])
        self.assertEqual(args.prompt_target, "x")
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
            agy_run.parse_args(["-p", "x"])
        self.assertEqual(cm.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
