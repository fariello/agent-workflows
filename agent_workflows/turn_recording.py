#!/usr/bin/env python3
"""Shared turn-recording extraction, single-copy routing, and idempotent crash importer.

Implements specification ``11dih-koc76`` (goals G1 and G2; requirements R-01, R-02, R-03,
and R-04):

- :func:`build_turn_event`: extracts a validated ``op: turn`` payload and
  ``actor = {"tool": driver_tool}`` (with ``actor.model`` strictly absent) from host session
  logs across OpenCode (``oc``), Antigravity (``agy``), Codex (``codex``), and Kiro
  (``kiro``), reusing :func:`agent_workflows.run_index._parse_session_steps_with_attribution`
  and :mod:`agent_workflows.turn_telemetry` for ``AW-ITEM`` per-item splits, canonical decimal
  money formatting, optional :mod:`agent_workflows.run_analytics_pricing` pricing, cut-off
  ``interrupted`` timestamp derivation, Prompt 1 deduplication, ``R-08`` privacy hygiene, and
  ``adhoc-prompt`` skipping.
- Single-copy turn routing: :func:`turn_identity_key`, :func:`log_has_turn_identity`,
  :func:`record_turn_on_lane`, :func:`record_turn_on_main` (acquiring
  :func:`agent_workflows.runner_shared.integration_lock` and committing path-scoped
  in-process via :func:`agent_workflows.git_commit_helper.offer_commit`), and
  :func:`flush_unmerged_lane_turns_to_main`. Never opens ``.aw/records/meta/<id>.jsonl``
  directly outside :mod:`agent_workflows.artifact_meta` (spec ``45xew-rij49`` 4.3).
- :func:`import_turns_for_run`: fail-closed idempotent crash importer refusing live or
  unprobeable ``driver.lock`` runs (:class:`LiveRunImportRefusedError`), deduplicating across
  active lane worktrees, parked review-sweep branches (``aw/parked/<run_id>/<id6>``), and
  ``main``, writing missing turns onto parked branches via isolated temporary worktrees
  cleaned up in ``finally:``, and supporting zero-write ``dry_run=True`` previews.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
import datetime as dt
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any

from agent_workflows import (
    artifact_core,
    artifact_meta,
    git_commit_helper,
    platform_lock,
    turn_telemetry,
)

__all__ = [
    "LiveRunImportRefusedError",
    "IntegrationLockUnavailableError",
    "TurnRecordOutcome",
    "TurnImportReport",
    "is_adhoc_prompt_item",
    "is_adhoc_prompt_run",
    "is_duplicate_prompt1_session",
    "deduplicate_prompt1_sessions",
    "normalize_host_tokens",
    "is_lane_adoptable",
    "turn_identity_key",
    "log_has_turn_identity",
    "build_turn_event",
    "record_turn_on_lane",
    "record_turn_on_main",
    "flush_unmerged_lane_turns_to_main",
    "import_turns_for_run",
]

TurnIdentity = tuple[str, int, int, str, int]

_PROMPT1_REVIEW_STEP_RE = re.compile(r"\Areview-step-0?1-[a-z0-9-]+\Z", re.ASCII)

_LAUNCH_ONLY_EVENT_KINDS: frozenset[str] = frozenset(
    {
        "turn-dispatched",
        "turn-started",
        "attempt-started",
        "item-started",
        "run-started",
    }
)

_ENVELOPE_KEYS: frozenset[str] = frozenset({"v", "seq", "append", "at", "actor"})

_NON_ADOPTABLE_WORKTREE_DISPOSITIONS: frozenset[str] = frozenset(
    {"removed", "discarded", "abandoned", "pruned", "integrated", "merged"}
)

_TERMINAL_INTEGRATED_ITEM_STATUSES: frozenset[str] = frozenset(
    {"executed", "reviewed", "approved", "already-landed", "retired"}
)

_HOST_DRIVER_TOOL_DEFAULTS: dict[str, str] = {
    "oc": "oc_runipd",
    "agy": "agy_runipd",
    "kiro": "kiro_runipd",
    "codex": "codex_runipd",
}

_ARTIFACT_TYPE_ALIASES: dict[str, str] = {
    "plan": "ipd",
    "ipd": "ipd",
    "spec": "spec",
    "backlog": "backlog",
    "prompt": "prompt",
    "research": "research",
}


class LiveRunImportRefusedError(RuntimeError):
    """Raised when ``import_turns_for_run`` refuses a live or unprobeable ``driver.lock``."""

    def __init__(
        self,
        message: str,
        *,
        run_id: str = "",
        lock_path: Path | None = None,
        probe_result: bool | None = None,
    ) -> None:
        super().__init__(message)
        self.run_id = run_id
        self.lock_path = lock_path
        self.probe_result = probe_result


class IntegrationLockUnavailableError(RuntimeError):
    """Raised when ``record_turn_on_main`` cannot acquire ``runner_shared.integration_lock``."""


@dataclass(frozen=True)
class TurnRecordOutcome:
    """Structured result of recording one ``op: turn`` event."""

    recorded: bool
    skipped_reason: str | None = None
    target: str | None = None
    id6: str | None = None
    identity: TurnIdentity | None = None
    commit: str | None = None
    log_path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "recorded": self.recorded,
            "skipped_reason": self.skipped_reason,
            "target": self.target,
            "id6": self.id6,
            "identity": list(self.identity) if self.identity is not None else None,
            "commit": self.commit,
            "log_path": self.log_path,
        }


@dataclass(frozen=True)
class TurnImportReport:
    """Structured summary returned by :func:`import_turns_for_run`."""

    run_id: str
    imported: int
    skipped_existing: int
    skipped_adhoc: int
    targets: list[dict[str, Any]] = field(default_factory=list)
    dry_run: bool = False
    skipped_reason: str | None = None
    skipped_missing_log: int = 0

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "run_id": self.run_id,
            "imported": self.imported,
            "skipped_existing": self.skipped_existing,
            "skipped_adhoc": self.skipped_adhoc,
            "targets": [dict(t) for t in self.targets],
            "dry_run": self.dry_run,
        }
        if self.skipped_reason is not None:
            out["skipped_reason"] = self.skipped_reason
        if self.skipped_missing_log:
            out["skipped_missing_log"] = self.skipped_missing_log
        return out


# --- Small pure helpers ------------------------------------------------------------------------


def _as_int_or_none(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return int(value)
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _as_nonneg_int(value: Any) -> int | None:
    parsed = _as_int_or_none(value)
    if parsed is None or parsed < 0:
        return None
    return parsed


def _clean_opt_str(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _parse_utc_timestamp(raw: Any) -> tuple[str, float] | None:
    """Parse an ISO-8601 string or numeric epoch into ``(utc_iso_z, epoch_seconds)``."""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, dt.datetime):
        aware = raw if raw.tzinfo is not None else raw.replace(tzinfo=dt.timezone.utc)
        utc_dt = aware.astimezone(dt.timezone.utc)
        return utc_dt.isoformat().replace("+00:00", "Z"), utc_dt.timestamp()
    if isinstance(raw, (int, float)):
        val = float(raw)
        if math.isnan(val) or math.isinf(val) or val < 0:
            return None
        epoch = val / 1000.0 if val >= 1e12 else val
        try:
            utc_dt = dt.datetime.fromtimestamp(epoch, tz=dt.timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
        return utc_dt.isoformat().replace("+00:00", "Z"), utc_dt.timestamp()
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        try:
            num = float(text)
            if not (math.isnan(num) or math.isinf(num)) and num >= 0:
                epoch = num / 1000.0 if num >= 1e12 else num
                utc_dt = dt.datetime.fromtimestamp(epoch, tz=dt.timezone.utc)
                return utc_dt.isoformat().replace("+00:00", "Z"), utc_dt.timestamp()
        except (ValueError, OverflowError, OSError):
            pass
        iso = f"{text[:-1]}+00:00" if text.endswith(("Z", "z")) else text
        try:
            parsed = dt.datetime.fromisoformat(iso)
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        utc_dt = parsed.astimezone(dt.timezone.utc)
        return utc_dt.isoformat().replace("+00:00", "Z"), utc_dt.timestamp()
    return None


def _utc_now_iso() -> str:
    return (
        dt.datetime.now(dt.timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _git(repo_or_wt: Path, args: Sequence[str]) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_or_wt),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _resolve_main_ref(repo_or_wt: Path) -> str | None:
    for cand in ("main", "master"):
        rc, _out, _err = _git(
            repo_or_wt, ["rev-parse", "--verify", f"refs/heads/{cand}"]
        )
        if rc == 0:
            return cand
    rc, out, _err = _git(
        repo_or_wt, ["symbolic-ref", "--short", "refs/remotes/origin/HEAD"]
    )
    if rc == 0 and out.strip():
        short = out.strip()
        if short.startswith("origin/"):
            short = short[len("origin/") :]
        rc2, _o2, _e2 = _git(
            repo_or_wt, ["rev-parse", "--verify", f"refs/heads/{short}"]
        )
        if rc2 == 0:
            return short
    return None


def _current_branch(repo_or_wt: Path) -> str | None:
    rc, out, _err = _git(repo_or_wt, ["symbolic-ref", "--short", "HEAD"])
    if rc == 0 and out.strip():
        return out.strip()
    return None


def _git_ref_exists(repo_or_wt: Path, ref: str) -> bool:
    if not ref:
        return False
    rc, _out, _err = _git(repo_or_wt, ["rev-parse", "--verify", f"{ref}^{{commit}}"])
    return rc == 0


def _git_branch_exists(repo_or_wt: Path, branch: str) -> bool:
    if not branch:
        return False
    clean = branch.removeprefix("refs/heads/")
    rc, _out, _err = _git(repo_or_wt, ["rev-parse", "--verify", f"refs/heads/{clean}"])
    return rc == 0


# --- Ad-hoc prompt and Prompt 1 deduplication --------------------------------------------------


def is_adhoc_prompt_item(
    item: Mapping[str, Any] | None,
    state: Mapping[str, Any] | None = None,
) -> bool:
    """Return True iff *item* / *state* represents an untracked ``adhoc-prompt`` run."""
    if isinstance(state, Mapping):
        if str(state.get("run_kind") or "").strip().lower() == "adhoc-prompt":
            return True
        if str(state.get("artifact_type") or "").strip().lower() == "adhoc-prompt":
            return True
    if isinstance(item, Mapping):
        for key in ("artifact_type", "type", "run_kind"):
            if str(item.get(key) or "").strip().lower() == "adhoc-prompt":
                return True
        if str(item.get("id6") or "").strip().lower() == "adhoc0":
            return True
    return False


def is_adhoc_prompt_run(state: Mapping[str, Any] | None) -> bool:
    """Return True iff *state* represents an untracked ``adhoc-prompt`` run."""
    if not isinstance(state, Mapping):
        return False
    if is_adhoc_prompt_item(None, state):
        return True
    queue = state.get("queue")
    if isinstance(queue, Sequence) and not isinstance(queue, (str, bytes)) and queue:
        dict_items = [it for it in queue if isinstance(it, Mapping)]
        if dict_items and all(is_adhoc_prompt_item(it, state) for it in dict_items):
            return True
    return False


def deduplicate_prompt1_sessions(session_files: Sequence[Path]) -> list[Path]:
    """Deduplicate ``34var-nim29`` Prompt 1 pairs (``attempt-N.jsonl`` + ``review-step-01-*``)."""
    from agent_workflows import run_dashboard

    parsed: list[tuple[Path, int | None, int | None, str | None, str | None]] = []
    prompt1_pairs: set[tuple[int, int]] = set()
    for path in session_files:
        m = run_dashboard._SESSION_NAME_RE.match(path.name)
        if not m:
            parsed.append((path, None, None, None, None))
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
            prompt1_pairs.add((pos, att))
        parsed.append((path, pos, att, vpre, role_suffix))

    out: list[Path] = []
    for path, pos, att, vpre, role_suffix in parsed:
        if (
            pos is not None
            and att is not None
            and vpre is None
            and role_suffix is None
            and (pos, att) in prompt1_pairs
        ):
            continue
        out.append(path)
    return out


def is_duplicate_prompt1_session(session_path: Path | str | None) -> bool:
    """Return True if *session_path* is the unsuffixed duplicate of a Prompt 1 pair."""
    if session_path is None:
        return False
    from agent_workflows import run_dashboard

    path = Path(session_path)
    m = run_dashboard._SESSION_NAME_RE.match(path.name)
    if not m or m.group("vpre") is not None or m.group("role") is not None:
        return False
    parent = path.parent
    if not parent.is_dir():
        return False
    pos = int(m.group("pos"))
    att = int(m.group("att"))
    id6 = m.group("id6")
    for sibling in parent.glob("*.jsonl"):
        if sibling.name == path.name:
            continue
        sm = run_dashboard._SESSION_NAME_RE.match(sibling.name)
        if not sm:
            continue
        if (
            int(sm.group("pos")) == pos
            and int(sm.group("att")) == att
            and sm.group("id6") == id6
            and sm.group("vpre") is None
            and sm.group("role") is not None
            and _PROMPT1_REVIEW_STEP_RE.match(sm.group("role"))
            and not sm.group("role").endswith("-reask")
        ):
            return True
    return False


# --- Per-host token normalization --------------------------------------------------------------


def normalize_host_tokens(
    raw_tokens: Mapping[str, Any] | None,
    *,
    host: str | None = None,
) -> dict[str, int] | None:
    """Normalize a host token/usage mapping into canonical ``op: turn`` token keys.

    Omits unreported token components rather than writing ``0`` (spec ``11dih-koc76 R-01``).
    Returns ``None`` when no non-negative token component is present.
    """
    if not isinstance(raw_tokens, Mapping):
        return None
    host_norm = (host or "").strip().lower()

    t_in: int | None = None
    t_out: int | None = None
    t_cr: int | None = None
    t_cw: int | None = None
    t_reas: int | None = None
    t_tot: int | None = None

    if host_norm == "agy":
        for k in ("input_tokens", "input"):
            t_in = _as_nonneg_int(raw_tokens.get(k))
            if t_in is not None:
                break
        # Record Antigravity output_tokens unchanged; fallback total = input + output without
        # double-counting thinking_tokens (11dih-koc76 R-01).
        for k in ("output_tokens", "output"):
            t_out = _as_nonneg_int(raw_tokens.get(k))
            if t_out is not None:
                break
        for k in ("cache_read_tokens", "cache_read", "cache"):
            if k == "cache" and isinstance(raw_tokens.get(k), Mapping):
                continue
            t_cr = _as_nonneg_int(raw_tokens.get(k))
            if t_cr is not None:
                break
        for k in ("cache_write_tokens", "cache_write"):
            t_cw = _as_nonneg_int(raw_tokens.get(k))
            if t_cw is not None:
                break
        for k in ("thinking_tokens", "reasoning_tokens", "reasoning"):
            t_reas = _as_nonneg_int(raw_tokens.get(k))
            if t_reas is not None:
                break
        for k in ("total_tokens", "total"):
            t_tot = _as_nonneg_int(raw_tokens.get(k))
            if t_tot is not None:
                break
        if t_tot is None and (t_in is not None or t_out is not None):
            t_tot = (t_in or 0) + (t_out or 0)
    elif host_norm == "codex":
        raw_in: int | None = None
        for k in ("input_tokens", "input"):
            raw_in = _as_nonneg_int(raw_tokens.get(k))
            if raw_in is not None:
                break
        for k in ("cached_input_tokens", "cache_read_tokens", "cache_read"):
            t_cr = _as_nonneg_int(raw_tokens.get(k))
            if t_cr is not None:
                break
        if raw_in is not None:
            t_in = max(0, raw_in - t_cr) if t_cr is not None else raw_in
        for k in ("cache_write_tokens", "cache_write"):
            t_cw = _as_nonneg_int(raw_tokens.get(k))
            if t_cw is not None:
                break
        for k in ("output_tokens", "output"):
            t_out = _as_nonneg_int(raw_tokens.get(k))
            if t_out is not None:
                break
        for k in ("reasoning_tokens", "reasoning"):
            t_reas = _as_nonneg_int(raw_tokens.get(k))
            if t_reas is not None:
                break
        for k in ("total_tokens", "total"):
            t_tot = _as_nonneg_int(raw_tokens.get(k))
            if t_tot is not None:
                break
        if t_tot is None:
            reported = [v for v in (t_in, t_out, t_cr, t_cw, t_reas) if v is not None]
            if reported:
                t_tot = sum(reported)
    elif host_norm == "oc":
        for k in ("input", "input_tokens"):
            t_in = _as_nonneg_int(raw_tokens.get(k))
            if t_in is not None:
                break
        for k in ("output", "output_tokens"):
            t_out = _as_nonneg_int(raw_tokens.get(k))
            if t_out is not None:
                break
        for k in ("reasoning", "reasoning_tokens"):
            t_reas = _as_nonneg_int(raw_tokens.get(k))
            if t_reas is not None:
                break
        cache = raw_tokens.get("cache")
        if isinstance(cache, Mapping):
            t_cr = _as_nonneg_int(cache.get("read"))
            t_cw = _as_nonneg_int(cache.get("write"))
        elif cache is not None:
            t_cr = _as_nonneg_int(cache)
        else:
            t_cr = _as_nonneg_int(raw_tokens.get("cache_read"))
            t_cw = _as_nonneg_int(raw_tokens.get("cache_write"))
        for k in ("total", "total_tokens"):
            t_tot = _as_nonneg_int(raw_tokens.get(k))
            if t_tot is not None:
                break
        if t_tot is None:
            reported = [v for v in (t_in, t_out, t_cr, t_cw, t_reas) if v is not None]
            if reported:
                t_tot = sum(reported)
    else:
        # Kiro and generic structured usage mappings (matching run_index.py).
        for k in ("input_tokens", "inputTokens", "prompt_tokens", "input"):
            t_in = _as_nonneg_int(raw_tokens.get(k))
            if t_in is not None:
                break
        for k in ("output_tokens", "outputTokens", "completion_tokens", "output"):
            t_out = _as_nonneg_int(raw_tokens.get(k))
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
            t_cr = _as_nonneg_int(raw_tokens.get(k))
            if t_cr is not None:
                break
        for k in ("cache_write_tokens", "cacheWriteTokens", "cache_write"):
            t_cw = _as_nonneg_int(raw_tokens.get(k))
            if t_cw is not None:
                break
        cache_val = raw_tokens.get("cache")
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
            t_reas = _as_nonneg_int(raw_tokens.get(k))
            if t_reas is not None:
                break
        for k in ("total_tokens", "totalTokens", "total"):
            t_tot = _as_nonneg_int(raw_tokens.get(k))
            if t_tot is not None:
                break
        if t_tot is None:
            reported = [v for v in (t_in, t_out, t_cr, t_cw, t_reas) if v is not None]
            if reported:
                t_tot = sum(reported)

    out: dict[str, int] = {}
    for key, val in (
        ("input", t_in),
        ("output", t_out),
        ("cache_read", t_cr),
        ("cache_write", t_cw),
        ("reasoning", t_reas),
        ("total", t_tot),
    ):
        if val is not None:
            out[key] = val
    return out if out else None


# --- Timestamp scanning for cut-off interrupted turns ------------------------------------------


def _scan_raw_session_timestamps(session_path: Path) -> list[tuple[str, float]]:
    """Collect all parseable UTC timestamps across raw JSONL events (including non-step events)."""
    if not session_path.is_file():
        return []
    try:
        raw_text = session_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    found: list[tuple[str, float]] = []

    def _note(val: Any) -> None:
        parsed = _parse_utc_timestamp(val)
        if parsed is not None:
            found.append(parsed)

    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped[0] != "{":
            continue
        try:
            obj = json.loads(stripped)
        except ValueError:
            continue
        if not isinstance(obj, Mapping):
            continue

        for key in ("timestamp", "at", "ts", "ended_at", "started_at"):
            if key in obj:
                _note(obj.get(key))

        # Nested containers across OpenCode, Antigravity, Codex, and ACP/Kiro formats.
        for container_key in ("part", "step_update", "item", "result", "data"):
            sub = obj.get(container_key)
            if not isinstance(sub, Mapping):
                continue
            for key in ("timestamp", "at", "ts", "ended_at", "started_at"):
                if key in sub:
                    _note(sub.get(key))
            time_obj = sub.get("time")
            if isinstance(time_obj, Mapping):
                for tk in ("end", "start", "at"):
                    if tk in time_obj:
                        _note(time_obj.get(tk))
            st_obj = sub.get("state")
            if isinstance(st_obj, Mapping):
                st_time = st_obj.get("time")
                if isinstance(st_time, Mapping):
                    for tk in ("end", "start", "at"):
                        if tk in st_time:
                            _note(st_time.get(tk))

        params = obj.get("params")
        if isinstance(params, Mapping):
            upd = params.get("update")
            if isinstance(upd, Mapping):
                for key in ("timestamp", "at", "ts"):
                    if key in upd:
                        _note(upd.get(key))

    return found


def _matching_events_timestamps(
    events: Sequence[Mapping[str, Any]] | None,
    *,
    id6: str,
    item_position: int,
    attempt_no: int,
    turn_role: str,
    turn_index: int,
    log_suffix: str | None = None,
) -> list[tuple[str, float]]:
    """Collect UTC timestamps from matching ``events.jsonl`` records for a turn."""
    if not events:
        return []
    found: list[tuple[str, float]] = []
    suffix_norm = (log_suffix or "").strip().lower()

    for ev in events:
        if not isinstance(ev, Mapping):
            continue

        ev_pos = _as_int_or_none(ev.get("item_position"))
        if ev_pos is None:
            ev_pos = _as_int_or_none(ev.get("position"))
        ev_id6 = _clean_opt_str(ev.get("id6") or ev.get("artifact_id"))

        # Must match the queue item by position or id6.
        if ev_pos is not None:
            if ev_pos != item_position:
                continue
        elif ev_id6 is not None:
            if ev_id6 != id6:
                continue
        else:
            continue
        if ev_id6 is not None and id6 and ev_id6 != id6:
            continue

        ev_att = _as_int_or_none(ev.get("attempt"))
        if ev_att is None:
            ev_att = _as_int_or_none(ev.get("attempt_no"))
        if ev_att is not None and ev_att != attempt_no:
            continue

        ev_role = _clean_opt_str(ev.get("turn_role"))
        if ev_role is not None and ev_role.lower() != turn_role:
            continue

        ev_tidx = _as_int_or_none(ev.get("turn_index"))
        if ev_tidx is not None and ev_tidx != turn_index:
            continue

        ev_suf = ev.get("log_suffix")
        if (
            isinstance(ev_suf, str)
            and log_suffix is not None
            and ev_suf.strip().lower() != suffix_norm
        ):
            continue

        ev_kind = (
            str(ev.get("event") or ev.get("type") or ev.get("kind") or "")
            .strip()
            .lower()
        )

        if "ended_at" in ev:
            parsed = _parse_utc_timestamp(ev.get("ended_at"))
            if parsed is not None:
                found.append(parsed)

        if ev_kind in _LAUNCH_ONLY_EVENT_KINDS:
            continue

        for key in ("at", "timestamp", "ts"):
            if key in ev:
                parsed = _parse_utc_timestamp(ev.get(key))
                if parsed is not None:
                    found.append(parsed)

    return found


def _derive_max_observed_timestamp(
    *,
    started_epoch: float,
    steps: Sequence[Mapping[str, Any]],
    session_path: Path | None,
    events: Sequence[Mapping[str, Any]] | None,
    id6: str,
    item_position: int,
    attempt_no: int,
    turn_role: str,
    turn_index: int,
    log_suffix: str | None = None,
) -> tuple[str, float] | None:
    """Return the maximum UTC timestamp ``>= started_epoch`` across steps, raw session, and events."""
    candidates: list[tuple[str, float]] = []

    for step in steps:
        parsed = _parse_utc_timestamp(step.get("at") or step.get("timestamp"))
        if parsed is not None:
            candidates.append(parsed)

    if session_path is not None:
        candidates.extend(_scan_raw_session_timestamps(session_path))

    candidates.extend(
        _matching_events_timestamps(
            events,
            id6=id6,
            item_position=item_position,
            attempt_no=attempt_no,
            turn_role=turn_role,
            turn_index=turn_index,
            log_suffix=log_suffix,
        )
    )

    valid = [c for c in candidates if c[1] >= started_epoch]
    if not valid:
        return None
    return max(valid, key=lambda pair: pair[1])


# --- Plan checklist loading & pricing helpers --------------------------------------------------


def _resolve_plan_known_item_ids(
    *,
    artifact_type: str,
    id6: str,
    plan_text: str | None,
    artifact_root: Path,
    item: Mapping[str, Any],
) -> set[str] | None:
    """Return checklist item IDs for ``ipd`` plans, or ``None`` for non-checklist artifacts."""
    if artifact_type != "ipd":
        return None
    text = plan_text
    if text is None and artifact_core.is_valid_artifact_id(id6):
        ctx = artifact_meta.legacy_context(artifact_root)
        records_root = Path(ctx.logical_roots["records"])
        rel_path: str | None = None
        try:
            with artifact_meta.ephemeral_if_uninitialized():
                rel_path = artifact_meta.resolve(id6, project_context=ctx)
        except Exception:
            rel_path = None
        if not rel_path:
            cand = item.get("path") or item.get("plan_path")
            if isinstance(cand, str) and cand.strip():
                rel_path = cand.strip()
        if rel_path:
            candidate_path = artifact_meta.source_path(
                rel_path, records_root, artifact_root
            )
            if not candidate_path.is_file():
                alt = artifact_root / rel_path
                if alt.is_file():
                    candidate_path = alt
            if candidate_path.is_file():
                try:
                    text = candidate_path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    text = None
        if text is None:
            lane_plan = item.get("lane_plan_path")
            if isinstance(lane_plan, str) and lane_plan.strip():
                lp = Path(lane_plan)
                if not lp.is_absolute():
                    lp = artifact_root / lp
                if lp.is_file():
                    try:
                        text = lp.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        text = None
    if text is None:
        return None
    rows = artifact_meta.extract_plan_items_from_text(text)
    return {str(row["item_id"]) for row in rows if row.get("item_id")}


def _split_provider_model(model: str | None) -> tuple[str, str]:
    if not model:
        return "", ""
    if "/" in model:
        prov, _rest = model.split("/", 1)
        return prov.strip(), model.strip()
    return "", model.strip()


def _price_turn_with_schedule(
    *,
    steps: Sequence[Mapping[str, Any]],
    turn_tokens: Mapping[str, int] | None,
    started_at: str,
    model: str | None,
    variant: str | None,
    schedule: Any | None,
    explicit_rate_set: str | None,
) -> tuple[dict[str, str], str] | None:
    """Compute ``(cost_dict, price_rate_set)`` via ``run_analytics_pricing``, or ``None`` on refusal."""
    from agent_workflows import run_analytics_pricing

    sched = (
        schedule if schedule is not None else run_analytics_pricing.MEASURED_SCHEDULE
    )
    provider, model_str = _split_provider_model(model)
    variant_str = variant or ""

    try:
        token_steps: list[Mapping[str, Any]] = []
        for s in steps:
            if any(
                s.get(f"tokens_{k}") is not None
                for k in ("input", "output", "cache_read", "cache_write", "reasoning")
            ):
                token_steps.append(s)

        if token_steps:
            total_dec = Decimal(0)
            eras_seen: list[str] = []
            currency: str | None = None
            for step in token_steps:
                t_cw = _as_nonneg_int(step.get("tokens_cache_write"))
                if t_cw is not None and t_cw > 0:
                    return None
                tok_payload: dict[str, int] = {}
                t_in = _as_nonneg_int(step.get("tokens_input"))
                t_out = _as_nonneg_int(step.get("tokens_output"))
                t_cr = _as_nonneg_int(step.get("tokens_cache_read"))
                t_reas = _as_nonneg_int(step.get("tokens_reasoning"))
                if t_in is not None:
                    tok_payload["input"] = t_in
                if t_out is not None:
                    tok_payload["output"] = t_out
                if t_cr is not None:
                    tok_payload["cache"] = t_cr
                if t_reas is not None:
                    tok_payload["reasoning"] = t_reas
                if not tok_payload:
                    continue
                step_at = str(step.get("at") or started_at)
                priced = run_analytics_pricing.price_step(
                    tokens=tok_payload,
                    at=step_at,
                    schedule=sched,
                    provider=provider,
                    model=model_str,
                    variant=variant_str,
                )
                if priced.is_refused or priced.estimated_usd is None:
                    return None
                if currency is None:
                    currency = priced.currency
                elif priced.currency != currency:
                    return None
                if priced.era_id and priced.era_id not in eras_seen:
                    eras_seen.append(priced.era_id)
                total_dec += Decimal(repr(priced.estimated_usd))
            if currency is None:
                return None
            rate_set = (
                explicit_rate_set
                or (eras_seen[0] if len(eras_seen) == 1 else ",".join(eras_seen))
                or str(getattr(sched, "schedule_version", "priced"))
            )
            cost_dict = turn_telemetry.normalize_money_amount(total_dec, currency)
            return cost_dict, rate_set

        if turn_tokens:
            if turn_tokens.get("cache_write", 0) > 0:
                return None
            tok_payload = {}
            if "input" in turn_tokens:
                tok_payload["input"] = turn_tokens["input"]
            if "output" in turn_tokens:
                tok_payload["output"] = turn_tokens["output"]
            if "cache_read" in turn_tokens:
                tok_payload["cache"] = turn_tokens["cache_read"]
            if "reasoning" in turn_tokens:
                tok_payload["reasoning"] = turn_tokens["reasoning"]
            if not tok_payload:
                return None
            priced = run_analytics_pricing.price_step(
                tokens=tok_payload,
                at=started_at,
                schedule=sched,
                provider=provider,
                model=model_str,
                variant=variant_str,
            )
            if priced.is_refused or priced.estimated_usd is None:
                return None
            rate_set = (
                explicit_rate_set
                or priced.era_id
                or str(getattr(sched, "schedule_version", "priced"))
            )
            cost_dict = turn_telemetry.normalize_money_amount(
                Decimal(repr(priced.estimated_usd)), priced.currency
            )
            return cost_dict, rate_set
        return None
    except run_analytics_pricing.PricingRefusal:
        return None


def _resolve_host_and_driver_tool(
    *,
    host: str | None,
    driver_tool: str | None,
    state: Mapping[str, Any] | None,
) -> tuple[str, str]:
    from agent_workflows import run_index

    derived_host: str | None = None
    derived_driver: str | None = None
    if isinstance(state, Mapping):
        derived_host, derived_driver, _sha = run_index.derive_host_and_driver(state)

    resolved_host = _clean_opt_str(host) or derived_host
    resolved_tool = _clean_opt_str(driver_tool)

    if resolved_host is None and resolved_tool is not None:
        low_tool = resolved_tool.lower()
        if low_tool.endswith("_runipd") and len(low_tool) > len("_runipd"):
            resolved_host = low_tool[: -len("_runipd")]
        elif low_tool in _HOST_DRIVER_TOOL_DEFAULTS:
            resolved_host = low_tool

    if resolved_tool is None:
        if derived_driver and derived_driver.endswith("_runipd"):
            resolved_tool = derived_driver
        elif resolved_host and resolved_host.lower() in _HOST_DRIVER_TOOL_DEFAULTS:
            resolved_tool = _HOST_DRIVER_TOOL_DEFAULTS[resolved_host.lower()]
        elif derived_driver:
            resolved_tool = derived_driver

    if not resolved_host:
        raise ValueError(
            "cannot resolve runner host for op: turn event; pass host= or provide state['driver']"
        )
    if not resolved_tool:
        resolved_tool = _HOST_DRIVER_TOOL_DEFAULTS.get(
            resolved_host.lower(), f"{resolved_host.lower()}_runipd"
        )
    return resolved_host.lower(), resolved_tool


def _resolve_optional_turn_metadata(
    *,
    turn_role: str,
    model: str | None,
    requested_model: str | None,
    variant: str | None,
    attempt: Mapping[str, Any] | None,
    state: Mapping[str, Any] | None,
) -> tuple[str | None, str | None, str | None]:
    att = attempt if isinstance(attempt, Mapping) else {}
    opts = (
        state.get("options")
        if isinstance(state, Mapping) and isinstance(state.get("options"), Mapping)
        else {}
    )

    if turn_role == "verify":
        res_model = (
            _clean_opt_str(model)
            or _clean_opt_str(att.get("verify_model"))
            or _clean_opt_str(opts.get("verify_model"))
        )
        res_req = (
            _clean_opt_str(requested_model)
            or _clean_opt_str(att.get("verify_requested_model"))
            or _clean_opt_str(opts.get("verify_model"))
        )
        res_var = (
            _clean_opt_str(variant)
            or _clean_opt_str(att.get("verify_host_model_variant"))
            or _clean_opt_str(att.get("verify_variant"))
            or _clean_opt_str(opts.get("verify_variant"))
        )
    elif turn_role in ("review", "review-step"):
        res_model = (
            _clean_opt_str(model)
            or _clean_opt_str(att.get("review_model"))
            or _clean_opt_str(att.get("model"))
            or _clean_opt_str(opts.get("review_model"))
            or _clean_opt_str(opts.get("model"))
        )
        res_req = (
            _clean_opt_str(requested_model)
            or _clean_opt_str(att.get("requested_model"))
            or _clean_opt_str(opts.get("review_model"))
            or _clean_opt_str(opts.get("model"))
        )
        res_var = (
            _clean_opt_str(variant)
            or _clean_opt_str(att.get("host_model_variant"))
            or _clean_opt_str(att.get("variant"))
            or _clean_opt_str(opts.get("review_variant"))
            or _clean_opt_str(opts.get("variant"))
        )
    else:
        res_model = (
            _clean_opt_str(model)
            or _clean_opt_str(att.get("model"))
            or _clean_opt_str(opts.get("model"))
        )
        res_req = (
            _clean_opt_str(requested_model)
            or _clean_opt_str(att.get("requested_model"))
            or _clean_opt_str(opts.get("requested_model"))
            or _clean_opt_str(opts.get("model"))
        )
        res_var = (
            _clean_opt_str(variant)
            or _clean_opt_str(att.get("host_model_variant"))
            or _clean_opt_str(att.get("variant"))
            or _clean_opt_str(opts.get("variant"))
        )

    return res_model, res_req, res_var


def _find_matching_dispatch(
    *,
    attempt: Mapping[str, Any] | None,
    events: Sequence[Mapping[str, Any]] | None,
    item_position: int,
    attempt_no: int,
    turn_role: str,
    turn_index: int,
    session_path: Path | None,
    log_suffix: str | None,
) -> Mapping[str, Any] | None:
    session_name = session_path.name if session_path is not None else ""
    suf_norm = (log_suffix or "").strip().lower()

    candidates: list[Mapping[str, Any]] = []
    if isinstance(attempt, Mapping):
        raw_disp = attempt.get("turn_dispatches")
        if isinstance(raw_disp, Sequence) and not isinstance(raw_disp, (str, bytes)):
            candidates.extend(d for d in raw_disp if isinstance(d, Mapping))
    if events:
        for ev in events:
            if not isinstance(ev, Mapping):
                continue
            kind = str(ev.get("event") or ev.get("type") or "").strip()
            if kind != "turn-dispatched":
                continue
            pos = _as_int_or_none(ev.get("item_position")) or _as_int_or_none(
                ev.get("position")
            )
            att = _as_int_or_none(ev.get("attempt")) or _as_int_or_none(
                ev.get("attempt_no")
            )
            if pos == item_position and att == attempt_no:
                candidates.append(ev)

    if session_name:
        for cand in candidates:
            lp = str(cand.get("log_path") or cand.get("filename") or "").replace(
                "\\", "/"
            )
            if lp and lp.rsplit("/", 1)[-1] == session_name:
                return cand
    for cand in candidates:
        c_role = str(cand.get("turn_role") or "").strip().lower()
        c_tidx = _as_int_or_none(cand.get("turn_index"))
        if c_role == turn_role and c_tidx == turn_index:
            return cand
    if log_suffix is not None:
        for cand in candidates:
            c_role = str(cand.get("turn_role") or "").strip().lower()
            c_suf = str(cand.get("log_suffix") or "").strip().lower()
            if c_role == turn_role and c_suf == suf_norm:
                return cand
    return None


# --- E-01: Turn event extraction ---------------------------------------------------------------


def build_turn_event(
    *,
    repo_root: Path | str,
    run_id: str,
    item: Mapping[str, Any],
    attempt: Mapping[str, Any] | None = None,
    attempt_no: int | None = None,
    turn_role: str | None = None,
    turn_index: int = 1,
    host: str | None = None,
    driver_tool: str | None = None,
    session_path: Path | str | None = None,
    state: Mapping[str, Any] | None = None,
    events: Sequence[Mapping[str, Any]] | None = None,
    runs_root: Path | str | None = None,
    log_suffix: str | None = None,
    vpre: str | None = None,
    outcome: str = "succeeded",
    started_at: str | None = None,
    ended_at: str | None = None,
    wall_seconds: float | int | None = None,
    model: str | None = None,
    requested_model: str | None = None,
    variant: str | None = None,
    plan_text: str | None = None,
    artifact_root: Path | str | None = None,
    price_schedule: Any | None = None,
    enable_pricing: bool = False,
    price_rate_set: str | None = None,
    tokens_override: Mapping[str, Any] | None = None,
    cost_override: Any | None = None,
    cost_currency_override: str | None = None,
    strict_suffix: bool = False,
) -> tuple[dict[str, Any], dict[str, str]] | None:
    """Build and validate an ``op: turn`` payload and ``actor`` from a host session and run state.

    Returns ``(event_payload, {"tool": driver_tool})`` (with ``actor.model`` strictly absent),
    or ``None`` for untracked ``adhoc-prompt`` runs or deduplicated Prompt 1 session pairs.
    """
    if is_adhoc_prompt_item(item, state):
        return None

    sess_path = Path(session_path) if session_path is not None else None
    if (
        sess_path is not None
        and not _clean_opt_str(log_suffix)
        and vpre is None
        and is_duplicate_prompt1_session(sess_path)
    ):
        return None

    from agent_workflows import run_index

    repo_p = Path(repo_root).resolve()
    art_root = Path(artifact_root).resolve() if artifact_root is not None else repo_p
    runs_p = (
        Path(runs_root).resolve()
        if runs_root is not None
        else run_index.resolve_runs_root(repo_p)
    )
    privacy_ctx = run_index.build_privacy_context(repo_p, runs_p)

    clean_run_id = str(run_id or "").strip()
    if not clean_run_id:
        raise ValueError("build_turn_event requires a non-empty run_id")

    id6 = str(item.get("id6") or "").strip()
    item_position = _as_int_or_none(item.get("position")) or 1
    if item_position < 1:
        raise ValueError(f"invalid item_position: {item_position!r}")

    att_map = attempt if isinstance(attempt, Mapping) else None
    resolved_attempt = (
        attempt_no
        if attempt_no is not None
        else (
            _as_int_or_none(att_map.get("number"))
            or _as_int_or_none(att_map.get("attempt"))
            or _as_int_or_none(att_map.get("attempt_no"))
            if att_map is not None
            else None
        )
        or 1
    )
    if resolved_attempt < 1:
        raise ValueError(f"invalid attempt number: {resolved_attempt!r}")

    if (
        not isinstance(turn_index, int)
        or isinstance(turn_index, bool)
        or turn_index < 1
    ):
        raise ValueError(f"invalid turn_index: {turn_index!r}")

    raw_type = (
        str(item.get("artifact_type") or item.get("type") or "ipd").strip().lower()
    )
    artifact_type = _ARTIFACT_TYPE_ALIASES.get(raw_type, raw_type)
    if artifact_type not in artifact_meta.TURN_ARTIFACT_TYPES:
        raise ValueError(f"unsupported artifact_type for op: turn: {artifact_type!r}")

    if turn_role is not None:
        resolved_role = str(turn_role).strip().lower()
        if resolved_role not in turn_telemetry.TURN_ROLES:
            raise ValueError(f"invalid turn_role: {turn_role!r}")
    else:
        is_retry = turn_telemetry.attempt_is_turn_correction_retry(
            state, item_position, resolved_attempt
        )
        resolved_role = turn_telemetry.map_turn_role(
            vpre,
            log_suffix,
            _clean_opt_str(item.get("action")),
            is_turn_correction_retry=is_retry,
            strict_suffix=strict_suffix,
        )

    resolved_host, resolved_tool = _resolve_host_and_driver_tool(
        host=host, driver_tool=driver_tool, state=state
    )
    actor: dict[str, str] = {"tool": resolved_tool}

    resolved_outcome = str(outcome or "succeeded").strip().lower()
    if resolved_outcome not in artifact_meta.TURN_OUTCOMES:
        raise ValueError(f"invalid turn outcome: {outcome!r}")

    # 1. Shared step and AW-ITEM parsing.
    known_item_ids = _resolve_plan_known_item_ids(
        artifact_type=artifact_type,
        id6=id6,
        plan_text=plan_text,
        artifact_root=art_root,
        item=item,
    )
    first_epoch: float | None = None
    steps: list[dict[str, Any]] = []
    attribution_errors = 0
    if sess_path is not None and sess_path.is_file():
        first_epoch, parsed_steps, parsed_errors = (
            run_index._parse_session_steps_with_attribution(
                sess_path,
                privacy_ctx,
                known_item_ids=known_item_ids,
            )
        )
        if artifact_type != "ipd":
            # Non-checklist artifacts charge all steps to "unattributed" with 0 errors.
            steps = [dict(s, item_id="unattributed") for s in parsed_steps]
            attribution_errors = 0
        else:
            steps = parsed_steps
            attribution_errors = parsed_errors

    # 2. Optional metadata (omitted when absent; never empty string).
    res_model, res_req_model, res_variant = _resolve_optional_turn_metadata(
        turn_role=resolved_role,
        model=model,
        requested_model=requested_model,
        variant=variant,
        attempt=att_map,
        state=state,
    )

    # 3. Timestamps (started_at, ended_at, wall_seconds).
    dispatch_rec = _find_matching_dispatch(
        attempt=att_map,
        events=events,
        item_position=item_position,
        attempt_no=resolved_attempt,
        turn_role=resolved_role,
        turn_index=turn_index,
        session_path=sess_path,
        log_suffix=log_suffix,
    )

    started_pair: tuple[str, float] | None = None
    for cand in (
        started_at,
        dispatch_rec.get("started_at") if dispatch_rec else None,
        (
            att_map.get("verify_started_at")
            if resolved_role == "verify" and att_map is not None
            else (att_map.get("started_at") if att_map is not None else None)
        ),
        dispatch_rec.get("at") if dispatch_rec else None,
        first_epoch,
        state.get("created_at") if isinstance(state, Mapping) else None,
    ):
        started_pair = _parse_utc_timestamp(cand)
        if started_pair is not None:
            break
    if started_pair is None and sess_path is not None:
        raw_ts = _scan_raw_session_timestamps(sess_path)
        if raw_ts:
            started_pair = min(raw_ts, key=lambda pair: pair[1])
    if started_pair is None:
        now_iso = _utc_now_iso()
        started_pair = _parse_utc_timestamp(now_iso)
        assert started_pair is not None
    started_iso, started_epoch = started_pair

    ended_pair: tuple[str, float] | None = None
    if resolved_outcome == "interrupted":
        if ended_at is not None:
            cand_end = _parse_utc_timestamp(ended_at)
            if cand_end is not None and cand_end[1] >= started_epoch:
                ended_pair = cand_end
        if ended_pair is None:
            ended_pair = _derive_max_observed_timestamp(
                started_epoch=started_epoch,
                steps=steps,
                session_path=sess_path,
                events=events,
                id6=id6,
                item_position=item_position,
                attempt_no=resolved_attempt,
                turn_role=resolved_role,
                turn_index=turn_index,
                log_suffix=log_suffix,
            )
    else:
        for cand in (
            ended_at,
            dispatch_rec.get("ended_at") if dispatch_rec else None,
            (
                att_map.get("verify_ended_at")
                if resolved_role == "verify" and att_map is not None
                else (att_map.get("ended_at") if att_map is not None else None)
            ),
        ):
            cand_end = _parse_utc_timestamp(cand)
            if cand_end is not None and cand_end[1] >= started_epoch:
                ended_pair = cand_end
                break
        if ended_pair is None:
            ended_pair = _derive_max_observed_timestamp(
                started_epoch=started_epoch,
                steps=steps,
                session_path=sess_path,
                events=events,
                id6=id6,
                item_position=item_position,
                attempt_no=resolved_attempt,
                turn_role=resolved_role,
                turn_index=turn_index,
                log_suffix=log_suffix,
            )

    resolved_wall: float | None = None
    if ended_pair is not None:
        if wall_seconds is not None:
            if isinstance(wall_seconds, bool) or not isinstance(
                wall_seconds, (int, float)
            ):
                raise ValueError(f"invalid wall_seconds: {wall_seconds!r}")
            wf = float(wall_seconds)
            if not math.isfinite(wf) or wf < 0:
                raise ValueError(f"invalid wall_seconds: {wall_seconds!r}")
            resolved_wall = wf
        else:
            resolved_wall = round(max(0.0, ended_pair[1] - started_epoch), 6)

    # 4. Per-host token totals (omitting unreported components).
    turn_tokens: dict[str, int] | None = None
    if tokens_override is not None:
        turn_tokens = normalize_host_tokens(tokens_override, host=resolved_host)
    else:
        agg_tokens: dict[str, int] = {}
        for key in turn_telemetry.TOKEN_KEYS:
            vals = [
                v
                for s in steps
                if (v := _as_nonneg_int(s.get(f"tokens_{key}"))) is not None
            ]
            if vals:
                agg_tokens[key] = sum(vals)
        if agg_tokens:
            turn_tokens = agg_tokens
        elif att_map is not None:
            raw_att_tok = (
                att_map.get("verify_tokens")
                if resolved_role == "verify"
                else (att_map.get("tokens") or att_map.get("usage"))
            )
            if isinstance(raw_att_tok, Mapping):
                turn_tokens = normalize_host_tokens(raw_att_tok, host=resolved_host)

    # 5. Canonical money and optional pricing.
    turn_cost: dict[str, str] | None = None
    resolved_cost_source: str | None = None
    resolved_rate_set: str | None = None

    if cost_override is not None:
        if isinstance(cost_override, Mapping):
            amt_raw = cost_override.get("amount")
            cur_raw = (
                str(cost_override.get("currency") or cost_currency_override or "USD")
                .strip()
                .upper()
            )
            turn_cost = turn_telemetry.normalize_money_amount(amt_raw, cur_raw)
        else:
            cur_raw = str(cost_currency_override or "USD").strip().upper()
            turn_cost = turn_telemetry.normalize_money_amount(cost_override, cur_raw)
        resolved_cost_source = "host-recorded"
    else:
        step_costs: list[tuple[Decimal, str]] = []
        for s in steps:
            amt = s.get("cost_amount")
            if amt is not None:
                cur = str(s.get("cost_currency") or "USD").strip().upper()
                step_costs.append((Decimal(str(amt)), cur))
        if step_costs:
            currencies = {c for _a, c in step_costs}
            if len(currencies) > 1:
                raise ValueError(
                    f"mixed host currencies in single turn: {sorted(currencies)}"
                )
            cur = next(iter(currencies))
            total_cost_dec = sum((a for a, _c in step_costs), Decimal(0))
            turn_cost = turn_telemetry.normalize_money_amount(total_cost_dec, cur)
            resolved_cost_source = "host-recorded"
        elif enable_pricing or price_schedule is not None:
            priced_res = _price_turn_with_schedule(
                steps=steps,
                turn_tokens=turn_tokens,
                started_at=started_iso,
                model=res_model,
                variant=res_variant,
                schedule=price_schedule,
                explicit_rate_set=_clean_opt_str(price_rate_set),
            )
            if priced_res is not None:
                turn_cost, resolved_rate_set = priced_res
                resolved_cost_source = "priced"

    # 6. Per-item self-reported split reconciliation.
    provider_str, model_str = _split_provider_model(res_model)
    items_split, final_attr_errors = turn_telemetry.build_turn_items_split(
        steps,
        turn_tokens=turn_tokens,
        turn_wall_seconds=resolved_wall,
        turn_cost=turn_cost,
        cost_source=resolved_cost_source,
        price_schedule=price_schedule,
        model=model_str or None,
        provider=provider_str or None,
        started_at=started_iso,
        known_item_ids=known_item_ids,
        attribution_errors=attribution_errors,
    )

    # 7. Assemble strict-allowlist op: turn payload.
    event: dict[str, Any] = {
        "op": "turn",
        "run_id": clean_run_id,
        "item_position": item_position,
        "attempt": resolved_attempt,
        "turn_role": resolved_role,
        "turn_index": turn_index,
        "host": resolved_host,
        "started_at": started_iso,
        "step_count": len(steps),
        "outcome": resolved_outcome,
        "items": items_split,
        "attribution": "self-reported",
        "attribution_errors": final_attr_errors,
    }
    if res_model is not None:
        event["model"] = res_model
    if res_req_model is not None:
        event["requested_model"] = res_req_model
    if res_variant is not None:
        event["variant"] = res_variant
    if ended_pair is not None:
        event["ended_at"] = ended_pair[0]
        if resolved_wall is not None:
            event["wall_seconds"] = resolved_wall
    if turn_tokens is not None:
        event["tokens"] = turn_tokens
    if turn_cost is not None and resolved_cost_source is not None:
        event["cost"] = turn_cost
        event["cost_source"] = resolved_cost_source
        if resolved_cost_source == "priced" and resolved_rate_set is not None:
            event["price_rate_set"] = resolved_rate_set

    # Validate constructed event against artifact_meta's strict schema & R-08 rules.
    envelope = {
        "v": 1,
        "seq": 1,
        "append": 1,
        "at": _utc_now_iso(),
        "actor": dict(actor),
        **event,
    }
    artifact_meta.validate_event(envelope, artifact_type=artifact_type)
    return event, actor


# --- E-02: Single-copy turn routing helpers ----------------------------------------------------


def turn_identity_key(ev: Mapping[str, Any]) -> TurnIdentity | None:
    """Return ``(run_id, item_position, attempt, turn_role, turn_index)`` for an ``op: turn`` event."""
    if not isinstance(ev, Mapping):
        return None
    if "op" in ev and ev.get("op") != "turn":
        return None
    run_id = _clean_opt_str(ev.get("run_id"))
    pos = _as_int_or_none(ev.get("item_position"))
    att = _as_int_or_none(ev.get("attempt"))
    role = _clean_opt_str(ev.get("turn_role"))
    tidx = _as_int_or_none(ev.get("turn_index"))
    if (
        run_id is None
        or pos is None
        or pos < 1
        or att is None
        or att < 1
        or role is None
        or tidx is None
        or tidx < 1
    ):
        return None
    return (run_id, pos, att, role, tidx)


def _read_log_history(
    repo_or_wt: Path,
    id6: str,
    *,
    git_ref: str | None = None,
) -> tuple[bool, list[dict[str, Any]]]:
    """Read an artifact's metadata log history strictly through ``artifact_meta``.

    Returns ``(log_exists, events)``. Never opens ``.aw/records/meta/<id>.jsonl`` directly.
    """
    if not artifact_core.is_valid_artifact_id(id6):
        return False, []
    ctx = artifact_meta.legacy_context(repo_or_wt)
    records_root = Path(ctx.logical_roots["records"])
    with artifact_meta.ephemeral_if_uninitialized():
        if git_ref is None:
            if artifact_meta._storage_format(records_root, id6) != "log":
                return False, []
            events = artifact_meta.history(id6, project_context=ctx)
            return True, list(events)

        res = artifact_meta.read_at(id6, git_ref, project_context=ctx)
        if res.kind != "ok":
            res = artifact_meta._read_log_state_at(id6, git_ref, project_context=ctx)
        if res.kind != "ok":
            return False, []
        return True, list(res.history)


def log_has_turn_identity(
    repo_or_wt: Path | str,
    id6: str,
    identity: TurnIdentity,
    *,
    git_ref: str | None = None,
) -> bool:
    """Return True iff ``meta/<id6>.jsonl`` at ``repo_or_wt`` (or ``git_ref``) contains ``identity``."""
    exists, events = _read_log_history(Path(repo_or_wt), id6, git_ref=git_ref)
    if not exists:
        return False
    return any(turn_identity_key(ev) == identity for ev in events)


def _validate_turn_actor(actor: Mapping[str, Any]) -> dict[str, str]:
    if not isinstance(actor, Mapping):
        raise ValueError(f"actor must be a mapping, got {type(actor).__name__}")
    if "model" in actor:
        raise ValueError(
            "op: turn forbids 'actor.model'; record the model in payload key 'model'"
        )
    tool = _clean_opt_str(actor.get("tool"))
    if tool is None:
        raise ValueError("op: turn requires non-empty trimmed 'actor.tool'")
    return {"tool": tool}


def _default_turn_commit_message(id6: str, event: Mapping[str, Any]) -> str:
    role = str(event.get("turn_role") or "turn")
    run_id = str(event.get("run_id") or "")
    att = event.get("attempt")
    tidx = event.get("turn_index")
    return f"aw: record {role} turn #{tidx} (attempt {att}, {run_id}) for {id6}"


def _commit_meta_log_in_process(
    root: Path,
    records_root: Path,
    id6: str,
    event: Mapping[str, Any],
    *,
    commit_message: str | None = None,
) -> tuple[str | None, str | None]:
    """Commit ``meta/<id6>.jsonl`` path-scoped in-process via ``git_commit_helper.offer_commit``."""
    log_abs = (records_root / "meta" / f"{id6}.jsonl").resolve()
    root_res = root.resolve()
    try:
        log_rel = log_abs.relative_to(root_res).as_posix()
    except ValueError:
        # External records backend outside this git repository.
        return None, None

    msg = commit_message or _default_turn_commit_message(id6, event)
    outcome = git_commit_helper.offer_commit(
        root_res,
        [log_rel],
        message=msg,
        assume_yes=True,
        on_unrelated_staged="scope",
        run_id=_clean_opt_str(event.get("run_id")),
        item_id6=id6,
    )
    if outcome.status in (
        git_commit_helper.STATUS_COMMITTED,
        git_commit_helper.STATUS_NOTHING_TO_COMMIT,
    ):
        return outcome.commit, log_rel
    raise RuntimeError(
        f"failed to commit meta/{id6}.jsonl in {root_res}: {outcome.message}"
    )


def record_turn_on_lane(
    lane_root: Path | str,
    id6: str,
    event: Mapping[str, Any],
    actor: Mapping[str, Any],
    *,
    commit_message: str | None = None,
    main_ref: str | None = None,
) -> TurnRecordOutcome:
    """Append one ``op: turn`` event to a lane worktree log and commit path-scoped on the lane."""
    if not artifact_core.is_valid_artifact_id(id6) or id6.lower() == "adhoc0":
        return TurnRecordOutcome(
            recorded=False, skipped_reason="invalid-id", target="lane", id6=id6
        )

    identity = turn_identity_key(event)
    if identity is None:
        raise ValueError("event is not a valid op: turn payload")
    clean_actor = _validate_turn_actor(actor)

    lane_path = Path(lane_root).resolve()
    ctx = artifact_meta.legacy_context(lane_path)
    records_root = Path(ctx.logical_roots["records"])

    if artifact_meta._storage_format(records_root, id6) != "log":
        return TurnRecordOutcome(
            recorded=False,
            skipped_reason="missing-log",
            target="lane",
            id6=id6,
            identity=identity,
        )

    # Check BOTH the lane working tree and main so a turn identity is never written twice.
    if log_has_turn_identity(lane_path, id6, identity, git_ref=None):
        return TurnRecordOutcome(
            recorded=False,
            skipped_reason="duplicate",
            target="lane",
            id6=id6,
            identity=identity,
        )
    resolved_main = main_ref or _resolve_main_ref(lane_path)
    if resolved_main and log_has_turn_identity(
        lane_path, id6, identity, git_ref=resolved_main
    ):
        return TurnRecordOutcome(
            recorded=False,
            skipped_reason="duplicate",
            target="lane",
            id6=id6,
            identity=identity,
        )

    payload = {k: v for k, v in event.items() if k not in _ENVELOPE_KEYS}
    with artifact_meta.ephemeral_if_uninitialized():
        res = artifact_meta.append(
            id6,
            [payload],
            project_context=ctx,
            actor=clean_actor,
        )
    if not res.get("committed"):
        raise RuntimeError(
            f"artifact_meta.append did not commit turn for {id6}: {res.get('error') or res}"
        )

    commit_sha, log_rel = _commit_meta_log_in_process(
        lane_path, records_root, id6, payload, commit_message=commit_message
    )
    return TurnRecordOutcome(
        recorded=True,
        target="lane",
        id6=id6,
        identity=identity,
        commit=commit_sha,
        log_path=log_rel,
    )


def record_turn_on_main(
    repo_root: Path | str,
    id6: str,
    event: Mapping[str, Any],
    actor: Mapping[str, Any],
    *,
    commit_message: str | None = None,
    holder_label: str | None = None,
    lock_timeout: float | None = None,
) -> TurnRecordOutcome:
    """Append one ``op: turn`` event to ``main`` under ``runner_shared.integration_lock``."""
    if not artifact_core.is_valid_artifact_id(id6) or id6.lower() == "adhoc0":
        return TurnRecordOutcome(
            recorded=False, skipped_reason="invalid-id", target="main", id6=id6
        )

    identity = turn_identity_key(event)
    if identity is None:
        raise ValueError("event is not a valid op: turn payload")
    clean_actor = _validate_turn_actor(actor)

    from agent_workflows import runner_shared

    repo_path = Path(repo_root).resolve()
    label = (
        holder_label
        or f"turn-recording:{event.get('run_id', '')}:{id6}:{event.get('turn_role', '')}"
    )

    with runner_shared.integration_lock(
        repo_path, holder_label=label, timeout=lock_timeout
    ) as lock_outcome:
        if not lock_outcome.acquired:
            raise IntegrationLockUnavailableError(
                f"cannot record turn for {id6} on main: {lock_outcome.detail}"
            )

        ctx = artifact_meta.legacy_context(repo_path)
        records_root = Path(ctx.logical_roots["records"])

        if artifact_meta._storage_format(records_root, id6) != "log":
            return TurnRecordOutcome(
                recorded=False,
                skipped_reason="missing-log",
                target="main",
                id6=id6,
                identity=identity,
            )

        # Re-check main inside the lock for duplicates.
        if log_has_turn_identity(repo_path, id6, identity, git_ref=None):
            return TurnRecordOutcome(
                recorded=False,
                skipped_reason="duplicate",
                target="main",
                id6=id6,
                identity=identity,
            )

        payload = {k: v for k, v in event.items() if k not in _ENVELOPE_KEYS}
        with artifact_meta.ephemeral_if_uninitialized():
            res = artifact_meta.append(
                id6,
                [payload],
                project_context=ctx,
                actor=clean_actor,
            )
        if not res.get("committed"):
            raise RuntimeError(
                f"artifact_meta.append did not commit turn for {id6} on main: "
                f"{res.get('error') or res}"
            )

        commit_sha, log_rel = _commit_meta_log_in_process(
            repo_path, records_root, id6, payload, commit_message=commit_message
        )
        return TurnRecordOutcome(
            recorded=True,
            target="main",
            id6=id6,
            identity=identity,
            commit=commit_sha,
            log_path=log_rel,
        )


def is_lane_adoptable(
    item: Mapping[str, Any],
    attempt: Mapping[str, Any] | None = None,
) -> bool:
    """Return True if *item*'s unmerged lane has not been marked non-adoptable or flushed."""
    if (
        item.get("lane_adoptable") is False
        or item.get("lane_turns_flushed_to_main") is True
    ):
        return False
    if isinstance(attempt, Mapping):
        if (
            attempt.get("lane_adoptable") is False
            or attempt.get("turns_flushed_to_main") is True
        ):
            return False
        disp = str(attempt.get("worktree_disposition") or "").strip().lower()
        if disp in _NON_ADOPTABLE_WORKTREE_DISPOSITIONS:
            return False
        if attempt.get("integrated") is True:
            return False
    return True


def flush_unmerged_lane_turns_to_main(
    repo_root: Path | str,
    lane_root: Path | str | None,
    item: dict[str, Any],
    state: Mapping[str, Any],
    *,
    actor_tool: str,
    lane_ref: str | None = None,
    attempt_no: int | None = None,
    lock_timeout: float | None = None,
) -> list[TurnRecordOutcome]:
    """Transfer missing attempt turns from an unmerged/displaced lane to ``main``.

    Reads committed turns from the lane via ``artifact_meta`` without modifying or deleting
    committed turns on the discarded lane, appends any missing turn to ``main`` via
    :func:`record_turn_on_main`, and marks the discarded lane non-adoptable on *item*.
    """
    if is_adhoc_prompt_item(item, state):
        return []

    id6 = str(item.get("id6") or "").strip()
    if not artifact_core.is_valid_artifact_id(id6):
        return []

    clean_tool = _clean_opt_str(actor_tool)
    if clean_tool is None:
        raise ValueError(
            "flush_unmerged_lane_turns_to_main requires a non-empty actor_tool"
        )

    repo_path = Path(repo_root).resolve()
    lane_path = Path(lane_root).resolve() if lane_root is not None else None

    lane_events: list[dict[str, Any]] = []
    if lane_path is not None and lane_path.is_dir():
        _exists, lane_events = _read_log_history(lane_path, id6, git_ref=None)
    else:
        cand_ref = lane_ref or _clean_opt_str(item.get("preserved_branch"))
        if not cand_ref:
            for att in reversed(item.get("attempts") or []):
                if isinstance(att, Mapping):
                    cand_ref = _clean_opt_str(att.get("worktree_branch"))
                    if cand_ref:
                        break
        if cand_ref and _git_ref_exists(repo_path, cand_ref):
            _exists, lane_events = _read_log_history(repo_path, id6, git_ref=cand_ref)

    run_id = _clean_opt_str(state.get("run_id")) if isinstance(state, Mapping) else None
    item_pos = _as_int_or_none(item.get("position"))

    outcomes: list[TurnRecordOutcome] = []
    for ev in lane_events:
        ident = turn_identity_key(ev)
        if ident is None:
            continue
        ev_run_id, ev_pos, ev_att, _ev_role, _ev_tidx = ident
        if run_id is not None and ev_run_id != run_id:
            continue
        if item_pos is not None and ev_pos != item_pos:
            continue
        if attempt_no is not None and ev_att != attempt_no:
            continue

        if log_has_turn_identity(repo_path, id6, ident, git_ref=None):
            outcomes.append(
                TurnRecordOutcome(
                    recorded=False,
                    skipped_reason="duplicate",
                    target="main",
                    id6=id6,
                    identity=ident,
                )
            )
            continue

        payload = {k: v for k, v in ev.items() if k not in _ENVELOPE_KEYS}
        outcome = record_turn_on_main(
            repo_path,
            id6,
            payload,
            {"tool": clean_tool},
            holder_label=f"flush-lane:{ev_run_id}:{id6}",
            lock_timeout=lock_timeout,
        )
        outcomes.append(outcome)

    # Mark the discarded lane non-adoptable so it will never be merged or adopted after flush.
    item["lane_adoptable"] = False
    item["lane_turns_flushed_to_main"] = True
    lane_path_str = str(lane_path) if lane_path is not None else None
    attempts = item.get("attempts")
    if isinstance(attempts, list):
        for att in attempts:
            if not isinstance(att, dict):
                continue
            att_num = (
                _as_int_or_none(att.get("number"))
                or _as_int_or_none(att.get("attempt"))
                or _as_int_or_none(att.get("attempt_no"))
            )
            att_wt = _clean_opt_str(att.get("worktree"))
            att_br = _clean_opt_str(att.get("worktree_branch"))
            matches_lane = (
                (attempt_no is not None and att_num == attempt_no)
                or (
                    lane_path_str is not None
                    and att_wt is not None
                    and str(Path(att_wt).resolve()) == lane_path_str
                )
                or (lane_ref is not None and att_br == lane_ref)
                or (attempt_no is None and lane_path_str is None and lane_ref is None)
            )
            if matches_lane:
                att["lane_adoptable"] = False
                att["turns_flushed_to_main"] = True

    return outcomes


# --- E-03: Idempotent crash importer -----------------------------------------------------------


def _infer_turn_outcome_for_import(
    *,
    item: Mapping[str, Any],
    attempt: Mapping[str, Any] | None,
    turn_role: str,
    dispatch_rec: Mapping[str, Any] | None,
) -> str:
    if isinstance(dispatch_rec, Mapping):
        explicit = _clean_opt_str(dispatch_rec.get("outcome"))
        if explicit and explicit.lower() in artifact_meta.TURN_OUTCOMES:
            return explicit.lower()

    if attempt is None:
        return "interrupted"

    if turn_role == "verify":
        v_status = _clean_opt_str(attempt.get("verification_status"))
        v_exit = _as_int_or_none(attempt.get("verify_exit_code"))
        v_ended = _clean_opt_str(attempt.get("verify_ended_at"))
        if v_status is None and v_exit is None and v_ended is None:
            return "interrupted"
        v_low = (v_status or "").lower()
        if v_low in ("verified", "verified-split"):
            return "succeeded"
        if v_low == "stalled":
            return "stalled"
        if v_low == "refused":
            return "refused"
        if v_low == "interrupted":
            return "interrupted"
        if v_exit == 0:
            return "succeeded"
        return "failed"

    ended_at = _clean_opt_str(attempt.get("ended_at"))
    exit_code = _as_int_or_none(attempt.get("exit_code"))
    disp = (_clean_opt_str(attempt.get("disposition")) or "").lower()
    failure_kind = (_clean_opt_str(attempt.get("turn_failure_kind")) or "").lower()
    item_status = (_clean_opt_str(item.get("status")) or "").lower()

    if disp == "interrupted" or failure_kind == "interrupted":
        return "interrupted"
    if disp == "stalled" or failure_kind == "stalled":
        return "stalled"
    if ended_at is None and exit_code is None and not disp:
        return "interrupted"
    if item_status == "running" and ended_at is None:
        return "interrupted"
    if disp in (
        "executed",
        "reviewed",
        "approved",
        "verified-split",
        "substantially-complete",
    ):
        return "succeeded"
    elif disp in ("refused", "merge-refused", "fail-gate"):
        return "refused"
    elif disp in (
        "blocked",
        "partial",
        "failed",
        "failed-safely",
        "fail-verify",
        "fail-merge",
        "merge-conflict",
        "integration-blocked",
    ):
        return "failed"
    if exit_code == 0 and ended_at is not None:
        return "succeeded"
    if exit_code is not None and exit_code != 0:
        return "failed"
    return "interrupted"


def _resolve_item_import_target(
    repo_root: Path,
    run_id: str,
    item: Mapping[str, Any],
    attempt: Mapping[str, Any] | None,
) -> tuple[str, Path | None, str | None, list[str]]:
    """Resolve ``(target_kind, active_lane_path, parked_branch, extra_refs_to_dedup)``.

    Target kind is ``"parked"``, ``"lane"``, or ``"main"``.
    """
    id6 = str(item.get("id6") or "").strip()
    main_ref = _resolve_main_ref(repo_root)
    extra_refs: list[str] = []

    # 1. Check parked review-sweep branch aw/parked/<run_id>/<id6>.
    parked_candidates: list[str] = []
    for raw in (
        item.get("review_parked_off_sweep_lane"),
        (
            item.get("preserved_branch")
            if isinstance(item.get("preserved_branch"), str)
            and str(item.get("preserved_branch")).startswith("aw/parked/")
            else None
        ),
        f"aw/parked/{run_id}/{id6}" if (run_id and id6) else None,
    ):
        cleaned = _clean_opt_str(raw)
        if cleaned and cleaned not in parked_candidates:
            parked_candidates.append(cleaned)

    parked_branch: str | None = None
    for cand in parked_candidates:
        if _git_branch_exists(repo_root, cand):
            parked_branch = cand
            break

    # 2. Check active mergeable/adoptable lane worktree.
    active_lane_path: Path | None = None
    lane_branch: str | None = None
    item_status = (_clean_opt_str(item.get("status")) or "").lower()
    is_parked_off_sweep = bool(_clean_opt_str(item.get("review_parked_off_sweep_lane")))

    if (
        parked_branch is None
        and not is_parked_off_sweep
        and is_lane_adoptable(item, attempt)
        and item_status not in _TERMINAL_INTEGRATED_ITEM_STATUSES
    ):
        wt_candidates: list[tuple[Path, str | None]] = []
        if isinstance(attempt, Mapping):
            awt = _clean_opt_str(attempt.get("worktree"))
            abr = _clean_opt_str(attempt.get("worktree_branch"))
            if awt:
                wt_candidates.append((Path(awt), abr))
            if abr and abr not in extra_refs and _git_branch_exists(repo_root, abr):
                extra_refs.append(abr)
        pwt = _clean_opt_str(item.get("preserved_worktree"))
        pbr = _clean_opt_str(item.get("preserved_branch"))
        if pwt:
            wt_candidates.append((Path(pwt), pbr))
        if pbr and pbr not in extra_refs and _git_branch_exists(repo_root, pbr):
            extra_refs.append(pbr)

        # Also inspect via worktree_lease if a lane id is recorded.
        from agent_workflows import runner_shared, worktree_lease

        prior_lane_id, _prior_base, prior_branch = runner_shared.resolve_prior_lane(
            dict(item)
        )
        if (
            prior_branch
            and prior_branch not in extra_refs
            and _git_branch_exists(repo_root, prior_branch)
        ):
            extra_refs.append(prior_branch)
        if prior_lane_id:
            try:
                lst = worktree_lease.inspect_lane(repo_root, prior_lane_id)
                if lst.worktree_path is not None:
                    wt_candidates.append((lst.worktree_path, lst.branch))
                if lst.branch_exists and lst.branch and lst.branch not in extra_refs:
                    extra_refs.append(lst.branch)
            except Exception:
                pass

        repo_res = repo_root.resolve()
        for wt_cand, br_cand in wt_candidates:
            try:
                wt_res = wt_cand.resolve()
            except OSError:
                continue
            if wt_res == repo_res:
                continue
            if not wt_res.is_dir() or not (wt_res / ".git").exists():
                continue
            cur_br = _current_branch(wt_res)
            if cur_br is None or cur_br == main_ref:
                continue
            active_lane_path = wt_res
            lane_branch = cur_br or br_cand
            if lane_branch and lane_branch not in extra_refs:
                extra_refs.append(lane_branch)
            break

    if parked_branch is not None:
        return "parked", None, parked_branch, extra_refs
    if active_lane_path is not None:
        return "lane", active_lane_path, lane_branch, extra_refs
    return "main", None, None, extra_refs


def _record_turns_on_parked_branch(
    repo_root: Path,
    parked_branch: str,
    turns_to_write: Sequence[tuple[str, dict[str, Any], dict[str, str]]],
    *,
    main_ref: str | None = None,
) -> list[TurnRecordOutcome]:
    """Append missing turns onto ``parked_branch`` using an isolated temporary worktree."""
    tmp_parent = Path(tempfile.mkdtemp(prefix="aw-parked-import-"))
    wt_dir = tmp_parent / "wt"
    outcomes: list[TurnRecordOutcome] = []
    wt_created = False
    try:
        rc, _out, err = _git(repo_root, ["worktree", "add", str(wt_dir), parked_branch])
        if rc != 0:
            raise RuntimeError(
                f"git worktree add failed for parked branch {parked_branch!r}: {err.strip()}"
            )
        wt_created = True
        for id6, event, actor in turns_to_write:
            outcomes.append(
                record_turn_on_lane(
                    wt_dir,
                    id6,
                    event,
                    actor,
                    main_ref=main_ref,
                )
            )
    finally:
        if wt_created:
            _git(repo_root, ["worktree", "remove", "--force", str(wt_dir)])
        shutil.rmtree(tmp_parent, ignore_errors=True)
        if wt_created:
            _git(repo_root, ["worktree", "prune"])
    return outcomes


def import_turns_for_run(
    repo_root: Path | str,
    run_dir: Path | str,
    *,
    dry_run: bool = False,
    actor_tool: str = "aw_runs_import_turns",
    skip_live_check: bool = False,
) -> TurnImportReport:
    """Idempotently import missing ``op: turn`` events from durable run records after a crash.

    Fail-closed on live or unprobeable ``driver.lock`` unless ``skip_live_check=True``.
    Skips ``adhoc-prompt`` runs cleanly with zero writes. Deduplicates across active lane
    worktrees, parked branches (``aw/parked/<run_id>/<id6>``), and ``main``.
    """
    from agent_workflows import run_dashboard, run_index

    repo_path = Path(repo_root).resolve()
    run_path = Path(run_dir).resolve()

    clean_actor_tool = _clean_opt_str(actor_tool)
    if clean_actor_tool is None:
        raise ValueError("import_turns_for_run requires a non-empty actor_tool")

    # 1. Fail-closed live-run guard.
    if not skip_live_check:
        lock_path = run_path / "driver.lock"
        probe = platform_lock.probe_free(lock_path)
        if probe is not True:
            detail = (
                "held by a live driver process"
                if probe is False
                else "unprobeable on this platform or filesystem"
            )
            raise LiveRunImportRefusedError(
                f"refusing to import turns for {run_path.name}: driver.lock is {detail}",
                run_id=run_path.name,
                lock_path=lock_path,
                probe_result=probe,
            )

    # 2. Load durable state.json and events.jsonl.
    state_path = run_path / "state.json"
    if not state_path.is_file():
        raise FileNotFoundError(f"missing run state.json at {state_path}")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if not isinstance(state, Mapping):
        raise ValueError(f"state.json in {run_path.name} must contain a JSON object")

    run_id = _clean_opt_str(state.get("run_id")) or run_path.name

    # Skip untracked adhoc-prompt runs cleanly with zero writes.
    if is_adhoc_prompt_run(state):
        queue = state.get("queue")
        q_len = (
            len(queue)
            if isinstance(queue, Sequence) and not isinstance(queue, (str, bytes))
            else 0
        )
        return TurnImportReport(
            run_id=run_id,
            imported=0,
            skipped_existing=0,
            skipped_adhoc=max(1, q_len),
            targets=[],
            dry_run=dry_run,
            skipped_reason="adhoc-prompt",
        )

    events = run_index._read_events_for_turn_dispatch(run_path)
    runs_root = run_path.parent

    # Index queue items and attempts by position.
    items_by_pos: dict[int, Mapping[str, Any]] = {}
    attempts_by_pos_att: dict[tuple[int, int], Mapping[str, Any]] = {}
    action_by_pos: dict[int, str] = {}

    raw_queue = state.get("queue")
    if isinstance(raw_queue, Sequence) and not isinstance(raw_queue, (str, bytes)):
        for idx, q_item in enumerate(raw_queue, start=1):
            if not isinstance(q_item, Mapping):
                continue
            pos = _as_int_or_none(q_item.get("position")) or idx
            items_by_pos[pos] = q_item
            act = _clean_opt_str(q_item.get("action"))
            if act:
                action_by_pos[pos] = act.lower()
            raw_atts = q_item.get("attempts")
            if isinstance(raw_atts, Sequence) and not isinstance(
                raw_atts, (str, bytes)
            ):
                for a_idx, att in enumerate(raw_atts, start=1):
                    if not isinstance(att, Mapping):
                        continue
                    att_num = (
                        _as_int_or_none(att.get("number"))
                        or _as_int_or_none(att.get("attempt"))
                        or _as_int_or_none(att.get("attempt_no"))
                        or a_idx
                    )
                    attempts_by_pos_att[(pos, att_num)] = att

    # 3. Discover session files (with 34var-nim29 Prompt 1 deduplication) and any
    # dispatch-only turns whose session file was never created before a crash.
    sessions_dir = run_path / "sessions"
    session_files: list[Path] = []
    if sessions_dir.is_dir():
        session_files = deduplicate_prompt1_sessions(
            sorted(sessions_dir.glob("*.jsonl"), key=lambda p: p.name)
        )

    privacy_ctx = run_index.build_privacy_context(repo_path, runs_root)

    @dataclass
    class _CandidateTurn:
        pos: int
        id6: str
        attempt_no: int
        turn_role: str
        vpre: str | None
        log_suffix: str | None
        session_path: Path | None
        first_epoch: float | None
        sort_label: str

    candidates: list[_CandidateTurn] = []
    seen_session_basenames: set[str] = set()
    seen_pos_att_role_suf: set[tuple[int, int, str, str]] = set()
    prompt1_pairs_seen: set[tuple[int, int]] = set()

    for path in session_files:
        m = run_dashboard._SESSION_NAME_RE.match(path.name)
        if not m:
            continue
        pos = int(m.group("pos"))
        id6 = m.group("id6")
        att_no = int(m.group("att"))
        vpre = m.group("vpre")
        role_suffix = m.group("role")
        if (
            vpre is None
            and role_suffix is not None
            and _PROMPT1_REVIEW_STEP_RE.match(role_suffix)
            and not role_suffix.endswith("-reask")
        ):
            prompt1_pairs_seen.add((pos, att_no))
        is_retry = turn_telemetry.attempt_is_turn_correction_retry(state, pos, att_no)
        role = turn_telemetry.map_turn_role(
            vpre,
            role_suffix,
            action_by_pos.get(pos),
            is_turn_correction_retry=is_retry,
        )
        first_ep, _steps = run_index._parse_session_steps(path, privacy_ctx)
        if first_ep is None:
            raw_ts = _scan_raw_session_timestamps(path)
            if raw_ts:
                first_ep = min(raw_ts, key=lambda pair: pair[1])[1]
        eff_suf = (
            role_suffix
            if role_suffix is not None
            else ("verify" if vpre == "verify" else "")
        )
        candidates.append(
            _CandidateTurn(
                pos=pos,
                id6=id6,
                attempt_no=att_no,
                turn_role=role,
                vpre=vpre,
                log_suffix=role_suffix,
                session_path=path,
                first_epoch=first_ep,
                sort_label=role_suffix or (vpre or ""),
            )
        )
        seen_session_basenames.add(path.name)
        seen_pos_att_role_suf.add((pos, att_no, role, eff_suf.lower()))

    # Include dispatch-recorded turns whose session file does not exist on disk (immediate crash).
    def _maybe_add_dispatch_only(
        pos: int, att_no: int, raw_disp: Mapping[str, Any]
    ) -> None:
        item_map = items_by_pos.get(pos)
        if item_map is None:
            return
        id6 = str(item_map.get("id6") or "").strip()
        if not id6:
            return
        role = _clean_opt_str(raw_disp.get("turn_role"))
        if not role or role.lower() not in turn_telemetry.TURN_ROLES:
            return
        role_low = role.lower()
        lp = str(raw_disp.get("log_path") or raw_disp.get("filename") or "").replace(
            "\\", "/"
        )
        base = lp.rsplit("/", 1)[-1] if lp else ""
        if base and base in seen_session_basenames:
            return
        suf = str(raw_disp.get("log_suffix") or "").strip()
        if not suf and (pos, att_no) in prompt1_pairs_seen:
            return
        if (pos, att_no, role_low, suf.lower()) in seen_pos_att_role_suf:
            return
        started_pair = _parse_utc_timestamp(
            raw_disp.get("started_at") or raw_disp.get("at")
        )
        candidates.append(
            _CandidateTurn(
                pos=pos,
                id6=id6,
                attempt_no=att_no,
                turn_role=role_low,
                vpre="verify" if suf.lower() == "verify" else None,
                log_suffix=suf if suf else None,
                session_path=None,
                first_epoch=started_pair[1] if started_pair else None,
                sort_label=suf,
            )
        )
        if base:
            seen_session_basenames.add(base)
        seen_pos_att_role_suf.add((pos, att_no, role_low, suf.lower()))

    for (pos, att_no), att_map in sorted(attempts_by_pos_att.items()):
        dispatches = att_map.get("turn_dispatches")
        if isinstance(dispatches, Sequence) and not isinstance(
            dispatches, (str, bytes)
        ):
            for raw_disp in dispatches:
                if isinstance(raw_disp, Mapping):
                    _maybe_add_dispatch_only(pos, att_no, raw_disp)

    for ev in events:
        if str(ev.get("event") or ev.get("type") or "").strip() != "turn-dispatched":
            continue
        pos = _as_int_or_none(ev.get("item_position")) or _as_int_or_none(
            ev.get("position")
        )
        att_no = _as_int_or_none(ev.get("attempt")) or _as_int_or_none(
            ev.get("attempt_no")
        )
        if pos is not None and att_no is not None:
            _maybe_add_dispatch_only(pos, att_no, ev)

    if not candidates:
        return TurnImportReport(
            run_id=run_id,
            imported=0,
            skipped_existing=0,
            skipped_adhoc=0,
            targets=[],
            dry_run=dry_run,
        )

    dispatch_entries: list[dict[str, Any]] = []
    for c in candidates:
        eff_suf = (
            c.log_suffix
            if c.log_suffix is not None
            else ("verify" if c.vpre == "verify" else "")
        )
        dispatch_entries.append(
            {
                "item_position": c.pos,
                "attempt": c.attempt_no,
                "turn_role": c.turn_role,
                "log_suffix": eff_suf,
                "vpre": c.vpre,
                "log_path": c.session_path.name if c.session_path is not None else "",
                "filename": c.session_path.name if c.session_path is not None else "",
                "first_epoch": c.first_epoch,
                "sort_label": c.sort_label,
            }
        )

    turn_indices = turn_telemetry.resolve_dispatch_turn_indices(
        dispatch_entries, state=state, events=events
    )

    main_ref = _resolve_main_ref(repo_path)
    imported_count = 0
    skipped_existing = 0
    skipped_adhoc = 0
    skipped_missing_log = 0
    targets_out: list[dict[str, Any]] = []

    # Queue parked-branch writes so each parked branch uses one temporary worktree.
    parked_batches: dict[
        str, list[tuple[str, dict[str, Any], dict[str, str], dict[str, Any]]]
    ] = {}

    ordered_pairs = sorted(
        zip(candidates, turn_indices),
        key=lambda pair: (
            pair[0].pos,
            pair[0].attempt_no,
            pair[0].turn_role,
            pair[1],
        ),
    )

    for cand, turn_index in ordered_pairs:
        item_map = items_by_pos.get(cand.pos) or {
            "position": cand.pos,
            "id6": cand.id6,
            "artifact_type": "ipd",
        }
        if is_adhoc_prompt_item(item_map, state):
            skipped_adhoc += 1
            continue

        # Target id6 is always the queue item's id6 (for production turns, the spec/backlog id6).
        target_id6 = str(item_map.get("id6") or cand.id6).strip()
        if not artifact_core.is_valid_artifact_id(target_id6):
            continue

        att_map = attempts_by_pos_att.get((cand.pos, cand.attempt_no))
        target_kind, active_lane_path, target_branch, extra_refs = (
            _resolve_item_import_target(repo_path, run_id, item_map, att_map)
        )

        # Build the op: turn event using the target's artifact tree when available for plan items.
        artifact_root = active_lane_path if active_lane_path is not None else repo_path
        dispatch_rec = _find_matching_dispatch(
            attempt=att_map,
            events=events,
            item_position=cand.pos,
            attempt_no=cand.attempt_no,
            turn_role=cand.turn_role,
            turn_index=turn_index,
            session_path=cand.session_path,
            log_suffix=cand.log_suffix,
        )
        outcome_str = _infer_turn_outcome_for_import(
            item=item_map,
            attempt=att_map,
            turn_role=cand.turn_role,
            dispatch_rec=dispatch_rec,
        )
        built = build_turn_event(
            repo_root=repo_path,
            run_id=run_id,
            item=item_map,
            attempt=att_map,
            attempt_no=cand.attempt_no,
            turn_role=cand.turn_role,
            turn_index=turn_index,
            driver_tool=clean_actor_tool,
            session_path=cand.session_path,
            state=state,
            events=events,
            runs_root=runs_root,
            log_suffix=cand.log_suffix,
            vpre=cand.vpre,
            outcome=outcome_str,
            artifact_root=artifact_root,
        )
        if built is None:
            skipped_adhoc += 1
            continue
        event, actor = built
        identity = turn_identity_key(event)
        assert identity is not None

        # Cross-branch deduplication across main, active lane, parked branch, and known refs.
        already_exists = log_has_turn_identity(
            repo_path, target_id6, identity, git_ref=None
        )
        if not already_exists and main_ref:
            already_exists = log_has_turn_identity(
                repo_path, target_id6, identity, git_ref=main_ref
            )
        if not already_exists and active_lane_path is not None:
            already_exists = log_has_turn_identity(
                active_lane_path, target_id6, identity, git_ref=None
            )
        if not already_exists and target_kind == "parked" and target_branch is not None:
            already_exists = log_has_turn_identity(
                repo_path, target_id6, identity, git_ref=target_branch
            )
        if not already_exists:
            for ref in extra_refs:
                if log_has_turn_identity(repo_path, target_id6, identity, git_ref=ref):
                    already_exists = True
                    break

        if already_exists:
            skipped_existing += 1
            continue

        # Check target metadata log existence cleanly without creating orphan logs.
        if target_kind == "parked" and target_branch is not None:
            log_exists, _ = _read_log_history(
                repo_path, target_id6, git_ref=target_branch
            )
        elif target_kind == "lane" and active_lane_path is not None:
            log_exists, _ = _read_log_history(
                active_lane_path, target_id6, git_ref=None
            )
        else:
            log_exists, _ = _read_log_history(repo_path, target_id6, git_ref=None)

        if not log_exists:
            skipped_missing_log += 1
            continue

        target_entry: dict[str, Any] = {
            "id6": target_id6,
            "target": target_kind,
            "identity": list(identity),
            "item_position": cand.pos,
            "attempt": cand.attempt_no,
            "turn_role": cand.turn_role,
            "turn_index": turn_index,
            "outcome": event["outcome"],
        }
        if target_branch is not None:
            target_entry["branch"] = target_branch

        if dry_run:
            imported_count += 1
            targets_out.append(target_entry)
            continue

        if target_kind == "parked" and target_branch is not None:
            parked_batches.setdefault(target_branch, []).append(
                (target_id6, event, actor, target_entry)
            )
        elif target_kind == "lane" and active_lane_path is not None:
            res = record_turn_on_lane(
                active_lane_path,
                target_id6,
                event,
                actor,
                main_ref=main_ref,
            )
            if res.recorded:
                imported_count += 1
                if res.commit:
                    target_entry["commit"] = res.commit
                targets_out.append(target_entry)
            elif res.skipped_reason == "duplicate":
                skipped_existing += 1
            elif res.skipped_reason == "missing-log":
                skipped_missing_log += 1
        else:
            res = record_turn_on_main(
                repo_path,
                target_id6,
                event,
                actor,
                holder_label=f"import-turns:{run_id}:{target_id6}",
            )
            if res.recorded:
                imported_count += 1
                if res.commit:
                    target_entry["commit"] = res.commit
                targets_out.append(target_entry)
            elif res.skipped_reason == "duplicate":
                skipped_existing += 1
            elif res.skipped_reason == "missing-log":
                skipped_missing_log += 1

    # Flush parked-branch batches via isolated temporary worktrees.
    for parked_branch, batch in parked_batches.items():
        writes = [(id6, ev, act) for id6, ev, act, _te in batch]
        batch_outcomes = _record_turns_on_parked_branch(
            repo_path, parked_branch, writes, main_ref=main_ref
        )
        for (_id6, _ev, _act, target_entry), res in zip(batch, batch_outcomes):
            if res.recorded:
                imported_count += 1
                if res.commit:
                    target_entry["commit"] = res.commit
                targets_out.append(target_entry)
            elif res.skipped_reason == "duplicate":
                skipped_existing += 1
            elif res.skipped_reason == "missing-log":
                skipped_missing_log += 1

    return TurnImportReport(
        run_id=run_id,
        imported=imported_count,
        skipped_existing=skipped_existing,
        skipped_adhoc=skipped_adhoc,
        targets=targets_out,
        dry_run=dry_run,
        skipped_missing_log=skipped_missing_log,
    )
