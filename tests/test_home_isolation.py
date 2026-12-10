"""The test session must never resolve the developer's real AW_HOME or user config.

Regression guard for 2026-09-24: `DeclarativeAllowedValuesTests` rewrote the developer's real
`~/.config/agent-workflows/config.json` (leaving `"aw_home": "~/allowed"`), and the analytics
tests left hundreds of cache directories under `~/.aw/projects/`. The root `conftest.py` now
installs an unconditional sandbox and restores it after every test; these tests prove both
halves, including the one that failed: a test that POPS the variables must not strip the
sandbox from the tests that run after it.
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
from typing import Any
from unittest import mock

import pytest

from agent_workflows import artifact_core
from agent_workflows import cli
from agent_workflows import config as CFG
from agent_workflows import engine
from agent_workflows import project_context
from agent_workflows import project_layout
from agent_workflows import project_registry
from agent_workflows.install_wizard import ProjectPolicy
from agent_workflows.project_context import PathSecurityError
from agent_workflows.project_schema import DeliveryMode, Preset, RecordsBackend

_REAL_HOME = Path.home().resolve()


def _under_real_home(p: str | os.PathLike) -> bool:
    real_config = (_REAL_HOME / ".config").resolve()
    real_aw = (_REAL_HOME / ".aw").resolve()
    resolved = Path(p).expanduser().resolve()
    return any(resolved == r or r in resolved.parents for r in (real_config, real_aw))


class SessionSandboxTests(unittest.TestCase):
    def test_user_config_resolves_inside_the_sandbox(self):
        self.assertFalse(_under_real_home(CFG.config_path()), CFG.config_path())

    def test_aw_home_resolves_inside_the_sandbox(self):
        home = project_context.get_default_aw_home()
        self.assertFalse(_under_real_home(home), home)
        self.assertFalse(Path(home).resolve() == _REAL_HOME / "allowed")


class PopDoesNotLeakAcrossTests(unittest.TestCase):
    """Two tests run in order in one class: the first strips the sandbox the way ~20 real tests
    do in their cleanup, the second must still see it (the autouse fixture restores it)."""

    def test_1_strip_the_sandbox_like_a_careless_cleanup(self):
        os.environ.pop("XDG_CONFIG_HOME", None)
        os.environ.pop("AW_HOME", None)

    def test_2_next_test_still_sandboxed(self):
        self.assertIn("XDG_CONFIG_HOME", os.environ)
        self.assertIn("AW_HOME", os.environ)
        self.assertFalse(_under_real_home(CFG.config_path()), CFG.config_path())


def _init_git_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@e.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
    (repo / "README.md").write_text("# repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)


@pytest.mark.core
class TestUnifiedAwHomeAndCutovers(unittest.TestCase):
    """Behavioral tests for E-01: unified AW_HOME resolution, legacy XDG warning, and cutovers."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.fake_home = self.root / "fake_home"
        self.fake_home.mkdir()
        self.xdg_dir = self.root / "xdg_cfg"
        self.xdg_dir.mkdir()
        project_context._RESOLVE_CTX_CACHE.clear()
        project_context._WARNED_LEGACY_XDG_AW_HOMES.clear()

    def tearDown(self) -> None:
        project_context._RESOLVE_CTX_CACHE.clear()
        project_context._WARNED_LEGACY_XDG_AW_HOMES.clear()
        self._tmp.cleanup()

    def _clean_env(self, **extra: str) -> dict[str, str]:
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            not in (
                "AW_HOME",
                "AW_CONFIG_DIR",
                "XDG_CONFIG_HOME",
                "HOMEDRIVE",
                "HOMEPATH",
            )
        }
        env["HOME"] = str(self.fake_home)
        env["USERPROFILE"] = str(self.fake_home)
        env["XDG_CONFIG_HOME"] = str(self.xdg_dir)
        env.update(extra)
        return env

    def test_default_aw_home_ignores_xdg_and_unifies_all_resolvers(self) -> None:
        repo = self.root / "target_repo"
        _init_git_repo(repo)
        expected_aw_home = (self.fake_home / ".aw").resolve()
        project_registry.register_or_update_project(
            str(repo),
            str(expected_aw_home),
            project_id="demo-123456",
        )

        with mock.patch.dict(os.environ, self._clean_env(), clear=True):
            cfg_home, cfg_src = CFG.get_aw_home()
            def_home = project_context.get_default_aw_home()
            eff_home, _, _ = project_context._resolve_effective_aw_home()
            match = project_registry.find_project(str(repo))

        self.assertEqual(cfg_home.resolve(), expected_aw_home)
        self.assertIn("platform default", cfg_src)
        self.assertEqual(Path(def_home).resolve(), expected_aw_home)
        self.assertEqual(Path(eff_home).resolve(), expected_aw_home)
        self.assertIsNotNone(match.entry)
        assert match.entry is not None
        self.assertEqual(match.entry.project_id, "demo-123456")

    def test_legacy_xdg_projects_emits_bounded_stderr_warning_only(self) -> None:
        legacy_projects = self.xdg_dir / "agent-workflows" / "projects"
        legacy_projects.mkdir(parents=True)

        # Empty projects dir must not emit a warning
        out_empty, err_empty = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, self._clean_env(), clear=True):
            with (
                contextlib.redirect_stdout(out_empty),
                contextlib.redirect_stderr(err_empty),
            ):
                project_context._resolve_effective_aw_home()
        self.assertEqual(out_empty.getvalue(), "")
        self.assertEqual(err_empty.getvalue(), "")

        # Non-empty legacy projects dir emits warning to stderr ONCE, never stdout, no disk writes
        (legacy_projects / "oldproj-abc123").mkdir()
        out1, err1 = io.StringIO(), io.StringIO()
        out2, err2 = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, self._clean_env(), clear=True):
            with contextlib.redirect_stdout(out1), contextlib.redirect_stderr(err1):
                home1, _, _ = project_context._resolve_effective_aw_home()
            with contextlib.redirect_stdout(out2), contextlib.redirect_stderr(err2):
                home2, _ = CFG.get_aw_home()

        self.assertEqual(Path(home1).resolve(), (self.fake_home / ".aw").resolve())
        self.assertEqual(home2.resolve(), (self.fake_home / ".aw").resolve())
        self.assertEqual(out1.getvalue(), "")
        self.assertIn("~/.aw", err1.getvalue())
        self.assertIn("AW_HOME", err1.getvalue())
        self.assertEqual(out2.getvalue(), "")
        self.assertEqual(err2.getvalue(), "")
        self.assertFalse((self.fake_home / ".aw").exists())

    def test_aw_home_env_var_expansion_traversal_and_cache_key(self) -> None:
        repo = self.root / "var_repo"
        _init_git_repo(repo)
        base1 = self.root / "base1"
        base2 = self.root / "base2"
        base1.mkdir()
        base2.mkdir()
        project_registry.register_or_update_project(
            str(repo),
            str(base1 / "aw"),
            project_id="varproj-111111",
        )

        env1 = self._clean_env(CUSTOM_BASE=str(base1), AW_HOME="$CUSTOM_BASE/aw")
        with mock.patch.dict(os.environ, env1, clear=True):
            cfg_home, _ = CFG.get_aw_home()
            def_home = project_context.get_default_aw_home()
            eff_home, _, _ = project_context._resolve_effective_aw_home()
            match = project_registry.find_project(str(repo))
            ctx1 = project_context.resolve_project_context(target_repo=str(repo))

        self.assertEqual(cfg_home.resolve(), (base1 / "aw").resolve())
        self.assertEqual(Path(def_home).resolve(), (base1 / "aw").resolve())
        self.assertEqual(Path(eff_home).resolve(), (base1 / "aw").resolve())
        self.assertIsNotNone(match.entry)
        assert match.entry is not None
        self.assertEqual(match.entry.project_id, "varproj-111111")
        self.assertEqual(
            Path(ctx1.effective_aw_home).resolve(), (base1 / "aw").resolve()
        )

        # Changing $CUSTOM_BASE while keeping AW_HOME="$CUSTOM_BASE/aw" must invalidate cache
        env2 = self._clean_env(CUSTOM_BASE=str(base2), AW_HOME="$CUSTOM_BASE/aw")
        with mock.patch.dict(os.environ, env2, clear=True):
            ctx2 = project_context.resolve_project_context(target_repo=str(repo))
        self.assertEqual(
            Path(ctx2.effective_aw_home).resolve(), (base2 / "aw").resolve()
        )

        # Traversal in raw string or expanded variable must raise PathSecurityError
        env_raw_trav = self._clean_env(
            CUSTOM_BASE=str(base1), AW_HOME="$CUSTOM_BASE/../escape"
        )
        with mock.patch.dict(os.environ, env_raw_trav, clear=True):
            with self.assertRaises(PathSecurityError):
                project_context._resolve_effective_aw_home()

        env_exp_trav = self._clean_env(
            CUSTOM_BASE=f"{base1}/../escape", AW_HOME="$CUSTOM_BASE/aw"
        )
        with mock.patch.dict(os.environ, env_exp_trav, clear=True):
            with self.assertRaises(PathSecurityError):
                CFG.get_aw_home()

    def test_cutover_resolution_honors_explicit_aw_home_and_linked_worktree(
        self,
    ) -> None:
        # 1. Clean-delta repo with install history under explicit custom_aw_home
        clean_repo = self.root / "clean_repo"
        _init_git_repo(clean_repo)
        env_aw_home = self.root / "env_aw_home"
        explicit_aw_home = self.root / "explicit_aw_home"
        pid = project_context._derive_project_id(clean_repo)

        cfg_dir = explicit_aw_home / "projects" / pid / "config"
        cfg_dir.mkdir(parents=True)
        (cfg_dir / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "preset": Preset.COMPLETELY_CLEAN_TARGET.value,
                    "delivery_mode": DeliveryMode.CLEAN_DELTA.value,
                    "records_backend": RecordsBackend.HOME.value,
                }
            ),
            encoding="utf-8",
        )
        hist_dir = explicit_aw_home / "projects" / pid / "state" / "durable" / "history"
        hist_dir.mkdir(parents=True)
        (hist_dir / "installs.jsonl").write_text(
            json.dumps({"timestamp": "2026-08-30T10:00:00Z"}) + "\n",
            encoding="utf-8",
        )

        with mock.patch.dict(
            os.environ, self._clean_env(AW_HOME=str(env_aw_home)), clear=True
        ):
            resolved = CFG.resolve_cutover_date(
                clean_repo, "spec_id6", compact=False, aw_home=explicit_aw_home
            )
            planned, modified = CFG.plan_cutovers_update(
                clean_repo,
                {},
                install_timestamp="2026-12-01",
                aw_home=explicit_aw_home,
            )

        self.assertEqual(resolved, "2026-08-30")
        self.assertTrue(modified)
        self.assertEqual(planned["cutovers"]["spec_id6"], "2026-08-30")

        # 2. Linked worktree falls back to primary checkout's installs.jsonl
        primary_repo = self.root / "primary_repo"
        _init_git_repo(primary_repo)
        (primary_repo / ".aw" / "config").mkdir(parents=True)
        (primary_repo / ".aw" / "config" / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "delivery_mode": DeliveryMode.TRACKED.value,
                    "records_backend": RecordsBackend.REPOSITORY.value,
                }
            ),
            encoding="utf-8",
        )
        p_hist = primary_repo / ".aw" / "state" / "durable" / "history"
        p_hist.mkdir(parents=True)
        (p_hist / "installs.jsonl").write_text(
            json.dumps({"timestamp": "2026-09-05T12:00:00Z"}) + "\n",
            encoding="utf-8",
        )
        wt_dir = self.root / "linked_wt"
        subprocess.run(
            [
                "git",
                "-C",
                str(primary_repo),
                "worktree",
                "add",
                "-q",
                "-b",
                "wt-cutover",
                str(wt_dir),
            ],
            check=True,
        )

        with mock.patch.dict(
            os.environ, self._clean_env(AW_HOME=str(env_aw_home)), clear=True
        ):
            wt_resolved = CFG.resolve_cutover_date(wt_dir, "spec_id6", compact=False)
            wt_planned, _ = CFG.plan_cutovers_update(
                wt_dir, {}, install_timestamp="2026-12-01"
            )
        self.assertEqual(wt_resolved, "2026-09-05")
        self.assertEqual(wt_planned["cutovers"]["spec_id6"], "2026-09-05")


@pytest.mark.core
class TestHomeModeContextCacheAndGitMv(unittest.TestCase):
    """Behavioral tests for E-02 and E-05 in ~/.aw/ (home / clean-delta) mode."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.fake_home = self.root / "fake_home"
        self.fake_home.mkdir()
        self.aw_home = self.root / "aw_home"
        self.aw_home.mkdir()
        self.xdg_dir = self.root / "xdg_cfg"
        self.xdg_dir.mkdir()
        project_context._RESOLVE_CTX_CACHE.clear()

    def tearDown(self) -> None:
        project_context._RESOLVE_CTX_CACHE.clear()
        self._tmp.cleanup()

    def _env(self) -> dict[str, str]:
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("AW_HOME", "AW_CONFIG_DIR", "XDG_CONFIG_HOME")
        }
        env["HOME"] = str(self.fake_home)
        env["AW_HOME"] = str(self.aw_home)
        env["XDG_CONFIG_HOME"] = str(self.xdg_dir)
        return env

    def test_local_only_preset_derives_clean_delta(self) -> None:
        repo = self.root / "local_only_repo"
        _init_git_repo(repo)
        with mock.patch.dict(os.environ, self._env(), clear=True):
            ctx = project_context.resolve_project_context(
                target_repo=str(repo),
                preset=Preset.LOCAL_ONLY.value,
                aw_home=str(self.aw_home),
            )
        self.assertEqual(ctx.delivery_mode, DeliveryMode.CLEAN_DELTA.value)
        self.assertIn("local-only", ctx.provenance["delivery_mode"]["detail"])

    def test_record_owner_root_resolves_relative_home_record_path(self) -> None:
        repo = self.root / "home_rel_repo"
        _init_git_repo(repo)
        pid = project_context._derive_project_id(repo)
        cfg_dir = self.aw_home / "projects" / pid / "config"
        cfg_dir.mkdir(parents=True)
        (cfg_dir / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "delivery_mode": DeliveryMode.CLEAN_DELTA.value,
                    "records_backend": RecordsBackend.HOME.value,
                }
            ),
            encoding="utf-8",
        )
        (cfg_dir / "local.json").write_text(
            json.dumps({"common_dir": str(repo / ".git")}), encoding="utf-8"
        )
        spec_dir = self.aw_home / "projects" / pid / "records" / "specs" / "draft"
        spec_dir.mkdir(parents=True)
        (spec_dir / "item.spec.md").write_text("# spec\n", encoding="utf-8")

        old_cwd = Path.cwd()
        try:
            os.chdir(spec_dir)
            with mock.patch.dict(os.environ, self._env(), clear=True):
                owner = project_context.record_owner_root(
                    "item.spec.md", aw_home=str(self.aw_home)
                )
        finally:
            os.chdir(old_cwd)
        self.assertEqual(owner, repo)

    def test_linked_worktree_git_index_stamp_invalidates_policy_cache(self) -> None:
        primary = self.root / "wt_primary"
        _init_git_repo(primary)
        (primary / ".aw" / "config").mkdir(parents=True)
        (primary / ".aw" / "config" / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "delivery_mode": DeliveryMode.TRACKED.value,
                    "records_backend": RecordsBackend.REPOSITORY.value,
                }
            ),
            encoding="utf-8",
        )
        subprocess.run(
            ["git", "-C", str(primary), "add", ".aw/config/project.json"], check=True
        )
        subprocess.run(
            ["git", "-C", str(primary), "commit", "-q", "-m", "cfg"], check=True
        )

        wt = self.root / "wt_lane"
        subprocess.run(
            [
                "git",
                "-C",
                str(primary),
                "worktree",
                "add",
                "-q",
                "-b",
                "wt-idx",
                str(wt),
            ],
            check=True,
        )

        with mock.patch.dict(os.environ, self._env(), clear=True):
            # Warm cache while worktree index is clean
            ctx_clean = project_context.resolve_project_context(target_repo=str(wt))
            self.assertEqual(ctx_clean.delivery_mode, DeliveryMode.TRACKED.value)

            # Stage forbidden local.json in linked worktree -> must invalidate cache and raise
            local_file = wt / ".aw" / "config" / "local.json"
            local_file.write_text('{"project_id": "x"}\n', encoding="utf-8")
            subprocess.run(
                ["git", "-C", str(wt), "add", "-f", ".aw/config/local.json"],
                check=True,
            )
            with self.assertRaises(PathSecurityError):
                project_context.resolve_project_context(target_repo=str(wt))

    def test_watched_context_paths_invalidate_version_profile_actions_and_registry(
        self,
    ) -> None:
        repo = self.root / "watch_repo"
        _init_git_repo(repo)
        pid = project_context._derive_project_id(repo)
        proj_root = self.aw_home / "projects" / pid
        cfg_dir = proj_root / "config"
        sys_dir = proj_root / "system"
        wf_dir = sys_dir / "workflows"
        actions_dir = proj_root / "state" / "actions" / "open"
        cfg_dir.mkdir(parents=True)
        wf_dir.mkdir(parents=True)
        actions_dir.mkdir(parents=True)

        (cfg_dir / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "delivery_mode": DeliveryMode.CLEAN_DELTA.value,
                    "profile": "team",
                }
            ),
            encoding="utf-8",
        )
        (sys_dir / "VERSION").write_text("2.0.0\n", encoding="utf-8")
        (wf_dir / "VERSION").write_text("1.9.0\n", encoding="utf-8")

        profiles_dir = self.xdg_dir / "agent-workflows" / "profiles"
        profiles_dir.mkdir(parents=True)
        profile_file = profiles_dir / "team.json"
        profile_file.write_text(
            json.dumps({"records_backend": RecordsBackend.HOME.value}),
            encoding="utf-8",
        )

        reg_file = self.aw_home / "config" / "registry.json"
        reg_file.parent.mkdir(parents=True, exist_ok=True)
        reg_file.write_text(
            '{"registry_version": 1, "projects": {}}\n', encoding="utf-8"
        )

        with mock.patch.dict(os.environ, self._env(), clear=True):
            ctx1 = project_context.resolve_project_context(target_repo=str(repo))
            self.assertEqual(ctx1.effective_framework_version, "2.0.0")
            self.assertEqual(ctx1.records_backend, RecordsBackend.HOME.value)
            self.assertEqual(ctx1.open_aw_actions, [])

            watched = dict(
                project_context._watched_context_paths(ctx1, selected_profile="team")
            )
            self.assertEqual(watched.get(str(sys_dir / "VERSION")), False)
            self.assertEqual(watched.get(str(wf_dir / "VERSION")), False)
            self.assertEqual(watched.get(str(actions_dir)), False)
            self.assertEqual(watched.get(str(profile_file)), False)
            self.assertEqual(watched.get(str(reg_file)), False)
            self.assertNotIn(str(self.aw_home / "registry.json"), watched)

            # Edit <system_root>/VERSION -> cache invalidates
            (sys_dir / "VERSION").write_text("2.1.0-alpha\n", encoding="utf-8")
            ctx2 = project_context.resolve_project_context(target_repo=str(repo))
            self.assertEqual(ctx2.effective_framework_version, "2.1.0-alpha")

            # Remove <system_root>/VERSION and edit <system_root>/workflows/VERSION -> cache invalidates
            (sys_dir / "VERSION").unlink()
            (wf_dir / "VERSION").write_text("1.9.5-fallback\n", encoding="utf-8")
            ctx3 = project_context.resolve_project_context(target_repo=str(repo))
            self.assertEqual(ctx3.effective_framework_version, "1.9.5-fallback")

            # Add open action file -> cache invalidates
            (actions_dir / "act-1.md").write_text("# action\n", encoding="utf-8")
            ctx4 = project_context.resolve_project_context(target_repo=str(repo))
            self.assertEqual([a["action_id"] for a in ctx4.open_aw_actions], ["act-1"])

            # Edit active profile file -> cache invalidates
            profile_file.write_text(
                json.dumps({"records_backend": RecordsBackend.COMPANION.value}),
                encoding="utf-8",
            )
            ctx5 = project_context.resolve_project_context(target_repo=str(repo))
            self.assertEqual(ctx5.records_backend, RecordsBackend.COMPANION.value)

    def test_git_mv_home_local_git_and_unversioned_and_verbatim_research(self) -> None:
        repo = self.root / "home_mv_repo"
        _init_git_repo(repo)
        pid = project_context._derive_project_id(repo)
        cfg_dir = self.aw_home / "projects" / pid / "config"
        cfg_dir.mkdir(parents=True)
        (cfg_dir / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "delivery_mode": DeliveryMode.CLEAN_DELTA.value,
                    "records_backend": RecordsBackend.HOME.value,
                }
            ),
            encoding="utf-8",
        )
        records_root = self.aw_home / "projects" / pid / "records"
        src_u = records_root / "specs" / "draft" / "u.spec.md"
        dst_u = records_root / "specs" / "to-review" / "u.spec.md"
        src_u.parent.mkdir(parents=True)
        src_u.write_text("# unversioned\n", encoding="utf-8")

        with mock.patch.dict(os.environ, self._env(), clear=True):
            # Unversioned home: escape refused, in-root move succeeds
            with self.assertRaises(artifact_core.MoveOutsideRepositoryError):
                artifact_core.git_mv(
                    repo, str(src_u), str(self.root / "escaped_u.spec.md")
                )
            artifact_core.git_mv(repo, str(src_u), str(dst_u))
            self.assertFalse(src_u.exists())
            self.assertTrue(dst_u.exists())

            # Local-git home: tracked move staged as rename; escape refused
            _init_git_repo(records_root)
            subprocess.run(["git", "-C", str(records_root), "add", "."], check=True)
            subprocess.run(
                ["git", "-C", str(records_root), "commit", "-q", "-m", "track"],
                check=True,
            )
            dst_g = records_root / "specs" / "reviewed" / "u.spec.md"
            with self.assertRaises(artifact_core.MoveOutsideRepositoryError):
                artifact_core.git_mv(
                    repo, str(dst_u), str(self.root / "escaped_g.spec.md")
                )
            artifact_core.git_mv(repo, str(dst_u), str(dst_g))
            st = subprocess.run(
                ["git", "-C", str(records_root), "status", "--short"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn(
                "R  specs/to-review/u.spec.md -> specs/reviewed/u.spec.md", st.stdout
            )

            # External home research stays verbatim (trailing spaces preserved)
            raw_research = "Line with intentional trailing spaces   \n"
            for rpath in (
                records_root / "research" / "note.md",
                records_root / "docs" / "research" / "note.md",
            ):
                artifact_core.atomic_write(rpath, raw_research)
                self.assertEqual(rpath.read_text(encoding="utf-8"), raw_research)

    def test_project_layout_clean_delta_install_and_uninstall_system_tree(self) -> None:
        repo = self.root / "layout_clean_repo"
        _init_git_repo(repo)
        src_tree = self.root / "src_system"
        src_tree.mkdir()
        (src_tree / "VERSION").write_text("2.0.0\n", encoding="utf-8")

        policy = ProjectPolicy(
            preset=Preset.LOCAL_ONLY.value,
            delivery_mode=DeliveryMode.CLEAN_DELTA.value,
            records_backend=RecordsBackend.HOME.value,
            aw_home=str(self.aw_home),
        )
        with mock.patch.dict(os.environ, self._env(), clear=True):
            roots = project_layout.materialize_project_layout(str(repo), policy)
            self.assertFalse((repo / ".aw").exists())
            sys_root = Path(roots["system"])
            self.assertTrue(str(sys_root).startswith(str(self.aw_home)))

            # Persist clean-delta project.json so project_system_dir resolves aw_home
            cfg_root = Path(roots["config"])
            (cfg_root / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "preset": Preset.LOCAL_ONLY.value,
                        "delivery_mode": DeliveryMode.CLEAN_DELTA.value,
                        "records_backend": RecordsBackend.HOME.value,
                    }
                ),
                encoding="utf-8",
            )

            inst = project_layout.install_system_tree(str(repo), src_tree, policy)
            self.assertEqual(inst["status"], "installed")
            self.assertEqual(Path(inst["system_root"]).resolve(), sys_root.resolve())
            self.assertTrue(sys_root.is_dir())
            self.assertFalse((repo / ".aw").exists())

            uninst = project_layout.uninstall_system_tree(
                str(repo), aw_home=str(self.aw_home)
            )
            self.assertEqual(uninst["status"], "uninstalled")
            self.assertFalse(sys_root.exists())


@pytest.mark.core
class TestCleanDeltaRecoveryAndDiff(unittest.TestCase):
    """Behavioral tests for 79yok-goh99 E-01: _clean_delta_home_trees non-hijack, partial recovery, external lane migration, and --diff."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.fake_home = self.root / "fake_home"
        self.fake_home.mkdir()
        self.aw_home = self.root / "aw_home"
        self.aw_home.mkdir()
        self.xdg_dir = self.root / "xdg"
        self.xdg_dir.mkdir()
        self.source_root = self._make_minimal_source()
        project_context._RESOLVE_CTX_CACHE.clear()

    def _make_minimal_source(self) -> Path:
        """Build a small valid source bundle (1 workflow + real templates) so CLI install/uninstall stay fast."""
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
        self._tmp.cleanup()

    def _env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["HOME"] = str(self.fake_home)
        env["AW_HOME"] = str(self.aw_home)
        env["XDG_CONFIG_HOME"] = str(self.xdg_dir)
        env["AW_NO_REEXEC"] = "1"
        env["GIT_AUTHOR_NAME"] = "Test"
        env["GIT_AUTHOR_EMAIL"] = "t@e.com"
        env["GIT_COMMITTER_NAME"] = "Test"
        env["GIT_COMMITTER_EMAIL"] = "t@e.com"
        return env

    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
            try:
                rc = int(cli.main(argv))
            except SystemExit as exc:
                rc = int(exc.code) if isinstance(exc.code, int) else 1
        return rc, out_buf.getvalue(), err_buf.getvalue()

    def _run_engine_diff(self, repo: Path) -> tuple[int, str, str]:
        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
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

    def test_tracked_home_update_and_worktree_not_hijacked_by_clean_delta_recovery(
        self,
    ) -> None:
        repo = self.root / "tracked_home_repo"
        _init_git_repo(repo)
        wt = self.root / "tracked_home_wt"
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "worktree",
                "add",
                "-q",
                "-b",
                "wt-branch",
                str(wt),
            ],
            check=True,
        )

        with mock.patch.dict(os.environ, self._env(), clear=True):
            rc, out, err = self._run_cli(
                [
                    "install",
                    str(repo),
                    "--source",
                    str(self.source_root),
                    "--delivery-mode",
                    "tracked",
                    "--records-backend",
                    "home",
                    "-y",
                    "--no-interactive",
                ]
            )
            self.assertEqual(rc, 0, f"install failed:\n{out}\n{err}")

            ctx = project_context.resolve_project_context(
                target_repo=str(repo), aw_home=str(self.aw_home)
            )
            home_proj = self.aw_home / "projects" / ctx.project_id
            self.assertTrue((home_proj / "records").is_dir())
            self.assertFalse((home_proj / "system").exists())
            self.assertTrue((repo / ".aw" / "system" / "VERSION").is_file())

            # Neither primary checkout nor linked worktree may trigger clean-delta home recovery
            self.assertIsNone(engine._clean_delta_home_trees(repo))
            self.assertIsNone(engine._clean_delta_home_trees(wt))

            # Re-install (update) must keep .aw/system in target repo, never creating home system/
            rc2, out2, err2 = self._run_cli(
                [
                    "install",
                    str(repo),
                    "--source",
                    str(self.source_root),
                    "-y",
                    "--no-interactive",
                ]
            )
            self.assertEqual(rc2, 0, f"update failed:\n{out2}\n{err2}")
            self.assertTrue((repo / ".aw" / "system" / "VERSION").is_file())
            self.assertFalse((home_proj / "system").exists())

    def test_tracked_home_uninstall_removes_in_tree_system_and_records_only_does_not_recover(
        self,
    ) -> None:
        repo = self.root / "tracked_home_uninst_repo"
        _init_git_repo(repo)

        with mock.patch.dict(os.environ, self._env(), clear=True):
            rc, out, err = self._run_cli(
                [
                    "install",
                    str(repo),
                    "--source",
                    str(self.source_root),
                    "--delivery-mode",
                    "tracked",
                    "--records-backend",
                    "home",
                    "-y",
                    "--no-interactive",
                ]
            )
            self.assertEqual(rc, 0, f"install failed:\n{out}\n{err}")
            ctx = project_context.resolve_project_context(
                target_repo=str(repo), aw_home=str(self.aw_home)
            )
            home_proj = self.aw_home / "projects" / ctx.project_id
            self.assertTrue((home_proj / "records").is_dir())
            self.assertTrue((repo / ".aw" / "system" / "VERSION").is_file())

            # Uninstall must remove in-tree .aw/system rather than stranding it
            rc3, out3, err3 = self._run_cli(["uninstall", str(repo), "-y"])
            self.assertEqual(rc3, 0, f"uninstall failed:\n{out3}\n{err3}")
            self.assertFalse((repo / ".aw" / "system").exists())
            self.assertTrue((home_proj / "records").is_dir())

            # Even without in-tree project.json, a records/-only home dir must NOT trigger recovery
            self.assertIsNone(engine._clean_delta_home_trees(repo))

    def test_clean_delta_partial_uninstall_recovery_triggers_without_config(
        self,
    ) -> None:
        repo = self.root / "clean_partial_repo"
        _init_git_repo(repo)
        with mock.patch.dict(os.environ, self._env(), clear=True):
            rc, out, err = self._run_cli(
                [
                    "install",
                    str(repo),
                    "--source",
                    str(self.source_root),
                    "--preset",
                    "completely-clean-target",
                    "-y",
                    "--no-interactive",
                ]
            )
            self.assertEqual(rc, 0, f"install failed:\n{out}\n{err}")
            ctx = project_context.resolve_project_context(
                target_repo=str(repo), aw_home=str(self.aw_home)
            )
            home_proj = self.aw_home / "projects" / ctx.project_id
            shutil.rmtree(home_proj / "config")
            project_context._RESOLVE_CTX_CACHE.clear()

            recovered = engine._clean_delta_home_trees(repo)
            self.assertIsNotNone(recovered)
            assert recovered is not None
            self.assertTrue(recovered.get("recovered"))
            self.assertEqual(
                Path(recovered["system"]).resolve(), (home_proj / "system").resolve()
            )

            rc_u, out_u, err_u = self._run_cli(["uninstall", str(repo), "-y"])
            self.assertEqual(
                rc_u, 0, f"partial recovery uninstall failed:\n{out_u}\n{err_u}"
            )
            self.assertFalse((home_proj / "system").exists())

    def test_install_diff_clean_delta_and_tracked_home_and_external_lane_migration(
        self,
    ) -> None:
        clean_repo = self.root / "diff_clean_repo"
        _init_git_repo(clean_repo)
        th_repo = self.root / "diff_tracked_home_repo"
        _init_git_repo(th_repo)

        with mock.patch.dict(os.environ, self._env(), clear=True):
            # 1. Clean-delta install + --diff reports zero spurious changes
            rc, out, err = self._run_cli(
                [
                    "install",
                    str(clean_repo),
                    "--source",
                    str(self.source_root),
                    "--preset",
                    "completely-clean-target",
                    "-y",
                    "--no-interactive",
                ]
            )
            self.assertEqual(rc, 0, f"clean install failed:\n{out}\n{err}")
            self.assertFalse((clean_repo / ".aw").exists())
            self.assertFalse((clean_repo / ".agents").exists())
            rc_d, out_d, err_d = self._run_engine_diff(clean_repo)
            self.assertEqual(rc_d, 0, err_d)
            self.assertIn("No changes (everything is already current).", out_d)
            self.assertNotIn("Diff:", out_d)

            # 2. Tracked+home install + --diff reports zero spurious changes
            rc2, out2, err2 = self._run_cli(
                [
                    "install",
                    str(th_repo),
                    "--source",
                    str(self.source_root),
                    "--delivery-mode",
                    "tracked",
                    "--records-backend",
                    "home",
                    "-y",
                    "--no-interactive",
                ]
            )
            self.assertEqual(rc2, 0, f"tracked+home install failed:\n{out2}\n{err2}")
            rc_d2, out_d2, err_d2 = self._run_engine_diff(th_repo)
            self.assertEqual(rc_d2, 0, err_d2)
            self.assertIn("No changes (everything is already current).", out_d2)
            self.assertNotIn("Diff:", out_d2)

            # 3. External home records local/ lane migrates without ValueError or stray nested .gitignore
            th_ctx = project_context.resolve_project_context(
                target_repo=str(th_repo), aw_home=str(self.aw_home)
            )
            home_records = Path(th_ctx.physical_classes["records"])
            local_prompt = home_records / "prompts" / "local" / "draft.prompt.md"
            local_prompt.parent.mkdir(parents=True, exist_ok=True)
            local_prompt.write_text("# draft\n", encoding="utf-8")

            renamed = engine.migrate_local_lanes_to_untracked(
                th_repo, engine._record_scaffold_dirs("aw")
            )
            self.assertTrue(
                any(p.endswith("prompts/untracked") for p in renamed),
                f"expected external prompts/untracked in {renamed!r}",
            )
            self.assertTrue(
                (home_records / "prompts" / "untracked" / "draft.prompt.md").is_file()
            )
            self.assertFalse((home_records / "prompts" / ".gitignore").exists())
            self.assertFalse((home_records / "comms" / ".gitignore").exists())


@pytest.mark.core
class TestHomeLocalGitHooksMonitorsAndCleanDelta(unittest.TestCase):
    """Behavioral regression tests for 16kuf-fet40 E-01..E-04 on ~/.aw/ (home) and clean-delta repos."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.fake_home = self.root / "fake_home"
        self.fake_home.mkdir()
        self.aw_home = self.root / "aw_home"
        self.aw_home.mkdir()
        project_context._RESOLVE_CTX_CACHE.clear()
        project_context._resolve_stored_physical_classes_cached.cache_clear()

    def tearDown(self) -> None:
        project_context._RESOLVE_CTX_CACHE.clear()
        project_context._resolve_stored_physical_classes_cached.cache_clear()
        self._tmp.cleanup()

    def _env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["HOME"] = str(self.fake_home)
        env["AW_HOME"] = str(self.aw_home)
        env["XDG_CONFIG_HOME"] = str(self.fake_home / ".config")
        env["AW_CONFIG_DIR"] = str(self.fake_home / ".config" / "agent-workflows")
        env["AW_NO_REEXEC"] = "1"
        env["GIT_AUTHOR_NAME"] = "Test"
        env["GIT_AUTHOR_EMAIL"] = "t@e.com"
        env["GIT_COMMITTER_NAME"] = "Test"
        env["GIT_COMMITTER_EMAIL"] = "t@e.com"
        return env

    def _provision_clean_delta_home_repo(
        self,
        name: str,
        *,
        preset: Preset = Preset.COMPLETELY_CLEAN_TARGET,
        init_records_git: bool = False,
    ) -> tuple[Path, Path, Path]:
        """Create a real clean-delta repo with external AW_HOME config/records/state and zero target .aw/."""
        repo = self.root / name
        _init_git_repo(repo)
        pid = project_context._derive_project_id(repo)
        proj_home = self.aw_home / "projects" / pid
        cfg_dir = proj_home / "config"
        rec_dir = proj_home / "records"
        state_dir = proj_home / "state"
        for d in (
            cfg_dir,
            rec_dir / "plans" / "pending",
            rec_dir / "plans" / "executed",
            rec_dir / "plans" / "reusable",
            rec_dir / "backlog" / "open",
            rec_dir / "backlog" / "done",
            rec_dir / "backlog" / "parked",
            rec_dir / "research",
            rec_dir / "meta",
            rec_dir / "runs",
            state_dir / "durable",
            state_dir / "runtime",
        ):
            d.mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "metadata_schema": 2,
                    "preset": preset.value,
                    "delivery_mode": DeliveryMode.CLEAN_DELTA.value,
                    "records_backend": RecordsBackend.HOME.value,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (cfg_dir / "local.json").write_text(
            json.dumps({"common_dir": str((repo / ".git").resolve())}) + "\n",
            encoding="utf-8",
        )
        project_registry.register_or_update_project(
            str(repo), str(self.aw_home), project_id=pid
        )
        if init_records_git:
            subprocess.run(["git", "init", "-q"], cwd=rec_dir, check=True)
            subprocess.run(
                ["git", "config", "user.email", "t@e.com"], cwd=rec_dir, check=True
            )
            subprocess.run(["git", "config", "user.name", "T"], cwd=rec_dir, check=True)
            (rec_dir / ".gitkeep").write_text("", encoding="utf-8")
            subprocess.run(["git", "add", ".gitkeep"], cwd=rec_dir, check=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "init home records git"],
                cwd=rec_dir,
                check=True,
            )
        return repo, proj_home, rec_dir

    def test_home_local_git_hooks_and_staged_gates(self) -> None:
        from agent_workflows import artifact_meta, check_engine, ipd_lifecycle
        from agent_workflows.hooks import (
            backlog_blocking_close_gate,
            executed_transition_gate,
            ipd_dependency_statement_gate,
            meta_log_append_gate,
        )
        from tests.record_builder import RecordBuilder

        with mock.patch.dict(os.environ, self._env(), clear=True):
            repo, _proj_home, rec_dir = self._provision_clean_delta_home_repo(
                "home_git_hooks", init_records_git=True
            )
            ctx = artifact_meta.legacy_context(repo)

            # 1. Legacy plan in home local-git (`plans/` prefix): raw move refused, target journal accepted
            leg_rel = "plans/pending/20261124-hm-01-hm0001-home-legacy.ipd.md"
            leg_exec = "plans/executed/20261124-hm-01-hm0001-home-legacy.ipd.md"
            (rec_dir / leg_rel).write_text(
                "# IPD: Home legacy\n\n- Id: hm0001\n- Status: approved\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", leg_rel], cwd=rec_dir, check=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "add home legacy plan"],
                cwd=rec_dir,
                check=True,
            )
            subprocess.run(["git", "mv", leg_rel, leg_exec], cwd=rec_dir, check=True)
            rc_raw, msgs_raw = executed_transition_gate.check(rec_dir)
            self.assertEqual(rc_raw, 1, msgs_raw)

            ipd_lifecycle._write_finalize_journal(
                repo,
                {
                    "schema_version": 1,
                    "plan_id": "hm0001",
                    "dest_path": leg_exec,
                    "phase": "ready-to-commit",
                },
            )
            rc_jok, msgs_jok = executed_transition_gate.check(rec_dir)
            self.assertEqual(rc_jok, 0, msgs_jok)
            ipd_lifecycle._clear_finalize_journal(repo, "hm0001")
            subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=rec_dir, check=True)

            # 2. Log-format plans in home local-git (`plans/` and `meta/` prefixes)
            p_base = RecordBuilder(repo).plan(
                id6="hm0002",
                set="hm",
                order=1,
                slug="home-base",
                status="approved",
                disposition="pending",
            )
            p_dep = RecordBuilder(repo).plan(
                id6="hm0003",
                set="hm",
                order=2,
                slug="home-dep",
                status="draft",
                disposition="pending",
            )
            artifact_meta.append(
                "hm0003",
                [
                    {
                        "op": "set",
                        "fields": {
                            "dependency_declaration": "listed",
                            "item_dependencies": [
                                {
                                    "condition": "executed",
                                    "raw": "executed:hm0002",
                                    "required_status": None,
                                    "target_id6": "hm0002",
                                    "target_type": "ipd",
                                }
                            ],
                        },
                    }
                ],
                project_context=ctx,
                actor={"tool": "test"},
            )
            subprocess.run(["git", "add", "plans", "meta"], cwd=rec_dir, check=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "add home log plans"],
                cwd=rec_dir,
                check=True,
            )

            # meta_log_append_gate rejects rewrite of meta/hm0002.jsonl and accepts valid append
            m_log = rec_dir / "meta" / "hm0002.jsonl"
            m_orig = m_log.read_text(encoding="utf-8")
            m_log.write_text(m_orig.replace("home-base", "hacked"), encoding="utf-8")
            subprocess.run(["git", "add", "meta/hm0002.jsonl"], cwd=rec_dir, check=True)
            rc_ma, msgs_ma = meta_log_append_gate.check(rec_dir)
            self.assertEqual(rc_ma, 1, msgs_ma)
            subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=rec_dir, check=True)

            artifact_meta.append(
                "hm0002",
                [{"op": "note", "message": "ok append"}],
                project_context=ctx,
                actor={"tool": "test"},
            )
            subprocess.run(["git", "add", "meta/hm0002.jsonl"], cwd=rec_dir, check=True)
            rc_ma_ok, msgs_ma_ok = meta_log_append_gate.check(rec_dir)
            self.assertEqual(rc_ma_ok, 0, msgs_ma_ok)
            subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=rec_dir, check=True)

            # ipd_dependency_statement_gate accepts valid dep and rejects dangling in home local-git
            p_dep.write_text(
                p_dep.read_text(encoding="utf-8") + "\n<!-- touch -->\n",
                encoding="utf-8",
            )
            subprocess.run(
                ["git", "add", f"plans/pending/{p_dep.name}"], cwd=rec_dir, check=True
            )
            rc_dep_ok, msgs_dep_ok = ipd_dependency_statement_gate.check(rec_dir)
            self.assertEqual(rc_dep_ok, 0, msgs_dep_ok)

            artifact_meta.append(
                "hm0003",
                [
                    {
                        "op": "set",
                        "fields": {
                            "dependency_declaration": "listed",
                            "item_dependencies": [
                                {
                                    "condition": "executed",
                                    "raw": "executed:bad999",
                                    "required_status": None,
                                    "target_id6": "bad999",
                                    "target_type": "ipd",
                                }
                            ],
                        },
                    }
                ],
                project_context=ctx,
                actor={"tool": "test"},
            )
            subprocess.run(["git", "add", "meta/hm0003.jsonl"], cwd=rec_dir, check=True)
            rc_dep_bad, msgs_dep_bad = ipd_dependency_statement_gate.check(rec_dir)
            self.assertEqual(rc_dep_bad, 1, msgs_dep_bad)
            subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=rec_dir, check=True)

            # check_status_untooled catches untooled mirror flip on plans/pending/
            p_base.write_text(
                p_base.read_text(encoding="utf-8").replace(
                    "status: approved", "status: draft"
                ),
                encoding="utf-8",
            )
            subprocess.run(
                ["git", "add", f"plans/pending/{p_base.name}"], cwd=rec_dir, check=True
            )
            self.assertTrue(check_engine.check_status_untooled(rec_dir))
            subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=rec_dir, check=True)

            # Staged illegal backlog transition (log-only meta/<id6>.jsonl) & ungated close in home local-git
            b_item = RecordBuilder(repo).backlog(
                id6="hmb001",
                slug="home-parked-bug",
                status="parked",
                disposition="parked",
                priority="high",
                work_kind="bug",
            )
            artifact_meta.append(
                "hmb001",
                [{"op": "set", "fields": {"blocks_release": "next"}}],
                project_context=ctx,
                actor={"tool": "test"},
            )
            subprocess.run(["git", "add", "backlog", "meta"], cwd=rec_dir, check=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "add home backlog item"],
                cwd=rec_dir,
                check=True,
            )
            b_log = rec_dir / "meta" / "hmb001.jsonl"
            b_log.write_text(
                b_log.read_text(encoding="utf-8")
                + json.dumps(
                    {
                        "v": 1,
                        "seq": 3,
                        "append": 3,
                        "at": "2026-11-24T12:00:00Z",
                        "actor": {"tool": "test"},
                        "op": "transition",
                        "from": "parked",
                        "to": "done",
                        "message": "illegal home jump",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "meta/hmb001.jsonl"], cwd=rec_dir, check=True)
            ill = check_engine.check_staged_illegal_backlog_transition(rec_dir)
            self.assertTrue(
                any(d.rule == "check.staged-illegal-backlog-transition" for d in ill),
                ill,
            )
            subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=rec_dir, check=True)

            # Ungated close of open blocking item in home local-git -> caught by backlog_blocking_close_gate
            b_open = RecordBuilder(repo).backlog(
                id6="hmb002",
                slug="home-open-bug",
                status="open",
                disposition="open",
                priority="high",
                work_kind="bug",
            )
            artifact_meta.append(
                "hmb002",
                [{"op": "set", "fields": {"blocks_release": "next"}}],
                project_context=ctx,
                actor={"tool": "test"},
            )
            subprocess.run(["git", "add", "backlog", "meta"], cwd=rec_dir, check=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "add home open blocking bug"],
                cwd=rec_dir,
                check=True,
            )
            artifact_meta.append(
                "hmb002",
                [
                    {
                        "op": "transition",
                        "from": "open",
                        "to": "done",
                        "path": f"backlog/done/{b_open.name}",
                        "message": "ungated close",
                    }
                ],
                project_context=ctx,
                actor={"tool": "test"},
            )
            subprocess.run(
                ["git", "add", "-A", "backlog", "meta"], cwd=rec_dir, check=True
            )
            rc_bg, msgs_bg = backlog_blocking_close_gate.check(rec_dir)
            self.assertEqual(rc_bg, 1, msgs_bg)
            self.assertFalse((repo / ".aw").exists())
            self.assertTrue(b_item.is_file())

    def test_home_runners_monitor_run_viewer_checkup_and_set_records(self) -> None:
        from agent_workflows import (
            checkup,
            platform_lock,
            run_viewer,
            runner_shared,
            runners_monitor,
            set_records,
        )

        with mock.patch.dict(os.environ, self._env(), clear=True):
            repo, proj_home, rec_dir = self._provision_clean_delta_home_repo(
                "home_mon_checkup", preset=Preset.COMPLETELY_CLEAN_TARGET
            )
            local_only_repo, lo_proj_home, _lo_rec = (
                self._provision_clean_delta_home_repo(
                    "home_local_only", preset=Preset.LOCAL_ONLY
                )
            )

            # 1. runners_monitor + run_viewer on ~/.aw/ repo
            run_id = "run-20261124T130000Z-77777"
            run_dir = rec_dir / "runs" / run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            (run_dir / "state.json").write_text(
                json.dumps({"run_id": run_id, "queue": []}), encoding="utf-8"
            )
            shard_dir = rec_dir / "plans" / "executed" / "2026-W47"
            shard_dir.mkdir(parents=True, exist_ok=True)
            (shard_dir / "20261124-hm-01-hm7777-home-sharded.ipd.md").write_text(
                "# IPD: Home sharded\n", encoding="utf-8"
            )

            lock_handle = platform_lock.acquire(run_dir / "driver.lock")
            try:
                stream = lock_handle.dup_stream("r+")
                assert stream is not None
                with stream:
                    stream.write(f"pid={os.getpid()}\n")
                    stream.flush()
                active = runners_monitor.find_active_runners(repo)
                self.assertEqual(len(active), 1)
                self.assertEqual(active[0][0], os.getpid())
                self.assertEqual(active[0][1].resolve(), run_dir.resolve())
                self.assertEqual(active[0][2], run_id)
            finally:
                lock_handle.release()

            discovered = run_viewer.discover_runs_in_directory(repo, repo_root=repo)
            self.assertEqual([d.resolve() for d in discovered], [run_dir.resolve()])
            self.assertEqual(
                run_viewer._find_stem_for_id6(repo, "hm7777"),
                "20261124-hm-01-hm7777",
            )

            # 2. checkup.run_start_checkup(repo, run_id=...) writes under state_root, zero target .aw/
            checkup.run_start_checkup(
                repo,
                run_id="run-checkup-home-1",
                config={"ci_checkup_interval_commits": 0},
            )
            expected_ev = (
                runner_shared.state_root(repo) / "run-checkup-home-1" / "events.jsonl"
            )
            self.assertTrue(expected_ev.is_file())
            self.assertFalse((repo / ".aw").exists())

            # 3. set_records.run_artifacts_dir routes both COMPLETELY_CLEAN_TARGET and LOCAL_ONLY
            #    under <AW_HOME>/projects/<pid>/workflow-artifacts/ with zero target .aw/ creation
            art_cd = set_records.run_artifacts_dir(repo, "exec-set", "run-1")
            self.assertEqual(
                art_cd.resolve(),
                (proj_home / "workflow-artifacts" / "exec-set" / "run-1").resolve(),
            )
            set_records.write_local_projections(repo, "exec-set", "run-1", [])
            self.assertTrue((art_cd / set_records.DECISIONS_FILE).is_file())
            self.assertFalse((repo / ".aw").exists())

            art_lo = set_records.run_artifacts_dir(local_only_repo, "exec-set", "run-2")
            self.assertEqual(
                art_lo.resolve(),
                (lo_proj_home / "workflow-artifacts" / "exec-set" / "run-2").resolve(),
            )
            self.assertFalse((local_only_repo / ".aw").exists())

            # Tracked repo still resolves <repo>/.aw/workflow-artifacts/...
            tracked = self.root / "tracked_set_records"
            _init_git_repo(tracked)
            (tracked / ".aw" / "config").mkdir(parents=True, exist_ok=True)
            (tracked / ".aw" / "config" / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "preset": "local-standard",
                        "delivery_mode": "tracked",
                        "records_backend": "repository",
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(
                set_records.run_artifacts_dir(tracked, "exec-set", "run-3").resolve(),
                (
                    tracked / ".aw" / "workflow-artifacts" / "exec-set" / "run-3"
                ).resolve(),
            )

    def test_clean_delta_artifact_adopt_and_attention_inbox_containment(self) -> None:
        from agent_workflows import artifact_adopt, attention

        with mock.patch.dict(os.environ, self._env(), clear=True):
            repo, proj_home, rec_dir = self._provision_clean_delta_home_repo(
                "clean_delta_inbox", preset=Preset.COMPLETELY_CLEAN_TARGET
            )
            home_inbox = proj_home / "inbox"
            home_inbox.mkdir(parents=True, exist_ok=True)
            (home_inbox / "README.md").write_text("# inbox\n", encoding="utf-8")
            (home_inbox / ".gitkeep").write_text("", encoding="utf-8")

            resolved_box, label = artifact_adopt.resolve_inbox_dir(repo)
            self.assertEqual(resolved_box.resolve(), home_inbox.resolve())
            self.assertEqual(label, "<project home>/inbox")
            self.assertEqual(attention.inbox_waiting(repo), 0)

            drop = home_inbox / "external-notes.md"
            drop.write_text("# External Notes\n\nClean content.\n", encoding="utf-8")
            self.assertEqual(attention.inbox_waiting(repo), 1)

            # Human attention output renders leak-free `<project home>/inbox/` label
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with (
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(err_buf),
            ):
                rc_att = cli.main(["attention", "--dir", str(repo)])
            self.assertEqual(rc_att, 0, err_buf.getvalue())
            att_out = out_buf.getvalue()
            self.assertIn("`<project home>/inbox/`", att_out)
            self.assertNotIn(str(self.aw_home), att_out)
            self.assertFalse((repo / ".aw").exists())

            # Clean-delta refuses symlink escaping <AW_HOME>/projects/<pid>/inbox
            outside = self.root / "outside_secret.md"
            outside.write_text("# Secret\n", encoding="utf-8")
            esc_link = home_inbox / "escape.md"
            esc_link.symlink_to(outside)
            plan_esc, err_esc = artifact_adopt.plan_adoption(
                repo_root=repo, source=esc_link
            )
            self.assertIsNone(plan_esc)
            self.assertIsNotNone(err_esc)
            assert err_esc is not None
            self.assertIn("<project home>/inbox/", err_esc)
            esc_link.unlink()

            # Clean-delta refuses drop inside <target>/.aw/inbox/
            target_fake_inbox = repo / ".aw" / "inbox"
            target_fake_inbox.mkdir(parents=True, exist_ok=True)
            target_drop = target_fake_inbox / "drop.md"
            target_drop.write_text("# Target drop\n", encoding="utf-8")
            plan_tgt, err_tgt = artifact_adopt.plan_adoption(
                repo_root=repo, source=target_drop
            )
            self.assertIsNone(plan_tgt)
            self.assertIsNotNone(err_tgt)
            shutil.rmtree(repo / ".aw")

            # Adopt genuine drop from <AW_HOME>/projects/<pid>/inbox/ -> succeeds with zero target .aw/
            plan_ok, err_ok = artifact_adopt.plan_adoption(repo_root=repo, source=drop)
            self.assertIsNone(err_ok, err_ok)
            assert plan_ok is not None
            res, apply_err = artifact_adopt.apply_adoption(plan_ok, repo_root=repo)
            self.assertIsNone(apply_err, apply_err)
            assert res is not None
            self.assertTrue(res.destination.is_file())
            self.assertTrue(
                res.destination.resolve().is_relative_to(
                    (rec_dir / "research").resolve()
                )
            )
            self.assertFalse(drop.exists())
            self.assertFalse((repo / ".aw").exists())

            # Tracked repo refuses drop inside <AW_HOME>/projects/<pid>/inbox/
            tracked = self.root / "tracked_inbox_repo"
            _init_git_repo(tracked)
            (tracked / ".aw" / "config").mkdir(parents=True, exist_ok=True)
            (tracked / ".aw" / "config" / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "preset": "local-standard",
                        "delivery_mode": "tracked",
                        "records_backend": "repository",
                    }
                ),
                encoding="utf-8",
            )
            t_pid = project_context._derive_project_id(tracked)
            t_home_inbox = self.aw_home / "projects" / t_pid / "inbox"
            t_home_inbox.mkdir(parents=True, exist_ok=True)
            t_home_drop = t_home_inbox / "drop.md"
            t_home_drop.write_text("# Home drop\n", encoding="utf-8")
            plan_tr, err_tr = artifact_adopt.plan_adoption(
                repo_root=tracked, source=t_home_drop
            )
            self.assertIsNone(plan_tr)
            self.assertIsNotNone(err_tr)
            assert err_tr is not None
            self.assertIn(".aw/inbox/", err_tr)


@pytest.mark.core
class TestHomeSelfCommitSelectorsAndGitTargetRoot(unittest.TestCase):
    """Fast behavioral tests for IPD 15nar-jad44 on unversioned and local-git ~/.aw/ repos."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.fake_home = self.root / "fake_home"
        self.fake_home.mkdir()
        self.aw_home = self.root / "aw_home"
        self.aw_home.mkdir()
        project_context._RESOLVE_CTX_CACHE.clear()

    def tearDown(self) -> None:
        project_context._RESOLVE_CTX_CACHE.clear()
        self._tmp.cleanup()

    def _env(self) -> dict[str, str]:
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("AW_HOME", "AW_CONFIG_DIR", "XDG_CONFIG_HOME")
        }
        env["HOME"] = str(self.fake_home)
        env["AW_HOME"] = str(self.aw_home)
        env["XDG_CONFIG_HOME"] = str(self.fake_home / ".config")
        env["AW_CONFIG_DIR"] = str(self.fake_home / ".config" / "agent-workflows")
        return env

    def _provision_home_repo(self, name: str) -> tuple[Path, Path, Path]:
        repo = self.root / name
        _init_git_repo(repo)
        pid = project_context._derive_project_id(repo)
        proj_home = self.aw_home / "projects" / pid
        cfg_dir = proj_home / "config"
        rec_dir = proj_home / "records"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        (rec_dir / "plans" / "pending").mkdir(parents=True, exist_ok=True)
        (rec_dir / "meta").mkdir(parents=True, exist_ok=True)
        (cfg_dir / "project.json").write_text(
            json.dumps(
                {
                    "schema_version": 2,
                    "preset": Preset.COMPLETELY_CLEAN_TARGET.value,
                    "delivery_mode": DeliveryMode.CLEAN_DELTA.value,
                    "records_backend": RecordsBackend.HOME.value,
                }
            ),
            encoding="utf-8",
        )
        project_registry.register_or_update_project(
            str(repo), str(self.aw_home), project_id=pid
        )
        return repo, proj_home, rec_dir

    def test_unversioned_home_set_commit_and_yes_skip_cleanly_and_rewrite_citations(
        self,
    ) -> None:
        from agent_workflows import artifact_meta
        from tests.record_builder import RecordBuilder, assert_field

        with mock.patch.dict(os.environ, self._env(), clear=True):
            repo, _proj_home, rec_dir = self._provision_home_repo("home_self_commit")
            head_before = subprocess.run(
                ["git", "-C", str(repo), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()

            child_p = Path(
                RecordBuilder(repo).plan(
                    title="Home child plan",
                    author="tester",
                    when="2026-11-24",
                    set="hmset",
                    order=1,
                    slug="home-child",
                    id6="hmc101",
                    status="reviewed",
                    scope_paths="README.md",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="chore",
                    readiness="go-pending-approval",
                )
            )
            citing_p = Path(
                RecordBuilder(repo).plan(
                    title="Home citing plan",
                    author="tester",
                    when="2026-11-24",
                    set="hmset",
                    order=2,
                    slug="home-citing",
                    id6="hmc102",
                    status="draft",
                    scope_paths=f"README.md, .aw/records/plans/pending/{child_p.name}",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="chore",
                )
            )
            orch_p = Path(
                RecordBuilder(repo).plan(
                    plan_role="orchestrator",
                    title="Home orchestrator",
                    author="tester",
                    when="2026-11-24",
                    set="hmset",
                    order=0,
                    slug="home-orch",
                    id6="hmc100",
                    status="approved",
                    scope_paths="grandfathered",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="chore",
                    approval="2026-11-24, human: approved",
                    readiness="go-pending-approval",
                )
            )
            self.assertTrue(child_p.resolve().is_relative_to(rec_dir))
            self.assertTrue(citing_p.resolve().is_relative_to(rec_dir))
            self.assertTrue(orch_p.resolve().is_relative_to(rec_dir))

            out_buf, err_buf = io.StringIO(), io.StringIO()
            with (
                mock.patch(
                    "agent_workflows.git_commit_helper._is_interactive",
                    return_value=True,
                ),
                mock.patch(
                    "agent_workflows.git_commit_helper._prompt",
                    side_effect=AssertionError(
                        "prompt must not fire for unversioned ~/.aw/"
                    ),
                ),
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(err_buf),
            ):
                rc = cli.main(
                    [
                        "ipd",
                        "set",
                        "approved",
                        "hmc101",
                        "--by-human",
                        "--commit",
                        "--yes",
                        "--dir",
                        str(repo),
                    ]
                )
            self.assertEqual(rc, 0, out_buf.getvalue() + err_buf.getvalue())
            self.assertNotIn("warning: self-commit skipped", out_buf.getvalue())
            self.assertNotIn("warning: self-commit skipped", err_buf.getvalue())
            assert_field(child_p, "status", "approved")

            # Retire child with --rewrite-citations and --yes: unversioned orchestrator dirty-check
            # skips cleanly, orchestrator log gets retirement note, citations rewrite logically, and
            # target repo remains untouched.
            out2, err2 = io.StringIO(), io.StringIO()
            with (
                contextlib.redirect_stdout(out2),
                contextlib.redirect_stderr(err2),
            ):
                rc2 = cli.main(
                    [
                        "ipd",
                        "set",
                        "superseded",
                        "hmc101",
                        "--rewrite-citations",
                        "--commit",
                        "--yes",
                        "--dir",
                        str(repo),
                    ]
                )
            self.assertEqual(rc2, 0, out2.getvalue() + err2.getvalue())
            self.assertNotIn("warning: self-commit skipped", out2.getvalue())
            self.assertIn(
                "hmc101",
                (rec_dir / "meta" / "hmc100.jsonl").read_text(encoding="utf-8"),
            )
            st_citing = artifact_meta.read(
                "hmc102", project_context=artifact_meta.legacy_context(repo)
            )
            self.assertIn(
                f".aw/records/plans/superseded/{child_p.name}",
                st_citing.fields.get("scope_paths") or [],
            )
            head_after = subprocess.run(
                ["git", "-C", str(repo), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            self.assertEqual(head_after, head_before)
            self.assertFalse((repo / ".aw").exists())

    def test_home_records_relative_selectors_and_traversal_refusal(self) -> None:
        from agent_workflows import selectors, status_set
        from tests.record_builder import RecordBuilder

        with mock.patch.dict(os.environ, self._env(), clear=True):
            repo, _proj_home, rec_dir = self._provision_home_repo("home_selectors")
            plan_p = Path(
                RecordBuilder(repo).plan(
                    title="Home selector plan",
                    author="tester",
                    when="2026-11-24",
                    set="hmsel",
                    order=1,
                    slug="home-sel",
                    id6="hms101",
                    status="draft",
                    scope_paths="README.md",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="chore",
                )
            )
            outside_md = self.root / "outside_home.ipd.md"
            outside_md.write_text("# Outside\n", encoding="utf-8")
            esc_link = rec_dir / "plans" / "pending" / "esc_home.ipd.md"
            esc_link.symlink_to(outside_md)

            all_recs = status_set.inventory_all_artifacts(repo)
            for token in (
                f"plans/pending/{plan_p.name}",
                f"records/plans/pending/{plan_p.name}",
                f".aw/records/plans/pending/{plan_p.name}",
            ):
                res = selectors.resolve(repo, "plans", token)
                self.assertEqual(res.kind, selectors.MATCH_PATH, token)
                self.assertEqual(res.paths, [plan_p.resolve()], token)
                matched = status_set.match_selector(
                    token, all_recs, repo, scoped_type="plans"
                )
                self.assertEqual(
                    [r.path.resolve() for r in matched], [plan_p.resolve()], token
                )

            for bad in (
                "plans/pending/../../../../outside_home.ipd.md",
                "records/../../outside_home.ipd.md",
                "plans/pending/esc_home.ipd.md",
            ):
                self.assertEqual(selectors.resolve(repo, "plans", bad).paths, [], bad)
                self.assertEqual(
                    status_set.match_selector(bad, all_recs, repo, scoped_type="plans"),
                    [],
                    bad,
                )

    def test_home_local_git_target_root_and_self_commit(self) -> None:
        from agent_workflows import artifact_meta
        from tests.record_builder import RecordBuilder

        with mock.patch.dict(os.environ, self._env(), clear=True):
            repo, _proj_home, rec_dir = self._provision_home_repo("home_local_git")
            _init_git_repo(rec_dir)
            plan_p = Path(
                RecordBuilder(repo).plan(
                    title="Home local-git plan",
                    author="tester",
                    when="2026-11-24",
                    set="hmlgit",
                    order=1,
                    slug="home-lgit",
                    id6="hmg101",
                    status="approved",
                    scope_paths="README.md",
                    item_dependencies="none",
                    priority="medium",
                    work_kind="chore",
                    approval="2026-11-24, human: approved",
                    readiness="go-pending-approval",
                )
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(rec_dir),
                    "add",
                    "--",
                    f"plans/pending/{plan_p.name}",
                    "meta/hmg101.jsonl",
                ],
                check=True,
            )
            subprocess.run(
                ["git", "-C", str(rec_dir), "commit", "-q", "-m", "seed home git plan"],
                check=True,
            )

            self.assertEqual(
                artifact_meta._git_target_root(plan_p, repo).resolve(),
                rec_dir.resolve(),
            )

            rec_head_before = subprocess.run(
                ["git", "-C", str(rec_dir), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            target_head_before = subprocess.run(
                ["git", "-C", str(repo), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()

            out_buf, err_buf = io.StringIO(), io.StringIO()
            with (
                contextlib.redirect_stdout(out_buf),
                contextlib.redirect_stderr(err_buf),
            ):
                rc = cli.main(
                    [
                        "ipd",
                        "set",
                        "superseded",
                        "hmg101",
                        "--commit",
                        "--dir",
                        str(repo),
                    ]
                )
            self.assertEqual(rc, 0, out_buf.getvalue() + err_buf.getvalue())
            self.assertTrue((rec_dir / "plans" / "superseded" / plan_p.name).is_file())
            self.assertFalse(plan_p.exists())
            rec_head_after = subprocess.run(
                ["git", "-C", str(rec_dir), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            target_head_after = subprocess.run(
                ["git", "-C", str(repo), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            self.assertNotEqual(rec_head_after, rec_head_before)
            self.assertEqual(target_head_after, target_head_before)
            self.assertEqual(
                subprocess.run(
                    ["git", "-C", str(rec_dir), "status", "--porcelain"],
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.strip(),
                "",
            )


@pytest.mark.core
class TestHomeBackendIsolatedLanesAndBacklogClose(unittest.TestCase):
    """Behavioral tests for IPD 75yov-gej68 E-04 & E-03: AW_HOME / clean-delta lanes and backlog close."""

    def _provision_home_repo(
        self,
        td_path: Path,
        *,
        clean_delta: bool = False,
        init_records_git: bool = False,
    ) -> tuple[Path, Path, dict[str, str]]:
        from tests.test_companion_runner_integration import _make_env, _patched_env

        env = _make_env(td_path)
        repo = td_path / ("clean_delta_repo" if clean_delta else "home_repo")
        repo.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "-C", str(repo), "init", "-q"], env=env, check=True)
        subprocess.run(
            ["git", "-C", str(repo), "config", "user.email", "dev@example.com"],
            env=env,
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(repo), "config", "user.name", "Home Dev"],
            env=env,
            check=True,
        )
        (repo / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
        stage_files = ["app.py"]
        if not clean_delta:
            (repo / ".aw" / "config").mkdir(parents=True, exist_ok=True)
            (repo / ".aw" / ".gitignore").write_text(
                "/config/local.json\n/state/\n/records/\n", encoding="utf-8"
            )
            (repo / ".aw" / "config" / "project.json").write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "metadata_schema": 2,
                        "delivery_mode": "tracked",
                        "records_backend": "home",
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            stage_files.extend([".aw/.gitignore", ".aw/config/project.json"])
        subprocess.run(
            ["git", "-C", str(repo), "add", "-f", *stage_files], env=env, check=True
        )
        subprocess.run(
            ["git", "-C", str(repo), "commit", "-q", "-m", "initial target commit"],
            env=env,
            check=True,
        )

        with _patched_env(env):
            aw_home = Path(env["AW_HOME"])
            entry = project_registry.register_or_update_project(
                str(repo),
                str(aw_home),
                delivery_mode="clean-delta" if clean_delta else "tracked",
                records_backend="home",
            )
            if clean_delta:
                # Persist home-side project.json & local.json for clean-delta delivery mode
                home_cfg = aw_home / "projects" / entry.project_id / "config"
                home_cfg.mkdir(parents=True, exist_ok=True)
                (home_cfg / "project.json").write_text(
                    json.dumps(
                        {
                            "schema_version": 2,
                            "metadata_schema": 2,
                            "delivery_mode": "clean-delta",
                            "records_backend": "home",
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            project_context._RESOLVE_CTX_CACHE.clear()
            project_context._resolve_stored_physical_classes_cached.cache_clear()
            records_root = project_context.project_records_dir(repo)
            (records_root / "plans" / "pending").mkdir(parents=True, exist_ok=True)
            (records_root / "plans" / "executed").mkdir(parents=True, exist_ok=True)
            (records_root / "backlog" / "open").mkdir(parents=True, exist_ok=True)
            (records_root / "meta").mkdir(parents=True, exist_ok=True)

            if init_records_git:
                subprocess.run(
                    ["git", "-C", str(records_root), "init", "-q"], env=env, check=True
                )
                (records_root / "README.md").write_text(
                    "# Home records\n", encoding="utf-8"
                )
                subprocess.run(
                    ["git", "-C", str(records_root), "add", "README.md"],
                    env=env,
                    check=True,
                )
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(records_root),
                        "commit",
                        "-q",
                        "-m",
                        "init home git",
                    ],
                    env=env,
                    check=True,
                )

        return repo, records_root, env

    def test_home_unversioned_and_local_git_staging_prompt_purity_routing_and_merge_guard(
        self,
    ) -> None:
        from agent_workflows import lane_containment, runner_shared
        from agent_workflows.runners import agy as agy_runipd, oc as oc_runipd
        from tests.test_companion_runner_integration import (
            _add_lane_worktree,
            _patched_env,
            _write_sample_plan,
        )

        for init_git in (False, True):
            with self.subTest(home_local_git=init_git):
                with tempfile.TemporaryDirectory() as td:
                    td_path = Path(td).resolve()
                    repo, records_root, env = self._provision_home_repo(
                        td_path, clean_delta=False, init_records_git=init_git
                    )
                    with _patched_env(env):
                        plan_src = _write_sample_plan(
                            repo, id6="hml901", slug="awhm-lane"
                        )
                        if init_git:
                            subprocess.run(
                                [
                                    "git",
                                    "-C",
                                    str(records_root),
                                    "add",
                                    f"plans/pending/{plan_src.name}",
                                    "meta/hml901.jsonl",
                                ],
                                env=env,
                                check=True,
                            )
                            subprocess.run(
                                [
                                    "git",
                                    "-C",
                                    str(records_root),
                                    "commit",
                                    "-q",
                                    "-m",
                                    "seed hml901",
                                ],
                                env=env,
                                check=True,
                            )

                        wt, handle = _add_lane_worktree(repo, "hml901", env)
                        run_dir = records_root / "runs" / "run-home-lane"
                        run_dir.mkdir(parents=True, exist_ok=True)
                        item = {
                            "position": 1,
                            "id6": "hml901",
                            "setid": "cmpset",
                            "action": "execute",
                            "configured_file": f".aw/records/plans/pending/{plan_src.name}",
                            "attempts": [{"number": 1}],
                        }

                        # 1. Staging + R1 prompt purity on both oc and agy prompts
                        wp = lane_containment.project_worker_paths(
                            item=item,
                            run_id=run_dir.name,
                            run_dir=run_dir,
                            plan_path=plan_src,
                            lane_root=wt,
                            repo=repo,
                        )
                        self.assertEqual(
                            wp.prompt_plan,
                            f".aw/records/plans/pending/{plan_src.name}",
                        )
                        self.assertIsNotNone(
                            lane_containment.companion_staged_records_root(wt)
                        )
                        state = {
                            "run_id": run_dir.name,
                            "repo": str(repo),
                            "queue": [item],
                            "options": {},
                        }
                        for builder in (
                            oc_runipd.build_prompt,
                            agy_runipd.build_prompt,
                        ):
                            prompt_text = builder(
                                item,
                                state,
                                run_dir,
                                wt / wp.prompt_plan,
                                False,
                                lane_root=wt,
                            )
                            leaks = lane_containment.absolute_paths_outside_lane(
                                prompt_text, wt
                            )
                            self.assertEqual(leaks, [], leaks)

                        # 2. Routing writes and deletes back to ~/.aw/projects/<pid>/records
                        staged_p = wt / wp.prompt_plan
                        exec_p = (
                            wt
                            / ".aw"
                            / "records"
                            / "plans"
                            / "executed"
                            / plan_src.name
                        )
                        exec_p.parent.mkdir(parents=True, exist_ok=True)
                        staged_p.rename(exec_p)
                        exec_p.write_text(
                            exec_p.read_text(encoding="utf-8") + "\n<!-- routed -->\n",
                            encoding="utf-8",
                        )

                        ok_r, reason_r, _kind_r, sha_r, routed = (
                            runner_shared.route_companion_lane_records(
                                repo,
                                handle,
                                "hml901",
                                host_label="aw oc run",
                                run_id=run_dir.name,
                                action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
                                validate_review=False,
                            )
                        )
                        self.assertTrue(ok_r, reason_r)
                        self.assertTrue(
                            (
                                records_root / "plans" / "executed" / plan_src.name
                            ).is_file()
                        )
                        self.assertFalse(plan_src.exists())
                        if init_git:
                            self.assertIsNotNone(sha_r)
                            self.assertEqual(
                                subprocess.run(
                                    [
                                        "git",
                                        "-C",
                                        str(records_root),
                                        "status",
                                        "--porcelain",
                                    ],
                                    env=env,
                                    capture_output=True,
                                    text=True,
                                    check=True,
                                ).stdout.strip(),
                                "",
                            )
                        else:
                            self.assertIsNone(sha_r)
                        self.assertTrue(routed)

                        # 3. Fail-closed target-repo .aw/records/** merge guard refuses on BOTH hosts
                        wt_bad, handle_bad = _add_lane_worktree(repo, "hml902", env)
                        bad_rec = wt_bad / ".aw" / "records" / "leaked.md"
                        bad_rec.parent.mkdir(parents=True, exist_ok=True)
                        bad_rec.write_text(
                            "should not land on target main\n", encoding="utf-8"
                        )
                        subprocess.run(
                            [
                                "git",
                                "-C",
                                str(wt_bad),
                                "add",
                                "-f",
                                ".aw/records/leaked.md",
                            ],
                            env=env,
                            check=True,
                        )
                        subprocess.run(
                            [
                                "git",
                                "-C",
                                str(wt_bad),
                                "commit",
                                "-q",
                                "-m",
                                "leak records",
                            ],
                            env=env,
                            check=True,
                        )
                        for host_fn in (
                            oc_runipd.integrate_lane_branch,
                            agy_runipd.integrate_lane_branch,
                        ):
                            ok_m, reason_m, kind_m = host_fn(
                                repo,
                                handle_bad,
                                "hml902",
                                lambda _tree: (True, "ok"),
                            )
                            self.assertFalse(ok_m)
                            self.assertEqual(
                                kind_m, runner_shared.INTEGRATION_REFUSAL_CONFLICT
                            )
                            self.assertIn(".aw/records/leaked.md", reason_m)
                        self.assertFalse(
                            (repo / ".aw" / "records" / "leaked.md").exists()
                        )

    def test_home_non_isolated_backlog_close_unversioned_and_local_git(self) -> None:
        from agent_workflows.runners import oc as oc_runipd
        from tests.record_builder import RecordBuilder
        from tests.test_companion_runner_integration import (
            _patched_env,
        )

        for init_git in (False, True):
            with self.subTest(home_local_git=init_git):
                with tempfile.TemporaryDirectory() as td:
                    td_path = Path(td).resolve()
                    repo, records_root, env = self._provision_home_repo(
                        td_path, clean_delta=False, init_records_git=init_git
                    )
                    with _patched_env(env):
                        bkl_id = "hmb903"
                        pln_id = "hmp903"
                        bkl_path = Path(
                            RecordBuilder(repo).backlog(
                                title="AW_HOME backlog close",
                                id6=bkl_id,
                                slug="awhm-bkl",
                                status="graduated",
                                disposition="graduated",
                                when="2026-11-24",
                            )
                        )
                        pln_path = Path(
                            RecordBuilder(repo).plan(
                                title="AW_HOME carrier plan",
                                id6=pln_id,
                                set="cmpset",
                                order=1,
                                slug="awhm-carrier",
                                status="executed",
                                disposition="executed",
                                from_backlog=bkl_id,
                                when="2026-11-24",
                            )
                        )
                        if init_git:
                            subprocess.run(
                                [
                                    "git",
                                    "-C",
                                    str(records_root),
                                    "add",
                                    bkl_path.relative_to(records_root).as_posix(),
                                    f"meta/{bkl_id}.jsonl",
                                    pln_path.relative_to(records_root).as_posix(),
                                    f"meta/{pln_id}.jsonl",
                                ],
                                env=env,
                                check=True,
                            )
                            subprocess.run(
                                [
                                    "git",
                                    "-C",
                                    str(records_root),
                                    "commit",
                                    "-q",
                                    "-m",
                                    "seed home backlog",
                                ],
                                env=env,
                                check=True,
                            )

                        run_dir = records_root / "runs" / "run-home-bkl"
                        run_dir.mkdir(parents=True, exist_ok=True)
                        item = {
                            "position": 1,
                            "id6": pln_id,
                            "setid": "cmpset",
                            "from_backlog": bkl_id,
                            "last_plan_path": str(pln_path),
                            "configured_file": f".aw/records/plans/executed/{pln_path.name}",
                            "attempts": [],
                        }
                        state = {
                            "run_id": run_dir.name,
                            "repo": str(repo),
                            "queue": [item],
                        }
                        oc_runipd.process_backlog_close(
                            run_dir, state, item, lane_repo=None, lane_handle=None
                        )
                        bc = item.get("backlog_close") or {}
                        self.assertTrue(bc.get("closed"), bc)
                        self.assertNotIn("integrity", bc, bc)
                        self.assertTrue(
                            (
                                records_root / "backlog" / "done" / bkl_path.name
                            ).is_file()
                        )
                        self.assertFalse(bkl_path.exists())
                        if init_git:
                            self.assertIsNotNone(bc.get("commit"))
                            remaining_status = [
                                ln
                                for ln in subprocess.run(
                                    [
                                        "git",
                                        "-C",
                                        str(records_root),
                                        "status",
                                        "--porcelain",
                                    ],
                                    env=env,
                                    capture_output=True,
                                    text=True,
                                    check=True,
                                ).stdout.splitlines()
                                if ln.strip() and not ln.strip().endswith("runs/")
                            ]
                            self.assertEqual(remaining_status, [], remaining_status)
                        else:
                            self.assertIsNone(bc.get("commit"))

    def test_clean_delta_lane_teardown_clean_when_routed_and_preserved_when_unrouted(
        self,
    ) -> None:
        from agent_workflows import lane_containment, runner_shared
        from tests.test_companion_runner_integration import (
            _add_lane_worktree,
            _patched_env,
            _write_sample_plan,
        )

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td).resolve()
            repo, records_root, env = self._provision_home_repo(
                td_path, clean_delta=True, init_records_git=False
            )
            with _patched_env(env):
                # Clean-delta target repo has NO .aw/.gitignore at all
                self.assertFalse((repo / ".aw").exists())
                plan_src = _write_sample_plan(repo, id6="cd904a", slug="clean-delta-td")
                wt, handle = _add_lane_worktree(repo, "cd904a", env)
                staged = lane_containment.stage_companion_lane_artifact(
                    wt, plan_src, records_root
                )
                self.assertIsNone(lane_containment.latest_lane_input_revision(wt))
                run_dir = records_root / "runs" / "run-cd-td"
                run_dir.mkdir(parents=True, exist_ok=True)
                item = {"position": 1, "id6": "cd904a"}

                # Clean when staged files match baseline digests
                inv1 = lane_containment.inventory_lane(
                    lane_root=wt, run_dir=run_dir, item=item, branch=handle.branch
                )
                self.assertTrue(inv1.classified, inv1.as_dict())

                # Modified unrouted staged file -> preserved (R5.5)
                staged.write_text(
                    staged.read_text(encoding="utf-8") + "\n<!-- unrouted -->\n",
                    encoding="utf-8",
                )
                inv2 = lane_containment.inventory_lane(
                    lane_root=wt, run_dir=run_dir, item=item, branch=handle.branch
                )
                self.assertFalse(inv2.classified, inv2.as_dict())
                self.assertIn(
                    f".aw/records/plans/pending/{plan_src.name}",
                    inv2.unknown_untracked,
                )

                # Routed back to ~/.aw/ -> baseline refreshed -> clean teardown
                ok_r, reason_r, _k, _sha, _routed = (
                    runner_shared.route_companion_lane_records(
                        repo,
                        handle,
                        "cd904a",
                        host_label="aw agy run",
                        run_id=run_dir.name,
                        action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
                        validate_review=False,
                    )
                )
                self.assertTrue(ok_r, reason_r)
                inv3 = lane_containment.inventory_lane(
                    lane_root=wt, run_dir=run_dir, item=item, branch=handle.branch
                )
                self.assertTrue(inv3.classified, inv3.as_dict())

    def test_home_and_clean_delta_execute_lanes_stage_scope_paths_route_edits_and_exclude_git_and_runs(
        self,
    ) -> None:
        from agent_workflows import lane_containment, runner_shared, worktree_lease
        from agent_workflows.runners import oc as oc_runipd
        from tests.record_builder import RecordBuilder
        from tests.test_companion_runner_integration import (
            _git_head,
            _passing_validation_runner,
            _patched_env,
        )

        cases = [
            ("awhm_local_git", False, True),
            ("clean_delta_unversioned", True, False),
        ]
        for label, clean_delta, init_git in cases:
            with self.subTest(mode=label):
                with tempfile.TemporaryDirectory() as td:
                    td_path = Path(td).resolve()
                    repo, records_root, env = self._provision_home_repo(
                        td_path,
                        clean_delta=clean_delta,
                        init_records_git=init_git,
                    )
                    with _patched_env(env):
                        # Seed an existing executed plan plus an unrequested runs/ noise file
                        exec_src = Path(
                            RecordBuilder(repo).plan(
                                title="Prior executed AW_HOME plan",
                                id6="hmex01",
                                set="hmset",
                                order=1,
                                slug="prior-executed",
                                when="2026-11-21",
                                status="executed",
                                disposition="executed",
                                scope_paths="app.py",
                                history=["- 2026-11-21 executed (test): done."],
                            )
                        )
                        noise_run_file = (
                            records_root / "runs" / "run-existing-noise" / "state.json"
                        )
                        noise_run_file.parent.mkdir(parents=True, exist_ok=True)
                        noise_run_file.write_text('{"noise": true}\n', encoding="utf-8")

                        active_src = Path(
                            RecordBuilder(repo).plan(
                                title="AW_HOME execute scope staging",
                                id6="hmex02",
                                set="hmset",
                                order=2,
                                slug="scope-staging",
                                when="2026-11-24",
                                status="approved",
                                disposition="pending",
                                readiness="go-pending-approval",
                                approval="2026-11-24, human: approved",
                                scope_paths=(
                                    "app.py, "
                                    ".aw/records/plans/**/20261121-hmset-01-hmex01-*.ipd.md, "
                                    ".aw/records/**"
                                ),
                                highest_e_allocated="01",
                                history=[
                                    "- 2026-11-24 /plan-review (test): APPROVED",
                                    "- 2026-11-24 approved (test): approved.",
                                ],
                            )
                        )
                        if init_git:
                            subprocess.run(
                                [
                                    "git",
                                    "-C",
                                    str(records_root),
                                    "add",
                                    exec_src.relative_to(records_root).as_posix(),
                                    "meta/hmex01.jsonl",
                                    active_src.relative_to(records_root).as_posix(),
                                    "meta/hmex02.jsonl",
                                ],
                                env=env,
                                check=True,
                            )
                            subprocess.run(
                                [
                                    "git",
                                    "-C",
                                    str(records_root),
                                    "commit",
                                    "-q",
                                    "-m",
                                    "seed awhm scope plans",
                                ],
                                env=env,
                                check=True,
                            )
                            home_head_before = _git_head(records_root, env)
                        else:
                            home_head_before = None

                        main_head_before = _git_head(repo, env)
                        run_dir = td_path / f"run-{label}"
                        run_dir.mkdir(parents=True, exist_ok=True)
                        item: dict[str, Any] = {
                            "position": 1,
                            "id6": "hmex02",
                            "setid": "hmset",
                            "action": "execute",
                            "artifact_type": "ipd",
                            "configured_file": f".aw/records/plans/pending/{active_src.name}",
                            "status": "queued",
                            "attempts": [],
                        }
                        state: dict[str, Any] = {
                            "run_id": run_dir.name,
                            "repo": str(repo),
                            "queue": [item],
                            "options": {
                                "isolate_worktree": True,
                                "self_finalize": True,
                                "validate": False,
                                "keep_worktrees": True,
                            },
                        }
                        observed: dict[str, Any] = {}
                        note_line = f"- 2026-12-09 note (hmex02-{label}): routed from awhm lane."

                        def _fake_spawn_home(
                            prompt_path: Path,
                            work_dir: Path | None,
                            _tracker: Any,
                            _plan_path: Path,
                            attempt_no: int,
                            _session_id: str | None,
                            _use_continue: bool,
                        ) -> tuple[int, str | None, Path, list[str]]:
                            assert work_dir is not None
                            wt = Path(work_dir)
                            prompt_text = Path(prompt_path).read_text(encoding="utf-8")
                            observed["outside"] = (
                                lane_containment.absolute_paths_outside_lane(
                                    prompt_text, wt
                                )
                            )
                            staged_exec = (
                                wt
                                / ".aw"
                                / "records"
                                / "plans"
                                / "executed"
                                / exec_src.name
                            )
                            baseline = lane_containment.read_companion_staged_baseline(
                                wt
                            )
                            observed["staged_exec_exists"] = (
                                staged_exec.is_file() and not staged_exec.is_symlink()
                            )
                            observed["baseline_has_exec"] = (
                                baseline.get(f"plans/executed/{exec_src.name}")
                                == lane_containment._sha256_file(staged_exec)
                                if staged_exec.is_file()
                                else False
                            )
                            observed["git_staged"] = (
                                wt / ".aw" / "records" / ".git"
                            ).exists()
                            observed["runs_staged"] = (
                                wt / ".aw" / "records" / "runs"
                            ).exists()

                            # Worker edits staged executed plan and commits target code change
                            staged_exec.write_text(
                                staged_exec.read_text(encoding="utf-8")
                                + f"\n## Workflow history\n\n{note_line}\n",
                                encoding="utf-8",
                            )
                            (wt / "app.py").write_text("VALUE = 99\n", encoding="utf-8")
                            subprocess.run(
                                ["git", "-C", str(wt), "add", "--", "app.py"],
                                env=env,
                                check=True,
                                capture_output=True,
                            )
                            subprocess.run(
                                [
                                    "git",
                                    "-C",
                                    str(wt),
                                    "commit",
                                    "-m",
                                    "work(hmex02): update app.py",
                                ],
                                env=env,
                                check=True,
                                capture_output=True,
                            )

                            sub_root = lane_containment.lane_submission_root(
                                wt, run_dir.name, item, attempt=attempt_no
                            )
                            out_p = (
                                sub_root
                                / "outcomes"
                                / f"{lane_containment.item_slug(item)}.json"
                            )
                            out_p.parent.mkdir(parents=True, exist_ok=True)
                            lane_head = _git_head(wt, env)
                            out_p.write_text(
                                json.dumps(
                                    {
                                        "schema_version": 1,
                                        "run_id": run_dir.name,
                                        "position": 1,
                                        "id6": "hmex02",
                                        "setid": "hmset",
                                        "disposition": "partial",
                                        "summary": "Updated app.py and staged AW_HOME record.",
                                        "starting_head": main_head_before,
                                        "ending_head": lane_head,
                                        "commits": [lane_head],
                                        "files_changed": ["app.py"],
                                        "tests": [],
                                        "decision_ids": [],
                                        "deferred_question_ids": [],
                                        "incomplete_requirements": [],
                                        "defect_report": {
                                            "state": "none-found",
                                            "findings": [],
                                        },
                                        "partial_work_location": None,
                                        "recommended_next_action": "integrate",
                                        "pushed": False,
                                    },
                                    indent=2,
                                )
                                + "\n",
                                encoding="utf-8",
                            )
                            log_p = run_dir / "hmex02.log"
                            log_p.write_text("done\n", encoding="utf-8")
                            return 0, f"sess-{label}", log_p, ["fake-host"]

                        runner_shared.execute_item_core(
                            run_dir,
                            state,
                            item,
                            recovery=False,
                            host_labels=runner_shared.OC_HOST_LABELS,
                            spawn_executor=_fake_spawn_home,
                            spawn_verifier=_fake_spawn_home,
                            raw_launcher=lambda *_a, **_kw: (
                                0,
                                None,
                                run_dir / "raw.log",
                                [],
                            ),
                            run_suite_check=lambda _p, _l: None,
                            process_backlog_close=lambda *_a, **_kw: None,
                            driver_module=oc_runipd,
                        )

                        self.assertEqual(observed.get("outside"), [])
                        self.assertTrue(observed.get("staged_exec_exists"))
                        self.assertTrue(observed.get("baseline_has_exec"))
                        self.assertFalse(observed.get("git_staged"))
                        self.assertFalse(observed.get("runs_staged"))

                        last_attempt = item["attempts"][-1]
                        wt = Path(last_attempt["worktree"])
                        handle = worktree_lease.WorktreeHandle(
                            lane_id=str(last_attempt["worktree_lane_id"]),
                            path=wt,
                            branch=str(last_attempt["worktree_branch"]),
                            base_commit=str(last_attempt["worktree_base"]),
                        )
                        ok, reason, kind = oc_runipd.integrate_lane_branch(
                            repo, handle, "hmex02", _passing_validation_runner
                        )
                        self.assertTrue(ok, reason)
                        self.assertEqual(kind, "integrated")

                        # Target repo got app.py and never received .aw/records/
                        self.assertEqual(
                            (repo / "app.py").read_text(encoding="utf-8"),
                            "VALUE = 99\n",
                        )
                        self.assertFalse((repo / ".aw" / "records").exists())
                        target_tree = subprocess.run(
                            [
                                "git",
                                "-C",
                                str(repo),
                                "ls-tree",
                                "-r",
                                "--name-only",
                                "HEAD",
                            ],
                            env=env,
                            capture_output=True,
                            text=True,
                            check=True,
                        ).stdout.splitlines()
                        self.assertFalse(
                            any(
                                p == ".aw/records" or p.startswith(".aw/records/")
                                for p in target_tree
                            ),
                            target_tree,
                        )

                        # Home records root received the routed edit (and committed when local-git)
                        self.assertIn(note_line, exec_src.read_text(encoding="utf-8"))
                        if init_git:
                            self.assertNotEqual(
                                _git_head(records_root, env), home_head_before
                            )
                            home_files = [
                                p
                                for p in subprocess.run(
                                    [
                                        "git",
                                        "-C",
                                        str(records_root),
                                        "show",
                                        "--name-only",
                                        "--format=",
                                        "HEAD",
                                    ],
                                    env=env,
                                    capture_output=True,
                                    text=True,
                                    check=True,
                                ).stdout.splitlines()
                                if p.strip()
                            ]
                            self.assertIn(f"plans/executed/{exec_src.name}", home_files)

                        # Teardown inventory clean after routing
                        inv = lane_containment.inventory_lane(
                            lane_root=wt,
                            run_dir=run_dir,
                            item=item,
                            branch=handle.branch,
                        )
                        self.assertTrue(inv.classified, inv.as_dict())


if __name__ == "__main__":
    unittest.main()
