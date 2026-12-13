"""Behavioral tests for verb-first top-level CLI commands (`28fod-toq58`, `19goq-bab41`, spec `12com-duv52`).

Covers:
1. `aw review`/`rev`, `aw exec`, `aw plan`/`grad`/`graduate`, and `aw validate` routing through
   `run_dispatch.dispatch_for_state` across OpenCode (`oc`), Antigravity (`agy`), Kiro (`kiro`),
   and Codex (`codex`), per-state profile routing, `--host`/`--as`/`--model`/`--variant`/`--effort`
   forwarding, leading `--help` exit 0 without `default_runner`, single-host `PATH` fallback for
   both `opencode`-only and `agy`-only, normalized selector forwarding, `--action execute` and
   `--action validate` legality, and bare-verb / non-executed refusals with zero run directories.
2. `aw approve` interactive TTY auto-attestation for plans, specs, and selector-only
   `aw approve -s reviewed --sid <set>`, non-interactive/`--agent`/`--json` refusal with
   exit 2 when `--by-human` or `--message` is missing, approval succeeding with
   `--by-human --message`, `34pis-dup46` bulk-stale guard, `45tiw-wus51` unreviewed-plan gate, and
   exit-2 refusal on bare `aw approve`, invalid selector expressions, or non-plan/non-spec
   targets.
3. Backward compatibility for `aw run` (including `aw run as <agy-profile>` reaching
   `agy_runipd.main` with native `model` + `validate` resolution), `aw oc`, `aw agy`, `aw kiro`,
   `aw codex`, `aw check`, `aw doctor`, and `aw set`.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Callable, Optional, Sequence, Tuple
from unittest import mock

import pytest

from agent_workflows import (
    cli,
    coverage_record,
    run_dispatch,
    runner_profiles as rp,
    term as term_mod,
)
from tests.record_builder import RecordBuilder, assert_field
from tests.repo_template import copy_template_repo

pytestmark = pytest.mark.core


_OC_FLASH = "google/gemini-3.7-flash"
_OC_SONNET = "anthropic/claude-sonnet-4-5"
_AGY_FLASH = "gemini-3-flash-preview"
_AGY_OPUS = "claude-opus-4-6"


def _make_which(*present: str) -> Callable[[str], Optional[str]]:
    present_set = set(present)

    def _which(name: str) -> Optional[str]:
        return f"/usr/bin/{name}" if name in present_set else None

    return _which


def _run_cli(argv: Sequence[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    rc = 0
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(list(argv))
        except SystemExit as exc:
            rc = exc.code if isinstance(exc.code, int) else 1
    return rc, out.getvalue(), err.getvalue()


def _git_commit_all(repo: Path, msg: str = "seed test repo") -> None:
    subprocess.run(
        ["git", "add", "-A"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "commit", "-m", msg, "--no-verify"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


class _VerbTestBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self._old_xdg = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = str(self.base / "cfg")
        self._old_nocolor = os.environ.get("NO_COLOR")
        os.environ["NO_COLOR"] = "1"
        self._old_aw_host = os.environ.pop("AW_HOST", None)
        self.store_path = self.base / "cfg" / "agent-workflows" / "runner-profiles.json"

    def tearDown(self) -> None:
        if self._old_xdg is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self._old_xdg
        if self._old_nocolor is None:
            os.environ.pop("NO_COLOR", None)
        else:
            os.environ["NO_COLOR"] = self._old_nocolor
        if self._old_aw_host is None:
            os.environ.pop("AW_HOST", None)
        else:
            os.environ["AW_HOST"] = self._old_aw_host
        self._tmp.cleanup()

    def _seed_profiles(self) -> rp.ProfileConfig:
        cfg = rp.empty_config(source=self.store_path)
        cfg = rp.add_profile(
            cfg,
            "oc-rev",
            rp.LaunchProfile(
                runner="oc", model=_OC_SONNET, variant="medium", validate=False
            ),
        )
        cfg = rp.add_profile(
            cfg,
            "oc-fast",
            rp.LaunchProfile(
                runner="oc", model=_OC_FLASH, variant="high", validate=False
            ),
        )
        cfg = rp.add_profile(
            cfg,
            "agy-exec",
            rp.LaunchProfile(runner="agy", model=_AGY_OPUS, validate=False),
        )
        cfg = rp.add_profile(
            cfg,
            "agy-plan",
            rp.LaunchProfile(runner="agy", model=_AGY_FLASH, validate=True),
        )
        cfg = rp.set_state_profile(cfg, "review", "oc-rev")
        cfg = rp.set_state_profile(cfg, "execute", "agy-exec")
        cfg = rp.set_state_profile(cfg, "graduate", "agy-plan")
        rp.save(cfg, self.store_path)
        return rp.load(self.store_path)

    def _seed_repo(self) -> Path:
        repo = copy_template_repo(self.base / "repo")
        rb = RecordBuilder(repo)
        # Set `alpha`: Order 00 approved orchestrator + Order 01 approved child (high)
        orch_path = rb.plan(
            id6="orch01",
            set_name="alpha",
            order=0,
            plan_role="orchestrator",
            slug="alpha-orchestrator",
            status="approved",
            approval="2026-11-22, human",
            readiness="go-pending-approval",
            priority="high",
            title="IPD: Alpha orchestrator",
            scope_paths=".aw/records/plans/pending/20260824-alpha-00-orch01-alpha-orchestrator.ipd.md",
            body=(
                "## Goal\n\nCoordinate alpha.\n\n"
                "## Detailed Implementation Checklist (TODO)\n\n"
                "### Task group 1: Children\n\n"
                "- [ ] E-01 CONFIRM exec01 REACHED executed\n"
                "  - Depends on: none\n"
                "  - Expected outcome: exec01 executed\n"
                "  - Execution state: pending\n\n"
                "## Child IPDs, sequence, and dependencies\n\n"
                "| Order | Id | Status | Plan | Depends on |\n"
                "|---|---|---|---|---|\n"
                "| 01 | exec01 | pending | .aw/records/plans/pending/20260824-alpha-01-exec01-alpha-child-exec.ipd.md | none |\n\n"
                "## Completion criteria (the whole Set is done only when)\n\n- exec01 executed.\n\n"
                "## Cross-IPD validation\n\n- Performed by exec01.\n\n"
                "## Deferred / out of scope (with reason)\n\n- None.\n\n"
                "## Scope check\n\n- Over-scope: none.\n- Under-scope: none.\n\n"
                "## Required tests / validation\n\n- Owned by exec01.\n\n"
                "## Open questions\n\nNone.\n\n"
                "## Validation and cross-check (verify before reporting the Set complete)\n\n"
                "- [ ] V-01 validates E-01\n"
                "  - Required evidence: exec01 executed.\n"
                "  - Observed evidence:\n"
                "  - Result: pending\n\n"
                "## Approval and execution gate\n\n- Size assessment: standard\n- Cohesion rationale: not required\n"
            ),
        )
        rb.plan(
            id6="exec01",
            set_name="alpha",
            order=1,
            slug="alpha-child-exec",
            status="approved",
            approval="2026-11-22, human",
            readiness="go-pending-approval",
            priority="high",
            title="IPD: Alpha approved child",
            scope_paths="src/alpha.py",
        )
        coverage_record.write(
            Path(orch_path),
            "pass",
            model="test-model",
            tool="test",
            commit=False,
            repo=repo,
        )
        rb.plan(
            id6="revw01",
            set_name="beta",
            order=1,
            slug="beta-child-review",
            status="to-review",
            priority="low",
            title="IPD: Beta to-review child",
            scope_paths="src/beta.py",
        )
        rb.plan(
            id6="drft01",
            set_name="beta",
            order=2,
            slug="beta-child-draft",
            status="draft",
            priority="low",
            title="IPD: Beta draft child",
            scope_paths="src/beta2.py",
        )
        rb.plan(
            id6="rvwed1",
            set_name="gamma",
            order=1,
            slug="gamma-reviewed-plan",
            status="reviewed",
            readiness="go-pending-approval",
            priority="medium",
            title="IPD: Gamma reviewed plan",
            scope_paths="src/gamma.py",
        )
        rb.spec(
            id6="spec01",
            slug="demo-spec",
            status="approved",
            title="Spec: Demo approved spec",
        )
        rb.spec(
            id6="spec02",
            slug="reviewed-spec",
            status="reviewed",
            title="Spec: Demo reviewed spec",
        )
        rb.backlog(
            id6="bklg01",
            slug="demo-backlog",
            status="open",
            priority="high",
            work_kind="feature",
            title="Backlog: Demo open item",
        )
        _git_commit_all(repo, "seed verb-first test artifacts")
        return repo


class TestVerbFirstRunnerRouting(_VerbTestBase):
    """Tests for `aw review`/`rev`, `aw exec`, and `aw plan`/`grad`/`graduate`."""

    def test_leading_help_exits_0_without_default_runner_or_host_binaries(self) -> None:
        # Empty profile store and neither binary on PATH: leading --help/-h must still exit 0.
        with mock.patch("shutil.which", side_effect=_make_which()):
            for verb, expected_state in (
                ("review", "review"),
                ("rev", "review"),
                ("exec", "execute"),
                ("plan", "graduate"),
                ("grad", "graduate"),
                ("graduate", "graduate"),
                ("validate", "validate"),
            ):
                for flag in ("--help", "-h"):
                    with self.subTest(verb=verb, flag=flag):
                        rc, out, err = _run_cli([verb, flag])
                        self.assertEqual(rc, 0, f"err={err}")
                        self.assertIn(expected_state, out)
                        self.assertIn("--host", out)
                        self.assertIn("--as", out)
                        self.assertIn("aw oc run --help", out)
                        self.assertIn("aw agy run --help", out)
                        self.assertIn("aw kiro run --help", out)
                        self.assertIn("aw codex run --help", out)

    def test_per_state_routing_and_flag_forwarding_across_oc_and_agy(self) -> None:
        self._seed_profiles()
        repo = self._seed_repo()

        # 1. `aw rev` routes to `oc-rev` (oc) with default `reviews` selector + normalized selector flags
        rc, out, err = _run_cli(
            [
                "rev",
                "--sid",
                "beta",
                "--repo",
                str(repo),
                "--run-id",
                "run-rev-oc",
                "--prepare-only",
            ]
        )
        self.assertEqual(rc, 0, f"out={out} err={err}")
        st_rev = json.loads(
            (repo / ".aw" / "records" / "runs" / "run-rev-oc" / "state.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(st_rev["options"]["model"], _OC_SONNET)
        self.assertEqual(st_rev["options"]["variant"], "medium")
        self.assertEqual({it["id6"] for it in st_rev["queue"]}, {"revw01"})

        # 2. `aw exec alpha` routes to `agy-exec` (agy), accepts approved child + approved orchestrator
        rc, out, err = _run_cli(
            [
                "exec",
                "alpha",
                "--repo",
                str(repo),
                "--run-id",
                "run-exec-agy",
                "--prepare-only",
            ]
        )
        self.assertEqual(rc, 0, f"out={out} err={err}")
        st_exec = json.loads(
            (
                repo / ".aw" / "records" / "runs" / "run-exec-agy" / "state.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(st_exec["options"]["model"], _AGY_OPUS)
        self.assertIs(st_exec["options"]["no_verify"], True)
        self.assertEqual({it["id6"] for it in st_exec["queue"]}, {"orch01", "exec01"})

        # 3. `aw exec --as oc-fast exec01 --model ... --variant low` routes to oc, preserving CLI overrides once
        rc, out, err = _run_cli(
            [
                "exec",
                "--as",
                "oc-fast",
                "exec01",
                "--variant",
                "low",
                "--repo",
                str(repo),
                "--run-id",
                "run-exec-oc-override",
                "--prepare-only",
            ]
        )
        self.assertEqual(rc, 0, f"out={out} err={err}")
        st_ovr = json.loads(
            (
                repo
                / ".aw"
                / "records"
                / "runs"
                / "run-exec-oc-override"
                / "state.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(st_ovr["options"]["model"], _OC_FLASH)
        self.assertEqual(st_ovr["options"]["variant"], "low")

        # 4. `aw plan` / `aw grad` / `aw graduate` route to `agy-plan` (agy) with `--action plan`
        for alias, rid in (
            ("plan", "run-plan-1"),
            ("grad", "run-plan-2"),
            ("graduate", "run-plan-3"),
        ):
            with self.subTest(alias=alias):
                rc, out, err = _run_cli(
                    [
                        alias,
                        "bklg01",
                        "--effort",
                        "high",
                        "--repo",
                        str(repo),
                        "--run-id",
                        rid,
                        "--prepare-only",
                    ]
                )
                self.assertEqual(rc, 0, f"out={out} err={err}")
                st_p = json.loads(
                    (repo / ".aw" / "records" / "runs" / rid / "state.json").read_text(
                        encoding="utf-8"
                    )
                )
                self.assertEqual(st_p["options"]["model"], _AGY_FLASH)
                self.assertEqual(st_p["options"]["effort"], "high")
                self.assertIs(st_p["options"]["no_verify"], False)
                self.assertEqual([it["id6"] for it in st_p["queue"]], ["bklg01"])

        # 5. `--host agy` overrides the `review` state binding (`oc-rev`) to route to agy
        rc, out, err = _run_cli(
            [
                "review",
                "--host",
                "agy",
                "revw01",
                "--effort",
                "low",
                "--repo",
                str(repo),
                "--run-id",
                "run-rev-agy-host",
                "--prepare-only",
            ]
        )
        self.assertEqual(rc, 0, f"out={out} err={err}")
        st_ra = json.loads(
            (
                repo / ".aw" / "records" / "runs" / "run-rev-agy-host" / "state.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(st_ra["options"]["effort"], "low")
        self.assertEqual([it["id6"] for it in st_ra["queue"]], ["revw01"])

    def test_single_host_path_fallback_for_opencode_only_and_agy_only(self) -> None:
        # Empty config: single-host PATH detection picks opencode-only or agy-only automatically.
        repo = self._seed_repo()
        with mock.patch("shutil.which", side_effect=_make_which("opencode")):
            rc, out, err = _run_cli(
                [
                    "exec",
                    "exec01",
                    "--repo",
                    str(repo),
                    "--run-id",
                    "run-path-oc",
                    "--prepare-only",
                ]
            )
            self.assertEqual(rc, 0, f"out={out} err={err}")
            st_oc = json.loads(
                (
                    repo / ".aw" / "records" / "runs" / "run-path-oc" / "state.json"
                ).read_text(encoding="utf-8")
            )
            self.assertEqual(st_oc["driver"]["id"], "oc_runipd")

        with mock.patch("shutil.which", side_effect=_make_which("agy")):
            rc, out, err = _run_cli(
                [
                    "exec",
                    "exec01",
                    "--repo",
                    str(repo),
                    "--run-id",
                    "run-path-agy",
                    "--prepare-only",
                ]
            )
            self.assertEqual(rc, 0, f"out={out} err={err}")
            st_agy = json.loads(
                (
                    repo / ".aw" / "records" / "runs" / "run-path-agy" / "state.json"
                ).read_text(encoding="utf-8")
            )
            self.assertEqual(st_agy["driver"]["id"], "agy_runipd")

        # Both binaries on PATH with no default_runner -> exit 2 refusal
        with mock.patch("shutil.which", side_effect=_make_which("opencode", "agy")):
            rc, _out, err = _run_cli(
                ["exec", "exec01", "--repo", str(repo), "--prepare-only"]
            )
            self.assertEqual(rc, 2)
            self.assertIn("aw profile default-runner", err)

    def test_action_execute_refuses_non_executable_items_and_bare_verbs_refuse_without_selector(
        self,
    ) -> None:
        self._seed_profiles()
        repo = self._seed_repo()
        runs_dir = repo / ".aw" / "records" / "runs"

        # `aw exec` refuses to-review, draft, spec, and backlog items before creating any run dir
        for bad_sel in ("revw01", "drft01", "spec01", "bklg01"):
            with self.subTest(bad_exec=bad_sel):
                rc, _out, err = _run_cli(
                    ["exec", bad_sel, "--repo", str(repo), "--prepare-only"]
                )
                self.assertEqual(rc, 2, f"err={err}")
                self.assertIn("illegal", err)
                existing = (
                    [
                        p
                        for p in runs_dir.iterdir()
                        if p.is_dir() and p.name.startswith("run-")
                    ]
                    if runs_dir.is_dir()
                    else []
                )
                self.assertEqual(existing, [])

        # Bare `aw exec` and bare `aw plan`/`grad` refuse without a selector (never running "all")
        for bare_verb in ("exec", "plan", "grad", "graduate"):
            with self.subTest(bare_verb=bare_verb):
                rc, _out, err = _run_cli(
                    [bare_verb, "--repo", str(repo), "--prepare-only"]
                )
                self.assertEqual(rc, 2)
                self.assertIn("selectors", err)
                existing = (
                    [
                        p
                        for p in runs_dir.iterdir()
                        if p.is_dir() and p.name.startswith("run-")
                    ]
                    if runs_dir.is_dir()
                    else []
                )
                self.assertEqual(existing, [])

        # `aw review` on an already-approved plan preserves re-review safety confirmation (exit 2 without --yes)
        rc, _out, err = _run_cli(
            ["rev", "exec01", "--repo", str(repo), "--prepare-only"]
        )
        self.assertEqual(rc, 2)
        self.assertIn("requires confirmation", err)

        # Missing value for router flags --host / --as exits 2
        for bad_argv in (["exec", "--host"], ["rev", "--as"], ["plan", "--host="]):
            with self.subTest(bad_argv=bad_argv):
                rc, _out, err = _run_cli(bad_argv)
                self.assertEqual(rc, 2)
                self.assertIn("requires a", err)

    def test_backward_compatibility_run_as_agy_and_oc_agy_set(self) -> None:
        self._seed_profiles()
        repo = self._seed_repo()

        # `aw run as agy-exec exec01` reaches agy_runipd.main with native model + validate resolution
        rc, out, err = _run_cli(
            [
                "run",
                "as",
                "agy-exec",
                "exec01",
                "--repo",
                str(repo),
                "--run-id",
                "run-compat-agy",
                "--prepare-only",
            ]
        )
        self.assertEqual(rc, 0, f"out={out} err={err}")
        st = json.loads(
            (
                repo / ".aw" / "records" / "runs" / "run-compat-agy" / "state.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(st["options"]["model"], _AGY_OPUS)
        self.assertIs(st["options"]["no_verify"], True)

        # `aw oc review` and `aw agy review` stay unbroken
        rc_oc, _out_oc, err_oc = _run_cli(
            [
                "oc",
                "review",
                "revw01",
                "--repo",
                str(repo),
                "--run-id",
                "run-compat-oc-rev",
                "--prepare-only",
            ]
        )
        self.assertEqual(rc_oc, 0, err_oc)

        rc_agy, _out_agy, err_agy = _run_cli(
            [
                "agy",
                "review",
                "revw01",
                "--repo",
                str(repo),
                "--run-id",
                "run-compat-agy-rev",
                "--prepare-only",
            ]
        )
        self.assertEqual(rc_agy, 0, err_agy)

        # `aw set` stays unbroken
        rc_set, _out_set, err_set = _run_cli(
            [
                "set",
                "approved",
                "rvwed1",
                "--by-human",
                "--message",
                "approved via legacy aw set",
                "--no-commit",
                "--dir",
                str(repo),
            ]
        )
        self.assertEqual(rc_set, 0, err_set)
        plan_path = next(
            (repo / ".aw" / "records" / "plans" / "pending").glob("*rvwed1*.ipd.md")
        )
        assert_field(plan_path, "status", "approved")


class TestAwApprove(_VerbTestBase):
    """Tests for top-level `aw approve` (spec `12com-duv52` R-16)."""

    def _seed_approve_repo(self) -> Path:
        repo = copy_template_repo(self.base / "approve-repo")
        rb = RecordBuilder(repo)
        rb.plan(
            id6="pln001",
            set_name="setone",
            order=1,
            slug="reviewed-plan-one",
            status="reviewed",
            readiness="go-pending-approval",
            priority="high",
            title="IPD: Reviewed plan one",
            scope_paths="src/one.py",
        )
        rb.plan(
            id6="pln002",
            set_name="settwo",
            order=1,
            slug="reviewed-plan-two",
            status="reviewed",
            readiness="go-pending-approval",
            priority="medium",
            title="IPD: Reviewed plan two",
            scope_paths="src/two.py",
        )
        rb.plan(
            id6="unrev1",
            set_name="setthr",
            order=1,
            slug="unreviewed-plan",
            status="to-review",
            priority="medium",
            title="IPD: Unreviewed plan",
            scope_paths="src/three.py",
        )
        rb.spec(
            id6="spc001",
            slug="reviewed-spec-one",
            status="reviewed",
            title="Spec: Reviewed spec one",
        )
        rb.backlog(
            id6="bkl001",
            slug="open-backlog-one",
            status="open",
            priority="medium",
            work_kind="chore",
            title="Backlog: Open backlog one",
        )
        _git_commit_all(repo, "seed approve test repo")
        return repo

    def test_interactive_tty_auto_attests_plans_specs_and_selector_only(self) -> None:
        repo = self._seed_approve_repo()
        plan1 = next(
            (repo / ".aw" / "records" / "plans" / "pending").glob("*pln001*.ipd.md")
        )
        plan2 = next(
            (repo / ".aw" / "records" / "plans" / "pending").glob("*pln002*.ipd.md")
        )
        spec1 = next(
            (repo / ".aw" / "records" / "specs" / "reviewed").glob("*spc001*.spec.md")
        )

        with mock.patch.object(term_mod, "stdin_is_interactive", return_value=True):
            # 1. Approve plan by id6 without --by-human on TTY
            rc, out, err = _run_cli(
                ["approve", "pln001", "--no-commit", "--dir", str(repo)]
            )
            self.assertEqual(rc, 0, f"out={out} err={err}")
            assert_field(plan1, "status", "approved")

            # 2. Approve spec by id6 without --by-human on TTY
            rc, out, err = _run_cli(
                ["approve", "spc001", "--no-commit", "--dir", str(repo)]
            )
            self.assertEqual(rc, 0, f"out={out} err={err}")
            spec1_approved = next(
                (repo / ".aw" / "records" / "specs" / "approved").glob(
                    "*spc001*.spec.md"
                )
            )
            assert_field(spec1_approved, "status", "approved")
            self.assertFalse(spec1.exists())

            # 3. Selector-only `aw approve -s reviewed --sid settwo` on TTY
            rc, out, err = _run_cli(
                [
                    "approve",
                    "-s",
                    "reviewed",
                    "--sid",
                    "settwo",
                    "--no-commit",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc, 0, f"out={out} err={err}")
            assert_field(plan2, "status", "approved")

            # 4. Selector-only matching zero records exits 0 cleanly without writes
            rc, out, err = _run_cli(
                [
                    "approve",
                    "-s",
                    "reviewed",
                    "--sid",
                    "nosuchset",
                    "--no-commit",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc, 0, f"out={out} err={err}")

    def test_non_interactive_and_agent_require_by_human_and_message(self) -> None:
        repo = self._seed_approve_repo()
        plan1 = next(
            (repo / ".aw" / "records" / "plans" / "pending").glob("*pln001*.ipd.md")
        )

        with mock.patch.object(term_mod, "stdin_is_interactive", return_value=False):
            # Missing both --by-human and --message
            rc, _out, err = _run_cli(
                ["approve", "pln001", "--no-commit", "--dir", str(repo)]
            )
            self.assertEqual(rc, 2)
            self.assertIn("--by-human", err)
            self.assertIn("--message", err)
            assert_field(plan1, "status", "reviewed")

            # Has --by-human but missing --message
            rc, _out, err = _run_cli(
                ["approve", "pln001", "--by-human", "--no-commit", "--dir", str(repo)]
            )
            self.assertEqual(rc, 2)
            self.assertIn("--message", err)
            assert_field(plan1, "status", "reviewed")

            # Has --message but missing --by-human
            rc, _out, err = _run_cli(
                [
                    "approve",
                    "pln001",
                    "--message",
                    "human said ok",
                    "--no-commit",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc, 2)
            self.assertIn("--by-human", err)
            assert_field(plan1, "status", "reviewed")

            # --agent mode even if TTY is True still requires --by-human + --message
            with mock.patch.object(term_mod, "stdin_is_interactive", return_value=True):
                rc_ag, out_ag, _err_ag = _run_cli(
                    [
                        "approve",
                        "pln001",
                        "--agent",
                        "--no-commit",
                        "--dir",
                        str(repo),
                    ]
                )
                self.assertEqual(rc_ag, 2)
                rec = json.loads(out_ag.strip().splitlines()[-1])
                self.assertEqual(rec["cmd"], "approve")
                self.assertEqual(rec["outcome"], "cannot-run")
                assert_field(plan1, "status", "reviewed")

                rc_js, out_js, _err_js = _run_cli(
                    [
                        "approve",
                        "pln001",
                        "--json",
                        "--by-human",
                        "--no-commit",
                        "--dir",
                        str(repo),
                    ]
                )
                self.assertEqual(rc_js, 2)
                payload = json.loads(out_js)
                self.assertEqual(payload["exit_code"], 2)
                assert_field(plan1, "status", "reviewed")

            # Non-interactive with both --by-human and --message succeeds
            rc_ok, out_ok, err_ok = _run_cli(
                [
                    "approve",
                    "pln001",
                    "--by-human",
                    "--message",
                    "approved by maintainer in terminal",
                    "--no-commit",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc_ok, 0, f"out={out_ok} err={err_ok}")
            assert_field(plan1, "status", "approved")

    def test_refuses_bare_invalid_selector_and_non_plan_non_spec_with_exit_2(
        self,
    ) -> None:
        repo = self._seed_approve_repo()
        bkl = next((repo / ".aw" / "records" / "backlog").rglob("*bkl001*.backlog.md"))

        with mock.patch.object(term_mod, "stdin_is_interactive", return_value=True):
            # Bare `aw approve`
            rc, _out, err = _run_cli(["approve", "--dir", str(repo)])
            self.assertEqual(rc, 2)
            self.assertIn("aw approve", err)

            # Invalid selector date expression
            rc, _out, err = _run_cli(
                ["approve", "--date", "not-a-date", "--dir", str(repo)]
            )
            self.assertEqual(rc, 2)
            self.assertIn("not-a-date", err)

            # Positional backlog target refused with exit 2 and zero writes
            rc, _out, err = _run_cli(
                ["approve", "bkl001", "--no-commit", "--dir", str(repo)]
            )
            self.assertEqual(rc, 2)
            self.assertIn("only plans and specs", err)
            assert_field(bkl, "status", "open")

            # Selector-only `-t backlog` refused with exit 2
            rc, _out, err = _run_cli(
                ["approve", "-t", "backlog", "--no-commit", "--dir", str(repo)]
            )
            self.assertEqual(rc, 2)
            self.assertIn("only plans and specs", err)

    def test_preserves_unreviewed_plan_gate_and_bulk_stale_guard(self) -> None:
        repo = self._seed_approve_repo()
        unrev = next(
            (repo / ".aw" / "records" / "plans" / "pending").glob("*unrev1*.ipd.md")
        )

        # 45tiw-wus51 unreviewed-plan gate: refused without --allow-unreviewed, succeeds with it
        with mock.patch.object(term_mod, "stdin_is_interactive", return_value=True):
            rc_ref, out_ref, err_ref = _run_cli(
                ["approve", "unrev1", "--no-commit", "--dir", str(repo)]
            )
            self.assertNotEqual(rc_ref, 0)
            self.assertIn("--allow-unreviewed", out_ref + err_ref)
            assert_field(unrev, "status", "to-review")

            rc_ovr, out_ovr, err_ovr = _run_cli(
                [
                    "approve",
                    "unrev1",
                    "--allow-unreviewed",
                    "--no-commit",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc_ovr, 0, f"out={out_ovr} err={err_ovr}")
            assert_field(unrev, "status", "approved")

        # 34pis-dup46 bulk-stale confirmation guard: batch with stale review refuses without --accept-stale
        # Create two reviewed plans in set `staleset`, record a review event, then edit one substantively.
        rb = RecordBuilder(repo)
        p_a = rb.plan(
            id6="stl001",
            set_name="staleset",
            order=1,
            slug="stale-plan-a",
            status="reviewed",
            readiness="go-pending-approval",
            title="IPD: Stale plan A",
            scope_paths="src/stale_a.py",
            history=["- 2026-10-15 /plan-review (reviewer): APPROVE"],
        )
        p_b = rb.plan(
            id6="stl002",
            set_name="staleset",
            order=2,
            slug="stale-plan-b",
            status="reviewed",
            readiness="go-pending-approval",
            title="IPD: Stale plan B",
            scope_paths="src/stale_b.py",
            history=["- 2026-10-15 /plan-review (reviewer): APPROVE"],
        )
        # Commit the reviewed baseline so the staleness detector sees post-review edits
        _git_commit_all(repo, "plan-review: harden staleset")
        # Substantive edit to stl001 after review -> makes stl001 self-stale
        p_a_path = Path(p_a)
        orig_text = p_a_path.read_text(encoding="utf-8")
        self.assertIn("- [ ] E-01", orig_text)
        p_a_path.write_text(
            orig_text.replace(
                "- [ ] E-01", "- [ ] E-01 (substantive post-review scope change)", 1
            ),
            encoding="utf-8",
        )
        _git_commit_all(repo, "docs: edit stl001")

        # Non-interactive batch approve of `staleset` without --accept-stale must refuse (exit 1)
        with mock.patch.object(term_mod, "stdin_is_interactive", return_value=False):
            rc_stale, out_s, err_s = _run_cli(
                [
                    "approve",
                    "staleset",
                    "--by-human",
                    "--message",
                    "batch approve stale",
                    "--no-commit",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc_stale, 1, f"out={out_s} err={err_s}")
            self.assertIn("--accept-stale", out_s + err_s)
            assert_field(p_a_path, "status", "reviewed")
            assert_field(Path(p_b), "status", "reviewed")

            # Passing --accept-stale confirms and approves both plans
            rc_acc, out_a, err_a = _run_cli(
                [
                    "approve",
                    "staleset",
                    "--by-human",
                    "--message",
                    "batch approve stale confirmed",
                    "--accept-stale",
                    "--no-commit",
                    "--dir",
                    str(repo),
                ]
            )
            self.assertEqual(rc_acc, 0, f"out={out_a} err={err_a}")
            assert_field(p_a_path, "status", "approved")
            assert_field(Path(p_b), "status", "approved")


@pytest.mark.core
class TestAwValidate(_VerbTestBase):
    """Behavioral tests for top-level `aw validate` (`19goq-bab41`, backlog `51yuf-boh78`, spec `12com-duv52` R-15)."""

    def _seed_validate_profiles(self) -> rp.ProfileConfig:
        cfg = self._seed_profiles()
        cfg = rp.add_profile(
            cfg,
            "oc-val",
            rp.LaunchProfile(
                runner="oc", model=_OC_SONNET, variant="high", validate=False
            ),
        )
        cfg = rp.add_profile(
            cfg,
            "agy-val",
            rp.LaunchProfile(runner="agy", model=_AGY_OPUS, validate=False),
        )
        cfg = rp.add_profile(
            cfg,
            "kiro-val",
            rp.LaunchProfile(
                runner="kiro",
                model="claude-sonnet-4-5",
                effort="medium",
                validate=False,
            ),
        )
        cfg = rp.add_profile(
            cfg,
            "codex-val",
            rp.LaunchProfile(
                runner="codex", model="gpt-5.3-codex", effort="low", validate=False
            ),
        )
        cfg = rp.set_state_profile(cfg, "validate", "oc-val")
        rp.save(cfg, self.store_path)
        return rp.load(self.store_path)

    def _seed_validate_repo(self) -> Path:
        repo = self._seed_repo()
        rb = RecordBuilder(repo)
        # Executed plan in mixed Set `mixset` alongside a pending approved plan.
        rb.plan(
            id6="done01",
            set_name="mixset",
            order=1,
            slug="mixed-executed-child",
            status="executed",
            disposition="executed",
            priority="high",
            title="IPD: Mixed set executed child",
            scope_paths="src/mix1.py",
        )
        rb.plan(
            id6="pend01",
            set_name="mixset",
            order=2,
            slug="mixed-pending-child",
            status="approved",
            approval="2026-11-22, human",
            readiness="go-pending-approval",
            priority="high",
            title="IPD: Mixed set pending child",
            scope_paths="src/mix2.py",
        )
        # Pure executed Set `doneset` for whole-Set validation.
        rb.plan(
            id6="done02",
            set_name="doneset",
            order=1,
            slug="done-set-child",
            status="executed",
            disposition="executed",
            priority="medium",
            title="IPD: Done set executed child",
            scope_paths="src/done2.py",
        )
        _git_commit_all(repo, "seed validate test artifacts")
        return repo

    def _run_dirs(self, repo: Path) -> list[str]:
        runs_dir = repo / ".aw" / "records" / "runs"
        if not runs_dir.is_dir():
            return []
        return sorted(
            p.name
            for p in runs_dir.iterdir()
            if p.is_dir() and p.name.startswith("run-")
        )

    def test_leading_help_exits_0_without_default_runner_or_host_binaries(self) -> None:
        with mock.patch("shutil.which", side_effect=_make_which()):
            for flag in ("--help", "-h"):
                with self.subTest(flag=flag):
                    rc, out, err = _run_cli(["validate", flag])
                    self.assertEqual(rc, 0, f"err={err}")
                    self.assertIn("aw validate <SELECTOR ...>", out)
                    self.assertIn("'validate'", out)
                    self.assertIn("aw profile set-state validate <profile>", out)
                    self.assertIn("--action validate", out)
                    self.assertIn("/aw-verify-execution", out)
                    self.assertIn("--host", out)
                    self.assertIn("--as", out)
                    self.assertIn("aw oc run --help", out)
                    self.assertIn("aw agy run --help", out)
                    self.assertIn("aw kiro run --help", out)
                    self.assertIn("aw codex run --help", out)

    def test_state_default_explicit_hosts_as_profile_and_flag_forwarding(self) -> None:
        self._seed_validate_profiles()
        repo = self._seed_validate_repo()

        # 1. Default `states["validate"]` (`oc-val`) routes `aw validate <executed-id6>`
        rc, out, err = _run_cli(
            [
                "validate",
                "done01",
                "--repo",
                str(repo),
                "--run-id",
                "run-val-state-default",
                "--prepare-only",
            ]
        )
        self.assertEqual(rc, 0, f"out={out} err={err}")
        st_default = json.loads(
            (
                repo
                / ".aw"
                / "records"
                / "runs"
                / "run-val-state-default"
                / "state.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(st_default["driver"]["id"], "oc_runipd")
        self.assertEqual(st_default["options"]["action"], "validate")
        self.assertEqual(st_default["options"]["model"], _OC_SONNET)
        self.assertEqual(st_default["options"]["variant"], "high")
        self.assertEqual([it["id6"] for it in st_default["queue"]], ["done01"])
        self.assertEqual(st_default["queue"][0]["action"], "validate")
        self.assertEqual(st_default["queue"][0]["status"], "queued")

        # 2. Mixed Set narrowed with normalized selector `-s executed` succeeds and queues only done01
        rc, out, err = _run_cli(
            [
                "validate",
                "mixset",
                "-s",
                "executed",
                "--repo",
                str(repo),
                "--run-id",
                "run-val-mix-narrow",
                "--prepare-only",
            ]
        )
        self.assertEqual(rc, 0, f"out={out} err={err}")
        st_mix = json.loads(
            (
                repo / ".aw" / "records" / "runs" / "run-val-mix-narrow" / "state.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(st_mix["options"]["action"], "validate")
        self.assertEqual([it["id6"] for it in st_mix["queue"]], ["done01"])

        # 3. Explicit `--host` across `oc`, `agy`, and `codex` (live `--prepare-only` queue
        #    initialization) plus `kiro` (verified through `runners.kiro.main` and `kiro.build_parser`
        #    because live `kiro` dispatch is fail-closed without a V3 qualification registry).
        host_cases = (
            (
                "oc",
                "oc_runipd",
                ["--model", _OC_FLASH, "--variant", "low", "--priority", "high"],
                {"model": _OC_FLASH, "variant": "low"},
            ),
            (
                "agy",
                "agy_runipd",
                ["--model", _AGY_FLASH, "--effort", "high", "--priority", "high"],
                {"model": _AGY_FLASH, "effort": "high"},
            ),
            (
                "codex",
                "codex_runipd",
                ["--model", "gpt-5.3-codex", "--effort", "high", "--priority", "high"],
                {"model": "gpt-5.3-codex", "effort": "high"},
            ),
        )
        for host_name, expected_driver, extra_flags, expected_opts in host_cases:
            rid = f"run-val-host-{host_name}"
            with self.subTest(host=host_name):
                rc, out, err = _run_cli(
                    [
                        "validate",
                        "--host",
                        host_name,
                        "mixset",
                        "-s",
                        "executed",
                        *extra_flags,
                        "--repo",
                        str(repo),
                        "--run-id",
                        rid,
                        "--prepare-only",
                    ]
                )
                self.assertEqual(rc, 0, f"host={host_name} out={out} err={err}")
                st_h = json.loads(
                    (repo / ".aw" / "records" / "runs" / rid / "state.json").read_text(
                        encoding="utf-8"
                    )
                )
                self.assertEqual(st_h["driver"]["id"], expected_driver)
                self.assertEqual(st_h["options"]["action"], "validate")
                for key, val in expected_opts.items():
                    self.assertEqual(st_h["options"][key], val)
                self.assertEqual([it["id6"] for it in st_h["queue"]], ["done01"])

        # Explicit `--host kiro`: verify verbatim forwarding into `runners.kiro.main` and that
        # `runners.kiro.build_parser()` parses the forwarded `--action validate` argv cleanly.
        from agent_workflows.runners import kiro as kiro_runner

        kiro_seen: list[list[str]] = []

        def _fake_kiro_main(argv: Sequence[str]) -> int:
            kiro_seen.append(list(argv))
            return 0

        with mock.patch.object(kiro_runner, "main", side_effect=_fake_kiro_main):
            rc_k, out_k, err_k = _run_cli(
                [
                    "validate",
                    "--host",
                    "kiro",
                    "mixset",
                    "-s",
                    "executed",
                    "--model",
                    "claude-sonnet-4-5",
                    "--effort",
                    "low",
                    "--priority",
                    "high",
                    "--repo",
                    str(repo),
                    "--prepare-only",
                ]
            )
        self.assertEqual(rc_k, 0, f"out={out_k} err={err_k}")
        self.assertEqual(
            kiro_seen,
            [
                [
                    "mixset",
                    "-s",
                    "executed",
                    "--model",
                    "claude-sonnet-4-5",
                    "--effort",
                    "low",
                    "--priority",
                    "high",
                    "--repo",
                    str(repo),
                    "--prepare-only",
                    "--action",
                    "validate",
                ]
            ],
        )
        kiro_parsed = kiro_runner.build_parser().parse_args(["start", *kiro_seen[0]])
        self.assertEqual(kiro_parsed.action, "validate")
        self.assertEqual(kiro_parsed.model, "claude-sonnet-4-5")
        self.assertEqual(kiro_parsed.effort, "low")
        self.assertTrue(kiro_parsed.prepare_only)

        # 4. `--as <profile>` selects that profile's host and preserves CLI flag overrides verbatim
        rc, out, err = _run_cli(
            [
                "validate",
                "--as",
                "agy-val",
                "doneset",
                "--effort",
                "low",
                "--repo",
                str(repo),
                "--run-id",
                "run-val-as-agy",
                "--prepare-only",
            ]
        )
        self.assertEqual(rc, 0, f"out={out} err={err}")
        st_as = json.loads(
            (
                repo / ".aw" / "records" / "runs" / "run-val-as-agy" / "state.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(st_as["driver"]["id"], "agy_runipd")
        self.assertEqual(st_as["options"]["action"], "validate")
        self.assertEqual(st_as["options"]["model"], _AGY_OPUS)
        self.assertEqual(st_as["options"]["effort"], "low")
        self.assertEqual([it["id6"] for it in st_as["queue"]], ["done02"])

        # 5. Direct `run_dispatch.dispatch_verb("validate", ...)` forwards verbatim through `dispatch_for_state`
        captured: list[tuple[str, list[str], Optional[str], Optional[str]]] = []

        def _fake_dispatch_for_state(
            state: str,
            tail: Sequence[str],
            *,
            host: Optional[str] = None,
            profile: Optional[str] = None,
            env=None,
            which=None,
        ) -> int:
            captured.append((state, list(tail), host, profile))
            return 0

        with mock.patch.object(
            run_dispatch, "dispatch_for_state", side_effect=_fake_dispatch_for_state
        ):
            rc_direct = run_dispatch.dispatch_verb(
                "validate",
                [
                    "--host",
                    "codex",
                    "--as",
                    "codex-val",
                    "done01",
                    "--effort",
                    "medium",
                ],
            )
        self.assertEqual(rc_direct, 0)
        self.assertEqual(
            captured,
            [
                (
                    "validate",
                    ["done01", "--effort", "medium", "--action", "validate"],
                    "codex",
                    "codex-val",
                )
            ],
        )

    def test_single_host_path_fallback_opencode_only_and_agy_only(self) -> None:
        # Empty profile store: single-host PATH detection picks opencode-only or agy-only automatically.
        repo = self._seed_validate_repo()

        with mock.patch("shutil.which", side_effect=_make_which("opencode")):
            rc, out, err = _run_cli(
                [
                    "validate",
                    "done01",
                    "--repo",
                    str(repo),
                    "--run-id",
                    "run-val-path-oc",
                    "--prepare-only",
                ]
            )
            self.assertEqual(rc, 0, f"out={out} err={err}")
            st_oc = json.loads(
                (
                    repo / ".aw" / "records" / "runs" / "run-val-path-oc" / "state.json"
                ).read_text(encoding="utf-8")
            )
            self.assertEqual(st_oc["driver"]["id"], "oc_runipd")
            self.assertEqual(st_oc["options"]["action"], "validate")

        with mock.patch("shutil.which", side_effect=_make_which("agy")):
            rc, out, err = _run_cli(
                [
                    "validate",
                    "done01",
                    "--repo",
                    str(repo),
                    "--run-id",
                    "run-val-path-agy",
                    "--prepare-only",
                ]
            )
            self.assertEqual(rc, 0, f"out={out} err={err}")
            st_agy = json.loads(
                (
                    repo
                    / ".aw"
                    / "records"
                    / "runs"
                    / "run-val-path-agy"
                    / "state.json"
                ).read_text(encoding="utf-8")
            )
            self.assertEqual(st_agy["driver"]["id"], "agy_runipd")
            self.assertEqual(st_agy["options"]["action"], "validate")

        # Ambiguous PATH (both binaries, no default_runner) refuses with exit 2 and no new run dir.
        before = self._run_dirs(repo)
        with mock.patch("shutil.which", side_effect=_make_which("opencode", "agy")):
            rc, _out, err = _run_cli(
                ["validate", "done01", "--repo", str(repo), "--prepare-only"]
            )
            self.assertEqual(rc, 2)
            self.assertIn("aw profile default-runner", err)
        self.assertEqual(self._run_dirs(repo), before)

    def test_refusals_create_zero_run_directories(self) -> None:
        self._seed_validate_profiles()
        repo = self._seed_validate_repo()

        # Bare `aw validate`, status selectors (`all`, `reviews`), non-executed plans,
        # un-narrowed mixed Set, spec, and backlog items all refuse at exit 2 with zero run dirs.
        refusal_cases = (
            ("bare", []),
            ("status-all", ["all"]),
            ("status-reviews", ["reviews"]),
            ("pending-approved", ["exec01"]),
            ("to-review", ["revw01"]),
            ("draft", ["drft01"]),
            ("reviewed", ["rvwed1"]),
            ("mixed-set-unnarrowed", ["mixset"]),
            ("spec", ["spec01"]),
            ("backlog", ["bklg01"]),
        )
        for label, sel_args in refusal_cases:
            with self.subTest(case=label):
                rc, _out, err = _run_cli(
                    ["validate", *sel_args, "--repo", str(repo), "--prepare-only"]
                )
                self.assertEqual(rc, 2, f"case={label} err={err}")
                self.assertEqual(
                    self._run_dirs(repo), [], f"case={label} created run dir"
                )

        # `aw validate reviews` on a repository with ZERO to-review items still refuses at exit 2.
        empty_rev_repo = copy_template_repo(self.base / "repo-no-reviews")
        RecordBuilder(empty_rev_repo).plan(
            id6="done99",
            set_name="onlydone",
            order=1,
            slug="only-executed-plan",
            status="executed",
            disposition="executed",
            title="IPD: Only executed plan",
            scope_paths="src/only.py",
        )
        _git_commit_all(empty_rev_repo, "seed repo with zero to-review items")
        for status_sel in ("all", "reviews"):
            with self.subTest(empty_reviews_selector=status_sel):
                rc, _out, err = _run_cli(
                    [
                        "validate",
                        status_sel,
                        "--repo",
                        str(empty_rev_repo),
                        "--prepare-only",
                    ]
                )
                self.assertEqual(rc, 2, f"selector={status_sel} err={err}")
                self.assertEqual(self._run_dirs(empty_rev_repo), [])

        # Missing value for router flags `--host` / `--as` refuses at exit 2.
        for bad_argv in (
            ["validate", "--host"],
            ["validate", "--as"],
            ["validate", "--host="],
            ["validate", "--as="],
        ):
            with self.subTest(bad_argv=bad_argv):
                rc, _out, err = _run_cli(bad_argv)
                self.assertEqual(rc, 2)
                self.assertIn("requires a", err)

    def test_existing_verbs_hosts_and_deterministic_checks_remain_unaffected(
        self,
    ) -> None:
        self._seed_validate_profiles()
        repo = self._seed_validate_repo()

        # Deterministic local checks (`aw check` and `aw doctor`) stay untouched.
        rc_chk, _out_chk, err_chk = _run_cli(["check", "--dir", str(repo)])
        self.assertIn(rc_chk, (0, 1), f"unexpected exit for aw check: {err_chk}")
        rc_doc, _out_doc, err_doc = _run_cli(["doctor", "--dir", str(repo)])
        self.assertIn(rc_doc, (0, 1), f"unexpected exit for aw doctor: {err_doc}")

        # Existing runner verbs, `aw approve`, `aw run`, and all four host groups stay intact.
        for help_argv in (
            ["review", "--help"],
            ["exec", "--help"],
            ["plan", "--help"],
            ["approve", "--help"],
            ["run", "ipd", "--help"],
            ["oc", "run", "--help"],
            ["agy", "run", "--help"],
            ["kiro", "run", "--help"],
            ["codex", "run", "--help"],
        ):
            with self.subTest(help_argv=help_argv):
                rc, out, err = _run_cli(help_argv)
                self.assertEqual(rc, 0, f"argv={help_argv} err={err}")
                self.assertTrue(out.strip(), f"argv={help_argv} produced empty help")


if __name__ == "__main__":
    unittest.main()
