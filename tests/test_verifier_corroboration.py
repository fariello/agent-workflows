"""Tests for verifier test evidence corroboration.

Validates session log command extraction, tolerant command matching, and three-state
fail-open corroboration verdicts across both OpenCode and Antigravity log formats.
Uses committed fixtures only; does not read live run directories.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest

import agent_workflows.verifier_corroboration as vc
from agent_workflows import render_stream, run_viewer, runner_shared
from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
from agent_workflows.runner_shared import (
    extract_verifier_test_commands,
    has_verifier_test_evidence,
)
from agent_workflows.term import Term
from tests.record_builder import RecordBuilder

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "verifier_corroboration"


class TestSessionLogExtraction:
    """E-01 & E-02: Host-agnostic log extraction, counts, and hostile input handling."""

    def test_oc_and_agy_equivalent_extractions(self) -> None:
        """Verify equivalent session logs from both hosts produce identical command extractions."""
        oc_path = FIXTURES_DIR / "oc_session_corroborated.jsonl"
        agy_path = FIXTURES_DIR / "agy_session_corroborated.jsonl"

        oc_res = vc.extract_session_commands(oc_path)
        agy_res = vc.extract_session_commands(agy_path)

        assert oc_res.format == "oc"
        assert agy_res.format == "agy"
        assert len(oc_res.commands) == 1
        assert len(agy_res.commands) == 1

        assert oc_res.commands[0].command == "python3 -m pytest tests/"
        assert oc_res.commands[0].tool == "bash"
        assert oc_res.commands[0].host == "oc"
        assert oc_res.commands[0].error is False

        assert agy_res.commands[0].command == "python3 -m pytest tests/"
        assert agy_res.commands[0].tool == "run_command"
        assert agy_res.commands[0].host == "agy"
        assert agy_res.commands[0].error is False

    def test_three_categories_counted_separately_oc(self) -> None:
        """Verify OpenCode log distinguishes observed command, delegation, and missing command text."""
        p = FIXTURES_DIR / "oc_session_three_categories.jsonl"
        res = vc.extract_session_commands(p)

        assert len(res.commands) == 1
        assert res.commands[0].command == "python3 -m pytest tests/"
        assert res.delegation_count == 1
        assert res.missing_command_count == 1
        assert res.reason_code == ""

    def test_three_categories_counted_separately_agy(self) -> None:
        """Verify Antigravity twin distinguishes observed command, delegation, and missing command text."""
        p = FIXTURES_DIR / "agy_session_three_categories.jsonl"
        res = vc.extract_session_commands(p)

        assert len(res.commands) == 1
        assert res.commands[0].command == "python3 -m pytest tests/"
        assert res.delegation_count == 1
        assert res.missing_command_count == 1
        assert res.reason_code == ""

    @pytest.mark.parametrize(
        ("case_name", "writer", "expected_reason"),
        [
            ("nonexistent_path", lambda p: None, vc.INDETERMINATE_LOG_UNREADABLE),
            ("directory", lambda p: p.mkdir(), vc.INDETERMINATE_LOG_UNREADABLE),
            (
                "zero_byte_file",
                lambda p: p.write_bytes(b""),
                vc.INDETERMINATE_LOG_EMPTY,
            ),
            (
                "binary_file",
                lambda p: p.write_bytes(b"\x00\xff\xfe\x00\x01\x02"),
                vc.INDETERMINATE_LOG_UNREADABLE,
            ),
            (
                "not_json_lines",
                lambda p: p.write_text(
                    "hello not json\nworld not json\n", encoding="utf-8"
                ),
                vc.INDETERMINATE_LOG_EMPTY,
            ),
            (
                "jsonl_top_level_lists",
                lambda p: p.write_text('[1, 2, 3]\n["a", "b"]\n', encoding="utf-8"),
                vc.INDETERMINATE_LOG_EMPTY,
            ),
            (
                "jsonl_top_level_scalars",
                lambda p: p.write_text('"string"\n12345\ntrue\n', encoding="utf-8"),
                vc.INDETERMINATE_LOG_EMPTY,
            ),
            (
                "mid_line_truncation",
                lambda p: p.write_text(
                    '{"type": "tool_use", "part": {"tool": "bash"',
                    encoding="utf-8",
                ),
                vc.INDETERMINATE_LOG_EMPTY,
            ),
        ],
    )
    def test_hostile_inputs_never_raise(
        self,
        case_name: str,
        writer: Any,
        expected_reason: str,
    ) -> None:
        """Verify hostile inputs return empty results with expected reason code and never raise."""
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / f"hostile_{case_name}.log"
            if writer:
                writer(target)
            res = vc.extract_session_commands(target)
            assert res.commands == []
            assert res.reason_code == expected_reason


class TestTolerantCommandMatcher:
    """E-03: Tolerant matching across exact, truncation, prose, chaining, and indirection."""

    def test_exact_match(self) -> None:
        claim = "python3 -m pytest tests/"
        obs = vc.ObservedCommand(
            command="python3 -m pytest tests/", tool="bash", host="oc"
        )
        assert vc.match_single_claim(claim, obs) is True

    def test_real_truncation_with_ellipsis(self) -> None:
        """Verify real >120 character truncation from extract_verifier_test_commands matches."""
        full_command = (
            "python3 -m pytest tests/test_verifier_corroboration.py "
            "-k test_a_very_long_test_name_exceeding_one_hundred_and_twenty_characters_long_for_real_truncation "
            "--verbose"
        )
        assert len(full_command) > 120
        claims = extract_verifier_test_commands({"tests_run": [full_command]})
        assert len(claims) == 1
        truncated_claim = claims[0]
        assert truncated_claim.endswith("...")

        obs = vc.ObservedCommand(command=full_command, tool="bash", host="oc")
        assert vc.match_single_claim(truncated_claim, obs) is True

    def test_prose_wrapped_command(self) -> None:
        claim = (
            "python -m unittest tests.test_release_gate_close -v -> "
            "Ran 25 tests in 0.102s OK (exit 0): all checks passed"
        )
        obs = vc.ObservedCommand(
            command="python -m unittest tests.test_release_gate_close -v",
            tool="bash",
            host="oc",
        )
        assert vc.match_single_claim(claim, obs) is True

    def test_chained_command_segment(self) -> None:
        claim = "python3 -m pytest tests/"
        obs = vc.ObservedCommand(
            command="cd repo && python3 -m pytest tests/ ; echo done",
            tool="bash",
            host="oc",
        )
        assert vc.match_single_claim(claim, obs) is True

    def test_indirected_command_make_test(self) -> None:
        """Verify make test in KNOWN_TEST_INDIRECTIONS matches a pytest claim."""
        claim = "python3 -m pytest tests/"
        obs = vc.ObservedCommand(command="make test", tool="bash", host="oc")
        assert vc.match_single_claim(claim, obs) is True

    def test_unrelated_command_does_not_match(self) -> None:
        claim = "python3 -m pytest tests/"
        obs = vc.ObservedCommand(command="git status", tool="bash", host="oc")
        assert vc.match_single_claim(claim, obs) is False

    def test_delegated_turn_has_no_match(self) -> None:
        claims = ["python3 -m pytest tests/"]
        res = vc.match_claims_to_observed(claims, [])
        assert res.matched_claims == []
        assert res.unmatched_claims == claims


class TestTurnLevelVerdicts:
    """E-04: Closed set of three states with six distinct indeterminate reason codes."""

    def test_corroborated_turn(self) -> None:
        claims = ["python3 -m pytest tests/"]
        p = FIXTURES_DIR / "oc_session_corroborated.jsonl"
        v = vc.corroborate_verifier_turn(p, claims)
        assert v.verdict == vc.CORROBORATED
        assert v.reason_code == vc.CORROBORATED
        assert v.matched_count == 1

    def test_uncorroborated_turn(self) -> None:
        claims = ["python3 -m pytest tests/"]
        p = FIXTURES_DIR / "oc_session_uncorroborated.jsonl"
        v = vc.corroborate_verifier_turn(p, claims)
        assert v.verdict == vc.UNCORROBORATED
        assert v.reason_code == vc.UNCORROBORATED
        assert v.matched_count == 0
        assert v.observed_count == 1

    def test_indeterminate_log_unreadable(self) -> None:
        claims = ["python3 -m pytest tests/"]
        v = vc.corroborate_verifier_turn("nonexistent_session.jsonl", claims)
        assert v.verdict == vc.INDETERMINATE
        assert v.reason_code == vc.INDETERMINATE_LOG_UNREADABLE

    def test_indeterminate_log_empty(self) -> None:
        claims = ["python3 -m pytest tests/"]
        p = FIXTURES_DIR / "session_empty.jsonl"
        v = vc.corroborate_verifier_turn(p, claims)
        assert v.verdict == vc.INDETERMINATE
        assert v.reason_code == vc.INDETERMINATE_LOG_EMPTY

    def test_indeterminate_claims_empty(self) -> None:
        p = FIXTURES_DIR / "oc_session_corroborated.jsonl"
        v = vc.corroborate_verifier_turn(p, [])
        assert v.verdict == vc.INDETERMINATE
        assert v.reason_code == vc.INDETERMINATE_CLAIMS_EMPTY

    def test_indeterminate_delegation_present(self) -> None:
        claims = ["python3 -m pytest tests/"]
        p = FIXTURES_DIR / "oc_session_delegated.jsonl"
        v = vc.corroborate_verifier_turn(p, claims)
        assert v.verdict == vc.INDETERMINATE
        assert v.reason_code == vc.INDETERMINATE_DELEGATION

    def test_indeterminate_missing_command_text(self) -> None:
        claims = ["python3 -m pytest tests/"]
        p = FIXTURES_DIR / "oc_session_missing_command_text.jsonl"
        v = vc.corroborate_verifier_turn(p, claims)
        assert v.verdict == vc.INDETERMINATE
        assert v.reason_code == vc.INDETERMINATE_MISSING_COMMAND_TEXT

    def test_indeterminate_unresolved_indirection(self) -> None:
        """Verify make check fails open to indeterminate with indirection-unresolved."""
        claims = ["python3 -m pytest tests/"]
        p = FIXTURES_DIR / "oc_session_indirection_unresolved.jsonl"
        v = vc.corroborate_verifier_turn(p, claims)
        assert v.verdict == vc.INDETERMINATE
        assert v.reason_code == vc.INDETERMINATE_INDIRECTION_UNRESOLVED

    def test_falsifiability_uncorroborated_to_indeterminate_on_unreadable_log(
        self,
    ) -> None:
        """Verify mutating an uncorroborated log to unreadable resolves to indeterminate."""
        claims = ["python3 -m pytest tests/"]
        src = FIXTURES_DIR / "oc_session_uncorroborated.jsonl"

        with tempfile.TemporaryDirectory() as td:
            mutated_file = Path(td) / "mutated_session.jsonl"
            mutated_file.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

            # Prior to mutation: uncorroborated
            v_before = vc.corroborate_verifier_turn(mutated_file, claims)
            assert v_before.verdict == vc.UNCORROBORATED

            # Mutate to binary unreadable content
            mutated_file.write_bytes(b"\x00\xff\xfe\x00binary_corrupt")
            v_after = vc.corroborate_verifier_turn(mutated_file, claims)
            assert v_after.verdict == vc.INDETERMINATE
            assert v_after.reason_code == vc.INDETERMINATE_LOG_UNREADABLE


class TestHonestyPinAndFabricationGap:
    """E-05 (F-2): Durable pin for the fabrication gap."""

    def test_plausible_unrun_command_accepted_by_gate_reported_uncorroborated(
        self,
    ) -> None:
        """Pin the residual weakness: a plausible-but-unrun command passes has_verifier_test_evidence

        but is reported uncorroborated when the session log contains only unmatching tool calls.
        """
        # A plausible command claim that has never been run
        claimed_command = "python3 -m pytest tests/test_release_gate.py"
        verifier_data = {
            "verdict": "VERIFIED",
            "tests_run": [claimed_command],
        }

        # 1. Shipped evidence predicate accepts it (proves activity, not non-fabrication)
        assert has_verifier_test_evidence(verifier_data) is True

        # 2. Session log shows only git status was executed
        log_path = FIXTURES_DIR / "oc_session_uncorroborated.jsonl"
        extracted = vc.extract_session_commands(log_path)
        assert len(extracted.commands) == 1
        assert extracted.commands[0].command == "git status"

        # 3. Corroboration module reports uncorroborated
        verdict = vc.corroborate_verifier_turn(log_path, verifier_data["tests_run"])
        assert verdict.verdict == vc.UNCORROBORATED
        assert verdict.reason_code == vc.UNCORROBORATED
        assert verdict.matched_count == 0
        assert verdict.observed_count == 1


# --- E-05 Interaction and Outcome Equality Tests (Plan 68cim-yop26) ------------------------


def _setup_test_repo(root: Path) -> tuple[Path, Path]:
    """Create a minimal temporary git repo with an approved plan file."""
    subprocess.run(
        ["git", "init", "-b", "main"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    (root / "file.txt").write_text("initial content", encoding="utf-8")
    subprocess.run(
        ["git", "add", "file.txt"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "init"],
        cwd=root,
        check=True,
        capture_output=True,
    )

    plan_dir = root / ".aw/records/plans/executed"
    plan_dir.mkdir(parents=True, exist_ok=True)
    plan_file = plan_dir / "20261001-test-01-tst001-test.ipd.md"
    plan_file.write_text(
        RecordBuilder().plan(
            title="Test",
            id6="tst001",
            set="test",
            status="executed",
            scope_paths="file.txt",
            text_only=True,
        ),
        encoding="utf-8",
    )
    subprocess.run(
        ["git", "add", "."],
        cwd=root,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "add plan"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    return root, plan_file


def _drive_execute_turn(
    repo_root: Path,
    plan_file: Path,
    *,
    spawn_executor: Any = None,
    spawn_verifier: Any = None,
    validate: bool = True,
    self_finalize: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Drive the real runner_shared.execute_item_core execution path."""
    run_dir = repo_root / ".aw/runs/run-test"
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "prompts").mkdir(parents=True, exist_ok=True)
    (run_dir / "logs").mkdir(parents=True, exist_ok=True)
    (run_dir / "outcomes").mkdir(parents=True, exist_ok=True)

    item: dict[str, Any] = {
        "id6": "tst001",
        "setid": "test",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file.relative_to(repo_root)),
    }
    state: dict[str, Any] = {
        "repo": str(repo_root),
        "run_id": "run-test",
        "queue": [item],
        "options": {
            "isolate_worktrees": False,
            "self_finalize": self_finalize,
            "validate": validate,
        },
    }

    if spawn_executor is None:

        def default_executor(
            prompt_path: Path,
            work_dir: Any,
            tracker: Any,
            p_path: Path,
            attempt_no: int,
            session_id: Any,
            use_continue: bool,
        ) -> tuple[int, str, Path, list[str]]:
            log_path = run_dir / "logs/test.log"
            log_path.write_text("test log", encoding="utf-8")
            outcome = run_dir / "outcomes/01-tst001.json"
            outcome.write_text(
                json.dumps(
                    {
                        "disposition": "executed",
                        "defect_report": {"state": "none-found", "findings": []},
                        "pushed": False,
                    }
                ),
                encoding="utf-8",
            )
            return 0, "session-123", log_path, ["mock_agent"]

        spawn_executor = default_executor

    runner_shared.execute_item_core(
        run_dir,
        state,
        item,
        recovery=False,
        host_labels=runner_shared.OC_HOST_LABELS,
        spawn_executor=spawn_executor,
        spawn_verifier=spawn_verifier,
        raw_launcher=lambda *a, **k: None,
        run_suite_check=lambda p, s: None,
        process_backlog_close=lambda *a, **k: None,
        driver_module=oc_runipd,
    )
    return state, item


class TestCorroborationInteractionAndOutcomeEquality:
    """E-05 / V-05: Interaction and outcome-equality guarantees for verifier corroboration.

    Tests drive the real runner_shared.execute_item_core pipeline rather than simulating it,
    validating that corroboration verdicts are recorded accurately without altering downstream
    verification disposition, item status, recorded refusals, or earned integration.
    """

    @pytest.mark.parametrize(
        "verdict_kind",
        ["corroborated", "uncorroborated", "indeterminate"],
    )
    def test_no_refusal_downgrade_or_disposition_change_across_corroboration_verdicts(
        self, verdict_kind: str
    ) -> None:
        """Outcome equality: verify_disp, disposition, refusal absence, and earned integration

        are byte-identical whether corroboration is corroborated, uncorroborated, or indeterminate.
        This pins the plan's central safety contract: corroboration is an observational record and
        never introduces a refusal or outcome downgrade.
        """
        with tempfile.TemporaryDirectory() as td:
            repo_root, plan_file = _setup_test_repo(Path(td))
            run_dir = repo_root / ".aw/runs/run-test"

            def verifier_spawner(
                prompt_path: Path,
                plan_path: Path,
                work_dir: Any,
                tracker: Any,
                attempt_no: int,
            ) -> tuple[int, str, Path, list[str]]:
                outcomes_dir = run_dir / "outcomes"
                logs_dir = run_dir / "logs"
                outcomes_dir.mkdir(parents=True, exist_ok=True)
                logs_dir.mkdir(parents=True, exist_ok=True)

                v_outcome = outcomes_dir / "01-tst001-verification.json"
                v_outcome.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "id6": "tst001",
                            "verdict": "VERIFIED",
                            "tests_run": ["python3 -m pytest tests/"],
                        }
                    ),
                    encoding="utf-8",
                )

                log_file = logs_dir / "01-tst001-attempt-1-verify.jsonl"
                if verdict_kind == "corroborated":
                    event = {
                        "event": "step_update",
                        "step_update": {
                            "state": "DONE",
                            "step_type": "tool",
                            "tool_name": "run_command",
                            "tool_info": {
                                "parameters": {
                                    "CommandLine": "python3 -m pytest tests/"
                                }
                            },
                        },
                    }
                    log_file.write_text(json.dumps(event) + "\n", encoding="utf-8")
                elif verdict_kind == "uncorroborated":
                    event = {
                        "event": "step_update",
                        "step_update": {
                            "state": "DONE",
                            "step_type": "tool",
                            "tool_name": "run_command",
                            "tool_info": {"parameters": {"CommandLine": "git status"}},
                        },
                    }
                    log_file.write_text(json.dumps(event) + "\n", encoding="utf-8")
                elif verdict_kind == "indeterminate":
                    log_file.write_bytes(b"\x00\xff\xfe\x00corrupt")

                return 0, "sess-v-1", log_file, ["mock_verifier"]

            state, item = _drive_execute_turn(
                repo_root,
                plan_file,
                spawn_verifier=verifier_spawner,
                validate=True,
            )

            attempts = item.get("attempts", [])
            assert len(attempts) == 1
            attempt = attempts[0]

            # 1. Corroboration fields recorded on attempt and item
            assert attempt["corroboration_verdict"] == verdict_kind
            assert item["corroboration_verdict"] == verdict_kind
            assert "corroboration_reason" in attempt
            assert "corroboration_counts" in attempt
            assert "corroboration_reason" in item
            assert "corroboration_counts" in item

            # 2. Downstream facts strictly equal and unrefused across all three verdict values
            # Fact A: verify_disp is "verified"
            assert attempt["verification_status"] == "verified"
            assert item["verification_status"] == "verified"

            # Fact B: disposition is "executed"
            assert attempt["disposition"] == "executed"
            assert item["status"] == "executed"

            # Fact C: no refusal recorded
            assert render_stream.refusal_of_item(item) is None

            # Fact D: integration_is_earned is True
            earned = runner_shared.integration_is_earned(
                validate=True,
                verify_disp=item["verification_status"],
                suite_result=0,
            )
            assert earned.earned is True

    @pytest.mark.parametrize(
        "verdict_kind",
        ["corroborated", "uncorroborated", "indeterminate"],
    )
    def test_pipeline_integration_decision_identical_across_corroboration_verdicts(
        self, verdict_kind: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """E-03 / V-03: Under self-finalize ON, the integration signal recorded by the pipeline

        itself is strictly identical across corroborated, uncorroborated, and indeterminate.
        Pins the D160 decision that an uncorroborated verifier turn never refuses integration.
        """
        monkeypatch.setattr(oc_runipd, "driver_begin", lambda *a, **k: (0, "ok"))

        with tempfile.TemporaryDirectory() as td:
            repo_root, plan_file = _setup_test_repo(Path(td))
            run_dir = repo_root / ".aw/runs/run-test"

            def verifier_spawner(
                prompt_path: Path,
                plan_path: Path,
                work_dir: Any,
                tracker: Any,
                attempt_no: int,
            ) -> tuple[int, str, Path, list[str]]:
                outcomes_dir = run_dir / "outcomes"
                logs_dir = run_dir / "logs"
                outcomes_dir.mkdir(parents=True, exist_ok=True)
                logs_dir.mkdir(parents=True, exist_ok=True)

                v_outcome = outcomes_dir / "01-tst001-verification.json"
                v_outcome.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "id6": "tst001",
                            "verdict": "VERIFIED",
                            "tests_run": ["python3 -m pytest tests/"],
                        }
                    ),
                    encoding="utf-8",
                )

                log_file = logs_dir / "01-tst001-attempt-1-verify.jsonl"
                if verdict_kind == "corroborated":
                    event = {
                        "event": "step_update",
                        "step_update": {
                            "state": "DONE",
                            "step_type": "tool",
                            "tool_name": "run_command",
                            "tool_info": {
                                "parameters": {
                                    "CommandLine": "python3 -m pytest tests/"
                                }
                            },
                        },
                    }
                    log_file.write_text(json.dumps(event) + "\n", encoding="utf-8")
                elif verdict_kind == "uncorroborated":
                    event = {
                        "event": "step_update",
                        "step_update": {
                            "state": "DONE",
                            "step_type": "tool",
                            "tool_name": "run_command",
                            "tool_info": {"parameters": {"CommandLine": "git status"}},
                        },
                    }
                    log_file.write_text(json.dumps(event) + "\n", encoding="utf-8")
                elif verdict_kind == "indeterminate":
                    log_file.write_bytes(b"\x00\xff\xfe\x00corrupt")

                return 0, "sess-v-1", log_file, ["mock_verifier"]

            state, item = _drive_execute_turn(
                repo_root,
                plan_file,
                spawn_verifier=verifier_spawner,
                validate=True,
                self_finalize=True,
            )

            attempts = item.get("attempts", [])
            assert len(attempts) == 1
            attempt = attempts[0]

            # 1. Assert the recorded corroboration_verdict is the intended one
            # (guarantees the fixture is not miscalibrated or vacuous)
            contract_msg = f"corroboration_verdict must be {verdict_kind!r} per fixture calibration"
            assert attempt.get("corroboration_verdict") == verdict_kind, contract_msg
            assert item.get("corroboration_verdict") == verdict_kind, contract_msg

            # 2. Integration signal must be recorded by the pipeline (self_finalize was engaged)
            # and must be non-None in every arm
            assert (
                attempt.get("integration_signal") is not None
            ), "integration_signal must be recorded by pipeline when self_finalize=True"
            assert (
                item.get("integration_signal") is not None
            ), "integration_signal must be recorded on item when self_finalize=True"

            # 3. Assert pipeline-recorded integration_signal, status, and verification_status
            # are identical across all three verdicts (specifically 'verifier', 'executed', 'verified')
            failure_msg = (
                f"Pipeline recorded integration signal {item.get('integration_signal')!r} for "
                f"verdict {verdict_kind!r}, violating DECISIONS.md D160 (an uncorroborated "
                f"verifier turn must never refuse integration or downgrade disposition)"
            )
            assert item["integration_signal"] == "verifier", failure_msg
            assert attempt["integration_signal"] == "verifier", failure_msg
            assert item["status"] == "executed", failure_msg
            assert attempt["disposition"] == "executed", failure_msg
            assert item["verification_status"] == "verified", failure_msg
            assert attempt["verification_status"] == "verified", failure_msg

    def test_corroboration_raising_computation_cannot_break_turn(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """E-01 / V-01: An unexpected exception in corroboration computation is caught and guarded.

        The turn must complete with verified outcome and record indeterminate with reason 'computation-failed'.
        """

        def broken_corroborate(*args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("simulated unexpected crash in corroboration")

        monkeypatch.setattr(
            vc,
            "corroborate_verifier_turn",
            broken_corroborate,
        )

        with tempfile.TemporaryDirectory() as td:
            repo_root, plan_file = _setup_test_repo(Path(td))
            run_dir = repo_root / ".aw/runs/run-test"

            def verifier_spawner(
                prompt_path: Path,
                plan_path: Path,
                work_dir: Any,
                tracker: Any,
                attempt_no: int,
            ) -> tuple[int, str, Path, list[str]]:
                outcomes_dir = run_dir / "outcomes"
                logs_dir = run_dir / "logs"
                outcomes_dir.mkdir(parents=True, exist_ok=True)
                logs_dir.mkdir(parents=True, exist_ok=True)

                v_outcome = outcomes_dir / "01-tst001-verification.json"
                v_outcome.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "id6": "tst001",
                            "verdict": "VERIFIED",
                            "tests_run": ["python3 -m pytest tests/"],
                        }
                    ),
                    encoding="utf-8",
                )
                log_file = logs_dir / "01-tst001-attempt-1-verify.jsonl"
                log_file.write_text("{}", encoding="utf-8")
                return 0, "sess-v-1", log_file, ["mock_verifier"]

            state, item = _drive_execute_turn(
                repo_root,
                plan_file,
                spawn_verifier=verifier_spawner,
                validate=True,
            )

            attempt = item["attempts"][0]
            assert attempt["corroboration_verdict"] == "indeterminate"
            assert attempt["corroboration_reason"] == "computation-failed"
            assert item["corroboration_verdict"] == "indeterminate"
            assert item["corroboration_reason"] == "computation-failed"
            assert item["verification_status"] == "verified"
            assert attempt["disposition"] == "executed"
            assert render_stream.refusal_of_item(item) is None

    def test_unreadable_outcome_sets_initialization_reason_not_computation_guard(
        self,
    ) -> None:
        """F-4b / V-01: An unreadable verification outcome reaches indeterminate via pre-guard initialization.

        Asserts that corrupt outcome JSON records reason 'outcome-unreadable' and NOT 'computation-failed',
        proving the call was not placed where v_data was unbound.
        """
        with tempfile.TemporaryDirectory() as td:
            repo_root, plan_file = _setup_test_repo(Path(td))
            run_dir = repo_root / ".aw/runs/run-test"

            def verifier_spawner(
                prompt_path: Path,
                plan_path: Path,
                work_dir: Any,
                tracker: Any,
                attempt_no: int,
            ) -> tuple[int, str, Path, list[str]]:
                outcomes_dir = run_dir / "outcomes"
                logs_dir = run_dir / "logs"
                outcomes_dir.mkdir(parents=True, exist_ok=True)
                logs_dir.mkdir(parents=True, exist_ok=True)

                v_outcome = outcomes_dir / "01-tst001-verification.json"
                v_outcome.write_text("{corrupt json", encoding="utf-8")
                log_file = logs_dir / "01-tst001-attempt-1-verify.jsonl"
                log_file.write_text("{}", encoding="utf-8")
                return 0, "sess-v-1", log_file, ["mock_verifier"]

            state, item = _drive_execute_turn(
                repo_root,
                plan_file,
                spawn_verifier=verifier_spawner,
                validate=True,
            )

            attempt = item["attempts"][0]
            assert attempt["corroboration_verdict"] == "indeterminate"
            assert attempt["corroboration_reason"] == "outcome-unreadable"
            assert attempt["corroboration_reason"] != "computation-failed"
            assert item["corroboration_verdict"] == "indeterminate"
            assert item["corroboration_reason"] == "outcome-unreadable"

    def test_no_outcome_file_records_no_corroboration_keys(self) -> None:
        """E-02 / V-02: A run where the verifier produced no outcome file carries no corroboration key."""
        with tempfile.TemporaryDirectory() as td:
            repo_root, plan_file = _setup_test_repo(Path(td))
            run_dir = repo_root / ".aw/runs/run-test"

            def verifier_spawner(
                prompt_path: Path,
                plan_path: Path,
                work_dir: Any,
                tracker: Any,
                attempt_no: int,
            ) -> tuple[int, str, Path, list[str]]:
                log_file = run_dir / "logs/01-tst001-attempt-1-verify.jsonl"
                log_file.parent.mkdir(parents=True, exist_ok=True)
                log_file.write_text("{}", encoding="utf-8")
                return 0, "sess-v-1", log_file, ["mock_verifier"]

            state, item = _drive_execute_turn(
                repo_root,
                plan_file,
                spawn_verifier=verifier_spawner,
                validate=True,
            )

            attempt = item["attempts"][0]
            assert "corroboration_verdict" not in attempt
            assert "corroboration_reason" not in attempt
            assert "corroboration_counts" not in attempt
            assert "corroboration_verdict" not in item
            assert "corroboration_reason" not in item
            assert "corroboration_counts" not in item

    def test_cross_driver_symmetry(self) -> None:
        """E-05: Assert oc_runipd and agy_runipd re-export format_verifier_evidence_section identically."""
        assert (
            oc_runipd.format_verifier_evidence_section
            is runner_shared.format_verifier_evidence_section
        )
        assert (
            agy_runipd.format_verifier_evidence_section
            is runner_shared.format_verifier_evidence_section
        )

    def test_format_verifier_evidence_section_preserves_byte_identical_when_empty_and_renders_verdict(
        self,
    ) -> None:
        """E-03 / V-03: Empty verification evidence returns [] identically; populated evidence renders verdict."""
        with tempfile.TemporaryDirectory() as td:
            run_dir = Path(td)
            outcomes_dir = run_dir / "outcomes"
            outcomes_dir.mkdir(parents=True, exist_ok=True)

            # 1. Empty case: no verification evidence -> returns []
            state_empty = {
                "queue": [
                    {
                        "position": 1,
                        "id6": "abc123",
                        "verification_status": "unverified",
                    }
                ]
            }
            assert (
                runner_shared.format_verifier_evidence_section(state_empty, run_dir)
                == []
            )

            # 2. Populated case with corroboration verdict
            v_outcome = outcomes_dir / "01-abc123-verification.json"
            v_outcome.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "id6": "abc123",
                        "verdict": "VERIFIED",
                        "tests_run": ["python3 -m pytest tests/"],
                    }
                ),
                encoding="utf-8",
            )
            state_pop = {
                "queue": [
                    {
                        "position": 1,
                        "id6": "abc123",
                        "verification_status": "verified",
                        "tests_run": ["python3 -m pytest tests/"],
                        "corroboration_verdict": "corroborated",
                        "corroboration_reason": "corroborated",
                    }
                ]
            }
            lines = runner_shared.format_verifier_evidence_section(state_pop, run_dir)
            report_text = "\n".join(lines)
            assert "## Verification evidence" in report_text
            assert "- `abc123` (position 1):" in report_text
            assert "  - Tests run:" in report_text
            assert "    - `python3 -m pytest tests/`" in report_text
            assert (
                "  - Corroboration: corroborated (reason: corroborated)" in report_text
            )
            assert "  - Corrections made:" in report_text

            # Check adjacency: Corroboration line immediately follows Tests run section
            idx_tests = lines.index("  - Tests run:")
            idx_cmd = lines.index("    - `python3 -m pytest tests/`")
            idx_corr = lines.index(
                "  - Corroboration: corroborated (reason: corroborated)"
            )
            assert idx_tests < idx_cmd < idx_corr < lines.index("  - Corrections made:")

    def test_step_summary_surfaces_corroboration_verdict_and_backward_compatible(
        self,
    ) -> None:
        """E-04 / V-04: StepSummary surfaces corroboration verdict in human details, --json, and --agent."""
        with tempfile.TemporaryDirectory() as td:
            run_dir = Path(td)
            outcomes_dir = run_dir / "outcomes"
            outcomes_dir.mkdir(parents=True, exist_ok=True)

            # Case A: Carry corroboration field
            state_file = run_dir / "state.json"
            state_file.write_text(
                json.dumps(
                    {
                        "run_id": "run-test-carry",
                        "queue": [
                            {
                                "position": 1,
                                "id6": "abc123",
                                "setid": "testset",
                                "status": "executed",
                                "verification_status": "verified",
                                "tests_run": ["python3 -m pytest tests/"],
                                "corroboration_verdict": "corroborated",
                                "corroboration_reason": "corroborated",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            v_outcome = outcomes_dir / "01-abc123-verification.json"
            v_outcome.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "id6": "abc123",
                        "verdict": "VERIFIED",
                        "tests_run": ["python3 -m pytest tests/"],
                        "corroboration_verdict": "corroborated",
                        "corroboration_reason": "corroborated",
                    }
                ),
                encoding="utf-8",
            )

            summary = run_viewer.load_run_summary(run_dir)
            assert summary is not None
            assert len(summary.steps) == 1
            step = summary.steps[0]
            assert step.corroboration_verdict == "corroborated"
            assert step.corroboration_reason == "corroborated"

            # Check asdict serialization (powers --json and --agent)
            payload = asdict(step)
            assert "corroboration_verdict" in payload
            assert payload["corroboration_verdict"] == "corroborated"
            assert "corroboration_reason" in payload
            assert payload["corroboration_reason"] == "corroborated"

            # Check human details rendering
            term = Term(color=False)
            details = run_viewer.render_step_details([step], term)
            details_str = "\n".join(details)
            assert "corroboration: corroborated (reason: corroborated)" in details_str
            assert "test: python3 -m pytest tests/" in details_str

            # Case B: Backward compatibility: state carries NO corroboration field
            state_file_old = run_dir / "state.json"
            state_file_old.write_text(
                json.dumps(
                    {
                        "run_id": "run-test-old",
                        "queue": [
                            {
                                "position": 1,
                                "id6": "abc123",
                                "setid": "testset",
                                "status": "executed",
                                "verification_status": "verified",
                                "tests_run": ["python3 -m pytest tests/"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            v_outcome.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "id6": "abc123",
                        "verdict": "VERIFIED",
                        "tests_run": ["python3 -m pytest tests/"],
                    }
                ),
                encoding="utf-8",
            )

            summary_old = run_viewer.load_run_summary(run_dir)
            assert summary_old is not None
            step_old = summary_old.steps[0]
            assert step_old.corroboration_verdict is None
            assert step_old.corroboration_reason is None

            # asdict serializes without error
            payload_old = asdict(step_old)
            assert payload_old["corroboration_verdict"] is None

            # Details renders cleanly with NO corroboration line and NO error
            details_old = run_viewer.render_step_details([step_old], term)
            details_old_str = "\n".join(details_old)
            assert "corroboration" not in details_old_str
            assert "test: python3 -m pytest tests/" in details_old_str


class TestSharedToolCallExtraction:
    """E-07: Tests pinning shared tool call extraction properties and behavioral purity."""

    def test_behavioral_import_purity(self) -> None:
        """E-07: In a fresh interpreter, importing verifier_corroboration pulls only itself among first-party modules."""
        code = (
            "import sys\n"
            "import agent_workflows\n"
            "before = set(k for k in sys.modules if k.startswith('agent_workflows'))\n"
            "import agent_workflows.verifier_corroboration\n"
            "after = set(k for k in sys.modules if k.startswith('agent_workflows'))\n"
            "newly_added = after - before\n"
            "assert newly_added == {'agent_workflows.verifier_corroboration'}, f'{newly_added}'\n"
        )
        res = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True
        )
        assert (
            res.returncode == 0
        ), f"Import purity failed:\nstdout: {res.stdout}\nstderr: {res.stderr}"

    def test_session_event_host_discrimination(self) -> None:
        """E-01: Discriminate host format: agy takes precedence on ambiguous events."""
        assert vc.session_event_host({"event": "step_update"}) == "agy"
        assert vc.session_event_host({"type": "tool_use", "part": {}}) == "oc"
        assert (
            vc.session_event_host(
                {"event": "step_update", "type": "tool_use", "part": {}}
            )
            == "agy"
        )
        assert vc.session_event_host({}) == ""

    def test_tool_name_whitespace_resolution_e02(self) -> None:
        """E-02 (F-07): Tool name whitespace is stripped on both hosts."""
        oc_ev = {
            "type": "tool_use",
            "part": {
                "tool": " bash ",
                "state": {
                    "status": "completed",
                    "input": {"command": "python3 -m pytest tests/"},
                },
            },
        }
        agy_ev = {
            "event": "step_update",
            "step_update": {
                "state": "DONE",
                "step_type": "tool",
                "tool_name": " run_command ",
                "duration_seconds": 1.0,
                "tool_info": {
                    "parameters": {"CommandLine": "python3 -m pytest tests/"}
                },
            },
        }
        tc_oc = vc.tool_call_from_event(oc_ev)
        assert tc_oc is not None
        assert tc_oc.tool == "bash"
        assert tc_oc.command == "python3 -m pytest tests/"

        tc_agy = vc.tool_call_from_event(agy_ev)
        assert tc_agy is not None
        assert tc_agy.tool == "run_command"
        assert tc_agy.command == "python3 -m pytest tests/"

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "log.jsonl"
            p.write_text(json.dumps(oc_ev) + "\n", encoding="utf-8")
            res = vc.extract_session_commands(str(p))
            assert len(res.commands) == 1
            assert res.commands[0].tool == "bash"

    def test_whitespace_only_command_resolution_e03(self) -> None:
        """E-03 (F-08): Whitespace-only command is treated as absent with command_missing=True."""
        oc_ev = {
            "type": "tool_use",
            "part": {
                "tool": "bash",
                "state": {"status": "completed", "input": {"command": "   "}},
            },
        }
        agy_ev = {
            "event": "step_update",
            "step_update": {
                "state": "DONE",
                "step_type": "tool",
                "tool_name": "run_command",
                "duration_seconds": 1.0,
                "tool_info": {"parameters": {"CommandLine": "   "}},
            },
        }
        read_ev = {
            "type": "tool_use",
            "part": {
                "tool": "read",
                "state": {"status": "completed", "input": {"filePath": "foo.py"}},
            },
        }
        tc_oc = vc.tool_call_from_event(oc_ev)
        assert tc_oc is not None
        assert tc_oc.command is None
        assert tc_oc.command_missing is True

        tc_agy = vc.tool_call_from_event(agy_ev)
        assert tc_agy is not None
        assert tc_agy.command is None
        assert tc_agy.command_missing is True

        tc_read = vc.tool_call_from_event(read_ev)
        assert tc_read is not None
        assert tc_read.command is None
        assert tc_read.command_missing is False

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "log.jsonl"
            p.write_text(json.dumps(oc_ev) + "\n", encoding="utf-8")
            res = vc.extract_session_commands(str(p))
            assert len(res.commands) == 0
            assert res.missing_command_count == 1

    def test_subagent_vocabulary_resolution_e04(self) -> None:
        """E-04 (F-09): All four subagent tools set delegation=True and increment delegation_count."""
        for name in sorted(vc.SUBAGENT_TOOLS):
            oc_ev = {
                "type": "tool_use",
                "part": {
                    "tool": name,
                    "state": {"status": "completed", "input": {}},
                },
            }
            tc = vc.tool_call_from_event(oc_ev)
            assert tc is not None
            assert tc.delegation is True

            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "log.jsonl"
                p.write_text(json.dumps(oc_ev) + "\n", encoding="utf-8")
                res = vc.extract_session_commands(str(p))
                assert res.delegation_count == 1

    def test_agy_command_line_key_extraction(self) -> None:
        """E-07: Verify agy CommandLine extraction for run_command."""
        agy_ev = {
            "event": "step_update",
            "step_update": {
                "state": "DONE",
                "step_type": "tool",
                "tool_name": "run_command",
                "duration_seconds": 1.0,
                "tool_info": {"parameters": {"CommandLine": "python3 -m pytest"}},
            },
        }
        tc = vc.tool_call_from_event(agy_ev)
        assert tc is not None
        assert tc.command == "python3 -m pytest"

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "log.jsonl"
            p.write_text(json.dumps(agy_ev) + "\n", encoding="utf-8")
            res = vc.extract_session_commands(str(p))
            assert len(res.commands) == 1
            assert res.commands[0].command == "python3 -m pytest"

    def test_agy_path_extraction_from_file_tools(self) -> None:
        """Verify agy Path extraction for edit_file, write_file, and read_file."""
        for tool_name in ("edit_file", "write_file", "read_file"):
            ev = {
                "event": "step_update",
                "step_update": {
                    "state": "DONE",
                    "step_type": "tool",
                    "tool_name": tool_name,
                    "duration_seconds": 1.0,
                    "tool_info": {
                        "name": tool_name,
                        "parameters": {"Path": "/repo/agent_workflows/foo.py"},
                    },
                },
            }
            tc = vc.tool_call_from_event(ev)
            assert tc is not None
            assert tc.tool == tool_name
            assert tc.host == "agy"
            assert tc.path == "/repo/agent_workflows/foo.py"

    def test_agy_conflict_and_reverse_conflict_delegation_verdict(self) -> None:
        """E-10 (87hop-bur10): CONFLICT and REVERSE-CONFLICT logs yield indeterminate delegation-present."""
        conflict_ev = {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "step_type": "tool",
                "state": "DONE",
                "tool_name": "run_command",
                "tool_info": {
                    "name": "browser_subagent",
                    "parameters": {"CommandLine": "python3 -m pytest tests/x.py"},
                },
            },
        }
        reverse_conflict_ev = {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "step_type": "tool",
                "state": "DONE",
                "tool_name": "browser_subagent",
                "tool_info": {
                    "name": "run_command",
                    "parameters": {"CommandLine": "python3 -m pytest tests/x.py"},
                },
            },
        }

        for ev in (conflict_ev, reverse_conflict_ev):
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "log.jsonl"
                p.write_text(json.dumps(ev) + "\n", encoding="utf-8")
                res = vc.corroborate_verifier_turn(str(p), ["make test"])
                assert res.verdict == vc.INDETERMINATE
                assert res.reason_code == vc.INDETERMINATE_DELEGATION
                assert res.delegation_count == 1

    def test_agy_info_only_matching_claim_corroborated(self) -> None:
        """E-10 (87hop-bur10): INFO-ONLY log with matching claim yields corroborated."""
        info_only_ev = {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "step_type": "tool",
                "state": "DONE",
                "tool_info": {
                    "name": "run_command",
                    "parameters": {"CommandLine": "python3 -m pytest tests/x.py"},
                },
            },
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "log.jsonl"
            p.write_text(json.dumps(info_only_ev) + "\n", encoding="utf-8")
            res = vc.corroborate_verifier_turn(str(p), ["python3 -m pytest tests/x.py"])
            assert res.verdict == vc.CORROBORATED
            assert res.reason_code == vc.CORROBORATED

    def test_agy_failed_run_command_extracted_and_matches_error_verdict(self) -> None:
        """E-06 (64vuq-vid36): FAILED run_command log yields one observed command with error=True and matches ERROR verdict."""
        failed_ev = {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "step_type": "tool",
                "state": "FAILED",
                "tool_name": "run_command",
                "tool_info": {
                    "name": "run_command",
                    "parameters": {"CommandLine": "python3 -m pytest"},
                },
            },
        }
        error_ev = {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "step_type": "tool",
                "state": "ERROR",
                "tool_name": "run_command",
                "tool_info": {
                    "name": "run_command",
                    "parameters": {"CommandLine": "python3 -m pytest"},
                },
            },
        }
        with tempfile.TemporaryDirectory() as td:
            p_failed = Path(td) / "failed.jsonl"
            p_error = Path(td) / "error.jsonl"
            p_failed.write_text(json.dumps(failed_ev) + "\n", encoding="utf-8")
            p_error.write_text(json.dumps(error_ev) + "\n", encoding="utf-8")

            ext = vc.extract_session_commands(str(p_failed))
            assert len(ext.commands) == 1
            assert ext.commands[0].command == "python3 -m pytest"
            assert ext.commands[0].error is True
            assert ext.missing_command_count == 0

            corr_failed = vc.corroborate_verifier_turn(
                str(p_failed), ["python3 -m pytest"]
            )
            corr_error = vc.corroborate_verifier_turn(
                str(p_error), ["python3 -m pytest"]
            )
            assert corr_failed.verdict == corr_error.verdict
            assert corr_failed.reason_code == corr_error.reason_code
            assert corr_failed.observed_count == 1

    def test_agy_failed_then_done_pytest_corroborated_with_observed_count_two(
        self,
    ) -> None:
        """E-06 (64vuq-vid36): One FAILED then one DONE pytest call with matching claim yields corroborated with observed_count == 2."""
        failed_ev = {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "step_type": "tool",
                "state": "FAILED",
                "tool_name": "run_command",
                "tool_info": {
                    "name": "run_command",
                    "parameters": {
                        "CommandLine": "python3 -m pytest tests/test_fail.py"
                    },
                },
            },
        }
        done_ev = {
            "event": "step_update",
            "step_update": {
                "step_index": 2,
                "step_type": "tool",
                "state": "DONE",
                "tool_name": "run_command",
                "tool_info": {
                    "name": "run_command",
                    "parameters": {
                        "CommandLine": "python3 -m pytest tests/test_pass.py"
                    },
                },
            },
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "log.jsonl"
            p.write_text(
                json.dumps(failed_ev) + "\n" + json.dumps(done_ev) + "\n",
                encoding="utf-8",
            )
            res = vc.corroborate_verifier_turn(
                str(p), ["python3 -m pytest tests/test_pass.py"]
            )
            assert res.verdict == vc.CORROBORATED
            assert res.reason_code == vc.CORROBORATED
            assert res.observed_count == 2

    def test_extract_session_commands_agy_subagent_step_fixture(self) -> None:
        """E-04 (39sis-yad33): extract_session_commands on fixture yields delegation_count == 1 and one observed command."""
        p = FIXTURES_DIR / "agy_session_subagent_step.jsonl"
        res = vc.extract_session_commands(p)
        assert res.delegation_count == 1
        assert len(res.commands) == 1
        assert res.commands[0].command == "git status"

    def test_corroborate_verifier_turn_agy_subagent_step_fixture(self) -> None:
        """E-04 (39sis-yad33): corroborate_verifier_turn on fixture yields indeterminate delegation-present."""
        p = FIXTURES_DIR / "agy_session_subagent_step.jsonl"
        res = vc.corroborate_verifier_turn(str(p), ["python3 -m pytest"])
        assert res.verdict == vc.INDETERMINATE
        assert res.reason_code == vc.INDETERMINATE_DELEGATION

    def test_control_without_subagent_step_resolves_uncorroborated(self) -> None:
        """E-04 (39sis-yad33): Control log without subagent step resolves to uncorroborated, proving subagent step prevents false accusation."""
        p = FIXTURES_DIR / "agy_session_subagent_step.jsonl"
        lines = p.read_text(encoding="utf-8").splitlines()
        filtered = [
            line
            for line in lines
            if line.strip()
            and json.loads(line).get("step_update", {}).get("step_type") != "subagent"
        ]
        with tempfile.TemporaryDirectory() as td:
            ctrl_path = Path(td) / "control.jsonl"
            ctrl_path.write_text("\n".join(filtered) + "\n", encoding="utf-8")
            res = vc.corroborate_verifier_turn(str(ctrl_path), ["python3 -m pytest"])
            assert res.verdict == vc.UNCORROBORATED
            assert res.reason_code == vc.UNCORROBORATED

    @pytest.mark.parametrize(
        ("state", "expected_tc"),
        [
            ("DONE", {"delegation": True, "error": False}),
            ("ERROR", {"delegation": True, "error": True}),
            ("FAILED", {"delegation": True, "error": True}),
            ("ACTIVE", None),
            ("CANCELED", None),
        ],
    )
    def test_tool_call_from_event_subagent_step_literal_state_table(
        self, state: str, expected_tc: dict[str, bool] | None
    ) -> None:
        """E-04 (39sis-yad33): tool_call_from_event over literal state table for subagent step."""
        ev = {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "step_type": "subagent",
                "state": state,
                "duration_seconds": 2.0,
                "subagent_info": {"subagents": [{"name": "worker"}]},
            },
        }
        tc = vc.tool_call_from_event(ev)
        if expected_tc is None:
            assert tc is None
        else:
            assert tc is not None
            assert tc.tool == "subagent"
            assert tc.host == "agy"
            assert tc.delegation is expected_tc["delegation"]
            assert tc.error is expected_tc["error"]
            assert tc.command is None
            assert tc.path is None
            assert tc.command_missing is False

    def test_tool_call_from_event_agent_response_returns_none(self) -> None:
        """E-04 (39sis-yad33): tool_call_from_event returns None for step_type: 'agent_response'."""
        ev = {
            "event": "step_update",
            "step_update": {
                "step_index": 1,
                "step_type": "agent_response",
                "state": "DONE",
                "duration_seconds": 1.0,
                "usage": {"input_tokens": 10},
            },
        }
        assert vc.tool_call_from_event(ev) is None
