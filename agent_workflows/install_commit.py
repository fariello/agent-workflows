"""Pre-flight checks, identity recovery, failure classification, and safe unstaging for aw install commits.

This leaf helper encapsulates the git commit readiness and recovery logic used by
``agent_workflows/engine.py::prompt_and_run_commit``. It uses only the Python standard
library and never imports ``cli``.
"""

from __future__ import annotations

import os
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

FAIL_NOTHING_TO_COMMIT = "nothing_to_commit"
FAIL_IDENTITY = "identity"
FAIL_HOOK = "hook"
FAIL_GPG = "gpg"
FAIL_LOCKFILE = "lockfile"
FAIL_OTHER = "other"

_IN_PROGRESS_SPECS: Tuple[Tuple[str, str], ...] = (
    ("MERGE_HEAD", "merge"),
    ("REBASE_HEAD", "rebase"),
    ("rebase-merge", "rebase"),
    ("rebase-apply", "rebase"),
    ("CHERRY_PICK_HEAD", "cherry-pick"),
)

_NOTHING_TO_COMMIT_MARKERS: Tuple[str, ...] = (
    "nothing to commit",
    "nothing added to commit",
    "no changes added to commit",
)

_IDENTITY_FAILURE_MARKERS: Tuple[str, ...] = (
    "author identity unknown",
    "committer identity unknown",
    "please tell me who you are",
    "unable to auto-detect email",
    "unable to auto-detect name",
    "empty ident name",
)

_GPG_FAILURE_MARKERS: Tuple[str, ...] = (
    "gpg failed to sign",
    "failed to write commit object",
    "gpg: signing failed",
    "no secret key",
    "pinentry",
)

_HOOK_FAILURE_MARKERS: Tuple[str, ...] = (
    "pre-commit",
    "commit-msg",
    "hook id:",
    "files were modified by this hook",
    "hooks/pre-commit",
    "hooks/commit-msg",
)

_FATAL_LINE_RE = re.compile(r"(?:^|\n)\s*fatal:")

_OS_EXEC_ENV_KEYS: Tuple[str, ...] = (
    "PATH",
    "PATHEXT",
    "SystemRoot",
    "WINDIR",
    "SYSTEMDRIVE",
    "COMSPEC",
    "TEMP",
    "TMP",
)


@dataclass(frozen=True)
class CommitPreflight:
    """Result of probing a target repository before attempting a post-install git commit."""

    is_git_worktree: bool
    in_progress_op: Optional[str]
    in_progress_marker: Optional[str]
    unborn_head: bool
    unrelated_staged: Tuple[str, ...]
    identity_ok: bool
    missing_identity_keys: Tuple[str, ...]
    author_name: Optional[str]
    author_email: Optional[str]
    identity_detail: str


@dataclass(frozen=True)
class CommitFailureClassification:
    """Classified git commit failure with actionable recovery guidance."""

    kind: str
    summary: str
    recovery_steps: Tuple[str, ...]
    raw_output: str


def _prepare_env(env: Optional[Mapping[str, str]]) -> Dict[str, str]:
    """Build a subprocess environment while preserving OS execution paths without injecting HOME."""
    if env is None:
        return dict(os.environ)
    out = dict(env)
    for key in _OS_EXEC_ENV_KEYS:
        if key in os.environ:
            if os.name == "nt":
                key_lower = key.lower()
                if not any(k.lower() == key_lower for k in out):
                    out[key] = os.environ[key]
            elif key not in out:
                out[key] = os.environ[key]
    return out


def _run_git(
    repo_root: Optional[Path],
    args: Sequence[str],
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[int, str, str]:
    """Run a git command safely and return ``(returncode, stdout, stderr)``."""
    cmd: List[str] = ["git"]
    if repo_root is not None:
        cmd.extend(["-C", str(repo_root)])
    cmd.extend(args)
    proc_env = _prepare_env(env)
    try:
        proc = subprocess.run(
            cmd,
            env=proc_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def _normalize_repo_rel_path(path: str) -> str:
    """Normalize a repository-relative path to POSIX slashes without stripping dot-directories."""
    norm = str(path).replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def _resolve_git_path(repo_root: Path, raw_path: str) -> Path:
    """Resolve a path emitted by ``git rev-parse --git-path`` against ``repo_root``."""
    p = Path(raw_path.strip())
    return p if p.is_absolute() else (repo_root / p)


def _read_staged_paths(
    repo_root: Path, *, env: Optional[Mapping[str, str]] = None
) -> List[str]:
    """Read currently staged paths with rename/copy awareness (works on born and unborn HEAD)."""
    rc, out, _err = _run_git(
        repo_root,
        ["--no-optional-locks", "diff", "--name-status", "--cached", "-z"],
        env=env,
    )
    if rc != 0 or not out:
        return []
    fields = [f for f in out.split("\0") if f != ""]
    paths: List[str] = []
    seen = set()
    i = 0
    while i < len(fields):
        status = fields[i]
        if status[:1] in ("R", "C"):
            for candidate in fields[i + 1 : i + 3]:
                if candidate:
                    norm = _normalize_repo_rel_path(candidate)
                    if norm and norm not in seen:
                        seen.add(norm)
                        paths.append(norm)
            i += 3
            continue
        if i + 1 < len(fields):
            candidate = fields[i + 1]
            if candidate:
                norm = _normalize_repo_rel_path(candidate)
                if norm and norm not in seen:
                    seen.add(norm)
                    paths.append(norm)
        i += 2
    return paths


def _git_config_get(
    repo_root: Path, key: str, *, env: Optional[Mapping[str, str]] = None
) -> Optional[str]:
    """Read a single git configuration value, returning ``None`` when unset or empty."""
    rc, out, _err = _run_git(repo_root, ["config", "--get", key], env=env)
    if rc != 0:
        return None
    val = out.strip()
    return val if val else None


def check_commit_preflight(
    repo_root: Path,
    target_paths: Sequence[str],
    *,
    env: Optional[Mapping[str, str]] = None,
) -> CommitPreflight:
    """Probe git worktree status, active operations, unborn HEAD, unrelated staged files, and identity."""
    effective_env = _prepare_env(env)
    root = Path(repo_root)

    if not root.is_dir():
        return CommitPreflight(
            is_git_worktree=False,
            in_progress_op=None,
            in_progress_marker=None,
            unborn_head=False,
            unrelated_staged=(),
            identity_ok=False,
            missing_identity_keys=(),
            author_name=None,
            author_email=None,
            identity_detail="Target directory does not exist.",
        )

    wt_rc, wt_out, wt_err = _run_git(
        root, ["rev-parse", "--is-inside-work-tree"], env=effective_env
    )
    if wt_rc != 0 or wt_out.strip().lower() != "true":
        return CommitPreflight(
            is_git_worktree=False,
            in_progress_op=None,
            in_progress_marker=None,
            unborn_head=False,
            unrelated_staged=(),
            identity_ok=False,
            missing_identity_keys=(),
            author_name=None,
            author_email=None,
            identity_detail=wt_err.strip()
            or "Target directory is not a valid git working tree.",
        )

    # Detect in-progress repository operations in one worktree-safe subprocess call.
    in_progress_op: Optional[str] = None
    in_progress_marker: Optional[str] = None
    git_path_args: List[str] = ["rev-parse"]
    for marker_name, _op_name in _IN_PROGRESS_SPECS:
        git_path_args.extend(["--git-path", marker_name])
    op_rc, op_out, _op_err = _run_git(root, git_path_args, env=effective_env)
    if op_rc == 0:
        lines = [line.strip() for line in op_out.splitlines() if line.strip()]
        for (marker_name, op_name), raw_marker_path in zip(_IN_PROGRESS_SPECS, lines):
            if _resolve_git_path(root, raw_marker_path).exists():
                in_progress_op = op_name
                in_progress_marker = marker_name
                break

    # Detect unborn HEAD (valid and non-blocking).
    head_rc, _head_out, _head_err = _run_git(
        root, ["rev-parse", "--verify", "--quiet", "HEAD"], env=effective_env
    )
    unborn_head = head_rc != 0

    # Detect pre-existing unrelated staged paths.
    staged_paths = _read_staged_paths(root, env=effective_env)
    normalized_targets = {
        _normalize_repo_rel_path(p) for p in target_paths if str(p).strip()
    }
    unrelated_staged = tuple(sorted(set(staged_paths) - normalized_targets))

    # Probe explicit author and committer identity alongside `git var`.
    cfg_name = _git_config_get(root, "user.name", env=effective_env)
    cfg_email = _git_config_get(root, "user.email", env=effective_env)

    explicit_author_name = (
        effective_env.get("GIT_AUTHOR_NAME") or ""
    ).strip() or cfg_name
    explicit_committer_name = (
        effective_env.get("GIT_COMMITTER_NAME") or ""
    ).strip() or cfg_name
    explicit_author_email = (
        effective_env.get("GIT_AUTHOR_EMAIL") or ""
    ).strip() or cfg_email
    explicit_committer_email = (
        effective_env.get("GIT_COMMITTER_EMAIL") or ""
    ).strip() or cfg_email

    author_var_rc, author_var_out, author_var_err = _run_git(
        root, ["var", "GIT_AUTHOR_IDENT"], env=effective_env
    )
    committer_var_rc, committer_var_out, committer_var_err = _run_git(
        root, ["var", "GIT_COMMITTER_IDENT"], env=effective_env
    )

    var_errors = "\n".join(
        part.strip() for part in (author_var_err, committer_var_err) if part.strip()
    )
    var_errors_lower = var_errors.lower()

    missing: List[str] = []
    if not explicit_author_name or not explicit_committer_name:
        missing.append("user.name")
    elif (author_var_rc != 0 or committer_var_rc != 0) and (
        "empty ident name" in var_errors_lower
        or "unable to auto-detect name" in var_errors_lower
    ):
        missing.append("user.name")

    if not explicit_author_email or not explicit_committer_email:
        missing.append("user.email")
    elif (author_var_rc != 0 or committer_var_rc != 0) and (
        "unable to auto-detect email" in var_errors_lower or "email" in var_errors_lower
    ):
        missing.append("user.email")

    identity_ok = (not missing) and (author_var_rc == 0) and (committer_var_rc == 0)
    if not identity_ok and not missing:
        if not cfg_name:
            missing.append("user.name")
        if not cfg_email:
            missing.append("user.email")
        if not missing:
            missing.extend(["user.name", "user.email"])

    if identity_ok:
        identity_detail = (
            author_var_out.strip()
            or committer_var_out.strip()
            or f"{explicit_author_name} <{explicit_author_email}>"
        )
    else:
        detail_parts = [f"Missing git identity key(s): {', '.join(missing)}"]
        if var_errors:
            detail_parts.append(var_errors)
        identity_detail = "; ".join(detail_parts)

    return CommitPreflight(
        is_git_worktree=True,
        in_progress_op=in_progress_op,
        in_progress_marker=in_progress_marker,
        unborn_head=unborn_head,
        unrelated_staged=unrelated_staged,
        identity_ok=identity_ok,
        missing_identity_keys=tuple(missing),
        author_name=explicit_author_name,
        author_email=explicit_author_email,
        identity_detail=identity_detail,
    )


def validate_identity_value(value: str) -> Optional[str]:
    """Validate a git user.name or user.email value; return cleaned text or ``None`` if invalid."""
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    for forbidden in ("\r", "\n", "\x00", "<", ">"):
        if forbidden in cleaned:
            return None
    return cleaned


def configure_git_identity(
    repo_root: Path,
    *,
    scope: str,
    name: Optional[str],
    email: Optional[str],
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[bool, str]:
    """Write non-empty ``user.name`` and/or ``user.email`` to local or global git config."""
    if scope not in ("local", "global"):
        raise ValueError(f"scope must be 'local' or 'global', got {scope!r}")

    entries: List[Tuple[str, str]] = []
    if name is not None and name.strip():
        validated_name = validate_identity_value(name)
        if validated_name is None:
            return False, "Invalid user.name value."
        entries.append(("user.name", validated_name))
    if email is not None and email.strip():
        validated_email = validate_identity_value(email)
        if validated_email is None:
            return False, "Invalid user.email value."
        entries.append(("user.email", validated_email))

    for key, val in entries:
        if scope == "local":
            rc, out, err = _run_git(
                Path(repo_root), ["config", "--local", "--", key, val], env=env
            )
        else:
            rc, out, err = _run_git(
                None, ["config", "--global", "--", key, val], env=env
            )
        if rc != 0:
            msg = (
                err or out
            ).strip() or f"git config --{scope} {key} failed (exit {rc})"
            return False, msg

    return True, ""


def build_one_shot_identity_args(
    name: Optional[str], email: Optional[str]
) -> List[str]:
    """Build ``['-c', 'user.name=...', '-c', 'user.email=...']`` args for a single commit."""
    args: List[str] = []
    if name is not None and name.strip():
        args.extend(["-c", f"user.name={name.strip()}"])
    if email is not None and email.strip():
        args.extend(["-c", f"user.email={email.strip()}"])
    return args


def _has_executable_commit_hook(
    repo_root: Path, *, env: Optional[Mapping[str, str]] = None
) -> bool:
    """Return True if an executable ``pre-commit`` or ``commit-msg`` hook exists in the hooks dir."""
    root = Path(repo_root)
    hooks_dir: Optional[Path] = None

    cfg_rc, cfg_out, _cfg_err = _run_git(
        root, ["config", "--get", "core.hooksPath"], env=env
    )
    if cfg_rc == 0 and cfg_out.strip():
        raw_hooks = Path(cfg_out.strip())
        hooks_dir = raw_hooks if raw_hooks.is_absolute() else (root / raw_hooks)
    else:
        gp_rc, gp_out, _gp_err = _run_git(
            root, ["rev-parse", "--git-path", "hooks"], env=env
        )
        if gp_rc == 0 and gp_out.strip():
            hooks_dir = _resolve_git_path(root, gp_out.strip())

    if hooks_dir is None or not hooks_dir.is_dir():
        return False

    for hook_name in ("pre-commit", "commit-msg"):
        hook_path = hooks_dir / hook_name
        if not hook_path.is_file():
            continue
        if os.name == "nt":
            return True
        if os.access(hook_path, os.X_OK):
            return True
    return False


def classify_commit_failure(
    returncode: int,
    stdout: str,
    stderr: str,
    repo_root: Path,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> CommitFailureClassification:
    """Classify a failed ``git commit`` result in deterministic priority order."""
    parts = [p.strip() for p in (stderr, stdout) if p and p.strip()]
    raw_output = "\n".join(parts)
    lower = raw_output.lower()
    root = Path(repo_root)

    if any(marker in lower for marker in _NOTHING_TO_COMMIT_MARKERS):
        return CommitFailureClassification(
            kind=FAIL_NOTHING_TO_COMMIT,
            summary="Nothing to commit: installer files have no staged changes relative to HEAD.",
            recovery_steps=(),
            raw_output=raw_output,
        )

    if "index.lock" in lower:
        lock_rc, lock_out, _lock_err = _run_git(
            root, ["rev-parse", "--git-path", "index.lock"], env=env
        )
        if lock_rc == 0 and lock_out.strip():
            lock_path = str(_resolve_git_path(root, lock_out.strip()))
        else:
            lock_path = str(root / ".git" / "index.lock")
        return CommitFailureClassification(
            kind=FAIL_LOCKFILE,
            summary="Git commit failed because the repository index is locked.",
            recovery_steps=(
                f"Check that no other git process is running against this repository before touching {lock_path}.",
                f"If no other git process is active, remove the stale lockfile: rm -f {shlex.quote(lock_path)}",
                "Retry the commit command below once the lockfile is removed.",
            ),
            raw_output=raw_output,
        )

    if any(marker in lower for marker in _IDENTITY_FAILURE_MARKERS):
        return CommitFailureClassification(
            kind=FAIL_IDENTITY,
            summary="Git commit failed because author or committer identity is not configured.",
            recovery_steps=(
                'Configure your identity for this repository: git config --local user.name "Your Name" && git config --local user.email "you@example.com"',
                "Or pass --global to configure it across all repositories, then retry the commit command below.",
            ),
            raw_output=raw_output,
        )

    if any(marker in lower for marker in _GPG_FAILURE_MARKERS):
        return CommitFailureClassification(
            kind=FAIL_GPG,
            summary="Git commit failed during GPG commit signing.",
            recovery_steps=(
                "Verify that gpg-agent, pinentry, and your configured user.signingkey are available in this shell.",
                'If an unsigned commit is acceptable, retry with GPG signing disabled: git -c commit.gpgsign=false commit --only -m "agent-workflows: sync via installer" -- <paths>',
            ),
            raw_output=raw_output,
        )

    has_explicit_hook_marker = any(marker in lower for marker in _HOOK_FAILURE_MARKERS)
    has_implicit_hook_failure = (
        returncode == 1
        and not _FATAL_LINE_RE.search(lower)
        and _has_executable_commit_hook(root, env=env)
    )
    if has_explicit_hook_marker or has_implicit_hook_failure:
        return CommitFailureClassification(
            kind=FAIL_HOOK,
            summary="Git commit was rejected by a repository commit hook (pre-commit or commit-msg).",
            recovery_steps=(
                "Review the hook output above, resolve the reported issues, and stage any hook-modified files.",
                "Retry the commit command below after the hook checks pass.",
            ),
            raw_output=raw_output,
        )

    return CommitFailureClassification(
        kind=FAIL_OTHER,
        summary=f"Git commit failed (exit code {returncode}).",
        recovery_steps=(
            "Review the git output above, resolve the reported error, and retry the commit command below.",
        ),
        raw_output=raw_output,
    )


def quote_paths(paths: Sequence[str]) -> str:
    """Format repository paths with ``shlex.quote`` when needed for shell safety."""
    return " ".join(shlex.quote(p) for p in paths if p)


def format_manual_commit_command(
    paths: Sequence[str],
    *,
    message: str = "agent-workflows: sync via installer",
    only: bool = True,
) -> str:
    """Return a copy-pasteable ``git commit [--only] -m "<message>" -- <paths>`` command."""
    if any(ch in message for ch in ('"', "$", "`", "\\", "\n", "\r")):
        msg_arg = shlex.quote(message)
    else:
        msg_arg = f'"{message}"'
    only_part = " --only" if only else ""
    quoted = quote_paths(paths)
    if quoted:
        return f"git commit{only_part} -m {msg_arg} -- {quoted}"
    return f"git commit{only_part} -m {msg_arg}"


def format_unstage_command(paths: Sequence[str]) -> str:
    """Return a copy-pasteable path-scoped ``git reset -- <paths>`` command."""
    quoted = quote_paths(paths)
    if not quoted:
        return ""
    return f"git reset -- {quoted}"


def format_identity_config_commands(
    missing_keys: Sequence[str], *, scope: str = "--local"
) -> List[str]:
    """Return copy-pasteable ``git config`` commands for only the missing identity keys."""
    cmds: List[str] = []
    seen = set()
    for key in missing_keys:
        if key in seen:
            continue
        seen.add(key)
        if key == "user.name":
            cmds.append(f'git config {scope} user.name "Your Name"')
        elif key == "user.email":
            cmds.append(f'git config {scope} user.email "you@example.com"')
    return cmds


def unstage_paths(
    repo_root: Path,
    paths: Sequence[str],
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[bool, str]:
    """Unstage ONLY ``paths`` in chunks of 500 via ``git reset --quiet -- <chunk>``.

    Works on both born and unborn ``HEAD`` and leaves all unrelated staged paths untouched.
    Never invokes ``git reset`` without explicit pathspecs.
    """
    target = [p for p in paths if p]
    if not target:
        return True, ""

    root = Path(repo_root)
    chunk_size = 500
    for idx in range(0, len(target), chunk_size):
        chunk = target[idx : idx + chunk_size]
        rc, out, err = _run_git(root, ["reset", "--quiet", "--", *chunk], env=env)
        if rc != 0:
            msg = (err or out).strip() or f"git reset failed (exit {rc})"
            return False, msg

    return True, ""
