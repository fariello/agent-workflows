"""End-to-end behavioral tests for linked-worktree companion context inheritance,
companion doctor diagnostics, and unified companion carrier/evidence resolution.

Covers IPD pbdtss (Set companion-bugs, Order 02; backlog rvxmzz items 3 and 6).
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from agent_workflows import (
    artifact_core,
    check_engine,
    cli,
    config,
    doctor,
    project_context,
    storage,
)
from agent_workflows.project_schema import DurabilityState, LogicalRoot, RecordsBackend
from tests import support
from tests.support import init_repo
from tests.record_builder import RecordBuilder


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
    env["AW_CONFIG_DIR"] = str(home / ".config" / "agent-workflows")
    env["GIT_AUTHOR_NAME"] = "Test Author"
    env["GIT_AUTHOR_EMAIL"] = "test@example.com"
    env["GIT_COMMITTER_NAME"] = "Test Committer"
    env["GIT_COMMITTER_EMAIL"] = "test@example.com"
    return env


@contextlib.contextmanager
def _patched_env(env: dict[str, str]):
    keys = (
        "HOME",
        "AW_HOME",
        "XDG_CONFIG_HOME",
        "AW_CONFIG_DIR",
        "AW_NO_REEXEC",
        "GIT_AUTHOR_NAME",
        "GIT_AUTHOR_EMAIL",
        "GIT_COMMITTER_NAME",
        "GIT_COMMITTER_EMAIL",
    )
    saved = {k: os.environ.get(k) for k in keys}
    for k in keys:
        os.environ[k] = env[k]
    project_context._RESOLVE_CTX_CACHE.clear()
    project_context._resolve_stored_physical_classes_cached.cache_clear()
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        project_context._RESOLVE_CTX_CACHE.clear()
        project_context._resolve_stored_physical_classes_cached.cache_clear()


def _run_aw_inproc(args: list[str], *, env: dict[str, str]) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with _patched_env(env):
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            try:
                rc = int(cli.main(args))
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 1
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _install_companion_repo(
    td_path: Path,
    *,
    companion_name: str = "companion_repo",
    commit_project_json: bool = False,
) -> tuple[Path, Path, dict[str, str]]:
    """Provision real target + companion Git repositories using public-target-private-companion."""
    target = td_path / "target_repo"
    companion = td_path / companion_name
    init_repo(target)
    (target / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    support.git(target, "add", "app.py")
    support.git(target, "commit", "-m", "initial target commit")

    env = _make_env(td_path)
    rc, out, err = _run_aw_inproc(
        [
            "install",
            str(target),
            "--preset",
            "public-target-private-companion",
            "--companion-dir",
            str(companion),
            "-y",
            "--no-interactive",
        ],
        env=env,
    )
    if rc != 0:
        raise AssertionError(
            f"Companion install failed (exit {rc}):\nSTDOUT:\n{out}\nSTDERR:\n{err}"
        )

    # Stamp durable_carrier cutover in project.json so carrier checks run at error severity
    proj_json = target / ".aw" / "config" / "project.json"
    if proj_json.is_file():
        data = json.loads(proj_json.read_text(encoding="utf-8"))
        cutovers = data.setdefault("cutovers", {})
        cutovers.setdefault("durable_carrier", "2026-01-01")
        proj_json.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    stage_paths = [".aw/.gitignore", "AGENTS.md"]
    if commit_project_json and proj_json.is_file():
        stage_paths.append(".aw/config/project.json")
    subprocess.run(
        ["git", "-C", str(target), "add", "-f", *stage_paths],
        env=env,
        capture_output=True,
        check=False,
    )
    subprocess.run(
        ["git", "-C", str(target), "commit", "-m", "commit aw target install files"],
        env=env,
        capture_output=True,
        check=False,
    )
    return target, companion, env


def _provision_lightweight_companion_repo(
    td_path: Path,
    *,
    commit_project_json: bool = False,
) -> tuple[Path, Path, dict[str, str]]:
    """Provision real target + companion Git repos with companion config (without copying all workflow docs)."""
    target = td_path / "target_repo"
    companion = td_path / "companion_repo"
    init_repo(target)
    init_repo(companion)
    (target / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    support.git(target, "add", "app.py")
    support.git(target, "commit", "-m", "initial target commit")

    env = _make_env(td_path)
    (target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (target / ".aw" / "system").mkdir(parents=True, exist_ok=True)
    (companion / "records" / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (companion / "records" / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    (companion / "records" / "specs").mkdir(parents=True, exist_ok=True)

    proj_data = {
        "schema_version": 2,
        "metadata_schema": 2,
        "preset": "public-target-private-companion",
        "delivery_mode": "tracked",
        "records_backend": "companion",
        "cutovers": {"durable_carrier": "2026-01-01"},
    }
    proj_json = target / ".aw" / "config" / "project.json"
    proj_json.write_text(json.dumps(proj_data, indent=2) + "\n", encoding="utf-8")
    local_json = target / ".aw" / "config" / "local.json"
    local_json.write_text(
        json.dumps({"companion_dir": companion.resolve().as_posix()}, indent=2) + "\n",
        encoding="utf-8",
    )
    storage.write_local_attachment_record(
        target, companion, "test-proj", ["config", "durable_state", "records"]
    )
    (target / ".aw" / ".gitignore").write_text(
        "/config/local.json\n/state/\n/records/\n", encoding="utf-8"
    )
    stage_paths = [".aw/.gitignore"]
    if commit_project_json:
        stage_paths.append(".aw/config/project.json")
    subprocess.run(
        ["git", "-C", str(target), "add", "-f", *stage_paths],
        env=env,
        capture_output=True,
        check=False,
    )
    subprocess.run(
        ["git", "-C", str(target), "commit", "-m", "commit companion target config"],
        env=env,
        capture_output=True,
        check=False,
    )
    return target, companion, env


def _add_linked_worktree(
    primary: Path, wt_path: Path, branch: str, env: dict[str, str]
) -> Path:
    res = subprocess.run(
        ["git", "-C", str(primary), "worktree", "add", "-b", branch, str(wt_path)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise AssertionError(
            f"git worktree add failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return wt_path


def _write_plan(
    repo_root: Path,
    bucket: str,
    *,
    id6: str,
    setid: str,
    order: int,
    slug: str,
    status: str,
    deferred_block: str = "None.",
) -> Path:
    raw_fields: dict[str, str] = {"Concern": slug, "Scope": "`app.py`"}
    builder_status = status
    if status == "pending":
        builder_status = "draft"
        raw_fields["Status"] = status
    p = RecordBuilder(repo_root).plan(
        title=slug,
        when="2026-11-21",
        slug=slug,
        disposition=bucket,
        plan_role="child",
        scope_paths="app.py",
        status=builder_status,
        short_description=f"Test plan {id6}",
        work_kind="bug",
        priority="high",
        set=setid,
        order=order,
        highest_e_allocated="01",
        author="Test",
        id6=id6,
        raw_fields=raw_fields,
        body=(
            "## Goal\n\nTest plan.\n\n"
            "## Detailed Implementation Checklist (TODO)\n\n"
            "- [ ] E-01 Do work\n"
            "  - Depends on: none\n"
            "  - Expected outcome: Done.\n"
            "  - Execution state: pending\n\n"
            "## Deferred / out of scope (with reason)\n\n"
            f"{deferred_block}\n\n"
            "## Open questions\n\nNone.\n\n"
            "## Validation and cross-check (verify before reporting done)\n\n"
            "- [ ] V-01 validates E-01\n"
            "  - Required evidence: Done.\n"
            "  - Observed evidence:\n"
            "  - Result: pending"
        ),
    )
    assert isinstance(p, Path)
    return p


class TestLinkedWorktreeCompanionContext(unittest.TestCase):
    """E-01/V-01: Linked worktree companion context inheritance, durability, and cache invalidation."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_committed_project_json_with_gitignored_local_and_attachment(self) -> None:
        """Linked worktree with committed project.json inherits primary local.json,
        companion_attachment.json, and companion Git durability state."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _install_companion_repo(
                td_path, commit_project_json=True
            )
            wt = _add_linked_worktree(target, td_path / "wt_committed", "feat/wt1", env)

            self.assertTrue((wt / ".aw" / "config" / "project.json").is_file())
            self.assertFalse((wt / ".aw" / "config" / "local.json").exists())
            self.assertFalse(
                (
                    wt / ".aw" / "state" / "durable" / "companion_attachment.json"
                ).exists()
            )

            expected_records = (companion / "records").resolve().as_posix()
            with _patched_env(env):
                ctx_primary = project_context.resolve_project_context(
                    target_repo=str(target)
                )
                ctx_wt = project_context.resolve_project_context(target_repo=str(wt))
                self.assertEqual(
                    ctx_primary.records_backend, RecordsBackend.COMPANION.value
                )
                self.assertEqual(
                    ctx_primary.logical_roots[LogicalRoot.RECORDS.value],
                    expected_records,
                )
                self.assertEqual(
                    ctx_primary.durability_state, DurabilityState.LOCAL_GIT.value
                )

                self.assertEqual(ctx_wt.records_backend, RecordsBackend.COMPANION.value)
                self.assertEqual(
                    ctx_wt.logical_roots[LogicalRoot.RECORDS.value], expected_records
                )
                self.assertEqual(
                    ctx_wt.durability_state, DurabilityState.LOCAL_GIT.value
                )
                self.assertEqual(
                    project_context.project_records_dir(wt).resolve().as_posix(),
                    expected_records,
                )
                ident = project_context.read_project_identity(wt)
                self.assertEqual(ident["preset"], "public-target-private-companion")
                self.assertEqual(ident["records_backend"], "companion")

    def test_absent_project_json_in_worktree_inherits_primary_config(self) -> None:
        """Linked worktree lacking .aw/config/ inherits primary project.json, local.json,
        identity, cutover date, and companion records root."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _install_companion_repo(
                td_path, commit_project_json=False
            )
            wt = _add_linked_worktree(target, td_path / "wt_absent", "feat/wt2", env)

            self.assertFalse((wt / ".aw" / "config" / "project.json").exists())
            self.assertFalse((wt / ".aw" / "config" / "local.json").exists())

            expected_records = (companion / "records").resolve().as_posix()
            with _patched_env(env):
                cfg_dir = project_context.project_config_dir(wt)
                self.assertEqual(
                    cfg_dir.resolve(), (target / ".aw" / "config").resolve()
                )
                ctx_wt = project_context.resolve_project_context(target_repo=str(wt))
                self.assertEqual(ctx_wt.records_backend, RecordsBackend.COMPANION.value)
                self.assertEqual(
                    ctx_wt.logical_roots[LogicalRoot.RECORDS.value], expected_records
                )
                self.assertEqual(
                    ctx_wt.durability_state, DurabilityState.LOCAL_GIT.value
                )
                self.assertEqual(
                    project_context.project_records_dir(wt).resolve().as_posix(),
                    expected_records,
                )
                ident = project_context.read_project_identity(wt)
                self.assertEqual(ident["preset"], "public-target-private-companion")
                self.assertEqual(ident["records_backend"], "companion")
                self.assertEqual(
                    config.resolve_cutover_date(wt, "durable_carrier"), "20260101"
                )

    def test_attachment_only_default_fallback_user_repos_and_security(self) -> None:
        """Tests attachment-only companion resolution, default <primary>.aw anchor,
        user_cfg repos primary fallback, and path-security rejection."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _install_companion_repo(
                td_path, commit_project_json=True
            )
            wt = _add_linked_worktree(target, td_path / "wt_att", "feat/wt3", env)

            local_json = target / ".aw" / "config" / "local.json"
            att_json = (
                target / ".aw" / "state" / "durable" / "companion_attachment.json"
            )

            # 1. Remove local.json so companion_attachment.json supplies companion_dir
            if local_json.exists():
                local_json.unlink()
            custom_comp = td_path / "attached_custom_comp"
            (custom_comp / "records").mkdir(parents=True, exist_ok=True)
            init_repo(custom_comp)
            storage.write_local_attachment_record(
                target, custom_comp, "proj-1", ["records"]
            )

            with _patched_env(env):
                ctx_wt = project_context.resolve_project_context(target_repo=str(wt))
                self.assertEqual(
                    ctx_wt.logical_roots[LogicalRoot.RECORDS.value],
                    (custom_comp / "records").resolve().as_posix(),
                )
                self.assertEqual(
                    ctx_wt.durability_state, DurabilityState.LOCAL_GIT.value
                )

                # 2. Traversal in companion_attachment.json raises PathSecurityError
                att_json.write_text(
                    json.dumps({"companion_dir": str(td_path / ".." / "escape")}),
                    encoding="utf-8",
                )
                with self.assertRaises(project_context.PathSecurityError):
                    project_context.resolve_project_context(target_repo=str(wt))

                # 3. Nesting companion inside target repo raises PathSecurityError
                att_json.write_text(
                    json.dumps({"companion_dir": str(target / "nested_comp")}),
                    encoding="utf-8",
                )
                with self.assertRaises(project_context.PathSecurityError):
                    project_context.resolve_project_context(target_repo=str(wt))

                # 4. Nesting target repo inside companion raises PathSecurityError
                att_json.write_text(
                    json.dumps({"companion_dir": str(td_path)}),
                    encoding="utf-8",
                )
                with self.assertRaises(project_context.PathSecurityError):
                    project_context.resolve_project_context(target_repo=str(wt))

                # 5. Remove attachment -> default fallback anchors to <primary>.aw (not <wt>.aw)
                att_json.unlink()
                ctx_default = project_context.resolve_project_context(
                    target_repo=str(wt)
                )
                expected_default = f"{target.resolve().as_posix()}.aw/records"
                self.assertEqual(
                    ctx_default.logical_roots[LogicalRoot.RECORDS.value],
                    expected_default,
                )
                self.assertNotIn("wt_att.aw", ctx_default.logical_roots["records"])

                # 6. user_cfg_data["repos"] matches primary_abs when repo_abs is absent
                user_cfg_path = Path(env["AW_CONFIG_DIR"]) / "config.json"
                user_cfg_path.parent.mkdir(parents=True, exist_ok=True)
                user_comp = td_path / "user_bound_comp"
                (user_comp / "records").mkdir(parents=True, exist_ok=True)
                user_cfg_path.write_text(
                    json.dumps(
                        {
                            "repos": {
                                target.resolve().as_posix(): {
                                    "companion_dir": user_comp.resolve().as_posix()
                                }
                            }
                        }
                    ),
                    encoding="utf-8",
                )
                ctx_user = project_context.resolve_project_context(target_repo=str(wt))
                self.assertEqual(
                    ctx_user.logical_roots[LogicalRoot.RECORDS.value],
                    (user_comp / "records").resolve().as_posix(),
                )

    def test_cache_invalidation_on_attachment_and_companion_git_changes(self) -> None:
        """Cached context and project_records_dir invalidate immediately when companion
        attachment or companion .git state changes."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _install_companion_repo(
                td_path, commit_project_json=True
            )
            wt = _add_linked_worktree(target, td_path / "wt_cache", "feat/wt4", env)

            with _patched_env(env):
                ctx1 = project_context.resolve_project_context(target_repo=str(wt))
                self.assertEqual(ctx1.durability_state, DurabilityState.LOCAL_GIT.value)
                self.assertEqual(
                    project_context.project_records_dir(wt).resolve(),
                    (companion / "records").resolve(),
                )

                # Removing <companion>/.git immediately invalidates durability_state
                shutil.rmtree(companion / ".git")
                ctx2 = project_context.resolve_project_context(target_repo=str(wt))
                self.assertEqual(
                    ctx2.durability_state, DurabilityState.UNVERSIONED.value
                )

                # Re-initializing <companion>/.git restores local-git immediately
                init_repo(companion)
                ctx3 = project_context.resolve_project_context(target_repo=str(wt))
                self.assertEqual(ctx3.durability_state, DurabilityState.LOCAL_GIT.value)

                # Switching companion_dir via attachment (removing local.json) invalidates both caches
                local_json = target / ".aw" / "config" / "local.json"
                if local_json.exists():
                    local_json.unlink()
                companion2 = td_path / "companion_repo_v2"
                (companion2 / "records").mkdir(parents=True, exist_ok=True)
                storage.write_local_attachment_record(
                    target, companion2, ctx1.project_id, ["records"]
                )
                ctx4 = project_context.resolve_project_context(target_repo=str(wt))
                self.assertEqual(
                    ctx4.logical_roots[LogicalRoot.RECORDS.value],
                    (companion2 / "records").resolve().as_posix(),
                )
                self.assertEqual(
                    project_context.project_records_dir(wt).resolve(),
                    (companion2 / "records").resolve(),
                )

    def test_non_worktree_and_submodule_isolation(self) -> None:
        """Standalone nested repos and registered submodules do NOT inherit companion
        config via linked-worktree fallback."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, _companion, env = _install_companion_repo(
                td_path, commit_project_json=True
            )

            # Standalone nested Git repo inside target
            nested = target / "vendor" / "standalone_repo"
            init_repo(nested)

            # Registered submodule gitfile shape: gitdir under parent .git/modules/<name>, no commondir
            submod = target / "libs" / "submod"
            submod.mkdir(parents=True, exist_ok=True)
            mod_admin = target / ".git" / "modules" / "submod"
            mod_admin.mkdir(parents=True, exist_ok=True)
            (submod / ".git").write_text(
                f"gitdir: {mod_admin.resolve().as_posix()}\n", encoding="utf-8"
            )

            with _patched_env(env):
                self.assertIsNone(project_context._linked_worktree_primary(nested))
                self.assertIsNone(project_context._linked_worktree_primary(submod))
                self.assertEqual(
                    project_context.project_config_dir(nested).resolve(),
                    (nested / ".aw" / "config").resolve(),
                )
                self.assertEqual(
                    project_context.project_config_dir(submod).resolve(),
                    (submod / ".aw" / "config").resolve(),
                )
                ctx_sub = project_context.resolve_project_context(
                    target_repo=str(submod)
                )
                self.assertNotEqual(
                    ctx_sub.records_backend, RecordsBackend.COMPANION.value
                )


class TestCompanionDoctorDiagnostics(unittest.TestCase):
    """E-02/V-02: Companion doc-reference remapping, path-leak prevention, and stray-records warning."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_fresh_companion_install_has_zero_dangling_doc_refs_and_no_abs_leak(
        self,
    ) -> None:
        """Fresh companion install yields zero doctor.dangling-doc-reference findings;
        a real dangling ref in a companion README normalizes location to .aw/records/...
        and rejects .. traversal outside records_root."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _install_companion_repo(
                td_path, commit_project_json=True
            )

            with _patched_env(env):
                doc_drifts = doctor.probe_installed_doc_references(target)
                self.assertEqual(
                    doc_drifts,
                    [],
                    f"Expected zero dangling doc references on fresh companion install, got: {doc_drifts}",
                )

                # Add a real dangling ref AND a .. traversal ref to a companion README
                comp_readme = companion / "records" / "plans" / "README.md"
                comp_readme.parent.mkdir(parents=True, exist_ok=True)
                orig = (
                    comp_readme.read_text(encoding="utf-8")
                    if comp_readme.is_file()
                    else "# Plans\n"
                )
                comp_readme.write_text(
                    orig
                    + "\nBroken ref: `.aw/records/plans/does-not-exist.md`\n"
                    + "Traversal ref: `.aw/records/../../app.py`\n",
                    encoding="utf-8",
                )
                drifts_after = doctor.probe_installed_doc_references(target)
                details = {d.detail: d for d in drifts_after}
                self.assertIn(".aw/records/plans/does-not-exist.md", details)
                self.assertIn(".aw/records/../../app.py", details)
                for d in drifts_after:
                    self.assertEqual(d.location, ".aw/records/plans/README.md")
                    self.assertNotIn(str(companion), d.location)
                    self.assertFalse(Path(d.location).is_absolute())

    def test_stray_target_records_warning_for_dir_file_and_symlinks(self) -> None:
        """Companion mode emits doctor.companion-stray-target-records (warning, command=None)
        for stray dir, file, live symlink, and broken symlink; non-companion never emits it."""
        self.assertEqual(
            check_engine.rule_spec("doctor.companion-stray-target-records").severity,
            "warning",
        )

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_lightweight_companion_repo(
                td_path, commit_project_json=True
            )
            stray = target / ".aw" / "records"
            if stray.is_symlink() or stray.is_file():
                stray.unlink()
            elif stray.is_dir():
                shutil.rmtree(stray)

            with _patched_env(env):
                # Clean companion repo has no stray warning
                clean_res = doctor.inspect_repo(target)
                clean_stray = [
                    d
                    for d in clean_res.diagnostics
                    if d.rule == "doctor.companion-stray-target-records"
                ]
                self.assertEqual(clean_stray, [])

                cases: list[tuple[str, object]] = [
                    ("dir", lambda: stray.mkdir(parents=True, exist_ok=True)),
                    ("file", lambda: stray.write_text("stray\n", encoding="utf-8")),
                    ("live_symlink", lambda: os.symlink(companion / "records", stray)),
                    (
                        "broken_symlink",
                        lambda: os.symlink(td_path / "missing_target", stray),
                    ),
                ]
                for label, creator in cases:
                    with self.subTest(stray_shape=label):
                        if stray.is_symlink() or stray.is_file():
                            stray.unlink()
                        elif stray.is_dir():
                            shutil.rmtree(stray)
                        creator()  # type: ignore[operator]

                        res = doctor.inspect_repo(target)
                        stray_diags = [
                            d
                            for d in res.diagnostics
                            if d.rule == "doctor.companion-stray-target-records"
                        ]
                        self.assertEqual(
                            len(stray_diags),
                            1,
                            f"Expected 1 stray warning for {label}, got: {res.diagnostics}",
                        )
                        diag = stray_diags[0]
                        self.assertEqual(diag.severity, "warning")
                        self.assertEqual(diag.location, ".aw/records")
                        self.assertIn(".aw/records", diag.detail)
                        self.assertIn("aw path records", diag.detail)
                        self.assertIsNotNone(diag.fix)
                        self.assertIn(".aw/records", diag.fix or "")
                        self.assertIn("aw path records", diag.fix or "")

                        rem = doctor.build_remediation(
                            artifact_core.Drift(
                                ".aw/records",
                                "doctor.companion-stray-target-records",
                                diag.detail,
                                severity="warning",
                            ),
                            target,
                        )
                        self.assertIsNone(rem.command)
                        self.assertIn(".aw/records", rem.summary_fix)
                        self.assertIn("aw path records", rem.summary_fix)
                        self.assertIn("aw path records", rem.detailed_fix)

            # Non-companion private-target repo NEVER emits doctor.companion-stray-target-records
            priv_target = td_path / "private_repo"
            init_repo(priv_target)
            (priv_target / "app.py").write_text("X = 1\n", encoding="utf-8")
            (priv_target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
            (priv_target / ".aw" / "records").mkdir(parents=True, exist_ok=True)
            (priv_target / ".aw" / "config" / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "preset": "private-target",
                        "delivery_mode": "tracked",
                        "records_backend": "repository",
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            support.git(priv_target, "add", "app.py", ".aw/config/project.json")
            support.git(priv_target, "commit", "-m", "init private")
            self.assertTrue((priv_target / ".aw" / "records").is_dir())
            with _patched_env(env):
                priv_res = doctor.inspect_repo(priv_target)
                priv_stray = [
                    d
                    for d in priv_res.diagnostics
                    if d.rule == "doctor.companion-stray-target-records"
                ]
                self.assertEqual(priv_stray, [])


class TestCompanionCarriersAndEvidence(unittest.TestCase):
    """E-03/V-03: Companion carrier resolution, evidence containment, and stray-dir non-blindness."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_carriers_evidence_finished_remedy_and_stray_dir_from_primary_and_worktree(
        self,
    ) -> None:
        """Exercises evaluate_durable_carrier, check_durable_carrier, resolve_evidence_artifact,
        and _iter_type_files identically from primary checkout and linked worktree."""
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            target, companion, env = _provision_lightweight_companion_repo(
                td_path, commit_project_json=False
            )
            wt = _add_linked_worktree(target, td_path / "wt_check", "feat/wt5", env)

            comp_records = companion / "records"
            comp_plans = comp_records / "plans"

            with _patched_env(env):
                # 1. Valid sibling pending carrier plan (id6: sib111)
                _write_plan(
                    target,
                    "pending",
                    id6="sib111",
                    setid="compcheck",
                    order=2,
                    slug="sibling-carrier",
                    status="pending",
                )
                # 2. Executed companion plan (id6: exe222)
                exec_plan = _write_plan(
                    target,
                    "executed",
                    id6="exe222",
                    setid="compcheck",
                    order=1,
                    slug="executed-work",
                    status="executed",
                )
                exec_logical = f".aw/records/plans/executed/{exec_plan.name}"
                pending_logical = ".aw/records/plans/pending/20261121-compcheck-02-sib111-sibling-carrier.ipd.md"

                # 3. Companion specs: one implemented, one draft
                impl_spec = Path(
                    RecordBuilder(target).spec(
                        title="Done",
                        when="2026-11-21",
                        slug="done",
                        id6="spc333",
                        status="implemented",
                        disposition="implemented",
                    )
                )
                draft_spec = Path(
                    RecordBuilder(target).spec(
                        title="Draft",
                        when="2026-11-21",
                        slug="draft",
                        id6="spc444",
                        status="draft",
                        disposition="draft",
                    )
                )

                # 4. Outside file and symlink escape inside companion records
                outside_file = td_path / "outside.md"
                outside_file.write_text("# Outside\n", encoding="utf-8")
                symlink_escape = comp_plans / "executed" / "escape.ipd.md"
                os.symlink(outside_file, symlink_escape)

                # 5. Plans exercising each carrier / evidence case
                valid_carrier_plan = _write_plan(
                    target,
                    "pending",
                    id6="okp555",
                    setid="compcheck",
                    order=3,
                    slug="valid-carrier",
                    status="to-review",
                    deferred_block=(
                        "- Followup handled by sibling.\n"
                        "  - Carrier: sib111\n"
                        "- Already shipped work.\n"
                        f"  - Carrier-Evidence: {exec_logical}\n"
                        "- Already shipped spec.\n"
                        f"  - Carrier-Evidence: .aw/records/specs/implemented/{impl_spec.name}\n"
                    ),
                )
                bad_carrier_plan = _write_plan(
                    target,
                    "pending",
                    id6="bad666",
                    setid="compcheck",
                    order=4,
                    slug="nonexistent-carrier",
                    status="to-review",
                    deferred_block="- Missing carrier.\n  - Carrier: zzzzzz\n",
                )
                unshipped_ev_plan = _write_plan(
                    target,
                    "pending",
                    id6="unp777",
                    setid="compcheck",
                    order=5,
                    slug="unshipped-evidence",
                    status="to-review",
                    deferred_block=(
                        "- Pending plan evidence.\n"
                        f"  - Carrier-Evidence: {pending_logical}\n"
                        "- Draft spec evidence.\n"
                        f"  - Carrier-Evidence: .aw/records/specs/draft/{draft_spec.name}\n"
                    ),
                )
                traversal_ev_plan = _write_plan(
                    target,
                    "pending",
                    id6="trv888",
                    setid="compcheck",
                    order=6,
                    slug="traversal-evidence",
                    status="to-review",
                    deferred_block=(
                        "- Traversal evidence.\n"
                        "  - Carrier-Evidence: .aw/records/../../outside.md\n"
                        "- Symlink escape evidence.\n"
                        "  - Carrier-Evidence: .aw/records/plans/executed/escape.ipd.md\n"
                    ),
                )
                finished_carrier_plan = _write_plan(
                    target,
                    "pending",
                    id6="fin999",
                    setid="compcheck",
                    order=7,
                    slug="finished-carrier",
                    status="to-review",
                    deferred_block="- Handed off to executed plan.\n  - Carrier: exe222\n",
                )

            # Create a stray <target>/.aw/records/plans/pending/stray.ipd.md (gitignored by /records/)
            stray_plan = (
                target
                / ".aw"
                / "records"
                / "plans"
                / "pending"
                / "20261121-stray-01-str000-stray.ipd.md"
            )
            stray_plan.parent.mkdir(parents=True, exist_ok=True)
            stray_plan.write_text("# Stray\n", encoding="utf-8")

            with _patched_env(env):
                for label, root in (("primary", target), ("worktree", wt)):
                    with self.subTest(checkout=label):
                        # Stray <target>/.aw/records/ never blinds companion _iter_type_files,
                        # while built-in ignored dirs like <companion>/records/runs stay ignored.
                        self.assertFalse(
                            artifact_core.is_ignored_path(valid_carrier_plan, root)
                        )
                        self.assertTrue(
                            artifact_core.is_ignored_path(comp_records / "runs", root)
                        )
                        iter_plans = list(check_engine._iter_type_files(root, "plans"))
                        iter_resolved = {p.resolve() for p in iter_plans}
                        self.assertIn(valid_carrier_plan.resolve(), iter_resolved)
                        self.assertIn(bad_carrier_plan.resolve(), iter_resolved)
                        self.assertNotIn(stray_plan.resolve(), iter_resolved)

                        # Evidence resolver accepts shipped companion evidence and rejects traversal/symlink
                        self.assertTrue(
                            check_engine.resolve_evidence_artifact(root, exec_logical)
                        )
                        self.assertFalse(
                            check_engine._evidence_plan_unshipped(root, exec_logical)
                        )
                        self.assertTrue(
                            check_engine.resolve_evidence_artifact(
                                root, pending_logical
                            )
                        )
                        self.assertTrue(
                            check_engine._evidence_plan_unshipped(root, pending_logical)
                        )
                        self.assertFalse(
                            check_engine._evidence_spec_unshipped(
                                root, f".aw/records/specs/implemented/{impl_spec.name}"
                            )
                        )
                        self.assertTrue(
                            check_engine._evidence_spec_unshipped(
                                root, f".aw/records/specs/draft/{draft_spec.name}"
                            )
                        )
                        self.assertFalse(
                            check_engine.resolve_evidence_artifact(
                                root, ".aw/records/../../outside.md"
                            )
                        )
                        self.assertFalse(
                            check_engine.resolve_evidence_artifact(
                                root, ".aw/records/plans/executed/escape.ipd.md"
                            )
                        )

                        # Valid sibling carrier + shipped companion evidence -> 0 findings
                        drifts_valid = check_engine.evaluate_durable_carrier(
                            root,
                            plan_path=valid_carrier_plan,
                            plan_text=valid_carrier_plan.read_text(encoding="utf-8"),
                        )
                        self.assertEqual(drifts_valid, [])

                        # Nonexistent carrier -> fails at error severity via primary cutover
                        drifts_bad = check_engine.evaluate_durable_carrier(
                            root,
                            plan_path=bad_carrier_plan,
                            plan_text=bad_carrier_plan.read_text(encoding="utf-8"),
                        )
                        self.assertEqual(len(drifts_bad), 1)
                        self.assertEqual(
                            drifts_bad[0].rule, "check.ipd-uncarried-obligation"
                        )
                        self.assertEqual(drifts_bad[0].severity, "error")

                        # Unshipped pending plan / draft spec evidence -> fails at error severity
                        drifts_unshipped = check_engine.evaluate_durable_carrier(
                            root,
                            plan_path=unshipped_ev_plan,
                            plan_text=unshipped_ev_plan.read_text(encoding="utf-8"),
                        )
                        self.assertEqual(len(drifts_unshipped), 1)
                        self.assertEqual(
                            drifts_unshipped[0].rule, "check.ipd-uncarried-obligation"
                        )
                        self.assertEqual(drifts_unshipped[0].severity, "error")

                        # Traversal & symlink escape evidence -> fails at error severity
                        drifts_trav = check_engine.evaluate_durable_carrier(
                            root,
                            plan_path=traversal_ev_plan,
                            plan_text=traversal_ev_plan.read_text(encoding="utf-8"),
                        )
                        self.assertEqual(len(drifts_trav), 1)
                        self.assertEqual(
                            drifts_trav[0].rule, "check.ipd-uncarried-obligation"
                        )
                        self.assertEqual(drifts_trav[0].severity, "error")

                        # Finished companion carrier -> info finding with logical .aw/records/plans/executed/... remedy
                        drifts_fin = check_engine.evaluate_durable_carrier(
                            root,
                            plan_path=finished_carrier_plan,
                            plan_text=finished_carrier_plan.read_text(encoding="utf-8"),
                        )
                        self.assertEqual(len(drifts_fin), 1)
                        self.assertEqual(
                            drifts_fin[0].rule, "check.ipd-carrier-finished-unverified"
                        )
                        self.assertEqual(drifts_fin[0].severity, "info")
                        self.assertIn(exec_logical, drifts_fin[0].detail)
                        self.assertIn(exec_logical, drifts_fin[0].recovery)
                        self.assertNotIn(str(companion), drifts_fin[0].detail)

                        # Full check_durable_carrier sweep passes valid plan and catches bad/unshipped/traversal
                        sweep = check_engine.check_durable_carrier(root)
                        by_path = {}
                        for d in sweep:
                            by_path.setdefault(Path(d.location).resolve(), []).append(d)
                        self.assertNotIn(valid_carrier_plan.resolve(), by_path)
                        self.assertIn(bad_carrier_plan.resolve(), by_path)
                        self.assertIn(unshipped_ev_plan.resolve(), by_path)
                        self.assertIn(traversal_ev_plan.resolve(), by_path)
                        self.assertIn(finished_carrier_plan.resolve(), by_path)


def _provision_lightweight_home_repo(
    td_path: Path,
) -> tuple[Path, Path, dict[str, str]]:
    """Provision a lightweight target Git repo configured with unversioned AW_HOME records."""
    target = td_path / "target_repo"
    init_repo(target)
    (target / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    support.git(target, "add", "app.py")
    support.git(target, "commit", "-m", "initial target commit")

    env = _make_env(td_path)
    (target / ".aw" / "config").mkdir(parents=True, exist_ok=True)
    (target / ".aw" / "system").mkdir(parents=True, exist_ok=True)
    proj_data = {
        "schema_version": 2,
        "metadata_schema": 2,
        "preset": "private-target",
        "delivery_mode": "tracked",
        "records_backend": "home",
        "cutovers": {"durable_carrier": "2026-01-01"},
    }
    (target / ".aw" / "config" / "project.json").write_text(
        json.dumps(proj_data, indent=2) + "\n", encoding="utf-8"
    )
    (target / ".aw" / ".gitignore").write_text(
        "/config/local.json\n/state/\n/records/\n", encoding="utf-8"
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(target),
            "add",
            "-f",
            ".aw/.gitignore",
            ".aw/config/project.json",
        ],
        env=env,
        capture_output=True,
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(target), "commit", "-m", "configure home backend"],
        env=env,
        capture_output=True,
        check=True,
    )
    with _patched_env(env):
        records_root = project_context.project_records_dir(target).resolve()
    (records_root / "plans" / "pending").mkdir(parents=True, exist_ok=True)
    (records_root / "plans" / "executed").mkdir(parents=True, exist_ok=True)
    (records_root / "specs" / "draft").mkdir(parents=True, exist_ok=True)
    (records_root / "backlog" / "open").mkdir(parents=True, exist_ok=True)
    (records_root / "backlog" / "graduated").mkdir(parents=True, exist_ok=True)
    (records_root / "reviews").mkdir(parents=True, exist_ok=True)
    return target, records_root, env


def _provision_backend(
    td_path: Path, backend: str
) -> tuple[Path, Path, Path | None, dict[str, str]]:
    if backend == "companion":
        target, companion, env = _provision_lightweight_companion_repo(
            td_path, commit_project_json=True
        )
        records_root = (companion / "records").resolve()
        (records_root / "specs" / "draft").mkdir(parents=True, exist_ok=True)
        (records_root / "backlog" / "open").mkdir(parents=True, exist_ok=True)
        (records_root / "backlog" / "graduated").mkdir(parents=True, exist_ok=True)
        (records_root / "reviews").mkdir(parents=True, exist_ok=True)
        return target, records_root, companion, env
    target, records_root, env = _provision_lightweight_home_repo(td_path)
    return target, records_root, None, env


class TestExternalRecordsCliAttentionAndCheckEngine(unittest.TestCase):
    """Behavioral regression suite for IPD 7eivm2 across companion and AW_HOME backends."""

    def setUp(self) -> None:
        support.declare_execution_role(self)

    def test_rename_group_archive_and_mixed_self_commit_companion_and_home(
        self,
    ) -> None:
        """aw rename plans, aw group plans, aw rename specs, aw archive plans, and partitioned
        self-commits (including companion meta/<id6>.jsonl and unversioned home clean skip)."""
        import argparse

        from agent_workflows import (
            artifact_rename,
            plans_archive,
            plans_refs,
        )

        for backend in ("companion", "home"):
            with self.subTest(backend=backend):
                with tempfile.TemporaryDirectory() as td:
                    target, records_root, companion, env = _provision_backend(
                        Path(td), backend
                    )
                    with _patched_env(env):
                        # Create a pending plan, an executed plan, and a spec in external records
                        p_pend = _write_plan(
                            target,
                            "pending",
                            id6="p7eiv1",
                            setid="origset",
                            order=1,
                            slug="plan-one",
                            status="approved",
                        )
                        p_exec = _write_plan(
                            target,
                            "executed",
                            id6="p7eiv2",
                            setid="archset",
                            order=1,
                            slug="plan-done",
                            status="executed",
                        )
                        s_path = RecordBuilder(target).spec(
                            id6="s7eiv1",
                            set="specset",
                            order=1,
                            when="2026-11-24",
                            slug="spec-one",
                            status="draft",
                        )
                        assert isinstance(s_path, Path)

                        # Add a target-repo citation to exercise mixed-repo self-commit
                        dec = target / "DECISIONS.md"
                        dec.write_text(f"Ref: {p_pend.name}\n", encoding="utf-8")
                        support.git(target, "add", "DECISIONS.md")
                        support.git(target, "commit", "-m", "add citation")

                        if companion is not None:
                            support.git(companion, "add", ".")
                            support.git(
                                companion, "commit", "-m", "add external records"
                            )

                        # 1. aw rename plans (preview + apply)
                        rn_prev = plans_refs.run_mv(
                            argparse.Namespace(
                                dir=str(target),
                                id="p7eiv1",
                                slug="plan-renamed",
                                apply=False,
                                yes=True,
                            ),
                            emit_human=False,
                        )
                        self.assertEqual(rn_prev.rc, 0)
                        self.assertTrue(
                            rn_prev.targets[0].old_path.startswith(".aw/records/")
                        )
                        self.assertNotIn(str(records_root), rn_prev.targets[0].old_path)

                        rn_res = plans_refs.run_mv(
                            argparse.Namespace(
                                dir=str(target),
                                id="p7eiv1",
                                slug="plan-renamed",
                                apply=True,
                                yes=True,
                            ),
                            emit_human=False,
                        )
                        self.assertEqual(
                            rn_res.rc, 0, f"{backend} rename failed: {rn_res}"
                        )
                        self.assertIn(
                            ".aw/records/meta/p7eiv1.jsonl", rn_res.touched_paths
                        )
                        self.assertIn("DECISIONS.md", rn_res.touched_paths)
                        for tp in rn_res.touched_paths:
                            self.assertNotIn(str(records_root), tp)
                        self.assertIn("plan-renamed", dec.read_text(encoding="utf-8"))

                        # Mixed self-commit: commits DECISIONS.md in target and plan+log in companion;
                        # on unversioned home, commits only DECISIONS.md in target and skips home records cleanly.
                        comp_before = (
                            support.git(companion, "rev-parse", "HEAD").stdout.strip()
                            if companion is not None
                            else None
                        )
                        tgt_before = support.git(
                            target, "rev-parse", "HEAD"
                        ).stdout.strip()
                        cli._offer_records_commit(
                            argparse.Namespace(
                                commit=True, no_commit=False, agent=True
                            ),
                            target,
                            paths=list(rn_res.touched_paths),
                            message="chore(plans): rename p7eiv1",
                        )
                        tgt_after = support.git(
                            target, "rev-parse", "HEAD"
                        ).stdout.strip()
                        self.assertNotEqual(tgt_before, tgt_after)
                        tgt_committed = support.git(
                            target, "show", "--name-only", "--format=", "HEAD"
                        ).stdout
                        self.assertIn("DECISIONS.md", tgt_committed)
                        if companion is not None:
                            comp_after = support.git(
                                companion, "rev-parse", "HEAD"
                            ).stdout.strip()
                            self.assertNotEqual(comp_before, comp_after)
                            comp_committed = support.git(
                                companion, "show", "--name-only", "--format=", "HEAD"
                            ).stdout
                            self.assertIn("records/meta/p7eiv1.jsonl", comp_committed)

                        # 2. aw group plans
                        grp_res = plans_refs.run_set_assign(
                            argparse.Namespace(
                                dir=str(target),
                                ids=["p7eiv1"],
                                set="newgrp",
                                order=2,
                                rename=True,
                                apply=True,
                                yes=True,
                            ),
                            emit_human=False,
                        )
                        self.assertEqual(
                            grp_res.rc, 0, f"{backend} group failed: {grp_res}"
                        )
                        self.assertIn(
                            ".aw/records/meta/p7eiv1.jsonl", grp_res.touched_paths
                        )
                        for tp in grp_res.touched_paths:
                            self.assertNotIn(str(records_root), tp)

                        # 3. artifact_rename (aw rename specs + _meta_target_for_file + find_unrewritable_path_citations)
                        rroot_res, _, _, _, _ = artifact_rename._meta_target_for_file(
                            s_path, "specs"
                        )
                        self.assertTrue(rroot_res.is_dir())
                        unrewr = artifact_rename.find_unrewritable_path_citations(
                            target, s_path.name, s_path.parent
                        )
                        self.assertEqual(unrewr, [])
                        spec_rn = artifact_rename.run_rename_generic(
                            argparse.Namespace(
                                dir=str(target),
                                id="s7eiv1",
                                slug="spec-two",
                                apply=True,
                                yes=True,
                            ),
                            "specs",
                            emit_human=False,
                        )
                        self.assertEqual(
                            spec_rn.rc, 0, f"{backend} spec rename: {spec_rn}"
                        )
                        self.assertIn(
                            ".aw/records/meta/s7eiv1.jsonl", spec_rn.touched_paths
                        )

                        # 4. aw archive plans + _offer_archive_commit
                        mv = plans_archive.plan_shard_move(
                            records_root / "plans", p_exec
                        )
                        self.assertIsNotNone(mv)
                        assert mv is not None
                        arch_touched = plans_archive.apply_shard_moves(
                            target, records_root / "plans", [mv]
                        )
                        self.assertTrue(mv.new_path.is_file())
                        self.assertIn(".aw/records/meta/p7eiv2.jsonl", arch_touched)
                        for tp in arch_touched:
                            self.assertNotIn(str(records_root), tp)

                        tgt_before_arch = support.git(
                            target, "rev-parse", "HEAD"
                        ).stdout.strip()
                        plans_archive._offer_archive_commit(
                            argparse.Namespace(
                                commit=True, no_commit=False, agent=True
                            ),
                            target,
                            arch_touched,
                        )
                        self.assertEqual(
                            tgt_before_arch,
                            support.git(target, "rev-parse", "HEAD").stdout.strip(),
                        )
                        if companion is not None:
                            comp_arch_files = support.git(
                                companion, "show", "--name-only", "--format=", "HEAD"
                            ).stdout
                            self.assertIn("records/meta/p7eiv2.jsonl", comp_arch_files)

    def test_ipd_board_and_search_companion_and_home(self) -> None:
        """aw ipd board (human, json, agent) and aw search (--short, -s, --paths) work cleanly
        on companion and AW_HOME repos with zero absolute-path leaks."""
        for backend in ("companion", "home"):
            with self.subTest(backend=backend):
                with tempfile.TemporaryDirectory() as td:
                    target, records_root, companion, env = _provision_backend(
                        Path(td), backend
                    )
                    with _patched_env(env):
                        _write_plan(
                            target,
                            "pending",
                            id6="b7eiv1",
                            setid="brdset",
                            order=1,
                            slug="board-needle-alpha",
                            status="approved",
                        )
                        _write_plan(
                            target,
                            "executed",
                            id6="b7eiv2",
                            setid="brdset",
                            order=2,
                            slug="board-needle-beta",
                            status="executed",
                        )

                    # aw ipd board human mode
                    rc_h, out_h, err_h = _run_aw_inproc(
                        ["ipd", "board", "--dir", str(target), "--no-color"], env=env
                    )
                    self.assertEqual(rc_h, 0, f"{backend} board human failed: {err_h}")
                    self.assertIn(".aw/records/plans/pending/", out_h)
                    self.assertNotIn(str(records_root), out_h)

                    # aw ipd board JSON mode
                    rc_j, out_j, err_j = _run_aw_inproc(
                        ["ipd", "board", "--dir", str(target), "--json"], env=env
                    )
                    self.assertEqual(rc_j, 0, f"{backend} board json failed: {err_j}")
                    payload = json.loads(out_j)
                    plan_paths = [row["path"] for row in payload["data"]["plans"]]
                    self.assertTrue(
                        any(
                            p.startswith(".aw/records/plans/pending/")
                            for p in plan_paths
                        )
                    )
                    for p in plan_paths:
                        self.assertNotIn(str(records_root), p)

                    # aw ipd board --agent mode
                    rc_a, out_a, err_a = _run_aw_inproc(
                        ["ipd", "board", "--dir", str(target), "--agent"], env=env
                    )
                    self.assertEqual(rc_a, 0, f"{backend} board agent failed: {err_a}")
                    self.assertNotIn(str(records_root), out_a)

                    # aw search --short + -s approved + --paths
                    rc_s, out_s, err_s = _run_aw_inproc(
                        [
                            "search",
                            "board-needle",
                            "--dir",
                            str(target),
                            "--short",
                            "-s",
                            "approved",
                            "--no-color",
                        ],
                        env=env,
                    )
                    self.assertEqual(
                        rc_s, 0, f"{backend} search --short failed: {err_s}"
                    )
                    self.assertIn("20261121-brdset-01-b7eiv1", out_s)
                    self.assertNotIn("b7eiv2", out_s)
                    self.assertIn("[high]", out_s)

                    rc_p, out_p, err_p = _run_aw_inproc(
                        [
                            "search",
                            "board-needle",
                            "--dir",
                            str(target),
                            "--paths",
                            "-s",
                            "approved",
                            "--no-color",
                        ],
                        env=env,
                    )
                    self.assertEqual(
                        rc_p, 0, f"{backend} search --paths failed: {err_p}"
                    )
                    self.assertIn(".aw/records/plans/pending/", out_p)
                    self.assertNotIn(str(records_root), out_p)

    def test_partition_companion_and_home(self) -> None:
        """partition.collect, classify_sets, expand_candidates_with_dependencies,
        _is_orchestrator_plan, and _is_active_member work cleanly on companion and AW_HOME."""
        from agent_workflows import partition, runner_shared

        for backend in ("companion", "home"):
            with self.subTest(backend=backend):
                with tempfile.TemporaryDirectory() as td:
                    target, records_root, companion, env = _provision_backend(
                        Path(td), backend
                    )
                    with _patched_env(env):
                        orch_p = RecordBuilder(target).plan(
                            title="Orch plan",
                            when="2026-11-24",
                            slug="orch-set",
                            disposition="pending",
                            plan_role="orchestrator",
                            scope_paths=".aw/records/plans/pending/20261124-partset-00-o7eiv0-orch-set.ipd.md",
                            status="approved",
                            short_description="Orchestrator",
                            work_kind="bug",
                            priority="high",
                            set="partset",
                            order=0,
                            highest_e_allocated="01",
                            author="Test",
                            id6="o7eiv0",
                            body=(
                                "## Child IPDs, sequence, and dependencies\n\n"
                                "| Order | ID | Filename | Summary | Depends on |\n"
                                "|---:|---|---|---|---|\n"
                                "| 01 | `c7eiv1` | `20261124-partset-01-c7eiv1-child-one.ipd.md` | Child 1 | `none` |\n"
                                "| 02 | `c7eiv2` | `20261124-partset-02-c7eiv2-child-two.ipd.md` | Child 2 | `executed:c7eiv1` |\n"
                            ),
                        )
                        c1_p = RecordBuilder(target).plan(
                            title="Child 1",
                            when="2026-11-24",
                            slug="child-one",
                            disposition="pending",
                            plan_role="child",
                            scope_paths="app.py",
                            status="approved",
                            short_description="Child 1",
                            work_kind="bug",
                            priority="high",
                            set="partset",
                            order=1,
                            highest_e_allocated="01",
                            author="Test",
                            id6="c7eiv1",
                            body="## Goal\n\nChild 1.\n",
                        )
                        c2_p = RecordBuilder(target).plan(
                            title="Child 2",
                            when="2026-11-24",
                            slug="child-two",
                            disposition="pending",
                            plan_role="child",
                            scope_paths="app.py",
                            status="approved",
                            short_description="Child 2",
                            work_kind="bug",
                            priority="high",
                            set="partset",
                            order=2,
                            highest_e_allocated="01",
                            author="Test",
                            id6="c7eiv2",
                            item_dependencies="executed:c7eiv1",
                            body="## Goal\n\nChild 2.\n",
                        )
                        assert isinstance(orch_p, Path)
                        assert isinstance(c1_p, Path)
                        assert isinstance(c2_p, Path)

                        # Explicit selector resolves via collect()
                        selected = partition.collect(
                            target, "plans", selectors=["c7eiv2"]
                        )
                        self.assertEqual([it.id for it in selected], ["c7eiv2"])

                        # Dependency expansion pulls in prerequisite c7eiv1 (and set members)
                        expanded = partition.expand_candidates_with_dependencies(
                            target, selected, artifact_type="plans"
                        )
                        expanded_ids = {it.id for it in expanded}
                        self.assertIn("c7eiv1", expanded_ids)
                        self.assertIn("c7eiv2", expanded_ids)

                        # Orchestrator guard identifies external orchestrator plan
                        all_set = partition.collect(
                            target, "plans", selectors=["partset"]
                        )
                        orch_items = [it for it in all_set if it.id == "o7eiv0"]
                        child_items = [it for it in all_set if it.id == "c7eiv1"]
                        self.assertEqual(len(orch_items), 1)
                        self.assertTrue(
                            partition._is_orchestrator_plan(orch_items[0], target)
                        )
                        self.assertFalse(
                            partition._is_orchestrator_plan(child_items[0], target)
                        )

                        # classify_sets classifies external Set cleanly
                        cls_map = partition.classify_sets(
                            target,
                            all_set,
                            all_set,
                            include_active=True,
                        )
                        self.assertIn("partset", cls_map)
                        self.assertTrue(cls_map["partset"].is_completeable)
                        self.assertEqual(cls_map["partset"].orchestrator_id, "o7eiv0")

                        # _is_active_member matches logical .aw/records/... run_map key
                        mem = runner_shared.read_set_membership(target, "partset")
                        c1_member = next(m for m in mem.members if m.id6 == "c7eiv1")
                        logical_key = artifact_core.repo_relative_posix(c1_p, target)
                        self.assertTrue(
                            partition._is_active_member(
                                c1_member, target, {logical_key: "running"}
                            )
                        )

    def test_attention_ordering_direct_selectors_drift_and_warnings_companion_and_home(
        self,
    ) -> None:
        """attention -o mtime|ctime, directly_named_item_paths, filter_items_by_selectors,
        prune_drift_to_selection, and warning filters/rendering work leak-free on external repos."""
        from agent_workflows import attention

        for backend in ("companion", "home"):
            with self.subTest(backend=backend):
                with tempfile.TemporaryDirectory() as td:
                    target, records_root, companion, env = _provision_backend(
                        Path(td), backend
                    )
                    with _patched_env(env):
                        p_exec = _write_plan(
                            target,
                            "executed",
                            id6="a7eiv1",
                            setid="attset",
                            order=1,
                            slug="att-older",
                            status="executed",
                        )
                        p_pend = _write_plan(
                            target,
                            "pending",
                            id6="a7eiv2",
                            setid="attset",
                            order=2,
                            slug="att-newer",
                            status="approved",
                        )
                        # Create a graduated backlog item carried by executed p_exec
                        b_grad = RecordBuilder(target).backlog(
                            id6="b7eiv9",
                            set="attset",
                            order=1,
                            when="2026-11-24",
                            slug="grad-closable",
                            status="graduated",
                        )
                        assert isinstance(b_grad, Path)
                        # Link p_exec via from_backlog in metadata log
                        from agent_workflows import artifact_meta

                        artifact_meta.append(
                            "a7eiv1",
                            [{"op": "set", "fields": {"from_backlog": "b7eiv9"}}],
                            project_context=artifact_meta.legacy_context(target),
                            actor={"tool": "test"},
                        )

                        # Set distinct mtimes so stat fallback orders deterministically
                        os.utime(p_exec, (1700000000, 1700000000))
                        os.utime(p_pend, (1750000000, 1750000000))

                        items, drift = attention.scan(target)
                        self.assertEqual(drift, [])

                        # 1. -o mtime / -o ctime sort external items (newer first)
                        plan_only = [it for it in items if it.tree == "plans"]
                        ordered_mtime = attention.sort_items(
                            plan_only, "mtime", repo_root=target
                        )
                        self.assertEqual(ordered_mtime[0].id, "a7eiv2")
                        ordered_ctime = attention.sort_items(
                            plan_only, "ctime", repo_root=target
                        )
                        self.assertEqual(len(ordered_ctime), 2)

                        # 2. directly_named_item_paths matches both logical and physical external path
                        logical_exec = f".aw/records/plans/executed/{p_exec.name}"
                        dn_logical = attention.directly_named_item_paths(
                            items, [logical_exec], target
                        )
                        self.assertIn(logical_exec, dn_logical)
                        dn_abs = attention.directly_named_item_paths(
                            items, [str(p_exec)], target
                        )
                        self.assertIn(logical_exec, dn_abs)

                        # 3. filter_items_by_selectors matches physical external path token
                        filt = attention.filter_items_by_selectors(
                            items, [str(p_exec)], target
                        )
                        self.assertEqual([it.id for it in filt], ["a7eiv1"])

                        # 4. prune_drift_to_selection retains external drift matching selected item
                        ext_drift = [
                            artifact_core.Drift(
                                str(p_pend), "test.rule", "external drift"
                            )
                        ]
                        pruned = attention.prune_drift_to_selection(
                            ext_drift,
                            [it for it in items if it.id == "a7eiv2"],
                            target,
                            selected_trees={"plans"},
                        )
                        self.assertEqual(len(pruned), 1)

                    # 5. _run_with_scan_once renders graduated-closable warning filtered by selector
                    # and without leaking absolute companion/home paths in uncolored/--long mode
                    rc_att, out_att, err_att = _run_aw_inproc(
                        [
                            "attention",
                            "b7eiv9",
                            "--dir",
                            str(target),
                            "--no-color",
                            "--long",
                        ],
                        env=env,
                    )
                    self.assertEqual(
                        rc_att, 0, f"{backend} attention failed: {err_att}"
                    )
                    self.assertIn("graduated-closable", out_att)
                    self.assertIn(".aw/records/backlog/graduated/", out_att)
                    self.assertIn(
                        f"--evidence .aw/records/plans/executed/{p_exec.name}", out_att
                    )
                    self.assertNotIn(str(records_root), out_att)

    def test_plan_readiness_staleness_recheck_and_check_ipd_review_stale(self) -> None:
        """review_staleness_index (companion log-only edit + target/companion keys + home clean skip),
        check_ipd_review_stale, and _resolve_recheck_review_binding (external + out-of-root refusal)."""
        from agent_workflows import artifact_meta, plan_readiness

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            # A. Companion repo: review_staleness_index + check_ipd_review_stale + _resolve_recheck_review_binding
            target, records_root, companion, env = _provision_backend(
                td_path / "comp_case", "companion"
            )
            assert companion is not None
            with _patched_env(env):
                plan_readiness.clear_review_staleness_cache()
                p_rev = _write_plan(
                    target,
                    "pending",
                    id6="r7eiv1",
                    setid="stlset",
                    order=1,
                    slug="stale-check",
                    status="reviewed",
                )
                support.git(companion, "add", ".")
                support.git(companion, "commit", "-m", "plan-review: review r7eiv1")

                # Clean right after plan-review commit
                stale_clean = plan_readiness.review_staleness_index(target, [p_rev])
                self.assertEqual(stale_clean, {})

                # Log-only Scope-Paths edit in companion meta/<id6>.jsonl invalidates cache & flags stale
                artifact_meta.append(
                    "r7eiv1",
                    [{"op": "set", "fields": {"scope_paths": ["app.py", "other.py"]}}],
                    project_context=artifact_meta.legacy_context(target),
                    actor={"tool": "test"},
                )

                stale_by_target = plan_readiness.review_staleness_index(target, [p_rev])
                expected_logical = f".aw/records/plans/pending/{p_rev.name}"
                self.assertIn(expected_logical, stale_by_target)
                self.assertIn(
                    "substantive-edit", stale_by_target[expected_logical].reasons
                )

                # Calling with companion root preserves `records/plans/...` key
                stale_by_comp = plan_readiness.review_staleness_index(
                    companion, [p_rev]
                )
                expected_comp_rel = f"records/plans/pending/{p_rev.name}"
                self.assertIn(expected_comp_rel, stale_by_comp)

                # check_ipd_review_stale surfaces the stale companion plan with its real id6
                stale_drifts = check_engine.check_ipd_review_stale(target)
                self.assertEqual(len(stale_drifts), 1)
                self.assertEqual(stale_drifts[0].rule, "check.ipd-review-may-be-stale")
                self.assertIn("r7eiv1", stale_drifts[0].recovery)

                # _resolve_recheck_review_binding accepts conforming external review inside companion reviews/
                from agent_workflows import review_findings as _rf

                rev_file = (
                    records_root
                    / "reviews"
                    / "20261124-stlset-01-rv7eiv-r7eiv1-plan-review.review.md"
                )
                _rf.write_review(
                    rev_file,
                    subject_id="r7eiv1",
                    subject_type="ipd",
                    reviewed_at="2026-11-24",
                    reviewer="tester",
                    verdict="APPROVE",
                    rounds=[_rf.Round(1, (), ())],
                )
                round_num, review_ref = plan_readiness._resolve_recheck_review_binding(
                    target, "r7eiv1"
                )
                self.assertEqual(round_num, 1)
                self.assertEqual(review_ref, f".aw/records/reviews/{rev_file.name}")

                # Out-of-root review file is refused even if subject_review_records returns it
                outside_rev = td_path / "outside.review.md"
                outside_rev.write_text(
                    rev_file.read_text(encoding="utf-8"), encoding="utf-8"
                )
                from unittest.mock import patch

                with patch(
                    "agent_workflows.review_findings.subject_review_records",
                    return_value=[outside_rev],
                ):
                    _, refused_ref = plan_readiness._resolve_recheck_review_binding(
                        target, "r7eiv1"
                    )
                    self.assertIsNone(refused_ref)

            # B. Unversioned AW_HOME repo: review_staleness_index skips cleanly without crashing
            target_h, records_h, _, env_h = _provision_backend(
                td_path / "home_case", "home"
            )
            with _patched_env(env_h):
                p_home = _write_plan(
                    target_h,
                    "pending",
                    id6="h7eiv1",
                    setid="hmset",
                    order=1,
                    slug="ext-plan",
                    status="reviewed",
                )
                self.assertEqual(
                    plan_readiness.review_staleness_index(target_h, [p_home]), {}
                )

    def test_check_engine_scope_paths_gate_ref_graduated_closable_artifact_refs_and_backfill(
        self,
    ) -> None:
        """stale_record_scope_paths, resolve_gate_ref, graduated_closable_warnings, artifact_refs
        in-flight/rewrite/log-return, and ipd_authoring._run_bulk_id_backfill with stale local dir."""
        import argparse

        from agent_workflows import (
            artifact_meta,
            artifact_refs,
            ipd_authoring,
            ipd_lifecycle,
        )

        for backend in ("companion", "home"):
            with self.subTest(backend=backend):
                with tempfile.TemporaryDirectory() as td:
                    td_path = Path(td)
                    target, records_root, companion, env = _provision_backend(
                        td_path, backend
                    )
                    with _patched_env(env):
                        # Outside sentinel file for traversal tests
                        outside_file = td_path / "outside_secret.txt"
                        outside_file.write_text("do not escape\n", encoding="utf-8")

                        p_valid = _write_plan(
                            target,
                            "pending",
                            id6="k7eiv1",
                            setid="chkset",
                            order=1,
                            slug="valid-target",
                            status="approved",
                        )
                        p_exec = _write_plan(
                            target,
                            "executed",
                            id6="k7eiv2",
                            setid="chkset",
                            order=2,
                            slug="moved-target",
                            status="executed",
                        )
                        b_grad = RecordBuilder(target).backlog(
                            id6="k7eiv3",
                            set="chkset",
                            order=1,
                            when="2026-11-24",
                            slug="closable-item",
                            status="graduated",
                        )
                        assert isinstance(b_grad, Path)
                        artifact_meta.append(
                            "k7eiv2",
                            [{"op": "set", "fields": {"from_backlog": "k7eiv3"}}],
                            project_context=artifact_meta.legacy_context(target),
                            actor={"tool": "test"},
                        )

                        # 1. stale_record_scope_paths: valid, moved-terminal, declared pair, traversal
                        valid_logical = f".aw/records/plans/pending/{p_valid.name}"
                        moved_old = f".aw/records/plans/pending/{p_exec.name}"
                        moved_new = f".aw/records/plans/executed/{p_exec.name}"
                        trav_rel = ".aw/records/../../outside_secret.txt"

                        def _plan_text_with_scope(sp: str) -> str:
                            return (
                                "# IPD: Scope check\n\n"
                                f"- Id: z7eiv9\n"
                                f"- Status: draft\n"
                                f"- Scope-Paths: {sp}\n"
                            )

                        # Valid external logical path -> 0 stale
                        self.assertEqual(
                            check_engine.stale_record_scope_paths(
                                target, _plan_text_with_scope(valid_logical)
                            ),
                            [],
                        )
                        # Moved external record -> moved-terminal with logical resolved path
                        moved_hits = check_engine.stale_record_scope_paths(
                            target, _plan_text_with_scope(moved_old)
                        )
                        self.assertEqual(len(moved_hits), 1)
                        self.assertEqual(
                            moved_hits[0].classification,
                            check_engine.SCOPE_STALE_MOVED_TERMINAL,
                        )
                        self.assertEqual(moved_hits[0].resolved, (moved_new,))
                        # Declared move pair -> 0 stale
                        self.assertEqual(
                            check_engine.stale_record_scope_paths(
                                target,
                                _plan_text_with_scope(f"{moved_old}, {moved_new}"),
                            ),
                            [],
                        )
                        # Symlink escape outside records_root -> vanished (never escapes records_root)
                        escape_link = (
                            records_root / "plans" / "pending" / "escape-link.ipd.md"
                        )
                        escape_link.symlink_to(outside_file)
                        escape_logical = ".aw/records/plans/pending/escape-link.ipd.md"
                        trav_hits = check_engine.stale_record_scope_paths(
                            target, _plan_text_with_scope(escape_logical)
                        )
                        self.assertEqual(len(trav_hits), 1)
                        self.assertEqual(
                            trav_hits[0].classification,
                            check_engine.SCOPE_STALE_VANISHED,
                        )
                        escape_link.unlink()

                        # 2. resolve_gate_ref: valid logical .aw/records/... vs traversal escape
                        gate_ok = check_engine.resolve_gate_ref(
                            target, "artifact", valid_logical
                        )
                        self.assertEqual(gate_ok.verdict, "resolved")
                        self.assertEqual(gate_ok.route, "path")
                        self.assertEqual(gate_ok.path, valid_logical)

                        gate_esc = check_engine.resolve_gate_ref(
                            target, "artifact", trav_rel
                        )
                        self.assertEqual(gate_esc.verdict, "unresolved")

                        # 3. graduated_closable_warnings emits logical --evidence and preserves str(item_path)
                        gwarns = check_engine.graduated_closable_warnings(
                            target, item_ids={"k7eiv3"}
                        )
                        self.assertEqual(len(gwarns), 1)
                        self.assertEqual(
                            Path(gwarns[0].location).resolve(), b_grad.resolve()
                        )
                        self.assertIn(f"--evidence {moved_new}", gwarns[0].detail)
                        self.assertNotIn(str(records_root), gwarns[0].detail)

                        # 4. artifact_refs: _is_pending_plan_file, filter_in_flight_plan_edits,
                        # rewrite_scope_path_citations, post_relocation_citation_rewrite
                        self.assertTrue(
                            artifact_refs._is_pending_plan_file(p_valid, target)
                        )
                        self.assertFalse(
                            artifact_refs._is_pending_plan_file(p_exec, target)
                        )

                        # Give p_valid a scope_paths citation to moved_old
                        artifact_meta.append(
                            "k7eiv1",
                            [{"op": "set", "fields": {"scope_paths": [moved_old]}}],
                            project_context=artifact_meta.legacy_context(target),
                            actor={"tool": "test"},
                        )

                        # With live begin receipt -> filter_in_flight_plan_edits skips external plan
                        receipt = ipd_lifecycle.receipt_path_for(target, "k7eiv1")
                        receipt.parent.mkdir(parents=True, exist_ok=True)
                        receipt.write_text('{"id6": "k7eiv1"}\n', encoding="utf-8")
                        fake_edit = artifact_refs.RefEdit(
                            p_valid, artifact_refs.FULL_NAME, moved_old, moved_new, 1
                        )
                        kept, skip_notes = artifact_refs.filter_in_flight_plan_edits(
                            target, [fake_edit]
                        )
                        self.assertEqual(kept, [])
                        self.assertEqual(len(skip_notes), 1)
                        self.assertIn(valid_logical, skip_notes[0])
                        self.assertNotIn(str(records_root), skip_notes[0])

                        # Remove receipt -> rewrite_scope_path_citations (--agent Change) and
                        # post_relocation_citation_rewrite return external meta/<plan_id6>.jsonl
                        receipt.unlink()
                        agent_changes: list = []
                        rw_files, rw_skips = artifact_refs.rewrite_scope_path_citations(
                            target,
                            {moved_old: moved_new},
                            guard_in_flight=True,
                            is_agent_or_json=True,
                            changes=agent_changes,
                        )
                        self.assertEqual(rw_skips, [])
                        self.assertEqual(len(rw_files), 1)
                        self.assertEqual(len(agent_changes), 1)
                        self.assertEqual(agent_changes[0].path, valid_logical)
                        self.assertNotIn(str(records_root), agent_changes[0].path)

                        # Reset scope_paths back to moved_old and verify post_relocation_citation_rewrite
                        artifact_meta.append(
                            "k7eiv1",
                            [{"op": "set", "fields": {"scope_paths": [moved_old]}}],
                            project_context=artifact_meta.legacy_context(target),
                            actor={"tool": "test"},
                        )
                        post_res = artifact_refs.post_relocation_citation_rewrite(
                            target, moved_old, moved_new, is_agent_or_json=True
                        )
                        expected_log_abs = (
                            (records_root / "meta" / "k7eiv1.jsonl")
                            .resolve()
                            .as_posix()
                        )
                        self.assertIn(expected_log_abs, post_res)

                        # 5. ipd_authoring._run_bulk_id_backfill honors stored external placement
                        # even when a stale local <target>/.aw/records/plans directory exists
                        stale_local_plan = (
                            target
                            / ".aw"
                            / "records"
                            / "plans"
                            / "pending"
                            / "20261124-stale-01-stale-local.ipd.md"
                        )
                        stale_local_plan.parent.mkdir(parents=True, exist_ok=True)
                        stale_local_plan.write_text(
                            "# IPD: Stale local\n\n- Status: draft\n",
                            encoding="utf-8",
                        )
                        ext_noid = (
                            records_root
                            / "plans"
                            / "pending"
                            / "20261124-ext-01-missing-id.ipd.md"
                        )
                        ext_noid.write_text(
                            "# IPD: External missing id\n\n- Status: draft\n",
                            encoding="utf-8",
                        )
                        out_buf = io.StringIO()
                        with contextlib.redirect_stdout(out_buf):
                            rc_bf = ipd_authoring._run_bulk_id_backfill(
                                argparse.Namespace(
                                    dir=str(target), all=True, apply=False
                                ),
                                [],
                            )
                        self.assertEqual(rc_bf, 0)
                        bf_out = out_buf.getvalue()
                        self.assertIn("20261124-ext-01-missing-id.ipd.md", bf_out)
                        self.assertNotIn("20261124-stale-01-stale-local.ipd.md", bf_out)


if __name__ == "__main__":
    unittest.main()
