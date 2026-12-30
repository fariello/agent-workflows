#!/usr/bin/env python3
"""Canonical turn-telemetry primitives shared across artifact_meta, run_index, turn_recording, and CLI.

Implements specification ``11dih-koc76`` (goals G2 and G3; requirements R-01, R-03, and R-04):

- Closed 16-role ``TURN_ROLES`` registry, strict ``log_suffix`` and item-action mapper
  (:func:`map_turn_role`), ``turn_correction_packet`` retry detection
  (:func:`attempt_is_turn_correction_retry`), and dispatch-order ``turn_index`` resolution
  (:func:`resolve_dispatch_turn_indices`) preserving 0-step turns.
- Standalone ``AW-ITEM: <id>`` marker tracking outside CommonMark fenced code blocks
  (:class:`AwItemTracker`) with optional plan-checklist validation and ``attribution_errors``
  counting, plus exact non-negative per-item split reconciliation
  (:func:`build_turn_items_split`).
- Exact canonical base-10 decimal money formatting (:func:`format_canonical_decimal`,
  :func:`normalize_money_amount`) and strictly offline ``.aw/config/`` ISO 4217 currency
  exchange-rate loading and conversion (:func:`load_currency_exchange_rates`,
  :func:`convert_money_amount`, :func:`sum_money_amounts`).

Stdlib-only at module import time; optional intra-package imports are strictly lazy inside
pricing (:mod:`agent_workflows.run_analytics_pricing`) and config directory resolution
(:func:`agent_workflows.project_context.project_config_dir`) helpers.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence, Set as AbstractSet
from dataclasses import dataclass
import datetime as dt
from decimal import Decimal, InvalidOperation
import json
import math
from pathlib import Path
import re
from typing import Any

__all__ = [
    "TURN_ROLES",
    "REGISTERED_LOG_SUFFIX_PATTERNS",
    "TOKEN_KEYS",
    "VALID_AW_ITEM_ID_RE",
    "ISO_4217_RE",
    "CANONICAL_DECIMAL_RE",
    "CURRENCY_RATES_CONFIG_KEY",
    "ExchangeRate",
    "CurrencyConversionError",
    "is_registered_log_suffix",
    "map_turn_role",
    "attempt_is_turn_correction_retry",
    "resolve_dispatch_turn_indices",
    "AwItemTracker",
    "build_turn_items_split",
    "format_canonical_decimal",
    "normalize_money_amount",
    "load_currency_exchange_rates",
    "convert_money_amount",
    "sum_money_amounts",
]

# Closed 16-member turn_role registry matching specification 11dih-koc76 R-01.
TURN_ROLES: tuple[str, ...] = (
    "execute",
    "verify",
    "correction",
    "carrier-verification",
    "gate-answer",
    "merge-conflict",  # aw: dead-status-token-exempt 89mij-zex34 Turn role enum value in TURN_ROLES, not a terminal status token.
    "defect-reask",
    "questions-reask",
    "nogo-answer-reask",
    "combined-red",
    "spec-anchor",
    "hook-refusal",
    "audit",
    "review",
    "review-step",
    "produce",
)
_TURN_ROLES_SET: frozenset[str] = frozenset(TURN_ROLES)

# Canonical 6-component token key set matching specification 11dih-koc76 R-01 / R-03.
TOKEN_KEYS: tuple[str, ...] = (
    "input",
    "output",
    "cache_read",
    "cache_write",
    "reasoning",
    "total",
)

# Registered runner log_suffix patterns (11dih-koc76 R-01).
_INJECT_SUFFIX_RE = re.compile(r"\Ainject-[1-9][0-9]*\Z", re.ASCII)
_REVIEW_STEP_SUFFIX_RE = re.compile(
    r"\Areview-step-[0-9]+-[a-z0-9][a-z0-9-]*\Z", re.ASCII
)
_REVIEW_ORCH_CORRECTION_RE = re.compile(
    r"\Areview-orchestrator-correction-[1-9][0-9]*\Z", re.ASCII
)
_SET_CORRECTION_RE = re.compile(r"\Aset-correction-[1-9][0-9]*\Z", re.ASCII)
_CONFORMANCE_CORRECTION_RE = re.compile(
    r"\Aconformance-correction-[1-9][0-9]*\Z", re.ASCII
)

REGISTERED_LOG_SUFFIX_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\A\Z", re.ASCII),
    re.compile(r"\Averify\Z", re.ASCII),
    re.compile(r"\Aaudit\Z", re.ASCII),
    re.compile(r"\Afresh-session\Z", re.ASCII),
    _INJECT_SUFFIX_RE,
    _REVIEW_STEP_SUFFIX_RE,
    _REVIEW_ORCH_CORRECTION_RE,
    _SET_CORRECTION_RE,
    _CONFORMANCE_CORRECTION_RE,
    re.compile(r"\Aquestions-reask\Z", re.ASCII),
    re.compile(r"\Anogo-answer-reask\Z", re.ASCII),
    re.compile(r"\Adefect-reask\Z", re.ASCII),
    re.compile(r"\Agate-answer\Z", re.ASCII),
    re.compile(
        r"\Amerge-conflict\Z", re.ASCII
    ),  # aw: dead-status-token-exempt 89mij-zex34 Registered turn log_suffix pattern, not a terminal status token.
    re.compile(r"\Acombined-red\Z", re.ASCII),
    re.compile(r"\Acarrier-verification\Z", re.ASCII),
    re.compile(r"\Aspec-anchor\Z", re.ASCII),
    re.compile(r"\Ahook-refusal\Z", re.ASCII),
)

_NATURAL_NUM_SPLIT_RE = re.compile(r"(\d+)")

# AW-ITEM marker and CommonMark fenced code block patterns (11dih-koc76 R-03).
_AW_ITEM_LINE_RE = re.compile(r"\A[ \t]*AW-ITEM:[ \t]*(.*?)[ \t]*\Z")
VALID_AW_ITEM_ID_RE = re.compile(r"\A[EV]-\d+[a-z]?\Z", re.ASCII)
_FENCE_LINE_RE = re.compile(r"\A[ \t]*(`{3,}|~{3,})(.*)\Z")

# Currency and canonical decimal patterns (11dih-koc76 R-04).
ISO_4217_RE = re.compile(r"\A[A-Z]{3}\Z", re.ASCII)
CANONICAL_DECIMAL_RE = re.compile(r"\A(0|[1-9][0-9]*)(\.[0-9]*[1-9])?\Z", re.ASCII)
_EXCHANGE_PAIR_RE = re.compile(r"\A([A-Z]{3})->([A-Z]{3})\Z", re.ASCII)
_PLAIN_DECIMAL_STRING_RE = re.compile(r"\A[0-9]+(?:\.[0-9]+)?\Z", re.ASCII)
_ISO_DATE_RE = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z", re.ASCII)

CURRENCY_RATES_CONFIG_KEY: str = "currency_exchange_rates"


class CurrencyConversionError(ValueError):
    """Raised when offline exchange-rate config is malformed or a required conversion cannot run."""


@dataclass(frozen=True)
class ExchangeRate:
    """Validated offline exchange rate loaded from ``.aw/config/``."""

    from_currency: str
    to_currency: str
    rate: str
    source: str
    date: str

    @property
    def pair(self) -> str:
        return f"{self.from_currency}->{self.to_currency}"

    @property
    def rate_decimal(self) -> Decimal:
        return Decimal(self.rate)

    def to_dict(self) -> dict[str, str]:
        return {
            "from_currency": self.from_currency,
            "to_currency": self.to_currency,
            "rate": self.rate,
            "source": self.source,
            "date": self.date,
        }


# --- E-01: Turn roles, suffix mapping, retry detection, dispatch-order turn_index ----------------


def is_registered_log_suffix(suffix: str | None) -> bool:
    """Return True iff *suffix* is ``None``, ``""``, or matches ``REGISTERED_LOG_SUFFIX_PATTERNS``."""
    if suffix is None:
        return True
    if not isinstance(suffix, str):
        return False
    return any(
        pattern.match(suffix) is not None for pattern in REGISTERED_LOG_SUFFIX_PATTERNS
    )


def _primary_role_for_action(
    item_action: str | None, *, is_turn_correction_retry: bool = False
) -> str:
    if is_turn_correction_retry:
        return "correction"
    act = (item_action or "").strip().lower()
    if act == "validate":
        return "audit"
    if act in ("plan", "graduate"):
        return "produce"
    if act in ("execute", "review", "produce", "audit", "verify", "correction"):
        return act
    return "execute"


def map_turn_role(
    vpre: str | None,
    role_suffix: str | None,
    item_action: str | None,
    *,
    is_turn_correction_retry: bool = False,
    strict_suffix: bool = False,
) -> str:
    """Deterministically map turn prefix, ``log_suffix``, and item action to ``TURN_ROLES``.

    Precedence (specification ``11dih-koc76 R-01``):

    1. When ``strict_suffix=True``, raise :class:`ValueError` if ``role_suffix`` is not
       registered in :data:`REGISTERED_LOG_SUFFIX_PATTERNS`.
    2. Explicit non-primary prefixes/suffixes always keep their own role even when
       ``is_turn_correction_retry=True`` (for example, a ``verify`` turn on a correction retry
       attempt remains ``"verify"``).
    3. Primary turns (``vpre is None`` with ``role_suffix`` absent/``""``, Kiro
       ``"fresh-session"``, or mid-run operator prompt injection ``"inject-<N>"``) map to
       ``"correction"`` when ``is_turn_correction_retry=True``, else to the item's primary
       action role (``"validate" -> "audit"``, ``"plan"``/``"graduate" -> "produce"``).
    """
    if strict_suffix and not is_registered_log_suffix(role_suffix):
        raise ValueError(f"unregistered turn log_suffix: {role_suffix!r}")

    vpre_norm = (vpre or "").strip().lower()
    suffix_norm = (role_suffix or "").strip().lower()

    if vpre_norm == "verify" or suffix_norm == "verify":
        return "verify"

    # Primary turns (unsuffixed main turn, Kiro fresh-session retry, mid-run inject-<N>).
    if (
        not suffix_norm
        or suffix_norm == "fresh-session"
        or _INJECT_SUFFIX_RE.match(suffix_norm) is not None
    ):
        return _primary_role_for_action(
            item_action, is_turn_correction_retry=is_turn_correction_retry
        )

    # Explicit non-primary suffixes always keep their own role regardless of retry state.
    if _REVIEW_STEP_SUFFIX_RE.match(suffix_norm) is not None or suffix_norm.startswith(
        "review-step-"
    ):
        return "review-step"

    if (
        _REVIEW_ORCH_CORRECTION_RE.match(suffix_norm) is not None
        or _SET_CORRECTION_RE.match(suffix_norm) is not None
        or _CONFORMANCE_CORRECTION_RE.match(suffix_norm) is not None
    ):
        return "correction"

    if suffix_norm == "questions-reask":
        return "questions-reask"
    if suffix_norm == "nogo-answer-reask":
        return "nogo-answer-reask"
    if suffix_norm == "defect-reask":
        return "defect-reask"
    if suffix_norm == "gate-answer":
        return "gate-answer"
    if (
        suffix_norm == "merge-conflict"
    ):  # aw: dead-status-token-exempt 89mij-zex34 Turn role value 'merge-conflict', not a terminal status token.
        return "merge-conflict"
    if suffix_norm == "combined-red":
        return "combined-red"
    if suffix_norm == "carrier-verification":
        return "carrier-verification"
    if suffix_norm == "spec-anchor":
        return "spec-anchor"
    if suffix_norm == "hook-refusal":
        return "hook-refusal"
    if suffix_norm == "audit":
        return "audit"

    # Non-strict legacy prefix fallbacks for pre-existing session logs.
    if suffix_norm in _TURN_ROLES_SET:
        return suffix_norm
    if (
        suffix_norm.startswith("correction-")
        or suffix_norm.endswith("-correction")
        or "correction" in suffix_norm
    ):
        return "correction"
    if suffix_norm.startswith("nogo-answer-reask"):
        return "nogo-answer-reask"
    if suffix_norm.startswith("questions-reask"):
        return "questions-reask"
    if suffix_norm.startswith("defect-reask"):
        return "defect-reask"
    if suffix_norm.startswith("gate-answer"):
        return "gate-answer"
    if suffix_norm.startswith(
        "merge-conflict"
    ):  # aw: dead-status-token-exempt 89mij-zex34 Turn role prefix 'merge-conflict', not a terminal status token.
        return "merge-conflict"
    if suffix_norm.startswith("combined-red"):
        return "combined-red"
    if suffix_norm.startswith("carrier-verification"):
        return "carrier-verification"
    if suffix_norm.startswith("spec-anchor"):
        return "spec-anchor"
    if suffix_norm.startswith("hook-refusal"):
        return "hook-refusal"
    if suffix_norm.startswith("verify"):
        return "verify"
    if suffix_norm.startswith("audit"):
        return "audit"
    if suffix_norm.startswith("review"):
        return "review"
    if suffix_norm.startswith("produce"):
        return "produce"

    return _primary_role_for_action(
        item_action, is_turn_correction_retry=is_turn_correction_retry
    )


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


def _as_nonneg_int_or_none(value: Any) -> int | None:
    parsed = _as_int_or_none(value)
    if parsed is None or parsed < 0:
        return None
    return parsed


def _parse_epoch_or_none(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        if math.isnan(num) or math.isinf(num):
            return None
        # Millisecond timestamps (e.g. OpenCode) vs seconds.
        if num > 1e11:
            return num / 1000.0
        return num
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            num = float(text)
            if not (math.isnan(num) or math.isinf(num)):
                return num / 1000.0 if num > 1e11 else num
        except ValueError:
            pass
        try:
            parsed = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.timestamp()
    return None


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


def attempt_is_turn_correction_retry(
    state: Mapping[str, Any] | None,
    item_position: int,
    attempt_no: int,
) -> bool:
    """Return True iff *attempt_no* is an unsuffixed ``turn_correction_packet`` retry.

    Detected from the immediately preceding attempt (``attempt_no - 1``) carrying a truthy
    ``turn_correction`` record on the queue item at *item_position* in ``state.json``.
    """
    if not isinstance(state, Mapping) or attempt_no <= 1:
        return False
    queue = state.get("queue")
    if not isinstance(queue, Sequence) or isinstance(queue, (str, bytes)):
        return False

    target_item: Mapping[str, Any] | None = None
    for idx, item in enumerate(queue, start=1):
        if not isinstance(item, Mapping):
            continue
        pos = _as_int_or_none(item.get("position"))
        if pos is None:
            pos = idx
        if pos == item_position:
            target_item = item
            break

    if target_item is None:
        return False

    attempts = target_item.get("attempts")
    if not isinstance(attempts, Sequence) or isinstance(attempts, (str, bytes)):
        return False

    prior_no = attempt_no - 1
    for idx, att in enumerate(attempts, start=1):
        if not isinstance(att, Mapping):
            continue
        att_num = (
            _as_int_or_none(att.get("number"))
            or _as_int_or_none(att.get("attempt"))
            or _as_int_or_none(att.get("attempt_no"))
            or idx
        )
        if att_num == prior_no:
            tc = att.get("turn_correction")
            return bool(tc)
    return False


@dataclass(frozen=True)
class _DispatchRecord:
    item_position: int
    attempt: int
    turn_role: str
    turn_index: int | None
    dispatch_ordinal: int | None
    log_suffix: str
    log_basename: str
    started_epoch: float | None
    seq_order: int


def _basename_or_empty(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    # Handle both POSIX and Windows separators safely.
    text = text.replace("\\", "/")
    return text.rsplit("/", 1)[-1]


def _extract_state_dispatches(
    state: Mapping[str, Any] | None,
) -> dict[tuple[int, int, str], list[_DispatchRecord]]:
    out: dict[tuple[int, int, str], list[_DispatchRecord]] = {}
    if not isinstance(state, Mapping):
        return out
    queue = state.get("queue")
    if not isinstance(queue, Sequence) or isinstance(queue, (str, bytes)):
        return out

    seq = 0
    for q_idx, item in enumerate(queue, start=1):
        if not isinstance(item, Mapping):
            continue
        item_pos = _as_int_or_none(item.get("position"))
        if item_pos is None:
            item_pos = q_idx
        attempts = item.get("attempts")
        if not isinstance(attempts, Sequence) or isinstance(attempts, (str, bytes)):
            continue
        for a_idx, att in enumerate(attempts, start=1):
            if not isinstance(att, Mapping):
                continue
            att_no = (
                _as_int_or_none(att.get("number"))
                or _as_int_or_none(att.get("attempt"))
                or _as_int_or_none(att.get("attempt_no"))
                or a_idx
            )
            dispatches = att.get("turn_dispatches")
            if not isinstance(dispatches, Sequence) or isinstance(
                dispatches, (str, bytes)
            ):
                continue
            for raw in dispatches:
                if not isinstance(raw, Mapping):
                    continue
                seq += 1
                d_pos = _as_int_or_none(raw.get("item_position"))
                if d_pos is None:
                    d_pos = _as_int_or_none(raw.get("position"))
                if d_pos is None:
                    d_pos = item_pos
                d_att = (
                    _as_int_or_none(raw.get("attempt"))
                    or _as_int_or_none(raw.get("attempt_no"))
                    or att_no
                )
                role = str(raw.get("turn_role") or "").strip().lower()
                if not role:
                    continue
                raw_tidx = _as_int_or_none(raw.get("turn_index"))
                tidx = raw_tidx if (raw_tidx is not None and raw_tidx >= 1) else None
                d_ord = _as_int_or_none(raw.get("dispatch_ordinal"))
                suffix = str(raw.get("log_suffix") or "").strip().lower()
                basename = _basename_or_empty(
                    raw.get("log_path") or raw.get("filename") or raw.get("path")
                )
                started_ep = _parse_epoch_or_none(
                    raw.get("started_at") or raw.get("at")
                )
                out.setdefault((d_pos, d_att, role), []).append(
                    _DispatchRecord(
                        item_position=d_pos,
                        attempt=d_att,
                        turn_role=role,
                        turn_index=tidx,
                        dispatch_ordinal=d_ord,
                        log_suffix=suffix,
                        log_basename=basename,
                        started_epoch=started_ep,
                        seq_order=seq,
                    )
                )
    return out


def _extract_event_dispatches(
    events: Sequence[Mapping[str, Any]] | None,
) -> dict[tuple[int, int, str], list[_DispatchRecord]]:
    out: dict[tuple[int, int, str], list[_DispatchRecord]] = {}
    if not events:
        return out

    seq = 0
    for ev in events:
        if not isinstance(ev, Mapping):
            continue
        ev_kind = str(ev.get("event") or ev.get("type") or ev.get("kind") or "").strip()
        if ev_kind != "turn-dispatched":
            continue
        seq += 1
        d_pos = _as_int_or_none(ev.get("item_position"))
        if d_pos is None:
            d_pos = _as_int_or_none(ev.get("position"))
        d_att = _as_int_or_none(ev.get("attempt"))
        if d_att is None:
            d_att = _as_int_or_none(ev.get("attempt_no"))
        role = str(ev.get("turn_role") or "").strip().lower()
        if d_pos is None or d_att is None or not role:
            continue
        raw_tidx = _as_int_or_none(ev.get("turn_index"))
        tidx = raw_tidx if (raw_tidx is not None and raw_tidx >= 1) else None
        d_ord = _as_int_or_none(ev.get("dispatch_ordinal"))
        suffix = str(ev.get("log_suffix") or "").strip().lower()
        basename = _basename_or_empty(
            ev.get("log_path") or ev.get("filename") or ev.get("path")
        )
        started_ep = _parse_epoch_or_none(ev.get("started_at") or ev.get("at"))
        out.setdefault((d_pos, d_att, role), []).append(
            _DispatchRecord(
                item_position=d_pos,
                attempt=d_att,
                turn_role=role,
                turn_index=tidx,
                dispatch_ordinal=d_ord,
                log_suffix=suffix,
                log_basename=basename,
                started_epoch=started_ep,
                seq_order=seq,
            )
        )
    return out


def _assign_dispatch_ordinals(
    records: Sequence[_DispatchRecord],
) -> list[tuple[_DispatchRecord, int]]:
    ordered = sorted(
        records,
        key=lambda r: (
            0 if r.dispatch_ordinal is not None else 1,
            r.dispatch_ordinal if r.dispatch_ordinal is not None else 0,
            0 if r.started_epoch is not None else 1,
            r.started_epoch if r.started_epoch is not None else 0.0,
            r.seq_order,
        ),
    )
    used: set[int] = set()
    assigned: list[tuple[_DispatchRecord, int]] = []
    next_ordinal = 1
    for rec in ordered:
        if rec.turn_index is not None and rec.turn_index not in used:
            idx = rec.turn_index
        else:
            while next_ordinal in used:
                next_ordinal += 1
            idx = next_ordinal
        used.add(idx)
        if idx >= next_ordinal:
            next_ordinal = idx + 1
        assigned.append((rec, idx))
    return assigned


def resolve_dispatch_turn_indices(
    entries: Sequence[Mapping[str, Any]],
    *,
    state: Mapping[str, Any] | None = None,
    events: Sequence[Mapping[str, Any]] | None = None,
) -> list[int]:
    """Assign 1-based dispatch-order ``turn_index`` per ``(item_position, attempt, turn_role)``.

    Authority precedence:
    1. Durable ``turn_dispatches`` on the attempt in ``state.json``.
    2. Durable ``turn-dispatched`` records in ``events.jsonl``.
    3. Deterministic legacy fallback (earliest timestamp when all entries in the group carry a
       timestamp, otherwise natural-sort order of ``sort_label`` and filename) while retaining
       0-step turns in ordinal counting so ``turns`` and ``turn_steps`` never mis-align.

    Returns a ``list[int]`` parallel to *entries* without mutating the input sequence.
    """
    if not entries:
        return []

    state_dispatches = _extract_state_dispatches(state)
    event_dispatches = _extract_event_dispatches(events)

    # Group input entries by (item_position, attempt, turn_role) preserving original index.
    groups: dict[tuple[int, int, str], list[tuple[int, Mapping[str, Any]]]] = {}
    for orig_idx, entry in enumerate(entries):
        pos = _as_int_or_none(entry.get("item_position"))
        if pos is None:
            pos = _as_int_or_none(entry.get("position"))
        if pos is None:
            pos = 0
        att = _as_int_or_none(entry.get("attempt"))
        if att is None:
            att = _as_int_or_none(entry.get("attempt_no"))
        if att is None:
            att = 1
        role = str(entry.get("turn_role") or "").strip().lower()
        groups.setdefault((pos, att, role), []).append((orig_idx, entry))

    results: list[int] = [0] * len(entries)

    for group_key, group_items in groups.items():
        # Choose dispatch authority for this group: state.json first, then events.jsonl.
        raw_dispatches = state_dispatches.get(group_key) or event_dispatches.get(
            group_key
        )
        used_indices: set[int] = set()
        unmatched: list[tuple[int, Mapping[str, Any]]] = []

        if raw_dispatches:
            dispatch_slots = _assign_dispatch_ordinals(raw_dispatches)
            consumed: list[bool] = [False] * len(dispatch_slots)

            # Reserve all dispatch indices so unmatched entries never steal a slot belonging
            # to a crashed/missing-file dispatch recorded in state.json or events.jsonl.
            for _rec, d_idx in dispatch_slots:
                used_indices.add(d_idx)

            # Pass 1: exact basename match.
            pending_after_p1: list[tuple[int, Mapping[str, Any]]] = []
            for orig_idx, entry in group_items:
                e_base = _basename_or_empty(
                    entry.get("log_path")
                    or entry.get("filename")
                    or entry.get("path")
                    or entry.get("name")
                )
                matched_slot: int | None = None
                if e_base:
                    for s_i, (rec, _d_idx) in enumerate(dispatch_slots):
                        if (
                            not consumed[s_i]
                            and rec.log_basename
                            and rec.log_basename == e_base
                        ):
                            matched_slot = s_i
                            break
                if matched_slot is not None:
                    consumed[matched_slot] = True
                    results[orig_idx] = dispatch_slots[matched_slot][1]
                else:
                    pending_after_p1.append((orig_idx, entry))

            # Pass 2: normalized log_suffix match (with vpre == "verify" normalized to "verify").
            pending_after_p2: list[tuple[int, Mapping[str, Any]]] = []
            for orig_idx, entry in pending_after_p1:
                raw_suf = entry.get("log_suffix")
                if raw_suf is None:
                    raw_suf = entry.get("role_suffix")
                e_suf = str(raw_suf or "").strip().lower()
                if (
                    not e_suf
                    and str(entry.get("vpre") or "").strip().lower() == "verify"
                ):
                    e_suf = "verify"
                matched_slot = None
                for s_i, (rec, _d_idx) in enumerate(dispatch_slots):
                    if not consumed[s_i] and rec.log_suffix == e_suf:
                        matched_slot = s_i
                        break
                if matched_slot is not None:
                    consumed[matched_slot] = True
                    results[orig_idx] = dispatch_slots[matched_slot][1]
                else:
                    pending_after_p2.append((orig_idx, entry))

            # Pass 3: if an unmatched entry has a review-step-01-* suffix and an unconsumed
            # dispatch recorded "" for Prompt 1, match in slot order; otherwise leave unmatched.
            for orig_idx, entry in pending_after_p2:
                raw_suf = entry.get("log_suffix")
                if raw_suf is None:
                    raw_suf = entry.get("role_suffix")
                e_suf = str(raw_suf or "").strip().lower()
                matched_slot = None
                if e_suf.startswith("review-step-01-") or e_suf.startswith(
                    "review-step-1-"
                ):
                    for s_i, (rec, _d_idx) in enumerate(dispatch_slots):
                        if not consumed[s_i] and rec.log_suffix == "":
                            matched_slot = s_i
                            break
                if matched_slot is not None:
                    consumed[matched_slot] = True
                    results[orig_idx] = dispatch_slots[matched_slot][1]
                else:
                    unmatched.append((orig_idx, entry))
        else:
            unmatched = list(group_items)

        if unmatched:
            prepared: list[
                tuple[
                    int,
                    float | None,
                    tuple[tuple[int, int | str], ...],
                    tuple[tuple[int, int | str], ...],
                ]
            ] = []
            for orig_idx, entry in unmatched:
                ep = _parse_epoch_or_none(entry.get("first_epoch"))
                if ep is None:
                    ep = _parse_epoch_or_none(entry.get("started_at"))
                raw_label = entry.get("sort_label")
                if raw_label is None:
                    raw_suf = entry.get("log_suffix")
                    if raw_suf is None:
                        raw_suf = entry.get("role_suffix")
                    raw_label = raw_suf or entry.get("vpre") or ""
                label_key = _natural_sort_key(str(raw_label))
                fname = _basename_or_empty(
                    entry.get("log_path")
                    or entry.get("filename")
                    or entry.get("path")
                    or entry.get("name")
                )
                fname_key = _natural_sort_key(fname)
                prepared.append((orig_idx, ep, label_key, fname_key))

            all_have_epoch = all(item[1] is not None for item in prepared)
            if all_have_epoch:
                prepared.sort(
                    key=lambda item: (
                        item[1] if item[1] is not None else 0.0,
                        item[2],
                        item[3],
                        item[0],
                    )
                )
            else:
                prepared.sort(
                    key=lambda item: (
                        item[2],
                        item[3],
                        0 if item[1] is not None else 1,
                        item[1] if item[1] is not None else 0.0,
                        item[0],
                    )
                )

            next_idx = (max(used_indices) + 1) if used_indices else 1
            for orig_idx, _ep, _lk, _fk in prepared:
                while next_idx in used_indices:
                    next_idx += 1
                results[orig_idx] = next_idx
                used_indices.add(next_idx)
                next_idx += 1

    return results


# --- E-02: AW-ITEM marker tracking and per-item split aggregation --------------------------------


class AwItemTracker:
    """Track active ``AW-ITEM: <E-nn|V-nn>`` lines outside CommonMark fenced code blocks.

    When ``known_item_ids`` is supplied (e.g. a plan's checklist IDs), any ``AW-ITEM:`` line
    naming an ID absent from ``known_item_ids`` or syntactically invalid routes subsequent steps
    to ``"unattributed"`` and increments ``attribution_errors`` once per bad marker.
    Never collides with final-line ``AW-REVIEW: AGAIN|DONE`` or ``AW-TIER:`` markers.
    """

    def __init__(
        self,
        known_item_ids: AbstractSet[str] | Iterable[str] | None = None,
    ) -> None:
        self.active_item_id: str = "unattributed"
        self.known_item_ids: frozenset[str] | None = (
            frozenset(str(x).strip() for x in known_item_ids)
            if known_item_ids is not None
            else None
        )
        self.attribution_errors: int = 0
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
                    # CommonMark: backtick fence info strings cannot contain backticks.
                    if marker[0] == "`" and "`" in rest:
                        pass
                    else:
                        self._in_fence = True
                        self._fence_char = marker[0]
                        self._fence_len = len(marker)
                        continue
                elif (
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
                valid_syntax = VALID_AW_ITEM_ID_RE.match(token) is not None
                if self.known_item_ids is not None:
                    if valid_syntax and token in self.known_item_ids:
                        self.active_item_id = token
                    else:
                        self.active_item_id = "unattributed"
                        self.attribution_errors += 1
                else:
                    if valid_syntax:
                        self.active_item_id = token
                    else:
                        self.active_item_id = "unattributed"
        if not keep_fence:
            self.reset_fence()


def _step_token_value(step: Mapping[str, Any], key: str) -> int | None:
    nested = step.get("tokens")
    if isinstance(nested, Mapping) and key in nested:
        return _as_nonneg_int_or_none(nested.get(key))
    return _as_nonneg_int_or_none(step.get(f"tokens_{key}"))


def _step_wall_decimal(step: Mapping[str, Any]) -> Decimal | None:
    raw = step.get("duration_seconds")
    if raw is None:
        raw = step.get("wall_seconds")
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, Decimal):
        if raw.is_nan() or raw.is_infinite() or raw < 0:
            return None
        return raw
    if isinstance(raw, (int, float)):
        num = float(raw)
        if math.isnan(num) or math.isinf(num) or num < 0:
            return None
        return Decimal(repr(num))
    try:
        dec = Decimal(str(raw).strip())
    except InvalidOperation:
        return None
    if dec.is_nan() or dec.is_infinite() or dec < 0:
        return None
    return dec


def _step_recorded_cost_decimal(
    step: Mapping[str, Any], expected_currency: str
) -> Decimal | None:
    cost_obj = step.get("cost")
    if isinstance(cost_obj, Mapping):
        raw_amt = cost_obj.get("amount")
        raw_cur = cost_obj.get("currency")
        if raw_amt is None:
            return None
        cur = str(raw_cur or expected_currency).strip().upper()
        if cur != expected_currency:
            return None
        amt_str = format_canonical_decimal(raw_amt)
        return Decimal(amt_str) if amt_str is not None else None
    if cost_obj is not None and not isinstance(cost_obj, bool):
        amt_str = format_canonical_decimal(cost_obj)
        return Decimal(amt_str) if amt_str is not None else None

    raw_amt = step.get("cost_amount")
    if raw_amt is None:
        return None
    raw_cur = step.get("cost_currency")
    cur = str(raw_cur or expected_currency).strip().upper()
    if cur != expected_currency:
        return None
    amt_str = format_canonical_decimal(raw_amt)
    return Decimal(amt_str) if amt_str is not None else None


def _reconcile_nonneg_ints(
    raw_by_item: Mapping[str, int],
    turn_total: int,
) -> tuple[dict[str, int], bool]:
    """Reconcile per-item non-negative integer counts to *turn_total*.

    Returns ``(reconciled_by_item, needs_unattributed)``. Guarantees every item value is
    non-negative and sums strictly to *turn_total*.
    """
    attributed_sum = sum(v for iid, v in raw_by_item.items() if iid != "unattributed")
    unattr_raw = raw_by_item.get("unattributed", 0)
    residual = turn_total - (attributed_sum + unattr_raw)
    if unattr_raw + residual >= 0:
        out = {iid: v for iid, v in raw_by_item.items() if iid != "unattributed"}
        unattr_final = unattr_raw + residual
        needs_unattr = ("unattributed" in raw_by_item) or (unattr_final > 0)
        if needs_unattr:
            out["unattributed"] = unattr_final
        return out, needs_unattr

    # Attributed items alone exceeded turn_total: never emit negative unattributed.
    out = {iid: 0 for iid in raw_by_item if iid != "unattributed"}
    out["unattributed"] = turn_total
    return out, True


def _reconcile_nonneg_decimals(
    raw_by_item: Mapping[str, Decimal],
    turn_total: Decimal,
) -> tuple[dict[str, Decimal], bool]:
    """Reconcile per-item non-negative exact Decimals to *turn_total*.

    Returns ``(reconciled_by_item, needs_unattributed)``. Guarantees every item value is
    ``>= 0`` and sums strictly to *turn_total*.
    """
    attributed_sum = sum(
        (v for iid, v in raw_by_item.items() if iid != "unattributed"),
        Decimal(0),
    )
    unattr_raw = raw_by_item.get("unattributed", Decimal(0))
    residual = turn_total - (attributed_sum + unattr_raw)
    if unattr_raw + residual >= Decimal(0):
        out = {iid: v for iid, v in raw_by_item.items() if iid != "unattributed"}
        unattr_final = unattr_raw + residual
        needs_unattr = ("unattributed" in raw_by_item) or (unattr_final > Decimal(0))
        if needs_unattr:
            out["unattributed"] = unattr_final
        return out, needs_unattr

    out = {iid: Decimal(0) for iid in raw_by_item if iid != "unattributed"}
    out["unattributed"] = turn_total
    return out, True


def build_turn_items_split(
    steps: Sequence[Mapping[str, Any]],
    *,
    turn_tokens: Mapping[str, Any] | None = None,
    turn_wall_seconds: float | int | None = None,
    turn_cost: Mapping[str, Any] | None = None,
    cost_source: str | None = None,
    price_schedule: Any | None = None,
    model: str | None = None,
    provider: str | None = None,
    started_at: str | None = None,
    known_item_ids: AbstractSet[str] | Iterable[str] | None = None,
    attribution_errors: int | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Aggregate per-step telemetry into exact non-negative per-item splits.

    Returns ``(items, attribution_errors)`` conforming to specification ``11dih-koc76 R-03``:
    - A 0-step turn emits a single ``"unattributed"`` row with ``step_count: 0``.
    - Unreported token components (including ``tokens.total``) are omitted rather than ``0``.
    - Reported token components, ``wall_seconds``, and exact decimal ``cost`` stay non-negative
      and sum exactly to the turn totals across ``items`` (absorbing residuals into
      ``"unattributed"`` or charging that metric's turn total to ``"unattributed"`` with ``0`` on
      attributed items if attributed items alone exceed the turn total).
    - When ``cost_source == "priced"``, per-item costs sum per-step priced values via a lazy
      import of :mod:`agent_workflows.run_analytics_pricing` (or charge full turn cost to
      ``"unattributed"`` when per-step tokens are unavailable).
    """
    known_set: frozenset[str] | None = (
        frozenset(str(x).strip() for x in known_item_ids)
        if known_item_ids is not None
        else None
    )

    # Validate optional turn-level wall_seconds and cost upfront.
    turn_wall_dec: Decimal | None = None
    if turn_wall_seconds is not None:
        if isinstance(turn_wall_seconds, bool) or not isinstance(
            turn_wall_seconds, (int, float, Decimal)
        ):
            raise ValueError(f"invalid turn_wall_seconds: {turn_wall_seconds!r}")
        wall_f = float(turn_wall_seconds)
        if math.isnan(wall_f) or math.isinf(wall_f) or wall_f < 0:
            raise ValueError(f"invalid turn_wall_seconds: {turn_wall_seconds!r}")
        turn_wall_dec = (
            turn_wall_seconds
            if isinstance(turn_wall_seconds, Decimal)
            else Decimal(repr(wall_f))
        )

    norm_turn_cost: dict[str, str] | None = None
    turn_cost_dec: Decimal | None = None
    if turn_cost is not None:
        if not isinstance(turn_cost, Mapping):
            raise ValueError(
                f"turn_cost must be a mapping, got {type(turn_cost).__name__}"
            )
        norm_turn_cost = normalize_money_amount(
            turn_cost.get("amount"), str(turn_cost.get("currency") or "")
        )
        turn_cost_dec = Decimal(norm_turn_cost["amount"])

    # Resolve reported turn-level token components.
    reported_turn_tokens: dict[str, int] = {}
    if turn_tokens is not None:
        for key in TOKEN_KEYS:
            val = _as_nonneg_int_or_none(turn_tokens.get(key))
            if val is not None:
                reported_turn_tokens[key] = val
    elif steps:
        for key in TOKEN_KEYS:
            present_vals = [
                v for s in steps if (v := _step_token_value(s, key)) is not None
            ]
            if present_vals:
                reported_turn_tokens[key] = sum(present_vals)

    # 0-step turn: single "unattributed" row with step_count: 0.
    if not steps:
        err_count = int(attribution_errors) if attribution_errors is not None else 0
        row: dict[str, Any] = {"item_id": "unattributed", "step_count": 0}
        if reported_turn_tokens:
            row["tokens"] = dict(reported_turn_tokens)
        if turn_wall_dec is not None:
            row["wall_seconds"] = float(turn_wall_dec)
        if norm_turn_cost is not None:
            row["cost"] = dict(norm_turn_cost)
        return [row], err_count

    # Classify each step's effective item_id and count unknown-ID transitions if needed.
    step_counts: dict[str, int] = {}
    item_order: list[str] = []
    effective_ids: list[str] = []
    inferred_errors = 0
    prev_raw_id: str | None = None

    for step in steps:
        raw_val = step.get("item_id")
        raw_id = str(raw_val).strip() if isinstance(raw_val, str) else ""
        if not raw_id or raw_id == "unattributed":
            eff_id = "unattributed"
            prev_raw_id = raw_id or "unattributed"
        else:
            valid_syntax = VALID_AW_ITEM_ID_RE.match(raw_id) is not None
            is_known = valid_syntax and (known_set is None or raw_id in known_set)
            if is_known:
                eff_id = raw_id
            else:
                eff_id = "unattributed"
                if raw_id != prev_raw_id:
                    inferred_errors += 1
            prev_raw_id = raw_id

        effective_ids.append(eff_id)
        if eff_id not in step_counts:
            step_counts[eff_id] = 0
            item_order.append(eff_id)
        step_counts[eff_id] += 1

    final_errors = (
        int(attribution_errors) if attribution_errors is not None else inferred_errors
    )

    needs_unattributed = "unattributed" in step_counts

    # Reconcile reported token components.
    reconciled_tokens: dict[str, dict[str, int]] = {}
    for key, turn_total in reported_turn_tokens.items():
        raw_tok: dict[str, int] = {iid: 0 for iid in item_order}
        for step, eff_id in zip(steps, effective_ids):
            v = _step_token_value(step, key)
            if v is not None:
                raw_tok[eff_id] = raw_tok.get(eff_id, 0) + v
        rec_tok, need_u = _reconcile_nonneg_ints(raw_tok, turn_total)
        reconciled_tokens[key] = rec_tok
        needs_unattributed = needs_unattributed or need_u

    # Reconcile wall_seconds when reported at turn level.
    reconciled_wall: dict[str, Decimal] | None = None
    if turn_wall_dec is not None:
        raw_wall: dict[str, Decimal] = {iid: Decimal(0) for iid in item_order}
        for step, eff_id in zip(steps, effective_ids):
            w = _step_wall_decimal(step)
            if w is not None:
                raw_wall[eff_id] = raw_wall.get(eff_id, Decimal(0)) + w
        reconciled_wall, need_u = _reconcile_nonneg_decimals(raw_wall, turn_wall_dec)
        needs_unattributed = needs_unattributed or need_u

    # Reconcile cost when reported at turn level.
    reconciled_cost: dict[str, Decimal] | None = None
    if norm_turn_cost is not None and turn_cost_dec is not None:
        turn_currency = norm_turn_cost["currency"]
        raw_cost: dict[str, Decimal] = {iid: Decimal(0) for iid in item_order}
        if cost_source == "priced":
            from agent_workflows import run_analytics_pricing

            schedule = (
                price_schedule
                if price_schedule is not None
                else run_analytics_pricing.MEASURED_SCHEDULE
            )
            any_priced_step = False
            for step, eff_id in zip(steps, effective_ids):
                t_in = _step_token_value(step, "input")
                t_out = _step_token_value(step, "output")
                t_cr = _step_token_value(step, "cache_read")
                if t_cr is None:
                    nested = step.get("tokens")
                    if isinstance(nested, Mapping) and "cache" in nested:
                        t_cr = _as_nonneg_int_or_none(nested.get("cache"))
                t_reas = _step_token_value(step, "reasoning")
                t_cw = _step_token_value(step, "cache_write")
                if t_in is None and t_out is None and t_cr is None and t_reas is None:
                    continue
                # Refuse steps with nonzero cache_write just like run_analytics_pricing.
                if t_cw is not None and t_cw > 0:
                    continue
                step_tok_payload: dict[str, Any] = {}
                if t_in is not None:
                    step_tok_payload["input"] = t_in
                if t_out is not None:
                    step_tok_payload["output"] = t_out
                if t_cr is not None:
                    step_tok_payload["cache"] = t_cr
                if t_reas is not None:
                    step_tok_payload["reasoning"] = t_reas
                step_at = step.get("at") or step.get("timestamp") or started_at or ""
                step_model = str(step.get("model") or model or "")
                step_provider = str(step.get("provider") or provider or "")
                priced = run_analytics_pricing.price_step(
                    tokens=step_tok_payload,
                    at=step_at,
                    schedule=schedule,
                    provider=step_provider,
                    model=step_model,
                    currency=turn_currency,
                )
                if not priced.is_refused and priced.estimated_usd is not None:
                    any_priced_step = True
                    raw_cost[eff_id] = raw_cost.get(eff_id, Decimal(0)) + Decimal(
                        repr(priced.estimated_usd)
                    )
            if not any_priced_step:
                raw_cost = {iid: Decimal(0) for iid in item_order}
        else:
            for step, eff_id in zip(steps, effective_ids):
                c = _step_recorded_cost_decimal(step, turn_currency)
                if c is not None:
                    raw_cost[eff_id] = raw_cost.get(eff_id, Decimal(0)) + c

        reconciled_cost, need_u = _reconcile_nonneg_decimals(raw_cost, turn_cost_dec)
        needs_unattributed = needs_unattributed or need_u

    final_item_ids = list(item_order)
    if needs_unattributed and "unattributed" not in final_item_ids:
        final_item_ids.append("unattributed")

    items_out: list[dict[str, Any]] = []
    for iid in final_item_ids:
        entry: dict[str, Any] = {
            "item_id": iid,
            "step_count": step_counts.get(iid, 0),
        }
        if reported_turn_tokens:
            entry["tokens"] = {
                key: reconciled_tokens[key].get(iid, 0) for key in reported_turn_tokens
            }
        if reconciled_wall is not None:
            entry["wall_seconds"] = float(reconciled_wall.get(iid, Decimal(0)))
        if reconciled_cost is not None and norm_turn_cost is not None:
            amt_dec = reconciled_cost.get(iid, Decimal(0))
            amt_str = format_canonical_decimal(amt_dec)
            entry["cost"] = {
                "amount": amt_str if amt_str is not None else "0",
                "currency": norm_turn_cost["currency"],
            }
        items_out.append(entry)

    return items_out, final_errors


# --- E-03: Canonical decimal formatting and offline .aw/config/ currency conversion --------------


def format_canonical_decimal(value: Any) -> str | None:
    """Format a non-negative numeric value as an exact canonical base-10 decimal string.

    Matches specification ``11dih-koc76 R-04``: ``^(0|[1-9][0-9]*)(\\.[0-9]*[1-9])?$`` with no
    scientific notation and no redundant trailing fractional zeros (e.g. ``5e-05`` ->
    ``"0.00005"``, ``1.50`` -> ``"1.5"``, ``0.0`` -> ``"0"``). Preserves ``None``, blank-string,
    and ``bool`` -> ``None`` parity with :mod:`agent_workflows.run_index`.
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


def normalize_money_amount(value: Any, currency: str = "USD") -> dict[str, str]:
    """Return canonical ``{"amount": <decimal-str>, "currency": <ISO-4217>}``.

    Requires a valid non-null, non-boolean, non-negative numeric *value* and a 3-letter
    uppercase ISO 4217 *currency* code.
    """
    if value is None or isinstance(value, bool):
        raise ValueError(
            f"money amount must be a non-null numeric value, got {value!r}"
        )
    formatted = format_canonical_decimal(value)
    if formatted is None:
        raise ValueError(
            f"money amount must be a non-blank numeric value, got {value!r}"
        )
    if not isinstance(currency, str) or ISO_4217_RE.match(currency) is None:
        raise ValueError(
            f"currency must be a 3-letter uppercase ISO 4217 code, got {currency!r}"
        )
    return {"amount": formatted, "currency": currency}


def _parse_exchange_rate_entry(
    pair_key: Any, entry: Any, *, origin: str
) -> ExchangeRate:
    if not isinstance(pair_key, str):
        raise CurrencyConversionError(
            f"{origin}: exchange rate pair key must be a string 'FROM->TO', got {pair_key!r}"
        )
    m_pair = _EXCHANGE_PAIR_RE.match(pair_key)
    if m_pair is None:
        raise CurrencyConversionError(
            f"{origin}: invalid exchange rate pair {pair_key!r}; expected uppercase 'FROM->TO' ISO 4217 codes"
        )
    from_cur, to_cur = m_pair.group(1), m_pair.group(2)

    if not isinstance(entry, Mapping):
        raise CurrencyConversionError(
            f"{origin}: exchange rate entry for {pair_key!r} must be a JSON object"
        )

    raw_rate = entry.get("rate")
    if not isinstance(raw_rate, str):
        raise CurrencyConversionError(
            f"{origin}: exchange rate for {pair_key!r} must be an exact positive decimal string "
            f"(not {type(raw_rate).__name__})"
        )
    if not _PLAIN_DECIMAL_STRING_RE.match(raw_rate):
        raise CurrencyConversionError(
            f"{origin}: exchange rate for {pair_key!r} must be a base-10 decimal string, got {raw_rate!r}"
        )
    try:
        rate_dec = Decimal(raw_rate)
    except InvalidOperation as exc:
        raise CurrencyConversionError(
            f"{origin}: invalid decimal rate for {pair_key!r}: {raw_rate!r}"
        ) from exc
    if rate_dec.is_nan() or rate_dec.is_infinite() or rate_dec <= 0:
        raise CurrencyConversionError(
            f"{origin}: exchange rate for {pair_key!r} must be strictly positive, got {raw_rate!r}"
        )
    canonical_rate = format_canonical_decimal(rate_dec)
    assert canonical_rate is not None

    if from_cur == to_cur and rate_dec != Decimal(1):
        raise CurrencyConversionError(
            f"{origin}: same-currency rate {pair_key!r} must equal 1, got {raw_rate!r}"
        )

    raw_source = entry.get("source")
    if not isinstance(raw_source, str) or not raw_source.strip():
        raise CurrencyConversionError(
            f"{origin}: exchange rate for {pair_key!r} requires a non-empty string 'source'"
        )
    source = raw_source.strip()

    raw_date = entry.get("date")
    if not isinstance(raw_date, str) or _ISO_DATE_RE.match(raw_date) is None:
        raise CurrencyConversionError(
            f"{origin}: exchange rate for {pair_key!r} requires a calendar ISO YYYY-MM-DD 'date', got {raw_date!r}"
        )
    try:
        dt.date.fromisoformat(raw_date)
    except ValueError as exc:
        raise CurrencyConversionError(
            f"{origin}: exchange rate for {pair_key!r} has invalid calendar date {raw_date!r}"
        ) from exc

    return ExchangeRate(
        from_currency=from_cur,
        to_currency=to_cur,
        rate=canonical_rate,
        source=source,
        date=raw_date,
    )


def _read_config_json_object(path: Path) -> Mapping[str, Any] | None:
    if not path.exists():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CurrencyConversionError(
            f"cannot read currency config {path.name}: {exc.strerror or exc}"
        ) from exc
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        raise CurrencyConversionError(
            f"invalid JSON in currency config {path.name}: {exc}"
        ) from exc
    if not isinstance(payload, Mapping):
        raise CurrencyConversionError(
            f"currency config {path.name} must contain a JSON object"
        )
    return payload


def _extract_rates_section(
    payload: Mapping[str, Any] | None, *, origin: str, check_runtime_overrides: bool
) -> dict[str, ExchangeRate]:
    if payload is None:
        return {}
    out: dict[str, ExchangeRate] = {}

    sections: list[tuple[str, Any]] = []
    if check_runtime_overrides:
        overrides = payload.get("runtime_overrides")
        if isinstance(overrides, Mapping) and CURRENCY_RATES_CONFIG_KEY in overrides:
            sections.append(
                (
                    f"{origin}:runtime_overrides.{CURRENCY_RATES_CONFIG_KEY}",
                    overrides[CURRENCY_RATES_CONFIG_KEY],
                )
            )
    if CURRENCY_RATES_CONFIG_KEY in payload:
        sections.append(
            (
                f"{origin}:{CURRENCY_RATES_CONFIG_KEY}",
                payload[CURRENCY_RATES_CONFIG_KEY],
            )
        )

    for sec_origin, raw_map in sections:
        if not isinstance(raw_map, Mapping):
            raise CurrencyConversionError(
                f"{sec_origin}: expected a JSON object mapping 'FROM->TO' pairs"
            )
        for pair_key, entry in raw_map.items():
            parsed = _parse_exchange_rate_entry(pair_key, entry, origin=sec_origin)
            out[parsed.pair] = parsed
    return out


def load_currency_exchange_rates(repo_root: Path | str) -> dict[str, ExchangeRate]:
    """Load validated offline exchange rates from ``.aw/config/project.json`` and ``local.json``.

    Uses a lazy import of :func:`agent_workflows.project_context.project_config_dir` so standard
    and clean-delta layouts both resolve cleanly. Makes zero network calls and fails closed with
    :class:`CurrencyConversionError` on malformed JSON or invalid rate entries.
    """
    from agent_workflows.project_context import project_config_dir

    cfg_dir = project_config_dir(repo_root)
    project_payload = _read_config_json_object(cfg_dir / "project.json")
    local_payload = _read_config_json_object(cfg_dir / "local.json")

    merged = _extract_rates_section(
        project_payload, origin="project.json", check_runtime_overrides=False
    )
    local_rates = _extract_rates_section(
        local_payload, origin="local.json", check_runtime_overrides=True
    )
    merged.update(local_rates)
    return merged


def _lookup_exchange_rate(
    rates: Mapping[Any, Any] | None, src: str, dst: str
) -> ExchangeRate | None:
    if not rates:
        return None
    pair_key = f"{src}->{dst}"
    raw = rates.get(pair_key)
    if raw is None:
        raw = rates.get((src, dst))
    if raw is None:
        return None
    if isinstance(raw, ExchangeRate):
        return raw
    return _parse_exchange_rate_entry(pair_key, raw, origin="rates")


def convert_money_amount(
    amount: Mapping[str, Any],
    target_currency: str,
    rates: Mapping[Any, Any] | None = None,
) -> dict[str, Any]:
    """Convert ``{"amount", "currency"}`` to *target_currency* offline using exact ``Decimal`` math.

    - Same-currency inputs return ``{"amount", "currency", "converted": False}`` unchanged without
      requiring any exchange-rate entry.
    - Cross-currency inputs require a matching entry in *rates* and return
      ``{"amount", "currency", "converted": True, "rate", "source", "date"}``.
    - Raises :class:`CurrencyConversionError` on invalid input or missing exchange rate.
    """
    if not isinstance(amount, Mapping):
        raise CurrencyConversionError(
            f"amount must be a mapping with 'amount' and 'currency', got {type(amount).__name__}"
        )
    try:
        norm = normalize_money_amount(
            amount.get("amount"),
            amount.get("currency") if isinstance(amount.get("currency"), str) else "",  # type: ignore[arg-type]
        )
    except ValueError as exc:
        raise CurrencyConversionError(str(exc)) from exc

    if (
        not isinstance(target_currency, str)
        or ISO_4217_RE.match(target_currency) is None
    ):
        raise CurrencyConversionError(
            f"target_currency must be a 3-letter uppercase ISO 4217 code, got {target_currency!r}"
        )

    src_currency = norm["currency"]
    if src_currency == target_currency:
        return {
            "amount": norm["amount"],
            "currency": target_currency,
            "converted": False,
        }

    rate_obj = _lookup_exchange_rate(rates, src_currency, target_currency)
    if rate_obj is None:
        raise CurrencyConversionError(
            f"missing offline exchange rate for {src_currency}->{target_currency} "
            f"(configure '{CURRENCY_RATES_CONFIG_KEY}' in .aw/config/project.json)"
        )

    converted_dec = Decimal(norm["amount"]) * rate_obj.rate_decimal
    converted_str = format_canonical_decimal(converted_dec)
    assert converted_str is not None
    return {
        "amount": converted_str,
        "currency": target_currency,
        "converted": True,
        "rate": rate_obj.rate,
        "source": rate_obj.source,
        "date": rate_obj.date,
    }


def sum_money_amounts(
    amounts: Sequence[Mapping[str, Any]],
    *,
    target_currency: str | None = None,
    rates: Mapping[Any, Any] | None = None,
) -> dict[str, Any]:
    """Sum exact ``Decimal`` money amounts, refusing mixed currencies without explicit conversion."""
    if target_currency is not None:
        if (
            not isinstance(target_currency, str)
            or ISO_4217_RE.match(target_currency) is None
        ):
            raise CurrencyConversionError(
                f"target_currency must be a 3-letter uppercase ISO 4217 code, got {target_currency!r}"
            )

    if not amounts:
        if target_currency is not None:
            return {
                "amount": "0",
                "currency": target_currency,
                "converted": False,
            }
        raise CurrencyConversionError(
            "cannot sum an empty money sequence without an explicit target_currency"
        )

    if target_currency is None:
        normalized: list[dict[str, str]] = []
        currencies: set[str] = set()
        for entry in amounts:
            if not isinstance(entry, Mapping):
                raise CurrencyConversionError(
                    f"each money entry must be a mapping, got {type(entry).__name__}"
                )
            try:
                norm = normalize_money_amount(
                    entry.get("amount"),
                    entry.get("currency")
                    if isinstance(entry.get("currency"), str)
                    else "",  # type: ignore[arg-type]
                )
            except ValueError as exc:
                raise CurrencyConversionError(str(exc)) from exc
            normalized.append(norm)
            currencies.add(norm["currency"])
        if len(currencies) > 1:
            listed = ", ".join(sorted(currencies))
            raise CurrencyConversionError(
                f"cannot sum mixed currencies ({listed}) without an explicit target_currency conversion"
            )
        total_dec = sum((Decimal(item["amount"]) for item in normalized), Decimal(0))
        total_str = format_canonical_decimal(total_dec)
        assert total_str is not None
        return {
            "amount": total_str,
            "currency": next(iter(currencies)),
            "converted": False,
        }

    total_dec = Decimal(0)
    any_converted = False
    applied_rates: list[dict[str, str]] = []
    seen_rate_keys: set[tuple[str, str, str, str]] = set()

    for entry in amounts:
        src_cur = (
            entry.get("currency")
            if isinstance(entry, Mapping) and isinstance(entry.get("currency"), str)
            else ""
        )
        converted = convert_money_amount(entry, target_currency, rates)
        total_dec += Decimal(converted["amount"])
        if converted["converted"]:
            any_converted = True
            pair = f"{src_cur}->{target_currency}"
            rkey = (pair, converted["rate"], converted["source"], converted["date"])
            if rkey not in seen_rate_keys:
                seen_rate_keys.add(rkey)
                applied_rates.append(
                    {
                        "pair": pair,
                        "rate": converted["rate"],
                        "source": converted["source"],
                        "date": converted["date"],
                    }
                )

    total_str = format_canonical_decimal(total_dec)
    assert total_str is not None
    result: dict[str, Any] = {
        "amount": total_str,
        "currency": target_currency,
        "converted": any_converted,
    }
    if any_converted:
        if len(applied_rates) == 1:
            result["rate"] = applied_rates[0]["rate"]
            result["source"] = applied_rates[0]["source"]
            result["date"] = applied_rates[0]["date"]
        result["rates_applied"] = applied_rates
    return result
