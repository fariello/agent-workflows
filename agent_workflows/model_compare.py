#!/usr/bin/env python3
"""Run one agent-workflows runner command across multiple models on a pinned snapshot.

`aw-model-compare` evaluates models side-by-side against an identical point-in-time snapshot of
the target repository, saves each model's run directories and compact git diffs/bundles, and
removes all temporary clones and isolated worktrees when finished.

Design posture:
- Standalone packaged CLI (`aw-model-compare` in `pyproject.toml`), zero coupling to
  `agent_workflows/cli.py`.
- Pure stdlib plus internal `agent_workflows` helpers (D138/D139).
- Safety invariants:
  1. NEVER mutate the source repository, its index, or its git object store. Working-tree
     snapshots (`--with-uncommitted` / `--with-untracked`) write objects ONLY into the
     temporary bare snapshot repository.
  2. NEVER push. Every disposable clone has all remotes removed and `url.*.pushInsteadOf`
     poisoned before any runner command executes.
  3. FAIL CLOSED on non-`repository` `records_backend` (such as `companion` or `home`) so a
     disposable clone cannot write into shared live records outside the repository.
  4. ALWAYS harvest and clean up clones and git worktrees in a `finally` block (including on
     failure or interrupt), unless `--keep-clones` / `--keep-failed-clones` was explicitly
     requested.
  5. MARKER-GATED `clean`: refuses to delete or modify any directory that does not contain
     `.aw-model-compare.json`.

Honest boundary on host-global state:
- Host CLIs (`opencode`, `agy`, `kiro-cli`, `codex`) also record session history in their own
  user-home stores outside the repository. `aw-model-compare` does not mutate or scrub those
  host-global stores.
"""

from __future__ import annotations

import argparse
import codecs
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, TextIO, Tuple

from agent_workflows import runner_profiles

# ==================================================================================================
# Constants
# ==================================================================================================

SCHEMA_VERSION = 1
MARKER_NAME = ".aw-model-compare.json"
WORK_DIR_NAME = ".work"
MODELS_DIR_NAME = "models"
DEFAULT_COMPARISONS_SUBPATH = Path(".aw") / "workflow-artifacts" / "model-comparisons"
ENV_COMPARE_ROOT = "AW_MODEL_COMPARE_ROOT"
POISONED_PUSH_URL = "no-push://aw-model-compare-disabled"

#: Subdirectories inside saved `run-*` directories that `--strip-sessions` removes.
STRIP_SESSION_SUBDIRS: Tuple[str, ...] = (
    "sessions",
    "agent-user-config",
    "agent-aw-home",
)

#: Runner subcommands that accept `--label`.
LABEL_SUPPORTED_SUBCOMMANDS: frozenset = frozenset(
    ("run", "runipd", "runagy", "review")
)

#: Flags owned by `aw-model-compare` per model; passing them after `--` is refused fail-closed.
CONFLICTING_RUNNER_FLAGS: frozenset = frozenset(
    (
        "--model",
        "--variant",
        "--effort",
        "--as",
        "--agent",
        "--oc-agent",
        "--kiro-agent",
    )
)

#: Known runner names and aliases (used to detect accidental `aw <host>` prefixes after `--`).
_HOST_ALIASES: Dict[str, str] = {}
for _canonical, _spec in runner_profiles.RUNNER_REGISTRY.items():
    _HOST_ALIASES[_canonical] = _canonical
    for _alias in _spec.aliases:
        _HOST_ALIASES[_alias] = _canonical

#: Paths excluded from `--with-untracked` snapshots so disposable/runtime trees are never captured.
_UNTRACKED_EXCLUDED_PREFIXES: Tuple[str, ...] = (
    ".aw/worktrees/",
    ".aw/workflow-artifacts/",
    ".aw/state/",
    ".aw/records/runs/",
)

_SLUG_UNSAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")
_SNAPSHOT_AUTHOR_NAME = "aw-model-compare"
_SNAPSHOT_AUTHOR_EMAIL = "aw-model-compare@local.invalid"
_SNAPSHOT_TIMESTAMP = "2000-01-01T00:00:00Z"


# ==================================================================================================
# Errors & Data Structures
# ==================================================================================================


class CompareError(Exception):
    """Actionable failure in `aw-model-compare`."""


@dataclass(frozen=True)
class ModelSpec:
    """One resolved model target for a comparison run."""

    alias: str
    host: str
    model: str
    level: Optional[str] = None
    agent: Optional[str] = None
    source: str = "inline"
    slug: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alias": self.alias,
            "slug": self.slug,
            "host": self.host,
            "model": self.model,
            "level": self.level,
            "agent": self.agent,
            "source": self.source,
        }


@dataclass(frozen=True)
class SnapshotInfo:
    """Resolved point-in-time snapshot metadata."""

    source_repo: Path
    source_branch: Optional[str]
    head_sha: str
    snapshot_sha: str
    with_uncommitted: bool
    with_untracked: bool
    captured_dirty_paths: Tuple[str, ...] = ()
    captured_untracked_paths: Tuple[str, ...] = ()

    @property
    def has_synthetic_commit(self) -> bool:
        return self.snapshot_sha != self.head_sha

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_repo": str(self.source_repo),
            "source_branch": self.source_branch,
            "head_sha": self.head_sha,
            "snapshot_sha": self.snapshot_sha,
            "has_synthetic_commit": self.has_synthetic_commit,
            "with_uncommitted": self.with_uncommitted,
            "with_untracked": self.with_untracked,
            "captured_dirty_count": len(self.captured_dirty_paths),
            "captured_untracked_count": len(self.captured_untracked_paths),
            "captured_dirty_paths": list(self.captured_dirty_paths),
            "captured_untracked_paths": list(self.captured_untracked_paths),
        }


@dataclass
class ModelOutcome:
    """Harvested result for one model execution."""

    spec: ModelSpec
    command: List[str]
    status: str  # "ok" | "failed" | "interrupted" | "cancelled" | "error"
    exit_code: int
    started_at: str
    finished_at: str
    duration_seconds: float
    run_ids: List[str] = field(default_factory=list)
    saved_run_paths: List[str] = field(default_factory=list)
    commit_shas: List[str] = field(default_factory=list)
    diffstat: str = ""
    has_changes_diff: bool = False
    has_changes_bundle: bool = False
    has_dirty_diff: bool = False
    dirty_untracked_files: List[str] = field(default_factory=list)
    parked_branches: List[str] = field(default_factory=list)
    clone_kept: Optional[str] = None
    error: Optional[str] = None
    saved_bytes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "model": self.spec.to_dict(),
            "command": list(self.command),
            "status": self.status,
            "exit_code": self.exit_code,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_seconds": round(self.duration_seconds, 3),
            "run_ids": list(self.run_ids),
            "saved_run_paths": list(self.saved_run_paths),
            "commit_shas": list(self.commit_shas),
            "commit_count": len(self.commit_shas),
            "diffstat": self.diffstat,
            "has_changes_diff": self.has_changes_diff,
            "has_changes_bundle": self.has_changes_bundle,
            "has_dirty_diff": self.has_dirty_diff,
            "dirty_untracked_files": list(self.dirty_untracked_files),
            "parked_branches": list(self.parked_branches),
            "clone_kept": self.clone_kept,
            "error": self.error,
            "saved_bytes": self.saved_bytes,
        }


# ==================================================================================================
# Low-level Utilities
# ==================================================================================================


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(dt: Optional[datetime] = None) -> str:
    value = dt or _utc_now()
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc_stamp(dt: Optional[datetime] = None) -> str:
    value = dt or _utc_now()
    return value.strftime("%Y%m%dT%H%M%SZ")


def slugify(text: str, *, fallback: str = "item") -> str:
    cleaned = _SLUG_UNSAFE_RE.sub("-", text.strip()).strip("-._")
    if not cleaned:
        return fallback
    return cleaned[:64]


def human_bytes(num_bytes: int) -> str:
    value = float(max(0, num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{int(num_bytes)} B"


def dir_size_bytes(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    if path.is_file() or path.is_symlink():
        try:
            return path.lstat().st_size
        except OSError:
            return 0
    for root, _dirs, files in os.walk(path, followlinks=False):
        for fname in files:
            fpath = Path(root) / fname
            try:
                total += fpath.lstat().st_size
            except OSError:
                pass
    return total


def _rmtree_onerror(func: Callable[..., Any], path: str, _exc_info: Any) -> None:
    try:
        os.chmod(path, stat.S_IRWXU)
        func(path)
    except OSError:
        pass


def safe_rmtree(path: Path) -> None:
    if path.exists() or path.is_symlink():
        if path.is_symlink() or path.is_file():
            path.unlink(missing_ok=True)
        else:
            shutil.rmtree(path, onerror=_rmtree_onerror)


def _atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, sort_keys=False)
            fh.write("\n")
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _git(
    *args: str,
    cwd: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    check: bool = True,
    capture: bool = True,
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd is not None else None,
        env=dict(env) if env is not None else None,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        check=False,
    )
    if check and proc.returncode != 0:
        stderr = (proc.stderr or "").strip()
        stdout = (proc.stdout or "").strip()
        detail = stderr or stdout or f"exit {proc.returncode}"
        raise CompareError(f"git {' '.join(args)} failed: {detail}")
    return proc


def _git_bytes(
    *args: str,
    cwd: Optional[Path] = None,
    env: Optional[Mapping[str, str]] = None,
    check: bool = True,
) -> subprocess.CompletedProcess[bytes]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd is not None else None,
        env=dict(env) if env is not None else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if check and proc.returncode != 0:
        detail = (
            proc.stderr.decode("utf-8", errors="replace").strip()
            or f"exit {proc.returncode}"
        )
        raise CompareError(f"git {' '.join(args)} failed: {detail}")
    return proc


# ==================================================================================================
# Repository & Output Root Resolution
# ==================================================================================================


def resolve_source_repo(repo_arg: Optional[str] = None) -> Path:
    start = Path(repo_arg).expanduser().resolve() if repo_arg else Path.cwd().resolve()
    if not start.exists():
        raise CompareError(f"Repository path does not exist: {start}")
    proc = _git("rev-parse", "--show-toplevel", cwd=start, check=False)
    if proc.returncode != 0:
        raise CompareError(f"Not inside a git repository: {start}")
    return Path(proc.stdout.strip()).resolve()


def resolve_compare_root(source_repo: Path, out_arg: Optional[str] = None) -> Path:
    if out_arg:
        return Path(out_arg).expanduser().resolve()
    env_root = os.environ.get(ENV_COMPARE_ROOT)
    if env_root:
        return Path(env_root).expanduser().resolve()
    return (source_repo / DEFAULT_COMPARISONS_SUBPATH).resolve()


def allocate_compare_dir(compare_root: Path, base_id: str) -> Tuple[str, Path]:
    """Atomically reserve and create a collision-free comparison directory under `compare_root`."""
    if compare_root.exists() and not compare_root.is_dir():
        raise CompareError(
            f"Comparison root exists and is not a directory: {compare_root}"
        )
    for suffix in range(1, 100):
        candidate_id = base_id if suffix == 1 else f"{base_id}-{suffix}"
        candidate = compare_root / candidate_id
        try:
            candidate.mkdir(parents=True, exist_ok=False)
            return candidate_id, candidate
        except FileExistsError:
            continue
    raise CompareError(
        f"Could not allocate a free comparison directory under {compare_root} "
        f"for base ID {base_id!r} after 99 attempts."
    )


def _preview_compare_dir(compare_root: Path, base_id: str) -> Tuple[str, Path]:
    """Compute a read-only preview comparison ID and path without creating directories."""
    for suffix in range(1, 100):
        candidate_id = base_id if suffix == 1 else f"{base_id}-{suffix}"
        candidate = compare_root / candidate_id
        if not candidate.exists():
            return candidate_id, candidate
    raise CompareError(
        f"Could not find a free comparison directory under {compare_root} "
        f"for base ID {base_id!r} after 99 attempts."
    )


def check_records_backend_safe(source_repo: Path) -> str:
    """Verify the target repository does not point records outside the repository tree.

    Repositories using `companion` or `home` records backends resolve `state_root()` outside
    the cloned repository, so running a driver in a clone would write into live shared records.
    Fail closed on non-`repository` backends and on any project-context resolution error.
    """
    from agent_workflows.project_context import resolve_project_context

    try:
        ctx = resolve_project_context(target_repo=str(source_repo))
    except Exception as exc:
        raise CompareError(
            f"Refusing to run because project context could not be resolved safely for "
            f"{source_repo}: {exc}"
        ) from exc
    backend = str(getattr(ctx, "records_backend", "repository") or "repository")
    if backend != "repository":
        raise CompareError(
            f"Refusing to run against records_backend={backend!r}: a disposable clone of "
            f"{source_repo} would still point at live shared records outside the repository. "
            "Only repositories with records_backend='repository' are supported."
        )
    return backend


# ==================================================================================================
# Model Specification Parsing & Resolution
# ==================================================================================================


def canonicalize_host(host: str) -> str:
    key = host.strip().lower()
    if key not in _HOST_ALIASES:
        known = ", ".join(sorted(runner_profiles.RUNNER_REGISTRY.keys()))
        raise CompareError(f"Unknown runner host {host!r}. Supported hosts: {known}.")
    return _HOST_ALIASES[key]


def _default_alias_for(host: str, model: str, level: Optional[str]) -> str:
    short_model = model.rsplit("/", 1)[-1]
    parts = [host, short_model]
    if level and not short_model.endswith(f"-{level}"):
        parts.append(level)
    return slugify("-".join(parts))


def parse_inline_model_spec(
    raw: str, *, explicit_alias: Optional[str] = None
) -> Optional[ModelSpec]:
    """Parse `[alias=]host:model[@level]` if `raw` uses inline syntax; return None otherwise."""
    text = raw.strip()
    if not text:
        raise CompareError("Empty model specification.")

    alias = explicit_alias
    rhs = text
    if "=" in text:
        left, right = text.split("=", 1)
        left = left.strip()
        right = right.strip()
        if not left or not right:
            raise CompareError(
                f"Invalid model specification {raw!r}: expected alias=host:model[@level]."
            )
        alias = left
        rhs = right

    if ":" not in rhs:
        if alias is not None:
            raise CompareError(
                f"Invalid model specification {raw!r}: right side of '=' must be host:model[@level]."
            )
        return None

    host_part, rest = rhs.split(":", 1)
    if host_part.strip().lower() not in _HOST_ALIASES:
        if alias is not None:
            canonicalize_host(host_part)  # raises clear error
        return None

    host = canonicalize_host(host_part)
    rest = rest.strip()
    if not rest:
        raise CompareError(
            f"Invalid model specification {raw!r}: missing model identifier."
        )

    level: Optional[str] = None
    model_part = rest
    if "@" in rest:
        model_part, level_part = rest.rsplit("@", 1)
        model_part = model_part.strip()
        level_part = level_part.strip()
        if not level_part:
            raise CompareError(
                f"Invalid model specification {raw!r}: empty effort/variant after '@'."
            )
        if not runner_profiles.FIELD_RE.match(level_part):
            raise CompareError(
                f"Invalid effort/variant {level_part!r} in {raw!r}: "
                "must contain only letters, digits, '.', '_', or '-'."
            )
        level = level_part

    if not model_part or any(ch.isspace() for ch in model_part):
        raise CompareError(f"Invalid model identifier in {raw!r}.")

    final_alias = alias or _default_alias_for(host, model_part, level)
    return ModelSpec(
        alias=final_alias,
        host=host,
        model=model_part,
        level=level,
        agent=None,
        source="inline",
    )


def _spec_from_mapping(
    alias: Optional[str], data: Mapping[str, Any], *, source: str
) -> ModelSpec:
    raw_host = data.get("host") or data.get("runner")
    raw_model = data.get("model")
    if not isinstance(raw_host, str) or not raw_host.strip():
        raise CompareError(
            f"Model entry {alias or data!r} is missing a 'host' (or 'runner') string."
        )
    if not isinstance(raw_model, str) or not raw_model.strip():
        raise CompareError(
            f"Model entry {alias or data!r} is missing a 'model' string."
        )
    host = canonicalize_host(raw_host)
    model = raw_model.strip()

    level: Optional[str] = None
    for key in ("level", "variant", "effort"):
        val = data.get(key)
        if val is not None:
            if not isinstance(val, str) or not val.strip():
                raise CompareError(
                    f"Model entry {alias or model!r} has invalid {key!r}: {val!r}."
                )
            level = val.strip()
            break

    agent: Optional[str] = None
    raw_agent = data.get("agent")
    if raw_agent is not None:
        if not isinstance(raw_agent, str) or not raw_agent.strip():
            raise CompareError(
                f"Model entry {alias or model!r} has invalid 'agent': {raw_agent!r}."
            )
        agent = raw_agent.strip()

    raw_alias = alias or (str(data["alias"]).strip() if data.get("alias") else None)
    final_alias = raw_alias or _default_alias_for(host, model, level)
    return ModelSpec(
        alias=final_alias,
        host=host,
        model=model,
        level=level,
        agent=agent,
        source=source,
    )


def load_models_file(path: Path) -> Tuple[List[ModelSpec], Dict[str, ModelSpec]]:
    """Load model definitions from a JSON or line-based text file.

    Returns ``(ordered_specs, alias_map)``.
    """
    resolved = path.expanduser().resolve()
    if not resolved.is_file():
        raise CompareError(f"Models file not found: {resolved}")
    raw_text = resolved.read_text(encoding="utf-8")

    ordered: List[ModelSpec] = []
    by_alias: Dict[str, ModelSpec] = {}

    stripped = raw_text.lstrip()
    is_json = resolved.suffix.lower() == ".json" or stripped.startswith(("{", "["))
    if is_json:
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise CompareError(
                f"Invalid JSON in models file {resolved}: {exc}"
            ) from exc

        if isinstance(parsed, dict):
            if (
                "models" in parsed
                and isinstance(parsed["models"], (dict, list))
                and len(parsed) == 1
            ):
                parsed = parsed["models"]

        if isinstance(parsed, dict):
            for key, value in parsed.items():
                alias = str(key).strip()
                if not alias:
                    raise CompareError(f"Empty model alias key in {resolved}.")
                spec: ModelSpec
                if isinstance(value, str):
                    parsed_inline = parse_inline_model_spec(value, explicit_alias=alias)
                    if parsed_inline is None:
                        raise CompareError(
                            f"Invalid model spec for {alias!r} in {resolved}: expected host:model[@level]."
                        )
                    spec = ModelSpec(
                        alias=alias,
                        host=parsed_inline.host,
                        model=parsed_inline.model,
                        level=parsed_inline.level,
                        agent=parsed_inline.agent,
                        source="file",
                    )
                elif isinstance(value, list):
                    if len(value) not in (2, 3) or not all(
                        isinstance(x, str) or x is None for x in value
                    ):
                        raise CompareError(
                            f"Invalid list entry for {alias!r} in {resolved}: "
                            "expected [host, model] or [host, model, level]."
                        )
                    host = canonicalize_host(str(value[0]))
                    model = str(value[1]).strip()
                    level = (
                        str(value[2]).strip() if len(value) == 3 and value[2] else None
                    )
                    if not model:
                        raise CompareError(
                            f"Empty model ID for {alias!r} in {resolved}."
                        )
                    spec = ModelSpec(
                        alias=alias,
                        host=host,
                        model=model,
                        level=level,
                        agent=None,
                        source="file",
                    )
                elif isinstance(value, dict):
                    spec = _spec_from_mapping(alias, value, source="file")
                else:
                    raise CompareError(
                        f"Unsupported entry type for {alias!r} in {resolved}: {type(value).__name__}."
                    )
                ordered.append(spec)
                by_alias[alias] = spec
        elif isinstance(parsed, list):
            for idx, entry in enumerate(parsed):
                if isinstance(entry, str):
                    parsed_inline = parse_inline_model_spec(entry)
                    if parsed_inline is None:
                        raise CompareError(
                            f"Entry #{idx + 1} ({entry!r}) in {resolved} must use host:model[@level]."
                        )
                    spec = ModelSpec(
                        alias=parsed_inline.alias,
                        host=parsed_inline.host,
                        model=parsed_inline.model,
                        level=parsed_inline.level,
                        agent=parsed_inline.agent,
                        source="file",
                    )
                elif isinstance(entry, dict):
                    spec = _spec_from_mapping(None, entry, source="file")
                else:
                    raise CompareError(
                        f"Entry #{idx + 1} in {resolved} must be a string or object."
                    )
                ordered.append(spec)
                by_alias[spec.alias] = spec
        else:
            raise CompareError(
                f"Models file {resolved} must contain a JSON object or array."
            )
        return ordered, by_alias

    # Line-based text file: comments start with '#', each line is `[alias=]host:model[@level]`.
    for lineno, line in enumerate(raw_text.splitlines(), start=1):
        cleaned = line.strip()
        if not cleaned or cleaned.startswith("#"):
            continue
        parsed_inline = parse_inline_model_spec(cleaned)
        if parsed_inline is None:
            raise CompareError(
                f"{resolved}:{lineno}: expected [alias=]host:model[@level], got {cleaned!r}."
            )
        spec = ModelSpec(
            alias=parsed_inline.alias,
            host=parsed_inline.host,
            model=parsed_inline.model,
            level=parsed_inline.level,
            agent=parsed_inline.agent,
            source="file",
        )
        ordered.append(spec)
        by_alias[spec.alias] = spec

    return ordered, by_alias


def _load_saved_profiles(profile_store: Optional[Path] = None) -> Dict[str, ModelSpec]:
    try:
        doc = runner_profiles.load(path=profile_store)
    except runner_profiles.RunnerProfileError as exc:
        raise CompareError(f"Failed to load saved runner profiles: {exc}") from exc
    out: Dict[str, ModelSpec] = {}
    for name, entry in doc.profiles.items():
        level = entry.variant if entry.runner == "oc" else entry.effort
        out[name] = ModelSpec(
            alias=name,
            host=entry.runner,
            model=entry.model,
            level=level,
            agent=entry.agent,
            source="profile",
        )
    return out


def _assign_unique_slugs(specs: Sequence[ModelSpec]) -> List[ModelSpec]:
    used: Dict[str, int] = {}
    result: List[ModelSpec] = []
    for spec in specs:
        base = slugify(spec.alias, fallback=spec.host)
        count = used.get(base, 0) + 1
        used[base] = count
        unique_slug = base if count == 1 else f"{base}-{count}"
        result.append(
            ModelSpec(
                alias=spec.alias,
                host=spec.host,
                model=spec.model,
                level=spec.level,
                agent=spec.agent,
                source=spec.source,
                slug=unique_slug,
            )
        )
    return result


def resolve_model_specs(
    raw_models: Sequence[str],
    *,
    models_file: Optional[Path] = None,
    profile_store: Optional[Path] = None,
) -> List[ModelSpec]:
    """Resolve CLI `-m/--models` tokens plus optional `--models-file` into concrete `ModelSpec`s."""
    file_ordered: List[ModelSpec] = []
    file_aliases: Dict[str, ModelSpec] = {}
    if models_file is not None:
        file_ordered, file_aliases = load_models_file(models_file)

    tokens: List[str] = []
    for item in raw_models:
        for part in item.split(","):
            stripped = part.strip()
            if stripped:
                tokens.append(stripped)

    if not tokens:
        if not file_ordered:
            raise CompareError(
                "No models specified. Pass -m/--models (profile names or host:model[@level]) "
                "or --models-file <path>."
            )
        return _assign_unique_slugs(file_ordered)

    profiles: Optional[Dict[str, ModelSpec]] = None
    resolved: List[ModelSpec] = []
    for token in tokens:
        if token in file_aliases:
            resolved.append(file_aliases[token])
            continue
        inline = parse_inline_model_spec(token)
        if inline is not None:
            resolved.append(inline)
            continue
        if profiles is None:
            profiles = _load_saved_profiles(profile_store)
        if token in profiles:
            resolved.append(profiles[token])
            continue
        hints = ["use host:model[@level] (for example agy:gemini-helium-high@high)"]
        if file_aliases:
            hints.append(f"available file aliases: {', '.join(sorted(file_aliases))}")
        if profiles:
            hints.append(f"available aw profiles: {', '.join(sorted(profiles))}")
        raise CompareError(f"Unknown model or profile {token!r} ({'; '.join(hints)}).")

    return _assign_unique_slugs(resolved)


# ==================================================================================================
# Runner Command Validation & Construction
# ==================================================================================================


def validate_runner_args(runner_args: Sequence[str]) -> List[str]:
    args = [str(a) for a in runner_args]
    if not args:
        raise CompareError(
            "No runner command supplied. Pass the host-neutral runner command after '--', "
            "for example: -- review 23qup-qot76  or  -- run 12bab-cac34 56dad-faf78"
        )
    first = args[0]
    if first in ("aw", "agent-workflows", "agentwf"):
        raise CompareError(
            f"Do not prefix the runner command with {first!r}; aw-model-compare supplies "
            "'aw <host>' for each model. Start with the runner subcommand (for example 'run' or 'review')."
        )
    if first.lower() in _HOST_ALIASES:
        raise CompareError(
            f"Do not include the host name {first!r} in the runner command; aw-model-compare "
            "selects the host per model. Start with the runner subcommand (for example 'run' or 'review')."
        )

    for tok in args:
        if tok == "--":
            break
        flag_name = tok.split("=", 1)[0]
        if flag_name in CONFLICTING_RUNNER_FLAGS:
            raise CompareError(
                f"Runner command must not include {flag_name!r}; aw-model-compare sets model, "
                "variant/effort, and agent flags per model."
            )
    return args


def build_model_command(
    spec: ModelSpec,
    runner_args: Sequence[str],
    *,
    aw_bin: str = "aw",
    label: Optional[str] = None,
) -> List[str]:
    """Build the exact `aw <host> ...` argv for one model.

    Places per-model flags after the runner command (or immediately before an inner `--`
    separator if present) so positional selectors like `review <id6>` stay at position 0 as
    required by `expand_host_review_argv`.
    """
    args = list(runner_args)
    subcmd = args[0]
    injected: List[str] = ["--model", spec.model]
    if spec.level:
        if spec.host == "oc":
            injected.extend(["--variant", spec.level])
        else:
            injected.extend(["--effort", spec.level])
    if spec.agent:
        if subcmd == "prompt":
            if spec.host == "oc":
                injected.extend(["--oc-agent", spec.agent])
            elif spec.host == "kiro":
                injected.extend(["--kiro-agent", spec.agent])
            else:
                raise CompareError(
                    f"Runner host {spec.host!r} does not accept an agent flag on 'prompt' "
                    f"(model spec {spec.alias!r} sets agent={spec.agent!r})."
                )
        elif subcmd in LABEL_SUPPORTED_SUBCOMMANDS:
            runner_spec = runner_profiles.RUNNER_REGISTRY.get(spec.host)
            if runner_spec is not None and runner_spec.supports_agent:
                injected.extend(["--agent", spec.agent])
            else:
                raise CompareError(
                    f"Runner host {spec.host!r} does not support --agent on {subcmd!r} "
                    f"(model spec {spec.alias!r} sets agent={spec.agent!r})."
                )
        else:
            raise CompareError(
                f"Runner subcommand {subcmd!r} does not accept an agent flag "
                f"(model spec {spec.alias!r} sets agent={spec.agent!r})."
            )

    has_label = any(
        tok == "--label" or tok.startswith("--label=")
        for tok in (args[: args.index("--")] if "--" in args else args)
    )
    if label and not has_label and subcmd in LABEL_SUPPORTED_SUBCOMMANDS:
        injected.extend(["--label", label])

    if "--" in args:
        sep = args.index("--")
        return [aw_bin, spec.host, *args[:sep], *injected, *args[sep:]]
    return [aw_bin, spec.host, *args, *injected]


# ==================================================================================================
# Point-in-Time Snapshot Creation (Read-Only on Source Repo)
# ==================================================================================================


def _source_branch_name(source_repo: Path) -> Optional[str]:
    proc = _git(
        "symbolic-ref", "--quiet", "--short", "HEAD", cwd=source_repo, check=False
    )
    if proc.returncode == 0:
        name = proc.stdout.strip()
        return name or None
    return None


def _list_z_paths(proc: subprocess.CompletedProcess[bytes]) -> List[str]:
    raw = proc.stdout
    if not raw:
        return []
    return [
        item.decode("utf-8", errors="surrogateescape")
        for item in raw.split(b"\0")
        if item
    ]


def _is_path_under(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _is_excluded_untracked(rel_path: str, extra_prefixes: Sequence[str] = ()) -> bool:
    norm = rel_path.replace("\\", "/")
    if (
        norm == ".git"
        or norm.startswith(".git/")
        or "/.git/" in norm
        or norm.endswith("/.git")
    ):
        return True
    for prefix in (*_UNTRACKED_EXCLUDED_PREFIXES, *extra_prefixes):
        if norm == prefix.rstrip("/") or norm.startswith(prefix):
            return True
    return False


def create_point_in_time_snapshot(
    source_repo: Path,
    snapshot_git: Path,
    *,
    rev: Optional[str] = None,
    with_uncommitted: bool = False,
    with_untracked: bool = False,
    exclude_roots: Sequence[Path] = (),
) -> SnapshotInfo:
    """Create a bare snapshot repository at `snapshot_git` without mutating `source_repo`.

    When `with_uncommitted` or `with_untracked` is set, builds a synthetic commit inside
    `snapshot_git` using a temporary index file so `source_repo`'s working tree, index, and
    `.git/objects` are never written to.
    """
    source_repo_resolved = source_repo.resolve()
    head_sha = _git(
        "rev-parse", "--verify", "HEAD^{commit}", cwd=source_repo_resolved
    ).stdout.strip()
    source_branch = _source_branch_name(source_repo_resolved)

    if rev:
        target_sha = _git(
            "rev-parse", "--verify", f"{rev}^{{commit}}", cwd=source_repo_resolved
        ).stdout.strip()
        if (with_uncommitted or with_untracked) and target_sha != head_sha:
            raise CompareError(
                f"Cannot combine --rev {rev!r} (resolves to {target_sha[:12]}, not HEAD {head_sha[:12]}) "
                "with --with-uncommitted or --with-untracked."
            )
    else:
        target_sha = head_sha

    excluded_resolved_roots: List[Path] = []
    excluded_rel_prefixes: List[str] = []
    for raw_root in exclude_roots:
        resolved_root = Path(raw_root).expanduser().resolve()
        excluded_resolved_roots.append(resolved_root)
        try:
            rel_root = resolved_root.relative_to(source_repo_resolved)
            rel_str = rel_root.as_posix().strip("/")
            if rel_str and rel_str != ".":
                excluded_rel_prefixes.append(f"{rel_str}/")
        except ValueError:
            pass

    snapshot_git.parent.mkdir(parents=True, exist_ok=True)
    safe_rmtree(snapshot_git)
    _git(
        "clone",
        "--bare",
        "--no-local",
        "--no-tags",
        "--",
        str(source_repo_resolved),
        str(snapshot_git),
    )
    has_target = _git(
        "--git-dir",
        str(snapshot_git),
        "cat-file",
        "-e",
        f"{target_sha}^{{commit}}",
        check=False,
    )
    if has_target.returncode != 0:
        _git(
            "--git-dir",
            str(snapshot_git),
            "fetch",
            "--no-tags",
            "--",
            str(source_repo_resolved),
            target_sha,
        )
        _git(
            "--git-dir",
            str(snapshot_git),
            "cat-file",
            "-e",
            f"{target_sha}^{{commit}}",
        )

    snapshot_sha = target_sha
    dirty_paths: List[str] = []
    untracked_paths: List[str] = []

    if with_uncommitted or with_untracked:
        # Collect tracked changes (staged + unstaged) relative to HEAD.
        diff_tracked = _git_bytes(
            "diff", "--name-only", "-z", "HEAD", cwd=source_repo_resolved
        )
        dirty_paths = sorted(set(_list_z_paths(diff_tracked)))
        staged_added = _git_bytes(
            "diff",
            "--cached",
            "--name-only",
            "--diff-filter=A",
            "-z",
            cwd=source_repo_resolved,
        )
        staged_added_paths = sorted(set(_list_z_paths(staged_added)))
        for p in staged_added_paths:
            if p not in dirty_paths:
                dirty_paths.append(p)
        dirty_paths.sort()

        if with_untracked:
            untracked_proc = _git_bytes(
                "ls-files",
                "--others",
                "--exclude-standard",
                "-z",
                cwd=source_repo_resolved,
            )
            for rel in sorted(set(_list_z_paths(untracked_proc))):
                if _is_excluded_untracked(rel, excluded_rel_prefixes):
                    continue
                full = source_repo_resolved / rel
                # Skip nested git repositories / directories to avoid gitlink surprises.
                if full.is_dir() and not full.is_symlink():
                    continue
                if excluded_resolved_roots:
                    try:
                        parent_resolved = full.parent.resolve()
                    except (OSError, RuntimeError):
                        parent_resolved = None
                    try:
                        full_resolved = full.resolve(strict=False)
                    except (OSError, RuntimeError):
                        full_resolved = None
                    if any(
                        (
                            parent_resolved is not None
                            and _is_path_under(parent_resolved, excl_root)
                        )
                        or (
                            full_resolved is not None
                            and _is_path_under(full_resolved, excl_root)
                        )
                        for excl_root in excluded_resolved_roots
                    ):
                        continue
                if full.exists() or full.is_symlink():
                    untracked_paths.append(rel)

        # Build the synthetic tree strictly inside snapshot_git using a temporary index.
        fd, tmp_index_str = tempfile.mkstemp(
            dir=str(snapshot_git.parent), prefix=".aw-compare-index-"
        )
        os.close(fd)
        tmp_index = Path(tmp_index_str)
        tmp_index.unlink(missing_ok=True)
        try:
            snap_env = {
                **os.environ,
                "GIT_DIR": str(snapshot_git),
                "GIT_WORK_TREE": str(source_repo_resolved),
                "GIT_INDEX_FILE": str(tmp_index),
                "GIT_AUTHOR_NAME": _SNAPSHOT_AUTHOR_NAME,
                "GIT_AUTHOR_EMAIL": _SNAPSHOT_AUTHOR_EMAIL,
                "GIT_AUTHOR_DATE": _SNAPSHOT_TIMESTAMP,
                "GIT_COMMITTER_NAME": _SNAPSHOT_AUTHOR_NAME,
                "GIT_COMMITTER_EMAIL": _SNAPSHOT_AUTHOR_EMAIL,
                "GIT_COMMITTER_DATE": _SNAPSHOT_TIMESTAMP,
            }
            _git("read-tree", target_sha, cwd=source_repo_resolved, env=snap_env)
            # Update modified/deleted tracked files from the working tree into snapshot_git.
            _git("add", "-u", "--", ".", cwd=source_repo_resolved, env=snap_env)

            # Add staged-new tracked files and requested untracked files in bounded chunks.
            extra_to_add = [
                p
                for p in sorted(set([*staged_added_paths, *untracked_paths]))
                if (source_repo_resolved / p).exists()
                or (source_repo_resolved / p).is_symlink()
            ]
            chunk_size = 200
            for idx in range(0, len(extra_to_add), chunk_size):
                chunk = extra_to_add[idx : idx + chunk_size]
                _git("add", "-f", "--", *chunk, cwd=source_repo_resolved, env=snap_env)

            head_tree = _git(
                "--git-dir", str(snapshot_git), "rev-parse", f"{target_sha}^{{tree}}"
            ).stdout.strip()
            new_tree = _git(
                "write-tree", cwd=source_repo_resolved, env=snap_env
            ).stdout.strip()
            if new_tree != head_tree:
                snapshot_sha = _git(
                    "commit-tree",
                    new_tree,
                    "-p",
                    target_sha,
                    "-m",
                    "aw-model-compare: point-in-time working-tree snapshot",
                    cwd=source_repo_resolved,
                    env=snap_env,
                ).stdout.strip()
        finally:
            tmp_index.unlink(missing_ok=True)

    _git(
        "--git-dir",
        str(snapshot_git),
        "update-ref",
        "refs/heads/aw-compare-base",
        snapshot_sha,
    )
    return SnapshotInfo(
        source_repo=source_repo_resolved,
        source_branch=source_branch,
        head_sha=target_sha,
        snapshot_sha=snapshot_sha,
        with_uncommitted=with_uncommitted,
        with_untracked=with_untracked,
        captured_dirty_paths=tuple(dirty_paths),
        captured_untracked_paths=tuple(untracked_paths),
    )


def materialize_model_clone(
    snapshot_git: Path, clone_dir: Path, snapshot: SnapshotInfo
) -> None:
    """Create a fresh, remote-free clone at `clone_dir` checked out at `snapshot.snapshot_sha`."""
    clone_dir.parent.mkdir(parents=True, exist_ok=True)
    safe_rmtree(clone_dir)
    _git(
        "clone",
        "--no-local",
        "--no-tags",
        "--branch",
        "aw-compare-base",
        "--",
        str(snapshot_git),
        str(clone_dir),
    )
    branch_name = "comparison"
    _git("switch", "-c", branch_name, snapshot.snapshot_sha, cwd=clone_dir)
    _git("branch", "-f", "main", snapshot.snapshot_sha, cwd=clone_dir)
    _git("branch", "-D", "aw-compare-base", cwd=clone_dir, check=False)
    _git("remote", "remove", "origin", cwd=clone_dir)
    for scheme in ("https://", "http://", "ssh://", "git@"):
        _git(
            "config",
            "--local",
            "--add",
            f"url.{POISONED_PUSH_URL}/.pushInsteadOf",
            scheme,
            cwd=clone_dir,
        )

    actual = _git("rev-parse", "HEAD", cwd=clone_dir).stdout.strip()
    if actual != snapshot.snapshot_sha:
        raise CompareError(
            f"Clone baseline mismatch in {clone_dir}: expected {snapshot.snapshot_sha}, got {actual}."
        )
    remotes = _git("remote", cwd=clone_dir).stdout.strip()
    if remotes:
        raise CompareError(
            f"Clone safety violation: remotes still present in {clone_dir}: {remotes}"
        )


# ==================================================================================================
# Harvesting & Cleanup
# ==================================================================================================


def _discover_clone_run_dirs(clone_dir: Path) -> List[Path]:
    candidates = [
        clone_dir / ".aw" / "records" / "runs",
        clone_dir / ".aw" / "runs",
    ]
    seen: set[str] = set()
    found: List[Path] = []
    for root in candidates:
        if not root.is_dir():
            continue
        for entry in sorted(root.iterdir()):
            if (
                entry.is_dir()
                and entry.name.startswith("run-")
                and entry.name not in seen
            ):
                seen.add(entry.name)
                found.append(entry)
    return found


def _write_outcome_result(model_out_dir: Path, outcome: ModelOutcome) -> None:
    """Write `result.json` and converge `outcome.saved_bytes` to exact `dir_size_bytes(model_out_dir)`."""
    model_out_dir.mkdir(parents=True, exist_ok=True)
    result_path = model_out_dir / "result.json"
    base_bytes = dir_size_bytes(model_out_dir)
    if not result_path.exists():
        initial_json = json.dumps(outcome.to_dict(), indent=2, sort_keys=False) + "\n"
        outcome.saved_bytes = base_bytes + len(initial_json.encode("utf-8"))
    else:
        outcome.saved_bytes = base_bytes
    for _ in range(3):
        _atomic_write_json(result_path, outcome.to_dict())
        actual_bytes = dir_size_bytes(model_out_dir)
        if actual_bytes == outcome.saved_bytes:
            return
        outcome.saved_bytes = actual_bytes


def harvest_model_artifacts(
    clone_dir: Path,
    model_out_dir: Path,
    snapshot_sha: str,
    outcome: ModelOutcome,
) -> None:
    """Copy run directories, diffs, bundles, dirty untracked files, and parked branches from `clone_dir`."""
    model_out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Harvest run-* directories.
    runs_dest_root = model_out_dir / "runs"
    for run_dir in _discover_clone_run_dirs(clone_dir):
        runs_dest_root.mkdir(parents=True, exist_ok=True)
        dest = runs_dest_root / run_dir.name
        safe_rmtree(dest)
        shutil.copytree(run_dir, dest, symlinks=True, ignore_dangling_symlinks=True)
        outcome.run_ids.append(run_dir.name)
        outcome.saved_run_paths.append(str(dest))

    # 2. Harvest committed changes relative to snapshot_sha.
    if (clone_dir / ".git").exists():
        rev_list = _git(
            "rev-list", "--reverse", f"{snapshot_sha}..HEAD", cwd=clone_dir, check=False
        )
        if rev_list.returncode == 0:
            shas = [
                line.strip() for line in rev_list.stdout.splitlines() if line.strip()
            ]
            outcome.commit_shas = shas
            if shas:
                diff_proc = _git_bytes(
                    "diff", f"{snapshot_sha}..HEAD", cwd=clone_dir, check=False
                )
                if diff_proc.returncode == 0 and diff_proc.stdout:
                    (model_out_dir / "changes.diff").write_bytes(diff_proc.stdout)
                    outcome.has_changes_diff = True
                stat_proc = _git(
                    "diff",
                    "--stat",
                    f"{snapshot_sha}..HEAD",
                    cwd=clone_dir,
                    check=False,
                )
                if stat_proc.returncode == 0:
                    outcome.diffstat = stat_proc.stdout.strip()
                bundle_path = model_out_dir / "changes.bundle"
                bundle_proc = _git(
                    "bundle",
                    "create",
                    str(bundle_path),
                    f"{snapshot_sha}..HEAD",
                    cwd=clone_dir,
                    check=False,
                )
                if bundle_proc.returncode == 0 and bundle_path.is_file():
                    outcome.has_changes_bundle = True

        # 3. Harvest any uncommitted working-tree diff (useful if a run crashed mid-edit).
        dirty_proc = _git_bytes("diff", "HEAD", cwd=clone_dir, check=False)
        if dirty_proc.returncode == 0 and dirty_proc.stdout:
            (model_out_dir / "dirty.diff").write_bytes(dirty_proc.stdout)
            outcome.has_dirty_diff = True

        # 3b. Harvest uncommitted untracked non-ignored files safely (no external symlink exfiltration).
        untracked_proc = _git_bytes(
            "ls-files",
            "--others",
            "--exclude-standard",
            "-z",
            cwd=clone_dir,
            check=False,
        )
        if untracked_proc.returncode == 0:
            clone_resolved = clone_dir.resolve()
            dirty_untracked_root = (model_out_dir / "dirty-untracked").resolve()
            harvested_untracked: List[str] = []
            for rel in sorted(set(_list_z_paths(untracked_proc))):
                if _is_excluded_untracked(rel):
                    continue
                rel_path = Path(rel)
                if (
                    not rel_path.parts
                    or rel_path.is_absolute()
                    or ".." in rel_path.parts
                ):
                    continue
                src = clone_dir / rel
                if src.is_dir() and not src.is_symlink():
                    continue
                if not (src.exists() or src.is_symlink()):
                    continue
                if src.is_symlink():
                    try:
                        target_resolved = src.resolve(strict=False)
                    except (OSError, RuntimeError):
                        continue
                    if not _is_path_under(target_resolved, clone_resolved):
                        continue
                else:
                    try:
                        src_resolved = src.resolve()
                    except (OSError, RuntimeError):
                        continue
                    if not _is_path_under(src_resolved, clone_resolved):
                        continue
                dest = dirty_untracked_root / rel_path
                try:
                    dest_resolved = dest.resolve(strict=False)
                except (OSError, RuntimeError):
                    continue
                if not _is_path_under(dest_resolved, dirty_untracked_root):
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                if src.is_symlink():
                    if dest.exists() or dest.is_symlink():
                        dest.unlink()
                    os.symlink(
                        os.readlink(src),
                        dest,
                        target_is_directory=src.is_dir(),
                    )
                else:
                    shutil.copy2(src, dest, follow_symlinks=False)
                harvested_untracked.append(rel)
            if harvested_untracked:
                outcome.dirty_untracked_files = harvested_untracked
                _atomic_write_json(
                    model_out_dir / "dirty-untracked.json", harvested_untracked
                )

        # 4. Harvest any aw/parked/* branch diffs with collision-free patch names.
        parked_proc = _git(
            "for-each-ref",
            "--format=%(refname:short)",
            "refs/heads/aw/parked/",
            cwd=clone_dir,
            check=False,
        )
        if parked_proc.returncode == 0:
            branches = [
                line.strip() for line in parked_proc.stdout.splitlines() if line.strip()
            ]
            if branches:
                parked_dir = model_out_dir / "parked"
                used_names: set[str] = set()
                for branch in branches:
                    outcome.parked_branches.append(branch)
                    bdiff = _git_bytes(
                        "diff", f"{snapshot_sha}..{branch}", cwd=clone_dir, check=False
                    )
                    if bdiff.returncode == 0 and bdiff.stdout:
                        parked_dir.mkdir(parents=True, exist_ok=True)
                        base = slugify(branch)
                        patch_name = f"{base}.diff"
                        suffix = 2
                        while patch_name in used_names:
                            patch_name = f"{base}-{suffix}.diff"
                            suffix += 1
                        used_names.add(patch_name)
                        (parked_dir / patch_name).write_bytes(bdiff.stdout)

    _write_outcome_result(model_out_dir, outcome)


def cleanup_clone_and_worktrees(clone_dir: Path, work_boundary: Path) -> None:
    """Remove every git worktree registered to `clone_dir` (within `work_boundary`) and delete `clone_dir`."""
    boundary_resolved = work_boundary.resolve()
    clone_resolved = clone_dir.resolve()
    if (clone_dir / ".git").exists():
        wt_proc = _git("worktree", "list", "--porcelain", cwd=clone_dir, check=False)
        if wt_proc.returncode == 0:
            wt_paths: List[Path] = []
            for line in wt_proc.stdout.splitlines():
                if line.startswith("worktree "):
                    candidate = Path(line[len("worktree ") :].strip()).resolve()
                    if candidate != clone_resolved:
                        wt_paths.append(candidate)
            for wt in wt_paths:
                try:
                    wt.relative_to(boundary_resolved)
                except ValueError:
                    # Never delete anything outside our own work directory.
                    continue
                _git(
                    "worktree",
                    "remove",
                    "--force",
                    "--",
                    str(wt),
                    cwd=clone_dir,
                    check=False,
                )
                safe_rmtree(wt)
        _git("worktree", "prune", cwd=clone_dir, check=False)
    safe_rmtree(clone_dir)
    # Remove the empty per-model work parent directory as well.
    if clone_dir.parent != boundary_resolved and clone_dir.parent.exists():
        try:
            clone_dir.parent.relative_to(boundary_resolved)
            safe_rmtree(clone_dir.parent)
        except ValueError:
            pass


# ==================================================================================================
# Subprocess Execution & Summary Rendering
# ==================================================================================================


def _run_model_subprocess(
    command: Sequence[str],
    *,
    cwd: Path,
    log_path: Path,
    stream_to_console: bool,
    stop_event: threading.Event,
) -> Tuple[int, bool]:
    """Run one model command, writing stdout+stderr to `log_path` (and optionally stdout).

    Returns ``(exit_code, was_interrupted)``.
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    rc: Optional[int] = None
    interrupted = False

    with open(log_path, "wb") as log_fh:
        popen_kwargs: Dict[str, Any] = {
            "cwd": str(cwd),
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
        }
        if os.name != "nt":
            popen_kwargs["start_new_session"] = True
        proc = subprocess.Popen(list(command), **popen_kwargs)
        assert proc.stdout is not None
        term_lock = threading.Lock()
        signaled = False
        done_event = threading.Event()

        stdout_buffer = (
            getattr(sys.stdout, "buffer", None) if stream_to_console else None
        )
        text_decoder = (
            codecs.getincrementaldecoder("utf-8")("replace")
            if (stream_to_console and stdout_buffer is None)
            else None
        )

        def _terminate_child() -> int:
            nonlocal interrupted, signaled, rc
            with term_lock:
                interrupted = True
                if not signaled:
                    signaled = True
                    if proc.poll() is None:
                        try:
                            if hasattr(os, "killpg"):
                                os.killpg(proc.pid, signal.SIGINT)
                            else:
                                proc.terminate()
                        except OSError:
                            try:
                                proc.terminate()
                            except OSError:
                                pass
                        try:
                            rc = proc.wait(timeout=5.0)
                        except (subprocess.TimeoutExpired, KeyboardInterrupt):
                            try:
                                if hasattr(os, "killpg") and hasattr(signal, "SIGKILL"):
                                    os.killpg(proc.pid, signal.SIGKILL)
                                else:
                                    proc.kill()
                            except OSError:
                                try:
                                    proc.kill()
                                except OSError:
                                    pass
                            rc = proc.wait()
                    else:
                        rc = proc.returncode
                elif rc is None:
                    rc = proc.wait()
                assert rc is not None
                return rc

        def _watch_stop() -> None:
            while not done_event.is_set() and proc.poll() is None:
                if stop_event.wait(timeout=0.2):
                    if not done_event.is_set() and proc.poll() is None:
                        _terminate_child()
                    return

        watcher = threading.Thread(target=_watch_stop, daemon=True)
        watcher.start()
        try:
            while True:
                chunk = proc.stdout.read(4096)
                if not chunk:
                    break
                log_fh.write(chunk)
                log_fh.flush()
                if stream_to_console:
                    if stdout_buffer is not None:
                        stdout_buffer.write(chunk)
                        stdout_buffer.flush()
                    elif text_decoder is not None:
                        decoded = text_decoder.decode(chunk, final=False)
                        if decoded:
                            sys.stdout.write(decoded)
                            sys.stdout.flush()
            if text_decoder is not None:
                tail = text_decoder.decode(b"", final=True)
                if tail:
                    sys.stdout.write(tail)
                    sys.stdout.flush()
            with term_lock:
                if rc is None:
                    rc = proc.wait()
        except KeyboardInterrupt:
            stop_event.set()
            if text_decoder is not None:
                tail = text_decoder.decode(b"", final=True)
                if tail:
                    sys.stdout.write(tail)
                    sys.stdout.flush()
            rc = _terminate_child()
        finally:
            done_event.set()
            try:
                proc.stdout.close()
            except OSError:
                pass
            watcher.join(timeout=6.0)
            if rc is None:
                with term_lock:
                    if rc is None:
                        polled = proc.poll()
                        rc = polled if polled is not None else proc.wait()

    final_rc = rc if rc is not None else 1
    if interrupted:
        return (130 if final_rc >= 0 else 128 - final_rc), True
    return (final_rc if final_rc >= 0 else 128 - final_rc), False


def render_summary_markdown(
    *,
    compare_id: str,
    created_at: str,
    snapshot: SnapshotInfo,
    runner_args: Sequence[str],
    outcomes: Sequence[ModelOutcome],
    compare_dir: Path,
) -> str:
    lines: List[str] = [
        f"# Model Comparison: {compare_id}",
        "",
        f"- Created: `{created_at}`",
        f"- Source repo: `{snapshot.source_repo}`",
        f"- Baseline HEAD: `{snapshot.head_sha}`",
    ]
    if snapshot.has_synthetic_commit:
        lines.append(
            f"- Snapshot commit: `{snapshot.snapshot_sha}` "
            f"(uncommitted={snapshot.with_uncommitted}, untracked={snapshot.with_untracked}, "
            f"dirty={len(snapshot.captured_dirty_paths)}, untracked_files={len(snapshot.captured_untracked_paths)})"
        )
    lines.append(f"- Runner command: `{shlex.join(runner_args)}`")
    lines.append("")
    lines.append(
        "| Model | Host | Status | Exit | Duration | Commits | Runs | Saved Size |"
    )
    lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |")

    all_run_paths: List[str] = []
    for item in outcomes:
        all_run_paths.extend(item.saved_run_paths)
        lines.append(
            f"| `{item.spec.alias}` | `{item.spec.host}` | `{item.status}` | "
            f"{item.exit_code} | {item.duration_seconds:.1f}s | {len(item.commit_shas)} | "
            f"{len(item.run_ids)} | {human_bytes(item.saved_bytes)} |"
        )

    lines.append("")
    if all_run_paths:
        rel_paths = []
        for raw_p in all_run_paths:
            try:
                rel_paths.append(str(Path(raw_p).relative_to(compare_dir)))
            except ValueError:
                rel_paths.append(raw_p)
        lines.append("## Inspect Saved Runs")
        lines.append("")
        lines.append("```sh")
        lines.append(f"aw runs {' '.join(shlex.quote(p) for p in all_run_paths)}")
        lines.append("```")
        lines.append("")
        lines.append("Relative run paths inside this comparison directory:")
        for rp in rel_paths:
            lines.append(f"- `{rp}`")
        lines.append("")

    return "\n".join(lines)


def _execute_one_model(
    *,
    index: int,
    total: int,
    spec: ModelSpec,
    command: List[str],
    snapshot: SnapshotInfo,
    snapshot_git: Path,
    work_dir: Path,
    models_out_root: Path,
    stream_to_console: bool,
    keep_clones: bool,
    keep_failed_clones: bool,
    stop_event: threading.Event,
    print_lock: threading.Lock,
    progress_stream: Optional[TextIO] = None,
) -> ModelOutcome:
    out_stream = progress_stream if progress_stream is not None else sys.stdout
    started_at = _utc_iso()
    t0 = time.monotonic()
    model_out_dir = models_out_root / spec.slug
    model_work_dir = work_dir / spec.slug
    clone_dir = model_work_dir / "repo"

    if stop_event.is_set():
        now = _utc_iso()
        outcome = ModelOutcome(
            spec=spec,
            command=command,
            status="cancelled",
            exit_code=130,
            started_at=started_at,
            finished_at=now,
            duration_seconds=0.0,
        )
        _write_outcome_result(model_out_dir, outcome)
        return outcome

    with print_lock:
        level_note = f", {spec.level}" if spec.level else ""
        print(
            f"[{index}/{total}] START {spec.alias} ({spec.host}: {spec.model}{level_note})",
            file=out_stream,
            flush=True,
        )

    outcome = ModelOutcome(
        spec=spec,
        command=command,
        status="error",
        exit_code=1,
        started_at=started_at,
        finished_at=started_at,
        duration_seconds=0.0,
    )

    try:
        materialize_model_clone(snapshot_git, clone_dir, snapshot)
        rc, interrupted = _run_model_subprocess(
            command,
            cwd=clone_dir,
            log_path=model_out_dir / "console.log",
            stream_to_console=stream_to_console,
            stop_event=stop_event,
        )
        outcome.exit_code = rc
        if interrupted:
            outcome.status = "interrupted"
        elif rc == 0:
            outcome.status = "ok"
        else:
            outcome.status = "failed"
    except Exception as exc:
        outcome.status = "error"
        outcome.exit_code = 1
        outcome.error = str(exc)
    finally:
        outcome.finished_at = _utc_iso()
        outcome.duration_seconds = time.monotonic() - t0
        try:
            if clone_dir.exists():
                harvest_model_artifacts(
                    clone_dir, model_out_dir, snapshot.snapshot_sha, outcome
                )
            else:
                _write_outcome_result(model_out_dir, outcome)
        except Exception as harvest_exc:
            outcome.error = (
                f"{outcome.error}; harvest failed: {harvest_exc}"
                if outcome.error
                else f"harvest failed: {harvest_exc}"
            )
            _write_outcome_result(model_out_dir, outcome)

        should_keep = keep_clones or (keep_failed_clones and outcome.status != "ok")
        if should_keep and clone_dir.exists():
            outcome.clone_kept = str(clone_dir)
            _write_outcome_result(model_out_dir, outcome)
        elif model_work_dir.exists():
            cleanup_clone_and_worktrees(clone_dir, work_dir)

    with print_lock:
        err_suffix = f" -- {outcome.error}" if outcome.error else ""
        print(
            f"[{index}/{total}] {outcome.status.upper()} {spec.alias} "
            f"(exit={outcome.exit_code}, {outcome.duration_seconds:.1f}s, "
            f"runs={len(outcome.run_ids)}, commits={len(outcome.commit_shas)}, "
            f"saved={human_bytes(outcome.saved_bytes)}){err_suffix}",
            file=out_stream,
            flush=True,
        )
    return outcome


# ==================================================================================================
# Marker & Bundle Discovery (List / Clean)
# ==================================================================================================


def read_bundle_marker(bundle_dir: Path) -> Dict[str, Any]:
    marker = bundle_dir / MARKER_NAME
    if not marker.is_file():
        raise CompareError(
            f"Refusing to operate on {bundle_dir}: missing safety marker {MARKER_NAME}."
        )
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CompareError(f"Malformed marker {marker}: {exc}") from exc
    if not isinstance(data, dict) or data.get("tool") != "aw-model-compare":
        raise CompareError(f"Invalid marker {marker}: not an aw-model-compare bundle.")
    return data


def discover_bundles(compare_root: Path) -> List[Tuple[Path, Dict[str, Any]]]:
    if not compare_root.is_dir():
        return []
    found: List[Tuple[Path, Dict[str, Any]]] = []
    for entry in sorted(compare_root.iterdir()):
        if not entry.is_dir():
            continue
        marker = entry / MARKER_NAME
        if not marker.is_file():
            continue
        try:
            data = read_bundle_marker(entry)
        except CompareError:
            continue
        found.append((entry, data))
    return found


def _parse_created_at(marker_data: Mapping[str, Any]) -> Optional[datetime]:
    raw = marker_data.get("created_at")
    if not isinstance(raw, str):
        return None
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _validate_older_than_days(older_than_days: Optional[float]) -> Optional[timedelta]:
    if older_than_days is None:
        return None
    if (
        isinstance(older_than_days, bool)
        or not math.isfinite(older_than_days)
        or older_than_days < 0
    ):
        raise CompareError(
            f"--older-than must be a finite non-negative number of days, got {older_than_days!r}."
        )
    try:
        delta = timedelta(days=older_than_days)
        _ = _utc_now() - delta
    except (OverflowError, ValueError) as exc:
        raise CompareError(
            f"--older-than value {older_than_days!r} is out of supported range: {exc}"
        ) from exc
    return delta


def _resolve_clean_targets(
    compare_root: Path,
    targets: Sequence[str],
    *,
    clean_all: bool,
    older_than_days: Optional[float],
) -> List[Tuple[Path, Dict[str, Any]]]:
    delta = _validate_older_than_days(older_than_days)
    if targets:
        bundles: List[Tuple[Path, Dict[str, Any]]] = []
        seen: set[Path] = set()
        for raw in targets:
            candidate = Path(raw).expanduser()
            if not candidate.is_absolute():
                by_name = compare_root / raw
                if by_name.exists():
                    candidate = by_name
            candidate = candidate.resolve()
            if not candidate.is_dir():
                raise CompareError(f"Comparison bundle not found: {raw}")
            data = read_bundle_marker(candidate)
            if candidate not in seen:
                seen.add(candidate)
                bundles.append((candidate, data))
    else:
        bundles = discover_bundles(compare_root)

    if delta is not None:
        cutoff = _utc_now() - delta
        filtered: List[Tuple[Path, Dict[str, Any]]] = []
        for bdir, data in bundles:
            created = _parse_created_at(data)
            if created is not None and created <= cutoff:
                filtered.append((bdir, data))
        return filtered

    if clean_all:
        return bundles

    return bundles


# ==================================================================================================
# Subcommand Handlers
# ==================================================================================================


def cmd_run(args: argparse.Namespace) -> int:
    source_repo = resolve_source_repo(args.repo)
    check_records_backend_safe(source_repo)

    runner_args = validate_runner_args(args.runner_args)
    models_file = Path(args.models_file) if args.models_file else None
    specs = resolve_model_specs(args.models or [], models_file=models_file)

    jobs = int(args.jobs)
    if jobs < 1:
        raise CompareError("--jobs/-j must be >= 1.")

    aw_bin = args.aw_bin or shutil.which("aw")
    if not aw_bin:
        raise CompareError(
            "'aw' executable not found on PATH (pass --aw-bin to override)."
        )

    with_untracked = bool(args.with_untracked)
    with_uncommitted = bool(args.with_uncommitted or with_untracked)
    if args.exclude_untracked:
        with_untracked = False

    head_sha = _git(
        "rev-parse", "--verify", "HEAD^{commit}", cwd=source_repo
    ).stdout.strip()
    if args.rev:
        baseline_sha = _git(
            "rev-parse", "--verify", f"{args.rev}^{{commit}}", cwd=source_repo
        ).stdout.strip()
        if (with_uncommitted or with_untracked) and baseline_sha != head_sha:
            raise CompareError(
                f"Cannot combine --rev {args.rev!r} (resolves to {baseline_sha[:12]}, not HEAD {head_sha[:12]}) "
                "with --with-uncommitted or --with-untracked."
            )
    else:
        baseline_sha = head_sha

    compare_root = resolve_compare_root(source_repo, args.out)
    created_dt = _utc_now()
    created_at = _utc_iso(created_dt)
    label_slug = (
        slugify(args.label, fallback="compare")
        if args.label
        else slugify(runner_args[0])
    )
    base_compare_id = f"compare-{_utc_stamp(created_dt)}-{label_slug}"

    if args.dry_run:
        compare_id, compare_dir = _preview_compare_dir(compare_root, base_compare_id)
        run_label = args.label or compare_id
        commands_by_slug = {
            spec.slug: build_model_command(
                spec, runner_args, aw_bin=aw_bin, label=run_label
            )
            for spec in specs
        }
        preview = {
            "dry_run": True,
            "compare_id": compare_id,
            "compare_dir": str(compare_dir),
            "source_repo": str(source_repo),
            "baseline_sha": baseline_sha,
            "with_uncommitted": with_uncommitted,
            "with_untracked": with_untracked,
            "jobs": jobs,
            "models": [
                {**spec.to_dict(), "command": commands_by_slug[spec.slug]}
                for spec in specs
            ],
        }
        if args.json:
            print(json.dumps(preview, indent=2))
        else:
            print(f"Dry run: {compare_id}")
            print(f"Source repo: {source_repo}")
            print(f"Baseline: {baseline_sha}")
            print(
                f"Snapshot mode: uncommitted={with_uncommitted}, untracked={with_untracked}, jobs={jobs}"
            )
            print(f"Output dir: {compare_dir}")
            print("Planned invocations:")
            for spec in specs:
                print(f"  - {spec.alias}: {shlex.join(commands_by_slug[spec.slug])}")
        return 0

    # Validate per-model commands before creating any output directories.
    preview_label = args.label or base_compare_id
    for spec in specs:
        build_model_command(spec, runner_args, aw_bin=aw_bin, label=preview_label)

    stop_event = threading.Event()
    install_sigterm = threading.current_thread() is threading.main_thread() and hasattr(
        signal, "SIGTERM"
    )
    prev_sigterm: Any = None
    sigterm_received = False
    in_cleanup = False

    def _handle_sigterm(_signum: int, _frame: Any) -> None:
        nonlocal sigterm_received
        already_stopping = stop_event.is_set()
        stop_event.set()
        if not sigterm_received and not already_stopping and not in_cleanup:
            sigterm_received = True
            raise KeyboardInterrupt

    if install_sigterm:
        prev_sigterm = signal.signal(signal.SIGTERM, _handle_sigterm)

    try:
        compare_id, compare_dir = allocate_compare_dir(compare_root, base_compare_id)
        work_dir = compare_dir / WORK_DIR_NAME
        models_out_root = compare_dir / MODELS_DIR_NAME
        snapshot_git = work_dir / "snapshot.git"

        # Write the safety marker BEFORE creating any scratch clones so even an early SIGKILL
        # leaves a marker-valid bundle that `aw-model-compare clean --work-only` can reclaim.
        # Any pre-run failure or interrupt before snapshotting completes removes .work/ and
        # the unstarted compare_dir so no orphaned `status: "running"` bundle remains.
        try:
            run_label = args.label or compare_id
            commands_by_slug = {
                spec.slug: build_model_command(
                    spec, runner_args, aw_bin=aw_bin, label=run_label
                )
                for spec in specs
            }
            marker_payload: Dict[str, Any] = {
                "schema_version": SCHEMA_VERSION,
                "tool": "aw-model-compare",
                "compare_id": compare_id,
                "created_at": created_at,
                "finished_at": None,
                "status": "running",
                "source_repo": str(source_repo),
                "runner_args": runner_args,
                "label": run_label,
                "jobs": jobs,
                "snapshot": None,
                "models": [s.to_dict() for s in specs],
                "outcomes": [],
            }
            _atomic_write_json(compare_dir / MARKER_NAME, marker_payload)

            snapshot = create_point_in_time_snapshot(
                source_repo,
                snapshot_git,
                rev=args.rev,
                with_uncommitted=with_uncommitted,
                with_untracked=with_untracked,
                exclude_roots=[compare_dir],
            )
            marker_payload["snapshot"] = snapshot.to_dict()
            _atomic_write_json(compare_dir / MARKER_NAME, marker_payload)
        except BaseException:
            in_cleanup = True
            safe_rmtree(work_dir)
            safe_rmtree(compare_dir)
            raise

        progress_stream: TextIO = sys.stderr if args.json else sys.stdout
        print(f"Comparison: {compare_id}", file=progress_stream, flush=True)
        print(f"Output dir: {compare_dir}", file=progress_stream, flush=True)
        print(f"Baseline:   {snapshot.head_sha}", file=progress_stream, flush=True)
        if snapshot.has_synthetic_commit:
            print(
                f"Snapshot:   {snapshot.snapshot_sha} "
                f"(dirty={len(snapshot.captured_dirty_paths)}, "
                f"untracked={len(snapshot.captured_untracked_paths)})",
                file=progress_stream,
                flush=True,
            )
        print(
            f"Models:     {len(specs)} (jobs={jobs})", file=progress_stream, flush=True
        )

        print_lock = threading.Lock()
        outcomes_by_index: Dict[int, ModelOutcome] = {}
        interrupted = False

        try:
            if jobs == 1:
                for idx, spec in enumerate(specs, start=1):
                    outcome = _execute_one_model(
                        index=idx,
                        total=len(specs),
                        spec=spec,
                        command=commands_by_slug[spec.slug],
                        snapshot=snapshot,
                        snapshot_git=snapshot_git,
                        work_dir=work_dir,
                        models_out_root=models_out_root,
                        stream_to_console=(not args.quiet_stream) and (not args.json),
                        keep_clones=bool(args.keep_clones),
                        keep_failed_clones=bool(args.keep_failed_clones),
                        stop_event=stop_event,
                        print_lock=print_lock,
                        progress_stream=progress_stream,
                    )
                    outcomes_by_index[idx] = outcome
                    if outcome.status == "interrupted":
                        interrupted = True
                        stop_event.set()
                        break
            else:
                with ThreadPoolExecutor(max_workers=jobs) as pool:
                    future_to_idx: Dict[Future[ModelOutcome], int] = {}
                    for idx, spec in enumerate(specs, start=1):
                        fut = pool.submit(
                            _execute_one_model,
                            index=idx,
                            total=len(specs),
                            spec=spec,
                            command=commands_by_slug[spec.slug],
                            snapshot=snapshot,
                            snapshot_git=snapshot_git,
                            work_dir=work_dir,
                            models_out_root=models_out_root,
                            stream_to_console=False,
                            keep_clones=bool(args.keep_clones),
                            keep_failed_clones=bool(args.keep_failed_clones),
                            stop_event=stop_event,
                            print_lock=print_lock,
                            progress_stream=progress_stream,
                        )
                        future_to_idx[fut] = idx
                    pending = set(future_to_idx.keys())
                    try:
                        while pending:
                            done, pending = wait(
                                pending, timeout=0.5, return_when=FIRST_COMPLETED
                            )
                            for fut in done:
                                idx = future_to_idx[fut]
                                outcomes_by_index[idx] = fut.result()
                    except KeyboardInterrupt:
                        interrupted = True
                        stop_event.set()
                        for fut in list(pending):
                            idx = future_to_idx[fut]
                            outcomes_by_index[idx] = fut.result()
        except KeyboardInterrupt:
            interrupted = True
            stop_event.set()
        finally:
            in_cleanup = True
            # Remove snapshot.git always; remove .work/ if no clones were kept.
            safe_rmtree(snapshot_git)
            if work_dir.exists():
                remaining = list(work_dir.iterdir())
                if not remaining:
                    safe_rmtree(work_dir)

        # Ensure every model has a recorded outcome even if interrupted early.
        ordered_outcomes: List[ModelOutcome] = []
        now_iso = _utc_iso()
        for idx, spec in enumerate(specs, start=1):
            if idx in outcomes_by_index:
                ordered_outcomes.append(outcomes_by_index[idx])
            else:
                ordered_outcomes.append(
                    ModelOutcome(
                        spec=spec,
                        command=commands_by_slug[spec.slug],
                        status="cancelled",
                        exit_code=130,
                        started_at=now_iso,
                        finished_at=now_iso,
                        duration_seconds=0.0,
                    )
                )

        summary_md = render_summary_markdown(
            compare_id=compare_id,
            created_at=created_at,
            snapshot=snapshot,
            runner_args=runner_args,
            outcomes=ordered_outcomes,
            compare_dir=compare_dir,
        )
        (compare_dir / "summary.md").write_text(summary_md, encoding="utf-8")

        ok_count = sum(1 for item in ordered_outcomes if item.status == "ok")
        if interrupted:
            overall_status = "interrupted"
        elif ok_count == len(ordered_outcomes):
            overall_status = "ok"
        elif ok_count > 0:
            overall_status = "partial"
        else:
            overall_status = "failed"

        marker_payload["finished_at"] = _utc_iso()
        marker_payload["status"] = overall_status
        marker_payload["outcomes"] = [item.to_dict() for item in ordered_outcomes]
        marker_payload["total_saved_bytes"] = dir_size_bytes(compare_dir)
        _atomic_write_json(compare_dir / MARKER_NAME, marker_payload)

        if args.json:
            print(json.dumps(marker_payload, indent=2))
        else:
            print(
                f"\nFinished {compare_id}: {overall_status} "
                f"({ok_count}/{len(ordered_outcomes)} ok, total {human_bytes(marker_payload['total_saved_bytes'])})",
                flush=True,
            )
            print(f"Summary: {compare_dir / 'summary.md'}", flush=True)

        if interrupted:
            return 130
        return 0 if ok_count == len(ordered_outcomes) else 1
    finally:
        if install_sigterm:
            signal.signal(signal.SIGTERM, prev_sigterm)


def cmd_list(args: argparse.Namespace) -> int:
    if args.out:
        compare_root = Path(args.out).expanduser().resolve()
    else:
        source_repo = resolve_source_repo(args.repo)
        compare_root = resolve_compare_root(source_repo, None)

    bundles = discover_bundles(compare_root)
    rows: List[Dict[str, Any]] = []
    for bdir, data in bundles:
        outcomes = data.get("outcomes") or []
        ok_n = sum(
            1 for o in outcomes if isinstance(o, dict) and o.get("status") == "ok"
        )
        total_n = len(outcomes) if outcomes else len(data.get("models") or [])
        work_dir = bdir / WORK_DIR_NAME
        work_bytes = dir_size_bytes(work_dir) if work_dir.exists() else 0
        total_bytes = dir_size_bytes(bdir)
        rows.append(
            {
                "compare_id": data.get("compare_id", bdir.name),
                "path": str(bdir),
                "created_at": data.get("created_at", ""),
                "status": data.get("status", "unknown"),
                "ok": ok_n,
                "total": total_n,
                "total_bytes": total_bytes,
                "work_bytes": work_bytes,
                "has_work": work_dir.exists(),
                "runner_args": data.get("runner_args", []),
            }
        )

    if args.json:
        print(
            json.dumps(
                {"compare_root": str(compare_root), "comparisons": rows}, indent=2
            )
        )
        return 0

    if not rows:
        print(f"No model comparisons found under {compare_root}")
        return 0

    print(f"Model comparisons under {compare_root}:")
    for r in rows:
        work_note = f", .work={human_bytes(r['work_bytes'])}" if r["has_work"] else ""
        cmd_preview = shlex.join(r["runner_args"]) if r["runner_args"] else ""
        print(
            f"  {r['compare_id']}  [{r['status']}]  {r['ok']}/{r['total']} ok  "
            f"{human_bytes(r['total_bytes'])}{work_note}  -- {cmd_preview}"
        )
    return 0


def cmd_clean(args: argparse.Namespace) -> int:
    if args.out:
        compare_root = Path(args.out).expanduser().resolve()
    else:
        source_repo = resolve_source_repo(args.repo)
        compare_root = resolve_compare_root(source_repo, None)

    mode_flags = sum(bool(x) for x in (args.work_only, args.strip_sessions, args.all))
    if mode_flags > 1:
        raise CompareError(
            "Choose at most one of --work-only, --strip-sessions, or --all."
        )

    if (
        not args.targets
        and not args.work_only
        and not args.strip_sessions
        and not args.all
        and args.older_than is None
    ):
        raise CompareError(
            "Specify comparison target IDs/paths or one of --work-only, --strip-sessions, "
            "--all, or --older-than <days>."
        )

    _validate_older_than_days(args.older_than)

    selected = _resolve_clean_targets(
        compare_root,
        args.targets or [],
        clean_all=bool(args.all or args.work_only or args.strip_sessions),
        older_than_days=args.older_than,
    )

    apply_changes = bool(args.apply or args.yes)
    actions: List[Dict[str, Any]] = []
    total_reclaimed = 0

    for bdir, data in selected:
        if args.work_only:
            work_dir = bdir / WORK_DIR_NAME
            if work_dir.exists():
                size = dir_size_bytes(work_dir)
                total_reclaimed += size
                actions.append(
                    {
                        "action": "remove-work",
                        "bundle": bdir.name,
                        "path": str(work_dir),
                        "bytes": size,
                    }
                )
                if apply_changes:
                    # Clean up any clones/worktrees inside .work/ before removing.
                    for child in list(work_dir.iterdir()):
                        repo_child = child / "repo"
                        if repo_child.exists():
                            cleanup_clone_and_worktrees(repo_child, work_dir)
                    safe_rmtree(work_dir)
        elif args.strip_sessions:
            models_dir = bdir / MODELS_DIR_NAME
            if models_dir.is_dir():
                bundle_stripped = False
                for model_dir in sorted(models_dir.iterdir()):
                    runs_dir = model_dir / "runs"
                    if not runs_dir.is_dir():
                        continue
                    for run_dir in sorted(runs_dir.iterdir()):
                        if not run_dir.is_dir():
                            continue
                        for sub in STRIP_SESSION_SUBDIRS:
                            target = run_dir / sub
                            if target.exists():
                                size = dir_size_bytes(target)
                                total_reclaimed += size
                                actions.append(
                                    {
                                        "action": "strip-session-dir",
                                        "bundle": bdir.name,
                                        "path": str(target),
                                        "bytes": size,
                                    }
                                )
                                if apply_changes:
                                    safe_rmtree(target)
                                    bundle_stripped = True
                if apply_changes and bundle_stripped:
                    data["sessions_stripped"] = True
                    data["sessions_stripped_at"] = _utc_iso()
                    data["total_saved_bytes"] = dir_size_bytes(bdir)
                    _atomic_write_json(bdir / MARKER_NAME, data)
        else:
            # Remove entire comparison bundle (marker already verified).
            size = dir_size_bytes(bdir)
            total_reclaimed += size
            actions.append(
                {
                    "action": "remove-bundle",
                    "bundle": bdir.name,
                    "path": str(bdir),
                    "bytes": size,
                }
            )
            if apply_changes:
                work_dir = bdir / WORK_DIR_NAME
                if work_dir.exists():
                    for child in list(work_dir.iterdir()):
                        repo_child = child / "repo"
                        if repo_child.exists():
                            cleanup_clone_and_worktrees(repo_child, work_dir)
                safe_rmtree(bdir)

    result = {
        "applied": apply_changes,
        "compare_root": str(compare_root),
        "action_count": len(actions),
        "reclaimed_bytes": total_reclaimed,
        "actions": actions,
    }
    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    if not actions:
        print("Nothing to clean.")
        return 0

    verb = "Removed" if apply_changes else "Would remove"
    for act in actions:
        print(f"  [{act['action']}] {act['path']} ({human_bytes(act['bytes'])})")
    print(f"{verb} {len(actions)} item(s), {human_bytes(total_reclaimed)} total.")
    if not apply_changes:
        print("Dry-run preview only. Re-run with --apply (or -y) to delete.")
    return 0


# ==================================================================================================
# CLI Parser & Entry Point
# ==================================================================================================


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aw-model-compare",
        description=(
            "Run one agent-workflows runner command across multiple models against an identical "
            "point-in-time snapshot of a repository, save run directories and diffs, and clean up "
            "all temporary clones and worktrees."
        ),
        epilog=(
            "Examples:\n"
            "  aw-model-compare run -m opus gem agy:gemini-helium-high@high -- review 23qup-qot76\n"
            "  aw-model-compare run --models-file models.json -j 3 --with-uncommitted -- run 12bab-cac34\n"
            "  aw-model-compare list\n"
            "  aw-model-compare clean --strip-sessions --apply\n"
            "  aw-model-compare clean --all --older-than 14 --apply\n\n"
            "Note: Host CLIs (opencode, agy, kiro-cli, codex) also write session history into "
            "their own user-home stores outside the repository; aw-model-compare never modifies "
            "those global stores."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="subcommand")

    # --- run ---
    p_run = sub.add_parser(
        "run",
        help="Run a runner command across models against a pinned repository snapshot.",
        description=(
            "Snapshot the current repository, run the host-neutral runner command given after "
            "'--' for each requested model in an isolated clone, harvest run directories and "
            "diffs, and delete the clones and worktrees."
        ),
    )
    p_run.add_argument(
        "-m",
        "--models",
        nargs="+",
        action="extend",
        default=[],
        help=(
            "Model specs to run: saved aw profile names, aliases from --models-file, or inline "
            "[alias=]host:model[@level] (comma- or space-separated)."
        ),
    )
    p_run.add_argument(
        "--models-file",
        default=None,
        help="Path to a JSON or line-based file defining model specs/aliases.",
    )
    p_run.add_argument(
        "--repo",
        default=None,
        help="Target repository path (default: current working directory).",
    )
    p_run.add_argument(
        "--rev",
        default=None,
        help="Git revision to snapshot instead of HEAD.",
    )
    p_run.add_argument(
        "--with-uncommitted",
        action="store_true",
        help="Include staged and unstaged tracked working-tree changes in the snapshot.",
    )
    untracked_group = p_run.add_mutually_exclusive_group()
    untracked_group.add_argument(
        "--with-untracked",
        action="store_true",
        help=(
            "Include non-ignored untracked files (and tracked uncommitted changes) in the snapshot."
        ),
    )
    untracked_group.add_argument(
        "--exclude-untracked",
        action="store_true",
        help="Explicitly exclude untracked files from the snapshot (default).",
    )
    p_run.add_argument(
        "-j",
        "--jobs",
        type=int,
        default=1,
        help="Number of models to run concurrently (default: 1, serial).",
    )
    p_run.add_argument(
        "--out",
        default=None,
        help=(
            "Parent directory for saved comparisons (default: "
            ".aw/workflow-artifacts/model-comparisons or AW_MODEL_COMPARE_ROOT)."
        ),
    )
    p_run.add_argument(
        "--label",
        default=None,
        help="Short label for the comparison folder and runner --label (when supported).",
    )
    p_run.add_argument(
        "--keep-clones",
        action="store_true",
        help="Retain temporary clones under .work/ after harvesting (for debugging).",
    )
    p_run.add_argument(
        "--keep-failed-clones",
        action="store_true",
        help="Retain temporary clones only for models that exited nonzero.",
    )
    p_run.add_argument(
        "--quiet-stream",
        action="store_true",
        help="Do not echo live model stdout/stderr to the terminal during serial runs (still logged).",
    )
    p_run.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the resolved snapshot plan and per-model commands without running anything.",
    )
    p_run.add_argument(
        "--aw-bin",
        default=None,
        help="Path to the 'aw' executable (default: resolved from PATH).",
    )
    p_run.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON output.",
    )
    p_run.add_argument(
        "runner_args",
        nargs=argparse.REMAINDER,
        help="Runner command after '--' (for example: -- review 23qup-qot76).",
    )

    # --- list ---
    p_list = sub.add_parser(
        "list",
        help="List saved model comparisons and their sizes.",
    )
    p_list.add_argument(
        "--repo", default=None, help="Target repository path (default: cwd)."
    )
    p_list.add_argument("--out", default=None, help="Comparisons root directory.")
    p_list.add_argument("--json", action="store_true", help="Emit JSON output.")

    # --- clean ---
    p_clean = sub.add_parser(
        "clean",
        help="Marker-gated cleanup of temporary .work/ dirs, bulk session logs, or old comparisons.",
    )
    p_clean.add_argument(
        "targets",
        nargs="*",
        help="Specific comparison IDs or bundle directory paths to clean.",
    )
    p_clean.add_argument(
        "--repo", default=None, help="Target repository path (default: cwd)."
    )
    p_clean.add_argument("--out", default=None, help="Comparisons root directory.")
    p_clean.add_argument(
        "--work-only",
        action="store_true",
        help="Remove only orphaned .work/ clones and worktrees; keep all saved run results.",
    )
    p_clean.add_argument(
        "--strip-sessions",
        action="store_true",
        help=(
            "Remove bulk sessions/, agent-user-config/, and agent-aw-home/ directories inside "
            "saved run-* directories while keeping summaries, outcomes, telemetry, and diffs."
        ),
    )
    p_clean.add_argument(
        "--all",
        action="store_true",
        help="Delete all saved comparison bundles under the comparisons root.",
    )
    p_clean.add_argument(
        "--older-than",
        type=float,
        default=None,
        metavar="DAYS",
        help="Select comparison bundles created at least DAYS ago.",
    )
    p_clean.add_argument(
        "--apply",
        action="store_true",
        help="Perform deletions (default is a dry-run preview).",
    )
    p_clean.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Alias of --apply.",
    )
    p_clean.add_argument("--json", action="store_true", help="Emit JSON output.")

    return parser


def _split_remainder(argv: Sequence[str]) -> Tuple[List[str], List[str]]:
    """Split raw argv at the first standalone `--` so runner args are never parsed by `aw-model-compare`."""
    tokens = list(argv)
    if "--" in tokens:
        idx = tokens.index("--")
        return tokens[:idx], tokens[idx + 1 :]
    return tokens, []


def main(argv: Optional[Sequence[str]] = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    before_sep, after_sep = _split_remainder(raw)
    parser = build_parser()
    args = parser.parse_args(before_sep)

    if not args.subcommand:
        parser.print_help()
        return 2

    if args.subcommand == "run":
        if after_sep:
            args.runner_args = after_sep
        elif args.runner_args and args.runner_args[0] == "--":
            args.runner_args = args.runner_args[1:]

    try:
        if args.subcommand == "run":
            return cmd_run(args)
        if args.subcommand == "list":
            return cmd_list(args)
        if args.subcommand == "clean":
            return cmd_clean(args)
        parser.print_help()
        return 2
    except CompareError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
