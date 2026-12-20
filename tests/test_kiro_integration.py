"""Offline behavioral integration tests for Kiro CLI V3 profiles, CLI routes, completion,
observability, commit attribution, and host capability reporting (`36gad-muc32`, `72zaw-gop28` R-07).

Conforms to `GUIDING_PRINCIPLES.md` P16 (observable behavior and outcomes only; zero AST or
source-text pins; zero live paid host calls).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest

from agent_workflows import (
    cli,
    completion,
    git_commit_helper,
    host_capability_registry as hcr,
    host_cmd,
    host_sandbox_profile as hsp,
    pwatch,
    run_analytics_sources,
    run_dashboard,
    run_dispatch,
    run_viewer,
    runner_profiles as rp,
    runner_shared,
    runners_monitor,
)
from agent_workflows.runners import kiro as kiro_runner
from tests.fake_kiro_cli import FakeKiroScenario, install_fake_kiro_cli


def _create_mini_repo_with_approved_plan(repo_dir: Path, id6: str = "kint01") -> Path:
    for cmd in (
        ["git", "init", "-q", str(repo_dir)],
        ["git", "-C", str(repo_dir), "config", "user.email", "test@example.invalid"],
        ["git", "-C", str(repo_dir), "config", "user.name", "Test"],
    ):
        subprocess.run(cmd, check=True)
    from tests.record_builder import RecordBuilder

    RecordBuilder(repo_dir).plan(
        id6=id6,
        title="Kiro integration test plan",
        slug="kiro-integration",
        when="2026-12-06",
        plan_role="child",
        set="ktest",
        order=1,
        status="approved",
        approval="2026-12-06, recorded via aw ipd set: status set to approved",
        readiness="go",
        scope_paths="src/",
        item_dependencies="none",
        priority="medium",
        work_kind="feature",
        author="test",
        highest_e_allocated="01",
        raw_fields={"Concern": "integration test.", "Scope": "src/"},
        body=(
            "## Goal\nVerify Kiro profile replay.\n\n"
            "## Detailed Implementation Checklist (TODO)\n"
            "- [ ] E-01 Create demo file.\n"
            "  - Depends on: none\n"
            "  - Expected outcome: demo file created.\n"
            "  - Execution state: pending\n\n"
            "## Project conventions discovered (Step 0)\n- demo convention.\n\n"
            "## Findings\ndemo findings.\n\n"
            "## Proposed changes (ordered, validatable)\n1. src/demo.txt: create it.\n\n"
            "## Deferred / out of scope (with reason)\nnone.\n\n"
            "## Scope check\n- Over-scope: none.\n- Under-scope: none.\n\n"
            "## Required tests / validation\nOffline fake Kiro check.\n\n"
            "## Spec / documentation sync\nN/A.\n\n"
            "## Open questions\nNone.\n\n"
            "## Validation and cross-check (verify before reporting done)\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: file exists.\n"
            "  - Observed evidence:\n"
            "  - Result: pending\n\n"
            "## Approval and execution gate\n- Size assessment: standard\n"
        ),
    )
    subprocess.run(["git", "add", "-A"], cwd=repo_dir, check=True)
    subprocess.run(["git", "commit", "-qm", "initial"], cwd=repo_dir, check=True)
    return repo_dir


class KiroRunnerProfilesTests(unittest.TestCase):
    """V-02: Kiro profile schema, effort validation, flat models, HOST_BINARIES guard, and CRUD."""

    @pytest.mark.core
    def test_kiro_registry_spec_and_allowed_keys_contract(self) -> None:
        self.assertIn("kiro", rp.RUNNER_REGISTRY)
        spec = rp.RUNNER_REGISTRY["kiro"]
        self.assertEqual(spec.name, "kiro")
        self.assertIn("kiro-cli", spec.aliases)
        self.assertFalse(spec.supports_variant)
        self.assertTrue(spec.supports_agent)
        self.assertTrue(spec.supports_effort)
        self.assertTrue(spec.validate_default)

        self.assertIn("effort", rp.ALLOWED_PROFILE_KEYS)
        self.assertEqual(
            rp.ALLOWED_PROFILE_KEYS & rp.FORBIDDEN_PROFILE_KEYS, frozenset()
        )

        # Canonicalization accepts kiro and its alias
        self.assertEqual(rp.canonical_runner("kiro"), "kiro")
        self.assertEqual(rp.canonical_runner("kiro-cli"), "kiro")
        self.assertEqual(rp.canonical_runner("KIRO"), "kiro")

    @pytest.mark.core
    def test_flat_model_accepted_for_kiro_without_weakening_oc(self) -> None:
        for model_id in ("claude-sonnet-4", "auto", "anthropic/claude-sonnet-4"):
            prof = rp.parse_profile(
                "kiro-fast",
                {
                    "runner": "kiro",
                    "model": model_id,
                    "effort": "high",
                    "agent": "code-exec",
                },
            )
            self.assertEqual(prof.runner, "kiro")
            self.assertEqual(prof.model, model_id)
            self.assertEqual(prof.effort, "high")
            self.assertEqual(prof.agent, "code-exec")

        # OpenCode still requires provider/model
        with self.assertRaises(rp.ProfileSchemaError):
            rp.parse_profile("bad-oc", {"runner": "oc", "model": "claude-sonnet-4"})

        # Shell-unsafe model IDs remain refused on Kiro
        with self.assertRaises(rp.ProfileSchemaError):
            rp.parse_profile(
                "bad-kiro-model",
                {"runner": "kiro", "model": "claude-sonnet-4; rm -rf /"},
            )

    @pytest.mark.core
    def test_effort_validation_and_cross_host_refusals(self) -> None:
        # Invalid effort tokens refused by FIELD_RE
        for bad_effort in ("", "high; echo pwn", "very high", "$(whoami)", "a/b"):
            with self.subTest(bad_effort=bad_effort):
                with self.assertRaises(rp.ProfileSchemaError):
                    rp.parse_profile(
                        "kiro-bad-effort",
                        {"runner": "kiro", "model": "auto", "effort": bad_effort},
                    )

        # effort refused on oc and agy on both store and resolve routes
        for host in ("oc", "agy"):
            with self.subTest(host=host, route="store"):
                with self.assertRaises(rp.ProfileSchemaError) as ctx:
                    rp.parse_profile(
                        "bad-effort-host",
                        {
                            "runner": host,
                            "model": "vendor/model",
                            "effort": "high",
                        },
                    )
                self.assertIn(host, str(ctx.exception))
            with self.subTest(host=host, route="resolve"):
                with self.assertRaises(rp.ProfileSchemaError) as ctx:
                    rp.resolve(rp.empty_config(), runner=host, effort="high")
                self.assertIn(host, str(ctx.exception))

        # variant refused on kiro on both store and resolve routes
        with self.assertRaises(rp.ProfileSchemaError):
            rp.parse_profile(
                "bad-kiro-variant",
                {"runner": "kiro", "model": "auto", "variant": "high"},
            )
        with self.assertRaises(rp.ProfileSchemaError):
            rp.resolve(rp.empty_config(), runner="kiro", variant="high")

        # Forbidden keys remain refused by name on Kiro profiles
        for forbidden_key in ("api_key", "args", "env", "permissions", "token"):
            with self.subTest(forbidden_key=forbidden_key):
                with self.assertRaises(rp.ProfileSchemaError) as ctx:
                    rp.parse_profile(
                        "kiro-forbidden",
                        {"runner": "kiro", "model": "auto", forbidden_key: "x"},
                    )
                self.assertIn("BY DESIGN", str(ctx.exception))

    @pytest.mark.core
    def test_tier5_host_binaries_excludes_kiro_so_v2_on_path_never_breaks_auto_detection(
        self,
    ) -> None:
        self.assertNotIn("kiro", rp.HOST_BINARIES)
        self.assertNotIn("kiro-cli", rp.HOST_BINARIES.values())

        cfg = rp.empty_config()

        # Machine with opencode + V2 kiro-cli on PATH still auto-detects oc cleanly
        resolved_oc = rp.resolve_for_state(
            cfg,
            "execute",
            env={},
            which=lambda b: f"/usr/bin/{b}" if b in ("opencode", "kiro-cli") else None,
        )
        self.assertEqual(resolved_oc.runner, "oc")
        self.assertEqual(resolved_oc.provenance["runner"], rp.PROVENANCE_PATH_DETECTED)

        # Machine with ONLY kiro-cli on PATH refuses Tier-5 auto-detection rather than launching V2
        with self.assertRaises(rp.ProfileResolutionError):
            rp.resolve_for_state(
                cfg,
                "execute",
                env={},
                which=lambda b: "/usr/bin/kiro-cli" if b == "kiro-cli" else None,
            )

        # Explicit selection via --host, AW_HOST, --as, states, or default_runner selects kiro
        prof = rp.parse_profile(
            "kiro-fast",
            {"runner": "kiro", "model": "claude-sonnet-4", "effort": "medium"},
        )
        cfg2 = rp.add_profile(cfg, "kiro-fast", prof)
        cfg2 = rp.set_state_profile(cfg2, "execute", "kiro-fast")

        r_host = rp.resolve_for_state(
            cfg, "execute", host="kiro", env={}, which=lambda _: None
        )
        self.assertEqual(r_host.runner, "kiro")
        self.assertTrue(r_host.validate)

        r_env = rp.resolve_for_state(
            cfg, "execute", env={"AW_HOST": "kiro"}, which=lambda _: None
        )
        self.assertEqual(r_env.runner, "kiro")

        r_state = rp.resolve_for_state(cfg2, "execute", env={}, which=lambda _: None)
        self.assertEqual(r_state.runner, "kiro")
        self.assertEqual(r_state.model, "claude-sonnet-4")
        self.assertEqual(r_state.effort, "medium")
        self.assertEqual(r_state.provenance["effort"], rp.PROVENANCE_STATE_PROFILE)

        r_named = rp.resolve_for_state(
            cfg2, "review", profile="kiro-fast", env={}, which=lambda _: None
        )
        self.assertEqual(r_named.runner, "kiro")
        self.assertEqual(r_named.effort, "medium")

        cfg_dr = rp.set_default_runner(cfg, "kiro")
        r_dr = rp.resolve_for_state(cfg_dr, "review", env={}, which=lambda _: None)
        self.assertEqual(r_dr.runner, "kiro")
        self.assertTrue(r_dr.validate)

    @pytest.mark.core
    def test_kiro_profile_cli_crud_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            env = {**os.environ, "XDG_CONFIG_HOME": td}
            with mock.patch.dict(os.environ, env, clear=True):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = cli.main(
                        [
                            "kiro",
                            "profile",
                            "add",
                            "kiro-fast",
                            "--model",
                            "claude-sonnet-4",
                            "--effort",
                            "high",
                            "--kiro-agent",
                            "custom-dev",
                            "--set-default",
                            "--yes",
                            "--json",
                        ]
                    )
                self.assertEqual(rc, 0, buf.getvalue())
                add_payload = json.loads(buf.getvalue())
                prof_data = add_payload["data"]["profile"]
                self.assertEqual(prof_data["runner"], "kiro")
                self.assertEqual(prof_data["model"], "claude-sonnet-4")
                self.assertEqual(prof_data["effort"], "high")
                self.assertEqual(prof_data["agent"], "custom-dev")
                self.assertEqual(add_payload["data"]["default_profile"], "kiro-fast")

                # Show profile
                buf_show = io.StringIO()
                with contextlib.redirect_stdout(buf_show):
                    rc_show = cli.main(
                        ["kiro", "profile", "show", "kiro-fast", "--json"]
                    )
                self.assertEqual(rc_show, 0)
                show_payload = json.loads(buf_show.getvalue())
                self.assertEqual(show_payload["data"]["profile"]["effort"], "high")
                self.assertTrue(show_payload["data"]["profile"]["is_default"])

                # List profiles (JSON and human table exposing EFFORT)
                buf_list = io.StringIO()
                with contextlib.redirect_stdout(buf_list):
                    rc_list = cli.main(["kiro", "profile", "list", "--json"])
                self.assertEqual(rc_list, 0)
                list_payload = json.loads(buf_list.getvalue())
                self.assertEqual(list_payload["data"]["count"], 1)
                self.assertEqual(list_payload["data"]["profiles"][0]["effort"], "high")

                buf_list_human = io.StringIO()
                with contextlib.redirect_stdout(buf_list_human):
                    rc_list_human = cli.main(["kiro", "profile", "list", "--no-color"])
                self.assertEqual(rc_list_human, 0)
                self.assertIn("EFFORT", buf_list_human.getvalue())
                self.assertIn("high", buf_list_human.getvalue())

                # Host-neutral aw profile add --host kiro --effort
                buf_neu = io.StringIO()
                with contextlib.redirect_stdout(buf_neu):
                    rc_neu = cli.main(
                        [
                            "profile",
                            "add",
                            "kiro-auto",
                            "--host",
                            "kiro",
                            "--model",
                            "auto",
                            "--effort",
                            "low",
                            "--yes",
                            "--json",
                        ]
                    )
                self.assertEqual(rc_neu, 0, buf_neu.getvalue())
                self.assertEqual(
                    json.loads(buf_neu.getvalue())["data"]["profile"]["effort"], "low"
                )

                buf_all_human = io.StringIO()
                with contextlib.redirect_stdout(buf_all_human):
                    rc_all_human = cli.main(["profile", "list", "--no-color"])
                self.assertEqual(rc_all_human, 0)
                self.assertIn("EFFORT", buf_all_human.getvalue())
                self.assertIn("low", buf_all_human.getvalue())

                # validate-default reports resolved Kiro posture in JSON and human output
                buf_vd_off = io.StringIO()
                with contextlib.redirect_stdout(buf_vd_off):
                    rc_vd_off = cli.main(
                        ["kiro", "profile", "validate-default", "off", "--json"]
                    )
                self.assertEqual(rc_vd_off, 0)
                vd_off_payload = json.loads(buf_vd_off.getvalue())
                self.assertFalse(vd_off_payload["data"]["resolved"]["kiro"])

                buf_vd_unset = io.StringIO()
                with contextlib.redirect_stdout(buf_vd_unset):
                    rc_vd_unset = cli.main(
                        ["kiro", "profile", "validate-default", "unset"]
                    )
                self.assertEqual(rc_vd_unset, 0)
                self.assertIn(
                    f"Kiro:        on ({rp.PROVENANCE_SHIPPED})",
                    buf_vd_unset.getvalue(),
                )

                # Remove default profile requires explicit --clear-default
                buf_rm_fail = io.StringIO()
                err_rm_fail = io.StringIO()
                with (
                    contextlib.redirect_stdout(buf_rm_fail),
                    contextlib.redirect_stderr(err_rm_fail),
                ):
                    rc_rm_fail = cli.main(
                        ["kiro", "profile", "remove", "kiro-fast", "--yes"]
                    )
                self.assertEqual(rc_rm_fail, 2)

                buf_rm = io.StringIO()
                with contextlib.redirect_stdout(buf_rm):
                    rc_rm = cli.main(
                        [
                            "kiro",
                            "profile",
                            "remove",
                            "kiro-fast",
                            "--clear-default",
                            "--yes",
                            "--json",
                        ]
                    )
                self.assertEqual(rc_rm, 0)
                self.assertEqual(
                    json.loads(buf_rm.getvalue())["data"]["removed"], "kiro-fast"
                )

    def test_frozen_kiro_profile_effort_replay_survives_store_mutation(self) -> None:
        """OQ-01: Kiro's exact --effort spelling is frozen at initialize_run and replayed even after store edits."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = _create_mini_repo_with_approved_plan(root / "repo")
            xdg = root / "xdg"
            xdg.mkdir()
            fake = install_fake_kiro_cli(
                root / "fake", FakeKiroScenario(version="3.2.0")
            )
            qual_dir = root / "qual"
            qual_dir.mkdir()
            reg = hcr.HostCapabilityRegistry()

            env = {
                **os.environ,
                "XDG_CONFIG_HOME": str(xdg),
                "KIRO_API_KEY": "kiro_fixture_replay_secret",
            }
            with mock.patch.dict(os.environ, env, clear=True):
                qual_report = hcr.qualify_kiro_v3(
                    qual_dir, registry=reg, executable=str(fake.executable)
                )
                self.assertTrue(qual_report.qualified, qual_report.reasons)

                cfg = rp.add_profile(
                    rp.empty_config(),
                    "kiro-deep",
                    rp.parse_profile(
                        "kiro-deep",
                        {
                            "runner": "kiro",
                            "model": "claude-sonnet-4",
                            "effort": "high",
                            "agent": "team-agent",
                        },
                    ),
                )
                store = rp.save(cfg)

                argv = [
                    "as",
                    "kiro-deep",
                    "kint01",
                    "--repo",
                    str(repo),
                    "--kiro",
                    str(fake.executable),
                    "--prepare-only",
                ]
                cleaned, profile_req = runner_shared.extract_profile_clause(
                    argv, host_cmd=runner_shared.KIRO_HOST_LABELS.command
                )
                self.assertEqual(profile_req, "kiro-deep")
                args = kiro_runner.build_parser().parse_args(["start", *cleaned])
                setattr(args, "profile", profile_req)
                with contextlib.redirect_stdout(io.StringIO()):
                    run_dir = kiro_runner.initialize_run(args, registry=reg)

                # Mutate and then delete runner-profiles.json after run creation
                store.unlink()

                state = runner_shared.load_state(run_dir)
                opts = state["options"]
                self.assertEqual(opts["model"], "claude-sonnet-4")
                self.assertEqual(opts["effort"], "high")
                self.assertEqual(opts["agent"], "team-agent")
                self.assertTrue(opts["validate"])
                self.assertFalse(opts["no_verify"])
                lp = opts["launch_profile"]
                self.assertEqual(lp["applied"], "kiro-deep")
                self.assertEqual(lp["effort"], "high")
                self.assertEqual(lp["provenance"]["effort"], rp.PROVENANCE_PROFILE)
                self.assertEqual(lp["provenance"]["validate"], rp.PROVENANCE_SHIPPED)

                # Replay a turn against fake CLI after profile store deletion
                prompt_path = run_dir / "prompts" / "replay.md"
                prompt_path.parent.mkdir(parents=True, exist_ok=True)
                prompt_path.write_text("Replay test prompt", encoding="utf-8")
                rc, _sid, _log, launched_argv = kiro_runner.run_kiro_turn(
                    state,
                    run_dir,
                    state["queue"][0],
                    prompt_path,
                    attempt_no=1,
                    fresh_session=True,
                    work_dir=str(repo),
                    registry=reg,
                )
                self.assertEqual(rc, 0)
                self.assertIn("--model", launched_argv)
                self.assertEqual(
                    launched_argv[launched_argv.index("--model") + 1], "claude-sonnet-4"
                )
                self.assertIn("--effort", launched_argv)
                self.assertEqual(
                    launched_argv[launched_argv.index("--effort") + 1], "high"
                )


class KiroDispatchCliAndCompletionTests(unittest.TestCase):
    """V-02 / V-03: run_dispatch, aw kiro CLI forwarding, and completion parser delegation."""

    @pytest.mark.core
    def test_run_dispatch_routes_kiro_profiles_and_verbs_without_flag_injection(
        self,
    ) -> None:
        self.assertIn("kiro", run_dispatch.RUNNER_ADAPTERS)
        self.assertIn("kiro", run_dispatch.registered_runners())
        for verb in ("review", "exec", "plan"):
            help_text = run_dispatch.verb_route_help(verb)
            self.assertIn("--host <oc|agy|kiro|codex>", help_text)
            self.assertIn("aw kiro run --help", help_text)

        seen: list[list[str]] = []

        def fake_kiro_main(argv: list[str]) -> int:
            seen.append(list(argv))
            return 0

        with tempfile.TemporaryDirectory() as td:
            env = {**os.environ, "XDG_CONFIG_HOME": td}
            with mock.patch.dict(os.environ, env, clear=True):
                cfg = rp.add_profile(
                    rp.empty_config(),
                    "kprof",
                    rp.parse_profile(
                        "kprof",
                        {
                            "runner": "kiro",
                            "model": "claude-sonnet-4",
                            "effort": "high",
                            "agent": "exec-agent",
                        },
                    ),
                )
                rp.save(cfg)

                with mock.patch.object(kiro_runner, "main", side_effect=fake_kiro_main):
                    rc_as = cli.main(["run", "as", "kprof", "kint01", "--prepare-only"])
                    self.assertEqual(rc_as, 0)
                    self.assertEqual(
                        seen[-1], ["as", "kprof", "kint01", "--prepare-only"]
                    )
                    # Router must NOT re-inject --model / --agent / --effort
                    self.assertNotIn("--model", seen[-1])
                    self.assertNotIn("--effort", seen[-1])
                    self.assertNotIn("--agent", seen[-1])

                    rc_rev = cli.main(["review", "--host", "kiro", "kint01", "--yes"])
                    self.assertEqual(rc_rev, 0)
                    self.assertEqual(
                        seen[-1], ["kint01", "--yes", "--action", "review"]
                    )

                    rc_exec = cli.main(
                        ["exec", "--host", "kiro", "kint01", "--effort", "low"]
                    )
                    self.assertEqual(rc_exec, 0)
                    self.assertEqual(
                        seen[-1], ["kint01", "--effort", "low", "--action", "execute"]
                    )

                    rc_plan = cli.main(["plan", "--host", "kiro", "kint01"])
                    self.assertEqual(rc_plan, 0)
                    self.assertEqual(seen[-1], ["kint01", "--action", "plan"])

                    # default_runner=kiro routes unqualified `aw run ipd` to _dispatch_kiro
                    rp.save(rp.set_default_runner(cfg, "kiro"))
                    rc_ipd = cli.main(["run", "ipd", "kint01", "--prepare-only"])
                    self.assertEqual(rc_ipd, 0)
                    self.assertEqual(seen[-1], ["kint01", "--prepare-only"])

    @pytest.mark.core
    def test_aw_kiro_cli_preparse_forwarding_all_subcommands(self) -> None:
        seen_main: list[list[str]] = []
        seen_prompt: list[list[str]] = []

        with (
            mock.patch.object(
                kiro_runner,
                "main",
                side_effect=lambda a: (seen_main.append(list(a)), 0)[1],
            ),
            mock.patch.object(
                kiro_runner,
                "main_prompt",
                side_effect=lambda a: (seen_prompt.append(list(a)), 0)[1],
            ),
        ):
            self.assertEqual(
                cli.main(
                    ["kiro", "run", "kint01", "--effort", "high", "--prepare-only"]
                ),
                0,
            )
            self.assertEqual(
                seen_main[-1], ["kint01", "--effort", "high", "--prepare-only"]
            )

            self.assertEqual(
                cli.main(["kiro", "runipd", "status", "run-123", "--json"]), 0
            )
            self.assertEqual(seen_main[-1], ["status", "run-123", "--json"])

            self.assertEqual(cli.main(["kiro-cli", "run", "--help"]), 0)
            self.assertEqual(seen_main[-1], ["--help"])

            self.assertEqual(cli.main(["kiro", "review", "kint01", "--yes"]), 0)
            self.assertEqual(seen_main[-1], ["kint01", "--yes", "--action", "review"])

            self.assertEqual(cli.main(["kiro", "review"]), 0)
            self.assertEqual(seen_main[-1], ["reviews", "--action", "review"])

            self.assertEqual(cli.main(["kiro", "integrate", "kint01"]), 0)
            self.assertEqual(seen_main[-1], ["integrate", "kint01"])

            self.assertEqual(
                cli.main(["kiro", "prompt", "hello", "--add-dir", "/tmp", "--audit"]), 0
            )
            self.assertEqual(seen_prompt[-1], ["hello", "--add-dir", "/tmp", "--audit"])

    def test_completion_delegates_to_kiro_build_parser(self) -> None:
        top = completion.complete_query(["aw", ""], 1)
        self.assertIn("kiro", top)

        kiro_subs = completion.complete_query(["aw", "kiro", ""], 2)
        for sub in ("runipd", "prompt", "review", "integrate", "profile"):
            self.assertIn(sub, kiro_subs)

        kiro_run_flags = completion.complete_query(["aw", "kiro", "run", "--"], 3)
        for flag in (
            "--effort",
            "--sandbox",
            "--require-mcp-startup",
            "--kiro-agent",
            "--add-dir",
            "--prepare-only",
        ):
            self.assertIn(flag, kiro_run_flags)

        kiro_prompt_flags = completion.complete_query(["aw", "kiro", "prompt", "--"], 3)
        for flag in ("--effort", "--sandbox", "--add-dir", "--audit", "--verify-only"):
            self.assertIn(flag, kiro_prompt_flags)

        kiro_profile_subs = completion.complete_query(["aw", "kiro", "profile", ""], 3)
        for sub in ("add", "list", "show", "remove", "default", "validate-default"):
            self.assertIn(sub, kiro_profile_subs)

        for verb in ("review", "exec", "plan"):
            host_choices = completion.complete_query(["aw", verb, "--host", ""], 3)
            self.assertIn("kiro", host_choices)


class KiroObservabilityAttributionAndCapabilitiesTests(unittest.TestCase):
    """V-04: KIRO_HOST_LABELS, analytics, viewer, dashboard, monitor, commit trailers, host_cmd."""

    def test_runner_shared_kiro_labels_and_driver_import_independence(self) -> None:
        self.assertIs(runner_shared.KIRO_HOST_LABELS, kiro_runner.KIRO_HOST_LABELS)
        self.assertIs(
            runner_shared.host_labels_for_driver_id("kiro_runipd"),
            runner_shared.KIRO_HOST_LABELS,
        )
        self.assertIs(
            runner_shared.host_labels_for_driver_id("kiro"),
            runner_shared.KIRO_HOST_LABELS,
        )

        # Importing runner_shared in a fresh Python process must NOT import runners.kiro
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys; from agent_workflows import runner_shared; "
                    "assert hasattr(runner_shared, 'KIRO_HOST_LABELS'); "
                    "assert 'agent_workflows.runners.kiro' not in sys.modules"
                ),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    @pytest.mark.core
    def test_analytics_viewer_and_dashboard_attribute_kiro_runs(self) -> None:
        self.assertEqual(
            run_analytics_sources.DRIVER_GENERATIONS.get("kiro.py"), "kiro_runipd"
        )
        self.assertEqual(run_analytics_sources.generation_host("kiro_runipd"), "kiro")
        self.assertIn("kiro", run_analytics_sources.FIXTURE_ONLY_SOURCES)
        self.assertIn("fake-CLI", run_analytics_sources.FIXTURE_ONLY_SOURCES["kiro"])

        # Path-only fallback and driver.id resolution in analytics
        self.assertEqual(
            run_analytics_sources.driver_generation(
                {"driver": {"path": "/repo/agent_workflows/runners/kiro.py"}}
            ),
            "kiro_runipd",
        )
        self.assertEqual(
            run_analytics_sources.driver_generation({"driver": {"id": "kiro_runipd"}}),
            "kiro_runipd",
        )

        # run_viewer path-only fallback and driver.id resolution
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for name, driver_obj in (
                (
                    "run-kiro-id",
                    {
                        "id": "kiro_runipd",
                        "path": "/repo/agent_workflows/runners/kiro.py",
                    },
                ),
                ("run-kiro-path", {"path": "/repo/agent_workflows/runners/kiro.py"}),
                ("run-kiro-win", {"path": r"C:\repo\agent_workflows\runners\kiro.py"}),
            ):
                run_dir = root / name
                run_dir.mkdir()
                (run_dir / "state.json").write_text(
                    json.dumps(
                        {
                            "run_id": name,
                            "driver": driver_obj,
                            "queue": [],
                            "selectors": [],
                        }
                    ),
                    encoding="utf-8",
                )
                summary = run_viewer.load_run_summary(run_dir, repo_root=root)
                self.assertIsNotNone(summary)
                assert summary is not None
                self.assertEqual(summary.driver, "Kiro")

        # run_dashboard _run_host resolution across all signals
        self.assertEqual(
            run_dashboard._run_host({"driver": {"id": "kiro_runipd"}}, []), "kiro"
        )
        self.assertEqual(
            run_dashboard._run_host(
                {"driver": {}, "options": {"cost_attribution": {"host": "kiro"}}}, []
            ),
            "kiro",
        )
        self.assertEqual(
            run_dashboard._run_host(
                {"driver": {}, "options": {"kiro_executable": "kiro-cli"}}, []
            ),
            "kiro",
        )
        self.assertEqual(run_dashboard._run_host({"driver": {}}, ["kiro"]), "kiro")

    @pytest.mark.core
    def test_runners_monitor_identifies_kiro_processes_and_journey_host(self) -> None:
        runner_proc = pwatch.Process(
            pid=100,
            ppid=1,
            name="python3",
            cmdline=["python3", "-m", "agent_workflows.cli", "kiro", "run", "all"],
        )
        kiro_proc = pwatch.Process(
            pid=101,
            ppid=100,
            name="kiro-cli",
            cmdline=["kiro-cli", "chat", "--v3", "--no-interactive"],
        )
        activity = runners_monitor.classify_activity(
            100, {100, 101}, {100: runner_proc, 101: kiro_proc}, host="kiro"
        )
        self.assertEqual(activity, "agent turn (kiro LLM)")

        # Wrapper invocation where comm is python3 but executable basename is kiro-cli
        kiro_wrapper = pwatch.Process(
            pid=102,
            ppid=100,
            name="python3",
            cmdline=["/usr/local/bin/kiro-cli", "chat", "--v3", "--no-interactive"],
        )
        wrapper_activity = runners_monitor.classify_activity(
            100, {100, 102}, {100: runner_proc, 102: kiro_wrapper}, host="kiro"
        )
        self.assertEqual(wrapper_activity, "agent turn (kiro LLM)")

        with tempfile.TemporaryDirectory() as td:
            run_dir = Path(td)
            (run_dir / "state.json").write_text(
                json.dumps(
                    {
                        "driver": {"id": "kiro_runipd"},
                        "host_capabilities": {"host": "kiro"},
                        "queue": ["kint01"],
                    }
                ),
                encoding="utf-8",
            )
            _step, _setid, _id6, _action, _attempt, host = (
                runners_monitor.extract_journey_info(run_dir)
            )
            self.assertEqual(host, "kiro")

            # Fallback to driver.id via runner_shared.host_labels_for_driver_id when host_capabilities absent
            (run_dir / "state.json").write_text(
                json.dumps(
                    {
                        "driver": {"id": "kiro_runipd"},
                        "queue": ["kint01"],
                    }
                ),
                encoding="utf-8",
            )
            _step2, _setid2, _id6_2, _action2, _attempt2, host_fallback = (
                runners_monitor.extract_journey_info(run_dir)
            )
            self.assertEqual(host_fallback, "kiro")

    @pytest.mark.core
    def test_git_commit_helper_accepts_kiro_runner_trailer_and_keeps_allowlist_closed(
        self,
    ) -> None:
        self.assertEqual(git_commit_helper.RUNNER_KIRO_RUN, "aw kiro run")
        self.assertIn(
            git_commit_helper.RUNNER_KIRO_RUN, git_commit_helper.KNOWN_RUNNERS
        )
        self.assertEqual(
            git_commit_helper.resolve_agent_runner(
                explicit=git_commit_helper.RUNNER_KIRO_RUN
            ),
            "aw kiro run",
        )
        self.assertEqual(
            git_commit_helper.resolve_agent_runner(
                env={git_commit_helper.RUNNER_ENV: git_commit_helper.RUNNER_KIRO_RUN}
            ),
            "aw kiro run",
        )
        self.assertIsNone(
            git_commit_helper.resolve_agent_runner(explicit="aw forged run")
        )

        msg = git_commit_helper.compose_message_with_trailers(
            "feat: sample commit",
            [
                f"{git_commit_helper.TRAILER_KEY_RUN}: run-20261206T000000Z-123456",
                f"{git_commit_helper.TRAILER_KEY_ITEM}: 36gad-muc32",
                f"{git_commit_helper.TRAILER_KEY_RUNNER}: {git_commit_helper.RUNNER_KIRO_RUN}",
            ],
        )
        self.assertIn("AW-Runner: aw kiro run", msg)
        self.assertNotIn("unknown-runner", git_commit_helper.KNOWN_RUNNERS)

    def test_host_cmd_default_hosts_includes_kiro_and_reports_honestly(self) -> None:
        self.assertIn("kiro", host_cmd.DEFAULT_HOSTS)
        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k != hcr.KIRO_QUALIFICATION_REGISTRY_ENV
        }
        with mock.patch.dict(os.environ, clean_env, clear=True):
            buf = io.StringIO()
            args = argparse.Namespace(
                host=None, agent=True, json=False, no_color=True, dir=None
            )
            with contextlib.redirect_stdout(buf):
                rc = host_cmd.run_capabilities(args)
            self.assertEqual(rc, 0)
            rec = json.loads(buf.getvalue().strip())
            self.assertIn("kiro", rec["evidence"])
            self.assertTrue(
                any(
                    d.get("location") == "kiro:execute"
                    and d.get("rule") == hsp.RUN_HOST_CAPABILITY
                    for d in rec.get("diagnostics", [])
                )
            )


if __name__ == "__main__":
    unittest.main()
