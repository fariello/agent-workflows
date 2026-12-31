"""Behavioral tests for the ``aw codex`` CLI namespace, profile handlers, and completion.

Covers IPD 42kuw-rib95 (codexrunner Order 04):
- Pre-parse verbatim list-argv forwarding for ``aw codex`` and ``aw openai-codex`` across
  ``runipd``, ``run``, ``prompt``, ``review``, and ``integrate``.
- Shared profile handlers (``add`` direct save + TTY wizard + non-TTY refusal, ``list`` empty
  guidance and ``EFFORT`` table, ``show``, ``remove``, ``default``, and ``validate-default``).
- Bare family-root ``--agent`` conformance and host-neutral help text updates.
- Dynamic and static completion without importing ``agent_workflows.runners.codex`` at CLI startup.
"""

from __future__ import annotations

import builtins
import contextlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from agent_workflows import (
    agent_schema,
    cli,
    completion,
    runner_profile_wizard as wiz,
    runner_profiles as rp,
)
from agent_workflows.runners import codex as codex_runner


def _capture_cli(argv: list[str]) -> tuple[int, str, str]:
    """Run ``cli.main(argv)`` in-process and capture exit code, stdout, and stderr."""
    out = io.StringIO()
    err = io.StringIO()
    code: int | str | None = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(argv)
        except SystemExit as exc:
            code = exc.code
    rc = int(code) if isinstance(code, int) else (0 if code is None else 1)
    return rc, out.getvalue(), err.getvalue()


class TestCodexCliForwarding:
    """Verify verbatim pre-parse forwarding and alias parity for ``aw codex``."""

    @pytest.mark.parametrize("host_tok", ["codex", "openai-codex"])
    @pytest.mark.parametrize("sub_tok", ["runipd", "run"])
    def test_runipd_and_run_forward_argv_verbatim(
        self,
        host_tok: str,
        sub_tok: str,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        captured: list[list[str]] = []

        def fake_main(argv: list[str] | None = None) -> int:
            captured.append(list(argv or []))
            return 0

        monkeypatch.setattr(codex_runner, "main", fake_main)
        rc = cli.main(
            [
                host_tok,
                sub_tok,
                "--prepare-only",
                "all",
                "--model",
                "gpt-5.3-codex",
                "--effort",
                "high",
            ]
        )
        assert rc == 0
        assert captured == [
            ["--prepare-only", "all", "--model", "gpt-5.3-codex", "--effort", "high"]
        ]

    @pytest.mark.parametrize("host_tok", ["codex", "openai-codex"])
    def test_prompt_forwards_argv_verbatim(
        self, host_tok: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: list[list[str]] = []

        def fake_main_prompt(argv: list[str] | None = None) -> int:
            captured.append(list(argv or []))
            return 0

        monkeypatch.setattr(codex_runner, "main_prompt", fake_main_prompt)
        rc = cli.main(
            [
                host_tok,
                "prompt",
                "--model",
                "gpt-5.3-codex",
                "--effort",
                "medium",
                "--text",
                "hello codex",
            ]
        )
        assert rc == 0
        assert captured == [
            ["--model", "gpt-5.3-codex", "--effort", "medium", "--text", "hello codex"]
        ]

    @pytest.mark.parametrize("host_tok", ["codex", "openai-codex"])
    def test_review_expands_via_shared_helper(
        self, host_tok: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: list[list[str]] = []

        def fake_main(argv: list[str] | None = None) -> int:
            captured.append(list(argv or []))
            return 0

        monkeypatch.setattr(codex_runner, "main", fake_main)

        assert cli.main([host_tok, "review"]) == 0
        assert cli.main([host_tok, "review", "42kuw-rib95", "--prepare-only"]) == 0
        assert captured == [
            cli.expand_host_review_argv([]),
            cli.expand_host_review_argv(["42kuw-rib95", "--prepare-only"]),
        ]

    @pytest.mark.parametrize("host_tok", ["codex", "openai-codex"])
    def test_integrate_expands_via_shared_helper(
        self, host_tok: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: list[list[str]] = []

        def fake_main(argv: list[str] | None = None) -> int:
            captured.append(list(argv or []))
            return 0

        monkeypatch.setattr(codex_runner, "main", fake_main)

        assert cli.main([host_tok, "integrate", "42kuw-rib95", "--dry-run"]) == 0
        assert captured == [
            cli.expand_host_integrate_argv(["42kuw-rib95", "--dry-run"])
        ]

    @pytest.mark.parametrize(
        "host_tok,runner_attr",
        [
            ("oc", "oc"),
            ("opencode", "oc"),
            ("agy", "agy"),
            ("antigravity", "agy"),
            ("kiro", "kiro"),
            ("kiro-cli", "kiro"),
            ("codex", "codex"),
            ("openai-codex", "codex"),
        ],
    )
    def test_host_plan_expands_via_shared_helper(
        self, host_tok: str, runner_attr: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import importlib

        captured: list[list[str]] = []

        def fake_main(argv: list[str] | None = None) -> int:
            captured.append(list(argv or []))
            return 0

        target_mod = importlib.import_module(f"agent_workflows.runners.{runner_attr}")
        monkeypatch.setattr(target_mod, "main", fake_main)

        assert cli.main([host_tok, "plan", "98vek-hot86", "--prepare-only"]) == 0
        assert cli.main([host_tok, "plan", "--help"]) == 0
        assert captured == [
            cli.expand_host_plan_argv(["98vek-hot86", "--prepare-only"]),
            ["--help"],
        ]
        assert captured[0] == ["98vek-hot86", "--prepare-only", "--action", "plan"]

    @pytest.mark.parametrize(
        "argv,expected_tokens",
        [
            (
                ["codex", "--help"],
                ["runipd", "prompt", "review", "plan", "integrate", "profile"],
            ),
            (["openai-codex", "--help"], ["runipd", "prompt", "profile"]),
            (["codex", "runipd", "--help"], ["start", "resume", "status", "integrate"]),
            (
                ["codex", "prompt", "--help"],
                ["--effort", "--sandbox", "--approval-policy"],
            ),
            (
                ["codex", "profile", "--help"],
                ["add", "list", "show", "remove", "default", "validate-default"],
            ),
            (
                ["codex", "profile", "add", "--help"],
                [
                    "--model",
                    "--effort",
                    "--validate",
                    "--no-validate",
                    "--replace",
                    "--dry-run",
                    "--yes",
                    "--set-default",
                ],
            ),
            (["profile", "--help"], ["codex/openai-codex"]),
            (["profile", "add", "--help"], ["codex/openai-codex", "Kiro and Codex"]),
            (["profile", "default-runner", "--help"], ["codex/openai-codex"]),
            (["research", "run", "--help"], ["codex"]),
            (["prompt", "run", "--help"], ["codex|openai-codex"]),
        ],
    )
    def test_help_text_surfaces_codex(
        self, argv: list[str], expected_tokens: list[str]
    ) -> None:
        rc, out, _ = _capture_cli(argv)
        assert rc == 0
        for tok in expected_tokens:
            assert tok in out, f"expected {tok!r} in help for {argv!r}"

    @pytest.mark.parametrize(
        "argv",
        [
            ["codex", "--agent"],
            ["openai-codex", "--agent"],
            ["codex", "profile", "--agent"],
        ],
    )
    def test_bare_family_roots_emit_valid_agent_record(self, argv: list[str]) -> None:
        rc, out, _ = _capture_cli(argv)
        assert rc == 2
        lines = [line for line in out.splitlines() if line.strip()]
        assert lines
        rec = json.loads(lines[-1])
        assert agent_schema.validate_agent_record(rec) == []
        assert rec["kind"] == "error"
        assert rec["outcome"] == "cannot-run"
        assert rec["exit"] == 2
        assert rec.get("next")


class TestCodexProfileHandlers:
    """Verify Codex profile CRUD, TTY wizard, EFFORT table rendering, and validate-default."""

    @pytest.fixture(autouse=True)
    def _isolated_profile_store(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.store_path = tmp_path / "runner-profiles.json"
        monkeypatch.setenv("AW_RUNNER_PROFILES_PATH", str(self.store_path))
        monkeypatch.setenv("NO_COLOR", "1")

    def test_empty_list_guidance(self) -> None:
        rc, out, err = _capture_cli(["codex", "profile", "list", "--no-color"])
        assert rc == 0, err
        assert "aw codex profile add" in out

        rc_json, out_json, _ = _capture_cli(["codex", "profile", "list", "--json"])
        assert rc_json == 0
        payload = json.loads(out_json)
        assert payload["data"]["count"] == 0
        assert payload["data"]["profiles"] == []

    def test_direct_add_list_show_default_remove_roundtrip(self) -> None:
        rc, out, err = _capture_cli(
            [
                "codex",
                "profile",
                "add",
                "codex-fast",
                "--model",
                "gpt-5.3-codex",
                "--effort",
                "high",
                "--set-default",
            ]
        )
        assert rc == 0, err
        assert "Saved. Use it with: aw codex run as codex-fast" in out
        assert "inert until made default" not in out

        # Codex-scoped table renders EFFORT without VARIANT or AGENT columns.
        rc_list, out_list, err_list = _capture_cli(
            ["codex", "profile", "list", "--no-color"]
        )
        assert rc_list == 0, err_list
        header_line = out_list.splitlines()[0]
        assert "NAME" in header_line
        assert "RUNNER" in header_line
        assert "MODEL" in header_line
        assert "EFFORT" in header_line
        assert "VARIANT" not in header_line
        assert "AGENT" not in header_line
        assert "codex-fast *" in out_list
        assert "gpt-5.3-codex" in out_list
        assert "high" in out_list

        # Host-neutral list also surfaces EFFORT when a Codex profile exists.
        rc_all, out_all, err_all = _capture_cli(["profile", "list", "--no-color"])
        assert rc_all == 0, err_all
        assert "EFFORT" in out_all.splitlines()[0]
        assert "codex-fast *" in out_all
        assert "* default Codex profile: codex-fast" in out_all

        # Alias `openai-codex profiles show` resolves the stored Codex profile.
        rc_show, out_show, err_show = _capture_cli(
            ["openai-codex", "profiles", "show", "codex-fast", "--json"]
        )
        assert rc_show == 0, err_show
        show_payload = json.loads(out_show)
        assert show_payload["data"]["profile"]["runner"] == "codex"
        assert show_payload["data"]["profile"]["model"] == "gpt-5.3-codex"
        assert show_payload["data"]["profile"]["effort"] == "high"

        # Removing the default Codex profile refuses without --clear-default.
        rc_rm_fail, _, _ = _capture_cli(["codex", "profile", "remove", "codex-fast"])
        assert rc_rm_fail == 2

        rc_rm_ok, _, err_rm = _capture_cli(
            ["codex", "profile", "remove", "codex-fast", "--clear-default"]
        )
        assert rc_rm_ok == 0, err_rm

        cfg = rp.load()
        assert "codex-fast" not in cfg.profiles
        assert cfg.default_profile_for("codex") is None

    def test_non_tty_add_without_model_refuses_cleanly(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(cli._term_mod, "is_interactive", lambda: False)
        rc, _, err = _capture_cli(["codex", "profile", "add"])
        assert rc == 2
        assert "no TTY and no --model" in err
        assert not self.store_path.exists()

    def test_tty_add_launches_codex_wizard(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(cli._term_mod, "is_interactive", lambda: True)
        discover_calls: list[bool] = []

        def fake_discover_codex_models(**_: Any) -> wiz.CodexModelCatalog:
            discover_calls.append(True)
            return wiz.CodexModelCatalog(
                models=("gpt-5.3-codex", "gpt-5.4"),
                source="codex-cache",
                reasoning_levels={"gpt-5.3-codex": ("low", "medium", "high")},
            )

        monkeypatch.setattr(wiz, "discover_codex_models", fake_discover_codex_models)

        answers = iter(
            [
                "codex-wiz",  # profile name
                "1",  # choose gpt-5.3-codex
                "4",  # reasoning effort: [4] high
                "y",  # confirm save
                "n",  # make default? No
                "n",  # make default runner? No
            ]
        )
        monkeypatch.setattr(builtins, "input", lambda _prompt="": next(answers))

        rc, out, err = _capture_cli(["codex", "profile", "add"])
        assert rc == 0, f"stdout={out}\nstderr={err}"
        assert discover_calls == [True]
        cfg = rp.load()
        assert "codex-wiz" in cfg.profiles
        prof = cfg.profiles["codex-wiz"]
        assert prof.runner == "codex"
        assert prof.model == "gpt-5.3-codex"
        assert prof.effort == "high"

    def test_validate_default_reports_codex_posture(self) -> None:
        rc_off, out_off, err_off = _capture_cli(
            ["codex", "profile", "validate-default", "off", "--json"]
        )
        assert rc_off == 0, err_off
        payload_off = json.loads(out_off)
        assert payload_off["data"]["resolved"]["codex"] is False

        rc_unset, out_unset, err_unset = _capture_cli(
            ["codex", "profile", "validate-default", "unset"]
        )
        assert rc_unset == 0, err_unset
        assert f"Codex:       on ({rp.PROVENANCE_SHIPPED})" in out_unset


class TestCodexCompletionAndLazyImport:
    """Verify dynamic/static completion for ``aw codex`` and lazy runner import."""

    def test_dynamic_completion_subcommands_aliases_flags_and_hooks(self) -> None:
        assert completion._COMMAND_ALIASES.get("openai-codex") == "codex"

        for host_tok in ("codex", "openai-codex"):
            subs = completion.complete_query(["aw", host_tok, ""], 2)
            for expected in ("runipd", "prompt", "review", "integrate", "profile"):
                assert expected in subs

            profile_subs = completion.complete_query(["aw", host_tok, "profile", ""], 3)
            for expected in (
                "add",
                "list",
                "show",
                "remove",
                "default",
                "validate-default",
            ):
                assert expected in profile_subs

            run_flags = completion.complete_query(["aw", host_tok, "run", "--"], 3)
            for flag in ("--model", "--effort", "--sandbox", "--prepare-only"):
                assert flag in run_flags

            prompt_flags = completion.complete_query(
                ["aw", host_tok, "prompt", "--"], 3
            )
            for flag in (
                "--effort",
                "--sandbox",
                "--approval-policy",
                "--add-dir",
                "--audit",
                "--verify-only",
            ):
                assert flag in prompt_flags

            status_vals = completion.complete_query(
                ["aw", host_tok, "run", "--not-status", "a"], 4
            )
            assert "approved" in status_vals

            review_status_vals = completion.complete_query(
                ["aw", host_tok, "review", "--status", "t"], 4
            )
            assert "to-review" in review_status_vals

        for verb in ("review", "exec", "plan"):
            host_choices = completion.complete_query(["aw", verb, "--host", ""], 3)
            assert host_choices == ["agy", "codex", "kiro", "oc"]

    def test_integrate_lane_completion(self) -> None:
        with mock.patch.object(
            completion,
            "lane_candidates",
            return_value=["42kuw-rib95", "aw/lane/42kuw-rib95"],
        ):
            for host_tok in ("codex", "openai-codex"):
                cands = completion.complete_query(
                    ["aw", host_tok, "integrate", "42"], 3
                )
                assert cands == ["42kuw-rib95"]

    def test_static_completion_scripts_include_codex(self) -> None:
        tree = completion.introspect_cli_tree(cli._build_parser())
        assert "codex" in tree["subcommands"]
        for gen in (
            completion.generate_bash_completion,
            completion.generate_zsh_completion,
            completion.generate_fish_completion,
        ):
            script = gen(tree)
            assert "codex" in script

    @pytest.mark.parametrize(
        "argv",
        [
            ["--version"],
            ["codex", "--help"],
            ["codex", "profile", "list", "--json"],
        ],
    )
    def test_unrelated_cli_startup_does_not_import_codex_runner(
        self, argv: list[str], tmp_path: Path
    ) -> None:
        code = (
            "import sys\n"
            "from agent_workflows import cli\n"
            f"argv = {argv!r}\n"
            "try:\n"
            "    cli.main(argv)\n"
            "except SystemExit:\n"
            "    pass\n"
            "assert 'agent_workflows.runners.codex' not in sys.modules, "
            "'agent_workflows.runners.codex was eagerly imported'\n"
            "print('LAZY_OK')\n"
        )
        env = dict(os.environ)
        env["AW_RUNNER_PROFILES_PATH"] = str(tmp_path / "runner-profiles.json")
        env["AW_NO_REEXEC"] = "1"
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        assert "LAZY_OK" in proc.stdout
