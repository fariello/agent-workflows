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

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import getpass
import hashlib
import json
import math
import os
import re
import socket
import sqlite3
import stat
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence

from agent_workflows import (
    artifact_core,
    lane_containment,
    leak_sanitizer,
    question_inbox,
    run_analytics_cache,
    run_analytics_sources,
    run_analytics_telemetry,
    run_dashboard,
    runner_shared,
)

__all__ = [
    "RUN_READER_VERSION",
    "RUN_INDEX_TABLES",
    "TURN_ROLES",
    "FORBIDDEN_KEYS",
    "PATH_FIELD_KEYS",
    "RunIndexIsolationError",
    "PrivacyContext",
    "IncompleteRun",
    "RunCoverage",
    "RunIndexRefreshResult",
    "AttemptJoinResult",
    "ArtifactRunsResult",
    "ArtifactsRunSummary",
    "IndexedRunBundle",
    "build_privacy_context",
    "relativize_or_drop_path",
    "sanitize_structured_value",
    "format_canonical_decimal",
    "resolve_runs_root",
    "format_runs_root",
    "discover_run_dirs",
    "run_index_relevant_files",
    "compute_source_fingerprint",
    "derive_host_and_driver",
    "refresh_run_index",
    "read_run_coverage",
    "join_event_attempt",
    "query_artifact_runs",
    "query_artifacts_run_summary",
    "list_indexed_run_ids",
    "load_indexed_run_bundle",
    "load_indexed_runs",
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

# Closed turn_role registry matching spec 34yef-mak44 R-03.
TURN_ROLES: tuple[str, ...] = (
    "execute",
    "verify",
    "correction",
    "carrier-verification",
    "gate-answer",
    "merge-conflict",
    "defect-reask",
    "questions-reask",
    "combined-red",
    "spec-anchor",
    "hook-refusal",
    "audit",
    "review",
    "review-step",
    "produce",
)
_TURN_ROLES_SET: frozenset[str] = frozenset(TURN_ROLES)

_OUTCOME_STEM_RE = re.compile(
    rf"\A(?P<pos>\d+)-(?P<id6>{artifact_core.ARTIFACT_ID_PATTERN})"
    r"(?:-attempt-(?P<att>\d+))?"
    r"(?P<ver>-verification)?\Z",
    re.ASCII,
)
_OUTCOME_ATTEMPT_RE = re.compile(r"-attempt-(?P<att>\d+)(?:-verification)?\Z", re.ASCII)
_LEADING_POS_RE = re.compile(r"\A(?P<pos>\d+)-", re.ASCII)

_OUTCOME_NAMED_KEYS: frozenset[str] = frozenset(
    {
        "run_id",
        "position",
        "item_position",
        "attempt",
        "attempt_no",
        "outcome_role",
        "disposition",
        "summary",
        "files_changed",
        "tests",
        "commits",
        "starting_head",
        "ending_head",
        "pushed",
        "verdict",
        "corrections_made",
    }
)

_QUESTION_NAMED_KEYS: frozenset[str] = frozenset(
    {
        "run_id",
        "question_id",
        "qid",
        "position",
        "item_position",
        "artifact_id6",
        "artifact_id",
        "id6",
        "oq_id",
        "action",
        "created_at",
        "answered_at",
        "status",
        "blocking",
        "gates_verdict",
        "fingerprint",
        "artifact_hash",
    }
)

_QUESTION_FORBIDDEN_KEYS: frozenset[str] = frozenset(
    {
        "text",
        "subject_and_purpose",
        "options",
        "label",
        "description",
        "option_details",
        "recommendation",
        "recommendation_absence_reason",
        "uncertainty",
        "evidence",
        "evidence_none_reason",
        "artifact_summary",
        "answer",
        "previous_answer",
        "sender",
        "summary",
    }
)

_OUTCOME_FORBIDDEN_KEYS: frozenset[str] = _QUESTION_FORBIDDEN_KEYS

_TELEMETRY_NAMED_KEYS: frozenset[str] = frozenset(
    {
        "run_id",
        "execution_id",
        "event_kind",
        "phase",
        "position",
        "attempt",
        "wall_timestamp",
        "duration_seconds",
        "probe_error_count",
    }
)

_TELEMETRY_NAMED_RESOURCE_KEYS: frozenset[str] = frozenset(
    {
        "process_cpu_seconds",
        "process_rss_bytes",
        "load_average_1m",
        "memory_available_bytes",
    }
)

_ISO_CURRENCY_RE = re.compile(r"\A[A-Z]{3}\Z", re.ASCII)
_AW_ITEM_LINE_RE = re.compile(r"\A[ \t]*AW-ITEM:[ \t]*([^\s]+)[ \t]*\Z")
_VALID_AW_ITEM_ID_RE = re.compile(r"\A[EV]-\d+[a-z]?\Z")
_FENCE_LINE_RE = re.compile(r"\A[ \t]*(`{3,}|~{3,})(.*)\Z")
_PROMPT1_REVIEW_STEP_RE = re.compile(r"\Areview-step-0?1-[a-z0-9-]+\Z", re.ASCII)
_NATURAL_NUM_SPLIT_RE = re.compile(r"(\d+)")

_STEP_FORBIDDEN_KEYS: frozenset[str] = frozenset(
    {
        "text",
        "content",
        "message",
        "response",
        "thinking",
        "reasoning_text",
        "tool_input",
        "tool_output",
        "input",
        "output",
        "arguments",
        "parameters",
        "params",
        "command",
        "commandline",
        "aggregated_output",
        "result",
        "error",
        "stdout",
        "stderr",
        "prompt",
        "changes",
        "diff",
        "patch",
        "part",
        "step_update",
        "tool_info",
        "item",
        "usage",
        "tokens",
        "cost",
        "cost_amount",
        "cost_currency",
        "currency",
    }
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
class RunCoverage:
    """Explicit coverage disclosure for any answer reading the nine run tables."""

    runs_indexed: int
    runs_root: str
    coverage_status: str
    incomplete_runs: tuple[IncompleteRun, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "runs_indexed": self.runs_indexed,
            "runs_root": self.runs_root,
            "coverage_status": self.coverage_status,
        }
        if self.incomplete_runs:
            out["incomplete_runs"] = [r.to_dict() for r in self.incomplete_runs]
        return out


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
class ArtifactRunsResult:
    """Artifact-to-run join result with explicit coverage, ambiguity, and tracked rows."""

    id6: str
    coverage: RunCoverage
    local_runs: tuple[dict[str, Any], ...]
    ambiguous_joins: tuple[AttemptJoinResult, ...] = ()
    tracked_execution: Mapping[str, tuple[dict[str, Any], ...]] = field(
        default_factory=dict
    )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id6": self.id6,
            "runs_indexed": self.coverage.runs_indexed,
            "runs_root": self.coverage.runs_root,
            "coverage_status": self.coverage.coverage_status,
            "local_runs": [dict(r) for r in self.local_runs],
        }
        if self.coverage.incomplete_runs:
            out["incomplete_runs"] = [
                r.to_dict() for r in self.coverage.incomplete_runs
            ]
        if self.ambiguous_joins:
            out["ambiguous_joins"] = [j.to_dict() for j in self.ambiguous_joins]
        if self.tracked_execution:
            out["tracked_execution"] = {
                table: [dict(r) for r in rows]
                for table, rows in self.tracked_execution.items()
            }
        return out


@dataclass(frozen=True)
class ArtifactsRunSummary:
    """Per-artifact local run/attempt counts paired with one shared RunCoverage envelope."""

    coverage: RunCoverage
    by_id6: Mapping[str, dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_coverage": self.coverage.to_dict(),
            "by_id6": {k: dict(v) for k, v in self.by_id6.items()},
        }


@dataclass(frozen=True)
class IndexedRunBundle:
    """Structured rows loaded from all nine SQLite run tables for a single run."""

    run_id: str
    run: dict[str, Any]
    items: tuple[dict[str, Any], ...]
    events: tuple[dict[str, Any], ...]
    outcomes: tuple[dict[str, Any], ...]
    questions: tuple[dict[str, Any], ...]
    telemetry: tuple[dict[str, Any], ...]
    turn_steps: tuple[dict[str, Any], ...]
    files: tuple[dict[str, Any], ...]
    file_roles: dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "run": dict(self.run),
            "items": [dict(i) for i in self.items],
            "events": [dict(e) for e in self.events],
            "outcomes": [dict(o) for o in self.outcomes],
            "questions": [dict(q) for q in self.questions],
            "telemetry": [dict(t) for t in self.telemetry],
            "turn_steps": [dict(s) for s in self.turn_steps],
            "files": [dict(f) for f in self.files],
            "file_roles": dict(self.file_roles),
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


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        if math.isnan(num) or math.isinf(num):
            return None
        return num
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def _as_nonneg_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value) or value < 0:
            return None
        return int(value)
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


def format_canonical_decimal(value: Any) -> str | None:
    """Format a non-negative numeric cost as an exact canonical base-10 decimal string.

    Matches spec ``34yef-mak44`` R-06: ``^(0|[1-9][0-9]*)(\\.[0-9]+)?$`` with no scientific
    notation and no redundant trailing fractional zeros (e.g. ``5e-05`` -> ``"0.00005"``,
    ``1.50`` -> ``"1.5"``, ``0.0`` -> ``"0"``). Returns ``None`` for ``None`` or blank text.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError(f"non-finite decimal value: {value!r}")
        dec = Decimal(repr(value))
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        try:
            dec = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"invalid decimal value: {value!r}") from exc
    else:
        raise ValueError(f"unsupported decimal value type: {type(value).__name__}")

    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"non-finite decimal value: {value!r}")
    if dec < 0:
        raise ValueError(f"negative decimal value: {value!r}")
    if dec == 0:
        return "0"
    rendered = format(dec, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered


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


def _is_analytics_entry(
    path: Path,
    repo_root: Path | str | None = None,
    *,
    analytics_roots: Sequence[Path] | None = None,
) -> bool:
    if path.name == runner_shared.ANALYTICS_DIRNAME:
        return True
    if runner_shared.path_is_within_analytics(
        path, repo_root, analytics_roots=analytics_roots
    ):
        return True
    return False


def discover_run_dirs(
    runs_root: Path | str,
    repo_root: Path | str | None = None,
    *,
    analytics_roots: Sequence[Path] | None = None,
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

    resolved_analytics_roots: Sequence[Path] | None = analytics_roots
    discovered: list[Path] = []
    for child in sorted(root.iterdir(), key=lambda p: p.name):
        try:
            child_st = child.lstat()
        except OSError:
            continue
        if not stat.S_ISDIR(child_st.st_mode):
            continue
        if child.name == runner_shared.ANALYTICS_DIRNAME:
            continue
        if resolved_analytics_roots is None:
            resolved_analytics_roots = runner_shared.resolve_analytics_roots(
                repo_root, reference_path=root
            )
        if _is_analytics_entry(
            child, repo_root, analytics_roots=resolved_analytics_roots
        ):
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
    analytics_roots: Sequence[Path] | None = None,
) -> list[Path]:
    """Return every regular file inside *run_dir* relevant to the nine run tables.

    Covers all structured inputs (``state.json``, ``events.jsonl``, ``manifest.json``,
    ``outcomes/*.json``, ``telemetry/*.jsonl``, ``telemetry.jsonl``, ``questions/*.json``,
    ``answers/*.json``, ``collections/*.json``) and all uncopied text files indexed into
    ``run_files`` (``sessions/``, ``prompts/``, reports, lane reports, etc.), while
    ignoring ``driver.lock`` and anything within ``analytics/``.
    """
    base = Path(run_dir)
    roots: tuple[Path, ...] = (
        tuple(analytics_roots)
        if analytics_roots is not None
        else runner_shared.resolve_analytics_roots(repo_root, reference_path=base)
    )
    found: list[Path] = []

    def _onerror(exc: OSError) -> None:
        raise exc

    for dirpath, dirnames, filenames in os.walk(
        base, topdown=True, onerror=_onerror, followlinks=False
    ):
        cur_dir = Path(dirpath)
        cur_dir_resolved = cur_dir.resolve()
        if runner_shared.path_is_within_analytics(
            cur_dir_resolved,
            repo_root,
            analytics_roots=roots,
            path_is_resolved=True,
        ):
            dirnames[:] = []
            continue

        # Prune analytics subtrees deterministically in place so we never descend.
        kept_dirs: list[str] = []
        for dname in sorted(dirnames):
            sub = cur_dir / dname
            if (
                dname == runner_shared.ANALYTICS_DIRNAME
                or runner_shared.path_is_within_analytics(
                    sub, repo_root, analytics_roots=roots
                )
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
            if runner_shared.path_is_within_analytics(
                cur_dir_resolved / fname,
                repo_root,
                analytics_roots=roots,
                path_is_resolved=True,
            ):
                continue
            found.append(fpath)

    found.sort(key=lambda p: p.relative_to(base).as_posix())
    return found


def compute_source_fingerprint(
    run_dir: Path | str,
    *,
    run_reader_version: str = RUN_READER_VERSION,
    repo_root: Path | str | None = None,
    analytics_roots: Sequence[Path] | None = None,
) -> str:
    """Compute a deterministic SHA-256 fingerprint across all run-index inputs."""
    base = Path(run_dir)
    members: list[dict[str, Any]] = []
    for path in run_index_relevant_files(
        base, repo_root=repo_root, analytics_roots=analytics_roots
    ):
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
    analytics_roots: Sequence[Path] | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in run_index_relevant_files(
        run_dir, repo_root=ctx.repo_root, analytics_roots=analytics_roots
    ):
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


# --- Outcome, question, telemetry, and turn-step extractors (34mub-ses61) ----------------------


def _queue_attempt_metadata(
    state: Mapping[str, Any],
) -> tuple[
    dict[int, int],
    dict[str, list[int]],
    dict[int, str],
    dict[int, list[tuple[int, Mapping[str, Any]]]],
]:
    """Return ``(last_attempt_by_pos, positions_by_id6, action_by_pos, attempts_by_pos)``."""
    last_attempt_by_pos: dict[int, int] = {}
    positions_by_id6: dict[str, list[int]] = {}
    action_by_pos: dict[int, str] = {}
    attempts_by_pos: dict[int, list[tuple[int, Mapping[str, Any]]]] = {}

    queue = state.get("queue")
    if not isinstance(queue, Sequence) or isinstance(queue, (str, bytes)):
        return last_attempt_by_pos, positions_by_id6, action_by_pos, attempts_by_pos

    for idx, item in enumerate(queue, start=1):
        if not isinstance(item, Mapping):
            continue
        raw_pos = item.get("position")
        pos = _as_int(raw_pos) if raw_pos is not None else idx
        if pos is None:
            continue

        raw_id6 = str(item.get("id6") or "").strip()
        if raw_id6:
            positions_by_id6.setdefault(raw_id6, []).append(pos)

        raw_action = str(item.get("action") or "").strip().lower()
        if raw_action:
            action_by_pos[pos] = raw_action

        highest = 0
        raw_attempts = item.get("attempts")
        att_entries: list[tuple[int, Mapping[str, Any]]] = []
        if isinstance(raw_attempts, Sequence) and not isinstance(
            raw_attempts, (str, bytes)
        ):
            for att_idx, att in enumerate(raw_attempts, start=1):
                if not isinstance(att, Mapping):
                    continue
                raw_no = att.get("number")
                if raw_no is None:
                    raw_no = att.get("attempt")
                if raw_no is None:
                    raw_no = att.get("attempt_no")
                att_no = _as_int(raw_no) if raw_no is not None else att_idx
                if att_no is not None and att_no >= 1:
                    if att_no > highest:
                        highest = att_no
                    att_entries.append((att_no, att))
        last_attempt_by_pos[pos] = highest if highest >= 1 else 1
        attempts_by_pos[pos] = att_entries

    return last_attempt_by_pos, positions_by_id6, action_by_pos, attempts_by_pos


def _parse_outcome_stem(
    stem: str,
    payload: Mapping[str, Any],
    positions_by_id6: Mapping[str, list[int]],
) -> tuple[int, int | None, str]:
    """Parse ``(item_position, explicit_attempt_no, outcome_role)`` from an outcome stem."""
    m = _OUTCOME_STEM_RE.match(stem)
    if m:
        pos = int(m.group("pos"))
        att_s = m.group("att")
        att = int(att_s) if att_s is not None else None
        role = "verify" if m.group("ver") else "execute"
        return pos, att, role

    role = "verify" if stem.endswith("-verification") else "execute"
    m_att = _OUTCOME_ATTEMPT_RE.search(stem)
    att = int(m_att.group("att")) if m_att else None

    resolved_pos: int | None = None
    m_pos = _LEADING_POS_RE.match(stem)
    if m_pos:
        resolved_pos = int(m_pos.group("pos"))
    if resolved_pos is None:
        raw_pos = payload.get("position")
        if raw_pos is None:
            raw_pos = payload.get("item_position")
        resolved_pos = _as_int(raw_pos)
    if resolved_pos is None:
        raw_id6 = str(payload.get("id6") or payload.get("artifact_id") or "").strip()
        if raw_id6 and len(positions_by_id6.get(raw_id6, [])) == 1:
            resolved_pos = positions_by_id6[raw_id6][0]
    if resolved_pos is None:
        raise RunIndexIsolationError(
            f"outcome file stem {stem!r} cannot be mapped to a queue item position"
        )
    return resolved_pos, att, role


def _build_outcome_row(
    run_id: str,
    item_position: int,
    attempt_no: int,
    outcome_role: str,
    payload: Mapping[str, Any],
    ctx: PrivacyContext,
) -> dict[str, Any]:
    raw_summary = payload.get("summary")
    if isinstance(raw_summary, str) and raw_summary:
        summary_digest: str | None = hashlib.sha256(
            raw_summary.encode("utf-8")
        ).hexdigest()
    else:
        summary_digest = None

    raw_files_changed = payload.get("files_changed")
    if raw_files_changed is None:
        files_changed_json: str | None = None
    elif isinstance(raw_files_changed, Sequence) and not isinstance(
        raw_files_changed, (str, bytes)
    ):
        cleaned_files: list[Any] = []
        for entry in raw_files_changed:
            if isinstance(entry, str):
                rel = relativize_or_drop_path(
                    entry,
                    repo_root=ctx.repo_root,
                    runs_root=ctx.runs_root,
                    privacy_ctx=ctx,
                )
                if rel is not None:
                    cleaned_files.append(rel)
            else:
                san = _sanitize_inner(
                    entry,
                    ctx,
                    key_hint="files_changed",
                    extra_forbidden_keys=_OUTCOME_FORBIDDEN_KEYS,
                )
                if san is not _DROP:
                    cleaned_files.append(san)
        files_changed_json = _canonical_json(cleaned_files)
    else:
        files_changed_json = _as_sanitized_json(
            raw_files_changed, ctx, key_hint="files_changed"
        )

    raw_pushed = payload.get("pushed")
    pushed_bool = _as_bool_int(raw_pushed)
    if pushed_bool is not None:
        pushed_val = pushed_bool
    else:
        pushed_val = 1 if bool(raw_pushed) else 0

    extra_raw = {
        str(k): v for k, v in payload.items() if str(k) not in _OUTCOME_NAMED_KEYS
    }
    extra_sanitized = sanitize_structured_value(
        extra_raw,
        repo_root=ctx.repo_root,
        runs_root=ctx.runs_root,
        privacy_ctx=ctx,
        extra_forbidden_keys=_OUTCOME_FORBIDDEN_KEYS,
    )
    extra_json = _canonical_json(
        extra_sanitized if isinstance(extra_sanitized, dict) else {}
    )

    return {
        "run_id": run_id,
        "item_position": item_position,
        "attempt_no": attempt_no,
        "outcome_role": outcome_role,
        "disposition": _as_sanitized_text(payload.get("disposition"), ctx),
        "summary_digest": summary_digest,
        "files_changed_json": files_changed_json,
        "tests_json": _as_sanitized_json(payload.get("tests"), ctx, key_hint="tests"),
        "commits_json": _as_sanitized_json(
            payload.get("commits"), ctx, key_hint="commits"
        ),
        "starting_head": _as_sanitized_text(payload.get("starting_head"), ctx),
        "ending_head": _as_sanitized_text(payload.get("ending_head"), ctx),
        "pushed": pushed_val,
        "verdict": _as_sanitized_text(payload.get("verdict"), ctx),
        "corrections_made": _as_count(payload.get("corrections_made")),
        "extra_json": extra_json,
    }


def _extract_run_outcomes(
    run_dir: Path,
    run_id: str,
    state: Mapping[str, Any],
    repo_root: Path,
    runs_root: Path,
    *,
    privacy_ctx: PrivacyContext | None = None,
) -> list[dict[str, Any]]:
    """Extract ``run_outcomes`` rows from ``outcomes/*.json`` and attempt submission paths."""
    ctx = (
        privacy_ctx
        if privacy_ctx is not None
        else build_privacy_context(repo_root, runs_root)
    )

    outcomes_dir = run_dir / "outcomes"
    try:
        st = outcomes_dir.stat()
    except (FileNotFoundError, NotADirectoryError):
        st = None
    except OSError as exc:
        raise RunIndexIsolationError(
            f"outcomes directory unreadable: {exc.strerror or exc}"
        ) from exc

    if st is not None and stat.S_ISDIR(st.st_mode):
        try:
            list(outcomes_dir.iterdir())
        except OSError as exc:
            raise RunIndexIsolationError(
                f"outcomes directory unreadable: {exc.strerror or exc}"
            ) from exc

    outcomes_by_stem, warnings = run_analytics_sources.read_outcomes(run_dir)
    if warnings:
        raise RunIndexIsolationError(
            f"outcomes unreadable or malformed: {', '.join(warnings)}"
        )

    last_attempt_by_pos, positions_by_id6, _action_by_pos, attempts_by_pos = (
        _queue_attempt_metadata(state)
    )

    rows_by_key: dict[tuple[int, int, str], dict[str, Any]] = {}
    flat_candidates: list[tuple[int, int, str, Mapping[str, Any]]] = []

    # 1. Process outcomes/*.json: attempt-scoped files immediately, flat files deferred.
    for stem in sorted(outcomes_by_stem.keys()):
        payload = outcomes_by_stem[stem]
        pos, explicit_att, role = _parse_outcome_stem(stem, payload, positions_by_id6)
        if explicit_att is not None:
            if explicit_att < 1:
                raise RunIndexIsolationError(
                    f"outcome file {stem!r} has invalid attempt number {explicit_att}"
                )
            rows_by_key[(pos, explicit_att, role)] = _build_outcome_row(
                run_id, pos, explicit_att, role, payload, ctx
            )
        else:
            fallback_att = last_attempt_by_pos.get(pos, 1)
            flat_candidates.append((pos, fallback_att, role, payload))

    # 2. Process explicit attempt-scoped submission outcome paths recorded on attempts.
    for pos, att_entries in sorted(attempts_by_pos.items()):
        for att_no, att in att_entries:
            for key_name, role in (
                ("outcome_path", "execute"),
                ("verify_outcome_path", "verify"),
                ("verification_outcome_path", "verify"),
            ):
                raw_path = att.get(key_name)
                if not isinstance(raw_path, str) or not raw_path.strip():
                    continue
                cand = Path(raw_path.strip())
                if not cand.is_absolute():
                    in_run = run_dir / cand
                    try:
                        in_run_st = in_run.stat()
                        resolved = (
                            in_run
                            if stat.S_ISREG(in_run_st.st_mode)
                            else (repo_root / cand)
                        )
                    except FileNotFoundError:
                        resolved = repo_root / cand
                    except OSError as exc:
                        raise RunIndexIsolationError(
                            f"attempt outcome unreadable: {exc.strerror or exc}"
                        ) from exc
                else:
                    resolved = cand

                try:
                    file_st = resolved.stat()
                except (FileNotFoundError, NotADirectoryError):
                    continue
                except OSError as exc:
                    raise RunIndexIsolationError(
                        f"attempt outcome unreadable: {exc.strerror or exc}"
                    ) from exc

                if not stat.S_ISREG(file_st.st_mode):
                    continue

                try:
                    loaded = json.loads(resolved.read_text(encoding="utf-8"))
                except (OSError, ValueError) as exc:
                    raise RunIndexIsolationError(
                        f"attempt outcome malformed: {exc}"
                    ) from exc
                if not isinstance(loaded, Mapping):
                    raise RunIndexIsolationError("attempt outcome is not a JSON object")

                key = (pos, att_no, role)
                if key not in rows_by_key:
                    rows_by_key[key] = _build_outcome_row(
                        run_id, pos, att_no, role, loaded, ctx
                    )

    # 3. Process flat legacy outcomes only when no attempt-scoped row already owns the key.
    for pos, fallback_att, role, payload in flat_candidates:
        key = (pos, fallback_att, role)
        if key not in rows_by_key:
            rows_by_key[key] = _build_outcome_row(
                run_id, pos, fallback_att, role, payload, ctx
            )

    return [rows_by_key[k] for k in sorted(rows_by_key.keys())]


def _validate_json_dict_dir(subdir: Path, label: str) -> list[str]:
    """Verify every non-hidden ``*.json`` file in *subdir* parses as a JSON dict.

    Returns the sorted list of file stems matching the iteration order of
    ``question_inbox.read_questions`` / ``read_answers``. Raises
    :class:`RunIndexIsolationError` if the directory or any JSON file is unreadable
    or malformed.
    """
    try:
        st = subdir.stat()
    except (FileNotFoundError, NotADirectoryError):
        return []
    except OSError as exc:
        raise RunIndexIsolationError(
            f"{label} directory unreadable: {exc.strerror or exc}"
        ) from exc

    if not stat.S_ISDIR(st.st_mode):
        return []

    try:
        paths = sorted(subdir.glob("*.json"))
    except OSError as exc:
        raise RunIndexIsolationError(
            f"{label} directory unreadable: {exc.strerror or exc}"
        ) from exc

    stems: list[str] = []
    for path in paths:
        if path.name.startswith("."):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RunIndexIsolationError(
                f"{label}/{path.name} unreadable or malformed JSON: {exc}"
            ) from exc
        if not isinstance(data, dict):
            raise RunIndexIsolationError(f"{label}/{path.name} is not a JSON object")
        stems.append(path.stem)
    return stems


def _extract_run_questions(
    run_dir: Path,
    run_id: str,
    repo_root: Path,
    runs_root: Path,
    *,
    privacy_ctx: PrivacyContext | None = None,
) -> list[dict[str, Any]]:
    """Extract ``run_questions`` rows for both ``aw.question/v1`` and ``aw.question/v2``."""
    ctx = (
        privacy_ctx
        if privacy_ctx is not None
        else build_privacy_context(repo_root, runs_root)
    )

    q_stems = _validate_json_dict_dir(run_dir / "questions", "questions")
    a_stems = _validate_json_dict_dir(run_dir / "answers", "answers")

    questions = question_inbox.read_questions(run_dir)
    answers = question_inbox.read_answers(run_dir)

    answers_by_qid: dict[str, dict[str, Any]] = {}
    for idx, ans in enumerate(answers):
        fallback_stem = a_stems[idx] if idx < len(a_stems) else ""
        aqid = str(ans.get("question_id") or ans.get("qid") or fallback_stem).strip()
        if aqid:
            answers_by_qid[aqid] = ans

    rows: list[dict[str, Any]] = []
    seen_qids: set[str] = set()
    for idx, q in enumerate(questions):
        fallback_stem = q_stems[idx] if idx < len(q_stems) else ""
        qid = str(q.get("question_id") or q.get("qid") or fallback_stem).strip()
        if not qid:
            raise RunIndexIsolationError("question record missing question_id")
        if qid in seen_qids:
            raise RunIndexIsolationError(f"duplicate question_id {qid!r}")
        seen_qids.add(qid)

        item_position: int | None = None
        if "position" in q and q.get("position") is not None:
            item_position = _as_int(q.get("position"))
        elif "item_position" in q and q.get("item_position") is not None:
            item_position = _as_int(q.get("item_position"))
        if item_position is None:
            m_pos = _LEADING_POS_RE.match(qid)
            if m_pos:
                item_position = int(m_pos.group("pos"))

        raw_id6 = (
            q.get("artifact_id6")
            if "artifact_id6" in q and q.get("artifact_id6") is not None
            else (
                q.get("artifact_id")
                if "artifact_id" in q and q.get("artifact_id") is not None
                else q.get("id6")
            )
        )
        id6 = _as_artifact_id(raw_id6, ctx)
        oq_id = _as_sanitized_text(q.get("oq_id"), ctx)
        action = _as_sanitized_text(q.get("action"), ctx)
        created_at = _as_sanitized_text(q.get("created_at"), ctx)

        ans = answers_by_qid.get(qid)
        raw_status = q.get("status")
        if raw_status is not None and str(raw_status).strip() != "":
            status_str = str(raw_status).strip()
            if status_str not in question_inbox.VALID_QUESTION_STATUSES:
                raise RunIndexIsolationError(
                    f"question {qid!r} has invalid status {status_str!r}"
                )
            if status_str == question_inbox.QUESTION_STATUS_OPEN and ans is not None:
                status = question_inbox.QUESTION_STATUS_ANSWERED
            else:
                status = status_str
        else:
            status = (
                question_inbox.QUESTION_STATUS_ANSWERED
                if ans is not None
                else question_inbox.QUESTION_STATUS_OPEN
            )

        if ans is not None:
            answered_at = _as_sanitized_text(ans.get("answered_at"), ctx)
        elif status == question_inbox.QUESTION_STATUS_ANSWERED:
            answered_at = _as_sanitized_text(q.get("answered_at"), ctx)
        else:
            answered_at = None

        if "blocking" in q and q["blocking"] is not None:
            raw_gates = q["blocking"]
        elif "gates_verdict" in q and q["gates_verdict"] is not None:
            raw_gates = q["gates_verdict"]
        else:
            raw_gates = True
        gates_verdict = 1 if bool(raw_gates) else 0

        fingerprint = _as_sanitized_text(q.get("fingerprint"), ctx)
        artifact_hash = _as_sanitized_text(
            q.get("artifact_hash") or (ans.get("artifact_hash") if ans else None),
            ctx,
        )

        extra_raw: dict[str, Any] = {
            str(k): v for k, v in q.items() if str(k) not in _QUESTION_NAMED_KEYS
        }
        if ans is not None:
            ans_extra = {
                str(k): v
                for k, v in ans.items()
                if str(k) not in {"question_id", "qid", "answered_at", "artifact_hash"}
            }
            if ans_extra:
                extra_raw["answer_meta"] = ans_extra

        extra_sanitized = sanitize_structured_value(
            extra_raw,
            repo_root=ctx.repo_root,
            runs_root=ctx.runs_root,
            privacy_ctx=ctx,
            extra_forbidden_keys=_QUESTION_FORBIDDEN_KEYS,
        )
        if (
            isinstance(extra_sanitized, dict)
            and extra_sanitized.get("answer_meta") == {}
        ):
            extra_sanitized.pop("answer_meta", None)
        extra_json = _canonical_json(
            extra_sanitized if isinstance(extra_sanitized, dict) else {}
        )

        rows.append(
            {
                "run_id": run_id,
                "question_id": qid,
                "item_position": item_position,
                "id6": id6,
                "oq_id": oq_id,
                "action": action,
                "created_at": created_at,
                "answered_at": answered_at,
                "status": status,
                "gates_verdict": gates_verdict,
                "fingerprint": fingerprint,
                "artifact_hash": artifact_hash,
                "extra_json": extra_json,
            }
        )

    return rows


def _verify_telemetry_readable(run_dir: Path) -> None:
    """Raise :class:`RunIndexIsolationError` if any telemetry dir or file is unreadable."""
    t_dir = run_dir / run_analytics_sources.ARTIFACT_NAMES["telemetry"]
    try:
        st = t_dir.stat()
    except (FileNotFoundError, NotADirectoryError):
        st = None
    except OSError as exc:
        raise RunIndexIsolationError(
            f"telemetry directory unreadable: {exc.strerror or exc}"
        ) from exc

    if st is not None and stat.S_ISDIR(st.st_mode):

        def _onerror(exc: OSError) -> None:
            raise exc

        try:
            for dirpath, _dirnames, filenames in os.walk(
                t_dir, topdown=True, onerror=_onerror, followlinks=False
            ):
                cur = Path(dirpath)
                for fname in sorted(filenames):
                    if not fname.endswith(".jsonl"):
                        continue
                    with (cur / fname).open("r", encoding="utf-8"):
                        pass
        except OSError as exc:
            raise RunIndexIsolationError(
                f"telemetry file unreadable: {exc.strerror or exc}"
            ) from exc

    single = run_dir / "telemetry.jsonl"
    try:
        single_st = single.stat()
    except (FileNotFoundError, NotADirectoryError):
        single_st = None
    except OSError as exc:
        raise RunIndexIsolationError(
            f"telemetry.jsonl unreadable: {exc.strerror or exc}"
        ) from exc

    if single_st is not None and stat.S_ISREG(single_st.st_mode):
        try:
            with single.open("r", encoding="utf-8"):
                pass
        except OSError as exc:
            raise RunIndexIsolationError(
                f"telemetry.jsonl unreadable: {exc.strerror or exc}"
            ) from exc


def _extract_run_telemetry(
    run_dir: Path,
    run_id: str,
    repo_root: Path,
    runs_root: Path,
    *,
    privacy_ctx: PrivacyContext | None = None,
) -> list[dict[str, Any]]:
    """Extract allowlisted ``start``/``end`` telemetry records into ``run_telemetry``."""
    ctx = (
        privacy_ctx
        if privacy_ctx is not None
        else build_privacy_context(repo_root, runs_root)
    )

    _verify_telemetry_readable(run_dir)
    events, warnings = run_analytics_sources.read_telemetry_events(run_dir)
    if warnings:
        raise RunIndexIsolationError(
            f"telemetry unreadable or malformed: {', '.join(warnings)}"
        )

    rows: list[dict[str, Any]] = []
    for ev in events:
        if not isinstance(ev, Mapping):
            raise RunIndexIsolationError("telemetry entry is not a JSON object")

        raw_kind = ev.get("event_kind")
        if raw_kind == "sample":
            continue
        if raw_kind not in ("start", "end"):
            if raw_kind not in run_analytics_telemetry.EVENT_KINDS:
                raise RunIndexIsolationError(
                    f"telemetry event has unsupported event_kind {raw_kind!r}"
                )
            continue

        # Restrict strictly to the three run_analytics_telemetry allowlists.
        allowed_ev: dict[str, Any] = {
            str(k): v
            for k, v in ev.items()
            if str(k) in run_analytics_telemetry.ALLOWED_FIELDS
        }

        res_allowed: dict[str, Any] = {}
        raw_res = allowed_ev.get("resources")
        if isinstance(raw_res, Mapping):
            res_allowed = {
                str(k): v
                for k, v in raw_res.items()
                if str(k) in run_analytics_telemetry.ALLOWED_RESOURCE_FIELDS
            }

        acc_allowed: list[dict[str, Any]] | None = None
        raw_acc = allowed_ev.get("accelerators")
        if isinstance(raw_acc, Sequence) and not isinstance(raw_acc, (str, bytes)):
            acc_allowed = []
            for entry in raw_acc:
                if isinstance(entry, Mapping):
                    acc_allowed.append(
                        {
                            str(k): v
                            for k, v in entry.items()
                            if str(k)
                            in run_analytics_telemetry.ALLOWED_ACCELERATOR_FIELDS
                        }
                    )

        execution_id = _as_sanitized_text(allowed_ev.get("execution_id"), ctx)
        if not execution_id:
            raise RunIndexIsolationError("telemetry event missing execution_id")

        extra_raw: dict[str, Any] = {}
        for k, v in allowed_ev.items():
            if k in _TELEMETRY_NAMED_KEYS or k in ("resources", "accelerators"):
                continue
            extra_raw[k] = v

        res_extra = {
            k: v
            for k, v in res_allowed.items()
            if k not in _TELEMETRY_NAMED_RESOURCE_KEYS
        }
        if res_extra:
            extra_raw["resources"] = res_extra
        if acc_allowed is not None:
            extra_raw["accelerators"] = acc_allowed

        extra_sanitized = sanitize_structured_value(
            extra_raw,
            repo_root=ctx.repo_root,
            runs_root=ctx.runs_root,
            privacy_ctx=ctx,
        )
        extra_json = _canonical_json(
            extra_sanitized if isinstance(extra_sanitized, dict) else {}
        )

        rows.append(
            {
                "run_id": run_id,
                "execution_id": execution_id,
                "event_kind": str(raw_kind),
                "phase": _as_sanitized_text(allowed_ev.get("phase"), ctx),
                "item_position": _as_int(allowed_ev.get("position")),
                "attempt_no": _as_int(allowed_ev.get("attempt")),
                "at": _as_sanitized_text(allowed_ev.get("wall_timestamp"), ctx),
                "duration_seconds": _as_float(allowed_ev.get("duration_seconds")),
                "cpu_seconds": _as_float(res_allowed.get("process_cpu_seconds")),
                "rss_bytes": _as_int(res_allowed.get("process_rss_bytes")),
                "load_1m": _as_float(res_allowed.get("load_average_1m")),
                "memory_available_bytes": _as_int(
                    res_allowed.get("memory_available_bytes")
                ),
                "probe_error_count": _as_int(allowed_ev.get("probe_error_count")),
                "extra_json": extra_json,
            }
        )

    return rows


def _parse_timestamp_epoch(raw: Any) -> float | None:
    """Parse an ISO-8601 string or numeric epoch (seconds or milliseconds) to UTC epoch seconds."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        if math.isnan(val) or math.isinf(val) or val < 0:
            return None
        return val / 1000.0 if val >= 1e12 else val
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        try:
            num = float(text)
            if not (math.isnan(num) or math.isinf(num)) and num >= 0:
                return num / 1000.0 if num >= 1e12 else num
        except ValueError:
            pass
        iso = f"{text[:-1]}+00:00" if text.endswith(("Z", "z")) else text
        try:
            dt = datetime.fromisoformat(iso)
        except ValueError:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    return None


def _parse_timestamp_iso(raw: Any, ctx: PrivacyContext) -> str | None:
    """Normalize a step timestamp to a sanitized UTC ISO-8601 string."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        # Keep existing ISO string if valid, else convert numeric strings.
        iso_check = f"{text[:-1]}+00:00" if text.endswith(("Z", "z")) else text
        try:
            datetime.fromisoformat(iso_check)
            return _as_sanitized_text(text, ctx)
        except ValueError:
            epoch = _parse_timestamp_epoch(text)
            if epoch is None:
                return None
            dt = datetime.fromtimestamp(epoch, tz=timezone.utc)
            return dt.isoformat().replace("+00:00", "Z")
    epoch = _parse_timestamp_epoch(raw)
    if epoch is None:
        return None
    dt = datetime.fromtimestamp(epoch, tz=timezone.utc)
    return dt.isoformat().replace("+00:00", "Z")


def _extract_cost_and_currency(
    raw_cost: Any,
    *containers: Mapping[str, Any],
) -> tuple[str | None, str | None]:
    """Extract canonical decimal ``(cost_amount, cost_currency)`` or ``(None, None)``."""
    if raw_cost is None or isinstance(raw_cost, bool):
        return None, None

    currency_cand: Any = None
    amount_raw: Any = raw_cost
    if isinstance(raw_cost, Mapping):
        amount_raw = raw_cost.get("amount")
        currency_cand = raw_cost.get("currency")
    if amount_raw is None or isinstance(amount_raw, bool):
        return None, None

    try:
        amount_str = format_canonical_decimal(amount_raw)
    except ValueError:
        return None, None
    if amount_str is None:
        return None, None

    if currency_cand is None:
        for container in containers:
            if not isinstance(container, Mapping):
                continue
            for key in ("cost_currency", "currency"):
                val = container.get(key)
                if isinstance(val, str) and val.strip():
                    currency_cand = val.strip()
                    break
            if currency_cand is not None:
                break

    if isinstance(currency_cand, str):
        cur_up = currency_cand.strip().upper()
        if _ISO_CURRENCY_RE.match(cur_up):
            return amount_str, cur_up
    return amount_str, "USD"


def _map_turn_role(
    vpre: str | None,
    role_suffix: str | None,
    item_action: str | None,
) -> str:
    """Deterministically map session filename groups and item action to ``TURN_ROLES``."""
    if vpre == "verify" or role_suffix == "verify":
        return "verify"

    if not role_suffix:
        act = (item_action or "").strip().lower()
        if act in ("execute", "review", "produce", "audit", "verify", "correction"):
            return act
        if act in ("plan", "graduate"):
            return "produce"
        return "execute"

    low = role_suffix.strip().lower()
    if low in _TURN_ROLES_SET:
        return low
    if low.startswith("review-step-"):
        return "review-step"
    if (
        low.startswith(
            (
                "review-orchestrator-correction-",
                "set-correction-",
                "conformance-correction-",
                "correction-",
            )
        )
        or low.endswith("-correction")
        or "correction" in low
    ):
        return "correction"
    if low.startswith("questions-reask"):
        return "questions-reask"
    if low.startswith("defect-reask"):
        return "defect-reask"
    if low.startswith("gate-answer"):
        return "gate-answer"
    if low.startswith(
        "merge-conflict"
    ):  # aw: dead-status-token-exempt 34mub-ses61 Turn role prefix 'merge-conflict' is a turn_steps role, not a terminal status token.
        return "merge-conflict"
    if low.startswith("combined-red"):
        return "combined-red"
    if low.startswith("carrier-verification"):
        return "carrier-verification"
    if low.startswith("spec-anchor"):
        return "spec-anchor"
    if low.startswith("hook-refusal"):
        return "hook-refusal"
    if low.startswith("verify"):
        return "verify"
    if low.startswith("audit"):
        return "audit"
    if low.startswith("review"):
        return "review"
    if low.startswith("produce"):
        return "produce"
    return _map_turn_role(None, None, item_action)


def _natural_sort_key(text: str) -> tuple[tuple[int, int | str], ...]:
    parts: list[tuple[int, int | str]] = []
    for chunk in _NATURAL_NUM_SPLIT_RE.split(text):
        if not chunk:
            continue
        if chunk.isdigit():
            parts.append((0, int(chunk)))
        else:
            parts.append((1, chunk))
    return tuple(parts)


class _AwItemTracker:
    """Track active ``AW-ITEM: <E-nn|V-nn>`` outside fenced code blocks for one turn."""

    def __init__(self) -> None:
        self.active_item_id: str = "unattributed"
        self._in_fence: bool = False
        self._fence_char: str = ""
        self._fence_len: int = 0

    def reset_fence(self) -> None:
        self._in_fence = False
        self._fence_char = ""
        self._fence_len = 0

    def feed_text(self, text: Any, *, keep_fence: bool = False) -> None:
        if not isinstance(text, str) or not text:
            return
        for line in text.splitlines():
            m_fence = _FENCE_LINE_RE.match(line)
            if m_fence:
                marker = m_fence.group(1)
                rest = m_fence.group(2)
                if not self._in_fence:
                    self._in_fence = True
                    self._fence_char = marker[0]
                    self._fence_len = len(marker)
                    continue
                if (
                    marker[0] == self._fence_char
                    and len(marker) >= self._fence_len
                    and not rest.strip()
                ):
                    self._in_fence = False
                    self._fence_char = ""
                    self._fence_len = 0
                    continue
            if self._in_fence:
                continue
            m_item = _AW_ITEM_LINE_RE.match(line)
            if m_item:
                token = m_item.group(1).strip()
                if _VALID_AW_ITEM_ID_RE.match(token):
                    self.active_item_id = token
                else:
                    self.active_item_id = "unattributed"
        if not keep_fence:
            self.reset_fence()


def _parse_session_steps(
    session_path: Path,
    ctx: PrivacyContext,
) -> tuple[float | None, list[dict[str, Any]]]:
    """Parse one host session JSONL file into normalized per-step dicts.

    Returns ``(first_event_epoch, steps)``. Never copies assistant text or tool I/O.
    """
    try:
        raw_text = session_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise RunIndexIsolationError(
            f"session log unreadable ({session_path.name}): {exc.strerror or exc}"
        ) from exc

    tracker = _AwItemTracker()
    steps: list[dict[str, Any]] = []
    first_epoch: float | None = None
    last_oc_step_start: float | None = None

    def _note_epoch(ts_raw: Any) -> float | None:
        nonlocal first_epoch
        ep = _parse_timestamp_epoch(ts_raw)
        if ep is not None and first_epoch is None:
            first_epoch = ep
        return ep

    def _make_step(
        *,
        at: str | None,
        step_type: str | None,
        tool_name: str | None,
        duration_seconds: float | None,
        tokens_input: int | None = None,
        tokens_output: int | None = None,
        tokens_cache_read: int | None = None,
        tokens_cache_write: int | None = None,
        tokens_reasoning: int | None = None,
        tokens_total: int | None = None,
        cost_amount: str | None = None,
        cost_currency: str | None = None,
        item_id: str,
        extra: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        extra_sanitized = sanitize_structured_value(
            dict(extra) if extra else {},
            repo_root=ctx.repo_root,
            runs_root=ctx.runs_root,
            privacy_ctx=ctx,
            extra_forbidden_keys=_STEP_FORBIDDEN_KEYS,
        )
        extra_json = _canonical_json(
            extra_sanitized if isinstance(extra_sanitized, dict) else {}
        )
        return {
            "at": at,
            "step_type": _as_sanitized_text(step_type, ctx),
            "tool_name": _as_sanitized_text(tool_name, ctx),
            "duration_seconds": duration_seconds,
            "tokens_input": tokens_input,
            "tokens_output": tokens_output,
            "tokens_cache_read": tokens_cache_read,
            "tokens_cache_write": tokens_cache_write,
            "tokens_reasoning": tokens_reasoning,
            "tokens_total": tokens_total,
            "cost_amount": cost_amount,
            "cost_currency": cost_currency if cost_amount is not None else None,
            "item_id": item_id,
            "extra_json": extra_json,
        }

    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped[0] != "{":
            continue
        try:
            obj = json.loads(stripped)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue

        host_fmt = run_dashboard.session_event_host(obj)

        if host_fmt == "oc":
            kind = obj.get("type")
            part: Mapping[str, Any] = (
                obj["part"] if isinstance(obj.get("part"), Mapping) else {}
            )
            ts_raw = obj.get("timestamp")
            ep = _note_epoch(ts_raw)
            if kind == "step_start":
                last_oc_step_start = ep
                continue
            if kind == "text":
                tracker.feed_text(part.get("text"))
                continue
            if kind == "tool_use":
                tracker.reset_fence()
                tc = run_dashboard.tool_call_from_event(obj)
                if tc is not None:
                    st_obj = (
                        part.get("state")
                        if isinstance(part.get("state"), Mapping)
                        else {}
                    )
                    time_obj = (
                        st_obj.get("time")
                        if isinstance(st_obj.get("time"), Mapping)
                        else None
                    )
                    dur = _as_float(part.get("duration_seconds"))
                    if (
                        dur is None
                        and time_obj is not None
                        and time_obj.get("start") is not None
                        and time_obj.get("end") is not None
                    ):
                        dur = tc.seconds
                    extra_meta: dict[str, Any] = {"host_format": "oc"}
                    if tc.error:
                        extra_meta["is_error"] = True
                    if tc.delegation:
                        extra_meta["delegation"] = True
                    steps.append(
                        _make_step(
                            at=_parse_timestamp_iso(ts_raw, ctx),
                            step_type="tool",
                            tool_name=tc.tool,
                            duration_seconds=dur,
                            item_id=tracker.active_item_id,
                            extra=extra_meta,
                        )
                    )
                continue
            if kind == "step_finish":
                tracker.reset_fence()
                dur = _as_float(part.get("duration_seconds"))
                if (
                    dur is None
                    and last_oc_step_start is not None
                    and ep is not None
                    and ep >= last_oc_step_start
                ):
                    dur = ep - last_oc_step_start
                last_oc_step_start = None

                toks = (
                    part.get("tokens")
                    if isinstance(part.get("tokens"), Mapping)
                    else None
                )
                t_in = t_out = t_cr = t_cw = t_reas = t_tot = None
                if toks is not None:
                    t_in = _as_nonneg_int(toks.get("input"))
                    t_out = _as_nonneg_int(toks.get("output"))
                    t_reas = _as_nonneg_int(toks.get("reasoning"))
                    if t_reas is None:
                        t_reas = _as_nonneg_int(toks.get("reasoning_tokens"))
                    cache = toks.get("cache")
                    if isinstance(cache, Mapping):
                        t_cr = _as_nonneg_int(cache.get("read"))
                        t_cw = _as_nonneg_int(cache.get("write"))
                    elif cache is not None:
                        t_cr = _as_nonneg_int(cache)
                    else:
                        t_cr = _as_nonneg_int(toks.get("cache_read"))
                        t_cw = _as_nonneg_int(toks.get("cache_write"))
                    t_tot = _as_nonneg_int(toks.get("total"))
                    if t_tot is None:
                        reported = [
                            v
                            for v in (t_in, t_out, t_cr, t_cw, t_reas)
                            if v is not None
                        ]
                        if reported:
                            t_tot = sum(reported)

                raw_cost = part.get("cost") if "cost" in part else obj.get("cost")
                cost_amt, cost_cur = _extract_cost_and_currency(raw_cost, part, obj)
                extra_meta = {"host_format": "oc"}
                if isinstance(part.get("reason"), str) and part["reason"].strip():
                    extra_meta["finish_reason"] = part["reason"].strip()
                steps.append(
                    _make_step(
                        at=_parse_timestamp_iso(ts_raw, ctx),
                        step_type="step_finish",
                        tool_name=None,
                        duration_seconds=dur,
                        tokens_input=t_in,
                        tokens_output=t_out,
                        tokens_cache_read=t_cr,
                        tokens_cache_write=t_cw,
                        tokens_reasoning=t_reas,
                        tokens_total=t_tot,
                        cost_amount=cost_amt,
                        cost_currency=cost_cur,
                        item_id=tracker.active_item_id,
                        extra=extra_meta,
                    )
                )
            continue

        if host_fmt == "agy":
            ev_name = obj.get("event")
            if ev_name == "result":
                res = obj.get("result")
                if isinstance(res, Mapping):
                    for key in ("text", "response", "message", "output"):
                        tracker.feed_text(res.get(key))
                continue
            su = obj.get("step_update")
            if not isinstance(su, Mapping):
                continue
            ts_raw = (
                su.get("timestamp")
                or obj.get("timestamp")
                or su.get("at")
                or obj.get("at")
            )
            _note_epoch(ts_raw)
            state_val = su.get("state")
            if state_val not in run_dashboard.AGY_TERMINAL_STATES:
                continue
            stype = su.get("step_type")
            if stype == "agent_response":
                for key in ("text", "response", "message", "content"):
                    tracker.feed_text(su.get(key))
                usage = (
                    su.get("usage") if isinstance(su.get("usage"), Mapping) else None
                )
                t_in = t_out = t_cr = t_cw = t_reas = t_tot = None
                if usage is not None:
                    t_in = _as_nonneg_int(usage.get("input_tokens"))
                    # Per 34yef-mak44 R-03: record Antigravity output_tokens unchanged,
                    # and derive fallback tokens_total as input_tokens + output_tokens
                    # without adding thinking_tokens twice.
                    t_out = _as_nonneg_int(usage.get("output_tokens"))
                    t_cr = _as_nonneg_int(usage.get("cache_read_tokens"))
                    t_cw = _as_nonneg_int(usage.get("cache_write_tokens"))
                    t_reas = _as_nonneg_int(usage.get("thinking_tokens"))
                    if t_reas is None:
                        t_reas = _as_nonneg_int(usage.get("reasoning_tokens"))
                    t_tot = _as_nonneg_int(usage.get("total_tokens"))
                    if t_tot is None and (t_in is not None or t_out is not None):
                        t_tot = (t_in or 0) + (t_out or 0)

                raw_cost = (
                    su.get("cost")
                    if "cost" in su
                    else (
                        usage.get("cost")
                        if usage is not None and "cost" in usage
                        else obj.get("cost")
                    )
                )
                cost_amt, cost_cur = _extract_cost_and_currency(
                    raw_cost, su, usage or {}, obj
                )
                steps.append(
                    _make_step(
                        at=_parse_timestamp_iso(ts_raw, ctx),
                        step_type="agent_response",
                        tool_name=None,
                        duration_seconds=_as_float(su.get("duration_seconds")),
                        tokens_input=t_in,
                        tokens_output=t_out,
                        tokens_cache_read=t_cr,
                        tokens_cache_write=t_cw,
                        tokens_reasoning=t_reas,
                        tokens_total=t_tot,
                        cost_amount=cost_amt,
                        cost_currency=cost_cur,
                        item_id=tracker.active_item_id,
                        extra={"host_format": "agy", "state": str(state_val)},
                    )
                )
                continue
            if stype in ("tool", "subagent"):
                tracker.reset_fence()
                tc = run_dashboard.tool_call_from_event(obj)
                if tc is not None:
                    extra_meta = {"host_format": "agy", "state": str(state_val)}
                    if tc.error:
                        extra_meta["is_error"] = True
                    if tc.delegation:
                        extra_meta["delegation"] = True
                    steps.append(
                        _make_step(
                            at=_parse_timestamp_iso(ts_raw, ctx),
                            step_type=str(stype),
                            tool_name=tc.tool,
                            duration_seconds=_as_float(su.get("duration_seconds")),
                            item_id=tracker.active_item_id,
                            extra=extra_meta,
                        )
                    )
            continue

        if host_fmt == "codex":
            kind = obj.get("type")
            ts_raw = obj.get("timestamp") or obj.get("at")
            _note_epoch(ts_raw)
            if kind == "item.completed":
                item = obj.get("item") if isinstance(obj.get("item"), Mapping) else {}
                if item.get("type") == "agent_message":
                    tracker.feed_text(item.get("text"))
                    continue
                tc = run_dashboard.tool_call_from_event(obj)
                if tc is not None:
                    tracker.reset_fence()
                    dur = _as_float(item.get("duration_seconds"))
                    if dur is None and tc.seconds > 0:
                        dur = tc.seconds
                    extra_meta = {"host_format": "codex"}
                    if tc.error:
                        extra_meta["is_error"] = True
                    if tc.delegation:
                        extra_meta["delegation"] = True
                    steps.append(
                        _make_step(
                            at=_parse_timestamp_iso(ts_raw, ctx),
                            step_type="tool",
                            tool_name=tc.tool,
                            duration_seconds=dur,
                            item_id=tracker.active_item_id,
                            extra=extra_meta,
                        )
                    )
                continue
            if kind == "turn.completed":
                tracker.reset_fence()
                usage = (
                    obj.get("usage") if isinstance(obj.get("usage"), Mapping) else None
                )
                t_in = t_out = t_cr = t_cw = t_reas = t_tot = None
                if usage is not None:
                    raw_in = _as_nonneg_int(usage.get("input_tokens"))
                    t_cr = _as_nonneg_int(usage.get("cached_input_tokens"))
                    if t_cr is None:
                        t_cr = _as_nonneg_int(usage.get("cache_read_tokens"))
                    if raw_in is not None:
                        t_in = max(0, raw_in - t_cr) if t_cr is not None else raw_in
                    t_cw = _as_nonneg_int(usage.get("cache_write_tokens"))
                    t_out = _as_nonneg_int(usage.get("output_tokens"))
                    t_reas = _as_nonneg_int(usage.get("reasoning_tokens"))
                    t_tot = _as_nonneg_int(usage.get("total_tokens"))
                    if t_tot is None:
                        reported = [
                            v
                            for v in (t_in, t_out, t_cr, t_cw, t_reas)
                            if v is not None
                        ]
                        if reported:
                            t_tot = sum(reported)
                raw_cost = (
                    obj.get("cost")
                    if "cost" in obj
                    else (
                        usage.get("cost")
                        if usage is not None and "cost" in usage
                        else None
                    )
                )
                cost_amt, cost_cur = _extract_cost_and_currency(
                    raw_cost, obj, usage or {}
                )
                steps.append(
                    _make_step(
                        at=_parse_timestamp_iso(ts_raw, ctx),
                        step_type="turn.completed",
                        tool_name=None,
                        duration_seconds=_as_float(obj.get("duration_seconds")),
                        tokens_input=t_in,
                        tokens_output=t_out,
                        tokens_cache_read=t_cr,
                        tokens_cache_write=t_cw,
                        tokens_reasoning=t_reas,
                        tokens_total=t_tot,
                        cost_amount=cost_amt,
                        cost_currency=cost_cur,
                        item_id=tracker.active_item_id,
                        extra={"host_format": "codex"},
                    )
                )
            continue

        # Generic structured-event fallback (Kiro and future registered hosts).
        ts_raw = obj.get("at") or obj.get("timestamp") or obj.get("ts")
        _note_epoch(ts_raw)

        # Scan assistant text (top-level or ACP sessionUpdate chunk) for AW-ITEM.
        is_text_chunk = False
        acp_params = (
            obj.get("params") if isinstance(obj.get("params"), Mapping) else None
        )
        acp_update = (
            acp_params.get("update")
            if acp_params is not None and isinstance(acp_params.get("update"), Mapping)
            else None
        )
        if (
            acp_update is not None
            and acp_update.get("sessionUpdate") == "agent_message_chunk"
        ):
            is_text_chunk = True
            acp_content = acp_update.get("content")
            if isinstance(acp_content, Mapping):
                tracker.feed_text(acp_content.get("text"), keep_fence=True)
            elif isinstance(acp_content, str):
                tracker.feed_text(acp_content, keep_fence=True)
        for text_key in ("text", "message", "content", "response"):
            raw_t = obj.get(text_key)
            if isinstance(raw_t, str):
                tracker.feed_text(raw_t, keep_fence=is_text_chunk)

        raw_tool_name: str | None = None
        if acp_update is not None and acp_update.get("sessionUpdate") in (
            "tool_call",
            "tool_call_update",
        ):
            for k in ("toolName", "tool", "name", "title"):
                v = acp_update.get(k)
                if isinstance(v, str) and v.strip():
                    raw_tool_name = v.strip()
                    break
        if raw_tool_name is None:
            for k in ("tool_name", "toolName", "tool"):
                v = obj.get(k)
                if isinstance(v, str) and v.strip():
                    raw_tool_name = v.strip()
                    break

        usage_obj: Mapping[str, Any] | None = None
        if isinstance(obj.get("usage"), Mapping):
            usage_obj = obj["usage"]
        elif isinstance(obj.get("tokens"), Mapping):
            usage_obj = obj["tokens"]
        elif isinstance(obj.get("data"), Mapping) and isinstance(
            obj["data"].get("usage"), Mapping
        ):
            usage_obj = obj["data"]["usage"]

        raw_cost = None
        if "cost" in obj and obj.get("cost") is not None:
            raw_cost = obj.get("cost")
        elif "cost_amount" in obj and obj.get("cost_amount") is not None:
            raw_cost = obj.get("cost_amount")
        elif (
            usage_obj is not None
            and "cost" in usage_obj
            and usage_obj.get("cost") is not None
        ):
            raw_cost = usage_obj.get("cost")

        raw_step_type = obj.get("step_type") or obj.get("type") or obj.get("kind")
        step_type_str = (
            str(raw_step_type).strip()
            if isinstance(raw_step_type, str) and raw_step_type.strip()
            else None
        )

        is_step = bool(
            raw_tool_name is not None
            or usage_obj is not None
            or raw_cost is not None
            or (
                step_type_str is not None
                and step_type_str.lower()
                in {
                    "agent_response",
                    "step",
                    "step_finish",
                    "turn_complete",
                    "complete",
                    "completed",
                    "tool",
                    "tool_use",
                    "tool_call",
                    "model_step",
                }
            )
        )
        if not is_step:
            continue

        tracker.reset_fence()
        t_in = t_out = t_cr = t_cw = t_reas = t_tot = None
        if usage_obj is not None:
            for k in ("input_tokens", "inputTokens", "prompt_tokens", "input"):
                t_in = _as_nonneg_int(usage_obj.get(k))
                if t_in is not None:
                    break
            for k in ("output_tokens", "outputTokens", "completion_tokens", "output"):
                t_out = _as_nonneg_int(usage_obj.get(k))
                if t_out is not None:
                    break
            for k in (
                "cache_read_tokens",
                "cacheReadTokens",
                "cached_input_tokens",
                "cache_tokens",
                "cacheTokens",
                "cache_read",
            ):
                t_cr = _as_nonneg_int(usage_obj.get(k))
                if t_cr is not None:
                    break
            for k in ("cache_write_tokens", "cacheWriteTokens", "cache_write"):
                t_cw = _as_nonneg_int(usage_obj.get(k))
                if t_cw is not None:
                    break
            cache_val = usage_obj.get("cache")
            if isinstance(cache_val, Mapping):
                if t_cr is None:
                    t_cr = _as_nonneg_int(cache_val.get("read"))
                if t_cw is None:
                    t_cw = _as_nonneg_int(cache_val.get("write"))
            elif cache_val is not None and t_cr is None:
                t_cr = _as_nonneg_int(cache_val)
            for k in (
                "reasoning_tokens",
                "reasoningTokens",
                "thinking_tokens",
                "thinkingTokens",
                "reasoning",
            ):
                t_reas = _as_nonneg_int(usage_obj.get(k))
                if t_reas is not None:
                    break
            for k in ("total_tokens", "totalTokens", "total"):
                t_tot = _as_nonneg_int(usage_obj.get(k))
                if t_tot is not None:
                    break
            if t_tot is None:
                reported = [
                    v for v in (t_in, t_out, t_cr, t_cw, t_reas) if v is not None
                ]
                if reported:
                    t_tot = sum(reported)

        cost_amt, cost_cur = _extract_cost_and_currency(raw_cost, obj, usage_obj or {})
        dur = _as_float(obj.get("duration_seconds"))
        if dur is None and obj.get("duration_ms") is not None:
            ms_val = _as_float(obj.get("duration_ms"))
            if ms_val is not None:
                dur = ms_val / 1000.0

        generic_extra = {
            str(k): v
            for k, v in obj.items()
            if str(k).lower()
            not in (
                _STEP_FORBIDDEN_KEYS
                | {
                    "at",
                    "timestamp",
                    "ts",
                    "step_type",
                    "type",
                    "kind",
                    "tool_name",
                    "toolname",
                    "tool",
                    "duration_seconds",
                    "duration_ms",
                    "data",
                }
            )
        }
        generic_extra["host_format"] = "generic"

        steps.append(
            _make_step(
                at=_parse_timestamp_iso(ts_raw, ctx),
                step_type=step_type_str
                or ("tool" if raw_tool_name else "agent_response"),
                tool_name=raw_tool_name,
                duration_seconds=dur,
                tokens_input=t_in,
                tokens_output=t_out,
                tokens_cache_read=t_cr,
                tokens_cache_write=t_cw,
                tokens_reasoning=t_reas,
                tokens_total=t_tot,
                cost_amount=cost_amt,
                cost_currency=cost_cur,
                item_id=tracker.active_item_id,
                extra=generic_extra,
            )
        )

    return first_epoch, steps


def _extract_turn_steps(
    run_dir: Path,
    run_id: str,
    state: Mapping[str, Any],
    repo_root: Path,
    runs_root: Path,
    *,
    privacy_ctx: PrivacyContext | None = None,
) -> list[dict[str, Any]]:
    """Extract ``turn_steps`` rows with ``34yef-mak44`` parity from ``sessions/*.jsonl``."""
    ctx = (
        privacy_ctx
        if privacy_ctx is not None
        else build_privacy_context(repo_root, runs_root)
    )

    sessions_dir = run_dir / "sessions"
    try:
        st = sessions_dir.stat()
    except (FileNotFoundError, NotADirectoryError):
        return []
    except OSError as exc:
        raise RunIndexIsolationError(
            f"sessions directory unreadable: {exc.strerror or exc}"
        ) from exc

    if not stat.S_ISDIR(st.st_mode):
        return []

    try:
        session_files = sorted(sessions_dir.glob("*.jsonl"), key=lambda p: p.name)
    except OSError as exc:
        raise RunIndexIsolationError(
            f"sessions directory unreadable: {exc.strerror or exc}"
        ) from exc

    _last_att, _pos_by_id6, action_by_pos, _attempts_by_pos = _queue_attempt_metadata(
        state
    )

    # Match filenames via run_dashboard._SESSION_NAME_RE.
    parsed_sessions: list[tuple[Path, int, int, str | None, str | None]] = []
    prompt1_step_pairs: set[tuple[int, int]] = set()
    for path in session_files:
        m = run_dashboard._SESSION_NAME_RE.match(path.name)
        if not m:
            continue
        pos = int(m.group("pos"))
        att = int(m.group("att"))
        vpre = m.group("vpre")
        role_suffix = m.group("role")
        if (
            vpre is None
            and role_suffix is not None
            and _PROMPT1_REVIEW_STEP_RE.match(role_suffix)
            and not role_suffix.endswith("-reask")
        ):
            prompt1_step_pairs.add((pos, att))
        parsed_sessions.append((path, pos, att, vpre, role_suffix))

    # Apply 34var-nim29 Prompt 1 deduplication: when both attempt-N.jsonl and
    # attempt-N-review-step-01-<label>.jsonl exist for (pos, att), prefer review-step-01.
    grouped_turns: dict[
        tuple[int, int, str],
        list[
            tuple[
                float | None,
                tuple[
                    tuple[tuple[int, int | str], ...], tuple[tuple[int, int | str], ...]
                ],
                list[dict[str, Any]],
            ]
        ],
    ] = {}
    for path, pos, att, vpre, role_suffix in parsed_sessions:
        if vpre is None and role_suffix is None and (pos, att) in prompt1_step_pairs:
            continue
        turn_role = _map_turn_role(vpre, role_suffix, action_by_pos.get(pos))
        first_epoch, steps = _parse_session_steps(path, ctx)
        if not steps:
            continue
        sort_label = role_suffix or (vpre or "")
        grouped_turns.setdefault((pos, att, turn_role), []).append(
            (
                first_epoch,
                (_natural_sort_key(sort_label), _natural_sort_key(path.name)),
                steps,
            )
        )

    rows: list[dict[str, Any]] = []
    for pos, att, turn_role in sorted(grouped_turns.keys()):
        turns = grouped_turns[(pos, att, turn_role)]
        turns.sort(
            key=lambda entry: (
                0 if entry[0] is not None else 1,
                entry[0] if entry[0] is not None else 0.0,
                entry[1],
            )
        )
        for turn_index, (_first_ep, _name_key, steps) in enumerate(turns, start=1):
            for step_index, step in enumerate(steps, start=1):
                rows.append(
                    {
                        "run_id": run_id,
                        "item_position": pos,
                        "attempt_no": att,
                        "turn_role": turn_role,
                        "turn_index": turn_index,
                        "step_index": step_index,
                        **step,
                    }
                )

    return rows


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
    if runs_root is None:
        analytics_roots = runner_shared.resolve_analytics_roots(
            repo_p, resolved_state_root=resolved_runs_root
        )
    else:
        base_roots = runner_shared.resolve_analytics_roots(repo_p)
        custom_analytics = (
            resolved_runs_root / runner_shared.ANALYTICS_DIRNAME
        ).resolve()
        analytics_roots = (
            base_roots
            if custom_analytics in base_roots
            else (*base_roots, custom_analytics)
        )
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
        discovered_dirs = discover_run_dirs(
            resolved_runs_root, repo_root=repo_p, analytics_roots=analytics_roots
        )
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
                analytics_roots=analytics_roots,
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
            file_rows = _extract_run_file_rows(
                run_dir, run_id, ctx=privacy_ctx, analytics_roots=analytics_roots
            )
            outcome_rows = _extract_run_outcomes(
                run_dir,
                run_id,
                state,
                repo_p,
                resolved_runs_root,
                privacy_ctx=privacy_ctx,
            )
            question_rows = _extract_run_questions(
                run_dir,
                run_id,
                repo_p,
                resolved_runs_root,
                privacy_ctx=privacy_ctx,
            )
            telemetry_rows = _extract_run_telemetry(
                run_dir,
                run_id,
                repo_p,
                resolved_runs_root,
                privacy_ctx=privacy_ctx,
            )
            step_rows = _extract_turn_steps(
                run_dir,
                run_id,
                state,
                repo_p,
                resolved_runs_root,
                privacy_ctx=privacy_ctx,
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
    id6: str | None = None,
    runs_root: Path | str | None = None,
    incomplete_runs: Sequence[IncompleteRun | Mapping[str, Any]] = (),
) -> AttemptJoinResult:
    """Join an event's ``(run_id, attempt)`` to ``attempts``, surfacing ambiguity explicitly."""
    runs_indexed = int(conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0])
    resolved_runs_root = (
        str(runs_root) if runs_root is not None else _read_meta_value(conn, "runs_root")
    )
    inc_tuple = _coerce_incomplete_runs(incomplete_runs)
    if runs_indexed == 0:
        coverage_status = "unknown"
    elif inc_tuple:
        coverage_status = "incomplete"
    else:
        coverage_status = "complete"

    cols_sql = ", ".join(_ATTEMPT_COLUMNS)
    where_parts = ["run_id = ?", "attempt_no = ?"]
    params: list[Any] = [run_id, int(attempt)]
    if item_position is not None:
        where_parts.append("item_position = ?")
        params.append(int(item_position))
    if id6 is not None:
        where_parts.append("id6 = ?")
        params.append(_normalize_query_id6(id6))

    raw_rows = conn.execute(
        f"SELECT {cols_sql} FROM attempts "
        f"WHERE {' AND '.join(where_parts)} "
        "ORDER BY item_position",
        tuple(params),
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
        incomplete_runs=inc_tuple,
    )


# Allowlisted sibling spec 34yef-mak44 tracked execution tables (static SQL only; never interpolate).
_TRACKED_EXECUTION_QUERIES: tuple[tuple[str, str], ...] = (
    ("turns", "SELECT * FROM turns WHERE id6 = ?"),
    ("turn_items", "SELECT * FROM turn_items WHERE id6 = ?"),
    ("changed_paths", "SELECT * FROM changed_paths WHERE id6 = ?"),
    ("plan_items", "SELECT * FROM plan_items WHERE id6 = ?"),
)


def _decode_json_col(raw: Any) -> Any:
    if raw is None or not isinstance(raw, str):
        return raw
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def _coerce_incomplete_runs(
    incomplete_runs: Sequence[IncompleteRun | Mapping[str, Any]],
) -> tuple[IncompleteRun, ...]:
    out: list[IncompleteRun] = []
    for entry in incomplete_runs:
        if isinstance(entry, IncompleteRun):
            out.append(entry)
        elif isinstance(entry, Mapping):
            out.append(
                IncompleteRun(
                    run_id=str(entry.get("run_id") or ""),
                    reason=str(entry.get("reason") or ""),
                )
            )
    return tuple(out)


def read_run_coverage(
    conn: sqlite3.Connection,
    repo_root: Path | str,
    *,
    runs_root: Path | str | None = None,
    incomplete_runs: Sequence[IncompleteRun | Mapping[str, Any]] = (),
) -> RunCoverage:
    """Read local run-index coverage metadata from SQLite (0 indexed runs is always ``unknown``)."""
    repo_p = Path(repo_root).expanduser().resolve()
    runs_indexed = int(conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0])

    if runs_root is not None:
        resolved_root = resolve_runs_root(repo_p, runs_root=runs_root)
        runs_root_str = format_runs_root(resolved_root, repo_p)
    else:
        stored_root = _read_meta_value(conn, "runs_root").strip()
        if stored_root:
            if (
                _looks_like_absolute_path(stored_root)
                or Path(stored_root).is_absolute()
            ):
                runs_root_str = format_runs_root(
                    Path(stored_root).expanduser().resolve(), repo_p
                )
            else:
                runs_root_str = PurePosixPath(stored_root.replace("\\", "/")).as_posix()
        else:
            resolved_root = resolve_runs_root(repo_p)
            runs_root_str = format_runs_root(resolved_root, repo_p)

    inc_tuple = _coerce_incomplete_runs(incomplete_runs)
    if runs_indexed == 0:
        coverage_status = "unknown"
    elif inc_tuple:
        coverage_status = "incomplete"
    else:
        coverage_status = "complete"

    return RunCoverage(
        runs_indexed=runs_indexed,
        runs_root=runs_root_str,
        coverage_status=coverage_status,
        incomplete_runs=inc_tuple,
    )


def _normalize_query_id6(id6: str) -> str:
    norm = artifact_core.normalize_artifact_id_lookup(id6)
    return norm if norm is not None else str(id6).strip()


def _existing_tables(
    conn: sqlite3.Connection, names: tuple[str, ...]
) -> frozenset[str]:
    placeholders = ", ".join("?" for _ in names)
    rows = conn.execute(
        f"SELECT name FROM sqlite_master WHERE type = 'table' AND name IN ({placeholders})",
        names,
    ).fetchall()
    return frozenset(str(r[0]) for r in rows)


def query_artifact_runs(
    conn: sqlite3.Connection,
    id6: str,
    repo_root: Path | str,
    *,
    runs_root: Path | str | None = None,
    refresh: bool = True,
    include_tracked: bool = True,
    incomplete_runs: Sequence[IncompleteRun | Mapping[str, Any]] = (),
) -> ArtifactRunsResult:
    """Query local run-index rows, ambiguous event joins, and optional tracked rows for *id6*."""
    target_id6 = _normalize_query_id6(id6)

    if refresh:
        refresh_res = refresh_run_index(conn, repo_root, runs_root=runs_root)
        coverage = read_run_coverage(
            conn,
            repo_root,
            runs_root=runs_root,
            incomplete_runs=refresh_res.incomplete_runs,
        )
    else:
        coverage = read_run_coverage(
            conn,
            repo_root,
            runs_root=runs_root,
            incomplete_runs=incomplete_runs,
        )

    # 1. Load run_items joined with runs metadata for target_id6.
    item_rows = conn.execute(
        """
        SELECT
            ri.run_id, ri.position, ri.id6, ri.artifact_type, ri.action,
            ri.initial_status, ri.item_status, ri.plan_role, ri.set_id,
            ri.order_nn, ri.from_backlog, ri.needs_input, ri.run_state_status,
            ri.dependencies_json, ri.extra_json,
            r.host, r.driver, r.created_at, r.updated_at, r.terminal
        FROM run_items ri
        LEFT JOIN runs r ON r.run_id = ri.run_id
        WHERE ri.id6 = ?
        ORDER BY COALESCE(r.created_at, ''), ri.run_id, ri.position
        """,
        (target_id6,),
    ).fetchall()

    # 2. Load attempts for target_id6.
    att_cols_sql = ", ".join(_ATTEMPT_COLUMNS)
    attempt_raw_rows = conn.execute(
        f"SELECT {att_cols_sql} FROM attempts "
        "WHERE id6 = ? ORDER BY run_id, item_position, attempt_no",
        (target_id6,),
    ).fetchall()

    # 3. Load run_outcomes for any (run_id, item_position) belonging to target_id6.
    outcome_raw_rows = conn.execute(
        """
        SELECT
            ro.run_id, ro.item_position, ro.attempt_no, ro.outcome_role,
            ro.disposition, ro.summary_digest, ro.files_changed_json,
            ro.tests_json, ro.commits_json, ro.starting_head, ro.ending_head,
            ro.pushed, ro.verdict, ro.corrections_made, ro.extra_json
        FROM run_outcomes ro
        WHERE EXISTS (
            SELECT 1 FROM run_items ri
            WHERE ri.run_id = ro.run_id
              AND ri.position = ro.item_position
              AND ri.id6 = ?
        ) OR EXISTS (
            SELECT 1 FROM attempts a
            WHERE a.run_id = ro.run_id
              AND a.item_position = ro.item_position
              AND a.id6 = ?
        )
        ORDER BY ro.run_id, ro.item_position, ro.attempt_no, ro.outcome_role
        """,
        (target_id6, target_id6),
    ).fetchall()

    # 4. Load run_questions for target_id6.
    question_raw_rows = conn.execute(
        """
        SELECT
            run_id, question_id, item_position, id6, oq_id, action,
            created_at, answered_at, status, gates_verdict,
            fingerprint, artifact_hash, extra_json
        FROM run_questions
        WHERE id6 = ?
        ORDER BY run_id, COALESCE(item_position, -1), question_id
        """,
        (target_id6,),
    ).fetchall()

    # 5. Load turn_steps for any (run_id, item_position) belonging to target_id6.
    step_raw_rows = conn.execute(
        """
        SELECT
            ts.run_id, ts.item_position, ts.attempt_no, ts.turn_role,
            ts.turn_index, ts.step_index, ts.at, ts.step_type, ts.tool_name,
            ts.duration_seconds, ts.tokens_input, ts.tokens_output,
            ts.tokens_cache_read, ts.tokens_cache_write, ts.tokens_reasoning,
            ts.tokens_total, ts.cost_amount, ts.cost_currency, ts.item_id,
            ts.extra_json
        FROM turn_steps ts
        WHERE EXISTS (
            SELECT 1 FROM run_items ri
            WHERE ri.run_id = ts.run_id
              AND ri.position = ts.item_position
              AND ri.id6 = ?
        ) OR EXISTS (
            SELECT 1 FROM attempts a
            WHERE a.run_id = ts.run_id
              AND a.item_position = ts.item_position
              AND a.id6 = ?
        )
        ORDER BY ts.run_id, ts.item_position, ts.attempt_no,
                 ts.turn_role, ts.turn_index, ts.step_index
        """,
        (target_id6, target_id6),
    ).fetchall()

    outcomes_by_attempt: dict[tuple[str, int, int], list[dict[str, Any]]] = {}
    for row in outcome_raw_rows:
        run_id_v = str(row[0])
        pos_v = int(row[1])
        att_v = int(row[2])
        outcome_dict: dict[str, Any] = {
            "source": "local-run-index",
            "run_id": run_id_v,
            "item_position": pos_v,
            "attempt_no": att_v,
            "outcome_role": row[3],
            "disposition": row[4],
            "summary_digest": row[5],
            "files_changed": _decode_json_col(row[6]),
            "tests": _decode_json_col(row[7]),
            "commits": _decode_json_col(row[8]),
            "starting_head": row[9],
            "ending_head": row[10],
            "pushed": bool(row[11]) if row[11] is not None else None,
            "verdict": row[12],
            "corrections_made": row[13],
            "extra": _decode_json_col(row[14]),
        }
        outcomes_by_attempt.setdefault((run_id_v, pos_v, att_v), []).append(
            outcome_dict
        )

    steps_by_attempt: dict[tuple[str, int, int], list[dict[str, Any]]] = {}
    for row in step_raw_rows:
        run_id_v = str(row[0])
        pos_v = int(row[1])
        att_v = int(row[2])
        step_dict: dict[str, Any] = {
            "source": "local-run-index",
            "run_id": run_id_v,
            "item_position": pos_v,
            "attempt_no": att_v,
            "turn_role": row[3],
            "turn_index": row[4],
            "step_index": row[5],
            "at": row[6],
            "step_type": row[7],
            "tool_name": row[8],
            "duration_seconds": row[9],
            "tokens_input": row[10],
            "tokens_output": row[11],
            "tokens_cache_read": row[12],
            "tokens_cache_write": row[13],
            "tokens_reasoning": row[14],
            "tokens_total": row[15],
            "cost_amount": row[16],
            "cost_currency": row[17],
            "item_id": row[18],
            "extra": _decode_json_col(row[19]),
        }
        steps_by_attempt.setdefault((run_id_v, pos_v, att_v), []).append(step_dict)

    attempts_by_item: dict[tuple[str, int], list[dict[str, Any]]] = {}
    consumed_outcome_keys: set[tuple[str, int, int]] = set()
    for raw_att in attempt_raw_rows:
        att_dict = dict(zip(_ATTEMPT_COLUMNS, raw_att))
        run_id_v = str(att_dict["run_id"])
        pos_v = int(att_dict["item_position"])
        att_v = int(att_dict["attempt_no"])
        key3 = (run_id_v, pos_v, att_v)
        consumed_outcome_keys.add(key3)
        att_dict["source"] = "local-run-index"
        att_dict["tests_run"] = _decode_json_col(att_dict.pop("tests_run_json", None))
        att_dict["extra"] = _decode_json_col(att_dict.pop("extra_json", None))
        att_dict["outcomes"] = outcomes_by_attempt.get(key3, [])
        att_dict["turn_steps"] = steps_by_attempt.get(key3, [])
        attempts_by_item.setdefault((run_id_v, pos_v), []).append(att_dict)

    questions_by_item: dict[tuple[str, int | None], list[dict[str, Any]]] = {}
    for row in question_raw_rows:
        run_id_v = str(row[0])
        pos_opt = int(row[2]) if row[2] is not None else None
        q_dict: dict[str, Any] = {
            "source": "local-run-index",
            "run_id": run_id_v,
            "question_id": row[1],
            "item_position": pos_opt,
            "id6": row[3],
            "oq_id": row[4],
            "action": row[5],
            "created_at": row[6],
            "answered_at": row[7],
            "status": row[8],
            "gates_verdict": bool(row[9]) if row[9] is not None else None,
            "fingerprint": row[10],
            "artifact_hash": row[11],
            "extra": _decode_json_col(row[12]),
        }
        questions_by_item.setdefault((run_id_v, pos_opt), []).append(q_dict)

    local_runs_list: list[dict[str, Any]] = []
    seen_item_keys: set[tuple[str, int | None]] = set()
    seen_run_ids: set[str] = set()

    for row in item_rows:
        run_id_v = str(row[0])
        pos_v = int(row[1])
        seen_item_keys.add((run_id_v, pos_v))
        seen_run_ids.add(run_id_v)
        item_attempts = attempts_by_item.get((run_id_v, pos_v), [])
        item_questions = list(questions_by_item.get((run_id_v, pos_v), []))
        # Attach any run-level questions without item_position for this run once.
        if (run_id_v, None) in questions_by_item and (
            run_id_v,
            None,
        ) not in seen_item_keys:
            item_questions.extend(questions_by_item[(run_id_v, None)])
            seen_item_keys.add((run_id_v, None))
        orphan_outcomes = [
            oc
            for (o_rid, o_pos, o_att), ocs in outcomes_by_attempt.items()
            if o_rid == run_id_v
            and o_pos == pos_v
            and (o_rid, o_pos, o_att) not in consumed_outcome_keys
            for oc in ocs
        ]
        item_entry: dict[str, Any] = {
            "source": "local-run-index",
            "run_id": run_id_v,
            "host": row[15],
            "driver": row[16],
            "created_at": row[17],
            "updated_at": row[18],
            "terminal": bool(row[19]) if row[19] is not None else None,
            "item_position": pos_v,
            "id6": row[2],
            "artifact_type": row[3],
            "action": row[4],
            "initial_status": row[5],
            "item_status": row[6],
            "plan_role": row[7],
            "set_id": row[8],
            "order_nn": row[9],
            "from_backlog": row[10],
            "needs_input": bool(row[11]) if row[11] is not None else None,
            "run_state_status": row[12],
            "dependencies": _decode_json_col(row[13]),
            "extra": _decode_json_col(row[14]),
            "attempts": item_attempts,
            "questions": item_questions,
        }
        if orphan_outcomes:
            item_entry["outcomes"] = orphan_outcomes
        local_runs_list.append(item_entry)

    # Preserve any attempts or questions whose (run_id, item_position) lacked a run_items row.
    for (run_id_v, pos_v), att_list in sorted(attempts_by_item.items()):
        if (run_id_v, pos_v) in seen_item_keys:
            continue
        seen_item_keys.add((run_id_v, pos_v))
        seen_run_ids.add(run_id_v)
        r_meta = conn.execute(
            "SELECT host, driver, created_at, updated_at, terminal FROM runs WHERE run_id = ?",
            (run_id_v,),
        ).fetchone()
        local_runs_list.append(
            {
                "source": "local-run-index",
                "run_id": run_id_v,
                "host": r_meta[0] if r_meta else None,
                "driver": r_meta[1] if r_meta else None,
                "created_at": r_meta[2] if r_meta else None,
                "updated_at": r_meta[3] if r_meta else None,
                "terminal": (
                    bool(r_meta[4]) if (r_meta and r_meta[4] is not None) else None
                ),
                "item_position": pos_v,
                "id6": target_id6,
                "attempts": att_list,
                "questions": list(questions_by_item.get((run_id_v, pos_v), [])),
            }
        )

    for (run_id_v, pos_opt), q_list in sorted(
        questions_by_item.items(),
        key=lambda kv: (kv[0][0], -1 if kv[0][1] is None else kv[0][1]),
    ):
        if (run_id_v, pos_opt) in seen_item_keys:
            continue
        seen_item_keys.add((run_id_v, pos_opt))
        r_meta = conn.execute(
            "SELECT host, driver, created_at, updated_at, terminal FROM runs WHERE run_id = ?",
            (run_id_v,),
        ).fetchone()
        local_runs_list.append(
            {
                "source": "local-run-index",
                "run_id": run_id_v,
                "host": r_meta[0] if r_meta else None,
                "driver": r_meta[1] if r_meta else None,
                "created_at": r_meta[2] if r_meta else None,
                "updated_at": r_meta[3] if r_meta else None,
                "terminal": (
                    bool(r_meta[4]) if (r_meta and r_meta[4] is not None) else None
                ),
                "item_position": pos_opt,
                "id6": target_id6,
                "attempts": [],
                "questions": list(q_list),
            }
        )

    # 6. Surface ambiguous (run_id, attempt) joins from tracked events (54kat-nex28 R-06).
    ambiguous_joins: list[AttemptJoinResult] = []
    if {"events", "actors"} <= _existing_tables(conn, ("events", "actors")):
        ev_pairs = conn.execute(
            """
            SELECT DISTINCT a.run_id, a.attempt
            FROM events e
            JOIN actors a ON e.actor_id = a.actor_id
            WHERE e.id6 = ? AND a.run_id IS NOT NULL AND a.attempt IS NOT NULL
            ORDER BY a.run_id, a.attempt
            """,
            (target_id6,),
        ).fetchall()
        for ev_run_id, ev_attempt in ev_pairs:
            try:
                att_int = int(ev_attempt)
            except (TypeError, ValueError):
                continue
            join_res = join_event_attempt(
                conn,
                str(ev_run_id),
                att_int,
                id6=target_id6,
                runs_root=coverage.runs_root,
                incomplete_runs=coverage.incomplete_runs,
            )
            if join_res.ambiguous:
                ambiguous_joins.append(join_res)

    # 7. Read sibling spec 34yef-mak44 tracked execution tables when present (54kat-nex28 R-10).
    tracked_execution: dict[str, tuple[dict[str, Any], ...]] = {}
    if include_tracked:
        present_tracked = _existing_tables(
            conn, ("turns", "turn_items", "changed_paths", "plan_items")
        )
        for table_name, sql in _TRACKED_EXECUTION_QUERIES:
            if table_name not in present_tracked:
                continue
            cur = conn.execute(sql, (target_id6,))
            col_names = [desc[0] for desc in (cur.description or ())]
            tagged_rows: list[dict[str, Any]] = []
            for raw_row in cur.fetchall():
                row_dict = dict(zip(col_names, raw_row))
                if "source" in row_dict and row_dict["source"] != "tracked":
                    row_dict["record_source"] = row_dict["source"]
                row_dict["source"] = "tracked"
                tagged_rows.append(row_dict)
            if tagged_rows:
                tracked_execution[table_name] = tuple(tagged_rows)

    return ArtifactRunsResult(
        id6=target_id6,
        coverage=coverage,
        local_runs=tuple(local_runs_list),
        ambiguous_joins=tuple(ambiguous_joins),
        tracked_execution=tracked_execution,
    )


def query_artifacts_run_summary(
    conn: sqlite3.Connection,
    id6s: Sequence[str],
    repo_root: Path | str,
    *,
    runs_root: Path | str | None = None,
    refresh: bool = True,
    incomplete_runs: Sequence[IncompleteRun | Mapping[str, Any]] = (),
) -> ArtifactsRunSummary:
    """Return per-id6 local run/attempt counts plus one shared RunCoverage envelope."""
    if refresh:
        refresh_res = refresh_run_index(conn, repo_root, runs_root=runs_root)
        coverage = read_run_coverage(
            conn,
            repo_root,
            runs_root=runs_root,
            incomplete_runs=refresh_res.incomplete_runs,
        )
    else:
        coverage = read_run_coverage(
            conn,
            repo_root,
            runs_root=runs_root,
            incomplete_runs=incomplete_runs,
        )

    unique_ids: list[str] = []
    seen_ids: set[str] = set()
    for raw_id in id6s:
        norm = _normalize_query_id6(str(raw_id))
        if norm and norm not in seen_ids:
            seen_ids.add(norm)
            unique_ids.append(norm)

    if not unique_ids:
        return ArtifactsRunSummary(coverage=coverage, by_id6={})

    by_id6: dict[str, dict[str, Any]] = {
        art_id: {
            "local_run_count": 0,
            "local_attempt_count": 0,
            "source": "local-run-index",
        }
        for art_id in unique_ids
    }

    chunk_size = 400
    for idx in range(0, len(unique_ids), chunk_size):
        chunk = unique_ids[idx : idx + chunk_size]
        placeholders = ", ".join("?" for _ in chunk)
        run_counts = conn.execute(
            f"""
            SELECT id6, COUNT(DISTINCT run_id) FROM (
                SELECT id6, run_id FROM run_items WHERE id6 IN ({placeholders})
                UNION
                SELECT id6, run_id FROM attempts WHERE id6 IN ({placeholders})
            ) GROUP BY id6
            """,
            (*chunk, *chunk),
        ).fetchall()
        for art_id, cnt in run_counts:
            key = str(art_id)
            if key in by_id6:
                by_id6[key]["local_run_count"] = int(cnt or 0)

        att_counts = conn.execute(
            f"SELECT id6, COUNT(*) FROM attempts WHERE id6 IN ({placeholders}) GROUP BY id6",
            tuple(chunk),
        ).fetchall()
        for art_id, cnt in att_counts:
            key = str(art_id)
            if key in by_id6:
                by_id6[key]["local_attempt_count"] = int(cnt or 0)

    return ArtifactsRunSummary(coverage=coverage, by_id6=by_id6)


# --- Structured run-bundle readers (spec 54kat-nex28 R-02, R-10, R-11) -------------------------


def list_indexed_run_ids(conn: sqlite3.Connection) -> list[str]:
    """Return all ``run_id`` values stored in the SQLite ``runs`` table in stable order."""
    rows = conn.execute(
        "SELECT run_id FROM runs ORDER BY COALESCE(created_at, ''), run_id"
    ).fetchall()
    return [str(r[0]) for r in rows]


def load_indexed_run_bundle(
    conn: sqlite3.Connection,
    run_id: str,
) -> IndexedRunBundle | None:
    """Load one indexed run's structured rows from all nine SQLite run tables.

    Returns ``None`` when ``run_id`` is absent from ``runs``. Decodes JSON columns
    (``selectors``, ``options``, ``host_capabilities``, ``dependencies``, ``tests_run``,
    ``extra``, ``payload``, ``files_changed``, ``tests``, ``commits``) and nests
    ordered ``attempts`` inside each ordered ``run_items`` record.
    """
    raw_run = conn.execute(
        """
        SELECT
            run_id, host, driver, driver_sha256, schema_version,
            created_at, updated_at, terminal, source_fingerprint,
            selectors_json, options_json, run_order, driver_restarts,
            git_commit, aw_version, git_dirty, manifest_sha256,
            runbook_sha256, host_capabilities_json, extra_json
        FROM runs
        WHERE run_id = ?
        """,
        (run_id,),
    ).fetchone()
    if raw_run is None:
        return None

    run_extra_decoded = _decode_json_col(raw_run[19])
    run_dict: dict[str, Any] = {
        "run_id": str(raw_run[0]),
        "host": raw_run[1],
        "driver": raw_run[2],
        "driver_sha256": raw_run[3],
        "schema_version": raw_run[4],
        "created_at": raw_run[5],
        "updated_at": raw_run[6],
        "terminal": bool(raw_run[7]),
        "source_fingerprint": raw_run[8],
        "selectors": _decode_json_col(raw_run[9]),
        "options": _decode_json_col(raw_run[10]),
        "run_order": raw_run[11],
        "driver_restarts": raw_run[12],
        "git_commit": raw_run[13],
        "aw_version": raw_run[14],
        "git_dirty": bool(raw_run[15]) if raw_run[15] is not None else None,
        "manifest_sha256": raw_run[16],
        "runbook_sha256": raw_run[17],
        "host_capabilities": _decode_json_col(raw_run[18]),
        "extra": run_extra_decoded if isinstance(run_extra_decoded, dict) else {},
    }

    att_cols_sql = ", ".join(_ATTEMPT_COLUMNS)
    raw_attempts = conn.execute(
        f"SELECT {att_cols_sql} FROM attempts "
        "WHERE run_id = ? ORDER BY item_position, attempt_no",
        (run_id,),
    ).fetchall()
    attempts_by_pos: dict[int, list[dict[str, Any]]] = {}
    for raw_att in raw_attempts:
        att_dict = dict(zip(_ATTEMPT_COLUMNS, raw_att))
        pos_v = int(att_dict["item_position"])
        att_dict["tests_run"] = _decode_json_col(att_dict.pop("tests_run_json", None))
        att_extra = _decode_json_col(att_dict.pop("extra_json", None))
        att_dict["extra"] = att_extra if isinstance(att_extra, dict) else {}
        attempts_by_pos.setdefault(pos_v, []).append(att_dict)

    raw_items = conn.execute(
        """
        SELECT
            run_id, position, id6, artifact_type, action,
            initial_status, item_status, plan_role, set_id, order_nn,
            from_backlog, needs_input, run_state_status,
            dependencies_json, extra_json
        FROM run_items
        WHERE run_id = ?
        ORDER BY position
        """,
        (run_id,),
    ).fetchall()
    items_list: list[dict[str, Any]] = []
    for row in raw_items:
        pos_v = int(row[1])
        item_extra = _decode_json_col(row[14])
        items_list.append(
            {
                "run_id": str(row[0]),
                "position": pos_v,
                "id6": row[2],
                "artifact_type": row[3],
                "action": row[4],
                "initial_status": row[5],
                "item_status": row[6],
                "plan_role": row[7],
                "set_id": row[8],
                "order_nn": row[9],
                "from_backlog": row[10],
                "needs_input": bool(row[11]),
                "run_state_status": row[12],
                "dependencies": _decode_json_col(row[13]),
                "extra": item_extra if isinstance(item_extra, dict) else {},
                "attempts": attempts_by_pos.get(pos_v, []),
            }
        )

    raw_events = conn.execute(
        """
        SELECT run_id, ordinal, at, event, id6, position, payload_json
        FROM run_events
        WHERE run_id = ?
        ORDER BY ordinal
        """,
        (run_id,),
    ).fetchall()
    events_list: list[dict[str, Any]] = []
    for row in raw_events:
        ev_payload = _decode_json_col(row[6])
        events_list.append(
            {
                "run_id": str(row[0]),
                "ordinal": int(row[1]),
                "at": row[2],
                "event": row[3],
                "id6": row[4],
                "position": row[5],
                "payload": ev_payload if isinstance(ev_payload, dict) else {},
            }
        )

    raw_outcomes = conn.execute(
        """
        SELECT
            run_id, item_position, attempt_no, outcome_role, disposition,
            summary_digest, files_changed_json, tests_json, commits_json,
            starting_head, ending_head, pushed, verdict,
            corrections_made, extra_json
        FROM run_outcomes
        WHERE run_id = ?
        ORDER BY item_position, attempt_no, outcome_role
        """,
        (run_id,),
    ).fetchall()
    outcomes_list: list[dict[str, Any]] = []
    for row in raw_outcomes:
        out_extra = _decode_json_col(row[14])
        outcomes_list.append(
            {
                "run_id": str(row[0]),
                "item_position": int(row[1]),
                "attempt_no": int(row[2]),
                "outcome_role": row[3],
                "disposition": row[4],
                "summary_digest": row[5],
                "files_changed": _decode_json_col(row[6]),
                "tests": _decode_json_col(row[7]),
                "commits": _decode_json_col(row[8]),
                "starting_head": row[9],
                "ending_head": row[10],
                "pushed": bool(row[11]) if row[11] is not None else None,
                "verdict": row[12],
                "corrections_made": row[13],
                "extra": out_extra if isinstance(out_extra, dict) else {},
            }
        )

    raw_questions = conn.execute(
        """
        SELECT
            run_id, question_id, item_position, id6, oq_id, action,
            created_at, answered_at, status, gates_verdict,
            fingerprint, artifact_hash, extra_json
        FROM run_questions
        WHERE run_id = ?
        ORDER BY COALESCE(item_position, -1), question_id
        """,
        (run_id,),
    ).fetchall()
    questions_list: list[dict[str, Any]] = []
    for row in raw_questions:
        q_extra = _decode_json_col(row[12])
        questions_list.append(
            {
                "run_id": str(row[0]),
                "question_id": str(row[1]),
                "item_position": int(row[2]) if row[2] is not None else None,
                "id6": row[3],
                "oq_id": row[4],
                "action": row[5],
                "created_at": row[6],
                "answered_at": row[7],
                "status": row[8],
                "gates_verdict": bool(row[9]) if row[9] is not None else None,
                "fingerprint": row[10],
                "artifact_hash": row[11],
                "extra": q_extra if isinstance(q_extra, dict) else {},
            }
        )

    raw_telemetry = conn.execute(
        """
        SELECT
            run_id, execution_id, event_kind, phase, item_position,
            attempt_no, at, duration_seconds, cpu_seconds, rss_bytes,
            load_1m, memory_available_bytes, probe_error_count, extra_json
        FROM run_telemetry
        WHERE run_id = ?
        ORDER BY COALESCE(at, ''), execution_id, event_kind
        """,
        (run_id,),
    ).fetchall()
    telemetry_list: list[dict[str, Any]] = []
    for row in raw_telemetry:
        tel_extra = _decode_json_col(row[13])
        telemetry_list.append(
            {
                "run_id": str(row[0]),
                "execution_id": str(row[1]),
                "event_kind": row[2],
                "phase": row[3],
                "item_position": int(row[4]) if row[4] is not None else None,
                "attempt_no": int(row[5]) if row[5] is not None else None,
                "at": row[6],
                "duration_seconds": row[7],
                "cpu_seconds": row[8],
                "rss_bytes": row[9],
                "load_1m": row[10],
                "memory_available_bytes": row[11],
                "probe_error_count": row[12],
                "extra": tel_extra if isinstance(tel_extra, dict) else {},
            }
        )

    raw_steps = conn.execute(
        """
        SELECT
            run_id, item_position, attempt_no, turn_role, turn_index,
            step_index, at, step_type, tool_name, duration_seconds,
            tokens_input, tokens_output, tokens_cache_read,
            tokens_cache_write, tokens_reasoning, tokens_total,
            cost_amount, cost_currency, item_id, extra_json
        FROM turn_steps
        WHERE run_id = ?
        ORDER BY item_position, attempt_no, turn_role, turn_index, step_index
        """,
        (run_id,),
    ).fetchall()
    steps_list: list[dict[str, Any]] = []
    for row in raw_steps:
        step_extra = _decode_json_col(row[19])
        steps_list.append(
            {
                "run_id": str(row[0]),
                "item_position": int(row[1]),
                "attempt_no": int(row[2]),
                "turn_role": row[3],
                "turn_index": int(row[4]),
                "step_index": int(row[5]),
                "at": row[6],
                "step_type": row[7],
                "tool_name": row[8],
                "duration_seconds": row[9],
                "tokens_input": row[10],
                "tokens_output": row[11],
                "tokens_cache_read": row[12],
                "tokens_cache_write": row[13],
                "tokens_reasoning": row[14],
                "tokens_total": row[15],
                "cost_amount": row[16],
                "cost_currency": row[17],
                "item_id": row[18],
                "extra": step_extra if isinstance(step_extra, dict) else {},
            }
        )

    raw_files = conn.execute(
        """
        SELECT run_id, rel_path, file_role, size, content_digest
        FROM run_files
        WHERE run_id = ?
        ORDER BY rel_path
        """,
        (run_id,),
    ).fetchall()
    files_list: list[dict[str, Any]] = [
        {
            "run_id": str(row[0]),
            "rel_path": str(row[1]),
            "file_role": str(row[2]),
            "size": int(row[3]),
            "content_digest": str(row[4]),
        }
        for row in raw_files
    ]
    file_roles: dict[str, bool] = {
        "prompts": any(f["file_role"] == "prompt" for f in files_list),
        "sessions": any(f["file_role"] == "session" for f in files_list),
        "report": any(f["rel_path"] == "execution-report.md" for f in files_list),
        "decisions": any(
            f["rel_path"] == "decisions-and-questions.md" for f in files_list
        ),
        "ledger": any(f["rel_path"] == "ledger.jsonl" for f in files_list),
        "lane-report": any(f["file_role"] == "lane-report" for f in files_list),
        "other": any(f["file_role"] == "other" for f in files_list),
    }

    return IndexedRunBundle(
        run_id=str(raw_run[0]),
        run=run_dict,
        items=tuple(items_list),
        events=tuple(events_list),
        outcomes=tuple(outcomes_list),
        questions=tuple(questions_list),
        telemetry=tuple(telemetry_list),
        turn_steps=tuple(steps_list),
        files=tuple(files_list),
        file_roles=file_roles,
    )


def load_indexed_runs(
    conn: sqlite3.Connection,
    run_ids: Sequence[str] | None = None,
) -> list[IndexedRunBundle]:
    """Load structured :class:`IndexedRunBundle` objects for selected runs or all indexed runs."""
    target_ids = list_indexed_run_ids(conn) if run_ids is None else list(run_ids)
    bundles: list[IndexedRunBundle] = []
    for rid in target_ids:
        bundle = load_indexed_run_bundle(conn, str(rid))
        if bundle is not None:
            bundles.append(bundle)
    return bundles
