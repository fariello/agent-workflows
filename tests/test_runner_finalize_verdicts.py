"""Behavioral tests for attempt verifier verdict mapping and runner driver finalize plumbing.

Covers IPD ``78han-nah62`` (spec ``34yef-mak44`` R-02 / AC-02):
- ``runner_shared.finalize_verification_from_attempt`` mapping across all branches;
- CLI flag forwarding and missing-ack retry preservation in ``runner_shared.driver_finalize``;
- ordered ``TypeError`` backward-compatibility cascade in ``_call_driver_finalize`` and
  ``finalize_with_contention_retry``;
- forwarding through all four host wrappers (``oc``, ``agy``, ``codex``, ``kiro``),
  ``execute_item_core``'s fallback ``driver_finalize`` lambda, and both lane and non-lane call sites;
- end-to-end ``op: finalize`` payload verification and post-``integrate_lane_branch`` immutability.
"""

from __future__ import annotations

import json
import os
import subprocess
import types
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import artifact_meta as meta
from agent_workflows import runner_shared
from agent_workflows.runners import agy as agy_runner
from agent_workflows.runners import codex as codex_runner
from agent_workflows.runners import kiro as kiro_runner
from agent_workflows.runners import oc as oc_runner
from tests import support
from tests.record_builder import RecordBuilder
from tests.test_attempt_model_identity import _setup_test_repo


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
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def _commit_all(repo: Path, message: str) -> str:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", message], cwd=repo, check=True)
    return _git(repo, "rev-parse", "HEAD")


# ---------------------------------------------------------------------------
# E-01 / V-01: finalize_verification_from_attempt mapping
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("attempt", "verify_ran", "override", "expected"),
    [
        # (a) verify_ran is False -> not-checked / driver
        ({}, False, False, ("not-checked", "driver", "verified")),
        (
            {"verify_verdict_raw": "BLOCKED"},
            False,
            False,
            ("not-checked", "driver", "verified"),
        ),
        ({}, False, True, ("not-checked", "driver", "accepted-with-override")),
        # (b) verify_ran is True, unrecognized / absent / unreadable -> unrecognized / verifier
        ({}, True, False, ("unrecognized", "verifier", "refused")),
        (
            {"verify_verdict_raw": None},
            True,
            False,
            ("unrecognized", "verifier", "refused"),
        ),
        (
            {"verify_verdict_raw": ""},
            True,
            False,
            ("unrecognized", "verifier", "refused"),
        ),
        (
            {"verify_verdict_raw": "MAYBE"},
            True,
            False,
            ("unrecognized", "verifier", "refused"),
        ),
        (
            {"verify_verdict_raw": "VERIFIED: with caveats"},
            True,
            False,
            ("unrecognized", "verifier", "refused"),
        ),
        (
            {"verify_verdict_raw": "VERIFIED", "verify_verdict_recognized": False},
            True,
            False,
            ("unrecognized", "verifier", "refused"),
        ),
        (
            {"verify_verdict_raw": "UNKNOWN"},
            True,
            True,
            ("unrecognized", "verifier", "accepted-with-override"),
        ),
        # (c) recognized non-downgrade (VERIFIED, VERIFIED_SPLIT)
        (
            {"verify_verdict_raw": "VERIFIED"},
            True,
            False,
            ("agrees", "verifier", "verified"),
        ),
        (
            {"verify_verdict_raw": "  verified  "},
            True,
            False,
            ("agrees", "verifier", "verified"),
        ),
        (
            {"verify_verdict_raw": "VERIFIED_SPLIT"},
            True,
            False,
            ("agrees", "verifier", "verified"),
        ),
        (
            {"verify_verdict_raw": "VERIFIED"},
            True,
            True,
            ("agrees", "verifier", "verified"),
        ),
        # (c) driver-refused VERIFIED / VERIFIED_SPLIT (VERIFICATION_REFUSED_KEY truthy)
        (
            {
                "verify_verdict_raw": "VERIFIED",
                runner_shared.VERIFICATION_REFUSED_KEY: {
                    "code": "verifier-session-collision",
                    "reason": "reused session",
                },
            },
            True,
            False,
            ("agrees", "driver", "refused"),
        ),
        (
            {
                "verify_verdict_raw": "VERIFIED_SPLIT",
                runner_shared.VERIFICATION_REFUSED_KEY: {
                    "code": "verified-split-gate-failed",
                    "reason": "missing authorization",
                },
            },
            True,
            False,
            ("agrees", "driver", "refused"),
        ),
        (
            {
                "verify_verdict_raw": "VERIFIED",
                runner_shared.VERIFICATION_REFUSED_KEY: {
                    "code": "verifier-no-test-evidence",
                },
            },
            True,
            True,
            ("agrees", "driver", "accepted-with-override"),
        ),
        # (d) recognized downgrade (BLOCKED, CORRECTION_REQUIRED, NOT CONFORMING)
        (
            {"verify_verdict_raw": "BLOCKED"},
            True,
            False,
            ("disagrees", "verifier", "refused"),
        ),
        (
            {"verify_verdict_raw": "CORRECTION_REQUIRED"},
            True,
            False,
            ("disagrees", "verifier", "refused"),
        ),
        (
            {"verify_verdict_raw": "NOT CONFORMING"},
            True,
            False,
            ("disagrees", "verifier", "refused"),
        ),
        (
            {"verify_verdict_raw": "not  conforming"},
            True,
            False,
            ("disagrees", "verifier", "refused"),
        ),
        (
            {"verify_verdict_raw": "BLOCKED"},
            True,
            True,
            ("disagrees", "verifier", "accepted-with-override"),
        ),
        (
            {"verify_verdict_raw": "CORRECTION_REQUIRED"},
            True,
            True,
            ("disagrees", "verifier", "accepted-with-override"),
        ),
        (
            {"verify_verdict_raw": "NOT CONFORMING"},
            True,
            True,
            ("disagrees", "verifier", "accepted-with-override"),
        ),
    ],
)
def test_finalize_verification_from_attempt_mappings(
    attempt: dict[str, Any],
    verify_ran: bool,
    override: bool,
    expected: tuple[str, str, str],
) -> None:
    result = runner_shared.finalize_verification_from_attempt(
        attempt,
        verify_ran=verify_ran,
        override=override,
    )
    assert result == expected
    assert result[0] in meta.FINALIZE_VERIFIER_VERDICTS
    assert result[1] in meta.FINALIZE_DECIDED_BY
    assert result[2] in meta.FINALIZE_DECISIONS


# ---------------------------------------------------------------------------
# E-02 / V-02: driver_finalize CLI flags, _exec_finalize retry, and
# _call_driver_finalize ordered fallback cascade
# ---------------------------------------------------------------------------


def test_driver_finalize_appends_and_omits_verification_cli_flags(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    plan_path = repo / "plan.ipd.md"
    plan_path.write_text("---\nid: tst001\nstatus: approved\n---\n", encoding="utf-8")

    captured_cmds: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        captured_cmds.append(list(cmd))
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps({"summary": "ok", "diagnostics": [], "data": {}}),
            stderr="",
        )

    with (
        mock.patch.object(
            runner_shared,
            "compute_scope_reconciliation",
            return_value=({}, {}, ()),
        ),
        mock.patch.object(subprocess, "run", side_effect=fake_run),
    ):
        rc1, _ = runner_shared.driver_finalize(
            repo,
            plan_path,
            "tst001",
            "agent/model",
            "done",
            labels=runner_shared.OC_HOST_LABELS,
            env_builder=lambda: {},
            argv_builder=lambda args: ["aw", *args],
            verifier_verdict="agrees",
            decided_by="verifier",
            decision="verified",
        )
        rc2, _ = runner_shared.driver_finalize(
            repo,
            plan_path,
            "tst001",
            "agent/model",
            "done",
            labels=runner_shared.OC_HOST_LABELS,
            env_builder=lambda: {},
            argv_builder=lambda args: ["aw", *args],
        )
        rc3, _ = runner_shared.driver_finalize(
            repo,
            plan_path,
            "tst001",
            "agent/model",
            "done",
            labels=runner_shared.OC_HOST_LABELS,
            env_builder=lambda: {},
            argv_builder=lambda args: ["aw", *args],
            verifier_verdict="",
            decided_by=None,
            decision="",
        )

    assert rc1 == 0
    assert rc2 == 0
    assert rc3 == 0
    assert len(captured_cmds) == 3

    cmd_with_flags = captured_cmds[0]
    assert cmd_with_flags[cmd_with_flags.index("--verifier-verdict") + 1] == "agrees"
    assert cmd_with_flags[cmd_with_flags.index("--decided-by") + 1] == "verifier"
    assert cmd_with_flags[cmd_with_flags.index("--decision") + 1] == "verified"

    for cmd_without_flags in (captured_cmds[1], captured_cmds[2]):
        assert "--verifier-verdict" not in cmd_without_flags
        assert "--decided-by" not in cmd_without_flags
        assert "--decision" not in cmd_without_flags


def test_driver_finalize_preserves_verification_flags_across_missing_ack_retry(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    plan_path = repo / "plan.ipd.md"
    plan_path.write_text("---\nid: tst001\nstatus: approved\n---\n", encoding="utf-8")

    captured_cmds: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        captured_cmds.append(list(cmd))
        if len(captured_cmds) == 1:
            return subprocess.CompletedProcess(
                cmd,
                1,
                stdout=json.dumps(
                    {
                        "schema": "aw.agent/v1",
                        "summary": runner_shared.RETRYABLE_SCOPE_RECONCILIATION_SUMMARY,
                        "diagnostics": [
                            {
                                "rule": "IPD-FINALIZE",
                                "detail": (
                                    f"{runner_shared._DECLARED_UNMODIFIED_ACK_PREFIX}"
                                    "untouched.py"
                                ),
                            }
                        ],
                    }
                ),
                stderr="",
            )
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps(
                {
                    "schema": "aw.agent/v1",
                    "summary": "ok",
                    "diagnostics": [],
                    "data": {},
                }
            ),
            stderr="",
        )

    with (
        mock.patch.object(
            runner_shared,
            "compute_scope_reconciliation",
            return_value=({}, {}, ()),
        ),
        mock.patch.object(subprocess, "run", side_effect=fake_run),
    ):
        rc, _ = runner_shared.driver_finalize(
            repo,
            plan_path,
            "tst001",
            "agent/model",
            "done",
            labels=runner_shared.AGY_HOST_LABELS,
            env_builder=lambda: {},
            argv_builder=lambda args: ["aw", *args],
            verifier_verdict="agrees",
            decided_by="driver",
            decision="refused",
        )

    assert rc == 0
    assert len(captured_cmds) == 2
    for cmd in captured_cmds:
        assert cmd[cmd.index("--verifier-verdict") + 1] == "agrees"
        assert cmd[cmd.index("--decided-by") + 1] == "driver"
        assert cmd[cmd.index("--decision") + 1] == "refused"
    assert any(arg.startswith("untouched.py=") for arg in captured_cmds[1])


def test_call_driver_finalize_ordered_fallback_cascade(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    plan = repo / "plan.ipd.md"

    # 1. Legacy 5-argument positional stub
    seen_5: list[tuple[Any, ...]] = []

    def stub_5(r: Path, p: Path, id6: str, actor: str, msg: str) -> tuple[int, str]:
        seen_5.append((r, p, id6, actor, msg))
        return 0, "five"

    rc, msg = runner_shared._call_driver_finalize(
        stub_5,
        repo,
        plan,
        "id1",
        "actor",
        "msg",
        run_id="run-1",
        evidence_out={},
        verifier_verdict="agrees",
        decided_by="verifier",
        decision="verified",
    )
    assert (rc, msg) == (0, "five")
    assert len(seen_5) == 1

    # 2. Legacy 6-argument (run_id) stub
    seen_6: list[str | None] = []

    def stub_6(
        r: Path, p: Path, id6: str, actor: str, msg: str, run_id: str | None = None
    ) -> tuple[int, str]:
        seen_6.append(run_id)
        return 0, "six"

    rc, msg = runner_shared._call_driver_finalize(
        stub_6,
        repo,
        plan,
        "id1",
        "actor",
        "msg",
        run_id="run-6",
        evidence_out={},
        verifier_verdict="agrees",
        decided_by="verifier",
        decision="verified",
    )
    assert (rc, msg) == (0, "six")
    assert seen_6 == ["run-6"]

    # 3. Legacy 7-argument (run_id, evidence_out) stub MUST preserve evidence_out
    ev_out: dict[str, Any] = {}

    def stub_7(
        r: Path,
        p: Path,
        id6: str,
        actor: str,
        msg: str,
        run_id: str | None = None,
        evidence_out: dict[str, Any] | None = None,
    ) -> tuple[int, str]:
        assert run_id == "run-7"
        assert evidence_out is ev_out
        evidence_out["preserved"] = True
        return 0, "seven"

    rc, msg = runner_shared._call_driver_finalize(
        stub_7,
        repo,
        plan,
        "id1",
        "actor",
        "msg",
        run_id="run-7",
        evidence_out=ev_out,
        verifier_verdict="agrees",
        decided_by="verifier",
        decision="verified",
    )
    assert (rc, msg) == (0, "seven")
    assert ev_out == {"preserved": True}

    # 4. Stub accepting (run_id + verification kwargs) without evidence_out
    seen_verif_no_ev: list[dict[str, Any]] = []

    def stub_verif_only(
        r: Path,
        p: Path,
        id6: str,
        actor: str,
        msg: str,
        *,
        run_id: str | None = None,
        verifier_verdict: str | None = None,
        decided_by: str | None = None,
        decision: str | None = None,
    ) -> tuple[int, str]:
        seen_verif_no_ev.append(
            {
                "run_id": run_id,
                "verifier_verdict": verifier_verdict,
                "decided_by": decided_by,
                "decision": decision,
            }
        )
        return 0, "verif-only"

    rc, msg = runner_shared._call_driver_finalize(
        stub_verif_only,
        repo,
        plan,
        "id1",
        "actor",
        "msg",
        run_id="run-v",
        evidence_out={"unused": True},
        verifier_verdict="disagrees",
        decided_by="verifier",
        decision="refused",
    )
    assert (rc, msg) == (0, "verif-only")
    assert seen_verif_no_ev[-1] == {
        "run_id": "run-v",
        "verifier_verdict": "disagrees",
        "decided_by": "verifier",
        "decision": "refused",
    }

    # 5. Full signature stub with evidence_out=None still receives verification kwargs
    seen_full: list[dict[str, Any]] = []

    def stub_full(
        r: Path,
        p: Path,
        id6: str,
        actor: str,
        msg: str,
        *,
        run_id: str | None = None,
        evidence_out: dict[str, Any] | None = None,
        verifier_verdict: str | None = None,
        decided_by: str | None = None,
        decision: str | None = None,
    ) -> tuple[int, str]:
        seen_full.append(
            {
                "run_id": run_id,
                "evidence_out": evidence_out,
                "verifier_verdict": verifier_verdict,
                "decided_by": decided_by,
                "decision": decision,
            }
        )
        return 0, "full"

    rc, msg = runner_shared._call_driver_finalize(
        stub_full,
        repo,
        plan,
        "id1",
        "actor",
        "msg",
        run_id="run-full",
        evidence_out=None,
        verifier_verdict="not-checked",
        decided_by="driver",
        decision="verified",
    )
    assert (rc, msg) == (0, "full")
    assert seen_full == [
        {
            "run_id": "run-full",
            "evidence_out": None,
            "verifier_verdict": "not-checked",
            "decided_by": "driver",
            "decision": "verified",
        }
    ]


def test_finalize_with_contention_retry_forwards_verification_on_retries(
    tmp_path: Path,
) -> None:
    from agent_workflows import ipd_lifecycle

    repo = tmp_path / "repo"
    run_dir = tmp_path / "run"
    run_dir.mkdir(parents=True)
    calls: list[dict[str, Any]] = []

    def retrying_stub(
        r: Path,
        p: Path,
        id6: str,
        actor: str,
        msg: str,
        *,
        run_id: str | None = None,
        evidence_out: dict[str, Any] | None = None,
        verifier_verdict: str | None = None,
        decided_by: str | None = None,
        decision: str | None = None,
    ) -> tuple[int, str]:
        calls.append(
            {
                "verifier_verdict": verifier_verdict,
                "decided_by": decided_by,
                "decision": decision,
            }
        )
        if len(calls) == 1:
            return (
                1,
                f"refused: {ipd_lifecycle.FINALIZE_LOCK_BUSY_SUMMARY}\n"
                "  held by PID 99999 (owner: peer)",
            )
        return 0, "ok"

    rc, msg = runner_shared.finalize_with_contention_retry(
        retrying_stub,
        repo,
        repo / "plan.ipd.md",
        "tst001",
        "actor",
        "message",
        run_id="run-retry",
        evidence_out={},
        verifier_verdict="agrees",
        decided_by="verifier",
        decision="verified",
        item={"id6": "tst001"},
        run_dir=run_dir,
        append_jsonl=lambda p, ev: None,
        backoff_seconds=0.0,
    )
    assert (rc, msg) == (0, "ok")
    assert len(calls) == 2
    assert calls[0] == {
        "verifier_verdict": "agrees",
        "decided_by": "verifier",
        "decision": "verified",
    }
    assert calls[1] == calls[0]


# ---------------------------------------------------------------------------
# E-03 / V-03: Four host driver_finalize wrappers forward unchanged
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("driver_mod", "expected_labels"),
    [
        (oc_runner, runner_shared.OC_HOST_LABELS),
        (agy_runner, runner_shared.AGY_HOST_LABELS),
        (codex_runner, runner_shared.CODEX_HOST_LABELS),
        (kiro_runner, runner_shared.KIRO_HOST_LABELS),
    ],
)
def test_host_driver_finalize_wrappers_forward_verification_kwargs(
    driver_mod: Any,
    expected_labels: Any,
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    plan_path = repo / "plan.ipd.md"
    ev_out: dict[str, Any] = {}
    captured: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    def fake_shared_finalize(*args: Any, **kwargs: Any) -> tuple[int, str]:
        captured.append((args, kwargs))
        return 0, "ok"

    with mock.patch.object(
        runner_shared, "driver_finalize", side_effect=fake_shared_finalize
    ):
        rc, msg = driver_mod.driver_finalize(
            repo,
            plan_path,
            "tst001",
            "actor/model",
            "finalized",
            run_id="run-host",
            evidence_out=ev_out,
            verifier_verdict="agrees",
            decided_by="verifier",
            decision="verified",
        )

    assert (rc, msg) == (0, "ok")
    assert len(captured) == 1
    args, kwargs = captured[0]
    assert args == (repo, plan_path, "tst001", "actor/model", "finalized")
    assert kwargs["labels"] is expected_labels
    assert kwargs["run_id"] == "run-host"
    assert kwargs["evidence_out"] is ev_out
    assert kwargs["verifier_verdict"] == "agrees"
    assert kwargs["decided_by"] == "verifier"
    assert kwargs["decision"] == "verified"


# ---------------------------------------------------------------------------
# E-02 / V-02: execute_item_core fallback lambda + lane and non-lane arms
# ---------------------------------------------------------------------------


def _drive_execute_item(
    repo_root: Path,
    plan_file: Path,
    *,
    driver_module: Any,
    isolate_worktree: bool,
    validate: bool,
    verifier_verdict_raw: str | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    run_dir = repo_root / ".aw" / "runs" / "run-verdict-test"
    for sub in ("prompts", "logs", "outcomes"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    item: dict[str, Any] = {
        "id6": "tst001",
        "setid": "test",
        "position": 1,
        "action": "execute",
        "status": "queued",
        "configured_file": str(plan_file),
    }
    state: dict[str, Any] = {
        "repo": str(repo_root),
        "run_id": "run-verdict-test",
        "queue": [item],
        "options": {
            "isolate_worktree": isolate_worktree,
            "self_finalize": True,
            "validate": validate,
            "no_verify": not validate,
        },
    }

    log_path = run_dir / "logs" / "exec.log"

    def spawn_executor(
        prompt_file: Path,
        work_dir: Path | None,
        *args: Any,
        **kwargs: Any,
    ) -> tuple[int, str, Path, list[str]]:
        log_path.write_text("exec log\n", encoding="utf-8")
        # Write outcome into the lane submission path when isolated, or run_dir otherwise.
        target_root = Path(work_dir) if work_dir else repo_root
        if isolate_worktree:
            outcome_path = (
                target_root
                / ".aw"
                / "state"
                / "lane-submissions"
                / "run-verdict-test"
                / "01-tst001"
                / "attempt-1"
                / "outcomes"
                / "01-tst001.json"
            )
            outcome_path.parent.mkdir(parents=True, exist_ok=True)
        else:
            outcome_path = run_dir / "outcomes" / "01-tst001.json"
        outcome_path.write_text(
            json.dumps(
                {
                    "disposition": "executed",
                    "defect_report": {"state": "none-found", "findings": []},
                    "pushed": False,
                }
            ),
            encoding="utf-8",
        )
        return 0, "exec-session-1", log_path, ["mock-exec"]

    def spawn_verifier(
        prompt_file: Path,
        active_plan: Path,
        work_dir: Path | None,
        *args: Any,
        **kwargs: Any,
    ) -> tuple[int, str | None, Path | None, list[str]]:
        v_outcome = run_dir / "outcomes" / "01-tst001-verification.json"
        v_outcome.write_text(
            json.dumps(
                {
                    "verdict": verifier_verdict_raw or "VERIFIED",
                    "tests_run": [
                        {
                            "command": "python3 -m pytest tests/test_sample.py",
                            "exit_code": 0,
                            "summary": "1 passed",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        return 0, "verify-session-2", None, ["mock-verify"]

    captured_finalize: list[dict[str, Any]] = []

    def spy_shared_finalize(*args: Any, **kwargs: Any) -> tuple[int, str]:
        captured_finalize.append(
            {
                "repo": args[0],
                "plan_path": args[1],
                "id6": args[2],
                "verifier_verdict": kwargs.get("verifier_verdict"),
                "decided_by": kwargs.get("decided_by"),
                "decision": kwargs.get("decision"),
            }
        )
        return 0, "finalized"

    suite_ok = runner_shared.SuiteCheckResult(
        True, 0, "1 passed", "1 passed", "", 1.0, 0.1
    )

    with (
        mock.patch.dict(os.environ, _clean_env(), clear=True),
        mock.patch.object(
            runner_shared, "driver_finalize", side_effect=spy_shared_finalize
        ),
        mock.patch.object(
            runner_shared,
            "integrate_under_repository_lock",
            return_value=(True, "merged", "integrated"),
        ),
        mock.patch.object(
            runner_shared, "teardown_isolation_worktree", return_value=None
        ),
    ):
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery=False,
            host_labels=runner_shared.OC_HOST_LABELS,
            spawn_executor=spawn_executor,
            spawn_verifier=spawn_verifier,
            raw_launcher=lambda *a, **k: None,
            run_suite_check=lambda p, s: suite_ok,
            process_backlog_close=lambda *a, **k: None,
            driver_module=driver_module,
        )
    return item, captured_finalize


@pytest.mark.parametrize("isolate_worktree", [False, True])
@pytest.mark.parametrize(
    ("validate", "expected_tuple"),
    [
        (False, ("not-checked", "driver", "verified")),
        (True, ("agrees", "verifier", "verified")),
    ],
)
def test_execute_item_core_lane_and_nonlane_pass_mapped_verdicts_via_fallback_lambda(
    tmp_path: Path,
    isolate_worktree: bool,
    validate: bool,
    expected_tuple: tuple[str, str, str],
) -> None:
    repo_root, plan_file = _setup_test_repo(tmp_path)
    if isolate_worktree:
        subprocess.run(
            ["git", "add", ".aw/records"],
            cwd=repo_root,
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "commit", "-qm", "commit approved plan"],
            cwd=repo_root,
            check=True,
            capture_output=True,
        )
    # Descriptor-only module exercises the fallback driver_finalize lambda in execute_item_core.
    empty_mod = types.ModuleType("descriptor_only")
    empty_mod.driver_begin = lambda *a, **k: (0, "ok")

    item, captured = _drive_execute_item(
        repo_root,
        plan_file,
        driver_module=empty_mod,
        isolate_worktree=isolate_worktree,
        validate=validate,
        verifier_verdict_raw="VERIFIED",
    )

    assert item["status"] == "executed"
    assert len(captured) == 1
    assert (
        captured[0]["verifier_verdict"],
        captured[0]["decided_by"],
        captured[0]["decision"],
    ) == expected_tuple
    if isolate_worktree:
        assert Path(captured[0]["repo"]).resolve() != repo_root.resolve()
    else:
        assert Path(captured[0]["repo"]).resolve() == repo_root.resolve()


# ---------------------------------------------------------------------------
# E-04 / V-04: End-to-end op: finalize payload + integrate_lane_branch immutability
# ---------------------------------------------------------------------------


def _setup_real_finalize_repo(tmp_path: Path, plan_id: str) -> tuple[Path, Path]:
    repo = support.init_repo(tmp_path / "e2e-repo")
    (repo / ".gitignore").write_text(".aw/state/\n.aw/worktrees/\n", encoding="utf-8")
    for sub in ("pending", "executed", "superseded", "not-executed"):
        (repo / ".aw" / "records" / "plans" / sub).mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "meta").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "state").mkdir(parents=True, exist_ok=True)

    plan_name = f"20261229-vrdict-01-{plan_id}-verdict-e2e.ipd.md"
    body = (
        f"# IPD: Child {plan_id}\n\n"
        "## Concern\n\nRunner verifier verdict plumbing.\n\n"
        "## Scope\n\nDemo scope.\n\n"
        "## Goal\n\nVerify end-to-end op: finalize.\n\n"
        "## Detailed Implementation Checklist (TODO)\n\n"
        "- [x] E-01 Update work.txt\n"
        "  - Depends on: none\n"
        "  - Expected outcome: work.txt updated\n"
        "  - Execution state: performed\n\n"
        "## Project conventions discovered (Step 0)\n\nNone.\n\n"
        "## Findings\n\nNone.\n\n"
        "## Proposed changes (ordered, validatable)\n\n1. Update work.txt.\n\n"
        "## Deferred / out of scope (with reason)\n\n- None.\n\n"
        "## Scope check\n\n- None.\n\n"
        "## Required tests / validation\n\n- None.\n\n"
        "## Spec / documentation sync\n\n- None.\n\n"
        "## Open questions\n\n- None.\n\n"
        "## Validation and cross-check (verify before reporting done)\n\n"
        "- [x] V-01 validates E-01\n"
        "  - Required evidence: observed output\n"
        "  - Observed evidence: 1 passed in 0.01s\n"
        "  - Result: pass\n\n"
        "## Approval and execution gate\n\n"
        "- Size assessment: standard\n"
        "- Cohesion rationale: not required\n"
    )
    plan_path = RecordBuilder(repo).materialize(
        "ipd",
        id6=plan_id,
        fields={
            "status": "approved",
            "plan_role": "child",
            "title": f"Child {plan_id}",
            "author": "tester",
            "set": "vrdict",
            "order": 1,
            "scope_paths": "work.txt",
            "item_dependencies": "none",
            "priority": "medium",
            "work_kind": "feature",
            "highest_e_allocated": "01",
            "approval": "2026-12-29, recorded via aw ipd set: approved",
        },
        body=body,
        destination=f"plans/pending/{plan_name}",
        events=[
            {
                "op": "review",
                "round": 1,
                "review_kind": "gate",
                "verdict": "APPROVE",
                "readiness": "go-pending-approval",
                "observed_day": "2026-12-29",
                "reviewer": "tester",
                "message": "APPROVE",
            }
        ],
        overwrite=True,
    )
    (repo / "work.txt").write_text("before\n", encoding="utf-8")
    _commit_all(repo, "initial approved plan")
    return repo, plan_path


def _extract_finalize_event_raw_line(log_path: Path) -> tuple[bytes, dict[str, Any]]:
    raw_lines = log_path.read_bytes().splitlines()
    matches = []
    for raw_line in raw_lines:
        if not raw_line.strip():
            continue
        parsed = json.loads(raw_line.decode("utf-8"))
        if parsed.get("op") == "finalize":
            matches.append((raw_line, parsed))
    assert len(matches) == 1, f"Expected 1 op: finalize event, got {len(matches)}"
    return matches[0]


def test_end_to_end_driver_finalize_and_integrate_lane_branch_preserve_op_finalize_bytes(
    tmp_path: Path,
) -> None:
    plan_id = "91vef-kox11"
    repo, plan_path = _setup_real_finalize_repo(tmp_path, plan_id)

    with mock.patch.dict(os.environ, _clean_env(), clear=True):
        # Allocate an isolated lane worktree just like runner execution does.
        handle = runner_shared.allocate_isolation_worktree(repo, plan_id)
        lane_repo = Path(handle.path)
        lane_plan = lane_repo / plan_path.relative_to(repo)

        # Write begin receipt in main and sync into the lane worktree.
        begin_rc, begin_msg = oc_runner.driver_begin(
            repo, plan_id, "aw oc run/test-model", isolated=True, run_id="run-e2e-1"
        )
        assert begin_rc == 0, begin_msg
        runner_shared.sync_receipt_into_worktree(repo, lane_repo, plan_id)

        # Commit an in-scope product edit on the lane branch.
        (lane_repo / "work.txt").write_text("after lane edit\n", encoding="utf-8")
        _commit_all(lane_repo, "feat: update work.txt in lane")

        # Finalize inside the lane worktree via oc_runner.driver_finalize with mapped verifier verdict.
        verdict, decided_by, decision = (
            runner_shared.finalize_verification_from_attempt(
                {"verify_verdict_raw": "VERIFIED"},
                verify_ran=True,
            )
        )
        assert (verdict, decided_by, decision) == ("agrees", "verifier", "verified")

        fin_rc, fin_msg = oc_runner.driver_finalize(
            lane_repo,
            lane_plan,
            plan_id,
            "aw oc run/test-model",
            "lane finalized with verifier agrees",
            run_id="run-e2e-1",
            verifier_verdict=verdict,
            decided_by=decided_by,
            decision=decision,
        )
        assert fin_rc == 0, fin_msg

        lane_log = lane_repo / ".aw" / "records" / "meta" / f"{plan_id}.jsonl"
        lane_finalize_bytes, lane_finalize_event = _extract_finalize_event_raw_line(
            lane_log
        )

        # Verify op: finalize payload carries mapped verification fields and changed_paths.
        assert lane_finalize_event["changed_paths"] == [
            {"path": "work.txt", "change": "modified"}
        ]
        v_items = [
            it
            for it in lane_finalize_event["items"]
            if it.get("item_kind") == "validation"
        ]
        assert len(v_items) == 1
        assert v_items[0]["verification"]["verifier_verdict"] == "agrees"
        assert v_items[0]["verification"]["decided_by"] == "verifier"
        assert v_items[0]["verification"]["decision"] == "verified"
        assert v_items[0]["verification"]["evidence_present"] is True
        assert isinstance(v_items[0]["verification"]["evidence_digest"], str)
        assert len(v_items[0]["verification"]["evidence_digest"]) == 64

        # Advance main on a disjoint file so integrate_lane_branch executes a real merge commit.
        (repo / "unrelated_main.txt").write_text("main moved\n", encoding="utf-8")
        _commit_all(repo, "chore: disjoint commit on main")

        integrated, integ_reason, integ_kind = oc_runner.integrate_lane_branch(
            repo,
            handle,
            plan_id,
            validation_runner=lambda _diff, _files: True,
        )
        assert integrated is True, f"integration failed ({integ_kind}): {integ_reason}"
        assert integ_kind == "integrated"

        # Verify the committed op: finalize event bytes on main are completely untouched.
        main_log = repo / ".aw" / "records" / "meta" / f"{plan_id}.jsonl"
        main_finalize_bytes, main_finalize_event = _extract_finalize_event_raw_line(
            main_log
        )
        assert main_finalize_bytes == lane_finalize_bytes
        assert main_finalize_event == lane_finalize_event

        runner_shared.teardown_isolation_worktree(repo, handle)
