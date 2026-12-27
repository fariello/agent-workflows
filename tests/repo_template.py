"""Shared temp git repository template helper (IPD 73mux-bor41 E-09).

Provides a per-process lazily built cached empty git repository template
and a copy_template_repo function that clones it via shutil.copytree.
"""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Optional

_TEMPLATE_DIR: Optional[Path] = None
_INSTALLED_TEMPLATES: dict[str, tuple[Path, str]] = {}
_INSTALLED_WORLDS: dict[str, tuple[Path, Path, Optional[Path], str]] = {}


def _reset_template_dir() -> None:
    global _TEMPLATE_DIR
    _TEMPLATE_DIR = None


def get_template_repo() -> Path:
    """Return the process-singleton template repo path, initializing lazily."""
    global _TEMPLATE_DIR
    if _TEMPLATE_DIR is not None and _TEMPLATE_DIR.is_dir():
        return _TEMPLATE_DIR

    from tests.support import register_process_tempdir

    tmp_root = Path(tempfile.mkdtemp(prefix="aw_template_repo_"))
    register_process_tempdir(tmp_root, reset=_reset_template_dir)

    repo_dir = tmp_root / "repo"
    repo_dir.mkdir(parents=True, exist_ok=True)

    # git init with quiet flag
    subprocess.run(
        ["git", "init", "-b", "main", "-q"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )
    # configure local identity
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "commit.gpgsign", "false"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "gc.auto", "0"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "maintenance.auto", "false"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "core.longpaths", "true"],
        cwd=repo_dir,
        check=True,
        capture_output=True,
    )

    _TEMPLATE_DIR = repo_dir
    return _TEMPLATE_DIR


_GIT_TRANSIENT_IGNORE = shutil.ignore_patterns(
    "maintenance.lock", "gc.pid", "auto-gc.pid"
)


def copy_template_repo(dest: Path) -> Path:
    """Copy the cached process template repository to dest and return dest."""
    template = get_template_repo()
    dest_path = Path(dest).resolve()
    if dest_path.exists():
        shutil.copytree(
            template,
            dest_path,
            symlinks=True,
            dirs_exist_ok=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )
    else:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            template,
            dest_path,
            symlinks=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )
    return Path(dest)


def get_installed_template_repo(preset: str = "private-target") -> tuple[Path, str]:
    """Return ``(repo_dir, template_project_id)`` for a per-process cached ``aw install``.

    Runs the real installer once per preset per worker process, then tests clone it with
    ``shutil.copytree`` and rebind ``project_id`` (~30ms instead of ~1.3s per test case).
    Only intended for self-contained in-repo presets such as ``private-target``.
    """
    existing = _INSTALLED_TEMPLATES.get(preset)
    if existing is not None and existing[0].is_dir():
        return existing

    import os
    from agent_workflows.placement_switch import _canonical_path, _derive_project_id
    from tests.support import register_process_tempdir, run_cli_inproc

    tmp_root = Path(tempfile.mkdtemp(prefix=f"aw_installed_tpl_{preset}_"))
    register_process_tempdir(
        tmp_root, reset=lambda p=preset: _INSTALLED_TEMPLATES.pop(p, None)
    )
    aw_home = tmp_root / "aw_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    xdg_home = tmp_root / "xdg"
    xdg_home.mkdir(parents=True, exist_ok=True)
    repo_dir = tmp_root / "repo"
    copy_template_repo(repo_dir)
    (repo_dir / "README.md").write_text("hello\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "."], cwd=str(repo_dir), check=True, capture_output=True
    )
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "init"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    env = dict(
        os.environ,
        AW_NO_REEXEC="1",
        HOME=str(tmp_root),
        USERPROFILE=str(tmp_root),
        AW_HOME=str(aw_home),
        XDG_CONFIG_HOME=str(xdg_home),
        GIT_AUTHOR_NAME="Test User",
        GIT_AUTHOR_EMAIL="test@example.com",
        GIT_COMMITTER_NAME="Test User",
        GIT_COMMITTER_EMAIL="test@example.com",
    )
    res = run_cli_inproc(
        [
            "install",
            str(repo_dir),
            "--preset",
            preset,
            "-y",
            "--no-interactive",
        ],
        env_overrides=env,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"template aw install failed (preset={preset}): {res.stdout}\n{res.stderr}"
        )
    tpl_pid = _derive_project_id(_canonical_path(repo_dir))
    _INSTALLED_TEMPLATES[preset] = (repo_dir, tpl_pid)
    return repo_dir, tpl_pid


def copy_installed_template_repo(dest: Path, *, preset: str = "private-target") -> Path:
    """Clone the cached installed template repo for ``preset`` into ``dest`` and rebind project_id."""
    from agent_workflows.placement_switch import _canonical_path, _derive_project_id

    template, tpl_pid = get_installed_template_repo(preset=preset)
    dest_path = Path(dest).resolve()
    if dest_path.exists():
        shutil.copytree(
            template,
            dest_path,
            symlinks=True,
            dirs_exist_ok=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )
    else:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            template,
            dest_path,
            symlinks=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )

    new_pid = _derive_project_id(_canonical_path(dest_path))
    if new_pid != tpl_pid:
        for rel in (
            Path(".aw/config/local.json"),
            Path(".aw/state/durable/install.json"),
            Path(".aw/state/durable/history/installs.jsonl"),
        ):
            p = dest_path / rel
            if p.is_file():
                txt = p.read_text(encoding="utf-8")
                if tpl_pid in txt:
                    p.write_text(txt.replace(tpl_pid, new_pid), encoding="utf-8")
    return Path(dest)


def _rebind_text_file(path: Path, replacements: list[tuple[str, str]]) -> None:
    """Replace literal and JSON-escaped occurrences of (old, new) pairs in a UTF-8 file."""
    if not path.is_file():
        return
    import json

    txt = path.read_text(encoding="utf-8")
    updated = txt
    for old, new in replacements:
        if not old or old == new:
            continue
        old_json = json.dumps(old)[1:-1]
        new_json = json.dumps(new)[1:-1]
        if old_json != old and old_json in updated:
            updated = updated.replace(old_json, new_json)
        if old in updated:
            updated = updated.replace(old, new)
    if updated != txt:
        path.write_text(updated, encoding="utf-8")


def _get_installed_world_template(
    preset: str,
) -> tuple[Path, Path, Optional[Path], str]:
    """Return ``(repo_dir, aw_home_dir, companion_dir_or_None, tpl_pid)`` for a cached preset install."""
    existing = _INSTALLED_WORLDS.get(preset)
    if existing is not None and existing[0].is_dir() and existing[1].is_dir():
        return existing

    import os
    from agent_workflows.placement_switch import _canonical_path, _derive_project_id
    from tests.support import register_process_tempdir, run_cli_inproc

    tmp_root = Path(tempfile.mkdtemp(prefix=f"aw_world_tpl_{preset}_"))
    register_process_tempdir(
        tmp_root, reset=lambda p=preset: _INSTALLED_WORLDS.pop(p, None)
    )
    aw_home = tmp_root / "aw_home"
    aw_home.mkdir(parents=True, exist_ok=True)
    xdg_home = tmp_root / "xdg"
    xdg_home.mkdir(parents=True, exist_ok=True)
    repo_dir = tmp_root / "repo"
    copy_template_repo(repo_dir)
    (repo_dir / "README.md").write_text("hello\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "."], cwd=str(repo_dir), check=True, capture_output=True
    )
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "init"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    env = dict(
        os.environ,
        AW_NO_REEXEC="1",
        HOME=str(tmp_root),
        USERPROFILE=str(tmp_root),
        AW_HOME=str(aw_home),
        XDG_CONFIG_HOME=str(xdg_home),
        GIT_AUTHOR_NAME="Test User",
        GIT_AUTHOR_EMAIL="test@example.com",
        GIT_COMMITTER_NAME="Test User",
        GIT_COMMITTER_EMAIL="test@example.com",
    )
    argv = [
        "install",
        str(repo_dir),
        "--preset",
        preset,
        "-y",
        "--no-interactive",
    ]
    comp_dir: Optional[Path] = None
    if preset == "public-target-private-companion":
        comp_dir = tmp_root / "comp"
        argv += ["--companion-dir", str(comp_dir)]
    res = run_cli_inproc(argv, env_overrides=env)
    if res.returncode != 0:
        raise RuntimeError(
            f"template aw install failed (preset={preset}): {res.stdout}\n{res.stderr}"
        )
    tpl_pid = _derive_project_id(_canonical_path(repo_dir))
    entry = (repo_dir, aw_home, comp_dir, tpl_pid)
    _INSTALLED_WORLDS[preset] = entry
    return entry


def copy_installed_local_only_world(
    repo_dest: Path,
    aw_home_dest: Path,
    *,
    preset: str = "local-only",
) -> Path:
    """Clone a cached ``local-only`` (or clean-target) install into ``repo_dest`` + ``aw_home_dest``."""
    from agent_workflows.placement_switch import _canonical_path, _derive_project_id

    tpl_repo, tpl_aw_home, _tpl_comp, tpl_pid = _get_installed_world_template(preset)
    repo_path = Path(repo_dest).resolve()
    aw_home_path = Path(aw_home_dest).resolve()

    if repo_path.exists():
        shutil.copytree(
            tpl_repo,
            repo_path,
            symlinks=True,
            dirs_exist_ok=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )
    else:
        repo_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            tpl_repo,
            repo_path,
            symlinks=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )

    new_pid = _derive_project_id(_canonical_path(repo_path))
    tpl_proj_dir = tpl_aw_home / "projects" / tpl_pid
    new_proj_dir = aw_home_path / "projects" / new_pid
    if tpl_proj_dir.is_dir():
        new_proj_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(tpl_proj_dir, new_proj_dir, symlinks=True, dirs_exist_ok=True)

    repls = [
        (str(tpl_repo.resolve()), str(repo_path)),
        (_canonical_path(tpl_repo), _canonical_path(repo_path)),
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
    return Path(repo_dest)


def copy_installed_companion_world(
    repo_dest: Path,
    companion_dest: Path,
    *,
    preset: str = "public-target-private-companion",
) -> tuple[Path, Path]:
    """Clone a cached companion install into ``repo_dest`` + ``companion_dest`` and rebind paths/id."""
    from agent_workflows.placement_switch import _canonical_path, _derive_project_id

    tpl_repo, _tpl_aw_home, tpl_comp, tpl_pid = _get_installed_world_template(preset)
    assert tpl_comp is not None
    repo_path = Path(repo_dest).resolve()
    comp_path = Path(companion_dest).resolve()

    if repo_path.exists():
        shutil.copytree(
            tpl_repo,
            repo_path,
            symlinks=True,
            dirs_exist_ok=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )
    else:
        repo_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            tpl_repo,
            repo_path,
            symlinks=True,
            ignore=_GIT_TRANSIENT_IGNORE,
        )

    if comp_path.exists():
        shutil.copytree(tpl_comp, comp_path, symlinks=True, dirs_exist_ok=True)
    else:
        comp_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(tpl_comp, comp_path, symlinks=True)

    new_pid = _derive_project_id(_canonical_path(repo_path))
    repls = [
        (str(tpl_comp.resolve()), str(comp_path)),
        (_canonical_path(tpl_comp), _canonical_path(comp_path)),
        (str(tpl_repo.resolve()), str(repo_path)),
        (_canonical_path(tpl_repo), _canonical_path(repo_path)),
        (tpl_pid, new_pid),
    ]
    for rel in (
        Path(".aw/config/local.json"),
        Path(".aw/state/durable/companion_attachment.json"),
        Path(".aw/state/durable/install.json"),
        Path(".aw/state/durable/history/installs.jsonl"),
    ):
        _rebind_text_file(repo_path / rel, repls)
    _rebind_text_file(comp_path / ".aw" / "companion_identity.json", repls)
    return Path(repo_dest), Path(companion_dest)


def directory_content_digest(root: Path) -> str:
    """Compute deterministic SHA256 digest of all files in a directory tree."""
    import hashlib
    import os

    hasher = hashlib.sha256()
    root_path = Path(root).resolve()
    root_str = os.fspath(root_path)
    root_prefix = root_str if root_str.endswith(os.sep) else root_str + os.sep
    entries: list[tuple[tuple[str, ...], str]] = []
    for dirpath, _dirnames, filenames in os.walk(root_str, followlinks=False):
        if dirpath == root_str:
            dir_parts: tuple[str, ...] = ()
        else:
            rel_dir = dirpath[len(root_prefix) :]
            dir_parts = tuple(rel_dir.split(os.sep))
        for fname in filenames:
            full_path = os.path.join(dirpath, fname)
            if os.path.islink(full_path) or not os.path.isfile(full_path):
                continue
            entries.append(((*dir_parts, fname), full_path))
    entries.sort(key=lambda item: item[0])
    for rel_parts, full_path in entries:
        hasher.update("/".join(rel_parts).encode("utf-8"))
        try:
            with open(full_path, "rb") as fh:
                hasher.update(fh.read())
        except OSError:
            pass
    return hasher.hexdigest()
