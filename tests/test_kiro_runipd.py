"""Offline behavioral end-to-end tests for the Kiro CLI V3 queue and prompt driver (IPD 92tab-hes52).

Covers spec `72zaw-gop28` R-01 through R-06 and AC-02 through AC-04 strictly via
observable behavior and outcomes (`GUIDING_PRINCIPLES.md` P16; zero source-text or AST pins,
zero live or paid host calls per maintainer ruling `12vif-had28` `OQ-03`), driving the
reusable offline fixture `tests/fake_kiro_cli.py` from child `34qek-kuy17`.

Tier split (IPDs `85suh-gof99`, `69xih-roh83`, and `21giy-tah27`): five fast behavioral
invariants carry a per-test `@pytest.mark.core`: host-label registration, CLI parser
subcommands, cross-worktree resume refusal, bare `--continue` refusal, and resume-worktree
validation. Qualification-refusal, lifecycle-argv, redaction, `initialize_run`/stop/interruption,
and multi-turn fake-CLI queue tests (two-lane end to end, terminal failures and recovery, and
the heavier refusal and redaction matrices) stay in the thorough tier (`make test-all`,
`aw suite --thorough`, or an explicit-path run of this file). No test was deleted.
"""

from __future__ import annotations

import datetime
import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    host_capability_registry as hcr,
    host_sandbox_profile as hsp,
    runner_shared,
)
from agent_workflows.runners import kiro as kiro_runner
from tests import support
from tests.fake_kiro_cli import (
    FakeKiroInstall,
    install_fake_kiro_cli,
    v2_local_2_21_0_scenario,
    v3_qualified_scenario,
)
from tests.record_builder import RecordBuilder
from tests.support import clone_template_git_repo

TEST_API_KEY = "kiro-test-secret-92tab-hes52-redaction-sentinel"

_GIT_TRANSIENT_IGNORE = shutil.ignore_patterns(
    "maintenance.lock", "gc.pid", "auto-gc.pid"
)
_KIRO_BASE_REPO_TEMPLATE: Path | None = None
_KIRO_TERMINAL_FAILURE_REPO_TEMPLATE: tuple[Path, Path] | None = None


def _reset_kiro_base_repo_template() -> None:
    global _KIRO_BASE_REPO_TEMPLATE
    _KIRO_BASE_REPO_TEMPLATE = None


def _reset_kiro_terminal_failure_repo_template() -> None:
    global _KIRO_TERMINAL_FAILURE_REPO_TEMPLATE
    _KIRO_TERMINAL_FAILURE_REPO_TEMPLATE = None


def _get_kiro_base_repo_template() -> Path:
    """Build one per-worker committed base git repository on `main` with `.gitignore`."""
    global _KIRO_BASE_REPO_TEMPLATE
    if (
        _KIRO_BASE_REPO_TEMPLATE is not None
        and (_KIRO_BASE_REPO_TEMPLATE / ".git").is_dir()
    ):
        return _KIRO_BASE_REPO_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-kiro-base-tpl-"))
    support.register_process_tempdir(tmp_root, reset=_reset_kiro_base_repo_template)
    tpl = tmp_root / "repo"
    clone_template_git_repo(tpl, with_commit=False, branch="main")
    (tpl / ".gitignore").write_text(
        ".aw/state/\n.aw/runs/\n.aw/worktrees/\n", encoding="utf-8"
    )
    c_env = support.clean_git_env()
    subprocess.run(
        ["git", "add", ".gitignore"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-qm", "init"],
        cwd=tpl,
        env=c_env,
        check=True,
        capture_output=True,
    )
    _KIRO_BASE_REPO_TEMPLATE = tpl
    return tpl


def _init_git_repo(repo_root: Path) -> None:
    tpl = _get_kiro_base_repo_template()
    repo_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        repo_root,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=_GIT_TRANSIENT_IGNORE,
    )


def _clone_terminal_failure_repo(repo_root: Path) -> Path:
    """Clone a per-worker cached single-plan repo for parametrized terminal-failure tests."""
    global _KIRO_TERMINAL_FAILURE_REPO_TEMPLATE
    if (
        _KIRO_TERMINAL_FAILURE_REPO_TEMPLATE is None
        or not (_KIRO_TERMINAL_FAILURE_REPO_TEMPLATE[0] / ".git").is_dir()
    ):
        tmp_root = Path(tempfile.mkdtemp(prefix="aw-kiro-termfail-tpl-"))
        support.register_process_tempdir(
            tmp_root, reset=_reset_kiro_terminal_failure_repo_template
        )
        tpl = tmp_root / "repo"
        _init_git_repo(tpl)
        plan_abs = _add_approved_plan(
            tpl, id6="kir301", order=1, slug="terminal-failure"
        )
        _KIRO_TERMINAL_FAILURE_REPO_TEMPLATE = (tpl, plan_abs.relative_to(tpl))

    tpl, plan_rel = _KIRO_TERMINAL_FAILURE_REPO_TEMPLATE
    repo_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        repo_root,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=_GIT_TRANSIENT_IGNORE,
    )
    return repo_root / plan_rel


@pytest.fixture(autouse=True)
def _inproc_pinned_and_skip_baseline(
    request: pytest.FixtureRequest,
) -> Iterator[None]:
    """Dispatch pinned internal CLI calls in-process and skip background suite baselines.

    Excludes `test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv`,
    which spies on `runner_shared.subprocess.run` to assert pinned module argv directly.
    """
    if (
        request.node.name
        == "test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv"
    ):
        yield
        return
    with (
        mock.patch.object(
            runner_shared,
            "start_suite_baseline",
            return_value=(
                None,
                runner_shared.suite_baseline_absent(
                    "disabled in unit fixture", base_commit=""
                ),
            ),
        ),
        support.inproc_pinned_cli(),
    ):
        yield


def _add_approved_plan(
    repo_root: Path,
    *,
    id6: str,
    order: int,
    slug: str,
    setid: str = "kirotest",
    scope_paths: str = "src/demo.txt",
    status: str = "approved",
) -> Path:
    plan_path = Path(
        RecordBuilder(repo_root).plan(
            id6=id6,
            title=f"Kiro test plan {id6}",
            slug=slug,
            when="2026-12-06",
            plan_role="child",
            set=setid,
            order=order,
            status=status,
            approval=(
                "2026-12-06, recorded via aw ipd set: status set to approved"
                if status == "approved"
                else None
            ),
            readiness="go",
            scope_paths=scope_paths,
            item_dependencies="none",
            priority="medium",
            work_kind="feature",
            author="test",
            highest_e_allocated="01",
            body=(
                "## Goal\nCreate a demo deliverable in an isolated Kiro lane.\n\n"
                "## Detailed Implementation Checklist (TODO)\n"
                "- [x] E-01 Create the demo file.\n"
                "  - Depends on: none\n"
                "  - Expected outcome: demo file exists.\n"
                "  - Execution state: performed\n\n"
                "## Project conventions discovered (Step 0)\n- demo convention.\n\n"
                "## Findings\ndemo findings.\n\n"
                f"## Proposed changes (ordered, validatable)\n1. {scope_paths}: create.\n\n"
                "## Deferred / out of scope (with reason)\nnone.\n\n"
                "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
                "## Required tests / validation\nOffline verification.\n\n"
                "## Spec / documentation sync\nN/A.\n\n"
                "## Open questions\nNone.\n\n"
                "## Validation and cross-check (verify before reporting done)\n"
                "- [x] V-01 validates E-01\n"
                "  - Required evidence: file exists.\n"
                "  - Observed evidence: verified.\n"
                "  - Result: pass\n\n"
                "## Approval and execution gate\n- Size assessment: standard\n"
            ),
        )
    )
    c_env = support.clean_git_env()
    subprocess.run(["git", "add", ".aw/records"], cwd=repo_root, env=c_env, check=True)
    subprocess.run(
        ["git", "commit", "-qm", f"add plan {id6}"],
        cwd=repo_root,
        env=c_env,
        check=True,
    )
    return plan_path


def _qualify_fake_kiro(
    tmp_path: Path,
    install: FakeKiroInstall,
    *,
    probe_sandbox: bool = False,
    require_sandbox: bool = False,
    api_key: str = TEST_API_KEY,
    now: datetime.datetime | None = None,
) -> tuple[hcr.HostCapabilityRegistry, Path]:
    reg = hcr.HostCapabilityRegistry()
    qual_dir = tmp_path / f"qual-{id(reg)}"
    qual_dir.mkdir(parents=True, exist_ok=True)
    report = hcr.qualify_kiro_v3(
        qual_dir,
        registry=reg,
        executable=str(install.executable),
        probe_sandbox=probe_sandbox,
        require_sandbox=require_sandbox,
        env_overrides={"KIRO_API_KEY": api_key},
        now=now,
    )
    assert report.qualified, f"Expected fake V3 kiro to qualify: {report.reasons}"
    reg_path = tmp_path / f"kiro-registry-{id(reg)}.json"
    reg.save_to_json(reg_path)
    # Reset fake CLI turn counter and invocation log so runner tests start cleanly at turn 0.
    install.turn_counter_path.unlink(missing_ok=True)
    install.log_path.unlink(missing_ok=True)
    return reg, reg_path


@pytest.fixture(scope="module")
def qualified_v3_registry_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Run one real offline `qualify_kiro_v3` against `fake_kiro_cli` per worker and save its JSON registry."""
    base = tmp_path_factory.mktemp("kiro-v3-qual")
    install = install_fake_kiro_cli(base / "fake-cli", v3_qualified_scenario())
    _reg, reg_path = _qualify_fake_kiro(base, install)
    return reg_path


def _clean_kiro_env(
    *,
    registry_path: Path | None = None,
    api_key: str | None = TEST_API_KEY,
) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if k
        not in (
            "AW_EXECUTION_ROLE",
            "AW_RUN_ID",
            "AW_ITEM_ID6",
            "KIRO_API_KEY",
            "KIRO_HOME",
            hcr.KIRO_QUALIFICATION_REGISTRY_ENV,
        )
    }
    if registry_path is not None:
        env[hcr.KIRO_QUALIFICATION_REGISTRY_ENV] = str(registry_path)
    else:
        # Isolate AW_CONFIG_DIR so an operator's ~/.config/agent-workflows/kiro-qualification-registry.json
        # cannot bleed into unqualified-Kiro unit tests.
        env["AW_CONFIG_DIR"] = str(
            Path(tempfile.gettempdir()) / f"aw-kiro-test-empty-cfg-{os.getpid()}"
        )
    if api_key is not None:
        env["KIRO_API_KEY"] = api_key
    return env


def _lane_outcome_relpath(
    run_id: str, position: int, id6: str, attempt: int = 1
) -> str:
    return (
        f".aw/state/lane-submissions/{run_id}/{position:02d}-{id6}/"
        f"attempt-{attempt}/outcomes/{position:02d}-{id6}.json"
    )


def _executor_outcome_json(run_id: str, position: int, id6: str, setid: str) -> str:
    return json.dumps(
        {
            "schema_version": 1,
            "run_id": run_id,
            "position": position,
            "id6": id6,
            "setid": setid,
            "disposition": "executed",
            "summary": f"executed {id6} in isolated Kiro lane",
            "defect_report": {"state": "none-found", "findings": []},
            "pushed": False,
        }
    )


def _verifier_outcome_json(id6: str) -> str:
    return json.dumps(
        {
            "verdict": "VERIFIED",
            "disposition": "verified",
            "summary": f"verified {id6} in fresh Kiro session",
            "tests_run": [
                {
                    "command": "python3 -m pytest",
                    "exit_code": 0,
                    "output": "1 passed",
                }
            ],
        }
    )


def _start_args(
    repo: Path,
    selectors: list[str],
    *,
    kiro_executable: Path,
    run_id: str | None = None,
    add_dirs: list[str] | None = None,
    sandbox: bool = False,
    retry_budget: int = 0,
    no_verify: bool = False,
) -> Any:
    parser = kiro_runner.build_parser()
    argv = [
        "start",
        *selectors,
        "--repo",
        str(repo),
        "--kiro",
        str(kiro_executable),
        "--retry-budget",
        str(retry_budget),
        "--quiet",
    ]
    if run_id is not None:
        argv.extend(["--run-id", run_id])
    if sandbox:
        argv.append("--sandbox")
    if no_verify:
        argv.append("--no-verify")
    for d in add_dirs or []:
        argv.extend(["--add-dir", d])
    return parser.parse_args(argv)


class TestKiroQualificationAdmissionAndLabels:
    """(1) Fail-closed V3 qualification admission before run creation and local HostLabels."""

    @pytest.mark.core
    def test_kiro_host_labels_local_and_runner_shared_stays_two_host(self) -> None:
        assert kiro_runner.KIRO_HOST_LABELS.id == "kiro_runipd"
        assert kiro_runner.KIRO_HOST_LABELS.command == "aw kiro run"
        assert kiro_runner.KIRO_HOST_LABELS.review_command == "aw kiro review"
        assert kiro_runner.KIRO_HOST_LABELS.argv_tokens == ("kiro",)
        assert kiro_runner.KIRO_HOST_LABELS.argv_subcommands == ("run", "runipd")
        assert kiro_runner.KIRO_HOST_LABELS.product == "Kiro"
        assert runner_shared.KIRO_HOST_LABELS is kiro_runner.KIRO_HOST_LABELS

    def test_v2_and_unqualified_and_expired_kiro_refused_before_run_creation(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        _add_approved_plan(repo, id6="kir101", order=1, slug="v2-refuse")
        runs_root = repo / ".aw" / "state" / "runs"

        # Case A: V2 2.21.0 binary refused before creating any run directory
        v2_install = install_fake_kiro_cli(
            tmp_path / "fake-v2", v2_local_2_21_0_scenario()
        )
        args_v2 = _start_args(repo, ["kir101"], kiro_executable=v2_install.executable)
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=None), clear=True
        ):
            with pytest.raises(kiro_runner.DriverError, match="RUN-HOST-CAPABILITY"):
                kiro_runner.initialize_run(args_v2)
        assert not runs_root.exists() or not list(runs_root.iterdir())

        # Case B: V3 binary with NO qualification registry refused before run creation
        v3_install = install_fake_kiro_cli(
            tmp_path / "fake-v3", v3_qualified_scenario()
        )
        args_v3 = _start_args(repo, ["kir101"], kiro_executable=v3_install.executable)
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=None), clear=True
        ):
            with pytest.raises(kiro_runner.DriverError, match="RUN-HOST-CAPABILITY"):
                kiro_runner.initialize_run(args_v3)
        assert not runs_root.exists() or not list(runs_root.iterdir())

        # Case C: Expired qualification (>90 days) refused before run creation
        old_time = datetime.datetime(2025, 1, 1, tzinfo=datetime.timezone.utc)
        _reg, reg_path = _qualify_fake_kiro(tmp_path, v3_install, now=old_time)
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            with pytest.raises(kiro_runner.DriverError, match="RUN-HOST-CAPABILITY"):
                kiro_runner.initialize_run(
                    args_v3,
                    now=datetime.datetime(2026, 12, 6, tzinfo=datetime.timezone.utc),
                )
        assert not runs_root.exists() or not list(runs_root.iterdir())

        # Case D: main() exits 2 on unqualified Kiro and creates zero runs
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=None), clear=True
        ):
            rc = kiro_runner.main(
                [
                    "start",
                    "kir101",
                    "--repo",
                    str(repo),
                    "--kiro",
                    str(v2_install.executable),
                    "--quiet",
                ]
            )
        assert rc == 2
        assert not runs_root.exists() or not list(runs_root.iterdir())

    def test_driver_begin_driver_finalize_and_set_plan_approved_use_pinned_module_argv(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        plan_path = _add_approved_plan(
            repo, id6="kir103", order=1, slug="lifecycle-argv"
        )

        seen_calls: list[tuple[list[str], dict[str, Any]]] = []

        def _fake_subproc_run(
            argv: list[str], *a: Any, **kw: Any
        ) -> subprocess.CompletedProcess[str]:
            del a
            seen_calls.append((list(argv), dict(kw)))
            return subprocess.CompletedProcess(list(argv), 0, stdout="ok\n", stderr="")

        with mock.patch.object(
            runner_shared.subprocess, "run", side_effect=_fake_subproc_run
        ):
            rc_b, out_b = kiro_runner.driver_begin(
                repo,
                "kir103",
                "aw kiro run",
                isolated=True,
                run_id="run-kiro-argv",
            )
            rc_f, out_f = kiro_runner.driver_finalize(
                repo,
                plan_path,
                "kir103",
                "aw kiro run",
                "done",
                run_id="run-kiro-argv",
            )
            kiro_runner.set_plan_approved(repo, "kir103", "approved")

        assert rc_b == 0
        assert out_b == "ok"
        assert rc_f == 0
        assert out_f == "ok"

        expected_prefix = runner_shared.pinned_module_argv([])
        expected_root = runner_shared.runner_package_root()
        aw_calls = [
            (argv, kw)
            for argv, kw in seen_calls
            if argv[: len(expected_prefix)] == expected_prefix
        ]
        assert len(aw_calls) == 3

        begin_argv, begin_kw = aw_calls[0]
        assert begin_argv[len(expected_prefix) :] == [
            "ipd",
            "begin",
            "kir103",
            "--actor",
            "aw kiro run",
            "--dir",
            str(repo),
            "--run-id",
            "run-kiro-argv",
        ]
        assert begin_kw["stdin"] is subprocess.DEVNULL
        assert begin_kw["cwd"] == str(repo)
        assert begin_kw["env"]["AW_PIN_KEEP_ROOT"] == expected_root
        assert begin_kw["env"]["AW_ISOLATED_BASELINE"] == "1"

        finalize_argv, finalize_kw = aw_calls[1]
        assert finalize_argv[len(expected_prefix) : len(expected_prefix) + 3] == [
            "ipd",
            "finalize",
            "kir103",
        ]
        run_id_idx = finalize_argv.index("--run-id")
        assert finalize_argv[run_id_idx : run_id_idx + 2] == [
            "--run-id",
            "run-kiro-argv",
        ]
        assert finalize_kw["stdin"] is subprocess.DEVNULL
        assert finalize_kw["cwd"] == str(repo)
        assert finalize_kw["env"]["AW_PIN_KEEP_ROOT"] == expected_root

        approve_argv, approve_kw = aw_calls[2]
        assert approve_argv[len(expected_prefix) : len(expected_prefix) + 5] == [
            "set",
            "auto-approved",
            "kir103",
            "--actor",
            kiro_runner.KIRO_HOST_LABELS.full_auto_actor,
        ]
        assert approve_kw["stdin"] is subprocess.DEVNULL
        assert approve_kw["cwd"] == str(repo)
        assert approve_kw["env"]["AW_PIN_KEEP_ROOT"] == expected_root


class TestKiroTwoLaneEndToEndQueueAndPromptParity:
    """(2) Two-lane isolated queue execution, fresh-session verification, integration, and prompt audit."""

    def test_two_lane_offline_fake_kiro_queue_executes_verifies_and_integrates(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        _add_approved_plan(
            repo, id6="kir201", order=1, slug="lane-one", scope_paths="src/lane1.txt"
        )
        _add_approved_plan(
            repo, id6="kir202", order=2, slug="lane-two", scope_paths="src/lane2.txt"
        )

        install = install_fake_kiro_cli(tmp_path / "fake-v3", v3_qualified_scenario())
        reg_path = qualified_v3_registry_path

        run_id = "run-kiro-e2e-two-lane"
        args = _start_args(
            repo,
            ["kirotest"],
            kiro_executable=install.executable,
            run_id=run_id,
        )

        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            run_dir = kiro_runner.initialize_run(args)

        verify1_path = str(run_dir / "outcomes" / "01-kir201-verification.json")
        verify2_path = str(run_dir / "outcomes" / "02-kir202-verification.json")

        install.update_scenario(
            v3_qualified_scenario(
                scripted_turns=[
                    # Turn 0: lane 1 executor
                    {
                        "session_id": "kiro-exec-lane1",
                        "tool_events": [
                            {
                                "type": "tool_use",
                                "tool": "fs_write",
                                "status": "completed",
                                "input": {"path": "src/lane1.txt"},
                            }
                        ],
                        "write_files": {
                            "src/lane1.txt": "lane 1 deliverable\n",
                            _lane_outcome_relpath(
                                run_id, 1, "kir201"
                            ): _executor_outcome_json(run_id, 1, "kir201", "kirotest"),
                        },
                        "assistant_text": "Implemented kir201 in lane 1.",
                    },
                    # Turn 1: lane 1 fresh verifier
                    {
                        "session_id": "kiro-verify-lane1",
                        "tool_events": [
                            {
                                "type": "tool_use",
                                "tool": "execute_bash",
                                "status": "completed",
                                "input": {"command": "python3 -m pytest"},
                            }
                        ],
                        "write_files": {
                            verify1_path: _verifier_outcome_json("kir201"),
                        },
                        "assistant_text": "Verified kir201 in fresh session.",
                    },
                    # Turn 2: lane 2 executor
                    {
                        "session_id": "kiro-exec-lane2",
                        "tool_events": [
                            {
                                "type": "tool_use",
                                "tool": "fs_write",
                                "status": "completed",
                                "input": {"path": "src/lane2.txt"},
                            }
                        ],
                        "write_files": {
                            "src/lane2.txt": "lane 2 deliverable\n",
                            _lane_outcome_relpath(
                                run_id, 2, "kir202"
                            ): _executor_outcome_json(run_id, 2, "kir202", "kirotest"),
                        },
                        "assistant_text": "Implemented kir202 in lane 2.",
                    },
                    # Turn 3: lane 2 fresh verifier
                    {
                        "session_id": "kiro-verify-lane2",
                        "tool_events": [
                            {
                                "type": "tool_use",
                                "tool": "execute_bash",
                                "status": "completed",
                                "input": {"command": "python3 -m pytest"},
                            }
                        ],
                        "write_files": {
                            verify2_path: _verifier_outcome_json("kir202"),
                        },
                        "assistant_text": "Verified kir202 in fresh session.",
                    },
                ]
            )
        )

        # Commit lane deliverables at driver_finalize time so real integrate_lane_branch merges to main.
        def _fake_driver_finalize(
            lane_repo: Path,
            plan_path: Path,
            id6: str,
            actor: str,
            message: str,
            *,
            run_id: str | None = None,
        ) -> tuple[int, str]:
            del plan_path, actor, message, run_id
            src_dir = lane_repo / "src"
            if src_dir.is_dir():
                subprocess.run(["git", "add", "src"], cwd=lane_repo, check=True)
                subprocess.run(
                    ["git", "commit", "-qm", f"deliver {id6}"],
                    cwd=lane_repo,
                    check=True,
                )
            return 0, "finalized"

        with (
            mock.patch.dict(
                os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
            ),
            mock.patch.object(kiro_runner, "driver_begin", return_value=(0, "ok")),
            mock.patch.object(
                kiro_runner, "driver_finalize", side_effect=_fake_driver_finalize
            ),
            mock.patch.object(
                kiro_runner,
                "run_suite_check",
                return_value=runner_shared.SuiteCheckResult(
                    True, 0, "1 passed", "1 passed", "", 1.0, 0.1
                ),
            ),
        ):
            rc = kiro_runner.run_queue(run_dir)

        assert rc == 0
        final_state = kiro_runner.load_state(run_dir)
        assert final_state["driver"]["id"] == "kiro_runipd"
        assert [it["status"] for it in final_state["queue"]] == ["executed", "executed"]

        # Both lanes actually integrated onto main
        assert (repo / "src" / "lane1.txt").read_text(
            encoding="utf-8"
        ) == "lane 1 deliverable\n"
        assert (repo / "src" / "lane2.txt").read_text(
            encoding="utf-8"
        ) == "lane 2 deliverable\n"

        # Inspect real subprocess invocations recorded by fake_kiro_cli
        chat_invocations = [
            inv
            for inv in install.read_invocations()
            if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
        ]
        assert len(chat_invocations) == 4

        exec1, ver1, exec2, ver2 = chat_invocations
        # Isolated per-lane cwds, distinct from main checkout and from each other
        assert exec1["cwd"] != str(repo.resolve())
        assert exec2["cwd"] != str(repo.resolve())
        assert exec1["cwd"] != exec2["cwd"]
        assert ver1["cwd"] == exec1["cwd"]
        assert ver2["cwd"] == exec2["cwd"]

        # Fresh distinct sessions across lanes and between executor & verifier; no --resume-id
        assert {
            exec1["session_id"],
            ver1["session_id"],
            exec2["session_id"],
            ver2["session_id"],
        } == {
            "kiro-exec-lane1",
            "kiro-verify-lane1",
            "kiro-exec-lane2",
            "kiro-verify-lane2",
        }
        for inv in chat_invocations:
            argv = inv["argv"]
            assert argv[1:7] == [
                "chat",
                "--v3",
                "--no-interactive",
                "--output-format",
                "stream-json",
                "--agent",
            ]
            assert "--resume-id" not in argv
            assert "--dir" not in argv
            assert "--workdir" not in argv
            assert "--trust-all-tools" not in argv
            assert "-a" not in argv
            assert inv["has_api_key"] is True
            assert TEST_API_KEY not in " ".join(argv)

        # Isolated KIRO_HOME per lane and separate verifier KIRO_HOME
        assert exec1["kiro_home"] != exec2["kiro_home"]
        assert ver1["kiro_home"] != exec1["kiro_home"]
        assert ver2["kiro_home"] != exec2["kiro_home"]

        # Verifier excludes fs_write in --trust-tools
        assert "--trust-tools=fs_read,execute_bash" in ver1["argv"]
        assert "--trust-tools=fs_read,execute_bash" in ver2["argv"]
        assert "--trust-tools=fs_read,fs_write,execute_bash" in exec1["argv"]

        # JSONL session logs recorded on attempts
        for item in final_state["queue"]:
            att = item["attempts"][-1]
            assert Path(att["log"]).is_file()
            assert Path(att["verify_log"]).is_file()
            assert att["session_id"] != att["verify_session_id"]

    def test_main_prompt_supports_turn2_audit_verify_only_and_repeatable_add_dir(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        extra_dir_1 = tmp_path / "ext-a"
        extra_dir_2 = tmp_path / "ext-b"
        extra_dir_1.mkdir()
        extra_dir_2.mkdir()

        install = install_fake_kiro_cli(tmp_path / "fake-v3", v3_qualified_scenario())
        reg_path = qualified_v3_registry_path
        install.update_scenario(
            v3_qualified_scenario(
                scripted_turns=[
                    {"session_id": "kiro-prompt-s1", "assistant_text": "Turn 1 done"},
                    {
                        "session_id": "kiro-prompt-s1",
                        "assistant_text": "Turn 2 audit done",
                    },
                    {
                        "session_id": "kiro-prompt-s1",
                        "assistant_text": "Verify-only done",
                    },
                ]
            )
        )

        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            rc = kiro_runner.main_prompt(
                [
                    "Inspect repository status",
                    "--repo",
                    str(repo),
                    "--kiro",
                    str(install.executable),
                    "--add-dir",
                    str(extra_dir_1),
                    "--add-dir",
                    str(extra_dir_2),
                    "--audit",
                    "--quiet",
                ]
            )
        assert rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK

        chat_invocations = [
            inv
            for inv in install.read_invocations()
            if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
        ]
        assert len(chat_invocations) == 2
        turn1, turn2 = chat_invocations
        assert "--resume-id" not in turn1["argv"]
        assert "--resume-id" in turn2["argv"]
        assert turn2["argv"][turn2["argv"].index("--resume-id") + 1] == "kiro-prompt-s1"
        assert "--trust-all-tools" not in turn1["argv"]

        # Verify lane-local agent policy translated repeatable --add-dir without --trust-all-tools
        policy_file = (
            Path(turn1["kiro_home"])
            / "agents"
            / f"{kiro_runner.KIRO_EXECUTOR_AGENT_NAME}.json"
        )
        assert policy_file.is_file()
        policy_data = json.loads(policy_file.read_text(encoding="utf-8"))
        assert policy_data["trustAllTools"] is False
        assert str(extra_dir_1.resolve()) in policy_data["allowedDirectories"]
        assert str(extra_dir_2.resolve()) in policy_data["allowedDirectories"]
        assert TEST_API_KEY not in policy_file.read_text(encoding="utf-8")

        # Invalid --add-dir path refuses fail-closed before launch
        missing_dir = tmp_path / "does-not-exist"
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            bad_rc = kiro_runner.main_prompt(
                [
                    "Should fail",
                    "--repo",
                    str(repo),
                    "--kiro",
                    str(install.executable),
                    "--add-dir",
                    str(missing_dir),
                    "--quiet",
                ]
            )
        assert bad_rc == 2
        assert (
            len(
                [
                    inv
                    for inv in install.read_invocations()
                    if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
                ]
            )
            == 2
        )

        # --verify-only runs audit turn against existing session in same directory
        # (seed the session in the new adhoc run's KIRO_HOME via a clean run check)
        install_vo = install_fake_kiro_cli(
            tmp_path / "fake-v3-vo", v3_qualified_scenario()
        )
        reg_vo_path = qualified_v3_registry_path
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_vo_path), clear=True
        ):
            # Calling --verify-only with an unknown session fails closed (exit != 0) cleanly
            vo_rc = kiro_runner.main_prompt(
                [
                    "--verify-only",
                    "--session",
                    "nonexistent-ses",
                    "--repo",
                    str(repo),
                    "--kiro",
                    str(install_vo.executable),
                    "--quiet",
                ]
            )
        assert vo_rc not in (0, runner_shared.EXIT_PROMPT_TRANSPORT_OK)
        vo_chats = [
            inv
            for inv in install_vo.read_invocations()
            if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
        ]
        assert len(vo_chats) == 1
        assert "--resume-id" in vo_chats[0]["argv"]
        assert (
            vo_chats[0]["argv"][vo_chats[0]["argv"].index("--resume-id") + 1]
            == "nonexistent-ses"
        )


class TestKiroTerminalFailuresAndRecovery:
    """(3) Fail-closed classification of every terminal failure mode, non-finalization, and retry recovery."""

    @pytest.mark.parametrize(
        ("stream_mode", "expected_cls", "expected_nonzero_rc"),
        [
            ("run_error_exit_0", hcr.KIRO_OUTCOME_RUN_ERROR, 1),
            ("run_error_nonzero", hcr.KIRO_OUTCOME_RUN_ERROR, 1),
            ("exit_3_mcp", hcr.KIRO_OUTCOME_MCP_STARTUP_FAILED, 3),
            ("exit_4_agent", hcr.KIRO_OUTCOME_UNAVAILABLE_AGENT_OR_MODE, 4),
            ("nonzero_exit", hcr.KIRO_OUTCOME_NONZERO_EXIT, 1),
            ("malformed_terminal", hcr.KIRO_OUTCOME_MALFORMED_STREAM, 1),
            ("missing_terminal", hcr.KIRO_OUTCOME_MISSING_TERMINAL, 1),
        ],
    )
    def test_terminal_failure_modes_never_finalize_and_preserve_recoverable_lane(
        self,
        tmp_path: Path,
        qualified_v3_registry_path: Path,
        stream_mode: str,
        expected_cls: str,
        expected_nonzero_rc: int,
    ) -> None:
        repo = tmp_path / f"repo-{stream_mode}"
        plan_path = _clone_terminal_failure_repo(repo)

        install = install_fake_kiro_cli(
            tmp_path / f"fake-{stream_mode}", v3_qualified_scenario()
        )
        reg_path = qualified_v3_registry_path

        run_id = f"run-fail-{stream_mode}"
        args = _start_args(
            repo,
            ["kir301"],
            kiro_executable=install.executable,
            run_id=run_id,
            retry_budget=0,
        )

        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            run_dir = kiro_runner.initialize_run(args)

        install.update_scenario(
            v3_qualified_scenario(
                scripted_turns=[
                    {
                        "stream_mode": stream_mode,
                        "session_id": f"kiro-fail-{stream_mode}",
                    }
                ]
            )
        )

        with (
            mock.patch.dict(
                os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
            ),
            mock.patch.object(kiro_runner, "driver_begin", return_value=(0, "ok")),
        ):
            rc = kiro_runner.run_queue(run_dir)

        assert rc != 0
        st = kiro_runner.load_state(run_dir)
        item = st["queue"][0]
        assert item["status"] != "executed"
        assert item["status"] == "failed-safely"
        assert item["last_kiro_classification"]["ok"] is False
        assert item["last_kiro_classification"]["classification"] == expected_cls
        assert (
            item["last_kiro_classification"]["effective_exit_code"]
            == expected_nonzero_rc
        )
        assert item["attempts"][-1]["kiro_classification"] == expected_cls
        assert item["attempts"][-1]["worktree_branch"] == "aw/lane/kir301"
        assert item["attempts"][-1]["worktree"]

        # Plan stays in pending/ (never finalized as executed)
        assert plan_path.is_file()
        assert not list(
            (repo / ".aw" / "records" / "plans" / "executed").glob("*kir301*")
        )

    def test_terminal_failure_with_in_lane_work_preserves_lane_worktree_on_disk(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo-preserve"
        _init_git_repo(repo)
        plan_path = _add_approved_plan(
            repo, id6="kir304", order=1, slug="preserve-dirty-lane"
        )
        install = install_fake_kiro_cli(
            tmp_path / "fake-preserve", v3_qualified_scenario()
        )
        reg_path = qualified_v3_registry_path

        args = _start_args(
            repo,
            ["kir304"],
            kiro_executable=install.executable,
            run_id="run-preserve-lane",
            retry_budget=0,
        )
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            run_dir = kiro_runner.initialize_run(args)

        # Simulate a turn that leaves work in the isolated lane before hitting terminal runError.
        install.update_scenario(
            v3_qualified_scenario(
                scripted_turns=[
                    {"stream_mode": "run_error_exit_0", "session_id": "kiro-pres-1"}
                ]
            )
        )
        real_run_turn = kiro_runner.run_kiro_turn

        def _write_partial_then_fail(*t_args: Any, **t_kwargs: Any) -> Any:
            wd = t_kwargs.get("work_dir")
            if wd:
                partial = Path(wd) / "src" / "wip.txt"
                partial.parent.mkdir(parents=True, exist_ok=True)
                partial.write_text("partial work before runError\n", encoding="utf-8")
            return real_run_turn(*t_args, **t_kwargs)

        with (
            mock.patch.dict(
                os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
            ),
            mock.patch.object(kiro_runner, "driver_begin", return_value=(0, "ok")),
            mock.patch.object(
                kiro_runner, "run_kiro_turn", side_effect=_write_partial_then_fail
            ),
        ):
            rc = kiro_runner.run_queue(run_dir)

        assert rc != 0
        st = kiro_runner.load_state(run_dir)
        item = st["queue"][0]
        assert item["status"] == "failed-safely"
        assert plan_path.is_file()
        lane_wt = Path(item["attempts"][-1]["worktree"])
        assert lane_wt.is_dir()
        assert (lane_wt / "src" / "wip.txt").read_text(encoding="utf-8") == (
            "partial work before runError\n"
        )

    def test_stall_timeout_terminates_reaps_and_preserves_lane(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo-stall"
        _init_git_repo(repo)
        _add_approved_plan(repo, id6="kir302", order=1, slug="stall-test")

        install = install_fake_kiro_cli(
            tmp_path / "fake-stall", v3_qualified_scenario()
        )
        reg_path = qualified_v3_registry_path

        args = _start_args(
            repo, ["kir302"], kiro_executable=install.executable, run_id="run-stall"
        )
        args.stall_timeout = 0.25

        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            run_dir = kiro_runner.initialize_run(args)

        install.update_scenario(
            v3_qualified_scenario(
                scripted_turns=[{"stream_mode": "timeout_hang", "hang_seconds": 10.0}]
            )
        )

        st = kiro_runner.load_state(run_dir)
        item = st["queue"][0]
        prompt_file = run_dir / "prompts" / "stall.md"
        prompt_file.parent.mkdir(parents=True, exist_ok=True)
        prompt_file.write_text("Stall test prompt\n", encoding="utf-8")

        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            with pytest.raises(
                kiro_runner.StallTimeout, match="Kiro child turn stalled"
            ):
                kiro_runner.run_kiro_turn(
                    st,
                    run_dir,
                    item,
                    prompt_file,
                    1,
                    work_dir=str(repo),
                )

    def test_retry_after_run_error_recovers_and_integrates(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo-retry"
        _init_git_repo(repo)
        _add_approved_plan(
            repo,
            id6="kir303",
            order=1,
            slug="retry-recover",
            scope_paths="src/recovered.txt",
        )

        install = install_fake_kiro_cli(
            tmp_path / "fake-retry", v3_qualified_scenario()
        )
        reg_path = qualified_v3_registry_path

        run_id = "run-kiro-retry"
        args = _start_args(
            repo,
            ["kir303"],
            kiro_executable=install.executable,
            run_id=run_id,
            retry_budget=1,
        )
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            run_dir = kiro_runner.initialize_run(args)

        verify_path = str(run_dir / "outcomes" / "01-kir303-verification.json")
        install.update_scenario(
            v3_qualified_scenario(
                scripted_turns=[
                    # Attempt 1 fails closed with exit 0 + runError
                    {"stream_mode": "run_error_exit_0", "session_id": "kiro-retry-1"},
                    # Attempt 2 succeeds in the recovered lane
                    {
                        "session_id": "kiro-retry-2",
                        "write_files": {
                            "src/recovered.txt": "recovered on attempt 2\n",
                            _lane_outcome_relpath(
                                run_id, 1, "kir303", attempt=2
                            ): _executor_outcome_json(run_id, 1, "kir303", "kirotest"),
                        },
                    },
                    # Fresh verifier for attempt 2
                    {
                        "session_id": "kiro-retry-verify",
                        "write_files": {
                            verify_path: _verifier_outcome_json("kir303"),
                        },
                    },
                ]
            )
        )

        def _fake_driver_finalize(
            lane_repo: Path,
            plan_path: Path,
            id6: str,
            actor: str,
            message: str,
            *,
            run_id: str | None = None,
        ) -> tuple[int, str]:
            del plan_path, actor, message, run_id
            subprocess.run(["git", "add", "src"], cwd=lane_repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", f"deliver {id6}"], cwd=lane_repo, check=True
            )
            return 0, "finalized"

        with (
            mock.patch.dict(
                os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
            ),
            mock.patch.object(kiro_runner, "driver_begin", return_value=(0, "ok")),
            mock.patch.object(
                kiro_runner, "driver_finalize", side_effect=_fake_driver_finalize
            ),
            mock.patch.object(
                kiro_runner,
                "run_suite_check",
                return_value=runner_shared.SuiteCheckResult(
                    True, 0, "1 passed", "1 passed", "", 1.0, 0.1
                ),
            ),
        ):
            rc = kiro_runner.run_queue(run_dir)

        assert rc == 0
        st = kiro_runner.load_state(run_dir)
        assert st["queue"][0]["status"] == "executed"
        assert len(st["queue"][0]["attempts"]) == 2
        assert (repo / "src" / "recovered.txt").read_text(
            encoding="utf-8"
        ) == "recovered on attempt 2\n"


class TestKiroContainmentSessionSecurityAndRedaction:
    """(4) Cross-worktree session refusal, verifier policy, secret redaction, KIRO_HOME auth, and sandbox refusals."""

    @pytest.mark.core
    def test_cross_worktree_resume_id_refused_before_launch(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        wt_a = tmp_path / "wt-a"
        wt_b = tmp_path / "wt-b"
        wt_a.mkdir()
        wt_b.mkdir()

        install = install_fake_kiro_cli(tmp_path / "fake-v3", v3_qualified_scenario())
        reg_path = qualified_v3_registry_path

        run_dir = tmp_path / "run"
        (run_dir / "logs").mkdir(parents=True)
        prompt_file = tmp_path / "prompt.md"
        prompt_file.write_text("Follow up turn\n", encoding="utf-8")

        state: dict[str, Any] = {
            "run_id": "run-xwt",
            "repo": str(repo),
            "kiro_session_worktrees": {"kiro-ses-wt-a": str(wt_a.resolve())},
            "options": {
                "kiro_executable": str(install.executable),
                "output_mode": "quiet",
            },
            "queue": [],
        }
        item = {
            "id6": "kir401",
            "setid": "kirotest",
            "position": 1,
            "action": "execute",
        }

        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            with pytest.raises(
                kiro_runner.DriverError, match="cross-worktree Kiro --resume-id reuse"
            ):
                kiro_runner.run_kiro_turn(
                    state,
                    run_dir,
                    item,
                    prompt_file,
                    1,
                    session_id="kiro-ses-wt-a",
                    work_dir=str(wt_b),
                )

        # Subprocess was NEVER launched
        chat_invs = [
            inv
            for inv in install.read_invocations()
            if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
        ]
        assert chat_invs == []

    def test_verifier_refuses_inherited_session_and_excludes_mutating_tools(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        install = install_fake_kiro_cli(tmp_path / "fake-v3", v3_qualified_scenario())
        reg_path = qualified_v3_registry_path

        run_dir = tmp_path / "run"
        (run_dir / "logs").mkdir(parents=True)
        prompt_file = tmp_path / "verify.md"
        prompt_file.write_text("Verify changes\n", encoding="utf-8")
        state: dict[str, Any] = {
            "run_id": "run-ver-guard",
            "repo": str(repo),
            "options": {
                "kiro_executable": str(install.executable),
                "output_mode": "quiet",
            },
            "queue": [],
        }
        item = {
            "id6": "kir402",
            "setid": "kirotest",
            "position": 1,
            "action": "execute",
        }

        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            with pytest.raises(kiro_runner.DriverError, match="fresh session"):
                kiro_runner.run_kiro_turn(
                    state,
                    run_dir,
                    item,
                    prompt_file,
                    1,
                    session_id="exec-ses-1",
                    is_verifier=True,
                    work_dir=str(repo),
                )

            rc, _sid, _log, argv = kiro_runner.run_kiro_turn(
                state,
                run_dir,
                item,
                prompt_file,
                1,
                session_id=None,
                fresh_session=True,
                is_verifier=True,
                work_dir=str(repo),
            )
        assert rc == 0
        assert "--resume-id" not in argv
        assert "--trust-all-tools" not in argv
        assert "--trust-tools=fs_read,execute_bash" in argv

        ver_invs = [
            inv
            for inv in install.read_invocations()
            if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
        ]
        assert len(ver_invs) == 1
        ver_policy = (
            Path(ver_invs[0]["kiro_home"])
            / "agents"
            / f"{kiro_runner.KIRO_VERIFIER_AGENT_NAME}.json"
        )
        policy_doc = json.loads(ver_policy.read_text(encoding="utf-8"))
        assert policy_doc["trustAllTools"] is False
        assert policy_doc["allowRepositoryMutations"] is False
        assert "fs_write" in policy_doc["deniedTools"]
        assert "fs_write" not in policy_doc["allowedTools"]

    def test_injected_kiro_api_key_redacted_across_logs_state_events_and_policy(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        secret_val = "kiro-super-secret-value-xyz-987654321"

        install = install_fake_kiro_cli(
            tmp_path / "fake-redact",
            v3_qualified_scenario(echo_secret_env="KIRO_API_KEY"),
        )
        _reg, reg_path = _qualify_fake_kiro(tmp_path, install, api_key=secret_val)
        install.update_scenario(
            v3_qualified_scenario(
                echo_secret_env="KIRO_API_KEY",
                scripted_turns=[
                    {
                        "session_id": "kiro-redact-ses",
                        "stream_mode": "run_error_exit_0",
                    }
                ],
            )
        )

        run_dir = tmp_path / "run-redact"
        (run_dir / "logs").mkdir(parents=True)
        prompt_file = tmp_path / "prompt.md"
        prompt_file.write_text("Run turn\n", encoding="utf-8")
        state: dict[str, Any] = {
            "run_id": "run-redact",
            "repo": str(repo),
            "options": {
                "kiro_executable": str(install.executable),
                "output_mode": "quiet",
            },
            "queue": [
                {
                    "id6": "kir403",
                    "setid": "kirotest",
                    "position": 1,
                    "order": 1,
                    "action": "execute",
                    "status": "running",
                    "attempts": [{"number": 1}],
                }
            ],
        }
        item = state["queue"][0]

        with mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=reg_path, api_key=secret_val),
            clear=True,
        ):
            rc, _sid, log_path, argv = kiro_runner.run_kiro_turn(
                state,
                run_dir,
                item,
                prompt_file,
                1,
                work_dir=str(repo),
            )
            kiro_runner.save_state(run_dir, state)

        assert rc != 0
        assert secret_val not in " ".join(argv)
        assert item["last_kiro_classification"]["was_redacted"] is True

        # Check every artifact on disk under run_dir and lane scratch for zero secret leaks
        scratch_dir = repo / kiro_runner.LANE_SCRATCH_SUBDIR / "run-redact" / "kir403"
        for root_to_scan in (run_dir, scratch_dir):
            for p in root_to_scan.rglob("*"):
                if p.is_file():
                    content = p.read_text(encoding="utf-8", errors="replace")
                    assert secret_val not in content, f"Secret leaked into {p}"

        log_text = log_path.read_text(encoding="utf-8")
        assert "[REDACTED]" in log_text
        stderr_log = log_path.with_suffix(".stderr.log")
        assert stderr_log.is_file()
        assert "[REDACTED]" in stderr_log.read_text(encoding="utf-8")

    def test_missing_kiro_api_key_or_unqualified_kiro_home_auth_refuses_fail_closed(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        _add_approved_plan(repo, id6="kir404", order=1, slug="no-api-key")

        install = install_fake_kiro_cli(tmp_path / "fake-v3", v3_qualified_scenario())
        reg, reg_path = _qualify_fake_kiro(tmp_path, install)

        # Case A: KIRO_API_KEY missing in environment -> refuses before run creation & before launch
        args = _start_args(repo, ["kir404"], kiro_executable=install.executable)
        with mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=reg_path, api_key=None),
            clear=True,
        ):
            with pytest.raises(kiro_runner.DriverError, match="KIRO_API_KEY"):
                kiro_runner.initialize_run(args)

        # Case B: Qualification registry missing kiro_isolated_kiro_home_auth -> refuses fail-closed
        partial_reg = hcr.HostCapabilityRegistry()
        for rec in reg.list_records(host="kiro"):
            if rec.feature != hcr.KIRO_CAP_ISOLATED_KIRO_HOME_AUTH:
                partial_reg.register_record(rec)
        partial_path = tmp_path / "partial-reg.json"
        partial_reg.save_to_json(partial_path)

        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=partial_path), clear=True
        ):
            with pytest.raises(kiro_runner.DriverError, match="RUN-HOST-CAPABILITY"):
                kiro_runner.initialize_run(args)

        # Zero chat turns launched in either failure mode
        assert [
            inv
            for inv in install.read_invocations()
            if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
        ] == []

    def test_unavailable_kiro_sandbox_and_unavailable_hardened_profile_refuse_fail_closed(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        _add_approved_plan(repo, id6="kir405", order=1, slug="sandbox-refuse")

        install = install_fake_kiro_cli(
            tmp_path / "fake-nosb",
            v3_qualified_scenario(supports_sandbox=False, sandbox_enforcing=False),
        )
        # Qualify without sandbox (required caps pass, kiro_sandbox remains unverified)
        _reg, reg_path = _qualify_fake_kiro(tmp_path, install, probe_sandbox=False)

        # Case A: Requesting --sandbox without kiro_sandbox qualification refuses before launch
        args_sb = _start_args(
            repo, ["kir405"], kiro_executable=install.executable, sandbox=True
        )
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            with pytest.raises(kiro_runner.DriverError, match="kiro_sandbox"):
                kiro_runner.initialize_run(args_sb)

        # Case B: Requesting --sandbox + --add-dir refuses fail-closed
        extra_dir = tmp_path / "ext"
        extra_dir.mkdir()
        args_combo = _start_args(
            repo,
            ["kir405"],
            kiro_executable=install.executable,
            sandbox=True,
            add_dirs=[str(extra_dir)],
        )
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            with pytest.raises(kiro_runner.DriverError, match="--sandbox"):
                kiro_runner.initialize_run(args_combo)

        # Case C: Requesting hardened OS execution_profile when supports_os_sandbox=False refuses fail-closed
        run_dir = tmp_path / "run-hard"
        (run_dir / "logs").mkdir(parents=True)
        prompt_file = tmp_path / "prompt.md"
        prompt_file.write_text("Hardened check\n", encoding="utf-8")
        no_os_sandbox_caps = hsp.HostSandboxCapabilities(
            platform="darwin",
            supports_os_sandbox=False,
            supports_kiro_v3_contract=True,
            supports_fresh_verifier_session=True,
        )
        state: dict[str, Any] = {
            "run_id": "run-hard",
            "repo": str(repo),
            "host_capabilities": {
                "host": "kiro",
                "observed_at": "2026-12-06T00:00:00Z",
                "descriptor": no_os_sandbox_caps.to_dict(),
            },
            "options": {
                "kiro_executable": str(install.executable),
                "execution_profile": "hardened",
                "output_mode": "quiet",
            },
            "queue": [],
        }
        item = {
            "id6": "kir405",
            "setid": "kirotest",
            "position": 1,
            "action": "execute",
        }
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            with pytest.raises(hsp.HardModeUnavailableError):
                kiro_runner.run_kiro_turn(
                    state,
                    run_dir,
                    item,
                    prompt_file,
                    1,
                    work_dir=str(repo),
                )

        # Case D: Hardened OS execution_profile + --add-dir refuses with SandboxProfileError
        os_sandbox_caps = hsp.HostSandboxCapabilities(
            platform="linux",
            supports_os_sandbox=True,
            sandbox_mechanism="landlock",
            supports_kiro_v3_contract=True,
            supports_fresh_verifier_session=True,
        )
        state_combo = {
            **state,
            "host_capabilities": {
                "host": "kiro",
                "observed_at": "2026-12-06T00:00:00Z",
                "descriptor": os_sandbox_caps.to_dict(),
            },
            "options": {
                "kiro_executable": str(install.executable),
                "execution_profile": "hardened",
                "add_dirs": [str(extra_dir)],
                "output_mode": "quiet",
            },
        }
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=reg_path), clear=True
        ):
            with pytest.raises(hsp.SandboxProfileError, match="--add-dir"):
                kiro_runner.run_kiro_turn(
                    state_combo,
                    run_dir,
                    item,
                    prompt_file,
                    1,
                    work_dir=str(repo),
                )

        # Zero chat subprocesses launched across all four refusals
        assert [
            inv
            for inv in install.read_invocations()
            if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
        ] == []

    def test_verifier_terminal_run_error_refuses_finalization_and_preserves_lane(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo-ver-err"
        _init_git_repo(repo)
        plan_path = _add_approved_plan(
            repo,
            id6="kir406",
            order=1,
            slug="verifier-run-error",
            scope_paths="src/v.txt",
        )
        install = install_fake_kiro_cli(
            tmp_path / "fake-ver-err", v3_qualified_scenario()
        )
        run_id = "run-ver-err"
        args = _start_args(
            repo,
            ["kir406"],
            kiro_executable=install.executable,
            run_id=run_id,
            retry_budget=0,
        )
        with mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=qualified_v3_registry_path),
            clear=True,
        ):
            run_dir = kiro_runner.initialize_run(args)

        install.update_scenario(
            v3_qualified_scenario(
                scripted_turns=[
                    {
                        "session_id": "kiro-ver-exec-1",
                        "write_files": {
                            "src/v.txt": "implemented\n",
                            _lane_outcome_relpath(
                                run_id, 1, "kir406"
                            ): _executor_outcome_json(run_id, 1, "kir406", "kirotest"),
                        },
                    },
                    {
                        "session_id": "kiro-ver-fail-1",
                        "stream_mode": "run_error_exit_0",
                    },
                ]
            )
        )
        with (
            mock.patch.dict(
                os.environ,
                _clean_kiro_env(registry_path=qualified_v3_registry_path),
                clear=True,
            ),
            mock.patch.object(kiro_runner, "driver_begin", return_value=(0, "ok")),
        ):
            rc = kiro_runner.run_queue(run_dir)

        assert rc != 0
        st = kiro_runner.load_state(run_dir)
        item = st["queue"][0]
        assert item["status"] != "executed"
        assert plan_path.is_file()
        preserved_wt = (
            item.get("preserved_worktree") or item["attempts"][-1]["worktree"]
        )
        assert preserved_wt and Path(preserved_wt).is_dir()

    @pytest.mark.core
    def test_parser_subcommands_parse_all_kiro_cli_verbs(self) -> None:
        parser = kiro_runner.build_parser()
        for subcmd in (
            "start",
            "resume",
            "status",
            "report",
            "stop",
            "integrate",
            "audit",
        ):
            if subcmd == "start":
                ns = parser.parse_args(["start", "all"])
            elif subcmd == "stop":
                ns = parser.parse_args(["stop", "run-demo", "--after-call"])
            elif subcmd in ("resume", "status", "report"):
                ns = parser.parse_args([subcmd, "run-demo"])
            elif subcmd == "integrate":
                ns = parser.parse_args(["integrate", "kir001"])
            else:
                ns = parser.parse_args(["audit", "kir001"])
            assert ns.command == subcmd

    def test_stop_and_interruption_helpers_reconcile_and_requeue(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo-ctrl"
        _init_git_repo(repo)
        _add_approved_plan(repo, id6="kir407", order=1, slug="ctrl-helpers")
        install = install_fake_kiro_cli(tmp_path / "fake-ctrl", v3_qualified_scenario())
        args = _start_args(
            repo,
            ["kir407"],
            kiro_executable=install.executable,
            run_id="run-ctrl",
        )
        with mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=qualified_v3_registry_path),
            clear=True,
        ):
            run_dir = kiro_runner.initialize_run(args)

        # Out-of-band stop records a durable stop request against a live locked run without launching Kiro
        stop_args = kiro_runner.build_parser().parse_args(
            ["stop", "run-ctrl", "--repo", str(repo), "--after-call"]
        )
        with kiro_runner.locked_run(run_dir):
            assert kiro_runner.handle_stop_command(stop_args) == 0

        # Interrupt reconciliation and requeue round-trip cleanly
        st = kiro_runner.load_state(run_dir)
        st["queue"][0]["status"] = "running"
        kiro_runner.save_state(run_dir, st)
        kiro_runner.reconcile_interrupted(run_dir, st)
        assert st["queue"][0]["status"] == "interrupted"
        requeued = kiro_runner.requeue_interrupted(run_dir, st)
        assert requeued == ["kir407"]
        assert st["queue"][0]["status"] == "queued"

    @pytest.mark.core
    def test_main_prompt_refuses_bare_continue_fail_closed(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo-cont"
        _init_git_repo(repo)
        install = install_fake_kiro_cli(tmp_path / "fake-cont", v3_qualified_scenario())

        with mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=qualified_v3_registry_path),
            clear=True,
        ):
            rc1 = kiro_runner.main_prompt(
                [
                    "Follow up",
                    "--continue",
                    "--repo",
                    str(repo),
                    "--kiro",
                    str(install.executable),
                    "--quiet",
                ]
            )
            rc2 = kiro_runner.main_prompt(
                [
                    "--verify-only",
                    "--continue",
                    "--repo",
                    str(repo),
                    "--kiro",
                    str(install.executable),
                    "--quiet",
                ]
            )
        assert rc1 == 2
        assert rc2 == 2
        assert [
            inv
            for inv in install.read_invocations()
            if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
        ] == []

    def test_handle_audit_command_refuses_unqualified_kiro_before_creating_run_or_worktree(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo-audit-refuse"
        _init_git_repo(repo)
        _add_approved_plan(repo, id6="kir408", order=1, slug="audit-refuse")
        v2_install = install_fake_kiro_cli(
            tmp_path / "fake-v2-audit", v2_local_2_21_0_scenario()
        )
        parser = kiro_runner.build_parser()
        args = parser.parse_args(["audit", "kir408", "--repo", str(repo)])
        setattr(args, "kiro_executable", str(v2_install.executable))

        runs_root = repo / ".aw" / "state" / "runs"
        worktrees_dir = repo / ".aw" / "worktrees"
        with mock.patch.dict(
            os.environ, _clean_kiro_env(registry_path=None), clear=True
        ):
            with pytest.raises(kiro_runner.DriverError, match="RUN-HOST-CAPABILITY"):
                kiro_runner.handle_audit_command(args)

        assert not runs_root.exists() or not list(runs_root.iterdir())
        assert not worktrees_dir.exists() or not list(worktrees_dir.iterdir())

    def test_secondary_boundary_redaction_scrubs_non_kiro_secret_patterns(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo-sec-redact"
        _init_git_repo(repo)
        # GitHub PAT format caught by canonical scan_secrets.RULES, outside _DEFAULT_KIRO_SECRET_PATTERNS.
        gh_pat = "ghp_" + "AbCdEf0123456789GhIjKlMnOpQrStUvWxYz"

        install = install_fake_kiro_cli(
            tmp_path / "fake-pat",
            v3_qualified_scenario(
                echo_secret_literal=gh_pat,
                scripted_turns=[{"session_id": "kiro-pat-ses"}],
            ),
        )
        run_dir = tmp_path / "run-pat"
        (run_dir / "logs").mkdir(parents=True)
        prompt_file = tmp_path / "prompt.md"
        prompt_file.write_text("Run turn\n", encoding="utf-8")
        state: dict[str, Any] = {
            "run_id": "run-pat",
            "repo": str(repo),
            "options": {
                "kiro_executable": str(install.executable),
                "output_mode": "quiet",
            },
            "queue": [
                {
                    "id6": "kir409",
                    "setid": "kirotest",
                    "position": 1,
                    "order": 1,
                    "action": "execute",
                    "status": "running",
                    "attempts": [{"number": 1}],
                }
            ],
        }
        item = state["queue"][0]

        with mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=qualified_v3_registry_path),
            clear=True,
        ):
            rc, sid, log_path, _argv = kiro_runner.run_kiro_turn(
                state,
                run_dir,
                item,
                prompt_file,
                1,
                work_dir=str(repo),
            )
            kiro_runner.save_state(run_dir, state)

        assert rc == 0
        assert sid == "kiro-pat-ses"
        assert item["last_kiro_classification"]["was_redacted"] is True
        for p in run_dir.rglob("*"):
            if p.is_file():
                assert gh_pat not in p.read_text(
                    encoding="utf-8", errors="replace"
                ), f"Secret leaked into {p}"
        assert "[REDACTED]" in log_path.read_text(encoding="utf-8")
        stderr_log = log_path.with_suffix(".stderr.log")
        assert stderr_log.is_file()
        assert "[REDACTED]" in stderr_log.read_text(encoding="utf-8")

    @pytest.mark.core
    def test_validate_resume_worktree_checks_attempt_worktree_and_invalidated_session(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo-att-wt"
        _init_git_repo(repo)
        wt_a = tmp_path / "wt-a"
        wt_b = tmp_path / "wt-b"
        wt_a.mkdir()
        wt_b.mkdir()

        install = install_fake_kiro_cli(tmp_path / "fake-att", v3_qualified_scenario())
        run_dir = tmp_path / "run-att"
        (run_dir / "logs").mkdir(parents=True)
        prompt_file = tmp_path / "prompt.md"
        prompt_file.write_text("Resume turn\n", encoding="utf-8")

        item = {
            "id6": "kir410",
            "setid": "kirotest",
            "position": 1,
            "action": "execute",
        }
        state_att_wt: dict[str, Any] = {
            "run_id": "run-att",
            "repo": str(repo),
            "options": {
                "kiro_executable": str(install.executable),
                "output_mode": "quiet",
            },
            "queue": [
                {
                    "id6": "kir410",
                    "attempts": [
                        {"number": 1, "session_id": "ses-att-a", "worktree": str(wt_a)}
                    ],
                }
            ],
        }
        state_invalidated: dict[str, Any] = {
            "run_id": "run-att",
            "repo": str(repo),
            "options": {
                "kiro_executable": str(install.executable),
                "output_mode": "quiet",
            },
            "queue": [
                {
                    "id6": "kir410",
                    "attempts": [
                        {
                            "number": 1,
                            "session_id": "ses-old-host",
                            "worktree": str(wt_a),
                            "session_invalidated_by_switch": True,
                        }
                    ],
                }
            ],
        }

        with mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=qualified_v3_registry_path),
            clear=True,
        ):
            with pytest.raises(
                kiro_runner.DriverError, match="cross-worktree Kiro --resume-id reuse"
            ):
                kiro_runner.run_kiro_turn(
                    state_att_wt,
                    run_dir,
                    item,
                    prompt_file,
                    2,
                    session_id="ses-att-a",
                    work_dir=str(wt_b),
                )
            with pytest.raises(
                kiro_runner.DriverError, match="invalidated by a host or model switch"
            ):
                kiro_runner.run_kiro_turn(
                    state_invalidated,
                    run_dir,
                    item,
                    prompt_file,
                    2,
                    session_id="ses-old-host",
                    work_dir=str(wt_a),
                )

        assert [
            inv
            for inv in install.read_invocations()
            if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
        ] == []

    def test_resume_applies_model_effort_and_cross_host_capability_refresh(
        self, tmp_path: Path, qualified_v3_registry_path: Path
    ) -> None:
        repo = tmp_path / "repo-res-opts"
        _init_git_repo(repo)
        _add_approved_plan(
            repo, id6="kir411", order=1, slug="resume-opts", scope_paths="src/r.txt"
        )
        install = install_fake_kiro_cli(tmp_path / "fake-res", v3_qualified_scenario())

        run_id = "run-res-opts"
        args = _start_args(
            repo,
            ["kir411"],
            kiro_executable=install.executable,
            run_id=run_id,
            no_verify=True,
        )
        with mock.patch.dict(
            os.environ,
            _clean_kiro_env(registry_path=qualified_v3_registry_path),
            clear=True,
        ):
            run_dir = kiro_runner.initialize_run(args)

        # Simulate a prior agy-originated state (stale explicit_model & non-Kiro host_capabilities)
        st = kiro_runner.load_state(run_dir)
        st["driver"]["id"] = "agy_runipd"
        st["options"]["model"] = "gemini-old"
        st["options"]["explicit_model"] = "gemini-old"
        st["host_capabilities"] = {
            "host": "antigravity",
            "observed_at": "2026-12-06T00:00:00Z",
            "descriptor": hsp.HostSandboxCapabilities(
                platform="linux",
                supports_fresh_verifier_session=True,
                supports_kiro_v3_contract=False,
            ).to_dict(),
        }
        st["kiro_session_worktrees"] = {"stale-ses": str(tmp_path / "stale-wt")}
        kiro_runner.save_state(run_dir, st)

        install.update_scenario(
            v3_qualified_scenario(
                scripted_turns=[
                    {
                        "session_id": "kiro-resumed-1",
                        "write_files": {
                            "src/r.txt": "resumed\n",
                            _lane_outcome_relpath(
                                run_id, 1, "kir411"
                            ): _executor_outcome_json(run_id, 1, "kir411", "kirotest"),
                        },
                    }
                ]
            )
        )

        def _fake_driver_finalize(
            lane_repo: Path,
            plan_path: Path,
            id6: str,
            actor: str,
            message: str,
            *,
            run_id: str | None = None,
        ) -> tuple[int, str]:
            del plan_path, actor, message, run_id
            subprocess.run(["git", "add", "src"], cwd=lane_repo, check=True)
            subprocess.run(
                ["git", "commit", "-qm", f"deliver {id6}"], cwd=lane_repo, check=True
            )
            return 0, "finalized"

        with (
            mock.patch.dict(
                os.environ,
                _clean_kiro_env(registry_path=qualified_v3_registry_path),
                clear=True,
            ),
            mock.patch.object(kiro_runner, "driver_begin", return_value=(0, "ok")),
            mock.patch.object(
                kiro_runner, "driver_finalize", side_effect=_fake_driver_finalize
            ),
            mock.patch.object(
                kiro_runner,
                "run_suite_check",
                return_value=runner_shared.SuiteCheckResult(
                    True, 0, "1 passed", "1 passed", "", 1.0, 0.1
                ),
            ),
        ):
            rc = kiro_runner.main(
                [
                    "resume",
                    run_id,
                    "--repo",
                    str(repo),
                    "--kiro",
                    str(install.executable),
                    "--model",
                    "kiro-sonnet-v3",
                    "--effort",
                    "high",
                    "--quiet",
                ]
            )

        assert rc == 0
        final_st = kiro_runner.load_state(run_dir)
        assert final_st["queue"][0]["status"] == "executed"
        assert final_st["host_capabilities"]["host"] == "kiro"
        assert (
            final_st["host_capabilities"]["descriptor"]["supports_kiro_v3_contract"]
            is True
        )
        assert "stale-ses" not in final_st["kiro_session_worktrees"]

        chat_invs = [
            inv
            for inv in install.read_invocations()
            if len(inv["argv"]) > 1 and inv["argv"][1] == "chat"
        ]
        assert len(chat_invs) == 1
        argv = chat_invs[0]["argv"]
        assert "--model" in argv and argv[argv.index("--model") + 1] == "kiro-sonnet-v3"
        assert "--effort" in argv and argv[argv.index("--effort") + 1] == "high"
        assert "gemini-old" not in argv
