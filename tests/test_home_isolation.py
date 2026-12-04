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
            if k not in ("AW_HOME", "AW_CONFIG_DIR", "XDG_CONFIG_HOME")
        }
        env["HOME"] = str(self.fake_home)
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
            with contextlib.redirect_stdout(out_empty), contextlib.redirect_stderr(
                err_empty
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
    """Behavioral tests for 7gverp E-01: _clean_delta_home_trees non-hijack, partial recovery, external lane migration, and --diff."""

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


if __name__ == "__main__":
    unittest.main()
