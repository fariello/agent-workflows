"""Companion-pair execution tests for placement switch (IPD 60vuf-gew81 / Set cmpreloc).

Comprehensive test coverage for companion placement switches:
- Case (0): default execute_placement_switch for pair (a) completes.
- Case (1): happy paths for representative pairs (a), (b), (c), (d).
- Case (2): resume across all fault points for pairs (a) and (c).
- Case (3): rollback pre-sources-removed across all fault points for pairs (a) and (d).
- Case (4): companion-dirty blocker cleanly refuses with nothing written.
- Case (5): conflicting companion_identity.json refuses naming companion-preflight.
"""

from __future__ import annotations

import atexit
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Dict, Optional

import pytest

from agent_workflows.install_wizard import ProjectPolicy, get_preset_defaults
from agent_workflows.placement_switch import (
    PlacementSwitchError,
    _calc_file_meta,
    _canonical_path,
    _derive_project_id,
    checkout_main_root,
    execute_placement_switch,
    execute_records_root_switch,
    placement_switch_status,
    resume_placement_switch,
    rollback_placement_switch,
)
from agent_workflows.project_context import (
    project_config_dir,
    resolve_project_context,
)
from agent_workflows.project_schema import Preset

pytestmark = pytest.mark.slow

COMP = Preset.PUBLIC_TARGET_PRIVATE_COMPANION.value
PRIV = Preset.PRIVATE_TARGET.value
LOCAL = Preset.LOCAL_ONLY.value
CLEAN = Preset.COMPLETELY_CLEAN_TARGET.value

REPO_ROOT = str(Path(__file__).resolve().parent.parent)
RECORD_REL = "backlog/open/x.backlog.md"
RUNS_REL = "runs/r1/state.json"


def _take_tree_snapshot(root: Path) -> dict[str, str]:
    """Capture relative path -> sha256 for all files outside .git directories."""
    snap: dict[str, str] = {}
    if not root.exists():
        return snap
    for p in sorted(root.rglob("*")):
        if ".git" in p.parts:
            continue
        if p.is_file():
            sha, _, _ = _calc_file_meta(p)
            snap[p.relative_to(root).as_posix()] = sha or ""
    return snap


def _git_status(cwd: Path, env: dict[str, str]) -> str:
    res = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout


def _git_diff_cached(cwd: Path, env: dict[str, str]) -> str:
    res = subprocess.run(
        ["git", "diff", "--cached"],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout


def _rev_count(cwd: Path, env: dict[str, str]) -> str:
    res = subprocess.run(
        ["git", "rev-list", "--count", "HEAD"],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        res_all = subprocess.run(
            ["git", "rev-list", "--all", "--count"],
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
        )
        if res_all.returncode == 0:
            return res_all.stdout.strip()
        return "0"
    return res.stdout.strip()


class _Scratch:
    """One scratch world: HOME, AW_HOME, XDG_CONFIG_HOME, a target repo, an optional companion."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.aw_home = root / "aw_home"
        self.aw_home.mkdir(parents=True, exist_ok=True)
        (root / "xdg").mkdir(parents=True, exist_ok=True)
        self.repo = root / "repo"
        self.companion: Optional[Path] = None
        self.env: Dict[str, str] = dict(
            os.environ,
            PYTHONPATH=f"{REPO_ROOT}:{os.environ.get('PYTHONPATH', '')}",
            AW_NO_REEXEC="1",
            HOME=str(root),
            AW_HOME=str(self.aw_home),
            XDG_CONFIG_HOME=str(root / "xdg"),
            GIT_AUTHOR_NAME="Test User",
            GIT_AUTHOR_EMAIL="test@example.com",
            GIT_COMMITTER_NAME="Test User",
            GIT_COMMITTER_EMAIL="test@example.com",
            GIT_OPTIONAL_LOCKS="0",
        )

    def git(self, cwd: Path, *args: str, check: bool = True) -> str:
        res = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            env=self.env,
            capture_output=True,
            text=True,
        )
        if check and res.returncode != 0:
            raise AssertionError(
                f"git {args} in {cwd} failed: {res.stdout}\n{res.stderr}"
            )
        return res.stdout

    def rev_count(self, cwd: Path) -> str:
        return _rev_count(cwd, self.env)

    def init_repo(self, path: Path) -> None:
        from tests.support import clone_template_git_repo

        clone_template_git_repo(path, with_commit=True)

    def install(self, preset: str, companion: Optional[Path] = None) -> None:
        from tests.repo_template import (
            copy_installed_companion_world,
            copy_installed_local_only_world,
            copy_installed_template_repo,
        )
        from tests.support import run_cli_inproc

        if preset == PRIV:
            copy_installed_template_repo(self.repo, preset=PRIV)
            return
        if preset in (LOCAL, CLEAN):
            copy_installed_local_only_world(self.repo, self.aw_home, preset=preset)
            return
        if preset == COMP:
            self.companion = companion or (self.root / "comp")
            copy_installed_companion_world(self.repo, self.companion, preset=COMP)
            return

        self.init_repo(self.repo)
        argv = [
            "install",
            str(self.repo),
            "--preset",
            preset,
            "-y",
            "--no-interactive",
        ]
        if preset == COMP:
            self.companion = companion or (self.root / "comp")
            argv += ["--companion-dir", str(self.companion)]
        res = run_cli_inproc(argv, env_overrides=self.env)
        if res.returncode != 0:
            raise AssertionError(f"installer failed: {res.stdout}\n{res.stderr}")

    def commit_companion(self, message: str = "companion") -> None:
        assert self.companion is not None
        self.git(self.companion, "add", "-A")
        self.git(self.companion, "commit", "-q", "-m", message)

    def derive_project_id(self) -> str:
        anchor = self.repo
        try:
            if (self.repo / ".git").exists():
                anchor = checkout_main_root(self.repo) or self.repo
        except (OSError, RuntimeError):
            anchor = self.repo
        return _derive_project_id(_canonical_path(anchor))

    def project_json_path(self, preset: str) -> Path:
        if preset in (PRIV, COMP):
            return self.repo / ".aw" / "config" / "project.json"
        pid = self.derive_project_id()
        return self.aw_home / "projects" / pid / "config" / "project.json"

    def customize_project_json(self, preset: str, *, commit: bool = True) -> None:
        proj_p = self.project_json_path(preset)
        data = json.loads(proj_p.read_text(encoding="utf-8"))
        data.setdefault("cutovers", {})["spec_id6"] = "2020-01-01"
        data["setids"] = {"warn_length": 10}
        proj_p.write_text(json.dumps(data, indent=2), encoding="utf-8")
        if commit and preset in (PRIV, COMP):
            self.git(self.repo, "add", "--", str(proj_p))
            self.git(self.repo, "commit", "-q", "-m", "customize project.json")

    def records_root(self, preset: str) -> Path:
        if preset == COMP:
            assert self.companion is not None
            return self.companion / "records"
        if preset == PRIV:
            return self.repo / ".aw" / "records"
        pid = self.derive_project_id()
        return self.aw_home / "projects" / pid / "records"

    def add_user_record(self, preset: str, *, commit: bool = True) -> Path:
        rec = self.records_root(preset) / RECORD_REL
        rec.parent.mkdir(parents=True, exist_ok=True)
        rec.write_text("# Backlog item x\n", encoding="utf-8")
        if commit:
            if preset == COMP:
                self.commit_companion("add user record")
            elif preset == PRIV:
                self.git(self.repo, "add", "--", str(rec))
                self.git(self.repo, "commit", "-q", "-m", "add user record")
        return rec

    def setup_seeded_priv(self, *, with_runs: bool = True) -> None:
        """Clone a worker-cached customized private-target repo and rebind project_id."""
        from tests.repo_template import _GIT_TRANSIENT_IGNORE, _rebind_text_file

        tpl_repo, tpl_pid = _get_seeded_priv_template()
        dest_repo = self.repo.resolve()
        dest_repo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            tpl_repo,
            dest_repo,
            symlinks=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )
        new_pid = _derive_project_id(_canonical_path(dest_repo))
        repls = [
            (str(tpl_repo.resolve()), str(dest_repo)),
            (_canonical_path(tpl_repo), _canonical_path(dest_repo)),
            (tpl_pid, new_pid),
        ]
        for rel in (
            Path(".aw/config/local.json"),
            Path(".aw/state/durable/install.json"),
            Path(".aw/state/durable/history/installs.jsonl"),
        ):
            _rebind_text_file(dest_repo / rel, repls)
        if with_runs:
            self.add_runs_file(PRIV)

    def setup_seeded_comp(
        self, companion: Optional[Path] = None, *, with_runs: bool = True
    ) -> None:
        """Clone a worker-cached customized companion world, rebind ids/paths, and commit identity."""
        from tests.repo_template import _GIT_TRANSIENT_IGNORE, _rebind_text_file

        tpl_repo, tpl_comp, tpl_pid = _get_seeded_comp_template()
        self.companion = companion or (self.root / "comp")
        dest_repo = self.repo.resolve()
        dest_comp = self.companion.resolve()
        dest_repo.parent.mkdir(parents=True, exist_ok=True)
        dest_comp.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            tpl_repo,
            dest_repo,
            symlinks=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )
        shutil.copytree(
            tpl_comp,
            dest_comp,
            symlinks=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )
        new_pid = _derive_project_id(_canonical_path(dest_repo))
        repls = [
            (str(tpl_comp.resolve()), str(dest_comp)),
            (_canonical_path(tpl_comp), _canonical_path(dest_comp)),
            (str(tpl_repo.resolve()), str(dest_repo)),
            (_canonical_path(tpl_repo), _canonical_path(dest_repo)),
            (tpl_pid, new_pid),
        ]
        for rel in (
            Path(".aw/config/local.json"),
            Path(".aw/state/durable/companion_attachment.json"),
            Path(".aw/state/durable/install.json"),
            Path(".aw/state/durable/history/installs.jsonl"),
        ):
            _rebind_text_file(dest_repo / rel, repls)
        _rebind_text_file(dest_comp / ".aw" / "companion_identity.json", repls)
        self.git(dest_comp, "add", "--", ".aw/companion_identity.json")
        self.git(dest_comp, "commit", "-q", "--amend", "--no-edit")
        if with_runs:
            self.add_runs_file(COMP)

    def setup_seeded_local(self, *, with_runs: bool = True) -> None:
        """Clone a worker-cached customized local-only world and rebind paths/project_id."""
        from tests.repo_template import _GIT_TRANSIENT_IGNORE, _rebind_text_file

        tpl_repo, tpl_aw_home, tpl_pid = _get_seeded_local_template()
        dest_repo = self.repo.resolve()
        aw_home_path = self.aw_home.resolve()
        dest_repo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            tpl_repo,
            dest_repo,
            symlinks=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )
        new_pid = _derive_project_id(_canonical_path(dest_repo))
        tpl_proj_dir = tpl_aw_home / "projects" / tpl_pid
        new_proj_dir = aw_home_path / "projects" / new_pid
        new_proj_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(tpl_proj_dir, new_proj_dir, symlinks=True, dirs_exist_ok=True)

        repls = [
            (str(tpl_repo.resolve()), str(dest_repo)),
            (_canonical_path(tpl_repo), _canonical_path(dest_repo)),
            (str(tpl_aw_home.resolve()), str(aw_home_path)),
            (_canonical_path(tpl_aw_home), _canonical_path(aw_home_path)),
            (tpl_pid, new_pid),
        ]
        for rel in (
            Path("config/local.json"),
            Path("state/durable/install.json"),
            Path("state/durable/history/installs.jsonl"),
        ):
            _rebind_text_file(new_proj_dir / rel, repls)
        if with_runs:
            self.add_runs_file(LOCAL)

    def add_runs_file(self, preset: str) -> Path:
        runs_f = self.records_root(preset) / RUNS_REL
        runs_f.parent.mkdir(parents=True, exist_ok=True)
        runs_f.write_text('{"state": "ok"}\n', encoding="utf-8")
        return runs_f

    def policy(
        self, preset: str, companion_dir: Optional[Path] = None
    ) -> ProjectPolicy:
        pls, gps, dm, rb, ds = get_preset_defaults(preset)
        return ProjectPolicy(
            preset=preset,
            role="target",
            delivery_mode=dm,
            records_backend=rb,
            durability_state=ds,
            aw_home=str(self.aw_home),
            companion_dir=str(companion_dir) if companion_dir is not None else None,
        )


_SEEDED_PRIV_TEMPLATE: Optional[tuple[Path, str]] = None
_SEEDED_COMP_TEMPLATE: Optional[tuple[Path, Path, str]] = None
_SEEDED_LOCAL_TEMPLATE: Optional[tuple[Path, Path, str]] = None


def _get_seeded_priv_template() -> tuple[Path, str]:
    """Build one per-worker customized private-target repo with one combined setup commit."""
    global _SEEDED_PRIV_TEMPLATE
    if _SEEDED_PRIV_TEMPLATE is not None and _SEEDED_PRIV_TEMPLATE[0].is_dir():
        return _SEEDED_PRIV_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-placement-priv-seed-"))
    atexit.register(shutil.rmtree, str(tmp_root), ignore_errors=True)
    seed = _Scratch(tmp_root)
    seed.install(PRIV)
    seed.customize_project_json(PRIV, commit=False)
    rec = seed.add_user_record(PRIV, commit=False)
    seed.git(seed.repo, "add", "--", str(seed.project_json_path(PRIV)), str(rec))
    seed.git(
        seed.repo, "commit", "-q", "-m", "customize project.json and add user record"
    )
    tpl_pid = _derive_project_id(_canonical_path(seed.repo))
    _SEEDED_PRIV_TEMPLATE = (seed.repo, tpl_pid)
    return _SEEDED_PRIV_TEMPLATE


def _get_seeded_comp_template() -> tuple[Path, Path, str]:
    """Build one per-worker customized companion world (target and companion records pre-committed)."""
    global _SEEDED_COMP_TEMPLATE
    if (
        _SEEDED_COMP_TEMPLATE is not None
        and _SEEDED_COMP_TEMPLATE[0].is_dir()
        and _SEEDED_COMP_TEMPLATE[1].is_dir()
    ):
        return _SEEDED_COMP_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-placement-comp-seed-"))
    atexit.register(shutil.rmtree, str(tmp_root), ignore_errors=True)
    seed = _Scratch(tmp_root)
    seed.install(COMP)
    assert seed.companion is not None
    seed.customize_project_json(COMP)
    seed.add_user_record(COMP, commit=False)
    comp_gi = seed.companion / ".gitignore"
    gi_content = comp_gi.read_text(encoding="utf-8") if comp_gi.exists() else ""
    if "records/runs/" not in gi_content:
        comp_gi.write_text(gi_content + "\nrecords/runs/\n", encoding="utf-8")
    seed.commit_companion("seed companion")
    tpl_pid = _derive_project_id(_canonical_path(seed.repo))
    _SEEDED_COMP_TEMPLATE = (seed.repo, seed.companion, tpl_pid)
    return _SEEDED_COMP_TEMPLATE


def _get_seeded_local_template() -> tuple[Path, Path, str]:
    """Build one per-worker customized local-only world ``(repo, aw_home, tpl_pid)``."""
    global _SEEDED_LOCAL_TEMPLATE
    if (
        _SEEDED_LOCAL_TEMPLATE is not None
        and _SEEDED_LOCAL_TEMPLATE[0].is_dir()
        and _SEEDED_LOCAL_TEMPLATE[1].is_dir()
    ):
        return _SEEDED_LOCAL_TEMPLATE

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-placement-local-seed-"))
    atexit.register(shutil.rmtree, str(tmp_root), ignore_errors=True)
    seed = _Scratch(tmp_root)
    seed.install(LOCAL)
    seed.customize_project_json(LOCAL)
    seed.add_user_record(LOCAL)
    tpl_pid = _derive_project_id(_canonical_path(seed.repo))
    _SEEDED_LOCAL_TEMPLATE = (seed.repo, seed.aw_home, tpl_pid)
    return _SEEDED_LOCAL_TEMPLATE


class TestPlacementSwitchCompanionExecute(unittest.TestCase):
    """Behavioral tests for companion placement switch execution, resume, and rollback."""

    def test_case_0_default_execute_pair_a_completes(self) -> None:
        """Case (0): default execute_placement_switch for pair (a) completes without extra opt-in."""
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.setup_seeded_priv(with_runs=False)
            comp = s.root / "comp"
            pol = s.policy(COMP, companion_dir=comp)

            result = execute_placement_switch(s.repo, pol, aw_home=s.aw_home)
            self.assertEqual(result.from_preset, PRIV)
            self.assertEqual(result.to_preset, COMP)
            self.assertTrue(comp.exists())
            self.assertTrue(result.receipt_path.exists())

    def test_case_1_happy_path_pair_a(self) -> None:
        """Case (1)(a): private-target -> companion with nonexistent companion path."""
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.setup_seeded_priv(with_runs=True)
            comp = s.root / "comp"
            self.assertFalse(comp.exists())
            pol = s.policy(COMP, companion_dir=comp)

            rev_target_before = s.rev_count(s.repo)

            result = execute_placement_switch(s.repo, pol, aw_home=s.aw_home)

            # 1. Exactly one project.json for the project
            all_projs = (
                list(s.repo.rglob("project.json"))
                + list(s.aw_home.rglob("project.json"))
                + list(comp.rglob("project.json"))
            )
            self.assertEqual(len(all_projs), 1, f"Found project.json: {all_projs}")
            self.assertEqual(
                all_projs[0].resolve(),
                (s.repo / ".aw" / "config" / "project.json").resolve(),
            )

            # 2. project_config_dir and resolve_project_context
            pcd = project_config_dir(s.repo, aw_home=s.aw_home)
            self.assertEqual(pcd.resolve(), (s.repo / ".aw" / "config").resolve())
            ctx = resolve_project_context(
                target_repo=str(s.repo), aw_home=str(s.aw_home)
            )
            self.assertEqual(ctx.preset, COMP)
            self.assertEqual(
                Path(ctx.physical_classes["records"]).resolve(),
                (comp / "records").resolve(),
            )

            # 3. Customized keys preserved
            proj_data = json.loads(all_projs[0].read_text(encoding="utf-8"))
            self.assertEqual(
                proj_data.get("cutovers", {}).get("spec_id6"), "2020-01-01"
            )
            self.assertEqual(proj_data.get("setids", {}).get("warn_length"), 10)

            # 4. x.backlog.md byte-identical at destination and staged A in destination repo
            dest_rec = comp / "records" / RECORD_REL
            self.assertTrue(dest_rec.is_file())
            self.assertEqual(dest_rec.read_text(encoding="utf-8"), "# Backlog item x\n")
            comp_diff = s.git(comp, "diff", "--cached", "--name-status")
            self.assertIn(f"A\trecords/{RECORD_REL}", comp_diff)

            # 5. Source removal staged D in source repo
            target_diff = s.git(s.repo, "diff", "--cached", "--name-status")
            self.assertIn(f"D\t.aw/records/{RECORD_REL}", target_diff)

            # 6. git rev-list --count HEAD unchanged in BOTH repositories
            self.assertEqual(s.rev_count(s.repo), rev_target_before)
            self.assertEqual(s.rev_count(comp), "0")

            # 7. records/runs/r1/state.json present at destination and NOT staged
            dest_runs = comp / "records" / RUNS_REL
            self.assertTrue(dest_runs.is_file())
            comp_staged_names = s.git(
                comp, "diff", "--cached", "--name-only"
            ).splitlines()
            self.assertNotIn(f"records/{RUNS_REL}", comp_staged_names)

            # 8. companion identity present with project_id and NOT in diff --cached
            comp_id_file = comp / ".aw" / "companion_identity.json"
            self.assertTrue(comp_id_file.is_file())
            comp_id_data = json.loads(comp_id_file.read_text(encoding="utf-8"))
            self.assertEqual(comp_id_data.get("project_id"), s.derive_project_id())
            self.assertNotIn(".aw/companion_identity.json", comp_staged_names)

            # 9. companion_attachment.json present
            attach_file = (
                s.repo / ".aw" / "state" / "durable" / "companion_attachment.json"
            )
            self.assertTrue(attach_file.is_file())

            # 10. For (a) project.json remains tracked in target git and on disk (OQ-01)
            proj_diff = s.git(
                s.repo,
                "diff",
                "--cached",
                "--name-status",
                "--",
                ".aw/config/project.json",
            )
            self.assertNotIn("D\t.aw/config/project.json", proj_diff)
            tracked_proj = s.git(
                s.repo, "ls-files", "--", ".aw/config/project.json"
            ).strip()
            self.assertEqual(tracked_proj, ".aw/config/project.json")
            self.assertTrue((s.repo / ".aw" / "config" / "project.json").is_file())

            # 11. Receipt present, control dir gone
            self.assertTrue(result.receipt_path.is_file())
            pid = s.derive_project_id()
            self.assertFalse((s.aw_home / "placement-switches" / pid).exists())

    def test_case_1_happy_path_pair_b(self) -> None:
        """Case (1)(b): companion -> private-target."""
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.setup_seeded_comp(with_runs=True)
            assert s.companion is not None

            rev_target_before = s.rev_count(s.repo)
            rev_comp_before = s.rev_count(s.companion)

            pol = s.policy(PRIV)
            result = execute_placement_switch(s.repo, pol, aw_home=s.aw_home)

            # 1. Exactly one project.json
            all_projs = (
                list(s.repo.rglob("project.json"))
                + list(s.aw_home.rglob("project.json"))
                + list(s.companion.rglob("project.json"))
            )
            self.assertEqual(len(all_projs), 1)
            self.assertEqual(
                all_projs[0].resolve(),
                (s.repo / ".aw" / "config" / "project.json").resolve(),
            )

            # 2. project_config_dir and resolve_project_context
            pcd = project_config_dir(s.repo, aw_home=s.aw_home)
            self.assertEqual(pcd.resolve(), (s.repo / ".aw" / "config").resolve())
            ctx = resolve_project_context(
                target_repo=str(s.repo), aw_home=str(s.aw_home)
            )
            self.assertEqual(ctx.preset, PRIV)
            self.assertEqual(
                Path(ctx.physical_classes["records"]).resolve(),
                (s.repo / ".aw" / "records").resolve(),
            )

            # 3. Customized keys
            proj_data = json.loads(all_projs[0].read_text(encoding="utf-8"))
            self.assertEqual(
                proj_data.get("cutovers", {}).get("spec_id6"), "2020-01-01"
            )
            self.assertEqual(proj_data.get("setids", {}).get("warn_length"), 10)

            # 4. x.backlog.md at destination and staged A in target repo
            dest_rec = s.repo / ".aw" / "records" / RECORD_REL
            self.assertTrue(dest_rec.is_file())
            self.assertEqual(dest_rec.read_text(encoding="utf-8"), "# Backlog item x\n")
            target_diff = s.git(s.repo, "diff", "--cached", "--name-status")
            self.assertIn(f"A\t.aw/records/{RECORD_REL}", target_diff)

            # 5. Source removal staged D in companion repo
            comp_diff = s.git(s.companion, "diff", "--cached", "--name-status")
            self.assertIn(f"D\trecords/{RECORD_REL}", comp_diff)

            # 6. rev counts unchanged
            self.assertEqual(s.rev_count(s.repo), rev_target_before)
            self.assertEqual(s.rev_count(s.companion), rev_comp_before)

            # 7. runs file present at destination and not staged in target
            dest_runs = s.repo / ".aw" / "records" / RUNS_REL
            self.assertTrue(dest_runs.is_file())
            target_staged_names = s.git(
                s.repo, "diff", "--cached", "--name-only"
            ).splitlines()
            self.assertNotIn(f".aw/records/{RUNS_REL}", target_staged_names)

            # 8. companion_attachment.json absent after detach, companion dir and .git remain
            attach_file = (
                s.repo / ".aw" / "state" / "durable" / "companion_attachment.json"
            )
            self.assertFalse(attach_file.exists())
            self.assertTrue(s.companion.is_dir())
            self.assertTrue((s.companion / ".git").is_dir())

            # 9. receipt present, control dir gone
            self.assertTrue(result.receipt_path.is_file())
            pid = s.derive_project_id()
            self.assertFalse((s.aw_home / "placement-switches" / pid).exists())

    def test_case_1_happy_path_pair_c(self) -> None:
        """Case (1)(c): companion -> local-only."""
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.setup_seeded_comp(with_runs=True)
            assert s.companion is not None

            rev_target_before = s.rev_count(s.repo)
            rev_comp_before = s.rev_count(s.companion)

            pid = s.derive_project_id()
            pol = s.policy(LOCAL)
            result = execute_placement_switch(s.repo, pol, aw_home=s.aw_home)

            # 1. Exactly one project.json
            all_projs = (
                list(s.repo.rglob("project.json"))
                + list(s.aw_home.rglob("project.json"))
                + list(s.companion.rglob("project.json"))
            )
            self.assertEqual(len(all_projs), 1)
            expected_proj = s.aw_home / "projects" / pid / "config" / "project.json"
            self.assertEqual(all_projs[0].resolve(), expected_proj.resolve())

            # 2. project_config_dir and resolve_project_context
            pcd = project_config_dir(s.repo, aw_home=s.aw_home)
            self.assertEqual(
                pcd.resolve(), (s.aw_home / "projects" / pid / "config").resolve()
            )
            ctx = resolve_project_context(
                target_repo=str(s.repo), aw_home=str(s.aw_home)
            )
            self.assertEqual(ctx.preset, LOCAL)
            self.assertEqual(
                Path(ctx.physical_classes["records"]).resolve(),
                (s.aw_home / "projects" / pid / "records").resolve(),
            )

            # 3. Customized keys
            proj_data = json.loads(all_projs[0].read_text(encoding="utf-8"))
            self.assertEqual(
                proj_data.get("cutovers", {}).get("spec_id6"), "2020-01-01"
            )
            self.assertEqual(proj_data.get("setids", {}).get("warn_length"), 10)

            # 4. x.backlog.md at destination (aw_home)
            dest_rec = s.aw_home / "projects" / pid / "records" / RECORD_REL
            self.assertTrue(dest_rec.is_file())
            self.assertEqual(dest_rec.read_text(encoding="utf-8"), "# Backlog item x\n")

            # 5. Source removal staged D in companion repo
            comp_diff = s.git(s.companion, "diff", "--cached", "--name-status")
            self.assertIn(f"D\trecords/{RECORD_REL}", comp_diff)

            # 6. rev counts unchanged
            self.assertEqual(s.rev_count(s.repo), rev_target_before)
            self.assertEqual(s.rev_count(s.companion), rev_comp_before)

            # 7. runs file at destination
            dest_runs = s.aw_home / "projects" / pid / "records" / RUNS_REL
            self.assertTrue(dest_runs.is_file())

            # 8. companion_attachment.json absent, companion and .git remain
            attach_file = (
                s.repo / ".aw" / "state" / "durable" / "companion_attachment.json"
            )
            self.assertFalse(attach_file.exists())
            self.assertTrue(s.companion.is_dir())
            self.assertTrue((s.companion / ".git").is_dir())

            # 9. receipt present, control dir gone
            self.assertTrue(result.receipt_path.is_file())
            self.assertFalse((s.aw_home / "placement-switches" / pid).exists())

    def test_case_1_happy_path_pair_d(self) -> None:
        """Case (1)(d): local-only -> companion with existing empty committed companion."""
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.setup_seeded_local(with_runs=True)

            comp = s.root / "comp"
            s.init_repo(comp)
            rev_target_before = s.rev_count(s.repo)
            rev_comp_before = s.rev_count(comp)

            pol = s.policy(COMP, companion_dir=comp)
            result = execute_placement_switch(s.repo, pol, aw_home=s.aw_home)

            # 1. Exactly one project.json
            all_projs = (
                list(s.repo.rglob("project.json"))
                + list(s.aw_home.rglob("project.json"))
                + list(comp.rglob("project.json"))
            )
            self.assertEqual(len(all_projs), 1)
            self.assertEqual(
                all_projs[0].resolve(),
                (s.repo / ".aw" / "config" / "project.json").resolve(),
            )

            # 2. project_config_dir and resolve_project_context
            pcd = project_config_dir(s.repo, aw_home=s.aw_home)
            self.assertEqual(pcd.resolve(), (s.repo / ".aw" / "config").resolve())
            ctx = resolve_project_context(
                target_repo=str(s.repo), aw_home=str(s.aw_home)
            )
            self.assertEqual(ctx.preset, COMP)
            self.assertEqual(
                Path(ctx.physical_classes["records"]).resolve(),
                (comp / "records").resolve(),
            )

            # 3. Customized keys
            proj_data = json.loads(all_projs[0].read_text(encoding="utf-8"))
            self.assertEqual(
                proj_data.get("cutovers", {}).get("spec_id6"), "2020-01-01"
            )
            self.assertEqual(proj_data.get("setids", {}).get("warn_length"), 10)

            # 4. x.backlog.md at destination and staged A in companion
            dest_rec = comp / "records" / RECORD_REL
            self.assertTrue(dest_rec.is_file())
            self.assertEqual(dest_rec.read_text(encoding="utf-8"), "# Backlog item x\n")
            comp_diff = s.git(comp, "diff", "--cached", "--name-status")
            self.assertIn(f"A\trecords/{RECORD_REL}", comp_diff)

            # 5. rev counts unchanged
            self.assertEqual(s.rev_count(s.repo), rev_target_before)
            self.assertEqual(s.rev_count(comp), rev_comp_before)

            # 6. runs file present at destination and not staged
            dest_runs = comp / "records" / RUNS_REL
            self.assertTrue(dest_runs.is_file())
            comp_staged_names = s.git(
                comp, "diff", "--cached", "--name-only"
            ).splitlines()
            self.assertNotIn(f"records/{RUNS_REL}", comp_staged_names)

            # 7. companion identity present with project_id and not in diff --cached
            comp_id_file = comp / ".aw" / "companion_identity.json"
            self.assertTrue(comp_id_file.is_file())
            comp_id_data = json.loads(comp_id_file.read_text(encoding="utf-8"))
            self.assertEqual(comp_id_data.get("project_id"), s.derive_project_id())
            self.assertNotIn(".aw/companion_identity.json", comp_staged_names)

            # 8. companion_attachment.json present
            attach_file = (
                s.repo / ".aw" / "state" / "durable" / "companion_attachment.json"
            )
            self.assertTrue(attach_file.is_file())

            # 9. receipt present, control dir gone
            self.assertTrue(result.receipt_path.is_file())
            pid = s.derive_project_id()
            self.assertFalse((s.aw_home / "placement-switches" / pid).exists())

    def test_case_2_resume_all_fault_points_pair_a(self) -> None:
        """Case (2): all fault points in pair (a) resume to Case (1)(a) end state."""
        fault_points = [
            "after-copy",
            "mid-verify",
            "mid-companion-stage",
            "after-attach",
            "after-switch",
            "mid-source-removal",
            "before-retire",
        ]
        for fp in fault_points:
            with tempfile.TemporaryDirectory() as td:
                s = _Scratch(Path(td))
                s.setup_seeded_priv(with_runs=True)
                comp = s.root / "comp"
                pol = s.policy(COMP, companion_dir=comp)

                with self.assertRaises(PlacementSwitchError) as ctx:
                    execute_placement_switch(
                        s.repo,
                        pol,
                        aw_home=s.aw_home,
                        fault_injection=fp,
                    )
                self.assertIn(f"Fault injected: {fp}", str(ctx.exception))

                status = placement_switch_status(s.repo, aw_home=s.aw_home)
                self.assertIsNotNone(status)

                res = resume_placement_switch(s.repo, aw_home=s.aw_home)
                self.assertTrue(res.receipt_path.is_file())

                all_projs = (
                    list(s.repo.rglob("project.json"))
                    + list(s.aw_home.rglob("project.json"))
                    + list(comp.rglob("project.json"))
                )
                self.assertEqual(len(all_projs), 1)
                pcd = project_config_dir(s.repo, aw_home=s.aw_home)
                self.assertEqual(pcd.resolve(), (s.repo / ".aw" / "config").resolve())
                ctx_pc = resolve_project_context(
                    target_repo=str(s.repo), aw_home=str(s.aw_home)
                )
                self.assertEqual(ctx_pc.preset, COMP)
                dest_rec = comp / "records" / RECORD_REL
                self.assertTrue(dest_rec.is_file())
                self.assertEqual(
                    dest_rec.read_text(encoding="utf-8"), "# Backlog item x\n"
                )
                pid = s.derive_project_id()
                self.assertFalse((s.aw_home / "placement-switches" / pid).exists())

    def test_case_2_resume_all_fault_points_pair_c(self) -> None:
        """Case (2): all fault points in pair (c) resume to Case (1)(c) end state."""
        fault_points = [
            "after-copy",
            "mid-verify",
            "mid-companion-stage",
            "after-attach",
            "after-switch",
            "mid-source-removal",
            "before-retire",
        ]
        for fp in fault_points:
            with tempfile.TemporaryDirectory() as td:
                s = _Scratch(Path(td))
                s.setup_seeded_comp(with_runs=True)
                assert s.companion is not None

                pid = s.derive_project_id()
                pol = s.policy(LOCAL)

                with self.assertRaises(PlacementSwitchError) as ctx:
                    execute_placement_switch(
                        s.repo,
                        pol,
                        aw_home=s.aw_home,
                        fault_injection=fp,
                    )
                self.assertIn(f"Fault injected: {fp}", str(ctx.exception))

                status = placement_switch_status(s.repo, aw_home=s.aw_home)
                self.assertIsNotNone(status)

                res = resume_placement_switch(s.repo, aw_home=s.aw_home)
                self.assertTrue(res.receipt_path.is_file())

                all_projs = (
                    list(s.repo.rglob("project.json"))
                    + list(s.aw_home.rglob("project.json"))
                    + list(s.companion.rglob("project.json"))
                )
                self.assertEqual(len(all_projs), 1)
                pcd = project_config_dir(s.repo, aw_home=s.aw_home)
                self.assertEqual(
                    pcd.resolve(), (s.aw_home / "projects" / pid / "config").resolve()
                )
                ctx_pc = resolve_project_context(
                    target_repo=str(s.repo), aw_home=str(s.aw_home)
                )
                self.assertEqual(ctx_pc.preset, LOCAL)
                dest_rec = s.aw_home / "projects" / pid / "records" / RECORD_REL
                self.assertTrue(dest_rec.is_file())
                self.assertEqual(
                    dest_rec.read_text(encoding="utf-8"), "# Backlog item x\n"
                )
                self.assertFalse((s.aw_home / "placement-switches" / pid).exists())

    def test_case_3_rollback_pre_sources_removed_pair_a(self) -> None:
        """Case (3): pre-sources-removed fault points in pair (a) rollback to pre-switch snapshot."""
        fault_points = [
            "after-copy",
            "mid-verify",
            "mid-companion-stage",
            "after-attach",
            "after-switch",
        ]
        for fp in fault_points:
            with tempfile.TemporaryDirectory() as td:
                s = _Scratch(Path(td))
                s.setup_seeded_priv(with_runs=True)
                comp = s.root / "comp"
                pol = s.policy(COMP, companion_dir=comp)

                pre_target_tree = _take_tree_snapshot(s.repo)
                pre_target_status = _git_status(s.repo, s.env)
                pre_target_diff = _git_diff_cached(s.repo, s.env)
                pre_target_proj_bytes = (
                    s.repo / ".aw" / "config" / "project.json"
                ).read_bytes()
                pre_aw_home_tree = _take_tree_snapshot(s.aw_home)

                with self.assertRaises(PlacementSwitchError):
                    execute_placement_switch(
                        s.repo,
                        pol,
                        aw_home=s.aw_home,
                        fault_injection=fp,
                    )

                rollback_placement_switch(s.repo, aw_home=s.aw_home)

                self.assertEqual(_take_tree_snapshot(s.repo), pre_target_tree)
                self.assertEqual(_git_status(s.repo, s.env), pre_target_status)
                self.assertEqual(_git_diff_cached(s.repo, s.env), pre_target_diff)
                self.assertEqual(
                    (s.repo / ".aw" / "config" / "project.json").read_bytes(),
                    pre_target_proj_bytes,
                )
                self.assertEqual(_take_tree_snapshot(s.aw_home), pre_aw_home_tree)
                self.assertFalse(comp.exists())
                pid = s.derive_project_id()
                self.assertFalse((s.aw_home / "placement-switches" / pid).exists())

    def test_case_3_rollback_pre_sources_removed_pair_d(self) -> None:
        """Case (3): pre-sources-removed fault points in pair (d) rollback to pre-switch snapshot."""
        fault_points = [
            "after-copy",
            "mid-verify",
            "mid-companion-stage",
            "after-attach",
            "after-switch",
        ]
        for fp in fault_points:
            with tempfile.TemporaryDirectory() as td:
                s = _Scratch(Path(td))
                s.setup_seeded_local(with_runs=True)
                comp = s.root / "comp"
                s.init_repo(comp)

                pre_target_tree = _take_tree_snapshot(s.repo)
                pre_target_status = _git_status(s.repo, s.env)
                pre_target_diff = _git_diff_cached(s.repo, s.env)
                pre_aw_home_tree = _take_tree_snapshot(s.aw_home)
                pre_comp_tree = _take_tree_snapshot(comp)
                pre_comp_status = _git_status(comp, s.env)
                pre_comp_diff = _git_diff_cached(comp, s.env)

                pol = s.policy(COMP, companion_dir=comp)

                with self.assertRaises(PlacementSwitchError):
                    execute_placement_switch(
                        s.repo,
                        pol,
                        aw_home=s.aw_home,
                        fault_injection=fp,
                    )

                rollback_placement_switch(s.repo, aw_home=s.aw_home)

                self.assertEqual(_take_tree_snapshot(s.repo), pre_target_tree)
                self.assertEqual(_git_status(s.repo, s.env), pre_target_status)
                self.assertEqual(_git_diff_cached(s.repo, s.env), pre_target_diff)
                self.assertEqual(_take_tree_snapshot(s.aw_home), pre_aw_home_tree)

                self.assertEqual(_take_tree_snapshot(comp), pre_comp_tree)
                self.assertEqual(_git_status(comp, s.env), pre_comp_status)
                self.assertEqual(_git_diff_cached(comp, s.env), pre_comp_diff)
                self.assertFalse((comp / ".aw" / "config").exists())
                self.assertFalse((comp / ".aw" / "state" / "durable").exists())
                self.assertFalse((comp / ".gitignore").exists())
                pid = s.derive_project_id()
                self.assertFalse((s.aw_home / "placement-switches" / pid).exists())

    def test_case_4_blocker_companion_dirty_refuses(self) -> None:
        """Case (4): blocker companion-dirty refuses cleanly with nothing written."""
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.setup_seeded_priv(with_runs=False)

            comp = s.root / "comp"
            s.init_repo(comp)
            (comp / "stray.txt").write_text("untracked dirty file\n", encoding="utf-8")

            pre_repo_snap = _take_tree_snapshot(s.repo)
            pre_aw_home_snap = _take_tree_snapshot(s.aw_home)
            pol = s.policy(COMP, companion_dir=comp)

            with self.assertRaises(PlacementSwitchError) as ctx:
                execute_placement_switch(s.repo, pol, aw_home=s.aw_home)
            self.assertIn("companion-dirty", str(ctx.exception))
            self.assertEqual(_take_tree_snapshot(s.repo), pre_repo_snap)
            self.assertEqual(_take_tree_snapshot(s.aw_home), pre_aw_home_snap)
            pid = s.derive_project_id()
            self.assertFalse((s.aw_home / "placement-switches" / pid).exists())

    def test_case_5_conflicting_companion_identity_refuses_preflight(self) -> None:
        """Case (5): conflicting companion_identity.json refuses naming companion-preflight."""
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.setup_seeded_local(with_runs=False)

            comp = s.root / "comp"
            s.init_repo(comp)
            comp_id_file = comp / ".aw" / "companion_identity.json"
            comp_id_file.parent.mkdir(parents=True, exist_ok=True)
            comp_id_file.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "project_id": "other-conflicting-project-id",
                        "git_common_dir_hash": "dummy",
                    }
                ),
                encoding="utf-8",
            )
            s.git(comp, "add", "-A")
            s.git(comp, "commit", "-q", "-m", "add conflicting identity")

            pre_repo_snap = _take_tree_snapshot(s.repo)
            pre_aw_home_snap = _take_tree_snapshot(s.aw_home)
            pol = s.policy(COMP, companion_dir=comp)

            with self.assertRaises(PlacementSwitchError) as ctx:
                execute_placement_switch(s.repo, pol, aw_home=s.aw_home)
            self.assertIn("companion-preflight", str(ctx.exception))
            self.assertEqual(_take_tree_snapshot(s.repo), pre_repo_snap)
            self.assertEqual(_take_tree_snapshot(s.aw_home), pre_aw_home_snap)
            pid = s.derive_project_id()
            self.assertFalse((s.aw_home / "placement-switches" / pid).exists())


class TestPlacementSwitchCoreBugFixes(unittest.TestCase):
    """Behavioral regression tests for E-04 placement switch defects."""

    def test_detach_and_attach_rollback_preserves_preexisting_identity_and_attachment(
        self,
    ) -> None:
        # 1. Detach rollback before detach_started (after-copy) and after detach_started (after-switch)
        for fp in ("after-copy", "after-switch"):
            with tempfile.TemporaryDirectory() as td:
                s = _Scratch(Path(td))
                s.install(COMP)
                s.add_user_record(COMP, commit=False)
                s.commit_companion("commit initial companion and record")
                assert s.companion is not None
                ident_p = s.companion / ".aw" / "companion_identity.json"
                att_p = (
                    s.repo / ".aw" / "state" / "durable" / "companion_attachment.json"
                )
                self.assertTrue(ident_p.is_file())
                self.assertTrue(att_p.is_file())
                ident_before = ident_p.read_bytes()
                att_before = att_p.read_bytes()

                pol = s.policy(PRIV)
                with self.assertRaises(PlacementSwitchError):
                    execute_placement_switch(
                        s.repo, pol, aw_home=s.aw_home, fault_injection=fp
                    )
                rollback_placement_switch(s.repo, aw_home=s.aw_home)

                self.assertTrue(ident_p.is_file(), f"identity deleted on {fp}")
                self.assertEqual(ident_p.read_bytes(), ident_before)
                self.assertTrue(att_p.is_file(), f"attachment deleted on {fp}")
                self.assertEqual(att_p.read_bytes(), att_before)

        # 2. Attach rollback BEFORE attach_started (after-copy) preserves pre-existing identity/attachment
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.install(PRIV)
            s.add_user_record(PRIV)
            comp = s.root / "preexisting_comp"
            s.init_repo(comp)
            pid = s.derive_project_id()
            ident_p = comp / ".aw" / "companion_identity.json"
            ident_p.parent.mkdir(parents=True, exist_ok=True)
            ident_bytes = (
                json.dumps(
                    {
                        "schema_version": "1.0.0",
                        "project_id": pid,
                        "selected_root_classes": ["records"],
                        "git_common_dir_hash": "a" * 64,
                    }
                )
                + "\n"
            ).encode("utf-8")
            ident_p.write_bytes(ident_bytes)
            s.git(comp, "add", "-A")
            s.git(comp, "commit", "-q", "-m", "seed matching identity")

            att_p = s.repo / ".aw" / "state" / "durable" / "companion_attachment.json"
            att_p.parent.mkdir(parents=True, exist_ok=True)
            att_bytes = b'{"preexisting": true}\n'
            att_p.write_bytes(att_bytes)

            pol = s.policy(COMP, companion_dir=comp)
            with self.assertRaises(PlacementSwitchError):
                execute_placement_switch(
                    s.repo, pol, aw_home=s.aw_home, fault_injection="after-copy"
                )
            rollback_placement_switch(s.repo, aw_home=s.aw_home)

            self.assertEqual(ident_p.read_bytes(), ident_bytes)
            self.assertEqual(att_p.read_bytes(), att_bytes)

    def test_records_switch_rollback_preserves_tracked_aw_gitignore(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.install(PRIV)
            s.add_user_record(PRIV)

            # Switch repository -> home first so we can switch home -> repository
            to_home = ProjectPolicy(
                preset=PRIV,
                role="target",
                delivery_mode="tracked",
                records_backend="home",
                aw_home=str(s.aw_home),
            )
            execute_records_root_switch(s.repo, to_home, aw_home=s.aw_home)
            s.git(s.repo, "add", "-A")
            s.git(s.repo, "commit", "-q", "-m", "switch to home")

            # Strip one backfilled rule from tracked .aw/.gitignore so _ensure_aw_gitignore modifies it
            aw_gi = s.repo / ".aw" / ".gitignore"
            self.assertTrue(aw_gi.is_file())
            orig_lines = [
                ln
                for ln in aw_gi.read_text(encoding="utf-8").splitlines(keepends=True)
                if "records/runs/" not in ln
            ]
            aw_gi.write_text("".join(orig_lines), encoding="utf-8")
            s.git(s.repo, "add", "--", ".aw/.gitignore")
            s.git(s.repo, "commit", "-q", "-m", "trim gitignore")
            gi_before = aw_gi.read_bytes()

            to_repo = ProjectPolicy(
                preset=PRIV,
                role="target",
                delivery_mode="tracked",
                records_backend="repository",
                aw_home=str(s.aw_home),
            )
            with self.assertRaises(PlacementSwitchError):
                execute_records_root_switch(
                    s.repo,
                    to_repo,
                    aw_home=s.aw_home,
                    fault_injection="after-switch",
                )
            rollback_placement_switch(s.repo, aw_home=s.aw_home)

            self.assertTrue(aw_gi.is_file())
            self.assertEqual(aw_gi.read_bytes(), gi_before)
            self.assertEqual(_git_status(s.repo, s.env).strip(), "")

    def test_records_switch_home_to_repository_untracked_ignores_and_does_not_stage(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.install(PRIV)
            s.add_user_record(PRIV)

            to_home = ProjectPolicy(
                preset=PRIV,
                role="target",
                delivery_mode="tracked",
                records_backend="home",
                aw_home=str(s.aw_home),
            )
            execute_records_root_switch(s.repo, to_home, aw_home=s.aw_home)
            s.git(s.repo, "add", "-A")
            s.git(s.repo, "commit", "-q", "-m", "switch to home")

            to_untracked = ProjectPolicy(
                preset=PRIV,
                role="target",
                delivery_mode="tracked",
                records_backend="repository-untracked",
                aw_home=str(s.aw_home),
            )
            res = execute_records_root_switch(s.repo, to_untracked, aw_home=s.aw_home)
            self.assertEqual(res.staged_paths, [])

            aw_gi_text = (s.repo / ".aw" / ".gitignore").read_text(encoding="utf-8")
            self.assertIn("/records/", [ln.strip() for ln in aw_gi_text.splitlines()])
            staged_names = s.git(s.repo, "diff", "--cached", "--name-only").splitlines()
            self.assertFalse(
                any(p.startswith(".aw/records/") for p in staged_names),
                f"repository-untracked staged records: {staged_names}",
            )
            self.assertTrue((s.repo / ".aw" / "records" / RECORD_REL).is_file())

    def test_in_place_attach_leftovers_detected_for_repository_and_home_sources(
        self,
    ) -> None:
        # Case A: repository source -> companion (in-place attach)
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.install(PRIV)
            s.add_user_record(PRIV)
            comp = s.root / "comp_a"
            pol = s.policy(COMP, companion_dir=comp)
            with self.assertRaises(PlacementSwitchError):
                execute_placement_switch(
                    s.repo, pol, aw_home=s.aw_home, fault_injection="before-retire"
                )
            stray_repo = s.repo / ".aw" / "records" / "backlog" / "open" / "stray.md"
            stray_repo.parent.mkdir(parents=True, exist_ok=True)
            stray_repo.write_text("# stray\n", encoding="utf-8")
            res_a = resume_placement_switch(s.repo, aw_home=s.aw_home)
            self.assertIn(
                ".aw/records/backlog/open/stray.md", res_a.unplanned_leftovers
            )

        # Case B: tracked + home records source -> companion (in-place attach)
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.install(PRIV)
            s.add_user_record(PRIV)
            to_home = ProjectPolicy(
                preset=PRIV,
                role="target",
                delivery_mode="tracked",
                records_backend="home",
                aw_home=str(s.aw_home),
            )
            execute_records_root_switch(s.repo, to_home, aw_home=s.aw_home)
            s.git(s.repo, "add", "-A")
            s.git(s.repo, "commit", "-q", "-m", "home backend")

            comp = s.root / "comp_b"
            pol = s.policy(COMP, companion_dir=comp)
            with self.assertRaises(PlacementSwitchError):
                execute_placement_switch(
                    s.repo, pol, aw_home=s.aw_home, fault_injection="before-retire"
                )
            pid = s.derive_project_id()
            stray_home = (
                s.aw_home
                / "projects"
                / pid
                / "records"
                / "backlog"
                / "open"
                / "stray_home.md"
            )
            stray_home.parent.mkdir(parents=True, exist_ok=True)
            stray_home.write_text("# stray home\n", encoding="utf-8")
            res_b = resume_placement_switch(s.repo, aw_home=s.aw_home)
            self.assertTrue(
                any("stray_home.md" in entry for entry in res_b.unplanned_leftovers),
                f"expected stray_home.md in leftovers, got {res_b.unplanned_leftovers}",
            )

    def test_records_root_switch_preserves_custom_project_id(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.install(PRIV)
            s.add_user_record(PRIV)
            local_json = s.repo / ".aw" / "config" / "local.json"
            local_json.write_text(
                json.dumps({"schema_version": 2, "project_id": "custom-pid-42"}),
                encoding="utf-8",
            )

            to_home = ProjectPolicy(
                preset=PRIV,
                role="target",
                delivery_mode="tracked",
                records_backend="home",
                aw_home=str(s.aw_home),
            )
            res_home = execute_records_root_switch(s.repo, to_home, aw_home=s.aw_home)
            self.assertEqual(res_home.direction, "records-to-home")
            custom_rec = (
                s.aw_home / "projects" / "custom-pid-42" / "records" / RECORD_REL
            )
            self.assertTrue(custom_rec.is_file())

            s.git(s.repo, "add", "-A")
            s.git(s.repo, "commit", "-q", "-m", "switch custom pid to home")

            to_repo = ProjectPolicy(
                preset=PRIV,
                role="target",
                delivery_mode="tracked",
                records_backend="repository",
                aw_home=str(s.aw_home),
            )
            res_repo = execute_records_root_switch(s.repo, to_repo, aw_home=s.aw_home)
            self.assertEqual(res_repo.direction, "records-to-target")
            self.assertTrue((s.repo / ".aw" / "records" / RECORD_REL).is_file())
            self.assertFalse(custom_rec.exists())

    def test_tracked_symlink_targeting_outside_repo_migrates_intact(self) -> None:
        if not hasattr(os, "symlink"):
            self.skipTest("Symlinks not supported on this platform")
        with tempfile.TemporaryDirectory() as td:
            s = _Scratch(Path(td))
            s.install(PRIV)
            ext_target = s.root / "outside_reference.md"
            ext_target.write_text("# external target\n", encoding="utf-8")

            link_rel = "backlog/open/ext_link.md"
            src_link = s.repo / ".aw" / "records" / link_rel
            src_link.parent.mkdir(parents=True, exist_ok=True)
            src_link.symlink_to(ext_target)
            s.git(s.repo, "add", "--", f".aw/records/{link_rel}")
            s.git(s.repo, "commit", "-q", "-m", "track external symlink")

            comp = s.root / "comp_sym"
            pol = s.policy(COMP, companion_dir=comp)
            res = execute_placement_switch(s.repo, pol, aw_home=s.aw_home)

            dst_link = comp / "records" / link_rel
            self.assertTrue(dst_link.is_symlink())
            self.assertEqual(os.readlink(dst_link), str(ext_target))
            self.assertFalse(src_link.exists() or src_link.is_symlink())
            self.assertEqual(res.unplanned_leftovers, [])
            self.assertIn(f"records/{link_rel}", res.staged["companion"])
            target_staged = s.git(s.repo, "diff", "--cached", "--name-status")
            self.assertIn(f"D\t.aw/records/{link_rel}", target_staged)
