"""Shared helpers for the framework self-tests (stdlib only)."""

from __future__ import annotations

import atexit
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import unittest.mock
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Repo root = the directory containing install-workflows.py (two up from this file's dir).
REPO_ROOT = Path(__file__).resolve().parent.parent
# Static, checked-in test fixtures (decoupled from the mutable live plans board).
FIXTURES = Path(__file__).resolve().parent / "fixtures"

_PROCESS_TEMPDIRS_LOCK = threading.Lock()
_PROCESS_TEMPDIRS: list[tuple[Path, Callable[[], Any] | None]] = []
_PROCESS_TEMPDIRS_ATEXIT_REGISTERED = False


def register_process_tempdir(
    path: Path | str,
    reset: Callable[[], Any] | None = None,
) -> Path:
    """Register a process-cached temporary directory for deterministic teardown.

    Directories registered here are removed by :func:`cleanup_process_tempdirs`
    during ``conftest.py::pytest_unconfigure`` and via an ``atexit`` backstop
    (covering ``python3 -m unittest`` runs). Optional ``reset`` callbacks clear
    module-level caches so subsequent calls rebuild cleanly in-process.
    """
    global _PROCESS_TEMPDIRS_ATEXIT_REGISTERED
    path_obj = Path(path)
    with _PROCESS_TEMPDIRS_LOCK:
        _PROCESS_TEMPDIRS.append((path_obj, reset))
        if not _PROCESS_TEMPDIRS_ATEXIT_REGISTERED:
            atexit.register(cleanup_process_tempdirs)
            _PROCESS_TEMPDIRS_ATEXIT_REGISTERED = True
    return path_obj


def rmtree_readonly(path: Path | str, *, ignore_errors: bool = False) -> None:
    """Remove a directory tree, clearing Windows read-only bits (e.g. .git/objects)."""
    import stat

    root_abs = os.path.abspath(os.fspath(path))

    def _clear_readonly(func: Any, target: str, _exc: Any) -> None:
        parent = os.path.dirname(os.fspath(target))
        if parent:
            parent_abs = os.path.abspath(parent)
            try:
                if os.path.commonpath([parent_abs, root_abs]) == root_abs:
                    os.chmod(parent, stat.S_IRWXU)
            except (OSError, ValueError):
                pass
        try:
            mode = (
                stat.S_IRWXU
                if os.path.isdir(target) and not os.path.islink(target)
                else stat.S_IWRITE | stat.S_IREAD
            )
            os.chmod(target, mode)
        except OSError:
            pass
        func(target)

    try:
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=_clear_readonly)
        else:
            shutil.rmtree(path, onerror=_clear_readonly)
    except OSError:
        if not ignore_errors:
            raise


def cleanup_process_tempdirs() -> list[Path]:
    """Remove all registered process-cached temporary directories and run reset callbacks."""
    with _PROCESS_TEMPDIRS_LOCK:
        entries = list(_PROCESS_TEMPDIRS)
        _PROCESS_TEMPDIRS.clear()

    cleaned: list[Path] = []
    for path_obj, reset in reversed(entries):
        if reset is not None:
            try:
                reset()
            except Exception:
                pass
        try:
            if path_obj.exists():
                rmtree_readonly(path_obj, ignore_errors=True)
        except Exception:
            pass
        cleaned.append(path_obj)
    return cleaned


def _conforming_orchestrator_path() -> Path:
    """Write a builder-generated conforming orchestrator IPD once per process.

    Consumers (`tests/test_ipd_lint.py` and `tests/test_ipd_schema.py`) bind
    ``CONFORMING_ORCHESTRATOR`` at import time, so the file is materialized into a
    process-isolated temporary directory (avoiding pytest-xdist worker collisions) and
    registered via :func:`register_process_tempdir` for deterministic teardown.
    """
    import tempfile

    try:
        from tests.record_builder import RecordBuilder
    except ModuleNotFoundError:
        from record_builder import RecordBuilder  # type: ignore[import-not-found]

    tmp_dir = Path(tempfile.mkdtemp(prefix="aw-conforming-orch-"))
    register_process_tempdir(tmp_dir)
    return Path(
        RecordBuilder(tmp_dir).plan(
            id6="fix000",
            kind="orchestrator",
            title="sample fixture (Set fixture, Order 0)",
            author="fixture",
            when="2026-08-03",
            set="fixture",
            order=0,
            status="draft",
        )
    )


CONFORMING_ORCHESTRATOR = _conforming_orchestrator_path()
INSTALLER = REPO_ROOT / "install-workflows.py"


def _source_workflows_root() -> Path:
    """The framework's OWN source workflow bundle, layout-aware.

    Canonical nested `.aw/system/workflows/` after the physical-layout migration; falls back
    to the legacy `.agents/workflows/` for a pre-migration checkout. Keeping this dual-aware
    lets the self-tests run before AND after the source repo is migrated.
    """

    aw = REPO_ROOT / ".aw" / "system" / "workflows"
    return aw if aw.is_dir() else REPO_ROOT / ".agents" / "workflows"


SOURCE_WORKFLOWS = _source_workflows_root()


def _source_plans_root() -> Path:
    """The framework's OWN source plans tree, layout-aware: `.aw/records/plans/` after the
    migration, else legacy `.agents/plans/`."""

    aw = REPO_ROOT / ".aw" / "records" / "plans"
    return aw if aw.is_dir() else REPO_ROOT / ".agents" / "plans"


SOURCE_PLANS = _source_plans_root()


def _source_docs_root() -> Path:
    """The framework's OWN source doc-types base, layout-aware. Consumers use ``SOURCE_DOCS/<type>``
    (e.g. ``/specs``). Order 07 (spec 20260817-35goj-giy58-01) FLATTENED the doc types out of ``docs/``:
    they now sit directly under ``.aw/records/`` (so the base is the records root). Falls back to the
    intermediate ``.aw/records/docs/`` and then legacy ``.agents/docs/`` for older/pre-migration trees."""

    flat = REPO_ROOT / ".aw" / "records"
    if (flat / "specs").is_dir():
        return flat
    nested = REPO_ROOT / ".aw" / "records" / "docs"
    if nested.is_dir():
        return nested
    return REPO_ROOT / ".agents" / "docs"


SOURCE_DOCS = _source_docs_root()
SCANNER = SOURCE_WORKFLOWS / "assess" / "tools" / "scan_secrets.py"
RUN_CHECKS = SOURCE_WORKFLOWS / "verify" / "tools" / "run_checks.py"
BENCH_ENV = SOURCE_WORKFLOWS / "benchmark" / "tools" / "bench_env.py"
SETUP_TOOLS = SOURCE_WORKFLOWS / "setup-repo" / "tools" / "setup_tools.py"
CONFORMANCE_HARNESS = (
    SOURCE_WORKFLOWS / "conformance" / "tools" / "conformance_harness.py"
)


# --------------------------------------------------------------------------------------
# Declare the execution ROLE a test exercises, instead of inheriting it (plan `65ken-jov71`).
# --------------------------------------------------------------------------------------

EXECUTION_ROLE_ENV = "AW_EXECUTION_ROLE"
ROLE_WORKER = "worker"


def execution_role(role: str | None):
    """Return a context manager that DECLARES the execution role for the current process.

    Pass ``role=None`` to assert the COORDINATOR role (the marker absent, which is what
    ``aw ipd begin``/``finalize`` require), or ``role="worker"`` to assert the managed-lane
    role that `AW-LIFECYCLE-ROLE-001` refuses. Either way the value is SET by the test
    rather than read from whatever launched pytest.

    WHY A TEST MUST DECLARE ITS ROLE, and why INHERITING is a defect in BOTH directions.
    The runners export ``AW_EXECUTION_ROLE=worker`` into an isolated execute turn
    (``oc_runipd.py``, ``agy_runipd.py``), and `ipd_lifecycle.run_begin`/`run_finalize`
    read the AMBIENT process environment (``worker_role_active(os.environ)``). So a test
    that drives those wrappers without declaring a role gets whichever role happened to
    launch the suite: it FAILS with the lifecycle refusal when a runner launched it, and
    PASSES in a human's shell, which makes it evidence about the environment rather than
    about the code. The mirror case is worse and is silent: a test ASSERTING the refusal
    while inheriting the marking passes VACUOUSLY, so a safety guard stops testing
    anything without any run going red to say so.

    Use this instead of a pytest fixture. Every affected test here is a
    ``unittest.TestCase`` method, into which pytest does NOT inject fixtures, so
    ``monkeypatch`` silently arrives as ``None``.

    Two shipped precedents this generalizes, and the shape to keep extending:

    * ``tests/test_orchestrator_retirement.py`` passes ``env={}`` EXPLICITLY into the
      lifecycle call, with the comment that "the suite itself may run inside a managed
      lane ... and a test that silently read os.environ would then refuse for the wrong
      reason and pass vacuously". Prefer that when the code under test accepts an ``env``
      mapping: an explicit argument beats any process-wide mutation.
    * ``tests/test_worker_role_refusal.py``'s ``_run_cli(role=...)`` normalizes the role on
      the env dict it hands to each subprocess. Prefer that when spawning a subprocess
      directly.

    This helper is for the remaining case, where the code under test reads the ambient
    environment itself (an in-process driver helper, or a CLI wrapper reached in-process)
    and takes no ``env`` parameter to thread a value through.

    Usage from a ``unittest.TestCase``::

        def setUp(self):
            self.enterContext(support.execution_role(None))  # coordinator

    On Python 3.10 or earlier, ``addCleanup`` the ``__exit__`` instead of ``enterContext``.
    """

    if role is None:
        return _PoppedEnv(EXECUTION_ROLE_ENV)
    return unittest.mock.patch.dict(os.environ, {EXECUTION_ROLE_ENV: role})


class _PoppedEnv:
    """Context manager that REMOVES one env var for its duration and restores it after.

    ``mock.patch.dict`` can only SET keys, and the coordinator role is expressed by the
    marker being ABSENT, so removal needs its own tiny manager. Restoring the prior value
    matters because the suite runs with ``-n auto``: a test that leaked a role change into
    its worker process would decide the role for every test that follows it there.
    """

    def __init__(self, name: str) -> None:
        self._name = name
        self._had = False
        self._prior: str | None = None

    def __enter__(self) -> None:
        self._had = self._name in os.environ
        self._prior = os.environ.get(self._name)
        os.environ.pop(self._name, None)
        return None

    def __exit__(self, *exc) -> bool:
        if self._had:
            os.environ[self._name] = self._prior or ""
        else:
            os.environ.pop(self._name, None)
        return False


def declare_execution_role(case, role: str | None = None):
    """Declare the execution role for one ``unittest.TestCase``, undone on teardown.

    The single line a test class needs, callable from ``setUp``::

        def setUp(self):
            support.declare_execution_role(self)          # coordinator (marker absent)
            support.declare_execution_role(self, "worker")  # managed-lane worker

    Entered immediately and unwound through ``addCleanup``, which works on every supported
    interpreter (``requires-python >= 3.9``); ``TestCase.enterContext`` is 3.11+ and so is
    deliberately not used. The unwind is what keeps the declaration from leaking into the
    next test in the same ``-n auto`` worker process.

    See :func:`execution_role` for why declaring the role beats inheriting it.
    """

    manager = execution_role(role)
    manager.__enter__()
    case.addCleanup(manager.__exit__, None, None, None)
    return manager


def coordinator_role():
    """Declare the COORDINATOR role: the marker absent, so lifecycle verbs are permitted.

    Thin alias for ``execution_role(None)``, for call sites where naming the role reads
    better than passing ``None``. See :func:`execution_role` for why declaring beats
    inheriting.
    """

    return execution_role(None)


def worker_role():
    """Declare the managed-lane WORKER role, which `AW-LIFECYCLE-ROLE-001` refuses.

    Use this in a test that ASSERTS the refusal, so it asserts against a role it SET. A
    refusal test that relies on the ambient value passes vacuously whenever the ambient
    value is not ``worker``. See :func:`execution_role`.
    """

    return execution_role(ROLE_WORKER)


def load_module(name: str, path: Path):
    """Import a Python file as a named module, registered in sys.modules.

    Registration is required so that decorators like @dataclass in the imported module
    can resolve `cls.__module__` (Python 3.12+/3.14 look the module up in sys.modules).
    """

    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_LOCAL_GIT_ENV_VARS: set[str] = {
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_CONFIG",
    "GIT_CONFIG_PARAMETERS",
    "GIT_CONFIG_COUNT",
    "GIT_OBJECT_DIRECTORY",
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_GRAFT_FILE",
    "GIT_INDEX_FILE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_REPLACE_REF_BASE",
    "GIT_PREFIX",
    "GIT_SHALLOW_FILE",
    "GIT_COMMON_DIR",
}
try:
    _res = subprocess.run(
        ["git", "rev-parse", "--local-env-vars"],
        capture_output=True,
        text=True,
        check=False,
    )
    if _res.returncode == 0:
        _LOCAL_GIT_ENV_VARS.update(
            line.strip() for line in _res.stdout.splitlines() if line.strip()
        )
except Exception:
    pass


def clean_git_env(env: dict[str, str] | None = None) -> dict[str, str]:
    """Return a copy of ``env`` (or ``os.environ``) with all local git environment variables removed.

    Removes every variable returned by ``git rev-parse --local-env-vars`` so child git processes
    always target the repository they are pointed at, never an inherited override.
    """

    merged = dict(os.environ if env is None else env)
    for var in _LOCAL_GIT_ENV_VARS:
        merged.pop(var, None)
    return merged


def git(
    cwd: Path, *args: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess:
    """Run a git command in cwd, returning the completed process."""

    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


_INIT_REPO_TEMPLATE: Path | None = None


def _reset_init_repo_template() -> None:
    global _INIT_REPO_TEMPLATE
    _INIT_REPO_TEMPLATE = None


def _get_init_repo_template() -> Path:
    """Lazily initialize one clean git repo template per process for fast `init_repo`."""
    global _INIT_REPO_TEMPLATE
    if _INIT_REPO_TEMPLATE is not None and (_INIT_REPO_TEMPLATE / ".git").is_dir():
        return _INIT_REPO_TEMPLATE

    import tempfile

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-init-repo-tpl-"))
    register_process_tempdir(tmp_root, reset=_reset_init_repo_template)
    tpl = tmp_root / "repo"
    tpl.mkdir(parents=True, exist_ok=True)
    c_env = clean_git_env()
    proc = git(tpl, "init", "-q", env=c_env)
    if proc.returncode != 0:
        raise RuntimeError(
            f"git init failed at {tpl} (exit {proc.returncode}): {proc.stderr.strip()}"
        )
    p_gitdir = git(tpl, "rev-parse", "--absolute-git-dir", env=c_env)
    expected_gitdir = (tpl / ".git").resolve()
    actual_gitdir = (
        Path(p_gitdir.stdout.strip()).resolve() if p_gitdir.returncode == 0 else None
    )
    if p_gitdir.returncode != 0 or actual_gitdir != expected_gitdir:
        raise RuntimeError(
            f"git rev-parse --absolute-git-dir at {tpl} resolved to {actual_gitdir} "
            f"(expected {expected_gitdir})"
        )
    git(tpl, "config", "--local", "user.email", "test@example.com", env=c_env)
    git(tpl, "config", "--local", "user.name", "Test", env=c_env)
    git(tpl, "config", "--local", "commit.gpgsign", "false", env=c_env)
    git(tpl, "config", "--local", "gc.auto", "0", env=c_env)
    git(tpl, "config", "--local", "maintenance.auto", "false", env=c_env)
    git(tpl, "config", "--local", "core.longpaths", "true", env=c_env)
    _INIT_REPO_TEMPLATE = tpl
    return _INIT_REPO_TEMPLATE


def init_repo(path: Path) -> Path:
    """Initialize a minimal git repo at path with a deterministic identity."""
    import shutil

    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise RuntimeError(f"git init failed at {path}: {exc}") from exc

    if not (path / ".git").exists():
        tpl = _get_init_repo_template()
        try:
            shutil.copytree(
                tpl / ".git",
                path / ".git",
                symlinks=True,
                ignore=shutil.ignore_patterns(
                    "maintenance.lock", "gc.pid", "auto-gc.pid"
                ),
            )
        except OSError as exc:
            raise RuntimeError(f"git init failed at {path}: {exc}") from exc
        return path

    c_env = clean_git_env()
    proc = git(path, "init", "-q", env=c_env)
    if proc.returncode != 0:
        raise RuntimeError(
            f"git init failed at {path} (exit {proc.returncode}): {proc.stderr.strip()}"
        )
    p_gitdir = git(path, "rev-parse", "--absolute-git-dir", env=c_env)
    expected_gitdir = (path / ".git").resolve()
    actual_gitdir = (
        Path(p_gitdir.stdout.strip()).resolve() if p_gitdir.returncode == 0 else None
    )
    if p_gitdir.returncode != 0 or actual_gitdir != expected_gitdir:
        raise RuntimeError(
            f"git rev-parse --absolute-git-dir at {path} resolved to {actual_gitdir} "
            f"(expected {expected_gitdir})"
        )
    git(path, "config", "--local", "user.email", "test@example.com", env=c_env)
    git(path, "config", "--local", "user.name", "Test", env=c_env)
    git(path, "config", "--local", "commit.gpgsign", "false", env=c_env)
    git(path, "config", "--local", "gc.auto", "0", env=c_env)
    git(path, "config", "--local", "maintenance.auto", "false", env=c_env)
    git(path, "config", "--local", "core.longpaths", "true", env=c_env)
    return path


_TEMPLATE_GIT_REPOS: dict[tuple[str, bool], Path] = {}


def _get_template_git_repo(*, with_commit: bool = True, branch: str = "main") -> Path:
    """Lazily initialize one clean git repo template per ``(branch, with_commit)`` per process.

    Extends :func:`_get_init_repo_template`'s safe initialization pattern: strips all local git
    environment variables via :func:`clean_git_env`, verifies ``rev-parse --absolute-git-dir``
    points strictly at the template directory before writing ``--local`` config, optionally
    creates an empty initial commit, and registers ``atexit`` cleanup for the process-private
    temporary directory.
    """
    key = (branch, with_commit)
    cached = _TEMPLATE_GIT_REPOS.get(key)
    if cached is not None and (cached / ".git").is_dir():
        return cached

    import tempfile

    tmp_root = Path(tempfile.mkdtemp(prefix="aw-template-git-repo-"))
    register_process_tempdir(
        tmp_root, reset=lambda k=key: _TEMPLATE_GIT_REPOS.pop(k, None)
    )
    tpl = tmp_root / "repo"
    tpl.mkdir(parents=True, exist_ok=True)
    c_env = clean_git_env()

    proc = git(tpl, "init", "-q", "-b", branch, env=c_env)
    if proc.returncode != 0:
        raise RuntimeError(
            f"git init failed at {tpl} (exit {proc.returncode}): {proc.stderr.strip()}"
        )

    p_gitdir = git(tpl, "rev-parse", "--absolute-git-dir", env=c_env)
    expected_gitdir = (tpl / ".git").resolve()
    actual_gitdir = (
        Path(p_gitdir.stdout.strip()).resolve() if p_gitdir.returncode == 0 else None
    )
    if p_gitdir.returncode != 0 or actual_gitdir != expected_gitdir:
        raise RuntimeError(
            f"git rev-parse --absolute-git-dir at {tpl} resolved to {actual_gitdir} "
            f"(expected {expected_gitdir})"
        )

    for cfg_key, cfg_val in (
        ("user.email", "test@example.com"),
        ("user.name", "Test"),
        ("commit.gpgsign", "false"),
        ("gc.auto", "0"),
        ("maintenance.auto", "false"),
        ("core.longpaths", "true"),
    ):
        cfg_proc = git(tpl, "config", "--local", cfg_key, cfg_val, env=c_env)
        if cfg_proc.returncode != 0:
            raise RuntimeError(
                f"git config --local {cfg_key} failed at {tpl} "
                f"(exit {cfg_proc.returncode}): {cfg_proc.stderr.strip()}"
            )

    if with_commit:
        commit_proc = git(tpl, "commit", "-q", "--allow-empty", "-m", "init", env=c_env)
        if commit_proc.returncode != 0:
            raise RuntimeError(
                f"git commit failed at {tpl} (exit {commit_proc.returncode}): "
                f"{commit_proc.stderr.strip()}"
            )

    _TEMPLATE_GIT_REPOS[key] = tpl
    return tpl


def clone_template_git_repo(
    dest: Path,
    *,
    with_commit: bool = True,
    branch: str = "main",
) -> Path:
    """Clone a worker-cached git repository template into ``dest`` with zero per-test git spawns.

    Creates ``dest`` (including missing parents) if absent, copies the cached template via
    ``shutil.copytree(..., symlinks=True, dirs_exist_ok=True)`` so existing files in ``dest``
    are preserved, and returns ``Path(dest)``.
    """
    import shutil

    tpl = _get_template_git_repo(with_commit=with_commit, branch=branch)
    dest_path = Path(dest)
    dest_path.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        tpl,
        dest_path,
        symlinks=True,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"),
    )
    return dest_path


def run_installer(repo: Path, *extra: str) -> subprocess.CompletedProcess:
    """Run the installer against a target repo, from the repo's own source tree."""

    return subprocess.run(
        [sys.executable, str(INSTALLER), "--repo", str(repo), *extra],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        check=False,
    )


def run_tool(
    tool: Path, *args: str, cwd: Path | None = None
) -> subprocess.CompletedProcess:
    """Run one of the framework's Python tools with args."""

    return subprocess.run(
        [sys.executable, str(tool), *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        check=False,
    )


def pinned_env(env: dict[str, str] | None = None) -> dict[str, str]:
    """Return a copy of ``env`` (or ``os.environ``) with ``REPO_ROOT`` prepended to ``PYTHONPATH`` if absent."""

    merged_env = dict(os.environ) if env is None else dict(env)
    merged_env.setdefault("PYTHONUTF8", "1")
    merged_env.setdefault("PYTHONIOENCODING", "utf-8")
    if os.name == "nt":
        if "HOME" in merged_env and "USERPROFILE" not in merged_env:
            merged_env["USERPROFILE"] = merged_env["HOME"]
        for k in (
            "SYSTEMROOT",
            "PATH",
            "COMSPEC",
            "PATHEXT",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "HOMEDRIVE",
            "HOMEPATH",
            "APPDATA",
            "LOCALAPPDATA",
            "USERNAME",
        ):
            if k not in merged_env and k in os.environ:
                merged_env[k] = os.environ[k]
    existing_pp = merged_env.get("PYTHONPATH", "")
    root_str = str(REPO_ROOT)
    if root_str not in existing_pp.split(os.pathsep):
        merged_env["PYTHONPATH"] = f"{root_str}{os.pathsep}{existing_pp}".rstrip(
            os.pathsep
        )
    return merged_env


def run_cli(
    *args: str | list[str] | tuple[str, ...],
    cwd: Path | str | None = None,
    env: dict[str, str] | None = None,
    module: str = "agent_workflows",
    **kwargs,
) -> subprocess.CompletedProcess:
    """Run the ``agent_workflows`` CLI in a subprocess pinned to THIS tree via ``PYTHONPATH``.

    Ensures that subprocess CLI invocations resolve ``agent_workflows`` from the repository
    containing this test suite (``REPO_ROOT``) rather than an editable install pin in
    site-packages or the parent checkout (IPD `99fut-mij16`, bug `40fev-yan31`).
    """

    merged_env = pinned_env(env)
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("text", True)
    if kwargs.get("text"):
        kwargs.setdefault("encoding", "utf-8")
        kwargs.setdefault("errors", "replace")
    kwargs.setdefault("check", False)

    cli_args: list[str] = []
    for arg in args:
        if isinstance(arg, (list, tuple)):
            cli_args.extend(str(a) for a in arg)
        else:
            cli_args.append(str(arg))

    return subprocess.run(
        [sys.executable, "-m", module, *cli_args],
        cwd=str(cwd) if cwd is not None else None,
        env=merged_env,
        **kwargs,
    )


@dataclass
class RunResult:
    argv: list[str]
    returncode: int
    stdout: str
    stderr: str


def _pinned_env(
    *,
    env: dict[str, str] | None = None,
    force_color: bool = False,
    no_color: bool = False,
    ascii_only: bool = False,
    columns: str = "80",
    env_overrides: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build a deterministic environment for CLI conformance and in-process runs.

    When ``env`` is None, starts from ``os.environ`` and strips ambient color/ASCII/Zellij
    variables before pinning ``COLUMNS``, ``TERM``, and ``PYTHONIOENCODING``. When ``env`` is
    provided, preserves its keys and fills missing defaults. ``PYTHONPATH`` is pinned to
    ``REPO_ROOT`` and ``env_overrides`` are applied last.
    """
    if env is None:
        merged = dict(os.environ)
        merged.pop("FORCE_COLOR", None)
        merged.pop("NO_COLOR", None)
        merged.pop("AW_ASCII_ONLY", None)
        merged.pop("FORCE_ASCII", None)
        for _zkey in ("ZELLIJ", "ZELLIJ_SESSION_NAME", "ZELLIJ_PANE_ID"):
            merged.pop(_zkey, None)
        merged["COLUMNS"] = columns
        merged["TERM"] = "xterm-256color"
        merged["PYTHONIOENCODING"] = "utf-8"
    else:
        merged = dict(env)
        merged.setdefault("COLUMNS", columns)
        merged.setdefault("TERM", "xterm-256color")
        merged.setdefault("PYTHONIOENCODING", "utf-8")

    if force_color:
        merged["FORCE_COLOR"] = "1"
    if no_color:
        merged["NO_COLOR"] = "1"
    if ascii_only:
        merged["AW_ASCII_ONLY"] = "1"

    # Always pin PYTHONPATH to REPO_ROOT (prepended to any existing value) so
    # subprocesses launched with cwd outside this checkout import this worktree's package (F-13).
    existing_pp = merged.get("PYTHONPATH", "")
    root_str = str(REPO_ROOT)
    parts = [p for p in existing_pp.split(os.pathsep) if p] if existing_pp else []
    if not parts or parts[0] != root_str:
        merged["PYTHONPATH"] = (
            f"{root_str}{os.pathsep}{existing_pp}" if existing_pp else root_str
        )

    if env_overrides:
        merged.update(env_overrides)
    return merged


def run_cli_inproc(
    *args: str | Sequence[str],
    cwd: Path | str | None = None,
    env: dict[str, str] | None = None,
    env_overrides: dict[str, str] | None = None,
    input: str | None = None,
    preserve_stdin: bool = False,
    force_color: bool = False,
    no_color: bool = False,
    ascii_only: bool = False,
    columns: str = "80",
    encoding: str = "utf-8",
) -> RunResult:
    """Execute ``agent_workflows.cli.main(argv)`` in-process with a pinned env and captured I/O.

    Accepts either a single sequence (``run_cli_inproc(["cmd", ...])``) or positional varargs
    (``run_cli_inproc("cmd", ...)``, matching :func:`run_cli`). Saves and restores
    ``os.getcwd()``, ``os.environ``, ``sys.argv``, and ``sys.stdin`` in a ``finally`` block,
    redirects stdout/stderr to ``io.StringIO``, and maps ``SystemExit`` to an integer return code.
    When ``preserve_stdin`` is True and ``input`` is None, leaves the caller's ``sys.stdin`` intact
    during the call while still restoring ``sys.stdin`` in ``finally``.
    """
    from agent_workflows import cli

    cli_args: list[str] = []
    for arg in args:
        if isinstance(arg, Sequence) and not isinstance(arg, (str, bytes)):
            cli_args.extend(str(a) for a in arg)
        else:
            cli_args.append(str(arg))

    old_cwd = os.getcwd()
    old_env = dict(os.environ)
    old_argv = list(sys.argv)
    old_stdin = sys.stdin

    effective_cwd = str(REPO_ROOT) if cwd is None else str(cwd)
    try:
        pinned = _pinned_env(
            env=env,
            force_color=force_color,
            no_color=no_color,
            ascii_only=ascii_only,
            columns=columns,
            env_overrides=env_overrides,
        )
        os.environ.clear()
        os.environ.update(pinned)

        os.chdir(effective_cwd)
        sys.argv = ["agent_workflows", *cli_args]
        if input is not None:
            sys.stdin = io.StringIO(input)
        elif not preserve_stdin:
            sys.stdin = io.StringIO("")

        out = io.StringIO()
        err = io.StringIO()
        code: int | Any | None = None
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main(list(cli_args))
            except SystemExit as exc:
                code = exc.code

        if code is None:
            returncode = 0
        elif isinstance(code, int):
            returncode = code
        else:
            returncode = 1

        out_str = out.getvalue().replace("\r\n", "\n")
        err_str = err.getvalue().replace("\r\n", "\n")
        return RunResult(
            argv=list(cli_args), returncode=returncode, stdout=out_str, stderr=err_str
        )
    finally:
        sys.stdin = old_stdin
        try:
            os.chdir(old_cwd)
        except Exception:
            pass
        os.environ.clear()
        os.environ.update(old_env)
        sys.argv = old_argv


_INPROC_PINNED_CLI_LOCK = threading.RLock()


@contextlib.contextmanager
def inproc_pinned_cli():
    """Opt-in context manager dispatching pinned internal ``agent_workflows`` CLI runs in-process.

    Wraps :func:`subprocess.run` only while entered and restores the previous callable
    unconditionally on exit, supporting nested entry cleanly. Intercepts an invocation only when
    all safety guards hold: non-shell ``list``/``tuple`` command containing ``"-c"`` immediately
    followed by ``agent_workflows.runner_shared._AW_PIN_BOOTSTRAP``, running on the main thread,
    no active statusline ticker thread running, effective ``cwd`` without a shadowing
    ``agent_workflows/__init__.py`` package outside ``REPO_ROOT``, text mode enabled, no ``bytes``
    ``input``, and no custom stream redirections or ``subprocess.STDOUT``. Every other call passes
    straight through to the wrapped ``subprocess.run``.
    """
    from agent_workflows import render_stream, runner_shared

    orig_run = subprocess.run
    bootstrap = runner_shared._AW_PIN_BOOTSTRAP
    repo_root_resolved = REPO_ROOT.resolve()

    def _wrapped_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        if len(args) > 1:
            return orig_run(*args, **kwargs)
        if len(args) == 1:
            cmd = args[0]
        elif "args" in kwargs:
            cmd = kwargs["args"]
        else:
            return orig_run(*args, **kwargs)

        if kwargs.get("shell") or not isinstance(cmd, (list, tuple)):
            return orig_run(*args, **kwargs)
        bootstrap_idx = -1
        for idx in range(len(cmd) - 1):
            if cmd[idx] == "-c" and cmd[idx + 1] == bootstrap:
                bootstrap_idx = idx + 1
                break
        if bootstrap_idx < 0:
            return orig_run(*args, **kwargs)

        if threading.current_thread() is not threading.main_thread():
            return orig_run(*args, **kwargs)

        active_statusline = getattr(render_stream, "_ACTIVE_STATUSLINE", None)
        if active_statusline is not None:
            sl_thread = getattr(active_statusline, "_thread", None)
            if sl_thread is not None and sl_thread.is_alive():
                return orig_run(*args, **kwargs)

        is_text_mode = bool(
            kwargs.get("text")
            or kwargs.get("universal_newlines")
            or kwargs.get("encoding") is not None
            or kwargs.get("errors") is not None
        )
        if not is_text_mode:
            return orig_run(*args, **kwargs)

        inp = kwargs.get("input")
        if inp is not None and not isinstance(inp, str):
            return orig_run(*args, **kwargs)

        stdin_arg = kwargs.get("stdin")
        stdout_arg = kwargs.get("stdout")
        stderr_arg = kwargs.get("stderr")
        if stdin_arg not in (None, subprocess.DEVNULL):
            return orig_run(*args, **kwargs)
        if stdout_arg not in (None, subprocess.PIPE):
            return orig_run(*args, **kwargs)
        if stderr_arg not in (None, subprocess.PIPE):
            return orig_run(*args, **kwargs)
        if kwargs.get("capture_output") and (
            stdout_arg is not None or stderr_arg is not None
        ):
            return orig_run(*args, **kwargs)

        cwd_arg = kwargs.get("cwd")
        effective_cwd = Path.cwd() if cwd_arg is None else Path(cwd_arg)
        if not effective_cwd.is_dir():
            return orig_run(*args, **kwargs)
        if (
            effective_cwd / "agent_workflows" / "__init__.py"
        ).is_file() and effective_cwd.resolve() != repo_root_resolved:
            return orig_run(*args, **kwargs)

        cli_args = [str(a) for a in cmd[bootstrap_idx + 1 :]]
        env_arg = kwargs.get("env")
        call_env = dict(os.environ) if env_arg is None else dict(env_arg)
        call_input = inp if isinstance(inp, str) else ""

        with _INPROC_PINNED_CLI_LOCK:
            res = run_cli_inproc(
                cli_args,
                cwd=effective_cwd,
                env=call_env,
                env_overrides={"AW_PINNED_CHILD": "1"},
                input=call_input,
            )

        proc = subprocess.CompletedProcess(
            args=list(cmd),
            returncode=res.returncode,
            stdout=res.stdout,
            stderr=res.stderr,
        )
        if kwargs.get("check") and res.returncode != 0:
            raise subprocess.CalledProcessError(
                res.returncode,
                list(cmd),
                output=res.stdout,
                stderr=res.stderr,
            )
        return proc

    subprocess.run = _wrapped_run  # type: ignore[assignment]
    try:
        yield
    finally:
        subprocess.run = orig_run


def run_installer_inproc(
    repo: Path,
    *extra: str,
    cwd: Path | str | None = None,
    env: dict[str, str] | None = None,
    env_overrides: dict[str, str] | None = None,
    input: str | None = None,
) -> RunResult:
    """Execute ``agent_workflows.engine.main(["--repo", str(repo), *extra])`` in-process.

    Saves and restores ``os.getcwd()``, ``os.environ``, ``sys.argv``, and ``sys.stdin`` in a
    ``finally`` block, captures stdout and stderr via ``io.StringIO``, feeds
    ``io.StringIO("" if input is None else input)`` to ``sys.stdin`` (matching
    ``subprocess.DEVNULL`` when ``input`` is None), and maps ``SystemExit`` to a subprocess-like
    return code (writing non-integer exit messages to captured stderr).
    """
    from agent_workflows import engine

    installer_args = ["--repo", str(repo), *(str(a) for a in extra)]

    old_cwd = os.getcwd()
    old_env = dict(os.environ)
    old_argv = list(sys.argv)
    old_stdin = sys.stdin

    effective_cwd = str(REPO_ROOT) if cwd is None else str(cwd)
    try:
        pinned = _pinned_env(env=env, env_overrides=env_overrides)
        os.environ.clear()
        os.environ.update(pinned)

        os.chdir(effective_cwd)
        sys.argv = [str(INSTALLER), *installer_args]
        sys.stdin = io.StringIO("" if input is None else input)

        out = io.StringIO()
        err = io.StringIO()
        code: int | Any | None = None
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = engine.main(list(installer_args))
            except SystemExit as exc:
                code = exc.code
                if code is not None and not isinstance(code, int):
                    err.write(f"{code}\n")

        if code is None:
            returncode = 0
        elif isinstance(code, int):
            returncode = int(code)
        else:
            returncode = 1

        out_str = out.getvalue().replace("\r\n", "\n")
        err_str = err.getvalue().replace("\r\n", "\n")
        return RunResult(
            argv=list(installer_args),
            returncode=returncode,
            stdout=out_str,
            stderr=err_str,
        )
    finally:
        sys.stdin = old_stdin
        try:
            os.chdir(old_cwd)
        except Exception:
            pass
        os.environ.clear()
        os.environ.update(old_env)
        sys.argv = old_argv


# ==================================================================================================
# THE ONE PLAN FIXTURE BUILDER
# ==================================================================================================
#
# WHY THIS EXISTS, measured rather than asserted. Twenty-one test files each carried their OWN private
# copy of "write a throwaway plan", and they were near-identical: most called
# `ipd_authoring.build_skeleton` and then line-patched `- Status:`, `- Scope-Paths:` and
# `- Item-Dependencies:` in the same way. When `planprio` (`17mox-xoc89`) made `Priority` and `Work-Kind`
# REQUIRED at the ready-to-execute gate, all twenty-one broke at once: 175 failed, 8686 passed. One
# rule change, twenty-one files to repair, because the shape was duplicated twenty-one times.
#
# THE SCAFFOLD IS NOT THE PROBLEM AND MUST NOT BE "FIXED". `build_skeleton` correctly emits
# `- Priority: unresolved` / `- Work-Kind: unresolved`: a DRAFT has not decided them yet, and the
# sentinel is what makes the gate refuse an unfinished plan. A fixture that wants to be
# EXECUTION-READY is the thing that must resolve them, exactly as a human author would.
#
# WHY REAL VALUES AND NOT THE `grandfathered` SENTINEL (maintainer decision, 2026-09-24). Both satisfy
# the gate, but `grandfathered` is advisory-satisfied rather than silent, so every fixture would carry a
# permanent "a re-reviewed or new plan should declare a real priority" nudge that nobody will ever
# action; and the sentinel ASSERTS the plan predates the rule, which is false for a plan created
# milliseconds ago in a temp directory. `grandfathered` stays reserved for the legacy corpus it was
# designed for, and for the handful of tests that assert grandfathering itself.
READY_PLAN_PRIORITY = "medium"
READY_PLAN_WORK_KIND = "chore"


def ready_plan_text(
    *,
    plan_id: str = "abc123",
    kind: str = "child",
    title: str = "demo",
    author: str = "tester",
    when: str = "2026-08-24",
    set_name: str = "demo",
    order: int = 1,
    status: str = "approved",
    scope_paths: str = "agent_workflows/demo.py, tests/test_demo.py",
    item_dependencies: str = "none",
    priority: str | None = None,
    work_kind: str | None = None,
    approval: str | None = "2026-08-24, human: approved",
    readiness: str | None = "go-pending-approval",
) -> str:
    """A plan that lints CONFORMING at the `pre-execution` checkpoint.

    BUILT FROM THE REAL GENERATOR (`ipd_authoring.build_skeleton`) rather than from a hand-written
    string, so a change to the authored skeleton reaches every fixture instead of drifting away from
    twenty-one hand-maintained copies. Then it resolves exactly the fields a DRAFT leaves open and an
    execution-ready plan must decide:

      * `Status:`             -> `approved` (overridable), because the gate fires for a plan whose
                                persisted status is in `READY_TO_EXECUTE` regardless of checkpoint.
      * `Scope-Paths:`        -> real paths, since the scaffold emits a `TODO` placeholder.
      * `Item-Dependencies:`  -> `none`, since the scaffold emits `unresolved`, which is correctly
                                blocked at `pre-execution`.
      * `Priority:`/`Work-Kind:` -> real vocabulary values, since the scaffold emits `unresolved`.
      * `Approval:`           -> added BESIDE `Status:` when the status is at the gate, because
                                `IPD-M104` requires an approval attestation whenever `Status` is
                                `approved` and the scaffold (a draft) carries none. Pass
                                `approval=None` to omit it and test that refusal.
      * `Readiness:`          -> added BESIDE `Status:` when the status is reviewed or at the gate,
                                because `IPD-M113` requires it there, together with a `/plan-review`
                                line in `## Workflow history` so `IPD-M107` accepts it as attested.
                                Pass `readiness=None` to omit both and test that refusal.

    `priority` and `work_kind` are OVERRIDABLE so a test asserting the gate's own behavior can pass
    `"unresolved"`, `"grandfathered"`, or a bogus value and get the refusal it is testing. Passing
    `None` (the default) means "resolve it to a real value", which is what a conforming fixture wants.
    """

    from tests.record_builder import RecordBuilder

    eff_approval = approval if status in ("approved", "auto-approved") else None
    eff_readiness = (
        readiness if status in ("reviewed", "approved", "auto-approved") else None
    )
    return str(
        RecordBuilder().plan(
            plan_id=plan_id,
            kind=kind,
            title=title,
            author=author,
            when=when,
            set_name=set_name,
            order=order,
            status=status,
            scope_paths=scope_paths,
            item_dependencies=item_dependencies,
            priority=priority or READY_PLAN_PRIORITY,
            work_kind=work_kind or READY_PLAN_WORK_KIND,
            approval=eff_approval,
            readiness=eff_readiness,
            text_only=True,
        )
    )


def scope_drift_repo(
    path: Path,
    *,
    scope_paths: str | Sequence[str] = "src/demo.py",
    plan_id: str = "abc123",
    write_receipt: bool = True,
    plan_dir: str | Path = "pending",
) -> tuple[Path, Path]:
    """Build a complete scope-drift test subject repository, returning ``(repo_root, lane_path)``.

    Arranges a minimal git repo via :func:`init_repo`, writes a ``.gitignore`` containing
    both ``.aw/state/`` and ``.aw/worktrees/`` (giving the fixture repo the shape a real
    managed repo has, and keeping main-tree dirty assertions in tests like E-06 readable and
    clean of ungitignored runtime scratch; note that ``check_scope_drift`` excludes both prefixes
    unconditionally in its own comprehension, so the gitignore is for fixture shape and clean
    main porcelain rather than keeping the lane out of the delta), writes an approved plan
    carrying ``plan_id`` and ``scope_paths`` under ``plan_dir`` (relative to the plans root),
    commits, captures HEAD as the frozen base, writes an atomic begin receipt at that base using
    :func:`agent_workflows.ipd_lifecycle.receipt_path_for` (when ``write_receipt=True``),
    and allocates a dedicated lane worktree cut at that base commit via
    :func:`agent_workflows.worktree_lease.allocate_worktree`.

    WHY CHANGES BELONG IN THE LANE (PRECONDITION OF THE RULE, NOT FIXTURE SCAFFOLDING):
    ``check_scope_drift`` measures the plan's ISOLATED LANE and reports nothing at all
    for a plan without one. A change placed in the main checkout is INVISIBLE to it, so any
    assertion built in the main tree passes vacuously for a reason unrelated to its subject.

    Authority recorded in the rule itself: ``check_scope_drift``'s docstring section
    "WHICH TREE IS MEASURED IS PART OF THE RULE" (rcptstale `45feg-toh77`, backlog `83ken-kor75`,
    maintainer ruling 2026-09-10), and the accepted cost it names: hand work in a shared
    main checkout gets no advisory at all. Callers must place modifications in the returned
    lane path rather than the main repo root, unless explicitly testing main-tree non-advisory
    behavior.
    """
    from agent_workflows import ipd_lifecycle as _life
    from agent_workflows import worktree_lease as _lease

    root = init_repo(path)
    (root / ".gitignore").write_text(".aw/state/\n.aw/worktrees/\n", encoding="utf-8")

    from tests.record_builder import RecordBuilder

    scope_paths_str = (
        scope_paths if isinstance(scope_paths, str) else ", ".join(scope_paths)
    )
    plan_dir_str = str(plan_dir).strip("/")
    plan_rel = f"plans/{plan_dir_str}/20260901-demo-01-{plan_id}-demo.ipd.md"
    if plan_dir_str in (
        "pending",
        "executed",
        "superseded",
        "not-executed",
        "reusable",
    ):
        RecordBuilder(root).plan(
            id6=plan_id,
            when="2026-09-01",
            set="demo",
            order=1,
            slug="demo",
            status="approved",
            scope_paths=scope_paths_str,
            approval="2026-08-24, human: approved",
            readiness="go-pending-approval",
            disposition=plan_dir_str,
        )
    else:
        plan_content = ready_plan_text(
            plan_id=plan_id,
            when="2026-09-01",
            set_name="demo",
            order=1,
            scope_paths=scope_paths_str,
            status="approved",
        )
        # Strip mirror/banner so materialize applies the canonical mirror cleanly.
        from agent_workflows import artifact_meta as _meta

        body_only = _meta._strip_leading_yaml_mirror(plan_content)
        RecordBuilder(root).materialize(
            "ipd",
            id6=plan_id,
            fields={
                "status": "approved",
                "plan_role": "child",
                "title": "demo",
                "author": "tester",
                "set": "demo",
                "order": 1,
                "scope_paths": scope_paths_str,
                "item_dependencies": "none",
                "priority": READY_PLAN_PRIORITY,
                "work_kind": READY_PLAN_WORK_KIND,
                "highest_e_allocated": "01",
                "approval": "2026-08-24, human: approved",
            },
            body=body_only,
            destination=plan_rel,
            events=[
                {
                    "op": "review",
                    "round": 1,
                    "review_kind": "gate",
                    "verdict": "APPROVE",
                    "readiness": "go-pending-approval",
                    "observed_day": "2026-09-01",
                    "reviewer": "tester",
                    "message": "APPROVE",
                }
            ],
        )

    git(root, "add", "-A")
    git(root, "commit", "-m", "initial", "-q")
    base = git(root, "rev-parse", "HEAD").stdout.strip()

    if write_receipt:
        rcpt_path = _life.receipt_path_for(root, plan_id)
        rcpt_path.parent.mkdir(parents=True, exist_ok=True)
        rcpt_data = {
            "schema_version": 2,
            "kind": "ipd_begin_receipt",
            "plan_id": plan_id,
            "base_head": base,
        }
        rcpt_path.write_text(json.dumps(rcpt_data), encoding="utf-8")

    handle = _lease.allocate_worktree(root, plan_id, base_commit=base)
    return root, handle.path


def make_fake_executable(path: Path, source: str) -> Path:
    """Write ``source`` (a Python program) as a DIRECTLY EXECUTABLE file and return what to invoke.

    POSIX: a ``#!<this interpreter>`` script at ``path``, chmod 0755, returned as-is.

    WINDOWS: ``CreateProcess`` ignores shebang lines (it only runs ``.exe``/``.com``, and hands
    ``.bat``/``.cmd`` to ``cmd.exe``, which mangles multi-line arguments such as a prompt), so a
    ``#!`` script fails with ``WinError 193``. Instead build a real ``<path>.exe`` the same way pip
    builds console scripts (``opencode.exe`` included): distlib's launcher stub, then a ``#!`` line
    naming this interpreter, then a zip whose ``__main__.py`` is ``source``. The launcher passes argv
    through untouched, so the product's own argv handling is exercised exactly as on POSIX.
    """

    path = Path(path)
    body = source.lstrip()
    if body.startswith("#!"):
        body = body.split("\n", 1)[1] if "\n" in body else ""
    if os.name != "nt":
        path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
        path.chmod(0o755)
        return path

    return _write_windows_launcher(path, body)


def _write_windows_launcher(path: Path, body: str) -> Path:
    """The Windows half of :func:`make_fake_executable`; callable on any OS so it can be unit-checked."""

    import io
    import struct
    import zipfile

    from pip._vendor import distlib

    bits = 64 if struct.calcsize("P") == 8 else 32
    launcher = (Path(distlib.__file__).parent / f"t{bits}.exe").read_bytes()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("__main__.py", body)
    exe = path.with_suffix(".exe") if path.suffix.lower() != ".exe" else path
    shebang = f"#!{sys.executable}\r\n".encode("utf-8")
    exe.write_bytes(launcher + shebang + buf.getvalue())
    return exe


# --------------------------------------------------------------------------------------
# Bounded section extractors for the test suite (IPD `25xun-son70`).
# --------------------------------------------------------------------------------------


class SectionBoundError(AssertionError):
    """Raised when a section boundary cannot be located or is invalid.

    Subclasses ``AssertionError`` so a refusal reports as a test FAILURE rather than an
    ERROR (the assertion cannot be made, not that the helper crashed), and cannot be
    swallowed by an ``except Exception`` in a caller's cleanup path.
    """


def _find_marker(
    text: str,
    marker: str,
    start: int = 0,
    *,
    anchored: bool = True,
) -> tuple[int, int] | None:
    if not isinstance(marker, str):
        raise TypeError(f"marker must be str, got {type(marker).__name__}")
    if not isinstance(text, str):
        raise TypeError(f"text must be str, got {type(text).__name__}")
    if not marker:
        raise ValueError("marker cannot be empty")

    if anchored:
        m = re.compile(r"(?m)^" + re.escape(marker)).search(text, start)
        return (m.start(), m.end()) if m else None
    idx = text.find(marker, start)
    return (idx, idx + len(marker)) if idx != -1 else None


def section(
    text: str,
    start_marker: str,
    end_marker: str,
    *,
    anchored: bool = True,
    include_end: bool = False,
) -> str:
    """Extract bounded text between ``start_marker`` and ``end_marker``, refusing on missing bounds.

    Returns ``text[start:end]`` (or through ``end_marker`` when ``include_end=True``).
    The extracted section includes ``start_marker``; this deliberately differs from
    production helper ``attention._history_section_lines`` (which returns body lines stripped
    of the heading line), because test callers typically assert on the heading or index
    relative to the marker.

    Refuses rather than falls back:
    - If ``start_marker`` is absent, raises :class:`SectionBoundError` naming the marker.
    - If ``end_marker`` is absent after ``start_marker``, raises :class:`SectionBoundError`
      stating that the section extent is unknown, that unrelated later additions would enter it,
      and that :func:`final_section` is the remedy for a genuinely terminal section.

    Markers are literal strings (no regex patterns are accepted, preventing unbounded reads
    via patterns like ``.*``).

    Matching is line-anchored by default (``anchored=True``), matching at line start
    (``(?m)^`` + ``re.escape``). This fixes a measured defect where body prose quotes a heading
    before the real heading. Tracked ``.md`` files containing ``## Workflow history`` where an
    unanchored ``.find`` diverges from a line-anchored match numbered 33 of 1806 at authoring,
    104 of 1891 at review, and 122 of 3077 at execution.

    The anchored default produces three distinct outcomes:
    1. Anchored match found: starts extraction at the real line-anchored heading.
    2. Marker exists only in prose: anchored search finds nothing and raises
       :class:`SectionBoundError` on the start marker, pointing at ``anchored=False``.
       (Review measured 66 such files; execution measured 80).
    3. ``anchored=False`` restores substring search behavior and its attendant defect.

    The ``anchored=False`` escape exists for callers that intentionally do unanchored matching,
    notably ``tests/test_merge_conflict_sendback.py`` which lowercases its subject before
    splitting (searching for ``## conflict details``, which no line in the original text starts with).
    """
    start_span = _find_marker(text, start_marker, 0, anchored=anchored)
    if start_span is None:
        if anchored and start_marker in text:
            raise SectionBoundError(
                f"start marker {start_marker!r} not found at line start (marker exists unanchored; "
                f"pass anchored=False if matching in prose was intended)"
            )
        raise SectionBoundError(f"start marker {start_marker!r} not found in text")

    search_start = start_span[1]
    end_span = _find_marker(text, end_marker, search_start, anchored=anchored)
    if end_span is None:
        if anchored and end_marker in text[search_start:]:
            raise SectionBoundError(
                f"end marker {end_marker!r} not found at line start after start marker {start_marker!r}: "
                f"section extent is unknown (marker exists unanchored; pass anchored=False if matching in prose was intended; "
                f"an unrelated later change would enter it; use final_section to declare a genuinely terminal section)"
            )
        raise SectionBoundError(
            f"end marker {end_marker!r} not found after start marker {start_marker!r}: "
            f"section extent is unknown (an unrelated later change would enter it; "
            f"use final_section to declare a genuinely terminal section)"
        )

    start = start_span[0]
    end = end_span[1] if include_end else end_span[0]
    return text[start:end]


def final_section(
    text: str,
    start_marker: str,
    *,
    next_marker: str,
    anchored: bool = True,
) -> str:
    """Extract a terminal section from ``start_marker`` to end of text, refusing if followed by ``next_marker``.

    This provides an honest declaration that a section runs to the end of input, and fails
    with :class:`SectionBoundError` naming the offset if a subsequent section is introduced,
    falsifying the terminal premise.

    Unlike unbounded slicing (``text[start:]``), which silently absorbs subsequent sections,
    ``final_section`` detects when the section is no longer terminal.
    """
    start_span = _find_marker(text, start_marker, 0, anchored=anchored)
    if start_span is None:
        if anchored and start_marker in text:
            raise SectionBoundError(
                f"start marker {start_marker!r} not found at line start (marker exists unanchored; "
                f"pass anchored=False if matching in prose was intended)"
            )
        raise SectionBoundError(f"start marker {start_marker!r} not found in text")

    search_start = start_span[1]
    next_span = _find_marker(text, next_marker, search_start, anchored=anchored)
    if next_span is not None:
        raise SectionBoundError(
            f"terminal section starting at {start_marker!r} is followed by next marker {next_marker!r} "
            f"at offset {next_span[0]}: premise that section runs to end of text is falsified"
        )

    return text[start_span[0] :]


def section_lines(
    text: str,
    start_marker: str,
    end_marker: str,
    *,
    anchored: bool = True,
    include_end: bool = False,
) -> list[str]:
    """Return ``section(...).splitlines()``. Thin wrapper forwarding parameters unchanged."""
    return section(
        text,
        start_marker,
        end_marker,
        anchored=anchored,
        include_end=include_end,
    ).splitlines()
