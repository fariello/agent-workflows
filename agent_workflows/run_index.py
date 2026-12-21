#!/usr/bin/env python3
"""Read-only SQLite indexer for local runner execution records (spec 54kat-nex28).

Indexes structured data from the gitignored local runs root into the nine run-index
tables inside ``.aw/state/index.db`` without writing to or locking ``runs_root``.
Existing runner and analytics readers are reused rather than duplicated, and
``agent_workflows.artifact_meta`` loads this module lazily to avoid an import cycle
with ``agent_workflows.runner_shared``.

All structured values pass through recursive privacy filtering before SQLite insertion:
forbidden keys (session identifiers, command lines, prompt and text bodies, ``driver.path``),
local usernames, local hostnames, home-directory prefixes, and external absolute paths are
stripped or dropped, while in-tree paths are relativized to POSIX paths under ``runs_root``
or ``repo_root``.

Stdlib only (plus intra-package imports).
"""

from __future__ import annotations

import getpass
import hashlib
import json
import os
import re
import socket
import sqlite3
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence

from agent_workflows import (
    artifact_core,
    lane_containment,
    leak_sanitizer,
    run_analytics_cache,
    run_analytics_sources,
    runner_shared,
)

__all__ = [
    "RUN_READER_VERSION",
    "RUN_INDEX_TABLES",
    "FORBIDDEN_KEYS",
    "PATH_FIELD_KEYS",
    "RunIndexIsolationError",
    "PrivacyContext",
    "IncompleteRun",
    "RunIndexRefreshResult",
    "AttemptJoinResult",
    "build_privacy_context",
    "relativize_or_drop_path",
    "sanitize_structured_value",
    "resolve_runs_root",
    "format_runs_root",
    "discover_run_dirs",
    "run_index_relevant_files",
    "compute_source_fingerprint",
    "derive_host_and_driver",
    "refresh_run_index",
    "join_event_attempt",
]

RUN_READER_VERSION: str = "1.0.0"

RUN_INDEX_TABLES: tuple[str, ...] = (
    "attempts",
    "run_events",
    "run_files",
    "run_items",
    "run_outcomes",
    "run_questions",
    "run_telemetry",
    "runs",
    "turn_steps",
)

# Keys dropped case-insensitively at every dict nesting depth (spec 54kat-nex28 R-07).
FORBIDDEN_KEYS: frozenset[str] = frozenset(
    {
        # Session identifiers and session-ID maps
        "session_id",
        "verify_session_id",
        "sessionid",
        "session",
        "set_sessions",
        "session_turn_counts",
        "resume_session",
        "fix_it_session",
        "review_sweep_session",
        "question_resume_session",
        "resume_correction_session",
        "attended_session",
        "conversation_id",
        "thread_id",
        "host_session",
        # Command lines
        "argv",
        "command_line",
        "cmd_argv",
        # Prompt and text-body keys
        "carrier_verification_prompt",
        "defect_reask_prompt",
        "questions_reask_prompt",
        "pre_prompt",
        "post_prompt",
        "injected_prompts",
        "prompt_text",
        "message_text",
        "tool_input",
        "tool_output",
        "summary",
        "text",
        "subject_and_purpose",
        "option_details",
        "recommendation",
        "recommendation_absence_reason",
        "uncertainty",
        "evidence",
        "evidence_none_reason",
        "answer",
        "previous_answer",
        "sender",
        "artifact_summary",
        "report_text",
    }
)

# Named path fields always relativized against runs_root / repo_root or dropped.
PATH_FIELD_KEYS: frozenset[str] = frozenset(
    {
        "repo",
        "worktree",
        "log",
        "prompt",
        "prompt_path",
        "verify_log",
        "lane_plan_path",
        "artifact_path",
        "lane_root",
        "lane_submission_root",
        "manifest",
        "runbook",
        "worktree_path",
        "submission_dir",
        "outcome_path",
        "report_path",
        "plan_path",
    }
)

_DROP = object()

_WINDOWS_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")
_POSIX_ABS_RE = re.compile(
    r"^/(?:[^/\s]+/[^\s]*|(?:home|Users|tmp|var|etc|opt|mnt|root|private|usr|srv|proc|sys)(?:$))"
)
_GENERIC_HOME_PREFIX_RE = re.compile(
    r"(?:/home/|/Users/|[A-Za-z]:[\\/]+Users[\\/]+)[A-Za-z0-9._-]+"
)
_HOME_RULE_REGEXES: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern)
    for pattern, _prefilters in leak_sanitizer.HOME_PATH_RULES.values()
)
_SESSION_TOKEN_RE = re.compile(r"\bses_(?!<redacted>)[0-9A-Za-z]{8,}")

_HOST_DRIVER_MAP: dict[str, str] = {
    "oc": "oc",
    "oc_runipd": "oc",
    "opencode": "oc",
    "runipd": "oc",
    "ipdrunner": "oc",
    "agy": "agy",
    "agy_runipd": "agy",
    "kiro": "kiro",
    "kiro_runipd": "kiro",
    "codex": "codex",
    "codex_runipd": "codex",
}

_STRUCTURED_TOP_LEVEL_FILES: frozenset[str] = frozenset(
    {"state.json", "events.jsonl", "manifest.json", "telemetry.jsonl"}
)
_STRUCTURED_SUBDIR_JSON: frozenset[str] = frozenset(
    {"outcomes", "questions", "answers", "collections"}
)

_RUNS_NAMED_STATE_KEYS: frozenset[str] = frozenset(
    {
        "run_id",
        "driver",
        "schema_version",
        "created_at",
        "updated_at",
        "selectors",
        "options",
        "run_order",
        "driver_restarts",
        "git",
        "manifest_sha256",
        "runbook_sha256",
        "host_capabilities",
        "queue",
    }
)

_RUN_ITEM_NAMED_KEYS: frozenset[str] = frozenset(
    {
        "position",
        "id6",
        "artifact_type",
        "type",
        "action",
        "initial_status",
        "status",
        "item_status",
        "kind",
        "plan_role",
        "setid",
        "set_id",
        "order",
        "order_nn",
        "from_backlog",
        "needs_input",
        "run_state_status",
        "dependencies",
        "attempts",
    }
)

_ATTEMPT_NAMED_KEYS: frozenset[str] = frozenset(
    {
        "number",
        "attempt",
        "attempt_no",
        "id6",
        "action",
        "worktree_lane_id",
        "lane_id",
        "worktree_branch",
        "worktree_base",
        "worktree_disposition",
        "starting_head",
        "ending_head",
        "starting_status",
        "ending_status",
        "model",
        "model_source",
        "host_posture",
        "prompt_sha256",
        "prompt_digest",
        "started_at",
        "ended_at",
        "exit_code",
        "disposition",
        "finalized",
        "integrated",
        "integration_signal",
        "integration_detail",
        "corrections_made",
        "corroboration_verdict",
        "verify_model",
        "verify_exit_code",
        "verify_has_evidence",
        "verify_verdict_state",
        "verify_verdict_recognized",
        "verification_status",
        "questions_verdict",
        "tests_run",
    }
)

_ATTEMPT_COLUMNS: tuple[str, ...] = (
    "run_id",
    "item_position",
    "attempt_no",
    "id6",
    "action",
    "lane_id",
    "worktree_branch",
    "worktree_base",
    "worktree_disposition",
    "starting_head",
    "ending_head",
    "starting_status",
    "ending_status",
    "model",
    "model_source",
    "host_posture",
    "prompt_digest",
    "started_at",
    "ended_at",
    "exit_code",
    "disposition",
    "finalized",
    "integrated",
    "integration_signal",
    "integration_detail",
    "corrections_made",
    "corroboration_verdict",
    "verify_model",
    "verify_exit_code",
    "verify_has_evidence",
    "verify_verdict_state",
    "verify_verdict_recognized",
    "verification_status",
    "questions_verdict",
    "tests_run_json",
    "extra_json",
)


class RunIndexIsolationError(Exception):
    """Per-run read, parse, or integrity failure isolated into ``incomplete_runs``."""


@dataclass(frozen=True)
class IncompleteRun:
    """Diagnostic entry for a run isolated during refresh."""

    run_id: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {"run_id": self.run_id, "reason": self.reason}


@dataclass(frozen=True)
class RunIndexRefreshResult:
    """Summary returned by :func:`refresh_run_index`."""

    runs_indexed: int
    runs_root: str
    coverage_status: str
    incomplete_runs: tuple[IncompleteRun, ...]
    refreshed_runs: tuple[str, ...]
    skipped_runs: tuple[str, ...]
    deleted_runs: tuple[str, ...]
    reset_triggered: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "runs_indexed": self.runs_indexed,
            "runs_root": self.runs_root,
            "coverage_status": self.coverage_status,
            "incomplete_runs": [r.to_dict() for r in self.incomplete_runs],
            "refreshed_runs": list(self.refreshed_runs),
            "skipped_runs": list(self.skipped_runs),
            "deleted_runs": list(self.deleted_runs),
            "reset_triggered": self.reset_triggered,
        }


@dataclass(frozen=True)
class AttemptJoinResult:
    """Result of joining an event's ``(run_id, attempt)`` against ``attempts``."""

    run_id: str
    attempt: int
    item_position: int | None
    rows: tuple[dict[str, Any], ...]
    ambiguous: bool
    ambiguity_reason: str | None
    runs_indexed: int
    runs_root: str
    coverage_status: str
    incomplete_runs: tuple[IncompleteRun, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "attempt": self.attempt,
            "item_position": self.item_position,
            "rows": [dict(r) for r in self.rows],
            "ambiguous": self.ambiguous,
            "ambiguity_reason": self.ambiguity_reason,
            "runs_indexed": self.runs_indexed,
            "runs_root": self.runs_root,
            "coverage_status": self.coverage_status,
            "incomplete_runs": [r.to_dict() for r in self.incomplete_runs],
        }


@dataclass(frozen=True)
class PrivacyContext:
    """Per-refresh privacy detector built once without subprocesses."""

    repo_root: Path
    runs_root: Path
    home_prefixes: tuple[str, ...]
    sensitive_tokens_lower: tuple[str, ...]

    def contains_sensitive_text(self, text: str) -> bool:
        """Return True if *text* contains a home path, username, hostname, or raw session token."""
        if not text:
            return False
        for regex in _HOME_RULE_REGEXES:
            if regex.search(text):
                return True
        if _GENERIC_HOME_PREFIX_RE.search(text):
            return True
        if _SESSION_TOKEN_RE.search(text):
            return True
        lowered = text.lower()
        for prefix in self.home_prefixes:
            if prefix in lowered:
                return True
        for token in self.sensitive_tokens_lower:
            if token in lowered:
                return True
        return False


def build_privacy_context(
    repo_root: Path | str,
    runs_root: Path | str,
) -> PrivacyContext:
    """Build a per-refresh privacy detector using HOME_PATH_RULES, local user, and hostname."""
    repo_p = Path(repo_root).expanduser().resolve()
    runs_p = Path(runs_root).expanduser().resolve()

    tokens: set[str] = set()
    home_prefixes: set[str] = set()

    def _add_token(val: str | None, *, skip_localhost: bool = False) -> None:
        if not val:
            return
        cleaned = val.strip()
        if len(cleaned) < 3:
            return
        low = cleaned.lower()
        if low in leak_sanitizer._GENERIC_DERIVED_TOKENS:
            return
        if skip_localhost and low in {"localhost", "localhost.localdomain"}:
            return
        tokens.add(low)

    try:
        home_dir = Path.home().resolve()
        _add_token(home_dir.name)
        home_str = str(home_dir).strip()
        if len(home_str) >= 4:
            home_prefixes.add(home_str.lower())
    except Exception:
        pass

    _add_token(os.environ.get("USER"))
    _add_token(os.environ.get("USERNAME"))
    try:
        _add_token(getpass.getuser())
    except Exception:
        pass

    try:
        host = socket.gethostname() or ""
        _add_token(host, skip_localhost=True)
        if "." in host:
            _add_token(host.split(".", 1)[0], skip_localhost=True)
    except Exception:
        pass

    try:
        fqdn = leak_sanitizer._cached_getfqdn()
        if fqdn:
            _add_token(fqdn, skip_localhost=True)
            if "." in fqdn:
                _add_token(fqdn.split(".", 1)[0], skip_localhost=True)
    except Exception:
        pass

    return PrivacyContext(
        repo_root=repo_p,
        runs_root=runs_p,
        home_prefixes=tuple(sorted(home_prefixes, key=len, reverse=True)),
        sensitive_tokens_lower=tuple(sorted(tokens, key=len, reverse=True)),
    )


def _looks_like_absolute_path(value: str) -> bool:
    stripped = value.strip()
    if not stripped:
        return False
    if _WINDOWS_ABS_RE.match(stripped):
        return True
    if stripped.startswith("~/") or stripped.startswith("~\\") or stripped == "~":
        return True
    if stripped.startswith("/") and not stripped.startswith("//"):
        if _POSIX_ABS_RE.match(stripped):
            return True
    return False


def relativize_or_drop_path(
    value: Any,
    *,
    repo_root: Path | str,
    runs_root: Path | str,
    privacy_ctx: PrivacyContext | None = None,
) -> str | None:
    """Relativize a path to POSIX relative to ``runs_root`` or ``repo_root``, or return None."""
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw:
        return None

    ctx = (
        privacy_ctx
        if privacy_ctx is not None
        else build_privacy_context(repo_root, runs_root)
    )

    if _WINDOWS_ABS_RE.match(raw):
        if os.name == "nt":
            try:
                candidate = Path(raw).resolve()
                for base in (ctx.runs_root, ctx.repo_root):
                    try:
                        rel_posix = candidate.relative_to(base).as_posix()
                        return (
                            None
                            if ctx.contains_sensitive_text(rel_posix)
                            else rel_posix
                        )
                    except ValueError:
                        continue
            except OSError:
                pass
        return None

    if raw.startswith("/") or raw.startswith("~"):
        try:
            candidate = Path(raw).expanduser().resolve()
        except OSError:
            return None
        for base in (ctx.runs_root, ctx.repo_root):
            try:
                rel_posix = candidate.relative_to(base).as_posix()
                return None if ctx.contains_sensitive_text(rel_posix) else rel_posix
            except ValueError:
                continue
        return None

    normalized = raw.replace("\\", "/")
    parts = PurePosixPath(normalized).parts
    if ".." in parts:
        return None
    if ctx.contains_sensitive_text(normalized):
        return None
    return PurePosixPath(normalized).as_posix()


def _relativize_embedded_roots(value: str, ctx: PrivacyContext) -> str:
    """Relativize embedded ``repo_root``/``runs_root`` path prefixes inside text strings."""
    result = value
    try:
        ctx.runs_root.relative_to(ctx.repo_root)
        bases: tuple[Path, ...] = (ctx.repo_root,)
    except ValueError:
        bases = (ctx.runs_root, ctx.repo_root)

    for base in bases:
        base_str = str(base)
        if len(base_str) < 2:
            continue
        sep_prefix = base_str.rstrip("/\\") + "/"
        if sep_prefix in result:
            result = result.replace(sep_prefix, "")
        if os.sep != "/":
            win_prefix = base_str.rstrip("/\\") + os.sep
            if win_prefix in result:
                result = result.replace(win_prefix, "")
    return result


def _sanitize_inner(
    value: Any,
    ctx: PrivacyContext,
    *,
    key_hint: str | None = None,
    extra_forbidden_keys: frozenset[str] = frozenset(),
) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value

    if isinstance(value, str):
        if (
            key_hint is not None and key_hint in PATH_FIELD_KEYS
        ) or _looks_like_absolute_path(value):
            rel = relativize_or_drop_path(
                value,
                repo_root=ctx.repo_root,
                runs_root=ctx.runs_root,
                privacy_ctx=ctx,
            )
            return _DROP if rel is None else rel
        relativized = _relativize_embedded_roots(value, ctx)
        if ctx.contains_sensitive_text(relativized):
            return _DROP
        return relativized

    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        is_driver_dict = key_hint == "driver"
        for k, v in value.items():
            ks = str(k)
            kl = ks.lower()
            if kl in FORBIDDEN_KEYS or kl in extra_forbidden_keys:
                continue
            if is_driver_dict and kl == "path":
                continue
            if _looks_like_absolute_path(ks):
                rel_k = relativize_or_drop_path(
                    ks,
                    repo_root=ctx.repo_root,
                    runs_root=ctx.runs_root,
                    privacy_ctx=ctx,
                )
                if rel_k is None:
                    continue
                ks = rel_k
            elif ctx.contains_sensitive_text(ks):
                continue
            sv = _sanitize_inner(
                v,
                ctx,
                key_hint=kl,
                extra_forbidden_keys=extra_forbidden_keys,
            )
            if sv is _DROP:
                continue
            out[ks] = sv
        return out

    if isinstance(value, (list, tuple)):
        out_list: list[Any] = []
        for elem in value:
            se = _sanitize_inner(
                elem,
                ctx,
                key_hint=key_hint,
                extra_forbidden_keys=extra_forbidden_keys,
            )
            if se is _DROP:
                continue
            out_list.append(se)
        return out_list

    return _sanitize_inner(
        str(value),
        ctx,
        key_hint=key_hint,
        extra_forbidden_keys=extra_forbidden_keys,
    )


def sanitize_structured_value(
    value: Any,
    *,
    repo_root: Path | str,
    runs_root: Path | str,
    privacy_ctx: PrivacyContext | None = None,
    key_hint: str | None = None,
    extra_forbidden_keys: frozenset[str] = frozenset(),
) -> Any:
    """Recursively strip excluded privacy classes and relativize/drop paths."""
    ctx = (
        privacy_ctx
        if privacy_ctx is not None
        else build_privacy_context(repo_root, runs_root)
    )
    res = _sanitize_inner(
        value,
        ctx,
        key_hint=key_hint.lower() if key_hint is not None else None,
        extra_forbidden_keys=extra_forbidden_keys,
    )
    return None if res is _DROP else res


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_count(value: Any) -> int | None:
    """Convert an integer count or a list/tuple of entries (e.g. ``corrections_made``) to int."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, (list, tuple)):
        return len(value)
    return _as_int(value)


def _as_bool_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return 1 if value != 0 else 0
    if isinstance(value, str):
        low = value.strip().lower()
        if low in {"true", "1", "yes"}:
            return 1
        if low in {"false", "0", "no"}:
            return 0
    return None


def _as_sanitized_text(
    value: Any,
    ctx: PrivacyContext,
    *,
    key_hint: str | None = None,
) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (Mapping, list, tuple)):
        sanitized = _sanitize_inner(value, ctx, key_hint=key_hint)
        if sanitized is _DROP or sanitized is None:
            return None
        return _canonical_json(sanitized)
    sanitized = _sanitize_inner(str(value), ctx, key_hint=key_hint)
    if sanitized is _DROP or sanitized is None:
        return None
    return str(sanitized)


def _as_sanitized_json(
    value: Any,
    ctx: PrivacyContext,
    *,
    key_hint: str | None = None,
) -> str | None:
    if value is None:
        return None
    sanitized = _sanitize_inner(value, ctx, key_hint=key_hint)
    if sanitized is _DROP or sanitized is None:
        return None
    return _canonical_json(sanitized)


def _as_artifact_id(value: Any, ctx: PrivacyContext) -> str | None:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    if artifact_core.is_valid_artifact_id(raw):
        return raw
    normalized = artifact_core.normalize_artifact_id_lookup(raw)
    if normalized is not None:
        return normalized
    return _as_sanitized_text(raw, ctx)


def _sanitize_error_reason(reason: str, ctx: PrivacyContext) -> str:
    """Make an IncompleteRun reason diagnostic-useful without leaking host paths or usernames."""
    text = str(reason).strip()
    if not text:
        return "run unreadable"
    for base_label, base_path in (
        ("<runs_root>", str(ctx.runs_root)),
        ("<repo_root>", str(ctx.repo_root)),
    ):
        if base_path and base_path in text:
            text = text.replace(base_path, base_label)
    for regex in _HOME_RULE_REGEXES:
        text = regex.sub("<home>", text)
    text = _GENERIC_HOME_PREFIX_RE.sub("<home>", text)
    text = _SESSION_TOKEN_RE.sub("<session>", text)
    if ctx.contains_sensitive_text(text):
        return "run unreadable or invalid"
    return text


# --- Read-only discovery & fingerprinting ------------------------------------------------------


def resolve_runs_root(
    repo_root: Path | str,
    runs_root: Path | str | None = None,
) -> Path:
    """Resolve ``runs_root`` read-only via ``runner_shared.state_root`` when omitted."""
    if runs_root is not None:
        return Path(runs_root).expanduser().resolve()
    return runner_shared.state_root(repo_root).resolve()


def format_runs_root(resolved_runs_root: Path, repo_root: Path | str) -> str:
    """Return a repo-relative POSIX path when inside ``repo_root``, else the resolved path."""
    repo_p = Path(repo_root).expanduser().resolve()
    try:
        return resolved_runs_root.relative_to(repo_p).as_posix()
    except ValueError:
        return str(resolved_runs_root)


def _is_analytics_entry(path: Path, repo_root: Path | str | None = None) -> bool:
    if path.name == runner_shared.ANALYTICS_DIRNAME:
        return True
    if runner_shared.path_is_within_analytics(path, repo_root):
        return True
    return False


def discover_run_dirs(
    runs_root: Path | str,
    repo_root: Path | str | None = None,
) -> list[Path]:
    """Discover direct child run directories under ``runs_root`` read-only.

    Never creates any file or directory. Skips ``analytics/`` under both canonical
    and custom ``runs_root`` names. Explicitly checks ``state.json`` via ``stat()`` so
    unreadable directories (e.g. ``PermissionError``) remain in the returned list and
    surface in ``incomplete_runs`` rather than being silently dropped by ``Path.is_file()``.
    """
    root = Path(runs_root)
    try:
        root_st = root.stat()
    except (FileNotFoundError, NotADirectoryError):
        return []
    if not stat.S_ISDIR(root_st.st_mode):
        return []

    discovered: list[Path] = []
    for child in sorted(root.iterdir(), key=lambda p: p.name):
        try:
            child_st = child.lstat()
        except OSError:
            continue
        if not stat.S_ISDIR(child_st.st_mode):
            continue
        if _is_analytics_entry(child, repo_root):
            continue
        state_path = child / "state.json"
        try:
            st = state_path.stat()
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            # Unreadable directory or state.json: surface as a candidate for incomplete_runs.
            discovered.append(child)
            continue
        if stat.S_ISREG(st.st_mode):
            discovered.append(child)
    return discovered


def run_index_relevant_files(
    run_dir: Path | str,
    *,
    repo_root: Path | str | None = None,
) -> list[Path]:
    """Return every regular file inside *run_dir* relevant to the nine run tables.

    Covers all structured inputs (``state.json``, ``events.jsonl``, ``manifest.json``,
    ``outcomes/*.json``, ``telemetry/*.jsonl``, ``telemetry.jsonl``, ``questions/*.json``,
    ``answers/*.json``, ``collections/*.json``) and all uncopied text files indexed into
    ``run_files`` (``sessions/``, ``prompts/``, reports, lane reports, etc.), while
    ignoring ``driver.lock`` and anything within ``analytics/``.
    """
    base = Path(run_dir)
    found: list[Path] = []

    def _onerror(exc: OSError) -> None:
        raise exc

    for dirpath, dirnames, filenames in os.walk(
        base, topdown=True, onerror=_onerror, followlinks=False
    ):
        cur_dir = Path(dirpath)
        # Prune analytics subtrees deterministically in place so we never descend.
        kept_dirs: list[str] = []
        for dname in sorted(dirnames):
            sub = cur_dir / dname
            if (
                dname == runner_shared.ANALYTICS_DIRNAME
                or runner_shared.path_is_within_analytics(sub, repo_root)
            ):
                continue
            kept_dirs.append(dname)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            if fname == "driver.lock":
                continue
            fpath = cur_dir / fname
            st = fpath.lstat()
            if not stat.S_ISREG(st.st_mode):
                continue
            if runner_shared.path_is_within_analytics(fpath, repo_root):
                continue
            found.append(fpath)

    found.sort(key=lambda p: p.relative_to(base).as_posix())
    return found


def compute_source_fingerprint(
    run_dir: Path | str,
    *,
    run_reader_version: str = RUN_READER_VERSION,
    repo_root: Path | str | None = None,
) -> str:
    """Compute a deterministic SHA-256 fingerprint across all run-index inputs."""
    base = Path(run_dir)
    members: list[dict[str, Any]] = []
    for path in run_index_relevant_files(base, repo_root=repo_root):
        st = path.stat()
        members.append(
            {
                "rel": path.relative_to(base).as_posix(),
                "size": st.st_size,
                "mtime_ns": st.st_mtime_ns,
            }
        )
    members.sort(key=lambda item: item["rel"])
    payload = {
        "is_terminal": bool(run_analytics_cache.run_is_terminal(base)),
        "members": members,
        "run_reader_version": str(run_reader_version),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()


# --- Host/driver mapping & file helpers --------------------------------------------------------


def derive_host_and_driver(
    state: Mapping[str, Any],
) -> tuple[str | None, str | None, str | None]:
    """Derive ``(host, driver, driver_sha256)`` from ``state.json`` without exposing ``driver.path``."""
    raw_driver = state.get("driver")
    driver_sha256: str | None = None
    if isinstance(raw_driver, Mapping):
        raw_sha = raw_driver.get("sha256")
        if isinstance(raw_sha, str) and raw_sha.strip():
            driver_sha256 = raw_sha.strip()

    gen = run_analytics_sources.driver_generation(state)
    driver_val: str | None = None
    if gen and gen != run_analytics_sources.GENERATION_UNKNOWN:
        driver_val = gen
    else:
        # Handle future registered hosts whose basename follows `<host>_runipd.py`
        raw_path = ""
        if isinstance(raw_driver, Mapping):
            raw_path = str(raw_driver.get("path") or "")
        elif isinstance(raw_driver, str):
            raw_path = raw_driver
        if raw_path:
            basename = Path(raw_path.replace("\\", "/")).name
            stem = basename[:-3] if basename.endswith(".py") else basename
            if stem.endswith("_runipd") and len(stem) > len("_runipd"):
                driver_val = stem

    if driver_val is None:
        return None, None, driver_sha256

    low = driver_val.strip().lower()
    if low in _HOST_DRIVER_MAP:
        return _HOST_DRIVER_MAP[low], driver_val, driver_sha256
    if low.endswith(".py"):
        low = low[:-3]
    if low in _HOST_DRIVER_MAP:
        return _HOST_DRIVER_MAP[low], driver_val, driver_sha256
    if low.endswith("_runipd") and len(low) > len("_runipd"):
        return low[: -len("_runipd")], driver_val, driver_sha256
    return low, driver_val, driver_sha256


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


# --- Core five table extractors ----------------------------------------------------------------


def _extract_run_row(
    run_dir: Path,
    run_id: str,
    state: Mapping[str, Any],
    *,
    is_terminal: bool,
    fingerprint: str,
    ctx: PrivacyContext,
) -> dict[str, Any]:
    host, driver, driver_sha256 = derive_host_and_driver(state)
    if host is not None and ctx.contains_sensitive_text(host):
        host = None
    if driver is not None and ctx.contains_sensitive_text(driver):
        driver = None
    if driver_sha256 is not None and ctx.contains_sensitive_text(driver_sha256):
        driver_sha256 = None

    git_raw = state.get("git")
    git_commit: str | None = None
    aw_version: str | None = None
    git_dirty: int | None = None
    git_extra: dict[str, Any] = {}
    if isinstance(git_raw, Mapping):
        git_commit = _as_sanitized_text(git_raw.get("commit"), ctx)
        aw_version = _as_sanitized_text(git_raw.get("aw_version"), ctx)
        git_dirty = _as_bool_int(git_raw.get("dirty"))
        for gk, gv in git_raw.items():
            if gk not in {"commit", "aw_version", "dirty"}:
                git_extra[str(gk)] = gv

    manifest_sha256 = _as_sanitized_text(state.get("manifest_sha256"), ctx)
    if not manifest_sha256:
        manifest_path = run_dir / "manifest.json"
        try:
            st = manifest_path.stat()
            if stat.S_ISREG(st.st_mode):
                manifest_sha256 = _sha256_file(manifest_path)
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise RunIndexIsolationError(
                f"manifest.json unreadable: {exc.strerror or exc}"
            ) from exc

    extra_raw: dict[str, Any] = {}
    for k, v in state.items():
        if k in _RUNS_NAMED_STATE_KEYS:
            continue
        extra_raw[str(k)] = v

    raw_driver = state.get("driver")
    if isinstance(raw_driver, Mapping):
        driver_extra = {
            str(dk): dv
            for dk, dv in raw_driver.items()
            if str(dk).lower() not in {"id", "sha256", "path"}
        }
        if driver_extra:
            extra_raw["driver"] = driver_extra

    if git_extra:
        extra_raw["git"] = git_extra

    sanitized_extra = sanitize_structured_value(
        extra_raw,
        repo_root=ctx.repo_root,
        runs_root=ctx.runs_root,
        privacy_ctx=ctx,
    )
    extra_json = _canonical_json(
        sanitized_extra if isinstance(sanitized_extra, dict) else {}
    )

    return {
        "run_id": run_id,
        "host": host,
        "driver": driver,
        "driver_sha256": driver_sha256,
        "schema_version": _as_int(state.get("schema_version")),
        "created_at": _as_sanitized_text(state.get("created_at"), ctx),
        "updated_at": _as_sanitized_text(state.get("updated_at"), ctx),
        "terminal": 1 if is_terminal else 0,
        "source_fingerprint": fingerprint,
        "selectors_json": _as_sanitized_json(
            state.get("selectors"), ctx, key_hint="selectors"
        ),
        "options_json": _as_sanitized_json(
            state.get("options"), ctx, key_hint="options"
        ),
        "run_order": _as_sanitized_text(state.get("run_order"), ctx),
        "driver_restarts": _as_int(state.get("driver_restarts")),
        "git_commit": git_commit,
        "aw_version": aw_version,
        "git_dirty": git_dirty,
        "manifest_sha256": manifest_sha256,
        "runbook_sha256": _as_sanitized_text(state.get("runbook_sha256"), ctx),
        "host_capabilities_json": _as_sanitized_json(
            state.get("host_capabilities"), ctx, key_hint="host_capabilities"
        ),
        "extra_json": extra_json,
    }


def _extract_run_item_and_attempt_rows(
    run_dir: Path,
    run_id: str,
    state: Mapping[str, Any],
    *,
    ctx: PrivacyContext,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    queue = state.get("queue")
    if not isinstance(queue, Sequence):
        raise RunIndexIsolationError("state.json queue is not a list")

    item_rows: list[dict[str, Any]] = []
    attempt_rows: list[dict[str, Any]] = []
    seen_positions: set[int] = set()

    for idx, item in enumerate(queue, start=1):
        if not isinstance(item, Mapping):
            raise RunIndexIsolationError(f"queue entry {idx} is not a JSON object")

        raw_pos = item.get("position")
        position = _as_int(raw_pos) if raw_pos is not None else idx
        if position is None:
            raise RunIndexIsolationError(
                f"queue entry {idx} has invalid position {raw_pos!r}"
            )
        if position in seen_positions:
            raise RunIndexIsolationError(f"duplicate queue position {position}")
        seen_positions.add(position)

        item_id6 = _as_artifact_id(item.get("id6"), ctx)
        artifact_type = _as_sanitized_text(
            item.get("artifact_type") if "artifact_type" in item else item.get("type"),
            ctx,
        )
        action = _as_sanitized_text(item.get("action"), ctx)
        initial_status = _as_sanitized_text(item.get("initial_status"), ctx)
        raw_item_status = (
            item.get("status") if "status" in item else item.get("item_status")
        )
        item_status = _as_sanitized_text(raw_item_status, ctx)
        plan_role = _as_sanitized_text(
            item.get("kind") if "kind" in item else item.get("plan_role"),
            ctx,
        )
        set_id = _as_sanitized_text(
            item.get("setid") if "setid" in item else item.get("set_id"),
            ctx,
        )
        order_nn = _as_int(
            item.get("order") if "order" in item else item.get("order_nn")
        )
        from_backlog = _as_artifact_id(item.get("from_backlog"), ctx)
        needs_input = 1 if bool(item.get("needs_input")) else 0
        run_state_status = _as_sanitized_text(item.get("run_state_status"), ctx)
        dependencies_json = _as_sanitized_json(
            item.get("dependencies"), ctx, key_hint="dependencies"
        )

        item_extra_raw = {
            str(k): v for k, v in item.items() if k not in _RUN_ITEM_NAMED_KEYS
        }
        item_extra_sanitized = sanitize_structured_value(
            item_extra_raw,
            repo_root=ctx.repo_root,
            runs_root=ctx.runs_root,
            privacy_ctx=ctx,
        )
        item_extra_json = _canonical_json(
            item_extra_sanitized if isinstance(item_extra_sanitized, dict) else {}
        )

        item_rows.append(
            {
                "run_id": run_id,
                "position": position,
                "id6": item_id6,
                "artifact_type": artifact_type,
                "action": action,
                "initial_status": initial_status,
                "item_status": item_status,
                "plan_role": plan_role,
                "set_id": set_id,
                "order_nn": order_nn,
                "from_backlog": from_backlog,
                "needs_input": needs_input,
                "run_state_status": run_state_status,
                "dependencies_json": dependencies_json,
                "extra_json": item_extra_json,
            }
        )

        raw_attempts = item.get("attempts")
        if raw_attempts is None:
            continue
        if not isinstance(raw_attempts, Sequence) or isinstance(
            raw_attempts, (str, bytes)
        ):
            raise RunIndexIsolationError(
                f"queue position {position} attempts is not a list"
            )

        seen_attempt_nos: set[int] = set()
        for att_idx, attempt in enumerate(raw_attempts, start=1):
            if not isinstance(attempt, Mapping):
                raise RunIndexIsolationError(
                    f"queue position {position} attempt {att_idx} is not a JSON object"
                )
            raw_no = attempt.get("number")
            if raw_no is None:
                raw_no = attempt.get("attempt")
            if raw_no is None:
                raw_no = attempt.get("attempt_no")
            attempt_no = _as_int(raw_no) if raw_no is not None else att_idx
            if attempt_no is None or attempt_no < 1:
                raise RunIndexIsolationError(
                    f"queue position {position} attempt {att_idx} has invalid number {raw_no!r}"
                )
            if attempt_no in seen_attempt_nos:
                raise RunIndexIsolationError(
                    f"duplicate attempt number {attempt_no} at queue position {position}"
                )
            seen_attempt_nos.add(attempt_no)

            explicit_att_id6_raw = attempt.get("id6")
            if (
                explicit_att_id6_raw is not None
                and str(explicit_att_id6_raw).strip() != ""
            ):
                att_id6 = _as_artifact_id(explicit_att_id6_raw, ctx)
                if item_id6 is not None and att_id6 != item_id6:
                    raise RunIndexIsolationError(
                        f"attempts.id6 ({att_id6!r}) does not match owning run_items.id6 ({item_id6!r}) "
                        f"at position {position} attempt {attempt_no}"
                    )
            else:
                att_id6 = item_id6

            lane_id_raw = (
                attempt.get("worktree_lane_id")
                if "worktree_lane_id" in attempt
                else attempt.get("lane_id")
            )
            prompt_digest_raw = (
                attempt.get("prompt_sha256")
                if "prompt_sha256" in attempt
                else attempt.get("prompt_digest")
            )

            att_extra_raw = {
                str(k): v for k, v in attempt.items() if k not in _ATTEMPT_NAMED_KEYS
            }

            # Load matching lane collection receipt when present.
            if item_id6:
                receipt_path = lane_containment.collection_receipt_path(
                    run_dir,
                    {"position": position, "id6": item_id6},
                    attempt_no,
                )
                try:
                    rec_st = receipt_path.stat()
                except FileNotFoundError:
                    rec_st = None
                except OSError as exc:
                    raise RunIndexIsolationError(
                        f"collection receipt unreadable ({receipt_path.name}): {exc.strerror or exc}"
                    ) from exc

                if rec_st is not None and stat.S_ISREG(rec_st.st_mode):
                    try:
                        receipt_payload = json.loads(
                            receipt_path.read_text(encoding="utf-8")
                        )
                    except (OSError, ValueError) as exc:
                        raise RunIndexIsolationError(
                            f"collection receipt malformed ({receipt_path.name}): {exc}"
                        ) from exc
                    if not isinstance(receipt_payload, Mapping):
                        raise RunIndexIsolationError(
                            f"collection receipt is not a JSON object ({receipt_path.name})"
                        )
                    att_extra_raw["collection"] = dict(receipt_payload)

            att_extra_sanitized = sanitize_structured_value(
                att_extra_raw,
                repo_root=ctx.repo_root,
                runs_root=ctx.runs_root,
                privacy_ctx=ctx,
            )
            att_extra_json = _canonical_json(
                att_extra_sanitized if isinstance(att_extra_sanitized, dict) else {}
            )

            attempt_rows.append(
                {
                    "run_id": run_id,
                    "item_position": position,
                    "attempt_no": attempt_no,
                    "id6": att_id6,
                    "action": _as_sanitized_text(
                        attempt.get("action") if "action" in attempt else action, ctx
                    ),
                    "lane_id": _as_sanitized_text(lane_id_raw, ctx),
                    "worktree_branch": _as_sanitized_text(
                        attempt.get("worktree_branch"), ctx
                    ),
                    "worktree_base": _as_sanitized_text(
                        attempt.get("worktree_base"), ctx
                    ),
                    "worktree_disposition": _as_sanitized_text(
                        attempt.get("worktree_disposition"), ctx
                    ),
                    "starting_head": _as_sanitized_text(
                        attempt.get("starting_head"), ctx
                    ),
                    "ending_head": _as_sanitized_text(attempt.get("ending_head"), ctx),
                    "starting_status": _as_sanitized_text(
                        attempt.get("starting_status"), ctx
                    ),
                    "ending_status": _as_sanitized_text(
                        attempt.get("ending_status"), ctx
                    ),
                    "model": _as_sanitized_text(attempt.get("model"), ctx),
                    "model_source": _as_sanitized_text(
                        attempt.get("model_source"), ctx
                    ),
                    "host_posture": _as_sanitized_text(
                        attempt.get("host_posture"), ctx, key_hint="host_posture"
                    ),
                    "prompt_digest": _as_sanitized_text(prompt_digest_raw, ctx),
                    "started_at": _as_sanitized_text(attempt.get("started_at"), ctx),
                    "ended_at": _as_sanitized_text(attempt.get("ended_at"), ctx),
                    "exit_code": _as_int(attempt.get("exit_code")),
                    "disposition": _as_sanitized_text(attempt.get("disposition"), ctx),
                    "finalized": _as_sanitized_text(attempt.get("finalized"), ctx),
                    "integrated": _as_sanitized_text(attempt.get("integrated"), ctx),
                    "integration_signal": _as_sanitized_text(
                        attempt.get("integration_signal"), ctx
                    ),
                    "integration_detail": _as_sanitized_text(
                        attempt.get("integration_detail"), ctx
                    ),
                    "corrections_made": _as_count(attempt.get("corrections_made")),
                    "corroboration_verdict": _as_sanitized_text(
                        attempt.get("corroboration_verdict"), ctx
                    ),
                    "verify_model": _as_sanitized_text(
                        attempt.get("verify_model"), ctx
                    ),
                    "verify_exit_code": _as_int(attempt.get("verify_exit_code")),
                    "verify_has_evidence": _as_bool_int(
                        attempt.get("verify_has_evidence")
                    ),
                    "verify_verdict_state": _as_sanitized_text(
                        attempt.get("verify_verdict_state"), ctx
                    ),
                    "verify_verdict_recognized": _as_bool_int(
                        attempt.get("verify_verdict_recognized")
                    ),
                    "verification_status": _as_sanitized_text(
                        attempt.get("verification_status"), ctx
                    ),
                    "questions_verdict": _as_sanitized_text(
                        attempt.get("questions_verdict"),
                        ctx,
                        key_hint="questions_verdict",
                    ),
                    "tests_run_json": _as_sanitized_json(
                        attempt.get("tests_run"), ctx, key_hint="tests_run"
                    ),
                    "extra_json": att_extra_json,
                }
            )

    return item_rows, attempt_rows


def _extract_run_event_rows(
    run_dir: Path,
    run_id: str,
    *,
    ctx: PrivacyContext,
) -> list[dict[str, Any]]:
    events_path = run_dir / "events.jsonl"
    try:
        st = events_path.stat()
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise RunIndexIsolationError(
            f"events.jsonl unreadable: {exc.strerror or exc}"
        ) from exc

    if not stat.S_ISREG(st.st_mode):
        return []

    # Verify readability explicitly because iter_event_lines silently returns on OSError.
    try:
        with events_path.open("r", encoding="utf-8"):
            pass
    except OSError as exc:
        raise RunIndexIsolationError(
            f"events.jsonl unreadable: {exc.strerror or exc}"
        ) from exc

    rows: list[dict[str, Any]] = []
    for lineno, parsed in run_analytics_sources.iter_event_lines(events_path):
        if parsed is None:
            raise RunIndexIsolationError(
                f"events.jsonl line {lineno} is malformed or truncated"
            )
        sanitized_payload = sanitize_structured_value(
            parsed,
            repo_root=ctx.repo_root,
            runs_root=ctx.runs_root,
            privacy_ctx=ctx,
        )
        payload_dict = sanitized_payload if isinstance(sanitized_payload, dict) else {}
        at_val = parsed.get("at") or parsed.get("timestamp") or parsed.get("ts")
        event_val = parsed.get("event") or parsed.get("type")
        id6_val = parsed.get("id6") or parsed.get("artifact_id")
        pos_val = (
            parsed.get("position")
            if "position" in parsed
            else parsed.get("item_position")
        )
        rows.append(
            {
                "run_id": run_id,
                "ordinal": lineno,
                "at": _as_sanitized_text(at_val, ctx),
                "event": _as_sanitized_text(event_val, ctx),
                "id6": _as_artifact_id(id6_val, ctx),
                "position": _as_int(pos_val),
                "payload_json": _canonical_json(payload_dict),
            }
        )
    return rows


def _is_structured_indexed_file(rel: PurePosixPath) -> bool:
    rel_posix = rel.as_posix()
    if rel_posix in _STRUCTURED_TOP_LEVEL_FILES:
        return True
    parts = rel.parts
    if len(parts) >= 2:
        top = parts[0]
        suffix = rel.suffix.lower()
        if top in _STRUCTURED_SUBDIR_JSON and suffix == ".json":
            return True
        if top == "telemetry" and suffix == ".jsonl":
            return True
    return False


def _classify_run_file_role(rel: PurePosixPath) -> str:
    parts = rel.parts
    rel_posix = rel.as_posix()
    top = parts[0] if parts else ""
    if top == "prompts":
        return "prompt"
    if top == "sessions":
        return "session"
    if top in ("lane-reports", "lane_reports", "lane-submissions", "submissions"):
        return "lane-report"
    if top == "reports" and "lane" in rel_posix.lower():
        return "lane-report"
    if len(parts) >= 2 and rel.suffix.lower() == ".md":
        if any("lane" in p.lower() or p.startswith("attempt-") for p in parts[:-1]):
            return "lane-report"
    if rel_posix in (
        "execution-report.md",
        "decisions-and-questions.md",
        "answers.md",
        "runbook.md",
    ):
        return "report"
    if len(parts) == 1 and rel.suffix.lower() == ".md":
        return "report"
    if top == "reports":
        return "report"
    return "other"


def _extract_run_file_rows(
    run_dir: Path,
    run_id: str,
    *,
    ctx: PrivacyContext,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in run_index_relevant_files(run_dir, repo_root=ctx.repo_root):
        rel = PurePosixPath(path.relative_to(run_dir).as_posix())
        if _is_structured_indexed_file(rel):
            continue
        try:
            st = path.stat()
            digest = _sha256_file(path)
        except OSError as exc:
            raise RunIndexIsolationError(
                f"run file unreadable ({rel.as_posix()}): {exc.strerror or exc}"
            ) from exc
        rel_posix = rel.as_posix()
        if ctx.contains_sensitive_text(rel_posix):
            continue
        rows.append(
            {
                "run_id": run_id,
                "rel_path": rel_posix,
                "file_role": _classify_run_file_role(rel),
                "size": int(st.st_size),
                "content_digest": digest,
            }
        )
    return rows


# --- Extension hooks populated by sibling child 34mub-ses61 ------------------------------------


def _extract_run_outcomes(
    run_dir: Path,
    run_id: str,
    state: Mapping[str, Any],
    repo_root: Path,
    runs_root: Path,
) -> list[dict[str, Any]]:
    """Extension hook for ``run_outcomes`` (implemented by child ``34mub-ses61``)."""
    _ = (run_dir, run_id, state, repo_root, runs_root)
    return []


def _extract_run_questions(
    run_dir: Path,
    run_id: str,
    repo_root: Path,
    runs_root: Path,
) -> list[dict[str, Any]]:
    """Extension hook for ``run_questions`` (implemented by child ``34mub-ses61``)."""
    _ = (run_dir, run_id, repo_root, runs_root)
    return []


def _extract_run_telemetry(
    run_dir: Path,
    run_id: str,
    repo_root: Path,
    runs_root: Path,
) -> list[dict[str, Any]]:
    """Extension hook for ``run_telemetry`` (implemented by child ``34mub-ses61``)."""
    _ = (run_dir, run_id, repo_root, runs_root)
    return []


def _extract_turn_steps(
    run_dir: Path,
    run_id: str,
    state: Mapping[str, Any],
    repo_root: Path,
    runs_root: Path,
) -> list[dict[str, Any]]:
    """Extension hook for ``turn_steps`` (implemented by child ``34mub-ses61``)."""
    _ = (run_dir, run_id, state, repo_root, runs_root)
    return []


# --- SQLite mutation helpers -------------------------------------------------------------------


def _clear_all_run_tables(conn: sqlite3.Connection) -> None:
    for table in RUN_INDEX_TABLES:
        conn.execute(f"DELETE FROM {table}")


def _delete_run_rows(conn: sqlite3.Connection, run_id: str) -> None:
    for table in RUN_INDEX_TABLES:
        conn.execute(f"DELETE FROM {table} WHERE run_id = ?", (run_id,))


def _insert_run_bundle(
    conn: sqlite3.Connection,
    run_id: str,
    *,
    run_row: dict[str, Any],
    item_rows: list[dict[str, Any]],
    attempt_rows: list[dict[str, Any]],
    event_rows: list[dict[str, Any]],
    file_rows: list[dict[str, Any]],
    outcome_rows: list[dict[str, Any]],
    question_rows: list[dict[str, Any]],
    telemetry_rows: list[dict[str, Any]],
    step_rows: list[dict[str, Any]],
) -> None:
    _delete_run_rows(conn, run_id)

    conn.execute(
        """
        INSERT INTO runs (
            run_id, host, driver, driver_sha256, schema_version,
            created_at, updated_at, terminal, source_fingerprint,
            selectors_json, options_json, run_order, driver_restarts,
            git_commit, aw_version, git_dirty, manifest_sha256,
            runbook_sha256, host_capabilities_json, extra_json
        ) VALUES (
            :run_id, :host, :driver, :driver_sha256, :schema_version,
            :created_at, :updated_at, :terminal, :source_fingerprint,
            :selectors_json, :options_json, :run_order, :driver_restarts,
            :git_commit, :aw_version, :git_dirty, :manifest_sha256,
            :runbook_sha256, :host_capabilities_json, :extra_json
        )
        """,
        run_row,
    )

    if item_rows:
        conn.executemany(
            """
            INSERT INTO run_items (
                run_id, position, id6, artifact_type, action,
                initial_status, item_status, plan_role, set_id, order_nn,
                from_backlog, needs_input, run_state_status,
                dependencies_json, extra_json
            ) VALUES (
                :run_id, :position, :id6, :artifact_type, :action,
                :initial_status, :item_status, :plan_role, :set_id, :order_nn,
                :from_backlog, :needs_input, :run_state_status,
                :dependencies_json, :extra_json
            )
            """,
            item_rows,
        )

    if attempt_rows:
        conn.executemany(
            """
            INSERT INTO attempts (
                run_id, item_position, attempt_no, id6, action,
                lane_id, worktree_branch, worktree_base, worktree_disposition,
                starting_head, ending_head, starting_status, ending_status,
                model, model_source, host_posture, prompt_digest,
                started_at, ended_at, exit_code, disposition, finalized,
                integrated, integration_signal, integration_detail,
                corrections_made, corroboration_verdict, verify_model,
                verify_exit_code, verify_has_evidence, verify_verdict_state,
                verify_verdict_recognized, verification_status,
                questions_verdict, tests_run_json, extra_json
            ) VALUES (
                :run_id, :item_position, :attempt_no, :id6, :action,
                :lane_id, :worktree_branch, :worktree_base, :worktree_disposition,
                :starting_head, :ending_head, :starting_status, :ending_status,
                :model, :model_source, :host_posture, :prompt_digest,
                :started_at, :ended_at, :exit_code, :disposition, :finalized,
                :integrated, :integration_signal, :integration_detail,
                :corrections_made, :corroboration_verdict, :verify_model,
                :verify_exit_code, :verify_has_evidence, :verify_verdict_state,
                :verify_verdict_recognized, :verification_status,
                :questions_verdict, :tests_run_json, :extra_json
            )
            """,
            attempt_rows,
        )

    if event_rows:
        conn.executemany(
            """
            INSERT INTO run_events (
                run_id, ordinal, at, event, id6, position, payload_json
            ) VALUES (
                :run_id, :ordinal, :at, :event, :id6, :position, :payload_json
            )
            """,
            event_rows,
        )

    if file_rows:
        conn.executemany(
            """
            INSERT INTO run_files (
                run_id, rel_path, file_role, size, content_digest
            ) VALUES (
                :run_id, :rel_path, :file_role, :size, :content_digest
            )
            """,
            file_rows,
        )

    if outcome_rows:
        conn.executemany(
            """
            INSERT INTO run_outcomes (
                run_id, item_position, attempt_no, outcome_role, disposition,
                summary_digest, files_changed_json, tests_json, commits_json,
                starting_head, ending_head, pushed, verdict,
                corrections_made, extra_json
            ) VALUES (
                :run_id, :item_position, :attempt_no, :outcome_role, :disposition,
                :summary_digest, :files_changed_json, :tests_json, :commits_json,
                :starting_head, :ending_head, :pushed, :verdict,
                :corrections_made, :extra_json
            )
            """,
            outcome_rows,
        )

    if question_rows:
        conn.executemany(
            """
            INSERT INTO run_questions (
                run_id, question_id, item_position, id6, oq_id, action,
                created_at, answered_at, status, gates_verdict,
                fingerprint, artifact_hash, extra_json
            ) VALUES (
                :run_id, :question_id, :item_position, :id6, :oq_id, :action,
                :created_at, :answered_at, :status, :gates_verdict,
                :fingerprint, :artifact_hash, :extra_json
            )
            """,
            question_rows,
        )

    if telemetry_rows:
        conn.executemany(
            """
            INSERT INTO run_telemetry (
                run_id, execution_id, event_kind, phase, item_position,
                attempt_no, at, duration_seconds, cpu_seconds, rss_bytes,
                load_1m, memory_available_bytes, probe_error_count, extra_json
            ) VALUES (
                :run_id, :execution_id, :event_kind, :phase, :item_position,
                :attempt_no, :at, :duration_seconds, :cpu_seconds, :rss_bytes,
                :load_1m, :memory_available_bytes, :probe_error_count, :extra_json
            )
            """,
            telemetry_rows,
        )

    if step_rows:
        conn.executemany(
            """
            INSERT INTO turn_steps (
                run_id, item_position, attempt_no, turn_role, turn_index,
                step_index, at, step_type, tool_name, duration_seconds,
                tokens_input, tokens_output, tokens_cache_read,
                tokens_cache_write, tokens_reasoning, tokens_total,
                cost_amount, cost_currency, item_id, extra_json
            ) VALUES (
                :run_id, :item_position, :attempt_no, :turn_role, :turn_index,
                :step_index, :at, :step_type, :tool_name, :duration_seconds,
                :tokens_input, :tokens_output, :tokens_cache_read,
                :tokens_cache_write, :tokens_reasoning, :tokens_total,
                :cost_amount, :cost_currency, :item_id, :extra_json
            )
            """,
            step_rows,
        )


def _read_meta_value(conn: sqlite3.Connection, key: str) -> str:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    if row is None or row[0] is None:
        return ""
    return str(row[0])


# --- Public refresh and join API ---------------------------------------------------------------


def refresh_run_index(
    conn: sqlite3.Connection,
    repo_root: Path | str,
    *,
    runs_root: Path | str | None = None,
    force: bool = False,
) -> RunIndexRefreshResult:
    """Refresh all nine run tables in *conn* incrementally and read-only on *runs_root*."""
    repo_p = Path(repo_root).expanduser().resolve()
    resolved_runs_root = resolve_runs_root(repo_p, runs_root=runs_root)
    runs_root_key = format_runs_root(resolved_runs_root, repo_p)
    privacy_ctx = build_privacy_context(repo_p, resolved_runs_root)

    started_outer = not conn.in_transaction
    stored_runs_root = _read_meta_value(conn, "runs_root")
    stored_version = _read_meta_value(conn, "run_reader_version")

    root_changed = bool(stored_runs_root) and stored_runs_root != runs_root_key
    version_changed = stored_version != RUN_READER_VERSION
    reset_triggered = bool(force or root_changed or version_changed)
    need_clear = bool(reset_triggered or stored_runs_root != runs_root_key)

    if need_clear:
        conn.execute("SAVEPOINT run_index_reset")
        try:
            _clear_all_run_tables(conn)
            conn.executemany(
                "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                (
                    ("runs_root", runs_root_key),
                    ("run_reader_version", RUN_READER_VERSION),
                ),
            )
        except Exception:
            conn.execute("ROLLBACK TO SAVEPOINT run_index_reset")
            conn.execute("RELEASE SAVEPOINT run_index_reset")
            raise
        else:
            conn.execute("RELEASE SAVEPOINT run_index_reset")

    incomplete_runs: list[IncompleteRun] = []
    refreshed_runs: list[str] = []
    skipped_runs: list[str] = []
    deleted_runs: list[str] = []

    try:
        discovered_dirs = discover_run_dirs(resolved_runs_root, repo_root=repo_p)
    except OSError as exc:
        incomplete_runs.append(
            IncompleteRun(
                run_id=resolved_runs_root.name or "runs_root",
                reason=_sanitize_error_reason(
                    f"runs_root unreadable: {exc.strerror or exc}", privacy_ctx
                ),
            )
        )
        discovered_dirs = []

    discovered_ids = {d.name for d in discovered_dirs}

    existing_rows = conn.execute(
        "SELECT run_id, terminal, source_fingerprint FROM runs"
    ).fetchall()
    existing_map: dict[str, tuple[int, str]] = {
        str(r[0]): (int(r[1] or 0), str(r[2] or "")) for r in existing_rows
    }

    # Remove runs that are no longer on disk across all nine tables.
    removed_ids = sorted(set(existing_map.keys()) - discovered_ids)
    if removed_ids:
        conn.execute("SAVEPOINT run_index_prune")
        try:
            for rid in removed_ids:
                _delete_run_rows(conn, rid)
                deleted_runs.append(rid)
        except Exception:
            conn.execute("ROLLBACK TO SAVEPOINT run_index_prune")
            conn.execute("RELEASE SAVEPOINT run_index_prune")
            raise
        else:
            conn.execute("RELEASE SAVEPOINT run_index_prune")

    # Process each discovered run directory with per-run isolation.
    for run_dir in discovered_dirs:
        run_id = run_dir.name
        try:
            is_terminal = bool(run_analytics_cache.run_is_terminal(run_dir))
            fingerprint = compute_source_fingerprint(
                run_dir,
                run_reader_version=RUN_READER_VERSION,
                repo_root=repo_p,
            )
            prev = existing_map.get(run_id)
            if (
                not force
                and is_terminal
                and prev is not None
                and prev[0] == 1
                and prev[1] == fingerprint
            ):
                skipped_runs.append(run_id)
                continue

            state = runner_shared.load_state(run_dir)
            run_row = _extract_run_row(
                run_dir,
                run_id,
                state,
                is_terminal=is_terminal,
                fingerprint=fingerprint,
                ctx=privacy_ctx,
            )
            item_rows, attempt_rows = _extract_run_item_and_attempt_rows(
                run_dir,
                run_id,
                state,
                ctx=privacy_ctx,
            )
            event_rows = _extract_run_event_rows(run_dir, run_id, ctx=privacy_ctx)
            file_rows = _extract_run_file_rows(run_dir, run_id, ctx=privacy_ctx)
            outcome_rows = _extract_run_outcomes(
                run_dir, run_id, state, repo_p, resolved_runs_root
            )
            question_rows = _extract_run_questions(
                run_dir, run_id, repo_p, resolved_runs_root
            )
            telemetry_rows = _extract_run_telemetry(
                run_dir, run_id, repo_p, resolved_runs_root
            )
            step_rows = _extract_turn_steps(
                run_dir, run_id, state, repo_p, resolved_runs_root
            )
        except (
            RunIndexIsolationError,
            runner_shared.DriverError,
            runner_shared.CorruptRunStateError,
            OSError,
            ValueError,
        ) as exc:
            incomplete_runs.append(
                IncompleteRun(
                    run_id=run_id,
                    reason=_sanitize_error_reason(str(exc), privacy_ctx),
                )
            )
            continue

        conn.execute("SAVEPOINT run_index_run")
        try:
            _insert_run_bundle(
                conn,
                run_id,
                run_row=run_row,
                item_rows=item_rows,
                attempt_rows=attempt_rows,
                event_rows=event_rows,
                file_rows=file_rows,
                outcome_rows=outcome_rows,
                question_rows=question_rows,
                telemetry_rows=telemetry_rows,
                step_rows=step_rows,
            )
        except sqlite3.Error as exc:
            conn.execute("ROLLBACK TO SAVEPOINT run_index_run")
            conn.execute("RELEASE SAVEPOINT run_index_run")
            incomplete_runs.append(
                IncompleteRun(
                    run_id=run_id,
                    reason=_sanitize_error_reason(
                        f"sqlite write failed: {exc}", privacy_ctx
                    ),
                )
            )
            continue
        else:
            conn.execute("RELEASE SAVEPOINT run_index_run")
            refreshed_runs.append(run_id)

    if started_outer:
        conn.commit()

    runs_indexed = int(conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0])
    if runs_indexed == 0:
        coverage_status = "unknown"
    elif incomplete_runs:
        coverage_status = "incomplete"
    else:
        coverage_status = "complete"

    return RunIndexRefreshResult(
        runs_indexed=runs_indexed,
        runs_root=runs_root_key,
        coverage_status=coverage_status,
        incomplete_runs=tuple(incomplete_runs),
        refreshed_runs=tuple(refreshed_runs),
        skipped_runs=tuple(skipped_runs),
        deleted_runs=tuple(deleted_runs),
        reset_triggered=reset_triggered,
    )


def join_event_attempt(
    conn: sqlite3.Connection,
    run_id: str,
    attempt: int,
    *,
    item_position: int | None = None,
    runs_root: Path | str | None = None,
) -> AttemptJoinResult:
    """Join an event's ``(run_id, attempt)`` to ``attempts``, surfacing ambiguity explicitly."""
    runs_indexed = int(conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0])
    resolved_runs_root = (
        str(runs_root) if runs_root is not None else _read_meta_value(conn, "runs_root")
    )
    coverage_status = "unknown" if runs_indexed == 0 else "complete"

    cols_sql = ", ".join(_ATTEMPT_COLUMNS)
    if item_position is not None:
        raw_rows = conn.execute(
            f"SELECT {cols_sql} FROM attempts "
            "WHERE run_id = ? AND item_position = ? AND attempt_no = ? "
            "ORDER BY item_position",
            (run_id, int(item_position), int(attempt)),
        ).fetchall()
    else:
        raw_rows = conn.execute(
            f"SELECT {cols_sql} FROM attempts "
            "WHERE run_id = ? AND attempt_no = ? "
            "ORDER BY item_position",
            (run_id, int(attempt)),
        ).fetchall()

    rows = tuple(dict(zip(_ATTEMPT_COLUMNS, raw_row)) for raw_row in raw_rows)
    if item_position is None and len(rows) > 1:
        ambiguous = True
        matches_desc = ", ".join(
            f"item_position={r['item_position']} (id6={r['id6']})" for r in rows
        )
        ambiguity_reason: str | None = (
            f"Ambiguous join for run_id={run_id} attempt={attempt} without item_position: "
            f"matched {len(rows)} queue positions: {matches_desc}"
        )
    else:
        ambiguous = False
        ambiguity_reason = None

    return AttemptJoinResult(
        run_id=run_id,
        attempt=int(attempt),
        item_position=int(item_position) if item_position is not None else None,
        rows=rows,
        ambiguous=ambiguous,
        ambiguity_reason=ambiguity_reason,
        runs_indexed=runs_indexed,
        runs_root=resolved_runs_root,
        coverage_status=coverage_status,
    )
