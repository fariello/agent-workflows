"""End-to-end behavioral tests for companion storage layout, Git detection, target containment, and guidance.

Covers IPD 50fag-vax19 (Set companion-bugs, Order 01; backlog 80zeh-bub49 items 1, 2, 4, 5, 9).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pytest

from agent_workflows import (
    artifact_core,
    cli,
    engine,
    project_context,
    project_layout,
    record_placement,
    storage,
    work_cmd,
)
from agent_workflows.install_wizard import ProjectPolicy
from agent_workflows.project_context import PathSecurityError
from agent_workflows.project_schema import (
    DeliveryMode,
    DurabilityState,
    Preset,
    RecordsBackend,
)
from agent_workflows.storage import get_storage_status, init_records_storage
from tests import support
from tests.support import REPO_ROOT, init_repo
from tests.record_builder import RecordBuilder

WORKFLOWS_SOURCE = REPO_ROOT / ".aw" / "system" / "workflows"


def _make_env(tmp_root: Path) -> dict[str, str]:
    home = tmp_root / "home"
    aw_home = tmp_root / "aw_home"
    home.mkdir(parents=True, exist_ok=True)
    aw_home.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["AW_NO_REEXEC"] = "1"
    env["HOME"] = str(home)
    env["AW_HOME"] = str(aw_home)
    env["XDG_CONFIG_HOME"] = str(home / ".config")
    env["GIT_AUTHOR_NAME"] = "Test Author"
    env["GIT_AUTHOR_EMAIL"] = "test@example.com"
    env["GIT_COMMITTER_NAME"] = "Test Committer"
    env["GIT_COMMITTER_EMAIL"] = "test@example.com"
    return env


def _run_aw(
    args: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "agent_workflows", *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _git_head(repo: Path) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


def _extract_managed_block(text: str) -> str:
    open_m = re.search(r"<!--\s*aw:block\s*-->", text)
    close_m = re.search(r"<!--\s*/aw:block\s*-->", text)
    if open_m and close_m:
        return text[open_m.end() : close_m.start()]
    return ""


def _run_aw_inproc(
    args: list[str],
    *,
    env: dict[str, str],
) -> tuple[int, str, str]:
    """Run ``aw`` CLI in-process with isolated env, returning (rc, stdout, stderr)."""
    saved = {
        k: os.environ.get(k)
        for k in ("HOME", "AW_HOME", "XDG_CONFIG_HOME", "AW_NO_REEXEC")
    }
    for k in saved:
        os.environ[k] = env[k]
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            try:
                rc = int(cli.main(args))
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 1
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _run_commit_inproc(
    target: Path,
    argv_after_commit: list[str],
    *,
    env: dict[str, str],
) -> tuple[int, str, str]:
    """Invoke ``work_cmd.run_commit`` directly with isolated env."""
    saved = {
        k: os.environ.get(k)
        for k in ("HOME", "AW_HOME", "XDG_CONFIG_HOME", "AW_NO_REEXEC")
    }
    for k in saved:
        os.environ[k] = env[k]
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    ns = argparse.Namespace(
        dir=str(target),
        no_plan=False,
        message=None,
        no_commit=False,
        commit=True,
        scope_reason=[],
        path_argv=list(argv_after_commit),
    )
    try:
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            rc = work_cmd.run_commit(ns)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _install_companion_fixture(
    td_path: Path,
    *,
    commit_install: bool = True,
    subprocess_install: bool = False,
) -> tuple[Path, Path, dict[str, str]]:
    """Provision real target + companion Git repos using public-target-private-companion."""
    target = td_path / "target_repo"
    companion = td_path / "companion_repo"
    init_repo(target)
    (target / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    support.git(target, "add", "app.py")
    support.git(target, "commit", "-m", "initial target commit")

    env = _make_env(td_path)
    install_argv = [
        "install",
        str(target),
        "--preset",
        "public-target-private-companion",
        "--companion-dir",
        str(companion),
        "-y",
        "--no-interactive",
    ]
    if subprocess_install:
        install_res = _run_aw(install_argv, cwd=REPO_ROOT, env=env)
        rc, out, err = install_res.returncode, install_res.stdout, install_res.stderr
    else:
        rc, out, err = _run_aw_inproc(install_argv, env=env)
    if rc != 0:
        raise AssertionError(
            f"Companion install failed (exit {rc}):\nSTDOUT:\n{out}\nSTDERR:\n{err}"
        )

    if commit_install:
        subprocess.run(
            ["git", "-C", str(target), "add", ".aw/.gitignore", "AGENTS.md"],
            env=env,
            capture_output=True,
            check=False,
        )
        subprocess.run(
            ["git", "-C", str(target), "commit", "-m", "commit aw install files"],
            env=env,
            capture_output=True,
            check=False,
        )

    return target, companion, env


class TestCompanionContainmentAndStorage(unittest.TestCase):
    """End-to-end tests for companion layout, Git detection, containment, and guidance."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_a_and_b_companion_layout_and_git_detection(self) -> None:
        """(a)-(b) Companion creates <companion>/records/ (no decoy .aw/records/), detects <companion>/.git,
        distinguishes unborn HEAD vs committed repo, and avoids nesting <companion>/records/.git."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _install_companion_fixture(td_path)

            # (a) Real records dir exists; empty decoy .aw/records does NOT exist.
            self.assertTrue((companion / "records").is_dir())
            self.assertFalse((companion / ".aw" / "records").exists())
            self.assertTrue((companion / ".git").exists())
            self.assertFalse((companion / "records" / ".git").exists())

            # (b1) Companion Git repo initialized with zero commits (unborn HEAD)
            res_json_zero = _run_aw(
                ["storage", "status", "--repo", str(target), "--json"],
                cwd=REPO_ROOT,
                env=env,
            )
            self.assertEqual(
                res_json_zero.returncode,
                0,
                f"storage status --json failed:\n{res_json_zero.stdout}\n{res_json_zero.stderr}",
            )
            payload_zero = json.loads(res_json_zero.stdout)
            data_zero = payload_zero.get("data", payload_zero)
            self.assertEqual(data_zero["records_backend"], "companion")
            self.assertTrue(data_zero["has_git"])
            self.assertEqual(
                data_zero["durability_state"], DurabilityState.LOCAL_GIT.value
            )
            rec_zero = data_zero["recommendation"]
            self.assertIn("no commits", rec_zero.lower())

            rc_human_zero, out_human_zero, _ = _run_aw_inproc(
                ["storage", "status", "--repo", str(target)],
                env=env,
            )
            self.assertEqual(rc_human_zero, 0)
            self.assertRegex(out_human_zero, r"Has Git:\s+True")
            self.assertIn("local-git", out_human_zero)

            # (b2) Commit inside companion repo -> recommendation distinguishes committed history
            (companion / "records" / "note.md").write_text("# Note\n", encoding="utf-8")
            subprocess.run(
                ["git", "-C", str(companion), "config", "user.name", "Test Author"],
                check=True,
                capture_output=True,
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(companion),
                    "config",
                    "user.email",
                    "test@example.com",
                ],
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ["git", "-C", str(companion), "add", "records/note.md"],
                check=True,
                capture_output=True,
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(companion),
                    "commit",
                    "-m",
                    "initial companion commit",
                ],
                check=True,
                capture_output=True,
                env=env,
            )

            rc_json_committed, out_json_committed, _ = _run_aw_inproc(
                ["storage", "status", "--repo", str(target), "--json"],
                env=env,
            )
            self.assertEqual(rc_json_committed, 0)
            payload_committed = json.loads(out_json_committed)
            data_committed = payload_committed.get("data", payload_committed)
            self.assertTrue(data_committed["has_git"])
            self.assertEqual(
                data_committed["durability_state"], DurabilityState.LOCAL_GIT.value
            )
            rec_committed = data_committed["recommendation"]
            self.assertNotEqual(rec_zero, rec_committed)
            self.assertNotIn("no commits", rec_committed.lower())
            self.assertIn("local git history", rec_committed.lower())

            rc_human_committed, out_human_committed, _ = _run_aw_inproc(
                ["storage", "status", "--repo", str(target)],
                env=env,
            )
            self.assertEqual(rc_human_committed, 0)
            self.assertRegex(out_human_committed, r"Has Git:\s+True")

            # (b3) init_records_storage does NOT create nested <companion>/records/.git
            st_init = init_records_storage(
                repo_path=str(target), aw_home=env["AW_HOME"], git_init=True
            )
            self.assertTrue(st_init.has_git)
            self.assertFalse((companion / "records" / ".git").exists())

            # (b4) Remote on <companion>/.git is detected via resolved Git root
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(companion),
                    "remote",
                    "add",
                    "origin",
                    "https://example.invalid/companion.git",
                ],
                check=True,
                capture_output=True,
            )
            with patch("agent_workflows.storage._remote_reachable", return_value=False):
                st_remote = get_storage_status(
                    repo_path=str(target), aw_home=env["AW_HOME"]
                )
            self.assertTrue(st_remote.has_git)
            self.assertEqual(st_remote.remote_url, "example.invalid/companion")
            self.assertEqual(
                st_remote.durability_state, DurabilityState.UNACKNOWLEDGED_REMOTE.value
            )

            # (b5) If <companion>/.git is absent, init_records_storage initializes <companion>/.git (not records/.git)
            def _handle_readonly(func, p, _exc_info):
                os.chmod(p, stat.S_IWRITE)
                func(p)

            shutil.rmtree(companion / ".git", onerror=_handle_readonly)
            st_unversioned = get_storage_status(
                repo_path=str(target), aw_home=env["AW_HOME"]
            )
            self.assertFalse(st_unversioned.has_git)
            self.assertEqual(
                st_unversioned.durability_state, DurabilityState.UNVERSIONED.value
            )
            st_reinit = init_records_storage(
                repo_path=str(target), aw_home=env["AW_HOME"], git_init=True
            )
            self.assertTrue(st_reinit.has_git)
            self.assertTrue((companion / ".git").is_dir())
            self.assertFalse((companion / "records" / ".git").exists())

    def test_c_target_aw_gitignore_ignores_records_on_fresh_and_reinstall(self) -> None:
        """(c) Fresh install and re-install both ensure target .aw/.gitignore ignores .aw/records/,
        while dry-run makes no writes."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, _companion, env = _install_companion_fixture(td_path)

            aw_gi = target / ".aw" / ".gitignore"
            self.assertTrue(aw_gi.is_file())
            gi_lines = [
                ln.strip() for ln in aw_gi.read_text(encoding="utf-8").splitlines()
            ]
            self.assertIn("/records/", gi_lines)

            stray = target / ".aw" / "records" / "plans" / "pending" / "stray.ipd.md"
            stray.parent.mkdir(parents=True, exist_ok=True)
            stray.write_text("# Stray\n", encoding="utf-8")

            ci_fresh = subprocess.run(
                [
                    "git",
                    "-C",
                    str(target),
                    "check-ignore",
                    "-v",
                    ".aw/records/plans/pending/stray.ipd.md",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(ci_fresh.returncode, 0, f"Not ignored: {ci_fresh.stderr}")
            self.assertIn(".aw/.gitignore", ci_fresh.stdout)
            self.assertIn("/records/", ci_fresh.stdout)

            # Simulate an already-installed companion repo whose .aw/.gitignore predates /records/
            stripped = (
                "\n".join(
                    ln
                    for ln in aw_gi.read_text(encoding="utf-8").splitlines()
                    if ln.strip() != "/records/" and "companion backend:" not in ln
                )
                + "\n"
            )
            aw_gi.write_text(stripped, encoding="utf-8")
            support.git(target, "add", ".aw/.gitignore")
            support.git(target, "commit", "-m", "strip /records/ from .aw/.gitignore")

            ci_before = subprocess.run(
                [
                    "git",
                    "-C",
                    str(target),
                    "check-ignore",
                    ".aw/records/plans/pending/stray.ipd.md",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(
                ci_before.returncode,
                0,
                "Precondition failed: stray file should not be ignored after stripping /records/",
            )

            # Dry-run re-install must NOT modify .aw/.gitignore
            prev_aw_home = os.environ.get("AW_HOME")
            os.environ["AW_HOME"] = env["AW_HOME"]
            try:
                engine.install_into_repo(
                    target, WORKFLOWS_SOURCE, dry_run=True, yes=True, no_color=True
                )
            finally:
                if prev_aw_home is None:
                    os.environ.pop("AW_HOME", None)
                else:
                    os.environ["AW_HOME"] = prev_aw_home
            self.assertEqual(aw_gi.read_text(encoding="utf-8"), stripped)

            # Real re-install must restore anchored /records/ and stage .aw/.gitignore
            rc_re, out_re, err_re = _run_aw_inproc(
                [
                    "install",
                    str(target),
                    "-y",
                    "--no-interactive",
                ],
                env=env,
            )
            self.assertEqual(
                rc_re,
                0,
                f"Re-install failed:\n{out_re}\n{err_re}",
            )
            re_lines = [
                ln.strip() for ln in aw_gi.read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual(re_lines.count("/records/"), 1)

            ci_after = subprocess.run(
                [
                    "git",
                    "-C",
                    str(target),
                    "check-ignore",
                    "-v",
                    ".aw/records/plans/pending/stray.ipd.md",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                ci_after.returncode,
                0,
                f"Not ignored after reinstall: {ci_after.stderr}",
            )
            self.assertIn(".aw/.gitignore", ci_after.stdout)
            self.assertIn("/records/", ci_after.stdout)

    def test_d1_aw_commit_refuses_target_records_in_companion_mode(self) -> None:
        """(d1) aw commit refuses .aw/records/** across all bypass attempts in companion mode
        while permitting normal code commits once staged records are cleared."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _install_companion_fixture(td_path)

            # Create a real plan and a grandfathered plan in the companion records root.
            plan_id = "ab12cd"
            plan_name = f"20261121-test-01-{plan_id}-sample.ipd.md"
            comp_plan = companion / "records" / "plans" / "pending" / plan_name
            comp_plan.parent.mkdir(parents=True, exist_ok=True)
            comp_plan.write_text(
                RecordBuilder().plan(
                    title="Sample companion plan",
                    when="2026-11-21",
                    plan_role="child",
                    scope_paths="app.py, .aw/records/plans/pending/leak.ipd.md",
                    status="approved",
                    short_description="Sample plan",
                    work_kind="bug",
                    priority="medium",
                    set="test",
                    order=1,
                    highest_e_allocated="01",
                    id6=plan_id,
                    body="## Detailed Implementation Checklist (TODO)\n\n- [ ] E-01 Update app\n  - Depends on: none\n  - Expected outcome: Updated\n  - Execution state: pending\n\n## Validation and cross-check\n\n- [ ] V-01 validates E-01\n  - Required evidence: diff\n  - Observed evidence:\n  - Result: pending",
                    text_only=True,
                ),
                encoding="utf-8",
            )
            gf_id = "ef34gh"
            gf_plan = (
                companion
                / "records"
                / "plans"
                / "pending"
                / f"20261121-test-02-{gf_id}-grandfathered.ipd.md"
            )
            gf_plan.write_text(
                RecordBuilder().plan(
                    title="Grandfathered companion plan",
                    when="2026-11-21",
                    status="approved",
                    id6=gf_id,
                    text_only=True,
                ),
                encoding="utf-8",
            )

            # Plant a stray file under target-local .aw/records/
            stray_rel = ".aw/records/plans/pending/leak.ipd.md"
            stray_abs = target / stray_rel
            stray_abs.parent.mkdir(parents=True, exist_ok=True)
            stray_abs.write_text("# Private leak\n", encoding="utf-8")

            # Also plant a symlink in target root pointing into .aw/records/
            sym_path = target / "sneaky_link.md"
            sym_path.symlink_to(stray_abs)

            head_before = _git_head(target)

            # 1. --no-plan direct path (real CLI subprocess E2E)
            res_no_plan = _run_aw(
                ["commit", "--no-plan", "-m", "leak test", "--", stray_rel],
                cwd=target,
                env=env,
            )
            self.assertEqual(
                res_no_plan.returncode, 1, res_no_plan.stdout + res_no_plan.stderr
            )
            self.assertIn("aw path records", res_no_plan.stdout)
            self.assertIn(
                companion.resolve().as_posix(), res_no_plan.stdout.replace("\\", "/")
            )
            self.assertIn(stray_rel, res_no_plan.stdout)
            self.assertEqual(_git_head(target), head_before)

            # 2. Plan-governed commit (even when Scope-Paths lists .aw/records/...)
            rc_plan, out_plan, err_plan = _run_commit_inproc(
                target, [plan_id, "-m", "plan leak", "--", stray_rel], env=env
            )
            self.assertEqual(rc_plan, 1, out_plan + err_plan)
            self.assertIn("aw path records", out_plan)
            self.assertEqual(_git_head(target), head_before)

            # 3. Grandfathered plan (no Scope-Paths)
            rc_gf, out_gf, err_gf = _run_commit_inproc(
                target, [gf_id, "-m", "gf leak", "--", stray_rel], env=env
            )
            self.assertEqual(rc_gf, 1, out_gf + err_gf)
            self.assertIn("aw path records", out_gf)
            self.assertEqual(_git_head(target), head_before)

            # 4. With --scope-reason supplied
            rc_reason, out_reason, err_reason = _run_commit_inproc(
                target,
                [
                    plan_id,
                    "--scope-reason",
                    f"{stray_rel}=attempt bypass",
                    "-m",
                    "bypass",
                    "--",
                    stray_rel,
                ],
                env=env,
            )
            self.assertEqual(rc_reason, 1, out_reason + err_reason)
            self.assertIn("aw path records", out_reason)
            self.assertEqual(_git_head(target), head_before)

            # 5. Normalized paths: ./ prefix, .. segment, backslashes, absolute path, symlink
            variant_paths = [
                f"./{stray_rel}",
                f"sub/../{stray_rel}",
                stray_rel.replace("/", "\\"),
                str(stray_abs),
                "sneaky_link.md",
            ]
            for variant in variant_paths:
                with self.subTest(variant=variant):
                    rc_v, out_v, err_v = _run_commit_inproc(
                        target,
                        ["--no-plan", "-m", "variant", "--", variant],
                        env=env,
                    )
                    self.assertEqual(
                        rc_v,
                        1,
                        f"Variant {variant!r} was not refused:\n{out_v}\n{err_v}",
                    )
                    self.assertIn("aw path records", out_v)
                    self.assertEqual(_git_head(target), head_before)

            # Remove symlink before testing normal commits
            sym_path.unlink()

            # 6. Directory target `.aw` when `.aw/records` has an unignored file
            aw_gi = target / ".aw" / ".gitignore"
            saved_gi = aw_gi.read_text(encoding="utf-8")
            aw_gi.write_text(
                "\n".join(
                    ln for ln in saved_gi.splitlines() if ln.strip() != "/records/"
                )
                + "\n",
                encoding="utf-8",
            )
            rc_dir, out_dir, err_dir = _run_commit_inproc(
                target, ["--no-plan", "-m", "dir target", "--", ".aw"], env=env
            )
            self.assertEqual(rc_dir, 1, out_dir + err_dir)
            self.assertIn("aw path records", out_dir)
            self.assertEqual(_git_head(target), head_before)
            aw_gi.write_text(saved_gi, encoding="utf-8")

            # 7. Pre-staged .aw/records/** file must refuse even when requesting a normal code file
            support.git(target, "add", "-f", stray_rel)
            (target / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
            rc_staged, out_staged, err_staged = _run_commit_inproc(
                target,
                ["--no-plan", "-m", "code with staged leak", "--", "app.py"],
                env=env,
            )
            self.assertEqual(rc_staged, 1, out_staged + err_staged)
            self.assertIn("aw path records", out_staged)
            self.assertIn(f"git restore --staged {stray_rel}", out_staged)
            self.assertEqual(_git_head(target), head_before)

            # Unstage the stray file -> normal code commit in companion mode succeeds!
            support.git(target, "restore", "--staged", stray_rel)
            rc_code, out_code, err_code = _run_commit_inproc(
                target,
                ["--no-plan", "-m", "legit code change", "--", "app.py"],
                env=env,
            )
            self.assertEqual(rc_code, 0, out_code + err_code)
            self.assertNotEqual(_git_head(target), head_before)

    def test_d2_aw_commit_permits_records_in_private_target_mode(self) -> None:
        """(d2) Non-companion private-target repo still permits committing .aw/records/**."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            env = _make_env(td_path)
            priv_target = td_path / "private_target"
            init_repo(priv_target)
            (priv_target / "app.py").write_text("X = 1\n", encoding="utf-8")
            support.git(priv_target, "add", "app.py")
            support.git(priv_target, "commit", "-m", "init private")
            priv_rc, priv_out, priv_err = _run_aw_inproc(
                [
                    "install",
                    str(priv_target),
                    "--preset",
                    "private-target",
                    "-y",
                    "--no-interactive",
                ],
                env=env,
            )
            self.assertEqual(priv_rc, 0, priv_out + priv_err)
            priv_rec = (
                priv_target / ".aw" / "records" / "plans" / "pending" / "ok.ipd.md"
            )
            priv_rec.parent.mkdir(parents=True, exist_ok=True)
            priv_rec.write_text("# Private-target plan\n", encoding="utf-8")
            priv_head_before = _git_head(priv_target)
            rc_priv, out_priv, err_priv = _run_commit_inproc(
                priv_target,
                [
                    "--no-plan",
                    "-m",
                    "commit plan in private-target",
                    "--",
                    ".aw/records/plans/pending/ok.ipd.md",
                ],
                env=env,
            )
            self.assertEqual(rc_priv, 0, out_priv + err_priv)
            self.assertNotEqual(_git_head(priv_target), priv_head_before)

    def test_e_agents_md_companion_guidance_and_non_companion_invariance(self) -> None:
        """(e) Companion AGENTS.md names aw path records and authoring verbs without AW-only tokens
        or em/en dashes; non-companion AGENTS.md omits the companion note and keeps 1-arg callers."""
        aw_only_tokens = [
            "python3 -m pytest",
            "pyproject.toml",
            "RELEASING.md",
            "CONTRIBUTING.md",
            "GUIDING_PRINCIPLES",
            "oc_runipd.py",
            "runner_shared.py",
            "ipd-spec",
        ]

        # 1-argument callers remain backwards-compatible and omit companion note.
        default_prose = engine.agents_pointer_prose("aw")
        default_sections = engine.agents_managed_sections("aw")
        self.assertNotIn("Companion records storage", default_prose)
        self.assertEqual(
            default_sections[0].lines,
            default_prose.splitlines(),
        )

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, _companion, env = _install_companion_fixture(td_path)
            agents_text = (target / "AGENTS.md").read_text(encoding="utf-8")
            managed_comp = _extract_managed_block(agents_text)

            self.assertIn("aw path records", managed_comp)
            self.assertIn("aw ipd scaffold", managed_comp)
            self.assertIn("aw backlog new", managed_comp)
            self.assertIn("aw specs new", managed_comp)
            self.assertIn("aw research new", managed_comp)
            self.assertIn("public-target-private-companion", managed_comp)
            self.assertNotIn("\u2014", managed_comp)  # no em dash
            self.assertNotIn("\u2013", managed_comp)  # no en dash
            for tok in aw_only_tokens:
                self.assertNotIn(tok, managed_comp)

            # Non-companion private-target install omits the companion note.
            priv_target = td_path / "private_target"
            init_repo(priv_target)
            (priv_target / "app.py").write_text("X = 1\n", encoding="utf-8")
            support.git(priv_target, "add", "app.py")
            support.git(priv_target, "commit", "-m", "init private")
            priv_rc, priv_out, priv_err = _run_aw_inproc(
                [
                    "install",
                    str(priv_target),
                    "--preset",
                    "private-target",
                    "-y",
                    "--no-interactive",
                ],
                env=env,
            )
            self.assertEqual(priv_rc, 0, priv_out + priv_err)
            managed_priv = _extract_managed_block(
                (priv_target / "AGENTS.md").read_text(encoding="utf-8")
            )
            self.assertNotIn("Companion records storage", managed_priv)
            self.assertNotIn("public-target-private-companion", managed_priv)


class TestCompanionCoreStorageAndContextFixes(unittest.TestCase):
    """Behavioral tests for E-02, E-03, and E-05 companion fixes."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.env = _make_env(self.root)
        self.aw_home = Path(self.env["AW_HOME"])
        project_context._RESOLVE_CTX_CACHE.clear()

    def tearDown(self) -> None:
        project_context._RESOLVE_CTX_CACHE.clear()
        self._tmp.cleanup()

    def _init_target_with_companion_policy(
        self, name: str = "target", companion_dir: Path | None = None
    ) -> Path:
        repo = self.root / name
        init_repo(repo)
        (repo / "app.py").write_text("X = 1\n", encoding="utf-8")
        support.git(repo, "add", "app.py")
        support.git(repo, "commit", "-m", "init")
        cfg_dir = repo / ".aw" / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "preset": Preset.PUBLIC_TARGET_PRIVATE_COMPANION.value,
                    "delivery_mode": DeliveryMode.TRACKED.value,
                    "records_backend": RecordsBackend.COMPANION.value,
                }
            ),
            encoding="utf-8",
        )
        if companion_dir is not None:
            (cfg_dir / "local.json").write_text(
                json.dumps({"companion_dir": str(companion_dir)}), encoding="utf-8"
            )
        return repo

    @pytest.mark.core
    def test_companion_dir_security_explicit_local_json_and_worktree(self) -> None:
        repo = self._init_target_with_companion_policy("sec_target")
        nested_inside = repo / "nested_comp"
        enclosing_parent = repo.parent

        with patch.dict(os.environ, self.env, clear=False):
            # Explicit companion_dir: nested inside, enclosing parent, traversal
            for bad in (
                str(nested_inside),
                str(enclosing_parent),
                f"{self.root}/../escape_comp",
            ):
                with self.assertRaises(PathSecurityError):
                    project_context.resolve_project_context(
                        target_repo=str(repo),
                        records_backend=RecordsBackend.COMPANION.value,
                        companion_dir=bad,
                        aw_home=str(self.aw_home),
                    )

            # local.json companion_dir: nested inside, enclosing parent, traversal
            local_file = repo / ".aw" / "config" / "local.json"
            for bad in (
                str(nested_inside),
                str(enclosing_parent),
                f"{self.root}/../escape_local",
            ):
                local_file.write_text(
                    json.dumps({"companion_dir": bad}), encoding="utf-8"
                )
                with self.assertRaises(PathSecurityError):
                    project_context.resolve_project_context(
                        target_repo=str(repo), aw_home=str(self.aw_home)
                    )
            local_file.unlink()

            # Linked worktree: rejects nesting inside primary OR inside worktree
            wt = self.root / "sec_wt"
            support.git(repo, "worktree", "add", "-q", "-b", "wt-sec", str(wt))
            for bad in (str(repo / "in_primary"), str(wt / "in_wt")):
                with self.assertRaises(PathSecurityError):
                    project_context.resolve_project_context(
                        target_repo=str(wt),
                        records_backend=RecordsBackend.COMPANION.value,
                        companion_dir=bad,
                        aw_home=str(self.aw_home),
                    )

    @pytest.mark.core
    def test_record_owner_root_resolves_relative_companion_record_path(self) -> None:
        comp = self.root / "rel_target.aw"
        repo = self._init_target_with_companion_policy("rel_target", companion_dir=comp)
        plan_dir = comp / "records" / "plans" / "pending"
        plan_dir.mkdir(parents=True)
        (plan_dir / "sample.ipd.md").write_text("# plan\n", encoding="utf-8")

        old_cwd = Path.cwd()
        try:
            os.chdir(plan_dir)
            with patch.dict(os.environ, self.env, clear=False):
                owner = project_context.record_owner_root(
                    "sample.ipd.md", aw_home=str(self.aw_home)
                )
        finally:
            os.chdir(old_cwd)
        self.assertEqual(owner, repo)

    def test_attach_move_reattach_detach_local_json_sync_and_sha256_identity(
        self,
    ) -> None:
        repo = self._init_target_with_companion_policy("sync_target")
        comp1 = self.root / "comp_one"
        comp2 = self.root / "comp_two"
        init_repo(comp1)
        init_repo(comp2)

        local_file = repo / ".aw" / "config" / "local.json"
        att_file = repo / ".aw" / "state" / "durable" / "companion_attachment.json"

        with patch.dict(os.environ, self.env, clear=False):
            # dry_run=True performs zero writes
            storage.attach_companion(
                repo, comp1, dry_run=True, aw_home=str(self.aw_home)
            )
            self.assertFalse(local_file.exists())
            self.assertFalse(att_file.exists())
            self.assertFalse((comp1 / ".aw" / "companion_identity.json").exists())

            # Seed local.json with extra key -> attach preserves extra key and sets companion_dir
            local_file.write_text(
                json.dumps({"human_slug": "keep-me", "custom_flag": True}),
                encoding="utf-8",
            )
            res_att = storage.attach_companion(repo, comp1, aw_home=str(self.aw_home))
            local_after_att = json.loads(local_file.read_text(encoding="utf-8"))
            self.assertEqual(local_after_att["companion_dir"], comp1.as_posix())
            self.assertEqual(local_after_att["human_slug"], "keep-me")
            self.assertTrue(local_after_att["custom_flag"])
            self.assertEqual(
                Path(res_att["storage_status"]["records_path"]).resolve(),
                (comp1 / "records").resolve(),
            )
            ctx_att = project_context.resolve_project_context(
                target_repo=str(repo), aw_home=str(self.aw_home)
            )
            self.assertEqual(
                Path(ctx_att.logical_roots["records"]).resolve(),
                (comp1 / "records").resolve(),
            )

            # Identity file carries 64-char SHA-256 hex digest with NO raw local path
            ident1_raw = (comp1 / ".aw" / "companion_identity.json").read_text(
                encoding="utf-8"
            )
            ident1 = json.loads(ident1_raw)
            self.assertRegex(ident1["git_common_dir_hash"], r"^[0-9a-f]{64}$")
            self.assertNotIn(str(self.root), ident1_raw)
            self.assertNotIn(str(comp1), ident1_raw)

            # move_companion updates local.json, context resolves comp2 immediately, identity hashed
            storage.move_companion(repo, comp2, aw_home=str(self.aw_home))
            local_after_move = json.loads(local_file.read_text(encoding="utf-8"))
            self.assertEqual(local_after_move["companion_dir"], comp2.as_posix())
            self.assertEqual(local_after_move["human_slug"], "keep-me")
            ctx_move = project_context.resolve_project_context(
                target_repo=str(repo), aw_home=str(self.aw_home)
            )
            self.assertEqual(
                Path(ctx_move.logical_roots["records"]).resolve(),
                (comp2 / "records").resolve(),
            )
            ident2_raw = (comp2 / ".aw" / "companion_identity.json").read_text(
                encoding="utf-8"
            )
            ident2 = json.loads(ident2_raw)
            self.assertRegex(ident2["git_common_dir_hash"], r"^[0-9a-f]{64}$")
            self.assertNotIn(str(comp2), ident2_raw)

            # detach_companion removes companion_dir while preserving other keys
            storage.detach_companion(repo, aw_home=str(self.aw_home))
            local_after_detach = json.loads(local_file.read_text(encoding="utf-8"))
            self.assertNotIn("companion_dir", local_after_detach)
            self.assertEqual(local_after_detach["human_slug"], "keep-me")
            ctx_detach = project_context.resolve_project_context(
                target_repo=str(repo), aw_home=str(self.aw_home)
            )
            self.assertNotEqual(
                Path(ctx_detach.logical_roots["records"]).resolve(),
                (comp2 / "records").resolve(),
            )

            # detach_companion when local.json is absent does NOT create local.json
            local_file.unlink()
            storage.detach_companion(repo, aw_home=str(self.aw_home))
            self.assertFalse(local_file.exists())

            # reattach_companion restores companion_dir in local.json
            storage.reattach_companion(repo, comp1, aw_home=str(self.aw_home))
            local_after_reatt = json.loads(local_file.read_text(encoding="utf-8"))
            self.assertEqual(local_after_reatt["companion_dir"], comp1.as_posix())
            ctx_reatt = project_context.resolve_project_context(
                target_repo=str(repo), aw_home=str(self.aw_home)
            )
            self.assertEqual(
                Path(ctx_reatt.logical_roots["records"]).resolve(),
                (comp1 / "records").resolve(),
            )

            # clean-delta target repo stays clean (no <target>/.aw created)
            clean_repo = self.root / "clean_comp_target"
            init_repo(clean_repo)
            pid = project_context._derive_project_id(clean_repo)
            home_cfg = self.aw_home / "projects" / pid / "config"
            home_cfg.mkdir(parents=True)
            (home_cfg / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "preset": Preset.COMPLETELY_CLEAN_TARGET.value,
                        "delivery_mode": DeliveryMode.CLEAN_DELTA.value,
                        "records_backend": RecordsBackend.COMPANION.value,
                    }
                ),
                encoding="utf-8",
            )
            comp_clean = self.root / "comp_clean"
            init_repo(comp_clean)
            storage.attach_companion(clean_repo, comp_clean, aw_home=str(self.aw_home))
            self.assertFalse((clean_repo / ".aw").exists())
            home_local = json.loads(
                (home_cfg / "local.json").read_text(encoding="utf-8")
            )
            self.assertEqual(home_local["companion_dir"], comp_clean.as_posix())

    @pytest.mark.core
    def test_materialize_companion_storage_gitignore_fresh_and_preexisting(
        self,
    ) -> None:
        target = self._init_target_with_companion_policy("gi_target")

        def _assert_ignored_by_git(comp_repo: Path) -> None:
            for rel in (
                ".aw/config/local.json",
                ".aw/state/runtime/lock.pid",
                "records/runs/run-1/state.json",
                "records/prompts/untracked/scratch.md",
            ):
                p = comp_repo / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("x\n", encoding="utf-8")
            st = subprocess.run(
                [
                    "git",
                    "-C",
                    str(comp_repo),
                    "status",
                    "--porcelain",
                    "--untracked-files=all",
                ],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
            for rel in (
                ".aw/config/local.json",
                ".aw/state/runtime/lock.pid",
                "records/runs/run-1/state.json",
                "records/prompts/untracked/scratch.md",
            ):
                self.assertNotIn(rel, st)
            gi_text = (comp_repo / ".gitignore").read_text(encoding="utf-8")
            self.assertNotIn("history.jsonl", gi_text)
            self.assertNotIn("INDEX.json", gi_text)
            self.assertNotIn("INDEX.md", gi_text)

        # Fresh companion
        fresh_comp = self.root / "fresh_comp"
        init_repo(fresh_comp)
        storage.materialize_companion_storage(target, fresh_comp)
        _assert_ignored_by_git(fresh_comp)

        # Pre-existing companion that already has .aw/config/local.json & .aw/state/runtime/
        pre_comp = self.root / "pre_comp"
        init_repo(pre_comp)
        (pre_comp / ".gitignore").write_text(
            ".aw/config/local.json\n.aw/state/runtime/\n", encoding="utf-8"
        )
        storage.materialize_companion_storage(target, pre_comp)
        storage.materialize_companion_storage(target, pre_comp)  # idempotent
        lines = [
            ln.strip()
            for ln in (pre_comp / ".gitignore").read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        self.assertEqual(len(lines), len(set(lines)))
        self.assertIn("records/runs/", lines)
        self.assertIn("records/*/untracked/", lines)
        _assert_ignored_by_git(pre_comp)

    @pytest.mark.core
    def test_record_placement_skips_legacy_agents_when_external_placement_stored(
        self,
    ) -> None:
        comp = self.root / "rp_custom_comp"
        comp.mkdir()
        repo = self._init_target_with_companion_policy("rp_target", companion_dir=comp)
        # Pre-existing legacy .agents/specs directory in target repo; companion records/specs does NOT exist yet
        (repo / ".agents" / "specs").mkdir(parents=True)

        with patch.dict(os.environ, self.env, clear=False):
            resolved = record_placement.resolve_type_dir("specs", repo_root=repo)
        self.assertEqual(resolved.resolve(), (comp / "records" / "specs").resolve())

    def test_git_mv_custom_companion_stages_rename_refuses_escape_and_verbatim_research(
        self,
    ) -> None:
        comp = self.root / "custom_non_sibling_comp"
        init_repo(comp)
        repo = self._init_target_with_companion_policy("mv_target", companion_dir=comp)
        src = comp / "records" / "specs" / "draft" / "s1.spec.md"
        dst = comp / "records" / "specs" / "to-review" / "s1.spec.md"
        src.parent.mkdir(parents=True)
        src.write_text("# spec 1\n", encoding="utf-8")
        support.git(comp, "add", "records/specs/draft/s1.spec.md")
        support.git(comp, "commit", "-m", "add spec")

        with patch.dict(os.environ, self.env, clear=False):
            with self.assertRaises(artifact_core.MoveOutsideRepositoryError):
                artifact_core.git_mv(repo, str(src), str(self.root / "escaped.spec.md"))
            self.assertTrue(src.exists())

            artifact_core.git_mv(repo, str(src), str(dst))
            st = support.git(comp, "status", "--short").stdout
            self.assertIn(
                "R  records/specs/draft/s1.spec.md -> records/specs/to-review/s1.spec.md",
                st,
            )

            # External companion research files stay verbatim
            raw = "Intentional trailing spaces   \n"
            for rpath in (
                comp / "records" / "research" / "ext.md",
                comp / "records" / "docs" / "research" / "ext.md",
            ):
                artifact_core.atomic_write(rpath, raw)
                self.assertEqual(rpath.read_text(encoding="utf-8"), raw)

    @pytest.mark.core
    def test_project_layout_honors_custom_companion_dir_and_preset(self) -> None:
        repo = self.root / "layout_comp_target"
        init_repo(repo)
        custom_comp = self.root / "layout_custom_comp"
        src_tree = self.root / "layout_src"
        src_tree.mkdir()
        (src_tree / "VERSION").write_text("2.0.0\n", encoding="utf-8")

        policy = ProjectPolicy(
            preset=Preset.PUBLIC_TARGET_PRIVATE_COMPANION.value,
            delivery_mode=DeliveryMode.TRACKED.value,
            records_backend=RecordsBackend.COMPANION.value,
            companion_dir=str(custom_comp),
            aw_home=str(self.aw_home),
        )
        with patch.dict(os.environ, self.env, clear=False):
            roots = project_layout.materialize_project_layout(str(repo), policy)
            self.assertEqual(
                Path(roots["records"]).resolve(),
                (custom_comp / "records").resolve(),
            )
            self.assertFalse((repo / ".aw" / "records").exists())
            self.assertFalse((self.root / "layout_comp_target.aw").exists())

            inst = project_layout.install_system_tree(str(repo), src_tree, policy)
            self.assertEqual(inst["status"], "installed")
            self.assertTrue((repo / ".aw" / "system" / "VERSION").is_file())


class TestCompanionPolicyInitMigrationAndDiff(unittest.TestCase):
    """Behavioral tests for 79yok-goh99 E-01..E-03 on companion installs, policy tracking, noninteractive init, migration, and --diff."""

    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name).resolve()
        self.env = _make_env(self.root)
        self.aw_home = Path(self.env["AW_HOME"])
        self.source_root = self._make_minimal_source()
        project_context._RESOLVE_CTX_CACHE.clear()

    def _make_minimal_source(self) -> Path:
        src = self.root / "min_source"
        system = src / ".aw" / "system"
        bundle = system / "workflows"
        (bundle / "plan-review").mkdir(parents=True)
        (bundle / "plan-review" / "plan-review.md").write_text(
            "# plan-review body\n", encoding="utf-8"
        )
        (bundle / "index.md").write_text(
            "# Workflows\n\n"
            "<!-- WORKFLOWS-VERSION: 1.0.0 -->\n"
            "Version: `1.0.0` (source of truth: `.aw/system/VERSION`). Scheme: semver.\n\n"
            f"{engine.MANIFEST_BEGIN}\n"
            "| command | body | lens | description |\n"
            "|---|---|---|---|\n"
            "| plan-review | .aw/system/workflows/plan-review/plan-review.md | - | Test workflow. |\n"
            f"{engine.MANIFEST_END}\n",
            encoding="utf-8",
        )
        (system / "VERSION").write_text("1.0.0\n", encoding="utf-8")
        real_templates = engine.resolve_source_root(None) / "templates"
        if real_templates.is_dir():
            (bundle / "templates").symlink_to(real_templates)
        else:
            (bundle / "templates").mkdir()
        return src

    def tearDown(self) -> None:
        project_context._RESOLVE_CTX_CACHE.clear()
        self._td.cleanup()

    def _run_engine_diff(self, repo: Path) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with patch.dict(os.environ, self.env, clear=False):
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(
                err_buf
            ):
                rc = engine.main(
                    [
                        "--repo",
                        str(repo),
                        "--source",
                        str(self.source_root),
                        "--diff",
                        "--no-color",
                    ]
                )
        return rc, out_buf.getvalue(), err_buf.getvalue()

    def test_fresh_companion_install_tracks_project_json_and_stages_cleanly(
        self,
    ) -> None:
        repo = self.root / "comp_target"
        init_repo(repo)
        comp = self.root / "custom_comp"

        rc, out, err = _run_aw_inproc(
            [
                "install",
                str(repo),
                "--source",
                str(self.source_root),
                "--preset",
                "public-target-private-companion",
                "--companion-dir",
                str(comp),
                "-y",
                "--no-interactive",
            ],
            env=self.env,
        )
        self.assertEqual(rc, 0, f"install failed:\n{out}\n{err}")

        proj_file = repo / ".aw" / "config" / "project.json"
        self.assertTrue(proj_file.is_file())
        proj_data = json.loads(proj_file.read_text(encoding="utf-8"))
        self.assertEqual(proj_data["placements"]["config_project"], "target-tracked")
        self.assertEqual(proj_data["git_policies"]["config_project"], "target-git")
        self.assertEqual(proj_data["git_policies"]["system"], "target-git")

        with patch.dict(os.environ, self.env, clear=False):
            ctx = project_context.resolve_project_context(target_repo=str(repo))
        self.assertEqual(ctx.git_policies["config_project"], "target-git")
        self.assertEqual(ctx.git_policies["system"], "target-git")

        # project.json is tracked and committed cleanly in target git (no ?? .aw/config/project.json)
        status = support.git(repo, "status", "--porcelain").stdout.strip()
        self.assertEqual(status, "", f"target repo left dirty:\n{status}")
        tracked = support.git(
            repo, "ls-files", "--", ".aw/config/project.json"
        ).stdout.strip()
        self.assertEqual(tracked, ".aw/config/project.json")

        # Up-to-date companion install reports zero spurious changes under --diff
        rc_d, out_d, err_d = self._run_engine_diff(repo)
        self.assertEqual(rc_d, 0, err_d)
        self.assertIn("No changes (everything is already current).", out_d)
        self.assertNotIn("Diff:", out_d)

    def test_noninteractive_first_install_defaults_sibling_and_relocate_refuses_without_dir(
        self,
    ) -> None:
        repo = self.root / "auto_sibling_target"
        init_repo(repo)
        expected_comp = Path(f"{repo.resolve()}.aw")
        self.assertFalse(expected_comp.exists())

        rc, out, err = _run_aw_inproc(
            [
                "install",
                str(repo),
                "--source",
                str(self.source_root),
                "--preset",
                "public-target-private-companion",
                "-y",
                "--no-interactive",
            ],
            env=self.env,
        )
        self.assertEqual(
            rc, 0, f"first install without --companion-dir failed:\n{out}\n{err}"
        )

        self.assertTrue((expected_comp / ".git").exists())
        self.assertTrue((expected_comp / ".aw" / "companion_identity.json").is_file())
        self.assertTrue((expected_comp / ".gitignore").is_file())
        self.assertTrue(
            (repo / ".aw" / "state" / "durable" / "companion_attachment.json").is_file()
        )
        local_data = json.loads(
            (repo / ".aw" / "config" / "local.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            Path(local_data["companion_dir"]).resolve(), expected_comp.resolve()
        )

        # --relocate into public-target-private-companion WITHOUT --companion-dir must still refuse
        repo2 = self.root / "relocate_refuse_target"
        init_repo(repo2)
        rc_priv, out_priv, err_priv = _run_aw_inproc(
            [
                "install",
                str(repo2),
                "--source",
                str(self.source_root),
                "--preset",
                "private-target",
                "-y",
                "--no-interactive",
            ],
            env=self.env,
        )
        self.assertEqual(rc_priv, 0, f"private install failed:\n{out_priv}\n{err_priv}")

        rc_rel, out_rel, err_rel = _run_aw_inproc(
            [
                "install",
                str(repo2),
                "--source",
                str(self.source_root),
                "--preset",
                "public-target-private-companion",
                "--relocate",
                "-y",
                "--no-interactive",
            ],
            env=self.env,
        )
        self.assertEqual(rc_rel, 1)
        self.assertIn("--companion-dir", out_rel + err_rel)

    @pytest.mark.core
    def test_migrate_local_lanes_external_companion_no_crash_and_no_stray_gitignore(
        self,
    ) -> None:
        repo = self.root / "lane_mig_target"
        init_repo(repo)
        comp = self.root / "lane_mig_comp"
        init_repo(comp)

        cfg = repo / ".aw" / "config"
        cfg.mkdir(parents=True, exist_ok=True)
        (cfg / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "preset": Preset.PUBLIC_TARGET_PRIVATE_COMPANION.value,
                    "delivery_mode": DeliveryMode.TRACKED.value,
                    "records_backend": RecordsBackend.COMPANION.value,
                }
            ),
            encoding="utf-8",
        )
        (cfg / "local.json").write_text(
            json.dumps({"schema_version": 2, "companion_dir": str(comp)}),
            encoding="utf-8",
        )

        local_prompt = comp / "records" / "prompts" / "local" / "p.prompt.md"
        local_comm = comp / "records" / "comms" / "local" / "inbox" / "m.md"
        local_prompt.parent.mkdir(parents=True, exist_ok=True)
        local_comm.parent.mkdir(parents=True, exist_ok=True)
        local_prompt.write_text("# prompt\n", encoding="utf-8")
        local_comm.write_text("# msg\n", encoding="utf-8")

        with patch.dict(os.environ, self.env, clear=False):
            renamed = engine.migrate_local_lanes_to_untracked(
                repo, engine._record_scaffold_dirs("aw")
            )

        self.assertTrue(
            any(p.endswith("prompts/untracked") for p in renamed),
            f"expected prompts/untracked in {renamed!r}",
        )
        self.assertTrue(
            any(p.endswith("comms/untracked") for p in renamed),
            f"expected comms/untracked in {renamed!r}",
        )
        self.assertTrue(
            (comp / "records" / "prompts" / "untracked" / "p.prompt.md").is_file()
        )
        self.assertTrue(
            (comp / "records" / "comms" / "untracked" / "inbox" / "m.md").is_file()
        )
        self.assertFalse((comp / "records" / "prompts" / ".gitignore").exists())
        self.assertFalse((comp / "records" / "comms" / ".gitignore").exists())


if __name__ == "__main__":
    unittest.main()
