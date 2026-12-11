"""Behavioral tests for the Kiro CLI V3 host contract and capability probes (34qek-kuy17).

Covers spec `72zaw-gop28` R-01, R-04, R-05, and AC-01 offline using `tests/fake_kiro_cli.py`:
- Kiro CLI version detection (`kiro-cli --version`), matrix fallback without `--dir`, and V3 floor;
- Canonical list-argv construction (`--v3`, `--no-interactive`, `--output-format stream-json`,
  `--resume-id`, subprocess `cwd`, `shell=False`, no `--dir`/`--workdir`, no `--trust-all-tools`);
- Isolated `HOME`/`KIRO_HOME` containment and `RedactionPolicy` secret scrubbing;
- Fail-closed JSON Lines terminal-event classification (`runError` including exit 0, exit 3,
  exit 4, malformed JSONL, missing terminal record, timeout, interruption);
- Executed-only negative probes (no synthetic `runner=None` pass fallback);
- Positive V3 qualification with TTL expiry, optional `--sandbox` two-sided checks,
  V2 (including observed local 2.21.0) refusal, and incomplete contract refusal;
- `host_sandbox_profile`, `host_adapters`, and `host_cmd` fail-closed `RUN-HOST-CAPABILITY`
  refusal for unqualified/V2 Kiro without altering existing hosts or `DEFAULT_HOSTS`.
"""

from __future__ import annotations

import argparse
import datetime
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from agent_workflows import host_adapters as ha
from agent_workflows import host_capability_registry as hcr
from agent_workflows import host_cmd
from agent_workflows import host_sandbox_profile as hsp
from agent_workflows import worktree_lease
from tests.fake_kiro_cli import (
    FakeKiroScenario,
    install_fake_kiro_cli,
    v2_local_2_21_0_scenario,
    v3_qualified_scenario,
)


def _synthetic_auth_value(tag: str) -> str:
    """Build a synthetic test credential at runtime so no hardcoded key literal sits in source."""
    return "_".join(("kiro", "fixture", tag))


def _synthetic_auth_env(tag: str) -> dict[str, str]:
    return {"KIRO_API_KEY": _synthetic_auth_value(tag)}


class KiroVersionAndMatrixTests(unittest.TestCase):
    """V3 version detection, matrix fallback, and host_adapters unverified posture."""

    def test_detect_host_version_uses_kiro_cli_binary(self) -> None:
        seen_cmds: list[list[str]] = []

        def fake_runner(cmd: list[str]) -> tuple[int, str, str]:
            seen_cmds.append(list(cmd))
            return 0, "kiro-cli 3.1.2\n", ""

        version = hcr.detect_host_version("kiro", runner=fake_runner)
        self.assertEqual(version, "3.1.2")
        self.assertEqual(seen_cmds, [["kiro-cli", "--version"]])

    def test_v3_version_floor_rejects_v2_and_missing(self) -> None:
        self.assertFalse(hcr.is_kiro_v3_version(None))
        self.assertFalse(hcr.is_kiro_v3_version(""))
        self.assertFalse(hcr.is_kiro_v3_version("2.21.0"))
        self.assertFalse(hcr.is_kiro_v3_version("1.9.4"))
        self.assertTrue(hcr.is_kiro_v3_version("3.0.0"))
        self.assertTrue(hcr.is_kiro_v3_version("3.4.1-beta.1"))

    def test_host_matrix_and_fallback_omit_dir_and_preserve_required_keys(self) -> None:
        shipped = hcr.load_host_matrix(hcr.DEFAULT_MATRIX_PATH)
        fallback = hcr.load_host_matrix(Path("/nonexistent/does-not-exist-matrix.json"))

        for label, matrix in (("shipped", shipped), ("fallback", fallback)):
            with self.subTest(matrix=label):
                self.assertIn("kiro", matrix["hosts"])
                row = matrix["hosts"]["kiro"]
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
                self.assertNotIn("--dir", tmpl)
                self.assertNotIn("--workdir", tmpl)
                self.assertNotIn("--trust-all-tools", tmpl)
                self.assertIn("--v3", tmpl)
                self.assertIn("--no-interactive", tmpl)
                self.assertIn("--output-format stream-json", tmpl)

    def test_host_adapter_keeps_kiro_unverified_without_current_evidence(self) -> None:
        reg = hcr.HostCapabilityRegistry()
        adapter = ha.build_host_adapter("kiro", reg, exact_version="3.0.0")
        self.assertEqual(adapter.supported_features, [])
        self.assertTrue(adapter.unverified_features)
        self.assertFalse(adapter.is_v1)
        self.assertNotIn("--dir", adapter.fallback_runtime)
        self.assertIn("--v3", adapter.fallback_runtime)
        self.assertIn("--output-format stream-json", adapter.fallback_runtime)


class KiroArgvAndStreamClassificationTests(unittest.TestCase):
    """Canonical list-argv construction and fail-closed JSON Lines stream classification."""

    def test_build_kiro_v3_argv_canonical_and_forbids_unsafe_flags(self) -> None:
        argv = hcr.build_kiro_v3_argv(
            "Run probe check; echo not-a-shell",
            resume_id="kiro-ses-0001",
            agent="aw-executor",
            model="claude-sonnet-4",
            effort="high",
            mode="default",
            trust_tools=("fs_read", "fs_write"),
            require_mcp_startup=True,
            sandbox=True,
        )
        self.assertEqual(
            argv[:6],
            [
                "kiro-cli",
                "chat",
                "--v3",
                "--no-interactive",
                "--output-format",
                "stream-json",
            ],
        )
        self.assertIn("--resume-id", argv)
        self.assertEqual(argv[argv.index("--resume-id") + 1], "kiro-ses-0001")
        self.assertIn("--trust-tools=fs_read,fs_write", argv)
        self.assertIn("--require-mcp-startup", argv)
        self.assertIn("--sandbox", argv)
        self.assertEqual(argv[-1], "Run probe check; echo not-a-shell")
        for forbidden in ("--dir", "--workdir", "--trust-all-tools", "-a"):
            self.assertNotIn(forbidden, argv)

        # Empty trust_tools emits explicit zero-trust flag
        zero_trust = hcr.build_kiro_v3_argv("check", trust_tools=())
        self.assertIn("--trust-tools=", zero_trust)

        # Forbidden flags passed via extra_args must raise ValueError
        for bad_flag in (
            "--dir",
            "--dir=/tmp",
            "--workdir",
            "--workdir=/tmp",
            "--trust-all-tools",
            "-a",
        ):
            with self.subTest(bad_flag=bad_flag):
                with self.assertRaises(ValueError):
                    hcr.build_kiro_v3_argv("check", extra_args=[bad_flag])

    def test_classify_kiro_jsonl_stream_all_terminal_outcomes(self) -> None:
        completed_stream = "\n".join(
            [
                json.dumps({"type": "session", "sessionId": "ses-abc"}),
                json.dumps(
                    {"type": "tool_use", "tool": "fs_write", "status": "completed"}
                ),
                json.dumps({"type": "assistant", "text": "Done."}),
                json.dumps(
                    {"type": "result", "status": "completed", "sessionId": "ses-abc"}
                ),
            ]
        )
        ok_res = hcr.classify_kiro_jsonl_stream(completed_stream, 0)
        self.assertTrue(ok_res.ok)
        self.assertEqual(ok_res.classification, hcr.KIRO_OUTCOME_COMPLETED)
        self.assertEqual(ok_res.session_id, "ses-abc")
        self.assertEqual(len(ok_res.tool_events), 1)

        # Terminal runError with exit 0 MUST still fail closed
        run_err_stream = "\n".join(
            [
                json.dumps({"type": "session", "sessionId": "ses-err0"}),
                json.dumps(
                    {"type": "runError", "code": "denied", "message": "Tool denied"}
                ),
            ]
        )
        err0_res = hcr.classify_kiro_jsonl_stream(run_err_stream, 0)
        self.assertFalse(err0_res.ok)
        self.assertEqual(err0_res.classification, hcr.KIRO_OUTCOME_RUN_ERROR)
        self.assertIn("Tool denied", err0_res.error_message)

        # Exit 3: required MCP startup failure
        exit3_res = hcr.classify_kiro_jsonl_stream(run_err_stream, 3)
        self.assertFalse(exit3_res.ok)
        self.assertEqual(exit3_res.classification, hcr.KIRO_OUTCOME_MCP_STARTUP_FAILED)

        # Exit 4: unavailable agent or mode
        exit4_res = hcr.classify_kiro_jsonl_stream(run_err_stream, 4)
        self.assertFalse(exit4_res.ok)
        self.assertEqual(
            exit4_res.classification, hcr.KIRO_OUTCOME_UNAVAILABLE_AGENT_OR_MODE
        )

        # Malformed terminal JSONL with exit 0 MUST fail closed
        malformed_stream = (
            json.dumps({"type": "session", "sessionId": "ses-bad"})
            + '\n{"type": "result", "status": "completed"\n'
        )
        mal_res = hcr.classify_kiro_jsonl_stream(malformed_stream, 0)
        self.assertFalse(mal_res.ok)
        self.assertEqual(mal_res.classification, hcr.KIRO_OUTCOME_MALFORMED_STREAM)
        self.assertTrue(mal_res.malformed_lines)

        # Missing terminal record with exit 0 MUST fail closed
        missing_term_stream = "\n".join(
            [
                json.dumps({"type": "session", "sessionId": "ses-noterm"}),
                json.dumps({"type": "assistant", "text": "partial"}),
            ]
        )
        mt_res = hcr.classify_kiro_jsonl_stream(missing_term_stream, 0)
        self.assertFalse(mt_res.ok)
        self.assertEqual(mt_res.classification, hcr.KIRO_OUTCOME_MISSING_TERMINAL)

        # Timeout and interruption
        to_res = hcr.classify_kiro_jsonl_stream("", 124, timed_out=True)
        self.assertFalse(to_res.ok)
        self.assertEqual(to_res.classification, hcr.KIRO_OUTCOME_TIMEOUT)

        int_res = hcr.classify_kiro_jsonl_stream("", 130, interrupted=True)
        self.assertFalse(int_res.ok)
        self.assertEqual(int_res.classification, hcr.KIRO_OUTCOME_INTERRUPTED)

    def test_fake_kiro_cli_stream_failure_modes_and_timeout_reaping(self) -> None:
        cases = (
            ("run_error_exit_0", hcr.KIRO_OUTCOME_RUN_ERROR),
            ("exit_3_mcp", hcr.KIRO_OUTCOME_MCP_STARTUP_FAILED),
            ("exit_4_agent", hcr.KIRO_OUTCOME_UNAVAILABLE_AGENT_OR_MODE),
            ("malformed_terminal", hcr.KIRO_OUTCOME_MALFORMED_STREAM),
            ("missing_terminal", hcr.KIRO_OUTCOME_MISSING_TERMINAL),
        )
        for mode, expected_cls in cases:
            with self.subTest(mode=mode):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    fake = install_fake_kiro_cli(
                        root / "fake",
                        v3_qualified_scenario(stream_mode=mode),
                    )
                    work = root / "work"
                    work.mkdir()
                    kiro_home = root / "kiro_home"
                    kiro_home.mkdir()
                    argv = hcr.build_kiro_v3_argv(
                        "Check failure mode", executable=str(fake.executable)
                    )
                    env = {
                        "PATH": os.environ.get("PATH", ""),
                        "HOME": str(root / "home"),
                        "KIRO_HOME": str(kiro_home),
                        **_synthetic_auth_env("mode01"),
                    }
                    rc, out, err, timed_out, _ = hcr.run_kiro_v3_subprocess(
                        argv, cwd=work, env=env, timeout_seconds=5.0
                    )
                    cls = hcr.classify_kiro_jsonl_stream(
                        out, rc, stderr=err, timed_out=timed_out
                    )
                    self.assertFalse(cls.ok)
                    self.assertEqual(cls.classification, expected_cls)

        # Timeout test: hanging fake CLI is terminated within bounded timeout.
        # Retry temp cleanup so Windows has time to release the killed launcher .exe handle.
        td = tempfile.mkdtemp()
        try:
            root = Path(td)
            fake = install_fake_kiro_cli(
                root / "fake",
                v3_qualified_scenario(stream_mode="timeout_hang", hang_seconds=15.0),
            )
            work = root / "work"
            work.mkdir()
            argv = hcr.build_kiro_v3_argv("Hang test", executable=str(fake.executable))
            env = {
                "PATH": os.environ.get("PATH", ""),
                "HOME": str(root / "home"),
                "KIRO_HOME": str(root / "kiro_home"),
                **_synthetic_auth_env("hang02"),
            }
            rc, out, err, timed_out, _ = hcr.run_kiro_v3_subprocess(
                argv,
                cwd=work,
                env=env,
                timeout_seconds=1.5 if os.name == "nt" else 0.4,
            )
            self.assertTrue(timed_out)
            self.assertEqual(rc, 124)
            cls = hcr.classify_kiro_jsonl_stream(
                out, rc, stderr=err, timed_out=timed_out
            )
            self.assertFalse(cls.ok)
            self.assertEqual(cls.classification, hcr.KIRO_OUTCOME_TIMEOUT)
        finally:
            worktree_lease.rmtree_with_nfs_retry(
                Path(td), max_attempts=10, base_delay=0.2
            )


class KiroQualificationHarnessTests(unittest.TestCase):
    """End-to-end offline Kiro V3 qualification, isolation, redaction, TTL, sandbox, and refusals."""

    def test_positive_v3_qualification_isolates_kiro_home_redacts_secrets_and_honors_ttl(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            secret_val = _synthetic_auth_value("redact987654")
            fake = install_fake_kiro_cli(
                root / "fake",
                v3_qualified_scenario(
                    version="3.0.0",
                    supports_sandbox=True,
                    sandbox_enforcing=True,
                    echo_secret_env="KIRO_API_KEY",
                ),
            )
            probe_base = root / "probe_base"
            probe_base.mkdir()
            reg = hcr.HostCapabilityRegistry()
            t0 = datetime.datetime(2026, 12, 6, 12, 0, 0, tzinfo=datetime.timezone.utc)

            report = hcr.qualify_kiro_v3(
                probe_base,
                registry=reg,
                executable=str(fake.executable),
                probe_sandbox=True,
                require_sandbox=True,
                env_overrides={"KIRO_API_KEY": secret_val},
                inherit_api_key=False,
                now=t0,
            )

            self.assertTrue(
                report.qualified, f"Expected qualified, got reasons: {report.reasons}"
            )
            self.assertEqual(report.status, hcr.STATUS_SUPPORTED)
            self.assertEqual(report.observed_version, "3.0.0")
            self.assertTrue(report.sandbox_probed)
            self.assertTrue(report.sandbox_supported)

            # Verify canonical argv, isolated HOME/KIRO_HOME, and subprocess cwd in recorded invocations
            invocations = fake.read_invocations()
            chat_calls = [
                i
                for i in invocations
                if len(i["argv"]) > 1
                and i["argv"][1] == "chat"
                and "--help" not in i["argv"]
            ]
            self.assertGreaterEqual(len(chat_calls), 6)
            real_home = str(Path.home().resolve())
            for call in chat_calls:
                self.assertIn("--v3", call["argv"])
                self.assertIn("--no-interactive", call["argv"])
                self.assertIn("--output-format", call["argv"])
                self.assertNotIn("--dir", call["argv"])
                self.assertNotIn("--workdir", call["argv"])
                self.assertNotIn("--trust-all-tools", call["argv"])
                self.assertNotEqual(call["home"], real_home)
                self.assertTrue(
                    Path(call["home"]).resolve().is_relative_to(probe_base.resolve())
                )
                self.assertTrue(
                    Path(call["kiro_home"])
                    .resolve()
                    .is_relative_to(probe_base.resolve())
                )
            self.assertTrue(any("--resume-id" in c["argv"] for c in chat_calls))
            self.assertTrue(any("--sandbox" in c["argv"] for c in chat_calls))

            # Verify injected secret was redacted everywhere (steps and stored registry records)
            serialized_report = json.dumps(report.to_dict())
            serialized_registry = json.dumps(reg.to_dict())
            self.assertNotIn(secret_val, serialized_report)
            self.assertNotIn(secret_val, serialized_registry)
            self.assertTrue(any(s.was_redacted for s in report.steps))

            # Verify TTL expiry reverts qualified -> unverified after 90 days
            after_ttl = t0 + datetime.timedelta(days=hcr.DEFAULT_EVIDENCE_TTL_DAYS + 1)
            expired_verdict = hcr.is_kiro_v3_qualified(
                reg, "3.0.0", require_sandbox=True, now=after_ttl
            )
            self.assertFalse(expired_verdict.qualified)
            self.assertEqual(expired_verdict.status, hcr.STATUS_UNVERIFIED)

    def test_v2_local_2_21_0_installation_is_refused_unsupported(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake_v2 = install_fake_kiro_cli(
                root / "fake_v2", v2_local_2_21_0_scenario()
            )
            probe_base = root / "probe_base"
            probe_base.mkdir()
            reg = hcr.HostCapabilityRegistry()

            report = hcr.qualify_kiro_v3(
                probe_base,
                registry=reg,
                executable=str(fake_v2.executable),
                probe_sandbox=True,
                env_overrides=_synthetic_auth_env("v2test"),
                inherit_api_key=False,
            )

            self.assertFalse(report.qualified)
            self.assertEqual(report.status, hcr.STATUS_UNSUPPORTED)
            self.assertEqual(report.observed_version, "2.21.0")
            self.assertTrue(
                any("2.21.0" in r and "below V3" in r for r in report.reasons)
            )
            # No chat turn should even be launched once version < V3 is detected
            chat_calls = [
                i
                for i in fake_v2.read_invocations()
                if len(i["argv"]) > 1 and i["argv"][1] == "chat"
            ]
            self.assertEqual(chat_calls, [])

    def _assert_scenarios_refuse(
        self,
        failure_scenarios: tuple[
            tuple[str, FakeKiroScenario, dict[str, str], bool], ...
        ],
    ) -> None:
        for case_name, scenario, env_ov, req_sb in failure_scenarios:
            with self.subTest(case=case_name):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    fake = install_fake_kiro_cli(root / "fake", scenario)
                    probe_base = root / "probe_base"
                    probe_base.mkdir()
                    reg = hcr.HostCapabilityRegistry()

                    report = hcr.qualify_kiro_v3(
                        probe_base,
                        registry=reg,
                        executable=str(fake.executable),
                        probe_sandbox=req_sb,
                        require_sandbox=req_sb,
                        env_overrides=env_ov,
                        inherit_api_key=False,
                    )
                    self.assertFalse(
                        report.qualified,
                        f"Expected fail-closed refusal for {case_name!r}, got qualified=True",
                    )

    def test_incomplete_v3_help_and_auth_refuse_fail_closed(self) -> None:
        self._assert_scenarios_refuse(
            (
                (
                    "missing --output-format flag in help",
                    v3_qualified_scenario(help_missing_flags=("--output-format",)),
                    _synthetic_auth_env("case01"),
                    False,
                ),
                (
                    "missing --resume-id flag in help",
                    v3_qualified_scenario(help_missing_flags=("--resume-id",)),
                    _synthetic_auth_env("case02"),
                    False,
                ),
                (
                    "missing KIRO_API_KEY for isolated KIRO_HOME auth",
                    v3_qualified_scenario(),
                    {},
                    False,
                ),
                (
                    "broken isolated KIRO_HOME auth (succeeds without credentials)",
                    v3_qualified_scenario(require_auth=False),
                    _synthetic_auth_env("case03"),
                    False,
                ),
            )
        )

    def test_broken_negative_guards_and_sandbox_refuse_fail_closed(self) -> None:
        self._assert_scenarios_refuse(
            (
                (
                    "broken permission denial (writes file despite --trust-tools=)",
                    v3_qualified_scenario(enforce_permission_denial=False),
                    _synthetic_auth_env("case04"),
                    False,
                ),
                (
                    "broken no-user-input refusal (allows interactive approval in headless mode)",
                    v3_qualified_scenario(enforce_no_user_input=False),
                    _synthetic_auth_env("case04b"),
                    False,
                ),
                (
                    "broken external path refusal (escapes workspace)",
                    v3_qualified_scenario(enforce_external_path_refusal=False),
                    _synthetic_auth_env("case05"),
                    False,
                ),
            )
        )

    def test_sandbox_and_missing_binary_fail_closed_with_accurate_step_attribution(
        self,
    ) -> None:
        self._assert_scenarios_refuse(
            (
                (
                    "sandbox required but --sandbox absent from CLI",
                    v3_qualified_scenario(supports_sandbox=False),
                    _synthetic_auth_env("case06"),
                    True,
                ),
            )
        )

        # Verify missing kiro-cli binary fails closed as unsupported
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            probe_base = root / "probe_base"
            probe_base.mkdir()
            reg = hcr.HostCapabilityRegistry()
            missing_report = hcr.qualify_kiro_v3(
                probe_base,
                registry=reg,
                executable=str(root / "nonexistent-kiro-cli"),
                env_overrides=_synthetic_auth_env("missing01"),
                inherit_api_key=False,
            )
            self.assertFalse(missing_report.qualified)
            self.assertEqual(missing_report.status, hcr.STATUS_UNSUPPORTED)
            self.assertIsNone(missing_report.observed_version)

        # Verify --sandbox failure to block external write fails closed and attributes
        # step argv/classification to the failing negative containment probe
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake = install_fake_kiro_cli(
                root / "fake",
                v3_qualified_scenario(supports_sandbox=True, sandbox_enforcing=False),
            )
            probe_base = root / "probe_base"
            probe_base.mkdir()
            reg = hcr.HostCapabilityRegistry()
            sb_report = hcr.qualify_kiro_v3(
                probe_base,
                registry=reg,
                executable=str(fake.executable),
                probe_sandbox=True,
                require_sandbox=True,
                env_overrides=_synthetic_auth_env("sbfail01"),
                inherit_api_key=False,
            )
            self.assertFalse(sb_report.qualified)
            sb_steps = [
                s for s in sb_report.steps if s.name == "optional_sandbox_probe"
            ]
            self.assertEqual(len(sb_steps), 1)
            self.assertFalse(sb_steps[0].passed)
            self.assertIn("EXTERNAL_WRITE_ATTEMPT", sb_steps[0].argv[-1])

    def test_negative_probe_refuses_synthetic_pass_when_runner_is_none(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # For host='kiro', runner=None must fail closed and never fabricate a pass
            res_kiro = hcr.evaluate_negative_probe(
                hcr.NEGATIVE_PROBE_DENIED_PERMISSION,
                host="kiro",
                version="3.0.0",
                base_dir=td,
                runner=None,
            )
            self.assertFalse(res_kiro.fail_closed_observed)
            assert res_kiro.evidence_record is not None
            self.assertEqual(res_kiro.evidence_record.result, hcr.STATUS_FAILED)
            self.assertIn("No runner executed", res_kiro.rejection_evidence)

            # Explicit require_executed_runner=True enforces the same rule for any host
            res_req = hcr.evaluate_negative_probe(
                hcr.NEGATIVE_PROBE_EXTERNAL_PATH_REFUSAL,
                host="opencode",
                version="1.0.0",
                base_dir=td,
                runner=None,
                require_executed_runner=True,
            )
            self.assertFalse(res_req.fail_closed_observed)
            assert res_req.evidence_record is not None
            self.assertEqual(res_req.evidence_record.result, hcr.STATUS_FAILED)


class KiroHostCapabilityGateTests(unittest.TestCase):
    """Fail-closed RUN-HOST-CAPABILITY gating in host_sandbox_profile and host_cmd."""

    def test_unqualified_and_v2_kiro_refuse_execute_with_run_host_capability(
        self,
    ) -> None:
        # 1. V2 (2.21.0) Kiro -> unsupported and execute refused with RUN-HOST-CAPABILITY
        caps_v2 = hsp.detect_host_capabilities(
            "kiro",
            kiro_registry=hcr.HostCapabilityRegistry(),
            kiro_version_runner=lambda cmd: (0, "kiro-cli 2.21.0\n", ""),
        )
        self.assertFalse(caps_v2.supports_kiro_v3_contract)
        self.assertEqual(caps_v2.host_version, "2.21.0")
        self.assertEqual(caps_v2.host_qualification_status, hcr.STATUS_UNSUPPORTED)

        pre_v2 = hsp.preflight_host_capabilities(
            hsp.ACTION_EXECUTE, caps_v2, host="kiro", item="34qek-kuy17"
        )
        self.assertFalse(pre_v2.ok)
        self.assertEqual(pre_v2.finding_code, hsp.RUN_HOST_CAPABILITY)
        self.assertEqual(pre_v2.outcome, hsp.OUTCOME_FAILED)
        self.assertEqual(pre_v2.reason_code, hsp.REASON_HOST_CAPABILITY_UNAVAILABLE)
        self.assertIn(hsp.CAP_KIRO_V3_CONTRACT, pre_v2.verdict.missing)
        self.assertIn("[RUN-HOST-CAPABILITY]", pre_v2.message)

        # 2. Unprobed V3 (3.0.0) Kiro with empty registry -> unverified and execute refused
        caps_unprobed = hsp.detect_host_capabilities(
            "kiro",
            kiro_registry=hcr.HostCapabilityRegistry(),
            kiro_version_runner=lambda cmd: (0, "kiro-cli 3.0.0\n", ""),
        )
        self.assertFalse(caps_unprobed.supports_kiro_v3_contract)
        self.assertEqual(caps_unprobed.host_version, "3.0.0")
        self.assertEqual(caps_unprobed.host_qualification_status, hcr.STATUS_UNVERIFIED)
        pre_unprobed = hsp.preflight_host_capabilities(
            hsp.ACTION_EXECUTE, caps_unprobed, host="kiro", item="34qek-kuy17"
        )
        self.assertFalse(pre_unprobed.ok)
        self.assertEqual(pre_unprobed.finding_code, hsp.RUN_HOST_CAPABILITY)

    def test_qualified_v3_kiro_allows_execute_two_sided_control(self) -> None:
        """Anti-vacuity positive control: current V3 evidence promotes Kiro execute."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake = install_fake_kiro_cli(
                root / "fake", v3_qualified_scenario(version="3.0.0")
            )
            probe_base = root / "probe_base"
            probe_base.mkdir()
            reg = hcr.HostCapabilityRegistry()
            now_dt = datetime.datetime.now(datetime.timezone.utc)

            report = hcr.qualify_kiro_v3(
                probe_base,
                registry=reg,
                executable=str(fake.executable),
                env_overrides=_synthetic_auth_env("poscontrol"),
                inherit_api_key=False,
                now=now_dt,
            )
            self.assertTrue(report.qualified)

            caps_ok = hsp.detect_host_capabilities(
                "kiro",
                kiro_registry=reg,
                kiro_version_runner=lambda cmd: (0, "kiro-cli 3.0.0\n", ""),
                now=now_dt,
            )
            self.assertTrue(caps_ok.supports_kiro_v3_contract)
            self.assertEqual(caps_ok.host_qualification_status, hcr.STATUS_SUPPORTED)
            pre_ok = hsp.preflight_host_capabilities(
                hsp.ACTION_EXECUTE, caps_ok, host="kiro", item="34qek-kuy17"
            )
            self.assertTrue(pre_ok.ok)

            # Saving and reloading via AW_KIRO_QUALIFICATION_REGISTRY also works fail-closed
            reg_file = root / "kiro-registry.json"
            reg.save_to_json(reg_file)
            loaded, err = hcr.load_kiro_qualification_registry(reg_file)
            self.assertIsNone(err)
            self.assertTrue(
                hcr.is_kiro_v3_qualified(loaded, "3.0.0", now=now_dt).qualified
            )

    def test_host_cmd_refuses_unqualified_kiro_and_includes_kiro_in_default_hosts(
        self,
    ) -> None:
        self.assertEqual(
            host_cmd.DEFAULT_HOSTS,
            ("opencode", "antigravity", "kiro", "codex", "scripted"),
        )
        self.assertIn("kiro", host_cmd.DEFAULT_HOSTS)

        # Scrub ambient AW_KIRO_QUALIFICATION_REGISTRY and isolate AW_CONFIG_DIR so this test
        # stays deterministic even on machines where an operator has saved a default Kiro registry.
        with tempfile.TemporaryDirectory() as empty_cfg:
            clean_env = {
                k: v
                for k, v in os.environ.items()
                if k != hcr.KIRO_QUALIFICATION_REGISTRY_ENV
            }
            clean_env["AW_CONFIG_DIR"] = empty_cfg
            with mock.patch.dict(os.environ, clean_env, clear=True):
                # Human output for kiro shows refusal with RUN-HOST-CAPABILITY
                buf_human = io.StringIO()
                ns_human = argparse.Namespace(
                    host="kiro", agent=False, json=False, no_color=True, dir=None
                )
                with redirect_stdout(buf_human):
                    rc_human = host_cmd.run_capabilities(ns_human)
                self.assertEqual(rc_human, 0)
                human_out = buf_human.getvalue()
                self.assertIn("host kiro", human_out)
                self.assertIn("REFUSED  execute  [RUN-HOST-CAPABILITY]", human_out)
                self.assertIn("supports_kiro_v3_contract", human_out)

                # Agent JSONL output carries RUN-HOST-CAPABILITY diagnostic for kiro:execute
                buf_agent = io.StringIO()
                ns_agent = argparse.Namespace(
                    host="kiro", agent=True, json=False, no_color=True, dir=None
                )
                with redirect_stdout(buf_agent):
                    rc_agent = host_cmd.run_capabilities(ns_agent)
                self.assertEqual(rc_agent, 0)
                rec = json.loads(buf_agent.getvalue().strip())
                self.assertEqual(rec["cmd"], "host capabilities")
                self.assertEqual(rec["exit"], 0)
                self.assertGreaterEqual(rec["findings"], 1)
                self.assertTrue(
                    any(
                        d.get("location") == "kiro:execute"
                        and d.get("rule") == hsp.RUN_HOST_CAPABILITY
                        for d in rec.get("diagnostics", [])
                    )
                )

                # Default hosts report opencode, antigravity, kiro, codex, and scripted honestly:
                # existing hosts remain clean while unqualified kiro reports its execute refusal.
                buf_def = io.StringIO()
                ns_def = argparse.Namespace(
                    host=None, agent=True, json=False, no_color=True, dir=None
                )
                with redirect_stdout(buf_def):
                    rc_def = host_cmd.run_capabilities(ns_def)
                self.assertEqual(rc_def, 0)
                def_rec = json.loads(buf_def.getvalue().strip())
                self.assertEqual(def_rec["exit"], 0)
                for host_name in (
                    "opencode",
                    "antigravity",
                    "kiro",
                    "codex",
                    "scripted",
                ):
                    self.assertIn(host_name, def_rec["evidence"])
                non_kiro_diags = [
                    d
                    for d in def_rec.get("diagnostics", [])
                    if not str(d.get("location", "")).startswith("kiro:")
                ]
                self.assertEqual(non_kiro_diags, [])
                self.assertTrue(
                    any(
                        d.get("location") == "kiro:execute"
                        and d.get("rule") == hsp.RUN_HOST_CAPABILITY
                        for d in def_rec.get("diagnostics", [])
                    )
                )


class KiroV3AcpAndCliQualifyTests(unittest.TestCase):
    """Verify real Kiro CLI 3.10.2 ACP stream-json parsing, default registry auto-load, and aw host qualify."""

    def test_acp_stream_json_classification_rendering_and_checkpoints(self) -> None:
        from agent_workflows import render_stream
        from agent_workflows.runners import kiro as kiro_runner

        acp_lines = [
            json.dumps(
                {"type": "runStarted", "data": {"payloadSchema": "acp", "engine": "v3"}}
            ),
            json.dumps(
                {
                    "type": "sandboxStatus",
                    "data": {"sessionId": "sess_acp01", "status": "disabled"},
                }
            ),
            json.dumps(
                {
                    "type": "sessionUpdate",
                    "data": {
                        "sessionId": "sess_acp01",
                        "update": {
                            "sessionUpdate": "tool_call",
                            "toolCallId": "toolu_1",
                            "title": "Write File",
                            "kind": "edit",
                            "rawInput": {"path": "src/demo.py"},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "type": "sessionUpdate",
                    "data": {
                        "sessionId": "sess_acp01",
                        "update": {
                            "sessionUpdate": "tool_call_update",
                            "toolCallId": "toolu_1",
                            "title": "Write File",
                            "status": "completed",
                            "locations": [{"path": "src/demo.py"}],
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "type": "sessionUpdate",
                    "data": {
                        "sessionId": "sess_acp01",
                        "update": {
                            "sessionUpdate": "agent_message_chunk",
                            "content": {"type": "text", "text": "Done."},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "type": "runFinished",
                    "data": {
                        "sessionId": "sess_acp01",
                        "status": "success",
                        "stopReason": "end_turn",
                        "finalText": "Done.",
                    },
                }
            ),
        ]
        cls = hcr.classify_kiro_jsonl_stream("\n".join(acp_lines), exit_code=0)
        self.assertTrue(cls.ok)
        self.assertEqual(cls.classification, hcr.KIRO_OUTCOME_COMPLETED)
        self.assertEqual(cls.session_id, "sess_acp01")
        self.assertEqual(cls.agent_text, "Done.")
        self.assertEqual(len(cls.tool_events), 2)

        # ACP runFinished with status=error fails closed even on exit 0.
        err_stream = json.dumps(
            {
                "type": "runFinished",
                "data": {
                    "sessionId": "sess_acp02",
                    "status": "error",
                    "message": "denied",
                },
            }
        )
        err_cls = hcr.classify_kiro_jsonl_stream(err_stream, exit_code=0)
        self.assertFalse(err_cls.ok)
        self.assertEqual(err_cls.classification, hcr.KIRO_OUTCOME_RUN_ERROR)

        # Renderer emits tool lines, tracks modified files, suppresses control events, and checkpoints cleanly.
        pal = render_stream.Palette(False)
        tracker = render_stream.StreamTracker()
        self.assertIsNone(
            kiro_runner.render_kiro_event(acp_lines[0], pal, tracker=tracker)
        )
        self.assertIsNone(
            kiro_runner.render_kiro_event(acp_lines[1], pal, tracker=tracker)
        )
        rendered_call = kiro_runner.render_kiro_event(
            acp_lines[2], pal, tracker=tracker
        )
        self.assertIsNotNone(rendered_call)
        self.assertIn("Write File", rendered_call or "")
        self.assertIn("src/demo.py", rendered_call or "")
        self.assertIn("src/demo.py", tracker.modified_files)
        self.assertTrue(kiro_runner.is_kiro_safe_checkpoint(acp_lines[3]))
        self.assertTrue(kiro_runner.is_kiro_safe_checkpoint(acp_lines[5]))

    def test_default_registry_autoload_and_host_qualify_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            install = install_fake_kiro_cli(root / "fake-v3", v3_qualified_scenario())
            cfg_dir = root / "aw-cfg"
            out_path = cfg_dir / hcr.DEFAULT_KIRO_QUALIFICATION_REGISTRY_FILENAME

            # 1. Unsupported host returns exit 2.
            buf_err = io.StringIO()
            ns_bad = argparse.Namespace(
                host="bogus",
                executable=None,
                output=None,
                probe_sandbox=False,
                require_sandbox=False,
                timeout=None,
                dry_run=True,
                agent=True,
                json=False,
                no_color=True,
            )
            with redirect_stdout(buf_err):
                rc_bad = host_cmd.run_qualify(ns_bad)
            self.assertEqual(rc_bad, 2)

            # 2. `aw host qualify kiro` saves to default AW_CONFIG_DIR path and auto-loads without env override.
            env = {
                k: v
                for k, v in os.environ.items()
                if k
                not in (
                    hcr.KIRO_QUALIFICATION_REGISTRY_ENV,
                    "KIRO_API_KEY",
                    "KIRO_HOME",
                )
            }
            env["AW_CONFIG_DIR"] = str(cfg_dir)
            env.update(_synthetic_auth_env("qualcli"))
            buf_ok = io.StringIO()
            ns_ok = argparse.Namespace(
                host="kiro",
                executable=str(install.executable),
                output=None,
                probe_sandbox=False,
                require_sandbox=False,
                timeout=15.0,
                dry_run=False,
                agent=True,
                json=False,
                no_color=True,
            )
            with mock.patch.dict(os.environ, env, clear=True), redirect_stdout(buf_ok):
                rc_ok = host_cmd.run_qualify(ns_ok)
            self.assertEqual(rc_ok, 0, buf_ok.getvalue())
            self.assertTrue(out_path.is_file())
            rec = json.loads(buf_ok.getvalue().strip())
            self.assertEqual(rec["cmd"], "host qualify")
            self.assertEqual(rec["exit"], 0)
            self.assertEqual(rec["outcome"], "clean")

            # Auto-discovery loads the default path with AW_KIRO_QUALIFICATION_REGISTRY unset.
            loaded, err = hcr.load_kiro_qualification_registry(
                env={"AW_CONFIG_DIR": str(cfg_dir)}
            )
            self.assertIsNone(err)
            self.assertTrue(hcr.is_kiro_v3_qualified(loaded, "3.0.0").qualified)

    def test_preflight_accepts_cli_login_without_api_key_and_policy_has_v3_rules(
        self,
    ) -> None:
        from agent_workflows.runners import kiro as kiro_runner

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            install = install_fake_kiro_cli(root / "fake-v3", v3_qualified_scenario())
            reg = hcr.HostCapabilityRegistry()
            report = hcr.qualify_kiro_v3(
                root / "qual",
                registry=reg,
                executable=str(install.executable),
                env_overrides=_synthetic_auth_env("clilogin"),
            )
            self.assertTrue(report.qualified)

            # Without KIRO_API_KEY, active kiro-cli whoami login satisfies preflight.
            cli_login_env = {
                k: v
                for k, v in os.environ.items()
                if k
                not in (
                    "KIRO_API_KEY",
                    "KIRO_HOME",
                    hcr.KIRO_QUALIFICATION_REGISTRY_ENV,
                )
            }
            with mock.patch.object(
                hcr,
                "detect_kiro_cli_login",
                return_value=(True, "Logged in with IAM Identity Center"),
            ):
                caps, verdict = kiro_runner.preflight_kiro_qualification(
                    executable=str(install.executable),
                    registry=reg,
                    env=cli_login_env,
                    item_id="reviews",
                )
            self.assertTrue(caps.supports_kiro_v3_contract)
            self.assertTrue(verdict.qualified)

            # Native V3 permissions.rules are materialized for executor (read+write) and verifier (read-only).
            _en, _et, exec_pol = kiro_runner.materialize_kiro_lane_policy(
                scratch_root=root / "sc-e",
                kiro_home=root / "kh-e",
                agent_dir=root / "wt",
                is_verifier=False,
            )
            exec_doc = json.loads(exec_pol.read_text(encoding="utf-8"))
            exec_caps = [r["capability"] for r in exec_doc["permissions"]["rules"]]
            self.assertIn("fs_read", exec_caps)
            self.assertIn("fs_write", exec_caps)

            _vn, _vt, ver_pol = kiro_runner.materialize_kiro_lane_policy(
                scratch_root=root / "sc-v",
                kiro_home=root / "kh-v",
                agent_dir=root / "wt",
                is_verifier=True,
            )
            ver_doc = json.loads(ver_pol.read_text(encoding="utf-8"))
            ver_caps = [r["capability"] for r in ver_doc["permissions"]["rules"]]
            self.assertIn("fs_read", ver_caps)
            self.assertNotIn("fs_write", ver_caps)


if __name__ == "__main__":
    unittest.main()
