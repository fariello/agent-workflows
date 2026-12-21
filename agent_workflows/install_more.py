"""Opt-in companion CLI tool catalog and sentinel-guarded launcher installer.

Provides the declarative catalog (``MORE_EXTRAS``), user bin directory resolution
(``--bin-dir`` > ``$XDG_BIN_HOME`` > ``~/.local/bin``), atomic POSIX/Windows
executable launcher generation guarded by ``INSTALL_SENTINEL``, foreign-file
collision refusal/backup, and managed uninstall support for ``aw install more``.

Stdlib only (Python 3.9+). Never edits user shell dotfiles.
"""

from __future__ import annotations

import os
import shlex
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

# Self-identifying marker written into every launcher created by `aw install more`.
# Its presence is the only license to update or remove a launcher without force.
INSTALL_SENTINEL = "# managed-by: agent-workflows (aw install more)"

# Linux BINPRM_BUF_SIZE is 127 bytes (including `#!` and newline); keep a safe margin.
_MAX_SHEBANG_EXECUTABLE_LEN = 120


class InstallMoreError(RuntimeError):
    """Raised when an extra definition or target bin directory is invalid."""


def _validate_extra_name(name: str) -> str:
    """Validate that ``name`` is a safe single filename component."""
    if not isinstance(name, str) or not name or name.strip() != name:
        raise InstallMoreError(
            f"invalid extra name {name!r}: must be a non-empty filename without surrounding whitespace"
        )
    if (
        "/" in name
        or "\\" in name
        or ".." in name
        or "\x00" in name
        or name in (".", "..")
        or Path(name).name != name
    ):
        raise InstallMoreError(
            f"invalid extra name {name!r}: must be a single safe filename component"
        )
    return name


def _validate_module_name(module: str) -> str:
    """Validate that ``module`` is a dot-separated sequence of Python identifiers."""
    if not isinstance(module, str) or not module:
        raise InstallMoreError(
            f"invalid module {module!r}: must be a non-empty dotted Python module path"
        )
    parts = module.split(".")
    if not all(part.isidentifier() for part in parts):
        raise InstallMoreError(
            f"invalid module {module!r}: each dotted segment must be a valid Python identifier"
        )
    return module


def _validate_entrypoint(entrypoint: str) -> str:
    """Validate that ``entrypoint`` is a valid Python identifier."""
    if not isinstance(entrypoint, str) or not entrypoint.isidentifier():
        raise InstallMoreError(
            f"invalid entrypoint {entrypoint!r}: must be a valid Python identifier"
        )
    return entrypoint


@dataclass(frozen=True)
class ExtraTool:
    """Declarative specification for an optional companion CLI tool."""

    name: str
    module: str
    entrypoint: str
    description: str

    def __post_init__(self) -> None:
        _validate_extra_name(self.name)
        _validate_module_name(self.module)
        _validate_entrypoint(self.entrypoint)


@dataclass
class ExtraInstallResult:
    """Outcome of installing, previewing, or uninstalling one companion launcher."""

    name: str
    path: Path
    status: str
    backup_path: Path | None = None
    message: str = ""


MORE_EXTRAS: tuple[ExtraTool, ...] = (
    ExtraTool(
        name="gemini-quota",
        module="agent_workflows.gemini_quota",
        entrypoint="main",
        description=(
            "Gemini and third-party quota/credit status and burn-rate forecast CLI "
            "for Antigravity (AGY)"
        ),
    ),
    ExtraTool(
        name="agy-quota",
        module="agent_workflows.gemini_quota",
        entrypoint="main",
        description=(
            "Alias for gemini-quota (Antigravity quota/credit status and "
            "burn-rate forecast CLI)"
        ),
    ),
    ExtraTool(
        name="agy-quota-collector",
        module="agent_workflows.agy_quota_collector",
        entrypoint="main",
        description=(
            "Longitudinal Antigravity quota, AI credits, and host-load SQLite collector"
        ),
    ),
)


def _launcher_path(bin_dir: Path, name: str, *, platform: str | None = None) -> Path:
    """Return the platform launcher path for ``name`` inside ``bin_dir``."""
    _validate_extra_name(name)
    plat = sys.platform if platform is None else platform
    filename = f"{name}.cmd" if plat == "win32" else name
    return bin_dir / filename


def resolve_bin_dir(custom_dir: Path | str | None = None) -> Path:
    """Resolve the user bin directory without creating it.

    Precedence: explicit ``custom_dir`` > non-empty ``$XDG_BIN_HOME`` >
    ``Path.home() / ".local" / "bin"``. Raises ``InstallMoreError`` when an
    existing target path is not a directory.
    """
    if custom_dir is not None:
        raw_str = str(custom_dir).strip()
        if not raw_str:
            raise InstallMoreError("bin directory path must not be empty")
        raw = Path(raw_str)
    else:
        xdg_bin = os.environ.get("XDG_BIN_HOME", "").strip()
        if xdg_bin:
            raw = Path(xdg_bin)
        else:
            raw = Path.home() / ".local" / "bin"

    expanded = raw.expanduser()
    try:
        resolved = expanded.resolve()
    except OSError as exc:
        raise InstallMoreError(f"cannot resolve bin directory {raw}: {exc}") from exc

    if (expanded.exists() or expanded.is_symlink()) and not resolved.is_dir():
        raise InstallMoreError(
            f"bin directory target exists and is not a directory: {resolved}"
        )
    if resolved.exists() and not resolved.is_dir():
        raise InstallMoreError(
            f"bin directory target exists and is not a directory: {resolved}"
        )
    return resolved


def _is_managed_launcher(path: Path) -> bool:
    """Return True only when ``path`` is a regular (non-symlink) file carrying ``INSTALL_SENTINEL``."""
    try:
        if path.is_symlink():
            return False
        if not path.is_file():
            return False
        rem_sentinel = f"rem {INSTALL_SENTINEL}".lower()
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for _ in range(10):
                line = fh.readline()
                if not line:
                    break
                stripped = line.strip()
                if stripped == INSTALL_SENTINEL or stripped.lower() == rem_sentinel:
                    return True
        return False
    except OSError:
        return False


def is_extra_installed(extra: ExtraTool, bin_dir: Path | str | None = None) -> bool:
    """Return True when ``extra`` is installed as a managed regular launcher file."""
    try:
        target_dir = resolve_bin_dir(bin_dir)
    except (InstallMoreError, OSError):
        return False
    return _is_managed_launcher(_launcher_path(target_dir, extra.name))


def is_foreign_extra(extra: ExtraTool, bin_dir: Path | str | None = None) -> bool:
    """Return True when a non-managed file, directory, or symlink occupies the launcher path."""
    try:
        target_dir = resolve_bin_dir(bin_dir)
    except (InstallMoreError, OSError):
        return False
    launcher = _launcher_path(target_dir, extra.name)
    try:
        exists = launcher.exists() or launcher.is_symlink()
    except OSError:
        return False
    return exists and not _is_managed_launcher(launcher)


def has_uninstalled_extras(bin_dir: Path | str | None = None) -> bool:
    """Return True when any catalog entry is neither installed nor occupied by a foreign file.

    Fails soft to ``False`` on ``OSError`` or invalid directory resolution.
    """
    try:
        target_dir = resolve_bin_dir(bin_dir)
        for extra in MORE_EXTRAS:
            if not (
                is_extra_installed(extra, target_dir)
                or is_foreign_extra(extra, target_dir)
            ):
                return True
        return False
    except (InstallMoreError, OSError):
        return False


def is_bin_dir_on_path(bin_dir: Path | str) -> bool:
    """Return True when ``bin_dir`` matches a normalized, resolved entry on ``PATH``."""
    try:
        target_norm = os.path.normcase(str(Path(bin_dir).expanduser().resolve()))
    except OSError:
        return False
    raw_path = os.environ.get("PATH", "")
    if not raw_path:
        return False
    for entry in raw_path.split(os.pathsep):
        cleaned = entry.strip()
        if not cleaned:
            continue
        try:
            entry_norm = os.path.normcase(str(Path(cleaned).expanduser().resolve()))
        except OSError:
            continue
        if entry_norm == target_norm:
            return True
    return False


def format_path_hint(bin_dir: Path | str, *, platform: str | None = None) -> str:
    """Return a manual PATH configuration snippet without editing shell dotfiles."""
    plat = sys.platform if platform is None else platform
    raw = str(bin_dir)
    if plat == "win32":
        return f"Add {raw} to your user %PATH% environment variable."
    quoted = shlex.quote(raw)
    if quoted == raw:
        return f'export PATH="{raw}:$PATH"'
    return f'export PATH={quoted}:"$PATH"'


def _render_launcher(
    extra: ExtraTool,
    *,
    python_executable: str | None = None,
    platform: str | None = None,
) -> str:
    """Render the executable launcher text dynamically from ``extra.module`` and ``extra.entrypoint``."""
    _validate_extra_name(extra.name)
    _validate_module_name(extra.module)
    _validate_entrypoint(extra.entrypoint)

    py = sys.executable if python_executable is None else python_executable
    plat = sys.platform if platform is None else platform
    inline_call = (
        f"import sys; from {extra.module} import {extra.entrypoint}; "
        f"raise SystemExit({extra.entrypoint}())"
    )

    if plat == "win32":
        return (
            f'@echo off\r\nrem {INSTALL_SENTINEL}\r\n"{py}" -c "{inline_call}" %*\r\n'
        )

    needs_sh_wrapper = (
        not py
        or any(ch.isspace() for ch in py)
        or len(py) > _MAX_SHEBANG_EXECUTABLE_LEN
    )
    if needs_sh_wrapper:
        return (
            "#!/bin/sh\n"
            f"{INSTALL_SENTINEL}\n"
            f'exec {shlex.quote(py)} -c "{inline_call}" "$@"\n'
        )

    return (
        f"#!{py}\n"
        f"{INSTALL_SENTINEL}\n"
        f"from {extra.module} import {extra.entrypoint}\n"
        "\n"
        'if __name__ == "__main__":\n'
        f"    raise SystemExit({extra.entrypoint}())\n"
    )


def _next_backup_path(launcher: Path) -> Path:
    """Return the first unused ``<launcher>.bak`` or ``<launcher>.bak.<n>`` path."""
    candidate = launcher.with_name(f"{launcher.name}.bak")
    if not candidate.exists() and not candidate.is_symlink():
        return candidate
    idx = 1
    while True:
        candidate = launcher.with_name(f"{launcher.name}.bak.{idx}")
        if not candidate.exists() and not candidate.is_symlink():
            return candidate
        idx += 1


def _write_launcher_atomic(
    launcher: Path, content: str, *, platform: str | None = None
) -> None:
    """Atomically write ``content`` to ``launcher`` via mkstemp + chmod + os.replace."""
    plat = sys.platform if platform is None else platform
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{launcher.name}.",
        suffix=".tmp",
        dir=str(launcher.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(content.encode("utf-8"))
        if plat != "win32":
            os.chmod(tmp_path, 0o755)
        os.replace(str(tmp_path), str(launcher))
    except BaseException:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise


def install_extra(
    extra: ExtraTool,
    bin_dir: Path | str | None = None,
    *,
    dry_run: bool = False,
    force: bool = False,
) -> ExtraInstallResult:
    """Install or update one companion launcher, refusing foreign collisions unless ``force=True``."""
    _validate_extra_name(extra.name)
    _validate_module_name(extra.module)
    _validate_entrypoint(extra.entrypoint)

    target_dir = resolve_bin_dir(bin_dir)
    launcher = _launcher_path(target_dir, extra.name)

    already_managed = _is_managed_launcher(launcher)
    exists_or_link = launcher.exists() or launcher.is_symlink()
    foreign = exists_or_link and not already_managed

    if foreign and not force:
        return ExtraInstallResult(
            name=extra.name,
            path=launcher,
            status="collision",
            backup_path=None,
            message=(
                f"Refusing to overwrite non-managed file at {launcher} "
                f"(missing {INSTALL_SENTINEL!r} marker)."
            ),
        )

    if dry_run:
        if foreign:
            planned_backup = _next_backup_path(launcher)
            return ExtraInstallResult(
                name=extra.name,
                path=launcher,
                status="preview",
                backup_path=planned_backup,
                message=(
                    f"Would back up existing file to {planned_backup} and install "
                    f"{extra.name} launcher at {launcher}."
                ),
            )
        verb = "update" if already_managed else "install"
        return ExtraInstallResult(
            name=extra.name,
            path=launcher,
            status="preview",
            backup_path=None,
            message=f"Would {verb} {extra.name} launcher at {launcher}.",
        )

    if foreign and launcher.is_dir() and not launcher.is_symlink():
        raise InstallMoreError(
            f"Cannot overwrite existing directory at launcher path: {launcher}"
        )

    target_dir.mkdir(parents=True, exist_ok=True)
    backup_path: Path | None = None
    if foreign:
        backup_path = _next_backup_path(launcher)
        os.replace(str(launcher), str(backup_path))

    content = _render_launcher(extra)
    _write_launcher_atomic(launcher, content)

    status = "updated" if already_managed else "installed"
    if backup_path is not None:
        msg = (
            f"Backed up existing file to {backup_path} and installed "
            f"{extra.name} launcher at {launcher}."
        )
    elif already_managed:
        msg = f"Updated {extra.name} launcher at {launcher}."
    else:
        msg = f"Installed {extra.name} launcher at {launcher}."
    return ExtraInstallResult(
        name=extra.name,
        path=launcher,
        status=status,
        backup_path=backup_path,
        message=msg,
    )


def uninstall_extra(
    name: str,
    bin_dir: Path | str | None = None,
    *,
    dry_run: bool = False,
) -> ExtraInstallResult:
    """Remove a managed launcher carrying ``INSTALL_SENTINEL``; leave foreign files untouched."""
    _validate_extra_name(name)
    target_dir = resolve_bin_dir(bin_dir)
    launcher = _launcher_path(target_dir, name)

    if not (launcher.exists() or launcher.is_symlink()):
        return ExtraInstallResult(
            name=name,
            path=launcher,
            status="absent",
            backup_path=None,
            message=f"{name} is not installed at {launcher}.",
        )

    if not _is_managed_launcher(launcher):
        return ExtraInstallResult(
            name=name,
            path=launcher,
            status="foreign",
            backup_path=None,
            message=(
                f"Refusing to remove non-managed file at {launcher} "
                f"(missing {INSTALL_SENTINEL!r} marker)."
            ),
        )

    if dry_run:
        return ExtraInstallResult(
            name=name,
            path=launcher,
            status="preview",
            backup_path=None,
            message=f"Would remove {name} launcher at {launcher}.",
        )

    launcher.unlink()
    return ExtraInstallResult(
        name=name,
        path=launcher,
        status="removed",
        backup_path=None,
        message=f"Removed {name} launcher at {launcher}.",
    )
