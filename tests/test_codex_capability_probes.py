"""Behavioral tests for the Codex CLI host contract, stream classifier, and fake CLI (74pig-kuh18).

Covers IPD `74pig-kuh18` E-01..E-04 offline using `tests/fake_codex_cli.py`:
- Shipped `.aw/system/workflows/conformance/tools/host_matrix.json` and missing-file fallback
  entries (`-C {target_repo}`, `["codex --version", "codex doctor --json"]`, matching tier keys,
  zero static `supported` booleans);
- `parse_codex_version` and offline `qualify_codex_cli` (installed, missing, malformed version,
  missing `exec --help` / `exec resume --help` flags, opt-in `check_doctor` tolerating nonzero
  exits, zero network calls);
- `build_codex_exec_argv` for fresh `codex exec` and resumed `codex exec resume`, `json.dumps`
  TOML escaping for `-c` overrides, `"--"` separator for dash-prefixed positionals, no default
  `--dangerously-bypass-approvals-and-sandbox`, and `ValueError` validation guards;
- `CodexStreamClassification` and `classify_codex_jsonl_stream` across all `ThreadEvent` item
  types, non-fatal item-level `error` vs fatal errors, and strict fail-closed precedence;
- End-to-end execution of `tests/fake_codex_cli.py` across all subcommands, stdin `"-"`, `-C`,
  `-o`, invocation logging, `scripted_turns`, exit-2 flag rejection, and all 8 fault modes.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from agent_workflows import host_capability_registry as hcr
from agent_workflows import worktree_lease
from agent_workflows.run_ledger_store import RedactionPolicy
from tests.fake_codex_cli import (
    FakeCodexScenario,
    codex_qualified_scenario,
    install_fake_codex_cli,
)


def _synthetic_openai_key(tag: str) -> str:
    """Construct a synthetic OpenAI API key at runtime so no key literal sits in source."""
    return "-".join(("sk", "proj", "codex", "probe", tag))


def _synthetic_codex_token(tag: str) -> str:
    """Construct a synthetic Codex access token at runtime so no token literal sits in source."""
    return "_".join(("codex", "access", "probe", tag))


class CodexHostMatrixAndQualificationTests(unittest.TestCase):
    """V-01: Host matrix entries, version parsing, and offline Codex CLI qualification."""

    def test_shipped_and_fallback_host_matrix_codex_contract(self) -> None:
        shipped = hcr.load_host_matrix(hcr.DEFAULT_MATRIX_PATH)
        fallback = hcr.load_host_matrix(Path("/nonexistent/codex-missing-matrix.json"))

        shipped_codex = shipped["hosts"]["codex"]
        fallback_codex = fallback["hosts"]["codex"]

        for label, row in (("shipped", shipped_codex), ("fallback", fallback_codex)):
            with self.subTest(matrix=label):
                for key in (
                    "display_name",
                    "t1_policy",
                    "t2_layout",
                    "t3_global",
                    "diagnostic_commands",
                    "command_template",
                ):
                    self.assertIn(key, row)
                tmpl = row["command_template"]
                self.assertIn("-C {target_repo}", tmpl)
                self.assertNotIn("--repo", tmpl)
                self.assertEqual(
                    row["diagnostic_commands"],
                    ["codex --version", "codex doctor --json"],
                )
                for tier_key in ("t1_policy", "t2_layout", "t3_global"):
                    self.assertIsInstance(row[tier_key], dict)
                    self.assertNotIn("supported", row[tier_key])

        # Tier structures match identically between shipped JSON and inline fallback
        for tier_key in ("t1_policy", "t2_layout", "t3_global"):
            self.assertEqual(shipped_codex[tier_key], fallback_codex[tier_key])

    def test_parse_codex_version_valid_and_malformed_inputs(self) -> None:
        valid_cases = (
            ("codex-cli 0.166.0", "0.166.0"),
            ("codex-cli 0.166.0\n", "0.166.0"),
            ("codex-cli 0.166.0-rc.1", "0.166.0-rc.1"),
            ("codex-cli 0.166.0+build.42", "0.166.0+build.42"),
            ("codex 1.2.3", "1.2.3"),
            ("codex version 0.167.2", "0.167.2"),
            ("warning: locale\ncodex-cli 0.166.0 (linux)", "0.166.0"),
            ("0.166.0", "0.166.0"),
            ("v0.166.0", "0.166.0"),
        )
        for raw, expected in valid_cases:
            with self.subTest(raw=raw):
                self.assertEqual(hcr.parse_codex_version(raw), expected)

        invalid_cases = (
            None,
            "",
            "   \n\t ",
            "codex-cli",
            "codex-cli unknown",
            "codex-cli 0.166",
            "codex-cli 0.166.0.99",
            "HTTP 1.1 error",
            "error: command not found",
        )
        for raw in invalid_cases:
            with self.subTest(invalid=raw):
                self.assertIsNone(hcr.parse_codex_version(raw))

    def test_qualify_codex_cli_installed_offline_and_doctor_opt_in(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake = install_fake_codex_cli(
                root / "fake",
                codex_qualified_scenario(version="0.166.0", doctor_exit_code=1),
            )

            # Default offline qualification runs --version, exec --help, exec resume --help only
            report = hcr.qualify_codex_cli(str(fake.executable))
            self.assertTrue(report.qualified)
            self.assertEqual(report.status, hcr.STATUS_SUPPORTED)
            self.assertEqual(report.version, "0.166.0")
            self.assertTrue(report.exec_help_ok)
            self.assertTrue(report.resume_help_ok)
            self.assertEqual(report.missing_exec_flags, [])
            self.assertEqual(report.missing_resume_flags, [])
            self.assertFalse(report.doctor_checked)
            self.assertIsNone(report.doctor_exit_code)
            self.assertIsNone(report.doctor_json)
            self.assertEqual(report.to_dict()["version"], "0.166.0")

            invocations = fake.read_invocations()
            self.assertEqual(
                [inv["subcommand"] for inv in invocations],
                ["version", "exec_help", "resume_help"],
            )

            # Opt-in check_doctor=True tolerates nonzero exit (e.g. TERM=dumb / offline probe)
            env_dumb = {**os.environ, "TERM": "dumb"}
            doc_report = hcr.qualify_codex_cli(
                str(fake.executable),
                env=env_dumb,
                check_doctor=True,
            )
            self.assertTrue(doc_report.qualified)
            self.assertEqual(doc_report.status, hcr.STATUS_SUPPORTED)
            self.assertTrue(doc_report.doctor_checked)
            self.assertEqual(doc_report.doctor_exit_code, 1)
            self.assertIsInstance(doc_report.doctor_json, dict)
            assert doc_report.doctor_json is not None
            self.assertFalse(doc_report.doctor_json["ok"])

    def test_qualify_codex_cli_missing_malformed_and_missing_help_flags(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            # 1. Missing binary
            missing_report = hcr.qualify_codex_cli(str(root / "no-such-codex"))
            self.assertFalse(missing_report.qualified)
            self.assertEqual(missing_report.status, hcr.STATUS_UNSUPPORTED)
            self.assertIsNone(missing_report.version)

            # 2. Malformed version output (stops before exec --help)
            bad_ver = install_fake_codex_cli(
                root / "bad_ver",
                FakeCodexScenario(version_output="codex-cli totally-broken"),
            )
            bad_ver_report = hcr.qualify_codex_cli(str(bad_ver.executable))
            self.assertFalse(bad_ver_report.qualified)
            self.assertEqual(bad_ver_report.status, hcr.STATUS_UNSUPPORTED)
            self.assertIsNone(bad_ver_report.version)
            self.assertEqual(
                [inv["subcommand"] for inv in bad_ver.read_invocations()],
                ["version"],
            )

            # 3. Missing required flag in `exec --help`
            no_exec_flag = install_fake_codex_cli(
                root / "no_exec_flag",
                FakeCodexScenario(exec_help_missing_flags=("--sandbox", "--add-dir")),
            )
            exec_flag_report = hcr.qualify_codex_cli(str(no_exec_flag.executable))
            self.assertFalse(exec_flag_report.qualified)
            self.assertEqual(exec_flag_report.status, hcr.STATUS_UNSUPPORTED)
            self.assertEqual(exec_flag_report.version, "0.166.0")
            self.assertFalse(exec_flag_report.exec_help_ok)
            self.assertTrue(exec_flag_report.resume_help_ok)
            self.assertEqual(
                exec_flag_report.missing_exec_flags, ["--sandbox", "--add-dir"]
            )

            # 4. Missing required flag in `exec resume --help`
            no_res_flag = install_fake_codex_cli(
                root / "no_res_flag",
                FakeCodexScenario(resume_help_missing_flags=("--json", "--config")),
            )
            res_flag_report = hcr.qualify_codex_cli(str(no_res_flag.executable))
            self.assertFalse(res_flag_report.qualified)
            self.assertEqual(res_flag_report.status, hcr.STATUS_UNSUPPORTED)
            self.assertTrue(res_flag_report.exec_help_ok)
            self.assertFalse(res_flag_report.resume_help_ok)
            self.assertEqual(
                res_flag_report.missing_resume_flags, ["--json", "--config"]
            )


class CodexExecArgvTests(unittest.TestCase):
    """V-02: Fresh and resume argv construction, TOML escaping, `--` separation, and guards."""

    def test_fresh_exec_argv_full_and_minimal_shapes(self) -> None:
        minimal = hcr.build_codex_exec_argv("Inspect tests")
        self.assertEqual(minimal, ["codex", "exec", "--json", "Inspect tests"])
        self.assertNotIn(hcr.CODEX_DANGEROUS_BYPASS_FLAG, minimal)

        full = hcr.build_codex_exec_argv(
            "-",
            executable="/opt/bin/codex",
            work_dir="/tmp/repo",
            model="gpt-5.3-codex",
            reasoning_effort="high",
            sandbox="workspace-write",
            add_dirs=("/tmp/extra one", '/tmp/extra"two'),
            approval_policy="never",
            skip_git_repo_check=True,
            ephemeral=True,
            output_last_message="/tmp/last.txt",
        )
        self.assertEqual(
            full,
            [
                "/opt/bin/codex",
                "exec",
                "--json",
                "-C",
                "/tmp/repo",
                "-m",
                "gpt-5.3-codex",
                "-c",
                'model_reasoning_effort="high"',
                "-s",
                "workspace-write",
                "--add-dir",
                "/tmp/extra one",
                "--add-dir",
                '/tmp/extra"two',
                "-c",
                'approval_policy="never"',
                "--skip-git-repo-check",
                "--ephemeral",
                "-o",
                "/tmp/last.txt",
                "-",
            ],
        )
        self.assertNotIn("--", full)
        self.assertNotIn(hcr.CODEX_DANGEROUS_BYPASS_FLAG, full)

        # Opt-in --approve-for-me (without sandbox/approval_policy/dangerously_bypass)
        auto_approve = hcr.build_codex_exec_argv("Apply patch", approve_for_me=True)
        self.assertEqual(
            auto_approve,
            ["codex", "exec", "--json", "--approve-for-me", "Apply patch"],
        )

        # Explicit opt-in --dangerously-bypass-approvals-and-sandbox
        bypass = hcr.build_codex_exec_argv("Run in container", dangerously_bypass=True)
        self.assertEqual(
            bypass,
            [
                "codex",
                "exec",
                "--json",
                hcr.CODEX_DANGEROUS_BYPASS_FLAG,
                "Run in container",
            ],
        )

    def test_resume_argv_uses_toml_config_overrides_and_omits_exec_only_flags(
        self,
    ) -> None:
        dirs = ["/tmp/dir with spaces", '/tmp/quote"dir', r"/tmp/back\slash"]
        resumed = hcr.build_codex_exec_argv(
            "Continue task",
            work_dir="/tmp/repo",
            session_id="019c0de0-0000-7000-8000-000000000001",
            model="gpt-5.3-codex",
            reasoning_effort="xhigh",
            sandbox="workspace-write",
            add_dirs=dirs,
            approval_policy="never",
            skip_git_repo_check=True,
            ephemeral=True,
            output_last_message="/tmp/resume_last.txt",
        )
        self.assertEqual(
            resumed,
            [
                "codex",
                "exec",
                "resume",
                "--json",
                "-m",
                "gpt-5.3-codex",
                "-c",
                'model_reasoning_effort="xhigh"',
                "-c",
                'sandbox_mode="workspace-write"',
                "-c",
                f"sandbox_workspace_write.writable_roots={json.dumps(dirs)}",
                "-c",
                'approval_policy="never"',
                "--skip-git-repo-check",
                "--ephemeral",
                "-o",
                "/tmp/resume_last.txt",
                "019c0de0-0000-7000-8000-000000000001",
                "Continue task",
            ],
        )
        for forbidden in (
            "-C",
            "--cd",
            "-s",
            "--sandbox",
            "--add-dir",
            "--approve-for-me",
        ):
            self.assertNotIn(forbidden, resumed)

    def test_dash_prefixed_positional_arguments_insert_double_dash_separator(
        self,
    ) -> None:
        fresh_dash = hcr.build_codex_exec_argv("- check item 1\n- check item 2")
        self.assertEqual(
            fresh_dash,
            ["codex", "exec", "--json", "--", "- check item 1\n- check item 2"],
        )

        # Literal "-" means stdin and does NOT trigger "--"
        fresh_stdin = hcr.build_codex_exec_argv("-")
        self.assertEqual(fresh_stdin, ["codex", "exec", "--json", "-"])

        resume_dash_sid = hcr.build_codex_exec_argv(
            "Follow up", session_id="-dash-session-id"
        )
        self.assertEqual(
            resume_dash_sid,
            [
                "codex",
                "exec",
                "resume",
                "--json",
                "--",
                "-dash-session-id",
                "Follow up",
            ],
        )

        resume_dash_prompt = hcr.build_codex_exec_argv(
            "--not-a-flag", session_id="ses-123"
        )
        self.assertEqual(
            resume_dash_prompt,
            ["codex", "exec", "resume", "--json", "--", "ses-123", "--not-a-flag"],
        )

        resume_stdin = hcr.build_codex_exec_argv("-", session_id="ses-123")
        self.assertEqual(
            resume_stdin,
            ["codex", "exec", "resume", "--json", "ses-123", "-"],
        )

    def test_validation_guards_reject_invalid_conflicting_and_forbidden_inputs(
        self,
    ) -> None:
        # Invalid sandbox values
        for bad_sb in ("", "full-auto", "unrestricted", "workspace_write"):
            with self.subTest(bad_sandbox=bad_sb):
                with self.assertRaises(ValueError):
                    hcr.build_codex_exec_argv("go", sandbox=bad_sb)

        # Empty prompt / executable / session_id
        with self.assertRaises(ValueError):
            hcr.build_codex_exec_argv("   ")
        with self.assertRaises(ValueError):
            hcr.build_codex_exec_argv("go", executable="  ")
        with self.assertRaises(ValueError):
            hcr.build_codex_exec_argv("go", session_id="  ")

        # Mutually exclusive flag combinations
        with self.assertRaises(ValueError):
            hcr.build_codex_exec_argv(
                "go", approve_for_me=True, sandbox="workspace-write"
            )
        with self.assertRaises(ValueError):
            hcr.build_codex_exec_argv(
                "go", approve_for_me=True, dangerously_bypass=True
            )
        with self.assertRaises(ValueError):
            hcr.build_codex_exec_argv("go", approve_for_me=True, session_id="ses-123")
        with self.assertRaises(ValueError):
            hcr.build_codex_exec_argv(
                "go", approve_for_me=True, approval_policy="never"
            )
        with self.assertRaises(ValueError):
            hcr.build_codex_exec_argv(
                "go", dangerously_bypass=True, sandbox="read-only"
            )

        # Forbidden extra_args
        for bad_extra in (
            ["--repo", "/tmp/x"],
            ["--repo=/tmp/x"],
            [hcr.CODEX_DANGEROUS_BYPASS_FLAG],
        ):
            with self.subTest(bad_extra=bad_extra):
                with self.assertRaises(ValueError):
                    hcr.build_codex_exec_argv("go", extra_args=bad_extra)

        # Resume-unsupported flags passed via extra_args
        for resume_bad in (
            ["-C", "/tmp"],
            ["--cd=/tmp"],
            ["-s", "read-only"],
            ["--sandbox=workspace-write"],
            ["--add-dir", "/tmp/extra"],
            ["--approve-for-me"],
        ):
            with self.subTest(resume_bad=resume_bad):
                with self.assertRaises(ValueError):
                    hcr.build_codex_exec_argv(
                        "go", session_id="ses-123", extra_args=resume_bad
                    )


class CodexStreamClassificationTests(unittest.TestCase):
    """V-03: Fail-closed ThreadEvent JSONL parsing, non-fatal item errors, and precedence."""

    def test_valid_stream_populates_all_fields_and_distinguishes_item_errors(
        self,
    ) -> None:
        events = [
            {"type": "thread.started", "thread_id": "019-thread-abc"},
            {"type": "turn.started"},
            {
                "type": "item.started",
                "item": {"id": "r1", "type": "reasoning", "text": "Thinking..."},
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "t1",
                    "type": "todo_list",
                    "items": [{"text": "Run tests", "completed": True}],
                },
            },
            {
                "type": "item.started",
                "item": {
                    "id": "cmd1",
                    "type": "command_execution",
                    "command": "pytest",
                    "status": "in_progress",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "cmd1",
                    "type": "command_execution",
                    "command": "pytest",
                    "exit_code": 0,
                    "status": "completed",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "fc1",
                    "type": "file_change",
                    "changes": [{"path": "a.py", "kind": "update"}],
                    "status": "completed",
                },
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "mcp1",
                    "type": "mcp_tool_call",
                    "server": "docs",
                    "tool": "lookup",
                    "status": "completed",
                },
            },
            {
                "type": "item.completed",
                "item": {"id": "ws1", "type": "web_search", "query": "codex jsonl"},
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "col1",
                    "type": "collab_tool_call",
                    "tool": "spawn_agent",
                    "status": "completed",
                },
            },
            # Non-fatal item-level error: recorded in item_errors, does NOT fail turn
            {
                "type": "item.completed",
                "item": {
                    "id": "err1",
                    "type": "error",
                    "message": "Non-fatal tool warning",
                },
            },
            # Agent message updated then completed (must not duplicate text)
            {
                "type": "item.updated",
                "item": {"id": "msg1", "type": "agent_message", "text": "Work"},
            },
            {
                "type": "item.completed",
                "item": {
                    "id": "msg1",
                    "type": "agent_message",
                    "text": "Work complete.",
                },
            },
            {
                "type": "turn.completed",
                "usage": {
                    "input_tokens": 250,
                    "cached_input_tokens": 50,
                    "output_tokens": 90,
                },
            },
        ]
        stream = "\n".join(json.dumps(e) for e in events) + "\n"
        cls = hcr.classify_codex_jsonl_stream(stream, 0)

        self.assertTrue(cls.ok)
        self.assertEqual(cls.classification, hcr.CODEX_OUTCOME_COMPLETED)
        self.assertEqual(cls.exit_code, 0)
        self.assertEqual(cls.thread_id, "019-thread-abc")
        self.assertEqual(
            cls.usage,
            {"input_tokens": 250, "cached_input_tokens": 50, "output_tokens": 90},
        )
        self.assertEqual(cls.agent_text, "Work complete.")
        self.assertEqual(len(cls.tool_events), 6)
        self.assertEqual(
            {e["item"]["type"] for e in cls.tool_events},
            {
                "command_execution",
                "file_change",
                "mcp_tool_call",
                "web_search",
                "collab_tool_call",
            },
        )
        self.assertEqual(len(cls.item_errors), 1)
        self.assertEqual(
            cls.item_errors[0]["item"]["message"], "Non-fatal tool warning"
        )
        self.assertEqual(cls.malformed_lines, [])
        self.assertEqual(cls.event_count, len(events))
        self.assertEqual(cls.error_message, "")
        self.assertIsNotNone(cls.terminal_event)
        as_dict = cls.to_dict()
        self.assertTrue(as_dict["ok"])
        self.assertEqual(as_dict["thread_id"], "019-thread-abc")

    def test_fail_closed_outcomes_and_strict_precedence(self) -> None:
        base_ok = "\n".join(
            [
                json.dumps({"type": "thread.started", "thread_id": "tid-1"}),
                json.dumps({"type": "turn.started"}),
                json.dumps({"type": "turn.completed", "usage": {"input_tokens": 10}}),
            ]
        )

        # 1. turn.failed fails closed even if exit_code == 0
        tf_stream = "\n".join(
            [
                json.dumps({"type": "thread.started", "thread_id": "tid-tf"}),
                json.dumps(
                    {"type": "turn.failed", "error": {"message": "Rate limit exceeded"}}
                ),
            ]
        )
        tf_res = hcr.classify_codex_jsonl_stream(tf_stream, 0)
        self.assertFalse(tf_res.ok)
        self.assertEqual(tf_res.classification, hcr.CODEX_OUTCOME_TURN_FAILED)
        self.assertIn("Rate limit exceeded", tf_res.error_message)

        # 2. Top-level error with exit 0 fails closed even if turn.completed also appears
        err0_stream = "\n".join(
            [
                json.dumps({"type": "thread.started", "thread_id": "tid-err0"}),
                json.dumps({"type": "error", "message": "Stream transport error"}),
                json.dumps({"type": "turn.completed", "usage": {"input_tokens": 1}}),
            ]
        )
        err0_res = hcr.classify_codex_jsonl_stream(err0_stream, 0)
        self.assertFalse(err0_res.ok)
        self.assertEqual(err0_res.classification, hcr.CODEX_OUTCOME_ERROR)
        self.assertIn("Stream transport error", err0_res.error_message)

        # 3. Nonzero exit fails closed even when turn.completed appeared
        nz_res = hcr.classify_codex_jsonl_stream(base_ok, 1, stderr="crash on shutdown")
        self.assertFalse(nz_res.ok)
        self.assertEqual(nz_res.classification, hcr.CODEX_OUTCOME_NONZERO_EXIT)
        self.assertIn("crash on shutdown", nz_res.error_message)

        # 4. Malformed JSON line and non-object JSON line both fail closed with exit 0
        mal_json = base_ok + '\n{"type": "item.completed"\n'
        mal_res = hcr.classify_codex_jsonl_stream(mal_json, 0)
        self.assertFalse(mal_res.ok)
        self.assertEqual(mal_res.classification, hcr.CODEX_OUTCOME_MALFORMED_STREAM)
        self.assertEqual(len(mal_res.malformed_lines), 1)

        non_obj = base_ok + '\n[1, 2, 3]\n"plain-string"\n42\n'
        non_obj_res = hcr.classify_codex_jsonl_stream(non_obj, 0)
        self.assertFalse(non_obj_res.ok)
        self.assertEqual(non_obj_res.classification, hcr.CODEX_OUTCOME_MALFORMED_STREAM)
        self.assertEqual(len(non_obj_res.malformed_lines), 3)

        # 5. Missing turn.completed with exit 0 fails closed
        no_term = "\n".join(
            [
                json.dumps({"type": "thread.started", "thread_id": "tid-noterm"}),
                json.dumps({"type": "turn.started"}),
            ]
        )
        mt_res = hcr.classify_codex_jsonl_stream(no_term, 0)
        self.assertFalse(mt_res.ok)
        self.assertEqual(mt_res.classification, hcr.CODEX_OUTCOME_MISSING_TERMINAL)

        # 6. Precedence: timed_out > interrupted > turn.failed > error > nonzero > malformed > missing
        combo = "\n".join(
            [
                json.dumps({"type": "thread.started", "thread_id": "tid-prec"}),
                json.dumps({"type": "error", "message": "top err"}),
                json.dumps({"type": "turn.failed", "error": {"message": "turn fail"}}),
                "not-json",
            ]
        )
        self.assertEqual(
            hcr.classify_codex_jsonl_stream(
                combo, 1, timed_out=True, interrupted=True
            ).classification,
            hcr.CODEX_OUTCOME_TIMEOUT,
        )
        self.assertEqual(
            hcr.classify_codex_jsonl_stream(
                combo, 1, timed_out=False, interrupted=True
            ).classification,
            hcr.CODEX_OUTCOME_INTERRUPTED,
        )
        self.assertEqual(
            hcr.classify_codex_jsonl_stream(combo, 1).classification,
            hcr.CODEX_OUTCOME_TURN_FAILED,
        )
        combo_no_tf = "\n".join(
            [
                json.dumps({"type": "error", "message": "top err"}),
                "not-json",
            ]
        )
        self.assertEqual(
            hcr.classify_codex_jsonl_stream(combo_no_tf, 1).classification,
            hcr.CODEX_OUTCOME_ERROR,
        )
        self.assertEqual(
            hcr.classify_codex_jsonl_stream("not-json\n", 2).classification,
            hcr.CODEX_OUTCOME_NONZERO_EXIT,
        )


class FakeCodexCliFixtureTests(unittest.TestCase):
    """V-04: End-to-end offline execution of `tests/fake_codex_cli.py`."""

    def test_subcommands_cd_stdin_output_last_message_and_scripted_turns(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo_dir = root / "work_repo"
            repo_dir.mkdir()
            caller_dir = root / "caller_dir"
            caller_dir.mkdir()
            last_msg_file = root / "out" / "last_message.txt"

            fake = install_fake_codex_cli(
                root / "fake",
                FakeCodexScenario(
                    version="0.166.0",
                    scripted_turns=[
                        {
                            "thread_id": "019-turn-0001",
                            "write_files": {"created.txt": "hello from -C\n"},
                            "assistant_text": "Turn 1 finished cleanly.",
                            "emit_item_error": "Minor retryable warning",
                            "usage": {
                                "input_tokens": 111,
                                "cached_input_tokens": 11,
                                "output_tokens": 22,
                            },
                        },
                        {
                            "assistant_text": "Turn 2 resumed via stdin.",
                            "usage": {
                                "input_tokens": 200,
                                "cached_input_tokens": 50,
                                "output_tokens": 30,
                            },
                        },
                    ],
                ),
            )

            # --version, exec --help, exec resume --help, doctor --json, debug models --bundled
            ver_proc = subprocess.run(
                [str(fake.executable), "--version"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(ver_proc.returncode, 0)
            self.assertEqual(hcr.parse_codex_version(ver_proc.stdout), "0.166.0")

            exec_help_proc = subprocess.run(
                [str(fake.executable), "exec", "--help"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(exec_help_proc.returncode, 0)
            for tok in hcr.CODEX_REQUIRED_EXEC_HELP_TOKENS:
                self.assertIn(tok, exec_help_proc.stdout)

            resume_help_proc = subprocess.run(
                [str(fake.executable), "exec", "resume", "--help"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(resume_help_proc.returncode, 0)
            for tok in hcr.CODEX_REQUIRED_RESUME_HELP_TOKENS:
                self.assertIn(tok, resume_help_proc.stdout)
            for omitted in ("--cd", "--sandbox", "--add-dir", "--approve-for-me"):
                self.assertNotIn(omitted, resume_help_proc.stdout)

            doc_proc = subprocess.run(
                [str(fake.executable), "doctor", "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(doc_proc.returncode, 0)
            self.assertTrue(json.loads(doc_proc.stdout)["ok"])

            models_proc = subprocess.run(
                [str(fake.executable), "debug", "models", "--bundled"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(models_proc.returncode, 0)
            models_payload = json.loads(models_proc.stdout)
            self.assertTrue(models_payload["models"])
            self.assertEqual(models_payload["models"][0]["slug"], "gpt-5.3-codex")

            # Turn 1: fresh exec --json with -C, -o, --add-dir, and dash-prefixed prompt
            argv1 = hcr.build_codex_exec_argv(
                "- create file in work_repo",
                executable=str(fake.executable),
                work_dir=repo_dir,
                model="gpt-5.3-codex",
                reasoning_effort="high",
                sandbox="workspace-write",
                add_dirs=[root / "extra"],
                approval_policy="never",
                output_last_message=last_msg_file,
            )
            p1 = subprocess.run(
                argv1,
                cwd=str(caller_dir),
                capture_output=True,
                text=True,
                check=False,
            )
            cls1 = hcr.classify_codex_jsonl_stream(
                p1.stdout, p1.returncode, stderr=p1.stderr
            )
            self.assertTrue(cls1.ok)
            self.assertEqual(cls1.thread_id, "019-turn-0001")
            self.assertEqual(cls1.agent_text, "Turn 1 finished cleanly.")
            self.assertEqual(
                cls1.usage,
                {"input_tokens": 111, "cached_input_tokens": 11, "output_tokens": 22},
            )
            self.assertEqual(len(cls1.item_errors), 1)
            self.assertTrue(
                any(e["item"]["type"] == "file_change" for e in cls1.tool_events)
            )
            self.assertEqual(
                (repo_dir / "created.txt").read_text(encoding="utf-8"),
                "hello from -C\n",
            )
            self.assertEqual(
                last_msg_file.read_text(encoding="utf-8"),
                "Turn 1 finished cleanly.",
            )

            # Turn 2: exec resume --json with "-" stdin prompt
            argv2 = hcr.build_codex_exec_argv(
                "-",
                executable=str(fake.executable),
                session_id="019-turn-0001",
                sandbox="workspace-write",
                add_dirs=[root / "extra dir"],
                approval_policy="never",
            )
            p2 = subprocess.run(
                argv2,
                cwd=str(repo_dir),
                input="Prompt delivered via stdin\n",
                capture_output=True,
                text=True,
                check=False,
            )
            cls2 = hcr.classify_codex_jsonl_stream(
                p2.stdout, p2.returncode, stderr=p2.stderr
            )
            self.assertTrue(cls2.ok)
            self.assertEqual(cls2.thread_id, "019-turn-0001")
            self.assertEqual(cls2.agent_text, "Turn 2 resumed via stdin.")

            invocations = fake.read_invocations()
            exec_inv = [i for i in invocations if i["subcommand"] == "exec"][0]
            resume_inv = [i for i in invocations if i["subcommand"] == "exec_resume"][0]
            self.assertEqual(exec_inv["effective_cwd"], str(repo_dir.resolve()))
            self.assertEqual(exec_inv["prompt"], "- create file in work_repo")
            self.assertEqual(resume_inv["prompt"], "Prompt delivered via stdin\n")

    def test_exit_2_rejection_of_invalid_and_conflicting_flags(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake = install_fake_codex_cli(root / "fake")

            invalid_argvs = (
                [str(fake.executable), "exec", "--repo", str(root), "hi"],
                [
                    str(fake.executable),
                    "exec",
                    "resume",
                    "-C",
                    str(root),
                    "ses-1",
                    "hi",
                ],
                [
                    str(fake.executable),
                    "exec",
                    "resume",
                    "-s",
                    "read-only",
                    "ses-1",
                    "hi",
                ],
                [
                    str(fake.executable),
                    "exec",
                    "resume",
                    "--add-dir",
                    str(root),
                    "ses-1",
                    "hi",
                ],
                [
                    str(fake.executable),
                    "exec",
                    "resume",
                    "--approve-for-me",
                    "ses-1",
                    "hi",
                ],
                [
                    str(fake.executable),
                    "exec",
                    "--approve-for-me",
                    "-s",
                    "workspace-write",
                    "hi",
                ],
                [
                    str(fake.executable),
                    "exec",
                    "--approve-for-me",
                    hcr.CODEX_DANGEROUS_BYPASS_FLAG,
                    "hi",
                ],
                [
                    str(fake.executable),
                    "exec",
                    hcr.CODEX_DANGEROUS_BYPASS_FLAG,
                    "-s",
                    "read-only",
                    "hi",
                ],
                # Dash-prefixed prompt without "--" fails like clap exit 2
                [str(fake.executable), "exec", "--json", "-unknown-prompt"],
            )
            for argv in invalid_argvs:
                with self.subTest(argv=argv[1:]):
                    proc = subprocess.run(
                        argv,
                        cwd=str(root),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 2, f"stderr={proc.stderr!r}")

    def test_all_eight_deterministic_fault_modes(self) -> None:
        fail_cases = (
            ("turn_failed", hcr.CODEX_OUTCOME_TURN_FAILED, 1),
            ("error_exit_0", hcr.CODEX_OUTCOME_ERROR, 0),
            ("nonzero_exit", hcr.CODEX_OUTCOME_NONZERO_EXIT, 1),
            ("malformed_terminal", hcr.CODEX_OUTCOME_MALFORMED_STREAM, 0),
            ("missing_terminal", hcr.CODEX_OUTCOME_MISSING_TERMINAL, 0),
            ("model_unavailable", hcr.CODEX_OUTCOME_TURN_FAILED, 1),
        )
        for mode, expected_cls, expected_rc in fail_cases:
            with self.subTest(mode=mode):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    fake = install_fake_codex_cli(
                        root / "fake",
                        FakeCodexScenario(stream_mode=mode),
                    )
                    argv = hcr.build_codex_exec_argv(
                        "Check fault mode",
                        executable=str(fake.executable),
                        model="nonexistent-model"
                        if mode == "model_unavailable"
                        else None,
                    )
                    proc = subprocess.run(
                        argv,
                        cwd=str(root),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, expected_rc)
                    cls = hcr.classify_codex_jsonl_stream(
                        proc.stdout, proc.returncode, stderr=proc.stderr
                    )
                    self.assertFalse(cls.ok)
                    self.assertEqual(cls.classification, expected_cls)
                    if mode == "model_unavailable":
                        self.assertIn("nonexistent-model", cls.error_message)

        # 7. stall mode: bounded timeout terminates child and preserves thread_id.
        # Allow enough startup budget on Windows for the distlib launcher to emit thread.started
        # before stalling, and retry temp cleanup while Windows releases the killed .exe image.
        td = tempfile.mkdtemp()
        try:
            root = Path(td)
            fake = install_fake_codex_cli(
                root / "fake",
                FakeCodexScenario(stream_mode="stall", hang_seconds=15.0),
            )
            argv = hcr.build_codex_exec_argv(
                "Stall test", executable=str(fake.executable)
            )
            rc, out, err, timed_out, _ = hcr.run_kiro_v3_subprocess(
                argv,
                cwd=root,
                env=dict(os.environ),
                timeout_seconds=2.5 if os.name == "nt" else 0.5,
            )
            self.assertTrue(timed_out)
            self.assertEqual(rc, 124)
            cls = hcr.classify_codex_jsonl_stream(
                out, rc, stderr=err, timed_out=timed_out
            )
            self.assertFalse(cls.ok)
            self.assertEqual(cls.classification, hcr.CODEX_OUTCOME_TIMEOUT)
            self.assertIsNotNone(cls.thread_id)
        finally:
            worktree_lease.rmtree_with_nfs_retry(
                Path(td), max_attempts=10, base_delay=0.2
            )

        # 8. secret_echo mode: runtime-constructed OPENAI_API_KEY & CODEX_ACCESS_TOKEN
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            syn_api_key = _synthetic_openai_key("echo991")
            syn_access = _synthetic_codex_token("echo992")
            fake = install_fake_codex_cli(
                root / "fake",
                FakeCodexScenario(stream_mode="secret_echo"),
            )
            argv = hcr.build_codex_exec_argv(
                "Secret echo check", executable=str(fake.executable)
            )
            env = {
                **os.environ,
                "OPENAI_API_KEY": syn_api_key,
                "CODEX_ACCESS_TOKEN": syn_access,
            }
            proc = subprocess.run(
                argv,
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn(syn_api_key, proc.stdout)
            self.assertIn(syn_access, proc.stdout)
            self.assertIn(syn_api_key, proc.stderr)
            self.assertIn(syn_access, proc.stderr)

            # Verify RedactionPolicy scrubs both runtime-constructed secrets cleanly
            policy = RedactionPolicy(patterns=[syn_api_key, syn_access])
            redacted, was_redacted = policy.redact(
                {"stdout": proc.stdout, "stderr": proc.stderr}
            )
            self.assertTrue(was_redacted)
            self.assertNotIn(syn_api_key, str(redacted["stdout"]))
            self.assertNotIn(syn_access, str(redacted["stdout"]))
            self.assertNotIn(syn_api_key, str(redacted["stderr"]))
            self.assertNotIn(syn_access, str(redacted["stderr"]))

    def test_timeout_drains_buffered_stdout_when_timeout_exception_has_none_output(
        self,
    ) -> None:
        """On Windows, Popen.communicate(timeout=...) leaves TimeoutExpired.stdout as None until
        the child dies and communicate() is called again; verify run_kiro_v3_subprocess preserves
        the flushed thread.started record in that case."""
        from unittest import mock

        flushed_jsonl = (
            json.dumps({"type": "thread.started", "thread_id": "thr-win-drain-01"})
            + "\n"
            + json.dumps({"type": "turn.started"})
            + "\n"
        )

        class _FakeWindowsPopen:
            def __init__(self, *args: object, **kwargs: object) -> None:
                self.pid = 99999
                self.returncode: int | None = None
                self.stdout = None
                self.stderr = None
                self._calls = 0

            def poll(self) -> int | None:
                return self.returncode

            def communicate(self, timeout: float | None = None) -> tuple[str, str]:
                self._calls += 1
                if self._calls == 1:
                    raise subprocess.TimeoutExpired(
                        cmd=["codex"], timeout=timeout or 1.0, output=None, stderr=None
                    )
                return flushed_jsonl, ""

        def _fake_terminate(proc: object, **kwargs: object) -> None:
            self.assertFalse(kwargs.get("close_streams", True))
            setattr(proc, "returncode", 1)

        with (
            mock.patch.object(subprocess, "Popen", _FakeWindowsPopen),
            mock.patch.object(
                hcr.runner_shutdown, "terminate_process", side_effect=_fake_terminate
            ),
            mock.patch.object(hcr.runner_shutdown, "_close_process_streams"),
        ):
            rc, out, err, timed_out, _ = hcr.run_kiro_v3_subprocess(
                ["codex", "exec", "stall"],
                cwd=Path("."),
                env={},
                timeout_seconds=0.5,
            )

        self.assertTrue(timed_out)
        self.assertEqual(rc, 124)
        cls = hcr.classify_codex_jsonl_stream(out, rc, stderr=err, timed_out=timed_out)
        self.assertEqual(cls.classification, hcr.CODEX_OUTCOME_TIMEOUT)
        self.assertEqual(cls.thread_id, "thr-win-drain-01")


if __name__ == "__main__":
    unittest.main()
