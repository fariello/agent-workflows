"""Offline behavioral end-to-end tests for the Codex CLI queue and prompt driver (IPD 17tux-bos32).

Covers IPD `17tux-bos32` E-01..E-05 strictly via observable behavior and outcomes
(`GUIDING_PRINCIPLES.md` P16; zero source-text or AST pins, zero live or paid API calls),
driving the reusable offline fixture `tests/fake_codex_cli.py` from child `74pig-kuh18`.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterator
from unittest import mock

import pytest

from agent_workflows import (
    host_capability_registry as hcr,
    host_sandbox_profile as hsp,
    render_stream,
    runner_profiles,
    runner_shared,
)
from agent_workflows.runners import codex as codex_runner
from tests import support
from tests.fake_codex_cli import (
    codex_qualified_scenario,
    install_fake_codex_cli,
)
from tests.record_builder import RecordBuilder
from tests.support import (
    clone_template_git_repo,
    inproc_pinned_cli,
    register_process_tempdir,
)

# Core marks are applied per test: fast host-label, parser, profile, event-rendering,
# capability/hardened-profile refusal, and redaction invariants stay in `core`, while
# multi-lane fake-codex end-to-end, fault-mode matrices, and stall-timeout tests remain
# in the thorough tier.


def _synthetic_openai_key(tag: str) -> str:
    """Build a synthetic OpenAI API key at runtime so no key literal sits in source."""
    return "-".join(("sk", "proj", "codex", "runner", tag))


def _synthetic_codex_token(tag: str) -> str:
    """Build a synthetic Codex access token at runtime so no token literal sits in source."""
    return "_".join(("codex", "access", "runner", tag))


_CODEX_BASE_REPO_TEMPLATE: Path | None = None
_CODEX_CDX302_REPO_TEMPLATE: Path | None = None
_ORIG_DETECT_HOST_CAPABILITIES = hsp.detect_host_capabilities
_WORKER_HOST_CAPABILITIES_CACHE: dict[
    tuple[str, str | None], hsp.HostSandboxCapabilities
] = {}


def _reset_codex_base_repo_template() -> None:
    global _CODEX_BASE_REPO_TEMPLATE
    _CODEX_BASE_REPO_TEMPLATE = None


def _reset_codex_cdx302_repo_template() -> None:
    global _CODEX_CDX302_REPO_TEMPLATE
    _CODEX_CDX302_REPO_TEMPLATE = None


def _cached_detect_host_capabilities(
    host: str,
    platform_name: str | None = None,
    *,
    kiro_registry: Any = None,
    kiro_version_runner: Any = None,
    now: Any = None,
) -> hsp.HostSandboxCapabilities:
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
    return hsp.HostSandboxCapabilities.from_dict(cached.to_dict())


@contextlib.contextmanager
def _codex_inproc_and_cached_caps() -> Iterator[None]:
    """Enable inproc_pinned_cli, skip suite baseline, and memoize host capability probes."""
    with (
        inproc_pinned_cli(),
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
        mock.patch.object(
            hsp,
            "detect_host_capabilities",
            _cached_detect_host_capabilities,
        ),
        mock.patch.object(
            codex_runner,
            "detect_host_capabilities",
            _cached_detect_host_capabilities,
        ),
    ):
        yield


def _get_codex_base_repo_template() -> Path:
    """Build one per-worker committed base git repo template on `clone_template_git_repo`."""
    global _CODEX_BASE_REPO_TEMPLATE
    if (
        _CODEX_BASE_REPO_TEMPLATE is not None
        and (_CODEX_BASE_REPO_TEMPLATE / ".git").is_dir()
    ):
        return _CODEX_BASE_REPO_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-codex-base-tpl-"))
    register_process_tempdir(tmp_root, reset=_reset_codex_base_repo_template)
    tpl = clone_template_git_repo(tmp_root / "repo", with_commit=False, branch="main")
    (tpl / ".gitignore").write_text(
        ".aw/state/\n.aw/runs/\n.aw/worktrees/\n", encoding="utf-8"
    )
    c_env = support.clean_git_env()
    subprocess.run(["git", "add", ".gitignore"], cwd=tpl, env=c_env, check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=tpl, env=c_env, check=True)
    _CODEX_BASE_REPO_TEMPLATE = tpl
    return tpl


def _init_git_repo(repo_root: Path) -> None:
    tpl = _get_codex_base_repo_template()
    repo_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        repo_root,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )


def _clone_cdx302_plan_repo(repo_root: Path) -> None:
    """Clone a worker-cached committed repo pre-populated with approved plan `cdx302`."""
    global _CODEX_CDX302_REPO_TEMPLATE
    if (
        _CODEX_CDX302_REPO_TEMPLATE is None
        or not (_CODEX_CDX302_REPO_TEMPLATE / ".git").is_dir()
    ):
        tmp_root = Path(tempfile.mkdtemp(prefix="aw-codex-cdx302-tpl-"))
        register_process_tempdir(tmp_root, reset=_reset_codex_cdx302_repo_template)
        tpl = tmp_root / "repo"
        _init_git_repo(tpl)
        _add_approved_plan(tpl, id6="cdx302", order=1, slug="fault-mode")
        _CODEX_CDX302_REPO_TEMPLATE = tpl

    repo_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        _CODEX_CDX302_REPO_TEMPLATE,
        repo_root,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )


def _add_approved_plan(
    repo_root: Path,
    *,
    id6: str,
    order: int,
    slug: str,
    setid: str = "codextest",
    scope_paths: str = "src/demo.txt",
    status: str = "approved",
) -> Path:
    plan_path = Path(
        RecordBuilder(repo_root).plan(
            id6=id6,
            title=f"Codex test plan {id6}",
            slug=slug,
            when="2026-12-08",
            plan_role="child",
            set=setid,
            order=order,
            status=status,
            approval=(
                "2026-12-08, recorded via aw ipd set: status set to approved"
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
                "## Goal\nCreate a demo deliverable in an isolated Codex lane.\n\n"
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


def _clean_codex_env(
    *,
    home: Path | None = None,
    codex_home: Path | None = None,
    extra: dict[str, str] | None = None,
) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if k
        not in (
            "AW_EXECUTION_ROLE",
            "AW_RUN_ID",
            "AW_ITEM_ID6",
            "AW_CONFIG_DIR",
            "OPENAI_API_KEY",
            "CODEX_ACCESS_TOKEN",
        )
    }
    if home is not None:
        env["HOME"] = str(home)
    if codex_home is not None:
        env["CODEX_HOME"] = str(codex_home)
    if extra:
        env.update(extra)
    return env


def _start_args(
    repo: Path,
    selectors: list[str],
    *,
    codex_executable: Path | str,
    run_id: str,
    extra_flags: list[str] | None = None,
) -> argparse.Namespace:
    parser = codex_runner.build_parser()
    argv = [
        "start",
        *selectors,
        "--repo",
        str(repo),
        "--codex",
        str(codex_executable),
        "--run-id",
        run_id,
        *(extra_flags or []),
    ]
    return parser.parse_args(argv)


def _lane_outcome_relpath(
    run_id: str, position: int, id6: str, attempt: int = 1
) -> str:
    return (
        f".aw/state/lane-submissions/{run_id}/"
        f"{position:02d}-{id6}/attempt-{attempt}/outcomes/{position:02d}-{id6}.json"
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
            "summary": f"Executed {id6} cleanly in offline Codex test lane.",
            "starting_head": "0" * 40,
            "ending_head": "1" * 40,
            "commits": [],
            "files_changed": [],
            "tests": [{"command": "python3 -m pytest", "exit_code": 0}],
            "decision_ids": [],
            "deferred_question_ids": [],
            "incomplete_requirements": [],
            "defect_report": {"state": "none-found", "findings": []},
            "partial_work_location": None,
            "recommended_next_action": "none",
            "pushed": False,
        },
        indent=2,
    )


def _verifier_outcome_json(id6: str) -> str:
    return json.dumps(
        {
            "verdict": "VERIFIED",
            "disposition": "verified",
            "summary": f"Verified {id6} independently in a fresh read-only Codex session.",
            "tests_run": [
                {
                    "command": "python3 -m pytest",
                    "exit_code": 0,
                    "output": "1 passed",
                }
            ],
            "corrections_made": [],
        },
        indent=2,
    )


@contextlib.contextmanager
def _temp_codex_registry_entry() -> Iterator[None]:
    """Temporarily register `"codex"` in `runner_profiles.RUNNER_REGISTRY` and restore in `finally:`."""
    had_prev = "codex" in runner_profiles.RUNNER_REGISTRY
    prev_val = runner_profiles.RUNNER_REGISTRY.get("codex")
    runner_profiles.RUNNER_REGISTRY["codex"] = runner_profiles.RunnerSpec(
        name="codex",
        aliases=("openai-codex",),
        supports_variant=False,
        supports_agent=False,
        supports_effort=True,
        validate_default=True,
    )
    try:
        yield
    finally:
        if had_prev and prev_val is not None:
            runner_profiles.RUNNER_REGISTRY["codex"] = prev_val
        else:
            runner_profiles.RUNNER_REGISTRY.pop("codex", None)


class TestCodexHostLabelsParserAndProfileResolution:
    """(1) Local CODEX_HOST_LABELS, CLI parity, driver_begin/finalize, and profile resolution."""

    @pytest.mark.core
    def test_codex_host_labels_defines_all_11_required_fields_locally(self) -> None:
        labels = codex_runner.CODEX_HOST_LABELS
        assert isinstance(labels, runner_shared.HostLabels)
        assert labels.id == "codex_runipd"
        assert labels.command == "aw codex run"
        assert labels.review_command == "aw codex review"
        assert labels.argv_tokens == ("codex",)
        assert labels.argv_subcommands == ("run", "runipd")
        assert labels.product == "Codex"
        assert labels.report_title == "# Codex IPD Driver Execution Report:"
        assert labels.shell_tool == "command_execution"
        assert labels.emits_launch_identity is True
        assert labels.full_auto_actor == "aw codex run --full-auto"
        assert (
            "aw codex runipd resume --repo <repo> --retry-incomplete <run-id>"
            in labels.dependency_block_recovery
        )
        # Promoted to runner_shared.py by child 44zay-yeh26.
        assert runner_shared.CODEX_HOST_LABELS is labels
        assert runner_shared.host_labels_for_driver_id("codex_runipd") is labels

    @pytest.mark.core
    def test_parser_subcommands_flags_and_host_queue_binding_parity(
        self, tmp_path: Path
    ) -> None:
        parser = codex_runner.build_parser()
        extra_a = tmp_path / "extra-a"
        extra_b = tmp_path / "extra-b"
        extra_a.mkdir()
        extra_b.mkdir()

        start_args = parser.parse_args(
            [
                "start",
                "codextest",
                "--model",
                "gpt-5.3-codex",
                "--effort",
                "high",
                "--verify-with",
                "verifier",
                "--add-dir",
                str(extra_a),
                "--add-dir",
                str(extra_b),
                "--no-validate",
            ]
        )
        assert start_args.command == "start"
        assert start_args.model == "gpt-5.3-codex"
        assert start_args.effort == "high"
        assert start_args.verify_with == "verifier"
        assert start_args.add_dirs == [str(extra_a), str(extra_b)]
        assert start_args.validate is False

        for sub_argv, expected_cmd in (
            (["resume", "run-123", "--retry-incomplete"], "resume"),
            (["status", "run-123", "--json"], "status"),
            (["report", "run-123"], "report"),
            (["stop", "--after-call", "run-123"], "stop"),
            (["integrate", "run-123"], "integrate"),
            (["audit", "cdx001"], "audit"),
        ):
            parsed = parser.parse_args(sub_argv)
            assert parsed.command == expected_cmd

        prompt_parser = codex_runner.build_prompt_parser()
        p_args = prompt_parser.parse_args(
            [
                "Inspect this tree",
                "--model",
                "o3",
                "--effort",
                "medium",
                "--add-dir",
                str(extra_a),
                "--audit",
            ]
        )
        assert p_args.prompt == "Inspect this tree"
        assert p_args.add_dirs == [str(extra_a)]
        assert p_args.audit is True

        rest, prof = codex_runner.extract_profile_clause(["as", "fast", "cdx001"])
        assert rest == ["cdx001"]
        assert prof == "fast"
        rest2, prof2 = codex_runner.extract_profile_clause(["--", "as"])
        assert rest2 == ["--", "as"]
        assert prof2 is None
        with pytest.raises(runner_shared.ProfileClauseError):
            codex_runner.extract_profile_clause(["cdx001", "as", "fast"])

        binding = codex_runner._build_host_queue_binding()
        assert isinstance(binding, runner_shared.HostQueueBinding)
        assert binding.host_labels == codex_runner.CODEX_HOST_LABELS
        assert binding.host_key == "codex"
        assert binding.observe_host_model is codex_runner.observe_host_model

    def test_bare_cli_launch_resolution_before_registry_registration(
        self, tmp_path: Path
    ) -> None:
        # Simulate `"codex"` not yet registered in RUNNER_REGISTRY to exercise the
        # unregistered bare-CLI fallback path even after child 14yif-qoj11 registers it.
        without_codex = {
            k: v for k, v in runner_profiles.RUNNER_REGISTRY.items() if k != "codex"
        }
        with mock.patch.dict(
            runner_profiles.RUNNER_REGISTRY, without_codex, clear=True
        ):
            assert "codex" not in runner_profiles.RUNNER_REGISTRY

            repo = tmp_path / "repo"
            _init_git_repo(repo)
            _add_approved_plan(repo, id6="cdx101", order=1, slug="bare-cli")

            parser = codex_runner.build_parser()
            bare_args = parser.parse_args(
                [
                    "start",
                    "cdx101",
                    "--repo",
                    str(repo),
                    "--model",
                    "o3",
                    "--effort",
                    "high",
                ]
            )
            exec_launch, verify_launch = codex_runner.resolve_launch_pair(bare_args)
            assert exec_launch.runner == "codex"
            assert exec_launch.model == "o3"
            assert exec_launch.effort == "high"
            assert exec_launch.validate is True
            assert verify_launch is None

            no_val_args = parser.parse_args(
                ["start", "cdx101", "--repo", str(repo), "--no-validate"]
            )
            assert codex_runner.resolve_launch_profile(no_val_args).validate is False

            no_ver_args = parser.parse_args(
                ["start", "cdx101", "--repo", str(repo), "--no-verify"]
            )
            assert codex_runner.resolve_launch_profile(no_ver_args).validate is False

            # Named --profile and --verify-with fail closed when "codex" is unregistered.
            named_args = parser.parse_args(["start", "cdx101", "--repo", str(repo)])
            setattr(named_args, "profile", "fast")
            with pytest.raises(runner_shared.DriverError, match="not registered"):
                codex_runner.resolve_launch_profile(named_args)

            verify_args = parser.parse_args(
                ["start", "cdx101", "--repo", str(repo), "--verify-with", "auditor"]
            )
            with pytest.raises(runner_shared.DriverError, match="not registered"):
                codex_runner.resolve_launch_pair(verify_args)

            # Bare CLI initialize_run succeeds and freezes launch identity cleanly.
            run_dir = codex_runner.initialize_run(bare_args)
            state = codex_runner.load_state(run_dir)
            assert state["driver"]["id"] == "codex_runipd"
            assert state["options"]["model"] == "o3"
            assert state["options"]["effort"] == "high"
            assert state["options"]["validate"] is True
            assert state["options"]["no_verify"] is False
            identity = codex_runner.render_launch_identity(state)
            assert "model=o3 (explicit)" in identity
            assert "effort=high (explicit)" in identity
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                codex_runner.print_launch_identity(run_dir)
            assert "Launch: model=o3 (explicit)" in buf.getvalue()

    def test_profile_and_verify_with_resolution_with_temp_registry_registration(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        _add_approved_plan(repo, id6="cdx102", order=1, slug="profile-pair")

        cfg_dir = tmp_path / "aw-cfg"
        cfg_dir.mkdir()
        # Use `provider/model` identifiers so this test passes both before and after
        # child `14yif-qoj11` adds `"codex"` to `runner_profiles.FLAT_MODEL_RE` eligibility.
        store = {
            "schema_version": 3,
            "profiles": {
                "coder": {
                    "runner": "codex",
                    "model": "openai/gpt-5.3-codex",
                    "effort": "high",
                    "validate": True,
                    "verify_with": "auditor",
                },
                "auditor": {
                    "runner": "codex",
                    "model": "openai/o3",
                    "effort": "medium",
                },
            },
        }
        (cfg_dir / "runner-profiles.json").write_text(
            json.dumps(store, indent=2), encoding="utf-8"
        )

        with (
            _temp_codex_registry_entry(),
            mock.patch.dict(
                os.environ,
                _clean_codex_env(extra={"AW_CONFIG_DIR": str(cfg_dir)}),
                clear=True,
            ),
        ):
            # Test parsing `as coder` with single-pass launch-pair resolution.
            parser = codex_runner.build_parser()
            rest, prof = codex_runner.extract_profile_clause(
                [
                    "as",
                    "coder",
                    "cdx102",
                    "--repo",
                    str(repo),
                    "--run-id",
                    "run-prof-pair",
                ]
            )
            args = parser.parse_args(["start", *rest])
            setattr(args, "profile", prof)

            exec_l, ver_l = codex_runner.resolve_launch_pair(args)
            assert exec_l.runner == "codex"
            assert exec_l.model == "openai/gpt-5.3-codex"
            assert exec_l.effort == "high"
            assert exec_l.applied_profile == "coder"
            assert ver_l is not None
            assert ver_l.model == "openai/o3"
            assert ver_l.effort == "medium"
            assert ver_l.applied_profile == "auditor"
            assert ver_l.config_digest == exec_l.config_digest

            run_dir = codex_runner.initialize_run(args)
            state = codex_runner.load_state(run_dir)
            assert state["options"]["model"] == "openai/gpt-5.3-codex"
            assert state["options"]["effort"] == "high"
            assert state["options"]["verify_model"] == "openai/o3"
            assert state["options"]["verify_effort"] == "medium"
            assert state["options"]["verify_launch_profile"]["applied"] == "auditor"
            rendered = codex_runner.render_launch_identity(state)
            assert "model=openai/gpt-5.3-codex" in rendered
            assert "profile=coder (requested)" in rendered
            assert "verify-model=openai/o3" in rendered
            assert "verify-effort=medium" in rendered
            assert "verify-profile=auditor" in rendered

    @pytest.mark.core
    def test_driver_begin_and_driver_finalize_use_pinned_module_argv(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        plan_path = _add_approved_plan(
            repo, id6="cdx103", order=1, slug="lifecycle-argv"
        )

        seen_argvs: list[list[str]] = []

        def _fake_subproc_run(
            argv: list[str], *a: Any, **kw: Any
        ) -> subprocess.CompletedProcess[str]:
            del a, kw
            seen_argvs.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, stdout="ok\n", stderr="")

        with mock.patch.object(
            runner_shared.subprocess, "run", side_effect=_fake_subproc_run
        ):
            rc_b, out_b = codex_runner.driver_begin(
                repo, "cdx103", "aw codex run", isolated=True, run_id="run-1"
            )
            rc_f, out_f = codex_runner.driver_finalize(
                repo,
                plan_path,
                "cdx103",
                "aw codex run",
                "done",
                run_id="run-1",
            )

        assert rc_b == 0 and out_b == "ok"
        assert rc_f == 0 and out_f == "ok"
        expected_prefix = runner_shared.pinned_module_argv([])
        aw_argvs = [
            cmd for cmd in seen_argvs if cmd[: len(expected_prefix)] == expected_prefix
        ]
        assert len(aw_argvs) == 2
        assert "begin" in aw_argvs[0]
        assert "finalize" in aw_argvs[1]


class TestCodexTwoLaneEndToEndQueueAndPromptParity:
    """(2) Two-lane isolated queue execution, fresh-session verification, integration, and prompt audit."""

    @pytest.fixture(autouse=True)
    def _fast_inproc_and_cached_caps(self) -> Iterator[None]:
        with _codex_inproc_and_cached_caps():
            yield

    def test_two_lane_offline_fake_codex_queue_executes_verifies_and_integrates(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        _add_approved_plan(
            repo, id6="cdx201", order=1, slug="lane-one", scope_paths="src/lane1.txt"
        )
        _add_approved_plan(
            repo, id6="cdx202", order=2, slug="lane-two", scope_paths="src/lane2.txt"
        )

        user_home = tmp_path / "user-home"
        codex_home = tmp_path / "user-codex-home"
        user_home.mkdir()
        codex_home.mkdir()

        install = install_fake_codex_cli(
            tmp_path / "fake-codex", codex_qualified_scenario()
        )

        run_id = "run-codex-e2e-two-lane"
        args = _start_args(
            repo,
            ["codextest"],
            codex_executable=install.executable,
            run_id=run_id,
            extra_flags=["--model", "gpt-5.3-codex", "--effort", "high", "--quiet"],
        )

        env = _clean_codex_env(home=user_home, codex_home=codex_home)
        with mock.patch.dict(os.environ, env, clear=True):
            run_dir = codex_runner.initialize_run(args)

        verify1_path = str(run_dir / "outcomes" / "01-cdx201-verification.json")
        verify2_path = str(run_dir / "outcomes" / "02-cdx202-verification.json")

        install.update_scenario(
            codex_qualified_scenario(
                scripted_turns=[
                    # Turn 0: lane 1 executor
                    {
                        "thread_id": "019c0de0-lane1-exec-000000000001",
                        "write_files": {
                            "src/lane1.txt": "codex lane 1 deliverable\n",
                            _lane_outcome_relpath(
                                run_id, 1, "cdx201"
                            ): _executor_outcome_json(run_id, 1, "cdx201", "codextest"),
                        },
                        "assistant_text": "Implemented cdx201 in lane 1.",
                    },
                    # Turn 1: lane 1 fresh verifier
                    {
                        "thread_id": "019c0de0-lane1-verify-000000000002",
                        "tool_events": [
                            {
                                "type": "item.completed",
                                "item": {
                                    "id": "item_v1",
                                    "type": "command_execution",
                                    "command": "python3 -m pytest",
                                    "exit_code": 0,
                                    "status": "completed",
                                },
                            }
                        ],
                        "write_files": {
                            verify1_path: _verifier_outcome_json("cdx201"),
                        },
                        "assistant_text": "Verified cdx201 in fresh read-only session.",
                    },
                    # Turn 2: lane 2 executor
                    {
                        "thread_id": "019c0de0-lane2-exec-000000000003",
                        "write_files": {
                            "src/lane2.txt": "codex lane 2 deliverable\n",
                            _lane_outcome_relpath(
                                run_id, 2, "cdx202"
                            ): _executor_outcome_json(run_id, 2, "cdx202", "codextest"),
                        },
                        "assistant_text": "Implemented cdx202 in lane 2.",
                    },
                    # Turn 3: lane 2 fresh verifier
                    {
                        "thread_id": "019c0de0-lane2-verify-000000000004",
                        "tool_events": [
                            {
                                "type": "item.completed",
                                "item": {
                                    "id": "item_v2",
                                    "type": "command_execution",
                                    "command": "python3 -m pytest",
                                    "exit_code": 0,
                                    "status": "completed",
                                },
                            }
                        ],
                        "write_files": {
                            verify2_path: _verifier_outcome_json("cdx202"),
                        },
                        "assistant_text": "Verified cdx202 in fresh read-only session.",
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
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(codex_runner, "driver_begin", return_value=(0, "ok")),
            mock.patch.object(
                codex_runner, "driver_finalize", side_effect=_fake_driver_finalize
            ),
            mock.patch.object(
                codex_runner,
                "run_suite_check",
                return_value=runner_shared.SuiteCheckResult(
                    True, 0, "1 passed", "1 passed", "", 1.0, 0.1
                ),
            ),
        ):
            rc = codex_runner.run_queue(run_dir)

        assert rc == 0
        final_state = codex_runner.load_state(run_dir)
        assert final_state["driver"]["id"] == "codex_runipd"
        assert [it["status"] for it in final_state["queue"]] == ["executed", "executed"]

        # Both lanes integrated onto main.
        assert (repo / "src" / "lane1.txt").read_text(
            encoding="utf-8"
        ) == "codex lane 1 deliverable\n"
        assert (repo / "src" / "lane2.txt").read_text(
            encoding="utf-8"
        ) == "codex lane 2 deliverable\n"

        invocations = install.read_invocations()
        assert len(invocations) == 4
        exec1, ver1, exec2, ver2 = invocations

        # Distinct isolated lane cwds, verifier runs in its lane's exact cwd.
        assert exec1["cwd"] != str(repo.resolve())
        assert exec2["cwd"] != str(repo.resolve())
        assert exec1["cwd"] != exec2["cwd"]
        assert ver1["cwd"] == exec1["cwd"]
        assert ver2["cwd"] == exec2["cwd"]

        # Fresh distinct sessions across all 4 turns; never resume on fresh turns.
        assert {
            exec1["thread_id"],
            ver1["thread_id"],
            exec2["thread_id"],
            ver2["thread_id"],
        } == {
            "019c0de0-lane1-exec-000000000001",
            "019c0de0-lane1-verify-000000000002",
            "019c0de0-lane2-exec-000000000003",
            "019c0de0-lane2-verify-000000000004",
        }
        for inv in invocations:
            assert inv["subcommand"] == "exec"
            assert inv["use_json"] is True
            assert inv["dangerously_bypass"] is False
            assert hcr.CODEX_DANGEROUS_BYPASS_FLAG not in inv["argv"]
            assert 'approval_policy="never"' in inv["config_overrides"]
            assert inv["home"] == str(user_home)
            assert inv["codex_home"] == str(codex_home)

        # Executor defaults to workspace-write; verifier defaults to read-only.
        assert exec1["sandbox"] == "workspace-write"
        assert exec2["sandbox"] == "workspace-write"
        assert ver1["sandbox"] == "read-only"
        assert ver2["sandbox"] == "read-only"

        for item in final_state["queue"]:
            att = item["attempts"][-1]
            assert Path(att["log"]).is_file()
            assert Path(att["verify_log"]).is_file()
            assert att["session_id"] != att["verify_session_id"]

    def test_main_prompt_audit_verify_only_add_dir_and_bare_continue_refusal(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        extra_a = tmp_path / "ext-a"
        extra_b = tmp_path / "ext-b"
        extra_a.mkdir()
        extra_b.mkdir()

        install = install_fake_codex_cli(
            tmp_path / "fake-codex",
            codex_qualified_scenario(
                scripted_turns=[
                    {
                        "thread_id": "019c0de0-prompt-000000000001",
                        "assistant_text": "Turn 1 complete",
                    },
                    {
                        "thread_id": "019c0de0-prompt-000000000001",
                        "assistant_text": "Turn 2 audit complete",
                    },
                    {
                        "thread_id": "019c0de0-prompt-000000000001",
                        "assistant_text": "Verify-only complete",
                    },
                ]
            ),
        )

        # Bare --continue must fail closed with exit 2 and spawn nothing.
        err_buf = io.StringIO()
        with contextlib.redirect_stderr(err_buf):
            rc_cont = codex_runner.main_prompt(
                [
                    "Continue previous work",
                    "--continue",
                    "--repo",
                    str(repo),
                    "--codex",
                    str(install.executable),
                ]
            )
        assert rc_cont == 2
        assert "explicit --session" in err_buf.getvalue()
        assert install.read_invocations() == []

        # --audit runs Turn 1 (`exec`) + Turn 2 (`exec resume <thread_id>`) with repeatable --add-dir.
        rc_audit = codex_runner.main_prompt(
            [
                "Inspect the repo",
                "--repo",
                str(repo),
                "--codex",
                str(install.executable),
                "--add-dir",
                str(extra_a),
                "--add-dir",
                str(extra_b),
                "--audit",
            ]
        )
        assert rc_audit == runner_shared.EXIT_PROMPT_TRANSPORT_OK

        # --verify-only resumes the explicit thread ID without a new prompt.
        rc_vo = codex_runner.main_prompt(
            [
                "--verify-only",
                "--session",
                "019c0de0-prompt-000000000001",
                "--repo",
                str(repo),
                "--codex",
                str(install.executable),
            ]
        )
        assert rc_vo == runner_shared.EXIT_PROMPT_TRANSPORT_OK

        invs = install.read_invocations()
        assert len(invs) == 3
        turn1, turn2, turn3 = invs
        assert turn1["subcommand"] == "exec"
        assert turn1["add_dirs"] == [str(extra_a.resolve()), str(extra_b.resolve())]
        assert turn2["subcommand"] == "exec_resume"
        assert turn2["thread_id"] == "019c0de0-prompt-000000000001"
        expected_roots = json.dumps([str(extra_a.resolve()), str(extra_b.resolve())])
        assert (
            f"sandbox_workspace_write.writable_roots={expected_roots}"
            in turn2["config_overrides"]
        )
        assert turn3["subcommand"] == "exec_resume"
        assert turn3["thread_id"] == "019c0de0-prompt-000000000001"


class TestCodexTerminalFailuresStreamingModelObservationAndPromptBounding:
    """(3) 64 KiB prompt bounding, streaming renderer, fail-closed outcomes, stall, model observation."""

    @pytest.fixture(autouse=True)
    def _fast_inproc_and_cached_caps(self) -> Iterator[None]:
        with _codex_inproc_and_cached_caps():
            yield

    def test_over_200kib_prompt_is_bounded_under_64kib_and_cleaned_up_in_finally(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        install = install_fake_codex_cli(
            tmp_path / "fake-codex", codex_qualified_scenario()
        )

        run_dir = tmp_path / "run"
        (run_dir / "sessions").mkdir(parents=True)
        big_prompt = tmp_path / "big-prompt.md"
        big_text = "CODEX-LARGE-PROMPT-LINE\n" * 10_000  # ~240 KiB
        assert len(big_text.encode("utf-8")) > 200 * 1024
        big_prompt.write_text(big_text, encoding="utf-8")

        state: dict[str, Any] = {
            "run_id": "run-big-prompt",
            "repo": str(repo),
            "options": {
                "codex_executable": str(install.executable),
                "output_mode": "quiet",
            },
            "queue": [],
        }
        item: dict[str, Any] = {
            "id6": "cdx301",
            "setid": "codextest",
            "position": 1,
            "action": "execute",
        }

        rc, tid, log_path, argv = codex_runner.run_codex_turn(
            state, run_dir, item, big_prompt, 1, work_dir=str(repo)
        )
        assert rc == 0
        assert tid is not None
        assert log_path.is_file()
        assert all(
            len(tok.encode("utf-8")) <= runner_shared.MAX_ARGV_PROMPT_BYTES
            for tok in argv
        )

        invs = install.read_invocations()
        assert len(invs) == 1
        assert ".aw/state/prompt-dispatch/prompt-" in invs[0]["prompt"]

        dispatch_dir = repo / runner_shared.PROMPT_DISPATCH_REL_DIR
        remaining = (
            list(dispatch_dir.glob("prompt-*.md")) if dispatch_dir.exists() else []
        )
        assert remaining == [], f"Materialized prompt must be cleaned up: {remaining}"

        # Verify cleanup still runs in finally: even if Popen raises before spawning.
        with mock.patch.object(
            codex_runner.subprocess, "Popen", side_effect=OSError("boom")
        ):
            with pytest.raises(OSError, match="boom"):
                codex_runner.run_codex_turn(
                    state, run_dir, item, big_prompt, 2, work_dir=str(repo)
                )
        remaining_after_err = (
            list(dispatch_dir.glob("prompt-*.md")) if dispatch_dir.exists() else []
        )
        assert remaining_after_err == []

    @pytest.mark.core
    def test_render_codex_event_streams_tools_text_usage_and_ignores_nontool(
        self,
    ) -> None:
        pal = render_stream.Palette(False)
        tracker = render_stream.StreamTracker()

        assert (
            codex_runner.render_codex_event(
                json.dumps({"type": "thread.started", "thread_id": "tid-1"}),
                pal,
                tracker=tracker,
            )
            is None
        )
        assert (
            codex_runner.render_codex_event(
                json.dumps({"type": "turn.started"}), pal, tracker=tracker
            )
            is None
        )

        cmd_line = codex_runner.render_codex_event(
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "c1",
                        "type": "command_execution",
                        "command": "pytest -q",
                        "exit_code": 0,
                        "status": "completed",
                    },
                }
            ),
            pal,
            tracker=tracker,
        )
        assert (
            cmd_line is not None
            and "command_execution" in cmd_line
            and "pytest -q" in cmd_line
        )

        file_line = codex_runner.render_codex_event(
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "f1",
                        "type": "file_change",
                        "changes": [{"path": "src/app.py", "kind": "update"}],
                        "status": "completed",
                    },
                }
            ),
            pal,
            tracker=tracker,
        )
        assert (
            file_line is not None
            and "file_change" in file_line
            and "src/app.py" in file_line
        )
        assert "src/app.py" in tracker.modified_files

        msg_line = codex_runner.render_codex_event(
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {"id": "m1", "type": "agent_message", "text": "All done"},
                }
            ),
            pal,
            tracker=tracker,
        )
        assert msg_line == "  All done"

        assert (
            codex_runner.render_codex_event(
                json.dumps(
                    {
                        "type": "turn.completed",
                        "usage": {
                            "input_tokens": 100,
                            "cached_input_tokens": 25,
                            "output_tokens": 50,
                        },
                    }
                ),
                pal,
                tracker=tracker,
            )
            is None
        )
        assert tracker.input_tokens == 100
        assert tracker.cache_tokens == 25
        assert tracker.output_tokens == 50

        err_line = codex_runner.render_codex_event(
            json.dumps({"type": "turn.failed", "error": {"message": "boom"}}), pal
        )
        assert err_line is not None and "boom" in err_line
        assert (
            codex_runner.render_codex_event("plain text fallback", pal)
            == "  plain text fallback"
        )

    @pytest.mark.parametrize(
        ("fault_mode", "expected_cls"),
        [
            ("turn_failed", hcr.CODEX_OUTCOME_TURN_FAILED),
            ("error_exit_0", hcr.CODEX_OUTCOME_ERROR),
            ("nonzero_exit", hcr.CODEX_OUTCOME_NONZERO_EXIT),
            ("malformed_terminal", hcr.CODEX_OUTCOME_MALFORMED_STREAM),
            ("missing_terminal", hcr.CODEX_OUTCOME_MISSING_TERMINAL),
        ],
    )
    def test_fail_closed_refuses_finalization_across_fault_modes(
        self, tmp_path: Path, fault_mode: str, expected_cls: str
    ) -> None:
        repo = tmp_path / "repo"
        _clone_cdx302_plan_repo(repo)

        install = install_fake_codex_cli(
            tmp_path / "fake-codex",
            codex_qualified_scenario(stream_mode=fault_mode),
        )
        args = _start_args(
            repo,
            ["cdx302"],
            codex_executable=install.executable,
            run_id=f"run-fault-{fault_mode}",
            extra_flags=["--no-verify", "--retry-budget", "0", "--quiet"],
        )
        run_dir = codex_runner.initialize_run(args)

        finalize_mock = mock.Mock(return_value=(0, "finalized"))
        with (
            mock.patch.object(codex_runner, "driver_begin", return_value=(0, "ok")),
            mock.patch.object(codex_runner, "driver_finalize", finalize_mock),
        ):
            rc = codex_runner.run_queue(run_dir)

        assert rc != 0
        finalize_mock.assert_not_called()
        final_state = codex_runner.load_state(run_dir)
        item = final_state["queue"][0]
        assert item["status"] != "executed"
        assert item["last_codex_classification"]["ok"] is False
        assert item["last_codex_classification"]["classification"] == expected_cls

    def test_stall_timeout_preserves_thread_id_and_recovers_on_retry(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        _add_approved_plan(repo, id6="cdx303", order=1, slug="stall-recover")

        # On Windows CI under xdist load, spawning a Python subprocess can exceed 0.2s
        # before emitting its first JSONL line; give the recovery turn generous startup
        # headroom while still making the scripted stall reliably exceed stall_timeout.
        stall_timeout = 2.0 if sys.platform == "win32" else 0.5
        hang_seconds = 10.0 if sys.platform == "win32" else 3.0

        install_direct = install_fake_codex_cli(
            tmp_path / "fake-codex-direct",
            codex_qualified_scenario(
                scripted_turns=[
                    {
                        "thread_id": "019c0de0-stalled-000000000099",
                        "stream_mode": "stall",
                        "hang_seconds": hang_seconds,
                    },
                ]
            ),
        )

        # Direct run_codex_turn check: StallTimeout preserves thread_id from thread.started.
        run_dir_direct = tmp_path / "run-direct"
        (run_dir_direct / "sessions").mkdir(parents=True)
        prompt_file = tmp_path / "prompt.md"
        prompt_file.write_text("stall test\n", encoding="utf-8")
        direct_state: dict[str, Any] = {
            "run_id": "run-stall-direct",
            "repo": str(repo),
            "options": {
                "codex_executable": str(install_direct.executable),
                "stall_timeout": stall_timeout,
                "output_mode": "quiet",
            },
            "queue": [],
        }
        direct_item = {
            "id6": "cdx303",
            "setid": "codextest",
            "position": 1,
            "action": "execute",
        }

        with pytest.raises(runner_shared.StallTimeout) as exc_info:
            codex_runner.run_codex_turn(
                direct_state,
                run_dir_direct,
                direct_item,
                prompt_file,
                1,
                work_dir=str(repo),
            )
        assert exc_info.value.session_id == "019c0de0-stalled-000000000099"
        assert direct_state["codex_session_worktrees"][
            "019c0de0-stalled-000000000099"
        ] == str(repo.resolve())

        # End-to-end queue retry and recovery after stall in the same isolated lane worktree.
        install_queue = install_fake_codex_cli(
            tmp_path / "fake-codex-queue",
            codex_qualified_scenario(
                scripted_turns=[
                    {
                        "thread_id": "019c0de0-stalled-000000000099",
                        "stream_mode": "stall",
                        "hang_seconds": hang_seconds,
                    },
                    {
                        "thread_id": "019c0de0-stalled-000000000099",
                        "stream_mode": "completed",
                        "write_files": {
                            "src/demo.txt": "recovered after stall\n",
                            _lane_outcome_relpath(
                                "run-stall-rec", 1, "cdx303", attempt=2
                            ): _executor_outcome_json(
                                "run-stall-rec", 1, "cdx303", "codextest"
                            ),
                        },
                        "assistant_text": "Recovered cleanly.",
                    },
                ]
            ),
        )
        args = _start_args(
            repo,
            ["cdx303"],
            codex_executable=install_queue.executable,
            run_id="run-stall-rec",
            extra_flags=[
                "--no-verify",
                "--stall-timeout",
                str(stall_timeout),
                "--retry-budget",
                "1",
                "--quiet",
            ],
        )
        run_dir = codex_runner.initialize_run(args)

        def _fake_finalize(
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
            mock.patch.object(codex_runner, "driver_begin", return_value=(0, "ok")),
            mock.patch.object(
                codex_runner, "driver_finalize", side_effect=_fake_finalize
            ),
            mock.patch.object(
                codex_runner,
                "run_suite_check",
                return_value=runner_shared.SuiteCheckResult(
                    True, 0, "1 passed", "1 passed", "", 1.0, 0.1
                ),
            ),
        ):
            rc = codex_runner.run_queue(run_dir)

        assert rc == 0
        final_state = codex_runner.load_state(run_dir)
        q_item = final_state["queue"][0]
        assert q_item["status"] == "executed"
        assert len(q_item["attempts"]) == 2
        assert q_item["attempts"][0]["disposition"] == "interrupted"
        assert q_item["attempts"][0]["session_id"] == "019c0de0-stalled-000000000099"
        assert q_item["attempts"][1]["recovery"] is True
        assert q_item["attempts"][1]["disposition"] == "executed"
        assert (repo / "src" / "demo.txt").read_text(
            encoding="utf-8"
        ) == "recovered after stall\n"

    def test_observe_host_model_and_classify_model_unavailable(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        install = install_fake_codex_cli(
            tmp_path / "fake-codex",
            codex_qualified_scenario(
                scripted_turns=[
                    {
                        "thread_id": "019c0de0-model-obs-000000000001",
                        "stream_mode": "completed",
                        "tool_events": [
                            {"type": "turn.started", "model": "gpt-5.3-codex"}
                        ],
                    },
                    {
                        "thread_id": "019c0de0-model-bad-000000000002",
                        "stream_mode": "model_unavailable",
                    },
                ]
            ),
        )
        run_dir = tmp_path / "run"
        (run_dir / "sessions").mkdir(parents=True)
        prompt_file = tmp_path / "p.md"
        prompt_file.write_text("check model\n", encoding="utf-8")
        state: dict[str, Any] = {
            "run_id": "run-model-obs",
            "repo": str(repo),
            "options": {
                "codex_executable": str(install.executable),
                "model": "gpt-5.3-codex",
                "output_mode": "quiet",
            },
            "queue": [],
        }
        item = {
            "id6": "cdx304",
            "setid": "codextest",
            "position": 1,
            "action": "execute",
        }

        rc1, sid1, _log1, _argv1 = codex_runner.run_codex_turn(
            state, run_dir, item, prompt_file, 1, work_dir=str(repo)
        )
        assert rc1 == 0 and sid1 == "019c0de0-model-obs-000000000001"
        obs = codex_runner.observe_host_model(sid1)
        assert obs == {
            "host_model": "gpt-5.3-codex",
            "host_model_provider": "",
            "host_model_source": codex_runner.HOST_MODEL_SOURCE_STREAM,
        }
        # Second call returns None and never spawns subprocesses or raises.
        assert codex_runner.observe_host_model(sid1) is None
        assert codex_runner.observe_host_model("") is None

        # Turn 2: model_unavailable from fake CLI.
        state["options"]["model"] = "nonexistent-codex-model"
        rc2, _sid2, log2, _argv2 = codex_runner.run_codex_turn(
            state, run_dir, item, prompt_file, 2, work_dir=str(repo)
        )
        assert rc2 != 0
        unavail, reason = codex_runner.classify_model_unavailable(
            log2, "nonexistent-codex-model"
        )
        assert unavail is True
        assert "nonexistent-codex-model" in reason
        assert item["last_codex_classification"]["model_unavailable"] is True

        # Top-level `error` event and plain-text error line classify True.
        top_err_log = tmp_path / "top-err.jsonl"
        top_err_log.write_text(
            json.dumps({"type": "error", "message": "Unknown model requested"}) + "\n",
            encoding="utf-8",
        )
        assert codex_runner.classify_model_unavailable(top_err_log, "bad-m")[0] is True

        plain_err_log = tmp_path / "plain-err.log"
        plain_err_log.write_text(
            "Error: model 'bad-m' is not available\n", encoding="utf-8"
        )
        assert (
            codex_runner.classify_model_unavailable(plain_err_log, "bad-m")[0] is True
        )

        # Once substantive work (command_execution, file_change, or turn.completed) occurred, returns (False, "").
        after_cmd_log = tmp_path / "after-cmd.jsonl"
        after_cmd_log.write_text(
            "\n".join(
                [
                    json.dumps(
                        {
                            "type": "item.completed",
                            "item": {
                                "id": "i1",
                                "type": "command_execution",
                                "command": "ls",
                                "exit_code": 0,
                            },
                        }
                    ),
                    json.dumps(
                        {
                            "type": "turn.failed",
                            "error": {"message": "The model 'bad-m' does not exist"},
                        }
                    ),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        assert codex_runner.classify_model_unavailable(after_cmd_log, "bad-m") == (
            False,
            "",
        )

        after_file_log = tmp_path / "after-file.jsonl"
        after_file_log.write_text(
            "\n".join(
                [
                    json.dumps(
                        {
                            "type": "item.completed",
                            "item": {
                                "id": "i2",
                                "type": "file_change",
                                "changes": [{"path": "a.py", "kind": "update"}],
                            },
                        }
                    ),
                    json.dumps({"type": "error", "message": "model not found"}),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        assert codex_runner.classify_model_unavailable(after_file_log, "bad-m") == (
            False,
            "",
        )

        after_done_log = tmp_path / "after-done.jsonl"
        after_done_log.write_text(
            "\n".join(
                [
                    json.dumps(
                        {"type": "turn.completed", "usage": {"input_tokens": 1}}
                    ),
                    json.dumps({"type": "error", "message": "model not found"}),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        assert codex_runner.classify_model_unavailable(after_done_log, "bad-m") == (
            False,
            "",
        )
        assert codex_runner.classify_model_unavailable(top_err_log, "") == (False, "")


class TestCodexContainmentSandboxingSessionIsolationAndRedaction:
    """(4) Sandboxing defaults, hardened profile refusals, cross-worktree resume, and redaction."""

    def test_default_sandboxing_opt_in_dangerous_and_verifier_isolation(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        install = install_fake_codex_cli(
            tmp_path / "fake-codex", codex_qualified_scenario()
        )
        run_dir = tmp_path / "run"
        (run_dir / "sessions").mkdir(parents=True)
        prompt_file = tmp_path / "p.md"
        prompt_file.write_text("sandbox test\n", encoding="utf-8")
        item = {
            "id6": "cdx401",
            "setid": "codextest",
            "position": 1,
            "action": "execute",
        }

        # Default executor: -s workspace-write, -c approval_policy="never", no dangerous bypass.
        default_state: dict[str, Any] = {
            "run_id": "run-sb-default",
            "repo": str(repo),
            "options": {
                "codex_executable": str(install.executable),
                "output_mode": "quiet",
            },
            "queue": [],
        }
        rc_e, _sid_e, _log_e, argv_e = codex_runner.run_codex_turn(
            default_state, run_dir, item, prompt_file, 1, work_dir=str(repo)
        )
        assert rc_e == 0
        assert "-s" in argv_e and argv_e[argv_e.index("-s") + 1] == "workspace-write"
        assert 'approval_policy="never"' in argv_e
        assert hcr.CODEX_DANGEROUS_BYPASS_FLAG not in argv_e

        # Opt-in --dangerous on executor, but verifier STILL enforces -s read-only and never dangerous.
        dangerous_state: dict[str, Any] = {
            "run_id": "run-sb-danger",
            "repo": str(repo),
            "options": {
                "codex_executable": str(install.executable),
                "dangerous": True,
                "output_mode": "quiet",
            },
            "queue": [],
        }
        rc_d, _sid_d, _log_d, argv_d = codex_runner.run_codex_turn(
            dangerous_state, run_dir, item, prompt_file, 2, work_dir=str(repo)
        )
        assert rc_d == 0
        assert hcr.CODEX_DANGEROUS_BYPASS_FLAG in argv_d
        assert "-s" not in argv_d

        rc_v, _sid_v, _log_v, argv_v = codex_runner.run_codex_turn(
            dangerous_state,
            run_dir,
            item,
            prompt_file,
            2,
            fresh_session=True,
            is_verifier=True,
            log_suffix="verify",
            work_dir=str(repo),
        )
        assert rc_v == 0
        assert "-s" in argv_v and argv_v[argv_v.index("-s") + 1] == "read-only"
        assert 'approval_policy="never"' in argv_v
        assert hcr.CODEX_DANGEROUS_BYPASS_FLAG not in argv_v

        # Verifier refuses inherited session_id or use_continue.
        with pytest.raises(runner_shared.DriverError, match="fresh session"):
            codex_runner.run_codex_turn(
                default_state,
                run_dir,
                item,
                prompt_file,
                3,
                session_id="019c0de0-inherited",
                is_verifier=True,
                work_dir=str(repo),
            )

    def test_cross_worktree_resume_refused_before_subprocess_launch(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        wt_a = tmp_path / "wt-a"
        wt_b = tmp_path / "wt-b"
        _init_git_repo(repo)
        wt_a.mkdir()
        wt_b.mkdir()

        install = install_fake_codex_cli(
            tmp_path / "fake-codex",
            codex_qualified_scenario(
                scripted_turns=[{"thread_id": "019c0de0-bound-lane-a"}]
            ),
        )
        run_dir = tmp_path / "run"
        (run_dir / "sessions").mkdir(parents=True)
        prompt_file = tmp_path / "p.md"
        prompt_file.write_text("resume check\n", encoding="utf-8")
        state: dict[str, Any] = {
            "run_id": "run-xwt",
            "repo": str(repo),
            "options": {
                "codex_executable": str(install.executable),
                "output_mode": "quiet",
            },
            "queue": [],
        }
        item = {
            "id6": "cdx402",
            "setid": "codextest",
            "position": 1,
            "action": "execute",
        }

        rc, tid, _log, _argv = codex_runner.run_codex_turn(
            state, run_dir, item, prompt_file, 1, work_dir=str(wt_a)
        )
        assert rc == 0 and tid == "019c0de0-bound-lane-a"
        assert state["codex_session_worktrees"][tid] == str(wt_a.resolve())
        assert len(install.read_invocations()) == 1

        # Cross-worktree resume into wt_b must fail closed BEFORE launching subprocess.
        with pytest.raises(runner_shared.DriverError, match="cross-worktree"):
            codex_runner.run_codex_turn(
                state, run_dir, item, prompt_file, 2, session_id=tid, work_dir=str(wt_b)
            )
        assert len(install.read_invocations()) == 1

    @pytest.mark.core
    def test_hardened_execution_profile_refusals_and_enforcement(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        wt = tmp_path / "wt"
        extra_dir = tmp_path / "extra"
        _init_git_repo(repo)
        wt.mkdir()
        extra_dir.mkdir()

        item = {"id6": "cdx403", "setid": "codextest", "position": 1}
        base_argv = ["codex", "exec", "--json", "hello"]

        # 1. Unavailable OS sandbox -> HardModeUnavailableError
        unavailable_caps = hsp.HostSandboxCapabilities(supports_os_sandbox=False)
        state_unavail = {
            "run_id": "run-h1",
            "repo": str(repo),
            "options": {"execution_profile": "hardened"},
        }
        with mock.patch.object(
            runner_shared,
            "ensure_frozen_host_capabilities",
            return_value=unavailable_caps,
        ):
            with pytest.raises(hsp.HardModeUnavailableError):
                codex_runner._apply_execution_profile(
                    state_unavail, item, base_argv, str(wt), str(wt)
                )

        # 2. Available OS sandbox, but combined with --add-dir -> SandboxProfileError
        avail_caps = hsp.HostSandboxCapabilities(
            supports_os_sandbox=True, sandbox_mechanism="landlock"
        )
        state_add = {
            "run_id": "run-h2",
            "repo": str(repo),
            "options": {
                "execution_profile": "hardened",
                "add_dirs": [str(extra_dir)],
            },
        }
        with mock.patch.object(
            runner_shared, "ensure_frozen_host_capabilities", return_value=avail_caps
        ):
            with pytest.raises(hsp.SandboxProfileError, match="--add-dir"):
                codex_runner._apply_execution_profile(
                    state_add, item, base_argv, str(wt), str(wt)
                )

        # 3. Combined with --dangerous -> SandboxProfileError
        state_danger = {
            "run_id": "run-h3",
            "repo": str(repo),
            "options": {"execution_profile": "hardened", "dangerous": True},
        }
        with mock.patch.object(
            runner_shared, "ensure_frozen_host_capabilities", return_value=avail_caps
        ):
            with pytest.raises(hsp.SandboxProfileError, match="--dangerous"):
                codex_runner._apply_execution_profile(
                    state_danger, item, base_argv, str(wt), str(wt)
                )

        # 4. work_dir unset -> SandboxProfileError
        state_no_wt = {
            "run_id": "run-h4",
            "repo": str(repo),
            "options": {"execution_profile": "hardened"},
        }
        with mock.patch.object(
            runner_shared, "ensure_frozen_host_capabilities", return_value=avail_caps
        ):
            with pytest.raises(hsp.SandboxProfileError, match="work_dir is unset"):
                codex_runner._apply_execution_profile(
                    state_no_wt, item, base_argv, str(repo), None
                )

        # 5. Clean-delta control root -> SandboxProfileError
        from agent_workflows import ipd_lifecycle

        with (
            mock.patch.object(
                runner_shared,
                "ensure_frozen_host_capabilities",
                return_value=avail_caps,
            ),
            mock.patch.object(
                ipd_lifecycle, "clean_delta_control_root", return_value=tmp_path / "cd"
            ),
        ):
            with pytest.raises(hsp.SandboxProfileError, match="clean-delta"):
                codex_runner._apply_execution_profile(
                    state_no_wt, item, base_argv, str(wt), str(wt)
                )

        # 6. Valid hardened call wraps argv via build_sandbox_plan + enter_sandbox.
        with mock.patch.object(
            runner_shared, "ensure_frozen_host_capabilities", return_value=avail_caps
        ):
            wrapped = codex_runner._apply_execution_profile(
                state_no_wt, item, base_argv, str(wt), str(wt)
            )
        assert wrapped != base_argv
        assert any("aw-landlock-bootstrap.py" in tok for tok in wrapped)

    def test_openai_api_key_and_codex_access_token_redacted_everywhere(
        self, tmp_path: Path
    ) -> None:
        repo = tmp_path / "repo"
        _init_git_repo(repo)
        openai_key = _synthetic_openai_key("99aabbccdd")
        codex_tok = _synthetic_codex_token("88eeff1122")

        install = install_fake_codex_cli(
            tmp_path / "fake-codex",
            codex_qualified_scenario(stream_mode="secret_echo"),
        )
        run_dir = tmp_path / "run"
        (run_dir / "sessions").mkdir(parents=True)
        prompt_file = tmp_path / "p.md"
        prompt_file.write_text("secret redaction test\n", encoding="utf-8")

        state: dict[str, Any] = {
            "run_id": "run-redact",
            "repo": str(repo),
            "options": {
                "codex_executable": str(install.executable),
                "output_mode": "quiet",
            },
            "queue": [],
        }
        item: dict[str, Any] = {
            "id6": "cdx404",
            "setid": "codextest",
            "position": 1,
            "action": "execute",
            "attempts": [{}],
        }

        env = _clean_codex_env(
            extra={
                "OPENAI_API_KEY": openai_key,
                "CODEX_ACCESS_TOKEN": codex_tok,
            }
        )
        with mock.patch.dict(os.environ, env, clear=True):
            rc, _tid, log_path, argv = codex_runner.run_codex_turn(
                state, run_dir, item, prompt_file, 1, work_dir=str(repo)
            )

        assert rc == 0
        assert openai_key not in " ".join(argv)
        assert codex_tok not in " ".join(argv)
        assert item["last_codex_classification"]["was_redacted"] is True

        stdout_text = log_path.read_text(encoding="utf-8")
        stderr_path = log_path.with_suffix(".stderr.log")
        assert stderr_path.is_file()
        stderr_text = stderr_path.read_text(encoding="utf-8")
        events_text = (run_dir / "events.jsonl").read_text(encoding="utf-8")
        state_json = json.dumps(state) + json.dumps(item)

        for surface_name, text in (
            ("stdout_log", stdout_text),
            ("stderr_log", stderr_text),
            ("events_jsonl", events_text),
            ("state_and_item", state_json),
        ):
            assert openai_key not in text, f"OPENAI_API_KEY leaked in {surface_name}"
            assert codex_tok not in text, f"CODEX_ACCESS_TOKEN leaked in {surface_name}"

        assert "[REDACTED]" in stdout_text
        assert "[REDACTED]" in stderr_text


def test_probe_reply_text_extracts_codex_agent_messages() -> None:
    """Codex JSONL replies must expose agent_message text (preferring final_answer)."""
    from agent_workflows import review_tier

    raw_with_commentary_after = "\n".join(
        [
            json.dumps({"type": "thread.started", "thread_id": "t-1"}),
            json.dumps({"type": "turn.started"}),
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_0",
                        "type": "agent_message",
                        "text": "Starting review.",
                        "phase": "commentary",
                    },
                }
            ),
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_1",
                        "type": "agent_message",
                        "text": "Recorded answers.\n\nAW-TIER: complex",
                        "phase": "final_answer",
                    },
                }
            ),
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_2",
                        "type": "agent_message",
                        "text": "Trailing status note.",
                        "phase": "commentary",
                    },
                }
            ),
            json.dumps({"type": "turn.completed"}),
        ]
    )
    reply = runner_shared.probe_reply_text(raw_with_commentary_after, host="codex")
    assert reply == "Recorded answers.\n\nAW-TIER: complex"
    assert review_tier.parse_tier_marker(reply) == "complex"

    # Without `phase`, falls back to all completed agent_message texts in order.
    raw_no_phase = "\n".join(
        [
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {
                        "id": "item_0",
                        "type": "agent_message",
                        "text": "Done.\nAW-REVIEW: DONE",
                    },
                }
            ),
            json.dumps(
                {
                    "type": "item.started",
                    "item": {
                        "id": "item_1",
                        "type": "agent_message",
                        "text": "must be ignored",
                    },
                }
            ),
        ]
    )
    assert runner_shared.probe_reply_text(raw_no_phase, host="codex") == (
        "Done.\nAW-REVIEW: DONE"
    )

    # Non-message JSONL stays empty instead of leaking raw JSON.
    raw_non_message = "\n".join(
        [
            json.dumps({"type": "thread.started", "thread_id": "t-1"}),
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {"id": "item_0", "type": "reasoning", "text": "thinking"},
                }
            ),
        ]
    )
    assert runner_shared.probe_reply_text(raw_non_message, host="codex") == ""
