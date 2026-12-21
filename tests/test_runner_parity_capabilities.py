"""Behavioral parity tests for cross-host runner capabilities (IPD 15ceh-vom86).

Covers:
1. Repeatable ``--add-dir <DIR>`` across shared runner helpers, Antigravity
   (``agent_workflows.runners.agy``), and OpenCode (``agent_workflows.runners.oc`` +
   ``agent_workflows.lane_containment``), including fail-closed validation, state
   freezing for resume, argv/env propagation, and hardened sandbox refusal.
2. Shared same-session Turn-2 prompt audit (``--audit``/``--verify`` and
   ``--verify-only``/``--audit-only``) backed by the packaged host-neutral
   ``agent_workflows/data/prompt-audit.md`` template across ``aw agy prompt``
   and ``aw oc prompt``.
3. Exit-0 terminal ``result`` classification and benign workspace
   ``cortex tool write_to_file`` rejection downgrade in
   ``agent_workflows.runners.agy.run_agy_turn``.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    host_sandbox_profile,
    lane_containment,
    runner_profiles,
    runner_shared,
)
from agent_workflows.runners import agy as agy_runner
from agent_workflows.runners import codex as codex_runner
from agent_workflows.runners import oc as oc_runner
from tests.fake_codex_cli import codex_qualified_scenario, install_fake_codex_cli
from tests.support import clean_git_env, make_fake_executable


def _init_git_repo(tmp_path: Path, name: str = "repo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    env = clean_git_env()
    subprocess.run(["git", "init", "-q"], cwd=repo, env=env, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=repo,
        env=env,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"], cwd=repo, env=env, check=True
    )
    subprocess.run(
        ["git", "config", "core.autocrlf", "false"], cwd=repo, env=env, check=True
    )
    (repo / ".aw" / "records" / "runs").mkdir(parents=True, exist_ok=True)
    (repo / ".aw" / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# test repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo, env=env, check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", "initial"], cwd=repo, env=env, check=True
    )
    return repo


def _write_executable(path: Path, body: str) -> Path:
    return make_fake_executable(path, body)


def _make_fake_agy_script(
    tmp_path: Path,
    *,
    name: str = "fake_agy",
    capture_file: Path,
    stream_lines: list[str],
    exit_code: int = 0,
) -> Path:
    script = (
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        f"capture_path = {str(capture_file)!r}\n"
        "rec = {'argv': sys.argv[1:], 'cwd': os.getcwd()}\n"
        "with open(capture_path, 'a', encoding='utf-8') as fh:\n"
        "    fh.write(json.dumps(rec) + '\\n')\n"
        f"for line in {stream_lines!r}:\n"
        "    sys.stdout.write(line + '\\n')\n"
        "sys.stdout.flush()\n"
        f"raise SystemExit({exit_code})\n"
    )
    return _write_executable(tmp_path / name, script)


def _make_fake_oc_script(
    tmp_path: Path,
    *,
    name: str = "fake_oc",
    capture_file: Path,
    session_id: str | None = "session-oc-001",
    exit_code: int = 0,
) -> Path:
    script = (
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "args = sys.argv[1:]\n"
        "if args == ['--version']:\n"
        "    print('opencode 1.18.27')\n"
        "    raise SystemExit(0)\n"
        "if args == ['debug', 'config']:\n"
        "    print(os.environ.get('OPENCODE_CONFIG_CONTENT', '{}'))\n"
        "    raise SystemExit(0)\n"
        f"capture_path = {str(capture_file)!r}\n"
        "rec = {\n"
        "    'argv': args,\n"
        "    'cwd': os.getcwd(),\n"
        "    'opencode_config_content': os.environ.get('OPENCODE_CONFIG_CONTENT'),\n"
        "}\n"
        "with open(capture_path, 'a', encoding='utf-8') as fh:\n"
        "    fh.write(json.dumps(rec) + '\\n')\n"
        f"sid = {session_id!r}\n"
        "if sid:\n"
        "    print(json.dumps({'type': 'text', 'sessionID': sid, 'part': {'text': 'ok'}}))\n"
        f"raise SystemExit({exit_code})\n"
    )
    return _write_executable(tmp_path / name, script)


# ---------------------------------------------------------------------------
# E-01 / V-01: Repeatable --add-dir across runners
# ---------------------------------------------------------------------------


class TestAddDirCapabilities:
    def test_normalize_add_dirs_resolves_deduplicates_and_refuses_invalid(
        self, tmp_path: Path
    ) -> None:
        dir_a = tmp_path / "dir_a"
        dir_b = tmp_path / "dir_b"
        dir_a.mkdir()
        dir_b.mkdir()
        symlink_a = tmp_path / "link_a"
        symlink_a.symlink_to(dir_a, target_is_directory=True)

        assert runner_shared.normalize_add_dirs(None) == []
        assert runner_shared.normalize_add_dirs([]) == []

        normalized = runner_shared.normalize_add_dirs(
            [str(dir_a), str(symlink_a), str(dir_b), str(dir_a)]
        )
        assert normalized == [str(dir_a.resolve()), str(dir_b.resolve())]

        with pytest.raises(runner_shared.DriverError, match="empty"):
            runner_shared.normalize_add_dirs(["   "])

        with pytest.raises(runner_shared.DriverError, match="does not exist"):
            runner_shared.normalize_add_dirs([str(tmp_path / "missing_dir")])

        regular_file = tmp_path / "plain.txt"
        regular_file.write_text("hi", encoding="utf-8")
        with pytest.raises(runner_shared.DriverError, match="not a directory"):
            runner_shared.normalize_add_dirs([str(regular_file)])

    def test_parsers_register_repeatable_add_dir_on_both_hosts(
        self, tmp_path: Path
    ) -> None:
        d1 = str(tmp_path / "d1")
        d2 = str(tmp_path / "d2")

        agy_start = agy_runner.build_parser().parse_args(
            ["start", "abc123", "--add-dir", d1, "--add-dir", d2]
        )
        assert agy_start.add_dirs == [d1, d2]

        oc_start = oc_runner.build_parser().parse_args(
            ["start", "abc123", "--add-dir", d1, "--add-dir", d2]
        )
        assert oc_start.add_dirs == [d1, d2]

        agy_prompt = agy_runner.build_prompt_parser().parse_args(
            ["--add-dir", d1, "--add-dir", d2, "hello"]
        )
        assert agy_prompt.add_dirs == [d1, d2]

        oc_prompt = oc_runner.build_prompt_parser().parse_args(
            ["--add-dir", d1, "--add-dir", d2, "hello"]
        )
        assert oc_prompt.add_dirs == [d1, d2]

        codex_start = codex_runner.build_parser().parse_args(
            ["start", "abc123", "--add-dir", d1, "--add-dir", d2]
        )
        assert codex_start.add_dirs == [d1, d2]

        codex_prompt = codex_runner.build_prompt_parser().parse_args(
            ["--add-dir", d1, "--add-dir", d2, "hello"]
        )
        assert codex_prompt.add_dirs == [d1, d2]

    def test_initialize_run_core_freezes_add_dirs_and_fails_closed_before_durable_state(
        self, tmp_path: Path
    ) -> None:
        from tests.record_builder import RecordBuilder

        repo = _init_git_repo(tmp_path)
        ext1 = tmp_path / "ext1"
        ext2 = tmp_path / "ext2"
        ext1.mkdir()
        ext2.mkdir()
        builder = RecordBuilder(repo)
        plan_path = builder.plan(
            id6="abc123",
            set="demo",
            order=1,
            slug="sample",
            status="approved",
            readiness="go-pending-approval",
            approval="2026-12-05, human",
            title="Sample plan",
        )
        assert isinstance(plan_path, Path) and plan_path.is_file()
        env = clean_git_env()
        subprocess.run(["git", "add", "."], cwd=repo, env=env, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "commit approved plan"],
            cwd=repo,
            env=env,
            check=True,
        )

        # Invalid --add-dir must fail before minting any run dir.
        bad_args = agy_runner.build_parser().parse_args(
            [
                "start",
                "abc123",
                "--repo",
                str(repo),
                "--prepare-only",
                "--add-dir",
                str(tmp_path / "does-not-exist"),
            ]
        )
        with pytest.raises(runner_shared.DriverError, match="does not exist"):
            agy_runner.initialize_run(bad_args)
        assert list((repo / ".aw" / "records" / "runs").iterdir()) == []

        # Valid duplicate --add-dir freezes resolved & deduplicated into state.json for resume on both hosts.
        good_agy_args = agy_runner.build_parser().parse_args(
            [
                "start",
                "abc123",
                "--repo",
                str(repo),
                "--prepare-only",
                "--add-dir",
                str(ext1),
                "--add-dir",
                str(ext1),
                "--add-dir",
                str(ext2),
            ]
        )
        agy_run_dir = agy_runner.initialize_run(good_agy_args)
        assert runner_shared.load_state(agy_run_dir)["options"]["add_dirs"] == [
            str(ext1.resolve()),
            str(ext2.resolve()),
        ]

        good_oc_args = oc_runner.build_parser().parse_args(
            [
                "start",
                "abc123",
                "--repo",
                str(repo),
                "--prepare-only",
                "--add-dir",
                str(ext2),
                "--add-dir",
                str(ext1),
                "--add-dir",
                str(ext2),
            ]
        )
        oc_run_dir = oc_runner.initialize_run(good_oc_args)
        assert runner_shared.load_state(oc_run_dir)["options"]["add_dirs"] == [
            str(ext2.resolve()),
            str(ext1.resolve()),
        ]

        bad_codex_args = codex_runner.build_parser().parse_args(
            [
                "start",
                "abc123",
                "--repo",
                str(repo),
                "--prepare-only",
                "--add-dir",
                str(tmp_path / "does-not-exist"),
            ]
        )
        with pytest.raises(runner_shared.DriverError, match="does not exist"):
            codex_runner.initialize_run(bad_codex_args)

        good_codex_args = codex_runner.build_parser().parse_args(
            [
                "start",
                "abc123",
                "--repo",
                str(repo),
                "--prepare-only",
                "--add-dir",
                str(ext1),
                "--add-dir",
                str(ext2),
                "--add-dir",
                str(ext1),
            ]
        )
        codex_run_dir = codex_runner.initialize_run(good_codex_args)
        assert runner_shared.load_state(codex_run_dir)["options"]["add_dirs"] == [
            str(ext1.resolve()),
            str(ext2.resolve()),
        ]

    def test_agy_run_turn_and_prompt_forward_add_dir_argv(self, tmp_path: Path) -> None:
        repo = _init_git_repo(tmp_path)
        ext1 = tmp_path / "ext_one"
        ext2 = tmp_path / "ext_two"
        ext1.mkdir()
        ext2.mkdir()
        capture = tmp_path / "agy_calls.jsonl"
        fake_agy = _make_fake_agy_script(
            tmp_path,
            capture_file=capture,
            stream_lines=[
                json.dumps(
                    {
                        "event": "result",
                        "result": {
                            "status": "SUCCESS",
                            "conversation_id": "conv_add_dir",
                        },
                    }
                )
            ],
        )

        # 1. Direct queue-turn call (simulating resumed state with frozen add_dirs).
        run_dir = repo / ".aw" / "records" / "runs" / "run-add-dir-queue"
        run_dir.mkdir(parents=True, exist_ok=True)
        prompt_path = run_dir / "prompt.md"
        prompt_path.write_text("queue prompt", encoding="utf-8")
        state = {
            "run_id": "run-add-dir-queue",
            "repo": str(repo),
            "queue": [],
            "options": {
                "agy_executable": str(fake_agy),
                "output_mode": "quiet",
                "stall_timeout": 0,
                "add_dirs": [str(ext1.resolve()), str(ext2.resolve())],
            },
        }
        item = {"position": 1, "id6": "abc123", "setid": "demo", "attempts": []}
        rc, sid, _log, argv = agy_runner.run_agy_turn(
            state,
            run_dir,
            item,
            prompt_path=prompt_path,
            attempt_no=1,
            session_id=None,
            use_continue=False,
        )
        assert rc == 0
        assert sid == "conv_add_dir"
        pairs = [
            (argv[i], argv[i + 1])
            for i in range(len(argv) - 1)
            if argv[i] == "--add-dir"
        ]
        assert pairs == [
            ("--add-dir", str(ext1.resolve())),
            ("--add-dir", str(ext2.resolve())),
        ]

        # 2. Ad-hoc prompt turn via aw agy prompt.
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            prompt_rc = agy_runner.main_prompt(
                [
                    "--repo",
                    str(repo),
                    "--agy",
                    str(fake_agy),
                    "--quiet",
                    "--stall-timeout",
                    "0",
                    "--add-dir",
                    str(ext1),
                    "--add-dir",
                    str(ext1),
                    "--add-dir",
                    str(ext2),
                    "hello with dirs",
                ]
            )
        assert prompt_rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK, err.getvalue()
        records = [
            json.loads(line)
            for line in capture.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert len(records) == 2
        prompt_argv = records[1]["argv"]
        prompt_pairs = [
            (prompt_argv[i], prompt_argv[i + 1])
            for i in range(len(prompt_argv) - 1)
            if prompt_argv[i] == "--add-dir"
        ]
        assert prompt_pairs == [
            ("--add-dir", str(ext1.resolve())),
            ("--add-dir", str(ext2.resolve())),
        ]

    def test_opencode_permission_policy_isolated_vs_non_isolated_with_add_dirs(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path)
        lane = _init_git_repo(tmp_path, name="lane")
        ext1 = (tmp_path / "ext_oc_1").resolve()
        ext2 = (tmp_path / "ext_oc_2").resolve()
        ext1.mkdir()
        ext2.mkdir()
        capture = tmp_path / "oc_calls.jsonl"
        fake_oc = _make_fake_oc_script(tmp_path, capture_file=capture)

        run_dir = repo / ".aw" / "records" / "runs" / "run-oc-add-dir"
        run_dir.mkdir(parents=True, exist_ok=True)
        prompt_path = run_dir / "prompt.md"
        prompt_path.write_text("check dirs", encoding="utf-8")
        item = {"position": 1, "id6": "abc123", "setid": "demo", "attempts": []}

        # Isolated turn with add_dirs + pre-existing operator config.
        state_iso = {
            "run_id": "run-oc-add-dir",
            "repo": str(repo),
            "queue": [item],
            "options": {
                "opencode": str(fake_oc),
                "output_mode": "quiet",
                "stall_timeout": 0,
                "add_dirs": [str(ext1), str(ext2)],
            },
        }
        with mock.patch.dict(
            os.environ,
            {
                lane_containment.OPENCODE_RUNTIME_CONFIG_ENV: json.dumps(
                    {"theme": "custom", "permission": {"bash": "allow"}}
                )
            },
            clear=False,
        ):
            rc_iso, _sid, _log, _argv = oc_runner.run_opencode(
                state_iso,
                run_dir,
                item,
                plan_path=None,
                prompt_path=prompt_path,
                attempt_no=1,
                work_dir=str(lane),
            )
        assert rc_iso == 0

        # Non-isolated turn with add_dirs preserves NON_ISOLATED_PERMISSION_POLICY.
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(lane_containment.OPENCODE_RUNTIME_CONFIG_ENV, None)
            rc_noniso, _sid2, _log2, _argv2 = oc_runner.run_opencode(
                state_iso,
                run_dir,
                item,
                plan_path=None,
                prompt_path=prompt_path,
                attempt_no=2,
                work_dir=None,
            )
        assert rc_noniso == 0

        # Isolated turn WITHOUT add_dirs preserves scalar deny.
        state_iso_plain = {
            **state_iso,
            "options": {**state_iso["options"], "add_dirs": []},
        }
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(lane_containment.OPENCODE_RUNTIME_CONFIG_ENV, None)
            rc_plain, _sid3, _log3, _argv3 = oc_runner.run_opencode(
                state_iso_plain,
                run_dir,
                item,
                plan_path=None,
                prompt_path=prompt_path,
                attempt_no=3,
                work_dir=str(lane),
            )
        assert rc_plain == 0

        records = [
            json.loads(line)
            for line in capture.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert len(records) == 3

        iso_cfg = json.loads(records[0]["opencode_config_content"])
        assert iso_cfg["theme"] == "custom"
        assert iso_cfg["permission"]["bash"] == "allow"
        assert iso_cfg["permission"]["question"] == "deny"
        assert iso_cfg["permission"]["external_directory"] == {
            "*": "deny",
            str(ext1): "allow",
            f"{ext1}/*": "allow",
            str(ext2): "allow",
            f"{ext2}/*": "allow",
        }

        # Policy observation conforms on matching nested map and flags override.
        expected_policy = lane_containment.lane_permission_policy(
            [str(ext1), str(ext2)]
        )
        obs_ok = lane_containment.evaluate_policy_observation(
            json.dumps(iso_cfg), expected_policy, host_version="1.18.27"
        )
        assert obs_ok.result == lane_containment.POLICY_OBSERVED
        assert obs_ok.conforms is True
        obs_bad = lane_containment.evaluate_policy_observation(
            json.dumps(
                {"permission": {"external_directory": "allow", "question": "deny"}}
            ),
            expected_policy,
            host_version="1.18.27",
        )
        assert obs_bad.conforms is False

        # Non-isolated preserves question=deny and does NOT inject "*": "deny".
        noniso_cfg = json.loads(records[1]["opencode_config_content"])
        assert noniso_cfg["permission"] == {"question": "deny"}

        # Isolated without add_dirs keeps scalar external_directory=deny.
        plain_cfg = json.loads(records[2]["opencode_config_content"])
        assert plain_cfg["permission"] == {
            "external_directory": "deny",
            "question": "deny",
        }

    def test_opencode_hardened_sandbox_refuses_add_dir_in_queue_and_prompt(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _init_git_repo(tmp_path)
        lane = _init_git_repo(tmp_path, name="lane_hard")
        ext_dir = (tmp_path / "ext_hard").resolve()
        ext_dir.mkdir()

        caps = host_sandbox_profile.HostSandboxCapabilities(
            supports_os_sandbox=True,
        )
        monkeypatch.setattr(
            oc_runner,
            "detect_host_capabilities",
            lambda _host="opencode": caps,
        )

        # Direct _apply_execution_profile refusal.
        state = {
            "run_id": "run-hard-add-dir",
            "repo": str(repo),
            "options": {
                "execution_profile": "hardened",
                "add_dirs": [str(ext_dir)],
            },
        }
        item = {"id6": "abc123", "setid": "demo", "position": 1}
        with pytest.raises(host_sandbox_profile.SandboxProfileError, match="--add-dir"):
            oc_runner._apply_execution_profile(
                state, item, ["opencode", "run"], str(lane), str(lane)
            )

        # Ad-hoc prompt turn propagates resolved.execution_profile and refuses with SandboxProfileError.
        capture = tmp_path / "oc_hard_calls.jsonl"
        fake_oc = _make_fake_oc_script(tmp_path, capture_file=capture)
        hardened_resolved = runner_profiles.ResolvedLaunch(
            runner="oc",
            model="test/model",
            variant=None,
            agent=None,
            validate=False,
            requested_profile="hard",
            applied_profile="hard",
            config_source=str(tmp_path / "profiles.json"),
            config_present=True,
            config_digest="deadbeef",
            provenance={"model": "profile"},
            execution_profile="hardened",
        )
        monkeypatch.setattr(
            oc_runner, "resolve_launch_profile", lambda _args: hardened_resolved
        )

        with pytest.raises(host_sandbox_profile.SandboxProfileError, match="--add-dir"):
            oc_runner.main_prompt(
                [
                    "--repo",
                    str(repo),
                    "--opencode",
                    str(fake_oc),
                    "--quiet",
                    "--isolate-worktree",
                    "--add-dir",
                    str(ext_dir),
                    "should refuse",
                ]
            )
        assert not capture.exists()

    def test_codex_run_turn_prompt_and_hardened_sandbox_add_dir_parity(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        repo = _init_git_repo(tmp_path, name="repo_codex_add_dir")
        lane = _init_git_repo(tmp_path, name="lane_codex_add_dir")
        ext1 = (tmp_path / "ext_codex_1").resolve()
        ext2 = (tmp_path / "ext_codex_2").resolve()
        ext1.mkdir()
        ext2.mkdir()
        install = install_fake_codex_cli(
            tmp_path / "fake_codex_add_dir",
            codex_qualified_scenario(),
        )

        # 1. Fresh queue turn forwards repeatable --add-dir to `codex exec --json`.
        run_dir = repo / ".aw" / "records" / "runs" / "run-codex-add-dir"
        run_dir.mkdir(parents=True, exist_ok=True)
        prompt_path = run_dir / "prompt.md"
        prompt_path.write_text("codex queue prompt", encoding="utf-8")
        state: dict[str, Any] = {
            "run_id": "run-codex-add-dir",
            "repo": str(repo),
            "queue": [],
            "codex_session_worktrees": {},
            "options": {
                "codex_executable": str(install.executable),
                "output_mode": "quiet",
                "stall_timeout": 0,
                "add_dirs": [str(ext1), str(ext2)],
            },
        }
        item = {"position": 1, "id6": "abc123", "setid": "demo", "attempts": []}
        rc, sid, _log, argv = codex_runner.run_codex_turn(
            state,
            run_dir,
            item,
            prompt_path=prompt_path,
            attempt_no=1,
            session_id=None,
            use_continue=False,
            work_dir=str(lane),
        )
        assert rc == 0
        assert sid is not None
        pairs = [
            (argv[i], argv[i + 1])
            for i in range(len(argv) - 1)
            if argv[i] == "--add-dir"
        ]
        assert pairs == [
            ("--add-dir", str(ext1)),
            ("--add-dir", str(ext2)),
        ]

        # 2. Resumed queue turn encodes add_dirs via `-c sandbox_workspace_write.writable_roots=...`
        #    and never emits `--add-dir` on `codex exec resume`.
        rc_res, sid_res, _log_res, argv_res = codex_runner.run_codex_turn(
            state,
            run_dir,
            item,
            prompt_path=prompt_path,
            attempt_no=2,
            session_id=sid,
            use_continue=False,
            work_dir=str(lane),
        )
        assert rc_res == 0
        assert sid_res == sid
        assert "--add-dir" not in argv_res
        expected_roots = f"sandbox_workspace_write.writable_roots={json.dumps([str(ext1), str(ext2)])}"
        assert expected_roots in argv_res

        # 3. Ad-hoc prompt turn via codex_runner.main_prompt deduplicates and forwards --add-dir.
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            prompt_rc = codex_runner.main_prompt(
                [
                    "--repo",
                    str(repo),
                    "--codex",
                    str(install.executable),
                    "--quiet",
                    "--stall-timeout",
                    "0",
                    "--add-dir",
                    str(ext1),
                    "--add-dir",
                    str(ext1),
                    "--add-dir",
                    str(ext2),
                    "hello codex with dirs",
                ]
            )
        assert prompt_rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK, err.getvalue()
        invocations = install.read_invocations()
        assert invocations[-1]["add_dirs"] == [str(ext1), str(ext2)]

        # 4. Hardened execution profile refuses --add-dir fail-closed with SandboxProfileError.
        caps = host_sandbox_profile.HostSandboxCapabilities(supports_os_sandbox=True)
        monkeypatch.setattr(
            codex_runner,
            "detect_host_capabilities",
            lambda _host="codex": caps,
        )
        hard_state = {
            "run_id": "run-codex-hard-add-dir",
            "repo": str(repo),
            "options": {
                "execution_profile": "hardened",
                "add_dirs": [str(ext1)],
            },
        }
        with pytest.raises(host_sandbox_profile.SandboxProfileError, match="--add-dir"):
            codex_runner._apply_execution_profile(
                hard_state, item, ["codex", "exec", "--json"], str(lane), str(lane)
            )


# ---------------------------------------------------------------------------
# E-02 / V-02: Shared same-session Turn-2 prompt audit
# ---------------------------------------------------------------------------


class TestSharedTurn2PromptAudit:
    def test_packaged_prompt_audit_template_is_host_neutral_and_project_agnostic(
        self,
    ) -> None:
        text = runner_shared.load_adhoc_prompt_audit_text()
        assert "skeptical verification" in text.lower()
        assert "<!--" not in text
        # Host-neutral & project-agnostic (P7): no agy write_to_file/brain rule or repo make test hardcoding.
        assert "write_to_file" not in text
        assert "brain dir" not in text.lower()
        assert "make test" not in text
        assert "~40s" not in text

    @pytest.mark.parametrize("host", ["agy", "oc", "codex"])
    @pytest.mark.parametrize("audit_flag", ["--audit", "--verify"])
    def test_audit_flag_runs_turn2_in_same_session_and_same_isolated_worktree(
        self,
        tmp_path: Path,
        host: str,
        audit_flag: str,
    ) -> None:
        repo = _init_git_repo(tmp_path, name=f"repo_{host}_{audit_flag.strip('-')}")
        calls: list[dict[str, Any]] = []

        def fake_spawn(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            *args: Any,
            **kwargs: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            prompt_path = kwargs["prompt_path"]
            attempt_no = kwargs["attempt_no"]
            suffix = kwargs.get("log_suffix", "")
            session_arg = kwargs.get("resume_session" if host == "oc" else "session_id")
            calls.append(
                {
                    "attempt_no": attempt_no,
                    "suffix": suffix,
                    "session_id": session_arg,
                    "use_continue": kwargs.get("use_continue"),
                    "work_dir": kwargs.get("work_dir"),
                    "prompt_text": prompt_path.read_text(encoding="utf-8"),
                }
            )
            log_path = runner_shared.attempt_log_path(
                run_dir, item, attempt_no, suffix=suffix
            )
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, "session-turn1-exact", log_path, [host]

        out, err = io.StringIO(), io.StringIO()
        if host == "agy":
            patch_target = mock.patch.object(
                agy_runner, "run_agy_turn", side_effect=fake_spawn
            )
            entry = agy_runner.main_prompt
        elif host == "codex":
            patch_target = mock.patch.object(
                codex_runner, "run_codex_turn", side_effect=fake_spawn
            )
            entry = codex_runner.main_prompt
        else:
            patch_target = mock.patch.object(
                oc_runner, "run_opencode", side_effect=fake_spawn
            )
            entry = oc_runner.main_prompt
        argv = [
            "--repo",
            str(repo),
            "--isolate-worktree",
            audit_flag,
            "Implement feature X",
        ]

        with patch_target, redirect_stdout(out), redirect_stderr(err):
            rc = entry(argv)

        assert rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK, err.getvalue()
        assert len(calls) == 2
        assert calls[0]["prompt_text"] == "Implement feature X"
        assert calls[0]["session_id"] is None
        assert calls[0]["work_dir"] is not None
        assert calls[1]["session_id"] == "session-turn1-exact"
        assert calls[1]["use_continue"] is False
        assert calls[1]["work_dir"] == calls[0]["work_dir"]
        assert calls[1]["suffix"] == "audit"
        assert calls[1]["prompt_text"] == runner_shared.load_adhoc_prompt_audit_text()

    @pytest.mark.parametrize("host", ["agy", "oc", "codex"])
    def test_audit_skips_turn2_when_turn1_fails(
        self, tmp_path: Path, host: str
    ) -> None:
        repo = _init_git_repo(tmp_path, name=f"repo_fail_{host}")
        calls: list[int] = []

        def fake_spawn(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            *args: Any,
            **kwargs: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            calls.append(kwargs["attempt_no"])
            log_path = runner_shared.attempt_log_path(
                run_dir, item, kwargs["attempt_no"], suffix=kwargs.get("log_suffix", "")
            )
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 7, "session-failed-t1", log_path, [host]

        out, err = io.StringIO(), io.StringIO()
        target = (
            agy_runner
            if host == "agy"
            else (codex_runner if host == "codex" else oc_runner)
        )
        fn_name = (
            "run_agy_turn"
            if host == "agy"
            else ("run_codex_turn" if host == "codex" else "run_opencode")
        )
        with (
            mock.patch.object(target, fn_name, side_effect=fake_spawn),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = target.main_prompt(["--repo", str(repo), "--audit", "failing task"])
        assert rc == 7
        assert calls == [1]

    @pytest.mark.parametrize("host", ["agy", "oc", "codex"])
    def test_audit_refuses_turn2_fail_closed_when_turn1_returns_no_session_id(
        self, tmp_path: Path, host: str
    ) -> None:
        repo = _init_git_repo(tmp_path, name=f"repo_nosid_{host}")
        calls: list[int] = []

        def fake_spawn(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            *args: Any,
            **kwargs: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            calls.append(kwargs["attempt_no"])
            log_path = runner_shared.attempt_log_path(
                run_dir, item, kwargs["attempt_no"], suffix=kwargs.get("log_suffix", "")
            )
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, None, log_path, [host]

        out, err = io.StringIO(), io.StringIO()
        target = (
            agy_runner
            if host == "agy"
            else (codex_runner if host == "codex" else oc_runner)
        )
        fn_name = (
            "run_agy_turn"
            if host == "agy"
            else ("run_codex_turn" if host == "codex" else "run_opencode")
        )
        with (
            mock.patch.object(target, fn_name, side_effect=fake_spawn),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = target.main_prompt(["--repo", str(repo), "--audit", "no session"])
        assert rc == 2
        assert calls == [1]
        assert "session_id" in err.getvalue()

    @pytest.mark.parametrize("host", ["agy", "oc", "codex"])
    @pytest.mark.parametrize("only_flag", ["--verify-only", "--audit-only"])
    @pytest.mark.parametrize(
        "session_args,expected_sid,expected_continue",
        [
            (["--session", "session-existing-99"], "session-existing-99", False),
            (["--continue"], None, True),
        ],
    )
    def test_verify_only_skips_turn1_and_requires_no_prompt_text(
        self,
        tmp_path: Path,
        host: str,
        only_flag: str,
        session_args: list[str],
        expected_sid: str | None,
        expected_continue: bool,
    ) -> None:
        repo = _init_git_repo(
            tmp_path,
            name=f"repo_vo_{host}_{only_flag.strip('-')}_{expected_continue}",
        )
        calls: list[dict[str, Any]] = []

        def fake_spawn(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            *args: Any,
            **kwargs: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            calls.append(
                {
                    "session_id": kwargs.get(
                        "resume_session" if host == "oc" else "session_id"
                    ),
                    "use_continue": kwargs.get("use_continue"),
                    "suffix": kwargs.get("log_suffix", ""),
                    "prompt_text": kwargs["prompt_path"].read_text(encoding="utf-8"),
                }
            )
            log_path = runner_shared.attempt_log_path(
                run_dir, item, kwargs["attempt_no"], suffix=kwargs.get("log_suffix", "")
            )
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, expected_sid or "session-cont-1", log_path, [host]

        out, err = io.StringIO(), io.StringIO()
        target = (
            agy_runner
            if host == "agy"
            else (codex_runner if host == "codex" else oc_runner)
        )
        fn_name = (
            "run_agy_turn"
            if host == "agy"
            else ("run_codex_turn" if host == "codex" else "run_opencode")
        )

        class _TTYStdin(io.StringIO):
            def isatty(self) -> bool:
                return True

        with (
            mock.patch.object(target, fn_name, side_effect=fake_spawn),
            mock.patch.object(sys, "stdin", _TTYStdin("")),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = target.main_prompt(["--repo", str(repo), only_flag, *session_args])

        if host == "codex" and expected_continue:
            # Codex CLI requires an explicit --session <THREAD_ID>; bare --continue fails closed.
            assert rc == 2
            assert calls == []
            assert "--session" in err.getvalue()
            return

        assert rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK, err.getvalue()
        assert len(calls) == 1
        assert calls[0]["session_id"] == expected_sid
        assert calls[0]["use_continue"] is expected_continue
        assert calls[0]["suffix"] == "audit"
        assert calls[0]["prompt_text"] == runner_shared.load_adhoc_prompt_audit_text()

    @pytest.mark.parametrize("host", ["agy", "oc", "codex"])
    def test_invalid_audit_flag_combinations_fail_closed_exit_2(
        self, tmp_path: Path, host: str
    ) -> None:
        repo = _init_git_repo(tmp_path, name=f"repo_badflags_{host}")
        prompt_file = tmp_path / "p.md"
        prompt_file.write_text("file prompt", encoding="utf-8")
        target = (
            agy_runner
            if host == "agy"
            else (codex_runner if host == "codex" else oc_runner)
        )

        bad_invocations = [
            (["--repo", str(repo), "--verify-only"], "requires --session"),
            (["--repo", str(repo), "--audit-only"], "requires --session"),
            (
                [
                    "--repo",
                    str(repo),
                    "--verify-only",
                    "--session",
                    "s1",
                    "--isolate-worktree",
                ],
                "isolate-worktree",
            ),
            (
                ["--repo", str(repo), "--verify-only", "--session", "s1", "--audit"],
                "cannot be used together",
            ),
            (
                ["--repo", str(repo), "--audit-only", "--continue", "--verify"],
                "cannot be used together",
            ),
            (
                ["--repo", str(repo), "--verify-only", "--session", "s1", "inline"],
                "cannot be combined with inline prompt",
            ),
            (
                [
                    "--repo",
                    str(repo),
                    "--verify-only",
                    "--session",
                    "s1",
                    "-f",
                    str(prompt_file),
                ],
                "cannot be combined with inline prompt",
            ),
            (
                [
                    "--repo",
                    str(repo),
                    "--verify-only",
                    "--session",
                    "s1",
                    "--text",
                    "inline",
                ],
                ("cannot be combined with inline prompt", "--text"),
            ),
        ]
        for argv, expected_needles in bad_invocations:
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc = target.main_prompt(argv)
            assert rc == 2, f"{host} {argv} returned {rc}: {err.getvalue()}"
            needles = (
                (expected_needles,)
                if isinstance(expected_needles, str)
                else expected_needles
            )
            for needle in needles:
                assert needle in err.getvalue()
        assert list((repo / ".aw" / "records" / "runs").iterdir()) == []

    @pytest.mark.parametrize("host", ["agy", "oc", "codex"])
    def test_single_turn_default_behavior_preserved(
        self, tmp_path: Path, host: str
    ) -> None:
        repo = _init_git_repo(tmp_path, name=f"repo_single_{host}")
        calls: list[str] = []

        def fake_spawn(
            state: dict[str, Any],
            run_dir: Path,
            item: dict[str, Any],
            *args: Any,
            **kwargs: Any,
        ) -> tuple[int, str | None, Path, list[str]]:
            calls.append(kwargs["prompt_path"].read_text(encoding="utf-8"))
            log_path = runner_shared.attempt_log_path(
                run_dir, item, kwargs["attempt_no"], suffix=kwargs.get("log_suffix", "")
            )
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("", encoding="utf-8")
            return 0, "session-single", log_path, [host]

        out, err = io.StringIO(), io.StringIO()
        target = (
            agy_runner
            if host == "agy"
            else (codex_runner if host == "codex" else oc_runner)
        )
        fn_name = (
            "run_agy_turn"
            if host == "agy"
            else ("run_codex_turn" if host == "codex" else "run_opencode")
        )
        with (
            mock.patch.object(target, fn_name, side_effect=fake_spawn),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            rc = target.main_prompt(["--repo", str(repo), "just one turn"])
        assert rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK, err.getvalue()
        assert calls == ["just one turn"]


# ---------------------------------------------------------------------------
# E-03 / V-03: Antigravity exit-0 terminal result & write_to_file downgrade
# ---------------------------------------------------------------------------


class TestAgyWriteToFileRejectionClassification:
    def _run_turn_with_events(
        self,
        tmp_path: Path,
        *,
        repo: Path,
        work_dir: Path | None,
        events: list[dict[str, Any]],
        exit_code: int = 0,
    ) -> tuple[int, str]:
        run_dir = repo / ".aw" / "records" / "runs" / "run-result-classify"
        run_dir.mkdir(parents=True, exist_ok=True)
        prompt_path = run_dir / "prompt.md"
        prompt_path.write_text("do work", encoding="utf-8")
        capture = tmp_path / "agy_result_calls.jsonl"
        fake_agy = _make_fake_agy_script(
            tmp_path,
            name=f"fake_agy_{len(events)}_{exit_code}_{work_dir is not None}",
            capture_file=capture,
            stream_lines=[json.dumps(ev) for ev in events],
            exit_code=exit_code,
        )
        state = {
            "run_id": "run-result-classify",
            "repo": str(repo),
            "queue": [],
            "options": {
                "agy_executable": str(fake_agy),
                "output_mode": "quiet",
                "stall_timeout": 0,
            },
        }
        item = {
            "position": 1,
            "id6": "15ceh-vom86",
            "setid": "runnerspkg",
            "attempts": [],
        }
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            rc, _sid, _log, _argv = agy_runner.run_agy_turn(
                state,
                run_dir,
                item,
                prompt_path=prompt_path,
                attempt_no=1,
                session_id=None,
                use_continue=False,
                work_dir=str(work_dir) if work_dir is not None else None,
            )
        return rc, err_buf.getvalue()

    def test_benign_in_workspace_existing_file_downgrades_to_rc_0(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path, name="repo_benign")
        lane = _init_git_repo(tmp_path, name="lane_benign")
        written = lane / "src_file.py"
        written.write_text("x = 1\n", encoding="utf-8")

        error_msg = (
            f"declaring permissions: cortex tool write_to_file: {written} "
            "is not a valid artifact path; artifacts must be in /tmp/brain"
        )
        rc, stderr_text = self._run_turn_with_events(
            tmp_path,
            repo=repo,
            work_dir=lane,
            events=[
                {
                    "event": "result",
                    "result": {
                        "status": "ERROR",
                        "error": error_msg,
                        "conversation_id": "conv_benign",
                    },
                }
            ],
            exit_code=0,
        )
        assert rc == 0
        assert "downgraded benign sandboxed write_to_file rejection" in stderr_text
        assert "src_file.py" in stderr_text

    def test_out_of_workspace_write_rejection_fails_closed(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path, name="repo_outside")
        lane = _init_git_repo(tmp_path, name="lane_outside")
        # Exists on disk in main repo, but outside the active isolated lane work_dir.
        outside_file = repo / "main_only.txt"
        outside_file.write_text("outside\n", encoding="utf-8")

        error_msg = (
            f"cortex tool write_to_file: {outside_file} "
            "is not a valid artifact path; artifacts must be in /tmp/brain"
        )
        rc, stderr_text = self._run_turn_with_events(
            tmp_path,
            repo=repo,
            work_dir=lane,
            events=[
                {
                    "event": "result",
                    "result": {
                        "status": "ERROR",
                        "error": error_msg,
                        "conversation_id": "conv_outside",
                    },
                }
            ],
            exit_code=0,
        )
        assert rc == 1
        assert "terminal result failed" in stderr_text

    def test_missing_in_workspace_file_write_rejection_fails_closed(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path, name="repo_missing")
        missing = repo / "never_written.py"
        error_msg = (
            f"cortex tool write_to_file: {missing} "
            "is not a valid artifact path; artifacts must be in /tmp/brain"
        )
        rc, stderr_text = self._run_turn_with_events(
            tmp_path,
            repo=repo,
            work_dir=None,
            events=[
                {
                    "event": "result",
                    "result": {
                        "status": "ERROR",
                        "error": error_msg,
                        "conversation_id": "conv_missing",
                    },
                }
            ],
            exit_code=0,
        )
        assert rc == 1
        assert "terminal result failed" in stderr_text

    def test_non_matching_exit0_terminal_error_fails_closed(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path, name="repo_other_err")
        rc, stderr_text = self._run_turn_with_events(
            tmp_path,
            repo=repo,
            work_dir=None,
            events=[
                {
                    "event": "result",
                    "result": {
                        "status": "ERROR",
                        "error": "model quota exceeded",
                        "conversation_id": "conv_quota",
                    },
                }
            ],
            exit_code=0,
        )
        assert rc == 1
        assert "model quota exceeded" in stderr_text

    def test_exit0_with_success_or_no_result_event_stays_rc_0(
        self, tmp_path: Path
    ) -> None:
        repo = _init_git_repo(tmp_path, name="repo_ok")
        rc_success, _ = self._run_turn_with_events(
            tmp_path,
            repo=repo,
            work_dir=None,
            events=[
                {
                    "event": "result",
                    "result": {"status": "SUCCESS", "conversation_id": "conv_ok"},
                }
            ],
            exit_code=0,
        )
        assert rc_success == 0

        rc_no_result, _ = self._run_turn_with_events(
            tmp_path,
            repo=repo,
            work_dir=None,
            events=[{"event": "init", "init": {"conversation_id": "conv_stub"}}],
            exit_code=0,
        )
        assert rc_no_result == 0
