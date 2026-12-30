"""The single metadata authority for artifacts: registry, event schema, replay, cache, legacy loader, and writes.

Spec 45xew-rij49 Phase A Step 1 (IPD 96jav-hug94).

This module is the ONLY reader and writer of artifact metadata.
All read operations query the SQLite cache (.aw/state/index.db), which is brought up to date
via the two-check freshness check (directory membership and working-tree content digest)
before any query answers.
"""

from __future__ import annotations

import contextlib
import contextvars
import dataclasses
import datetime
from datetime import timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import threading
import time
from typing import (
    TYPE_CHECKING,
    Any,
    Collection,
    Dict,
    FrozenSet,
    Iterable,
    List,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_naming as _naming
from agent_workflows import attention_contract as _att
from agent_workflows import layout as _layout
from agent_workflows import lifecycle_dirs as _life_dirs
from agent_workflows import plan_readiness as _plan_read
from agent_workflows import project_context as _proj_ctx
from agent_workflows import turn_telemetry as _turn_telemetry

if TYPE_CHECKING:
    from agent_workflows import attention as _attention_mod
    from agent_workflows import ipd_lifecycle as _ipd_life
    from agent_workflows import ipd_lint as _ipd_lint
    from agent_workflows import ipd_schema as _ipd_schema
    from agent_workflows import leak_sanitizer as _leak
    from agent_workflows import open_questions as _open_questions
    from agent_workflows import plans as _plans
    from agent_workflows import platform_lock as _lock
    from agent_workflows import question_schema as _qschema
    from agent_workflows import releases as _releases
    from agent_workflows import research_contract as _res_contract
    from agent_workflows import research_index as _res_index
    from agent_workflows import review_findings as _rev_findings
    from agent_workflows import run_index as _run_index
else:
    from agent_workflows._lazy import lazy_module as _lazy_module

    _attention_mod = _lazy_module("agent_workflows.attention")
    _ipd_life = _lazy_module("agent_workflows.ipd_lifecycle")
    _ipd_lint = _lazy_module("agent_workflows.ipd_lint")
    _ipd_schema = _lazy_module("agent_workflows.ipd_schema")
    _leak = _lazy_module("agent_workflows.leak_sanitizer")
    _open_questions = _lazy_module("agent_workflows.open_questions")
    _plans = _lazy_module("agent_workflows.plans")
    _lock = _lazy_module("agent_workflows.platform_lock")
    _qschema = _lazy_module("agent_workflows.question_schema")
    _releases = _lazy_module("agent_workflows.releases")
    _res_contract = _lazy_module("agent_workflows.research_contract")
    _res_index = _lazy_module("agent_workflows.research_index")
    _rev_findings = _lazy_module("agent_workflows.review_findings")
    _run_index = _lazy_module("agent_workflows.run_index")

# --------------------------------------------------------------------------------------
# 1. Field Registry and Constants (E-01, E-18, 4.2c, 4.5c)
# --------------------------------------------------------------------------------------

SUPPORTED_TYPES: Tuple[str, ...] = (
    "ipd",
    "spec",
    "backlog",
    "research",
    "release",
    "prompt",
    "walkthrough",
    "roadmap",
)

RESERVED_OPS: Tuple[str, ...] = ()

COVERED_OPS: Tuple[str, ...] = (
    "create",
    "set",
    "unset",
    "transition",
    "note",
    "checkpoint",
    "legacy",
    "review",
    "review_rebind",
    "coverage",
    "rename",
    "oq_open",
    "oq_revise",
    "oq_resolve",
    "oq_defer",
    "finalize",
    "turn",
)

TURN_ARTIFACT_TYPES: FrozenSet[str] = frozenset(
    ("ipd", "spec", "backlog", "prompt", "research")
)
TURN_OUTCOMES: FrozenSet[str] = frozenset(
    ("succeeded", "failed", "refused", "stalled", "interrupted")
)
TURN_COST_SOURCES: FrozenSet[str] = frozenset(("host-recorded", "priced"))
TURN_TOKEN_KEYS: FrozenSet[str] = frozenset(
    ("input", "output", "cache_read", "cache_write", "reasoning", "total")
)
_TURN_ROLES_SET: FrozenSet[str] = frozenset(_turn_telemetry.TURN_ROLES)
_TURN_COST_KEYS: FrozenSet[str] = frozenset(("amount", "currency"))
_TURN_ITEM_REQUIRED_KEYS: FrozenSet[str] = frozenset(("item_id", "step_count"))
_TURN_ITEM_OPTIONAL_KEYS: FrozenSet[str] = frozenset(("tokens", "cost", "wall_seconds"))
_TURN_ITEM_ALL_KEYS: FrozenSet[str] = (
    _TURN_ITEM_REQUIRED_KEYS | _TURN_ITEM_OPTIONAL_KEYS
)
_ENVELOPE_KEYS: FrozenSet[str] = frozenset(
    ("v", "seq", "append", "at", "actor", "op", "by_human", "overrides", "message")
)

FINALIZE_CHANGE_KINDS: FrozenSet[str] = frozenset(
    ("added", "modified", "deleted", "renamed")
)
FINALIZE_VERIFIER_VERDICTS: FrozenSet[str] = frozenset(
    ("agrees", "disagrees", "not-checked", "unrecognized")
)
FINALIZE_DECIDED_BY: FrozenSet[str] = frozenset(("driver", "verifier", "human"))
FINALIZE_DECISIONS: FrozenSet[str] = frozenset(
    ("verified", "refused", "accepted-with-override")
)
_FINALIZE_SCOPE_RESULTS: FrozenSet[str] = frozenset(("within", "widened", "exceeded"))
_FINALIZE_SCOPE_FIELDS: FrozenSet[str] = frozenset(
    ("scope_result", "out_of_scope_paths", "widened_paths")
)
_FINALIZE_EXEC_ITEM_KEYS: FrozenSet[str] = frozenset(
    ("item_id", "item_kind", "execution_state")
)
_FINALIZE_VALID_ITEM_KEYS: FrozenSet[str] = frozenset(
    ("item_id", "item_kind", "validates", "result", "verification")
)
_FINALIZE_VERIFICATION_KEYS: FrozenSet[str] = frozenset(
    (
        "evidence_present",
        "evidence_digest",
        "verifier_verdict",
        "decided_by",
        "decision",
    )
)
_FINALIZE_PATH_REASON_KEYS: FrozenSet[str] = frozenset(("path", "reason"))
_FINALIZE_SHA256_RE = re.compile(r"\A[0-9a-f]{64}\Z")
_FINALIZE_DRIVE_LETTER_RE = re.compile(r"\A[A-Za-z]:")
_FINALIZE_V_VALIDATES_LIST_RE = re.compile(
    r"\bvalidates\s+(E-[0-9]{2,}(?:\s*(?:,\s*\band\b|,|/|&|\+|\band\b)\s*E-[0-9]{2,})*)"
)
_FINALIZE_E_ID_TOKEN_RE = re.compile(r"\bE-[0-9]{2,}\b")

OQ_OPS: FrozenSet[str] = frozenset(("oq_open", "oq_revise", "oq_resolve", "oq_defer"))

OQ_EVENT_TYPES: FrozenSet[str] = frozenset(("ipd", "spec", "backlog", "research"))

RENAME_VERBS: FrozenSet[str] = frozenset(("rename", "group", "archive"))

_TERMINAL_OQ_MIGRATION_OVERRIDE = "allow-terminal-oq-migration"

SUPPORTED_OVERRIDES: FrozenSet[str] = frozenset(
    (
        "accept-stale",
        "allow-open-questions",
        "allow-terminal-oq-migration",
        "allow-terminal-reopen",
        "allow-unreviewed",
        "allow-unresolvable-release-sentinel",
        "policy-allow",
    )
)

REFINEMENT_VERDICTS: Tuple[str, ...] = (
    "REVIEWED - MATERIAL CHANGES APPLIED",
    "REVIEWED - NO MATERIAL IMPROVEMENTS FOUND IN THIS ITERATION",
    "converged",
    "accepted",
    "capped-unverified",
    "capped-open",
    "oscillating",
    "failed",
    "skipped",
)

_SYNTH_RUN_KIND_VALUES: FrozenSet[str] = frozenset(("spec", "research"))
_SYNTH_RUN_ROLE_VALUES: FrozenSet[str] = frozenset(
    (
        "brief",
        "candidate",
        "imported-candidate",
        "alternative-synthesis",
        "assessment",
        "reconciliation",
        "final",
    )
)
_SYNTH_IDENTITY_CLASS_VALUES: FrozenSet[str] = frozenset(
    ("confirmed", "echoed", "unobservable", "mismatch", "unknown")
)
_SYNTH_ISOLATION_VALUES: FrozenSet[str] = frozenset(("enforced", "instruction-only"))
_SYNTH_ASSURANCE_VALUES: FrozenSet[str] = frozenset(("quick", "thorough"))

_SYNTH_ENUM_FALLBACKS: Dict[str, FrozenSet[str]] = {
    "run_kind": _SYNTH_RUN_KIND_VALUES,
    "run_role": _SYNTH_RUN_ROLE_VALUES,
    "identity_class": _SYNTH_IDENTITY_CLASS_VALUES,
    "isolation": _SYNTH_ISOLATION_VALUES,
    "assurance": _SYNTH_ASSURANCE_VALUES,
}

_REUSED_FROM_RE = re.compile(r"\A([^@\s]+)@r([0-9]+)\Z", re.ASCII)

GATE_VERDICTS: Tuple[str, ...] = tuple(_plan_read.VERDICTS.keys())

VALID_VALUE_TYPES: FrozenSet[str] = frozenset(
    (
        "string",
        "integer",
        "closed enum",
        "string list",
        "structured dependency list",
        "path-with-reason list",
        "reference",
    )
)

VALID_OWNERSHIP: FrozenSet[str] = frozenset(
    (
        "generic",
        "transition-owned",
        "review-owned",
        "coverage-owned",
        "finalize-owned",
        "path-event",
        "migration-only",
    )
)


class FieldDef(NamedTuple):
    name: str
    value_type: str
    ownership: str
    allowed_values: Optional[FrozenSet[str]] = None


# Per-op payload schemas (E-18): maps op -> dict of {payload_key: (type_or_tuple, required)}
OP_PAYLOAD_SCHEMAS: Dict[str, Dict[str, Tuple[Union[type, Tuple[type, ...]], bool]]] = {
    "create": {
        "fields": (dict, False),
        "path": (str, True),
    },
    "set": {
        "fields": (dict, True),
    },
    "unset": {
        "fields": (list, True),
    },
    "transition": {
        "from": (str, False),
        "to": (str, True),
        "path": (str, False),
    },
    "note": {
        "message": (str, False),
    },
    "checkpoint": {
        "fields": (dict, False),
        "path": (str, True),
    },
    "legacy": {
        "source": (str, True),
        "observed_day": (str, False),
        "position": (int, False),
        "ordering_confidence": (str, False),
        "line": (object, False),
    },
    "review": {
        "round": (int, True),
        "verdict": (str, False),
        "legacy_verdict": (object, False),
        "review_kind": (str, True),
        "reviewer": (str, False),
        "review_ref": (str, False),
        "findings_summary": (str, False),
        "review_depth": (str, False),
        "readiness": (str, False),
        "observed_day": (str, False),
    },
    "review_rebind": {
        "target_seq": (int, True),
        "review_ref": (str, False),
    },
    "coverage": {
        "coverage": (str, True),
        "coverage_fingerprint": (str, True),
    },
    "rename": {
        "verb": (str, True),
        "path": (str, True),
    },
    "oq_open": {
        "question": (dict, True),
        "qid": (str, False),
    },
    "oq_revise": {
        "qid": (str, True),
        "previous_seq": (int, True),
        "question": (dict, True),
        "blocking_change_reason": (str, False),
    },
    "oq_resolve": {
        "qid": (str, True),
        "resolution": (dict, True),
    },
    "oq_defer": {
        "qid": (str, True),
        "resolution": (dict, True),
        "carrier": (list, False),
        "carrier_evidence": (str, False),
        "carrier_declined": (str, False),
    },
    "finalize": {
        "changed_paths": (list, True),
        "scope_result": (str, True),
        "out_of_scope_paths": (list, True),
        "widened_paths": (list, True),
        "items": (list, True),
        "turns": (list, True),
    },
    "turn": {
        "run_id": (str, True),
        "item_position": (int, True),
        "attempt": (int, True),
        "turn_role": (str, True),
        "turn_index": (int, True),
        "host": (str, True),
        "started_at": (str, True),
        "step_count": (int, True),
        "outcome": (str, True),
        "items": (list, True),
        "attribution": (str, True),
        "attribution_errors": (int, True),
        "model": (str, False),
        "requested_model": (str, False),
        "variant": (str, False),
        "ended_at": (str, False),
        "wall_seconds": ((int, float), False),
        "tokens": (dict, False),
        "cost": (dict, False),
        "cost_source": (str, False),
        "price_rate_set": (str, False),
    },
}


def _format_type_spec(type_spec: Union[type, Tuple[type, ...]]) -> str:
    """Format a single type or tuple of types from OP_PAYLOAD_SCHEMAS for diagnostics."""
    if isinstance(type_spec, tuple):
        return " or ".join(t.__name__ for t in type_spec)
    return type_spec.__name__


def is_orchestrator_fields(fields: Mapping[str, Any]) -> bool:
    """Return True when ``fields`` describe an orchestrator plan (spec 34yef-mak44 OQ-29).

    Matches ``plan_role == 'orchestrator'``, or an absent/empty ``plan_role`` with
    ``order`` equal to ``0``, ``'0'``, or ``'00'`` (rejecting booleans).
    """
    raw_role = fields.get("plan_role")
    role = raw_role.strip().lower() if isinstance(raw_role, str) else ""
    if role == "orchestrator":
        return True
    if role:
        return False
    raw_order = fields.get("order")
    if isinstance(raw_order, bool):
        return False
    if isinstance(raw_order, int):
        return raw_order == 0
    if isinstance(raw_order, str):
        return raw_order.strip() in ("0", "00")
    return False


def normalize_observed_evidence(text: str) -> str:
    """Normalize ``Observed evidence`` text for deterministic SHA-256 hashing (spec 34yef-mak44 R-02).

    Converts CRLF and bare CR line endings to LF (``\\n``) and strips trailing
    horizontal whitespace (spaces and tabs) from every line while preserving line
    boundaries and fenced code blocks.
    """
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(line.rstrip(" \t") for line in norm.split("\n"))


def observed_evidence_digest(text: str) -> Optional[str]:
    """Return 64-char lowercase hex SHA-256 of normalized evidence text, or ``None`` if blank."""
    if not text or not text.strip():
        return None
    normalized = normalize_observed_evidence(text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _slice_raw_observed_evidence(raw_lines: List[str], leaf_line: int) -> str:
    """Slice the raw multiline ``Observed evidence`` block under ``leaf_line`` (1-based).

    Preserves line boundaries and CommonMark fenced code block delimiters while following
    the same indentation and termination rules as ``ipd_lint.parse``.
    """
    n = len(raw_lines)
    idx = leaf_line
    fence_char = ""
    fence_len = 0
    last_block = ""
    while idx < n:
        raw = raw_lines[idx]
        if "`" in raw or "~" in raw:
            fence_char, fence_len, is_delim = _ipd_lint._fence_step(
                raw, fence_char, fence_len
            )
            if is_delim:
                idx += 1
                continue
        if fence_char:
            idx += 1
            continue
        if raw.startswith("## ") or raw.startswith("### ") or raw.startswith("- ["):
            break
        if raw and raw[0].isspace():
            msf = _ipd_lint._SUBFIELD_RE.match(raw)
            if msf and msf.group(1).strip() == "Observed evidence":
                parent_indent = _ipd_lint._indent_width(raw)
                inline_val = msf.group(2)
                cont_lines: List[str] = []
                f_char = ""
                f_len = 0
                j = idx + 1
                while j < n:
                    cont_raw = raw_lines[j]
                    if "`" in cont_raw or "~" in cont_raw:
                        f_char, f_len, is_c_delim = _ipd_lint._fence_step(
                            cont_raw, f_char, f_len
                        )
                        if is_c_delim:
                            cont_lines.append(cont_raw)
                            j += 1
                            continue
                    if f_char:
                        cont_lines.append(cont_raw)
                        j += 1
                        continue
                    if not cont_raw.strip():
                        cont_lines.append(cont_raw)
                        j += 1
                        continue
                    if (
                        cont_raw[0].isspace()
                        and _ipd_lint._SUBFIELD_RE.match(cont_raw)
                        and _ipd_lint._indent_width(cont_raw) <= parent_indent
                    ):
                        break
                    if cont_raw.startswith("- [") or cont_raw.startswith("#"):
                        break
                    if not cont_raw[:1].isspace():
                        break
                    cont_lines.append(cont_raw)
                    j += 1
                while cont_lines and not cont_lines[-1].strip():
                    cont_lines.pop()
                if inline_val.strip() and cont_lines:
                    last_block = "\n".join([inline_val] + cont_lines)
                elif inline_val.strip():
                    last_block = inline_val
                elif cont_lines:
                    while cont_lines and not cont_lines[0].strip():
                        cont_lines.pop(0)
                    last_block = "\n".join(cont_lines)
                else:
                    last_block = ""
                idx = j
                continue
        idx += 1
    return last_block


def extract_plan_items_from_text(
    plan_text: str,
    *,
    state: Any = None,
    path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Extract body-ordered ``E-*`` and ``V-*`` checklist item records from ``plan_text``.

    Uses ``ipd_lint.parse`` for fence-aware leaf identification and ``evidence_present``
    parity, parses all ``E-[0-9]{2,}`` targets from each ``V-*`` validates clause, and
    slices raw multiline ``Observed evidence`` blocks directly from ``plan_text`` so line
    breaks and fenced code blocks are preserved in the SHA-256 ``evidence_digest``.
    """
    src = plan_text or ""
    doc = _ipd_lint.parse(src, state=state, path=path)
    raw_lines = src.splitlines()
    leaves = [
        lf
        for lf in (list(doc.exec_leaves) + list(doc.valid_leaves))
        if lf.kind in ("E", "V") and lf.ident
    ]
    leaves.sort(key=lambda lf: lf.line)

    out: List[Dict[str, Any]] = []
    for ordinal, lf in enumerate(leaves, start=1):
        if lf.kind == "E":
            exec_state = lf.fields.get("Execution state", "").strip() or None
            out.append(
                {
                    "item_id": lf.ident,
                    "item_kind": "execution",
                    "ordinal": ordinal,
                    "validates": None,
                    "execution_state": exec_state,
                    "result": None,
                    "evidence_present": None,
                    "evidence_digest": None,
                }
            )
        else:
            m_val = _FINALIZE_V_VALIDATES_LIST_RE.search(lf.text)
            if m_val:
                validates_list = list(
                    dict.fromkeys(_FINALIZE_E_ID_TOKEN_RE.findall(m_val.group(1)))
                )
            elif lf.target:
                validates_list = [lf.target]
            else:
                validates_list = []

            parsed_ev = lf.fields.get("Observed evidence", "").strip()
            evidence_present = bool(parsed_ev)
            evidence_digest: Optional[str] = None
            if evidence_present:
                raw_ev = _slice_raw_observed_evidence(raw_lines, lf.line)
                evidence_digest = observed_evidence_digest(raw_ev)
                if evidence_digest is None:
                    evidence_digest = observed_evidence_digest(parsed_ev)

            res_val = lf.fields.get("Result", "").strip() or None
            out.append(
                {
                    "item_id": lf.ident,
                    "item_kind": "validation",
                    "ordinal": ordinal,
                    "validates": validates_list,
                    "execution_state": None,
                    "result": res_val,
                    "evidence_present": evidence_present,
                    "evidence_digest": evidence_digest,
                }
            )
    return out


# The Field Registry (E-01, 4.2c, 4.5c)
_COMMON_FIELDS: Dict[str, FieldDef] = {
    "title": FieldDef("title", "string", "generic"),
    "short_description": FieldDef("short_description", "string", "generic"),
    "ace": FieldDef("ace", "string", "generic"),
    "model": FieldDef("model", "string", "generic"),
    "path": FieldDef("path", "string", "path-event"),
    "created_day": FieldDef("created_day", "string", "migration-only"),
    "last_history_day": FieldDef("last_history_day", "string", "migration-only"),
    "description_source": FieldDef("description_source", "string", "migration-only"),
    "description_model": FieldDef("description_model", "string", "migration-only"),
    "description_prompt_version": FieldDef(
        "description_prompt_version", "string", "migration-only"
    ),
}

REGISTRY: Dict[str, Dict[str, FieldDef]] = {
    "ipd": {
        **_COMMON_FIELDS,
        "set": FieldDef("set", "string", "generic"),
        "order": FieldDef("order", "integer", "generic"),
        "status": FieldDef("status", "closed enum", "transition-owned"),
        "plan_role": FieldDef(
            "plan_role",
            "closed enum",
            "generic",
            frozenset(("child", "orchestrator", "tool-defect", "different-approach")),
        ),
        "work_kind": FieldDef("work_kind", "string", "generic"),
        "priority": FieldDef("priority", "string", "generic"),
        "readiness": FieldDef(
            "readiness",
            "closed enum",
            "review-owned",
            frozenset(("go", "caution", "hold", "replan"))
            | frozenset(_plan_read.VERDICTS.keys()),
        ),
        "approval": FieldDef("approval", "string", "transition-owned"),
        "coverage": FieldDef("coverage", "string", "coverage-owned"),
        "coverage_fingerprint": FieldDef(
            "coverage_fingerprint", "string", "coverage-owned"
        ),
        "coverage_checked": FieldDef("coverage_checked", "string", "migration-only"),
        "review_depth": FieldDef("review_depth", "string", "review-owned"),
        "pipeline": FieldDef(
            "pipeline",
            "closed enum",
            "generic",
            frozenset(("standard", "quick")),
        ),
        "scope_result": FieldDef(
            "scope_result",
            "closed enum",
            "finalize-owned",
            frozenset(("within", "widened", "exceeded")),
        ),
        "attended": FieldDef("attended", "string", "generic"),
        "main_checkout": FieldDef("main_checkout", "string", "generic"),
        "local_inputs": FieldDef("local_inputs", "string list", "generic"),
        "dependency_declaration": FieldDef(
            "dependency_declaration",
            "closed enum",
            "generic",
            frozenset(("listed", "none", "unresolved")),
        ),
        "item_dependencies": FieldDef(
            "item_dependencies", "structured dependency list", "generic"
        ),
        "blocks_release": FieldDef("blocks_release", "reference", "generic"),
        "from_backlog": FieldDef("from_backlog", "reference", "generic"),
        "from_spec": FieldDef("from_spec", "reference", "generic"),
        "from_plan": FieldDef("from_plan", "reference", "generic"),
        "supersedes": FieldDef("supersedes", "reference", "generic"),
        "split_from": FieldDef("split_from", "reference", "generic"),
        "scope_paths": FieldDef("scope_paths", "string list", "generic"),
        "out_of_scope_paths": FieldDef(
            "out_of_scope_paths", "path-with-reason list", "finalize-owned"
        ),
        "widened_paths": FieldDef(
            "widened_paths", "path-with-reason list", "finalize-owned"
        ),
        "scope_exceeded_raw": FieldDef(
            "scope_exceeded_raw", "string", "migration-only"
        ),
        "author": FieldDef("author", "string", "generic"),
        "highest_e_allocated": FieldDef("highest_e_allocated", "string", "generic"),
    },
    "spec": {
        **_COMMON_FIELDS,
        "set": FieldDef("set", "string", "generic"),
        "order": FieldDef("order", "integer", "generic"),
        "status": FieldDef("status", "closed enum", "transition-owned"),
        "work_kind": FieldDef("work_kind", "string", "generic"),
        "priority": FieldDef("priority", "string", "generic"),
        "dependency_declaration": FieldDef(
            "dependency_declaration",
            "closed enum",
            "generic",
            frozenset(("listed", "none", "unresolved")),
        ),
        "item_dependencies": FieldDef(
            "item_dependencies", "structured dependency list", "generic"
        ),
        "blocks_release": FieldDef("blocks_release", "reference", "generic"),
        "graduated_to": FieldDef("graduated_to", "string list", "generic"),
        "from_backlog": FieldDef("from_backlog", "reference", "generic"),
        "from_spec": FieldDef("from_spec", "reference", "generic"),
        "from_plan": FieldDef("from_plan", "reference", "generic"),
        "supersedes": FieldDef("supersedes", "reference", "generic"),
        "gate_kind": FieldDef("gate_kind", "string", "generic"),
        "gate_ref": FieldDef("gate_ref", "string", "generic"),
        "gate_summary": FieldDef("gate_summary", "string", "generic"),
        "author": FieldDef("author", "string", "generic"),
        "canonical": FieldDef("canonical", "string", "generic"),
        "implemented": FieldDef("implemented", "string", "migration-only"),
        "revision": FieldDef("revision", "integer", "generic"),
        "assurance": FieldDef(
            "assurance", "closed enum", "generic", _SYNTH_ASSURANCE_VALUES
        ),
    },
    "backlog": {
        **_COMMON_FIELDS,
        "set": FieldDef("set", "string", "generic"),
        "status": FieldDef("status", "closed enum", "transition-owned"),
        "priority": FieldDef("priority", "string", "generic"),
        "work_kind": FieldDef("work_kind", "string", "generic"),
        "dependency_declaration": FieldDef(
            "dependency_declaration",
            "closed enum",
            "generic",
            frozenset(("listed", "none", "unresolved")),
        ),
        "item_dependencies": FieldDef(
            "item_dependencies", "structured dependency list", "generic"
        ),
        "summary": FieldDef("summary", "string", "migration-only"),
        "close_evidence": FieldDef("close_evidence", "string", "transition-owned"),
        "release_exempt_kind": FieldDef("release_exempt_kind", "string", "generic"),
        "release_exempt_ref": FieldDef("release_exempt_ref", "string", "generic"),
        "gate_kind": FieldDef("gate_kind", "string", "generic"),
        "gate_ref": FieldDef("gate_ref", "string", "generic"),
        "gate_summary": FieldDef("gate_summary", "string", "generic"),
        "blocks_release": FieldDef("blocks_release", "reference", "generic"),
        "graduated_to": FieldDef("graduated_to", "string list", "generic"),
    },
    "research": {
        **_COMMON_FIELDS,
        "set": FieldDef("set", "string", "generic"),
        "order": FieldDef("order", "integer", "generic"),
        "status": FieldDef("status", "closed enum", "transition-owned"),
        "research_kind": FieldDef("research_kind", "string", "generic"),
        "outcome": FieldDef("outcome", "string", "generic"),
        "priority": FieldDef("priority", "string", "generic"),
        "dependency_declaration": FieldDef(
            "dependency_declaration",
            "closed enum",
            "generic",
            frozenset(("listed", "none", "unresolved")),
        ),
        "item_dependencies": FieldDef(
            "item_dependencies", "structured dependency list", "generic"
        ),
        "blocks_release": FieldDef("blocks_release", "reference", "generic"),
        "consumed_by": FieldDef("consumed_by", "string list", "generic"),
        "topic": FieldDef("topic", "string list", "generic"),
        "created": FieldDef("created", "string", "migration-only"),
        "summary": FieldDef("summary", "string", "migration-only"),
        "run_kind": FieldDef(
            "run_kind", "closed enum", "generic", _SYNTH_RUN_KIND_VALUES
        ),
        "run_role": FieldDef(
            "run_role", "closed enum", "generic", _SYNTH_RUN_ROLE_VALUES
        ),
        "participant": FieldDef("participant", "string", "generic"),
        "revision": FieldDef("revision", "integer", "generic"),
        "identity_class": FieldDef(
            "identity_class", "closed enum", "generic", _SYNTH_IDENTITY_CLASS_VALUES
        ),
        "isolation": FieldDef(
            "isolation", "closed enum", "generic", _SYNTH_ISOLATION_VALUES
        ),
        "assurance": FieldDef(
            "assurance", "closed enum", "generic", _SYNTH_ASSURANCE_VALUES
        ),
        "supersedes": FieldDef("supersedes", "reference", "generic"),
        "assessment_subject": FieldDef("assessment_subject", "reference", "generic"),
        "reused_from": FieldDef("reused_from", "string", "generic"),
    },
    "release": {
        **_COMMON_FIELDS,
        "set": FieldDef("set", "string", "generic"),
        "order": FieldDef("order", "integer", "generic"),
        "status": FieldDef("status", "closed enum", "transition-owned"),
        "version": FieldDef("version", "string", "generic"),
    },
    "prompt": {
        **_COMMON_FIELDS,
        "set": FieldDef("set", "string", "generic"),
        "order": FieldDef("order", "integer", "generic"),
        "status": FieldDef("status", "closed enum", "transition-owned"),
        "prompt_kind": FieldDef("prompt_kind", "string", "generic"),
        "author": FieldDef("author", "string", "generic"),
        "targets": FieldDef("targets", "string list", "generic"),
        "concerns": FieldDef("concerns", "string list", "generic"),
        "results_go_to": FieldDef("results_go_to", "string list", "generic"),
        "results": FieldDef("results", "string list", "generic"),
        "grounding": FieldDef("grounding", "string", "generic"),
        "goal": FieldDef("goal", "string", "generic"),
        "reviews_spec": FieldDef("reviews_spec", "reference", "generic"),
        "basis": FieldDef("basis", "string", "generic"),
        "relation": FieldDef("relation", "string", "generic"),
    },
    "walkthrough": {
        **_COMMON_FIELDS,
        "set": FieldDef("set", "string", "generic"),
        "order": FieldDef("order", "integer", "generic"),
        "target_id": FieldDef("target_id", "reference", "generic"),
    },
    "roadmap": {
        **_COMMON_FIELDS,
        "set": FieldDef("set", "string", "generic"),
        "order": FieldDef("order", "integer", "generic"),
        "target_id": FieldDef("target_id", "reference", "generic"),
    },
}


def registry_fields(record_type: str) -> List[str]:
    """Return the sorted list of registry field names for ``record_type``."""
    if record_type not in REGISTRY:
        raise ValueError(f"unknown record type {record_type!r}")
    return sorted(REGISTRY[record_type].keys())


def get_field_def(record_type: str, field: str) -> Optional[FieldDef]:
    """Lookup the FieldDef for a given record type and field."""
    return REGISTRY.get(record_type, {}).get(field)


# --------------------------------------------------------------------------------------
# 2. Lifecycle Transition Rules by Type (E-01, E-05)
# --------------------------------------------------------------------------------------


def validate_transition_edge(
    artifact_type: str,
    from_status: Optional[str],
    to_status: str,
    *,
    overrides: Optional[List[str]] = None,
) -> Tuple[bool, str]:
    """Validate a lifecycle transition edge for an artifact type.

    Returns (is_legal, reason).
    """
    to_status = (to_status or "").strip()
    from_status = (from_status or "").strip() if from_status else None
    overrides_set = frozenset(overrides or ())

    if artifact_type in ("walkthrough", "roadmap"):
        return (
            False,
            f"{artifact_type} artifacts have no status and accept no transitions",
        )

    if artifact_type == "ipd":
        # Standing reusable IPDs may never transition to executed (spec 76hik-sih74 Section 4.7,
        # IPD-REUSE-NO-TERMINAL-MOVE). Retirement to superseded/not-executed remains legal below.
        if (
            from_status == "reusable"
            and _plans.normalize_status(to_status) == "executed"
        ):
            return (
                False,
                "[IPD-REUSE-NO-TERMINAL-MOVE] Reusable IPDs cannot transition from 'reusable' "
                "to 'executed'; keep the standing source in reusable/ and record each run in a "
                "separate instance execution record (retire only to 'superseded' or 'not-executed').",
            )

        # Check retirement statuses accepted by status_set.TYPE_STATUSES["plans"]
        plan_retirement_targets = frozenset(("superseded", "not-executed", "reusable"))
        if to_status in plan_retirement_targets:
            if from_status and from_status not in _plans.TERMINAL:
                return True, ""
            if from_status in _plans.TERMINAL:
                if "allow-terminal-reopen" in overrides_set:
                    return True, ""
                return (
                    False,
                    f"cannot transition from terminal {from_status!r} without allow-terminal-reopen",
                )

        # Check terminal reopen override
        if from_status in _plans.TERMINAL:
            if "allow-terminal-reopen" in overrides_set:
                to_rank = _ipd_life._status_rank(to_status)
                if to_rank >= 0:
                    return True, ""
                return False, f"unknown target status {to_status!r}"
            return False, f"cannot transition out of terminal status {from_status!r}"

        # Standard plan transition check
        check = _ipd_life.validate_transition(from_status, to_status)
        if not check.ok:
            return False, check.reason
        return True, ""

    elif artifact_type == "spec":
        if from_status is None:
            if to_status == "draft":
                return True, ""
            return False, f"spec must start at draft, not {to_status!r}"
        if from_status not in _att.SPEC_STATUSES and to_status in _att.SPEC_STATUSES:
            return True, ""
        allowed = _att.SPEC_TRANSITIONS.get(from_status, frozenset())
        if to_status in allowed:
            return True, ""
        return False, f"illegal spec transition from {from_status!r} to {to_status!r}"

    elif artifact_type == "backlog":
        if from_status is None:
            initial = frozenset(_att.BACKLOG_TRANSITIONS.keys()) | {"draft"}
            if to_status in initial:
                return True, ""
            return (
                False,
                f"backlog must start in {sorted(initial)}, not {to_status!r}",
            )
        allowed = _att.BACKLOG_TRANSITIONS.get(from_status, frozenset())
        if to_status in allowed:
            return True, ""
        return (
            False,
            f"illegal backlog transition from {from_status!r} to {to_status!r}",
        )

    elif artifact_type == "research":
        if to_status in _res_contract.STATUSES or to_status in (
            "active",
            "reference",
            "archive",
            "todo",
            "draft",
        ):
            return True, ""
        return False, f"illegal research status {to_status!r}"

    elif artifact_type == "prompt":
        prompt_subdirs = _life_dirs.LIFECYCLE_SUBDIRS.get("prompts", ())
        valid_prompt_statuses = frozenset(prompt_subdirs) | frozenset(
            ("pending", "reusable", "executed", "archived", "draft")
        )
        if to_status in valid_prompt_statuses:
            return True, ""
        return False, f"illegal prompt status {to_status!r}"

    elif artifact_type == "release":
        if to_status in _releases.RELEASE_STATUSES or to_status in (
            "planned",
            "shipped",
            "cancelled",
            "draft",
        ):
            return True, ""
        return False, f"illegal release status {to_status!r}"

    return False, f"unknown artifact type {artifact_type!r}"


# --------------------------------------------------------------------------------------
# 3. Envelope Encoding, Decoding and Event Validation (E-02, E-18)
# --------------------------------------------------------------------------------------

_RFC3339_RE = re.compile(
    r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})\Z"
)


def validate_id6(id6: str) -> None:
    """Validate a canonical artifact ID (id10 or legacy id6) strictly."""
    if not _core.is_valid_artifact_id(id6):
        raise ValueError(
            f"invalid id6: {id6!r} (must match canonical id10 or id6 with no trailing newline)"
        )


def encode_event(event: Dict[str, Any]) -> str:
    """Encode an event dict into a canonical JSON line (sorted keys, UTF-8, no trailing ws, final LF)."""
    return (
        json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        + "\n"
    )


def decode_line(line: str) -> Dict[str, Any]:
    """Decode a canonical event JSON line."""
    if not line.endswith("\n"):
        raise ValueError("canonical line must end with LF")
    cleaned = line[:-1]
    if cleaned.endswith(" ") or cleaned.endswith("\r") or cleaned.endswith("\t"):
        raise ValueError("canonical line must have no trailing whitespace")
    try:
        data = json.loads(cleaned)
    except Exception as exc:
        raise ValueError(f"malformed JSON line: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("event line must decode to a JSON object")
    return data


def validate_envelope(event: Dict[str, Any]) -> None:
    """Validate the version-1 event envelope."""
    # Required keys: v, seq, append, at, actor, op
    required = ("v", "seq", "append", "at", "actor", "op")
    for req in required:
        if req not in event:
            raise ValueError(f"missing required envelope key: {req!r}")

    # Version
    v = event["v"]
    if v != 1:
        raise ValueError(f"unsupported-version: expected version 1, got {v!r}")

    # Sequence numbers
    seq = event["seq"]
    if not isinstance(seq, int) or seq < 0:
        raise ValueError(f"seq must be non-negative integer, got {seq!r}")

    append_val = event["append"]
    if not isinstance(append_val, int) or append_val < 0:
        raise ValueError(f"append must be non-negative integer, got {append_val!r}")

    # Timestamp
    at_val = event["at"]
    if not isinstance(at_val, str) or not _RFC3339_RE.match(at_val):
        raise ValueError(
            f"at must be RFC 3339 UTC timestamp with time of day, got {at_val!r}"
        )

    # Actor
    actor = event["actor"]
    if not isinstance(actor, dict):
        raise ValueError(f"actor must be an object, got {type(actor).__name__}")
    if (
        "tool" not in actor
        or not isinstance(actor["tool"], str)
        or not actor["tool"].strip()
    ):
        raise ValueError("actor.tool is required and must be non-empty string")
    for k, val in actor.items():
        if val is None:
            raise ValueError(f"actor key {k!r} must be omitted, not null")
        if k not in ("tool", "ace", "host", "model", "variant", "run_id", "attempt"):
            raise ValueError(f"unknown actor key {k!r}")

    # Op
    op = event["op"]
    if not isinstance(op, str):
        raise ValueError("op must be a string")

    # Optional envelope keys: by_human, overrides, message
    if "by_human" in event:
        if event["by_human"] is not True:
            raise ValueError("by_human must be True when present (omit when false)")

    if "overrides" in event:
        overrides = event["overrides"]
        if not isinstance(overrides, list) or len(overrides) == 0:
            raise ValueError("overrides must be a non-empty list when present")
        for ov in overrides:
            if ov not in SUPPORTED_OVERRIDES:
                raise ValueError(f"unknown override {ov!r}")


def validate_event(
    event: Dict[str, Any],
    artifact_type: Optional[str] = None,
) -> None:
    """Validate envelope and op payload schema for an event."""
    validate_envelope(event)
    op = event["op"]

    if op in RESERVED_OPS:
        raise ValueError(f"no registered payload schema for reserved op '{op}'")

    if op not in COVERED_OPS:
        raise ValueError(f"unknown op: {op!r}")

    schema = OP_PAYLOAD_SCHEMAS[op]
    envelope_keys = {
        "v",
        "seq",
        "append",
        "at",
        "actor",
        "op",
        "by_human",
        "overrides",
        "message",
    }
    for k, val in event.items():
        if k in envelope_keys:
            continue
        if k not in schema:
            raise ValueError(f"unknown payload key '{k}' for op '{op}'")

    # Op-specific validations
    if op == "rename":
        verb = event.get("verb")
        if verb not in RENAME_VERBS:
            raise ValueError(
                f"invalid rename verb {verb!r}; expected one of {sorted(RENAME_VERBS)}"
            )
        if not event.get("path"):
            raise ValueError("rename op must include 'path'")

    elif op == "review":
        rkind = event.get("review_kind")
        if rkind not in ("gate", "refinement"):
            raise ValueError(
                f"invalid review_kind {rkind!r}; expected 'gate' or 'refinement'"
            )
        if rkind == "refinement":
            if "readiness" in event:
                raise ValueError("refinement review must not carry 'readiness'")
            verdict = event.get("verdict")
            if verdict is not None and verdict not in REFINEMENT_VERDICTS:
                raise ValueError(f"invalid refinement verdict {verdict!r}")
        elif rkind == "gate":
            verdict = event.get("verdict")
            if (
                verdict is not None
                and verdict not in GATE_VERDICTS
                and "legacy_verdict" not in event
            ):
                raise ValueError(f"invalid gate verdict {verdict!r}")

    elif op == "review_rebind":
        if artifact_type is not None and artifact_type not in ("ipd", "spec"):
            raise ValueError(
                f"op 'review_rebind' is not allowed for artifact_type {artifact_type!r}; "
                "expected 'ipd' or 'spec'"
            )
        target_seq = event.get("target_seq")
        if (
            not isinstance(target_seq, int)
            or isinstance(target_seq, bool)
            or target_seq < 1
        ):
            raise ValueError(
                f"review_rebind requires an integer 'target_seq' >= 1 (not bool), got {target_seq!r}"
            )
        if "review_ref" in event:
            rref = event["review_ref"]
            if not isinstance(rref, str) or not rref or rref != rref.strip():
                raise ValueError(
                    "review_rebind 'review_ref' must be a non-empty trimmed string when present"
                )

    elif op == "coverage":
        if not event.get("coverage"):
            raise ValueError("coverage op requires 'coverage' payload")
        if not event.get("coverage_fingerprint"):
            raise ValueError("coverage op requires 'coverage_fingerprint' payload")

    elif op in OQ_OPS:
        if artifact_type is not None and artifact_type not in OQ_EVENT_TYPES:
            raise ValueError(
                f"op {op!r} is not allowed for artifact_type {artifact_type!r}; "
                f"expected one of {sorted(OQ_EVENT_TYPES)}"
            )
        if op == "oq_open":
            if "question" not in event or not isinstance(event["question"], dict):
                raise ValueError("oq_open requires a 'question' dict payload")
            if "qid" in event:
                raw_qid = event["qid"]
                if not isinstance(raw_qid, str) or not raw_qid.strip():
                    raise ValueError("oq_open 'qid' must be a non-empty string")
            verdict = _qschema.validate_question_v2(event["question"], scope="artifact")
            if not verdict.ok:
                raise ValueError(
                    f"invalid oq_open question payload: {'; '.join(verdict.violations)}"
                )
            if "qid" in event and event["qid"] != event["question"].get("qid"):
                raise ValueError(
                    f"oq_open qid {event['qid']!r} does not match "
                    f"question.qid {event['question'].get('qid')!r}"
                )
        elif op == "oq_revise":
            raw_qid = event.get("qid")
            if not isinstance(raw_qid, str) or not raw_qid.strip():
                raise ValueError("oq_revise requires a non-empty string 'qid'")
            prev_seq = event.get("previous_seq")
            if (
                not isinstance(prev_seq, int)
                or isinstance(prev_seq, bool)
                or prev_seq < 1
            ):
                raise ValueError(
                    f"oq_revise requires an integer 'previous_seq' >= 1 (not bool), got {prev_seq!r}"
                )
            if "question" not in event or not isinstance(event["question"], dict):
                raise ValueError("oq_revise requires a 'question' dict payload")
            if "blocking_change_reason" in event and not isinstance(
                event["blocking_change_reason"], str
            ):
                raise ValueError("oq_revise 'blocking_change_reason' must be a string")
            verdict = _qschema.validate_question_v2(event["question"], scope="artifact")
            if not verdict.ok:
                raise ValueError(
                    f"invalid oq_revise question payload: {'; '.join(verdict.violations)}"
                )
            if raw_qid != event["question"].get("qid"):
                raise ValueError(
                    f"oq_revise qid {raw_qid!r} does not match "
                    f"question.qid {event['question'].get('qid')!r}"
                )
        elif op == "oq_resolve":
            raw_qid = event.get("qid")
            if not isinstance(raw_qid, str) or not raw_qid.strip():
                raise ValueError("oq_resolve requires a non-empty string 'qid'")
            if "resolution" not in event or not isinstance(event["resolution"], dict):
                raise ValueError("oq_resolve requires a 'resolution' dict payload")
            res_verdict = _qschema.validate_resolution_v2(event["resolution"])
            if not res_verdict.ok:
                raise ValueError(
                    f"invalid oq_resolve resolution payload: {'; '.join(res_verdict.violations)}"
                )
            if event["resolution"].get("status") != "resolved":
                raise ValueError(
                    f"oq_resolve requires resolution.status == 'resolved', "
                    f"got {event['resolution'].get('status')!r}"
                )
        elif op == "oq_defer":
            raw_qid = event.get("qid")
            if not isinstance(raw_qid, str) or not raw_qid.strip():
                raise ValueError("oq_defer requires a non-empty string 'qid'")
            if "resolution" not in event or not isinstance(event["resolution"], dict):
                raise ValueError("oq_defer requires a 'resolution' dict payload")
            res_verdict = _qschema.validate_resolution_v2(event["resolution"])
            if not res_verdict.ok:
                raise ValueError(
                    f"invalid oq_defer resolution payload: {'; '.join(res_verdict.violations)}"
                )
            if event["resolution"].get("status") != "deferred":
                raise ValueError(
                    f"oq_defer requires resolution.status == 'deferred', "
                    f"got {event['resolution'].get('status')!r}"
                )
            if "carrier" in event:
                raw_carrier = event["carrier"]
                if not isinstance(raw_carrier, list):
                    raise ValueError(
                        "oq_defer 'carrier' must be a list of canonical artifact IDs"
                    )
                for idx, cid in enumerate(raw_carrier):
                    if not isinstance(cid, str) or not _core.is_valid_artifact_id(cid):
                        raise ValueError(
                            f"oq_defer carrier[{idx}] {cid!r} is not a valid canonical artifact ID"
                        )
            if "carrier_evidence" in event:
                ev_violations: List[str] = []
                _qschema._validate_carrier_evidence(
                    event["carrier_evidence"], ev_violations
                )
                if ev_violations:
                    raise ValueError(
                        f"invalid oq_defer carrier_evidence: {'; '.join(ev_violations)}"
                    )
            if "carrier_declined" in event:
                cd = event["carrier_declined"]
                if not isinstance(cd, str):
                    raise ValueError("oq_defer 'carrier_declined' must be a string")
                if _qschema.has_disallowed_control_chars(cd):
                    raise ValueError(
                        "oq_defer 'carrier_declined' contains disallowed control characters"
                    )
                cd_clean = cd.strip()
                if not cd_clean:
                    raise ValueError("oq_defer 'carrier_declined' must be non-empty")
                if len(cd_clean) > _qschema.MAX_CARRIER_DECLINED_LENGTH:
                    raise ValueError(
                        f"oq_defer 'carrier_declined' length {len(cd_clean)} exceeds "
                        f"{_qschema.MAX_CARRIER_DECLINED_LENGTH} characters"
                    )

    elif op == "finalize":
        _validate_finalize_event(
            event,
            artifact_type=artifact_type,
            repo_root=None,
            ruleset=None,
            include_warn=False,
            migration_import=False,
            skip_leak_check=True,
        )

    elif op == "turn":
        _validate_turn_event(
            event,
            artifact_type=artifact_type,
            ruleset=None,
            include_warn=False,
            skip_leak_check=True,
        )

    # Fields validation if present
    if "fields" in event:
        fields = event["fields"]
        if op == "unset":
            if not isinstance(fields, list):
                raise ValueError("unset fields must be a list of field names")
            if artifact_type:
                reg = REGISTRY.get(artifact_type, {})
                for f in fields:
                    if f not in reg:
                        raise ValueError(
                            f"unknown field '{f}' for type '{artifact_type}'"
                        )
        else:
            if not isinstance(fields, dict):
                raise ValueError(f"{op} fields must be a dict")
            if artifact_type:
                reg = REGISTRY.get(artifact_type, {})
                for f in fields:
                    if op in ("create", "checkpoint") and f in (
                        "id",
                        "type",
                        "status",
                        "filename_date",
                    ):
                        continue
                    if f not in reg:
                        raise ValueError(
                            f"unknown field '{f}' for type '{artifact_type}'"
                        )
            if "scope_result" in fields:
                sr = fields["scope_result"]
                if sr not in ("within", "widened", "exceeded"):
                    raise ValueError(
                        f"invalid scope_result {sr!r}; expected one of ('exceeded', 'widened', 'within')"
                    )
            reg_for_type = REGISTRY.get(artifact_type, {}) if artifact_type else {}
            for enum_field in (
                "run_kind",
                "run_role",
                "identity_class",
                "isolation",
                "assurance",
            ):
                if enum_field in fields and fields[enum_field] is not None:
                    fval = fields[enum_field]
                    fdef = reg_for_type.get(enum_field)
                    allowed = (
                        fdef.allowed_values
                        if fdef is not None and fdef.allowed_values is not None
                        else _SYNTH_ENUM_FALLBACKS[enum_field]
                    )
                    if not isinstance(fval, str) or fval not in allowed:
                        raise ValueError(
                            f"invalid {enum_field} {fval!r}; expected one of {tuple(sorted(allowed))}"
                        )
            if "revision" in fields and fields["revision"] is not None:
                rev_val = fields["revision"]
                if (
                    isinstance(rev_val, bool)
                    or not isinstance(rev_val, int)
                    or rev_val < 0
                ):
                    raise ValueError(
                        f"invalid revision {rev_val!r}; expected a non-negative integer"
                    )
            if (
                "assessment_subject" in fields
                and fields["assessment_subject"] is not None
            ):
                asub = fields["assessment_subject"]
                if not isinstance(asub, str) or not _core.is_valid_artifact_id(asub):
                    raise ValueError(
                        f"invalid assessment_subject {asub!r}; expected a valid canonical artifact ID"
                    )
            if "reused_from" in fields and fields["reused_from"] is not None:
                rf_val = fields["reused_from"]
                if not isinstance(rf_val, str):
                    raise ValueError(
                        f"invalid reused_from {rf_val!r}; expected '<artifact-id>@r<non-negative-int>'"
                    )
                rf_match = _REUSED_FROM_RE.match(rf_val)
                if not rf_match or not _core.is_valid_artifact_id(rf_match.group(1)):
                    raise ValueError(
                        f"invalid reused_from {rf_val!r}; expected '<artifact-id>@r<non-negative-int>'"
                    )


# --------------------------------------------------------------------------------------
# 4. Writer-Side Refusals (E-03)
# --------------------------------------------------------------------------------------

_WINDOWS_DRIVE_RE = re.compile(r"\b[a-zA-Z]:[/\\]")
_BIDI_OVERRIDE_RE = re.compile(r"[\u202a-\u202e\u2066-\u2069]")
_TEXT_LEADING_PUNCT = "`\"'([{<"
_TEXT_TRAILING_PUNCT = "`\"'.,;:!?)]}>"

#: Real POSIX OS filesystem root prefixes refused in free-text event fields (`message`, `actor`,
#: `short_description`). Matching known OS roots instead of every `/a/b` token avoids rejecting
#: HTTP/REST API routes such as `/api/contracts/:id` or `/contracts/:id/request-audit` while
#: continuing to block machine-local POSIX filesystem paths alongside `_check_leak_sanitizer`.
POSIX_OS_ROOT_PREFIXES: tuple[str, ...] = (
    "/home/",
    "/Users/",
    "/opt/",
    "/etc/",
    "/var/",
    "/tmp/",
    "/usr/",
    "/root/",
    "/srv/",
    "/mnt/",
    "/media/",
    "/private/",
    "/Volumes/",
    "/Library/",
    "/System/",
    "/Applications/",
    "/bin/",
    "/sbin/",
    "/lib/",
    "/lib64/",
    "/proc/",
    "/sys/",
    "/dev/",
    "/run/",
    "/boot/",
)


#: Where `artifact_meta` puts its per-record write locks, relative to the repository's state root.
#: Named so the runner's lane inventory can recognize them as driver-written (a lock file is an empty
#: coordination artifact holding no work) without a second hardcoded path.
META_LOCK_SUBDIR = "locks"
META_LOCK_PREFIX = "meta-"


def is_meta_lock_relpath(path: str) -> bool:
    """True for a repository-relative `.aw/state/locks/meta-<key>.lock` path (an `artifact_meta` lock)."""

    p = (path or "").strip().strip('"').removeprefix("./")
    head, _, name = p.rpartition("/")
    return (
        head == f".aw/state/{META_LOCK_SUBDIR}"
        and name.startswith(META_LOCK_PREFIX)
        and name.endswith(".lock")
    )


def _check_string_safety(
    field_name: str,
    value: str,
    *,
    prose: bool = False,
    migration_import: bool = False,
) -> None:
    if migration_import:
        return
    refusal = _att.refuse_unsafe_descriptive(
        verb="artifact_meta",
        flag=field_name,
        value=value,
        bound_length=True,
        prose=prose,
    )
    if refusal:
        raise ValueError(refusal)


def find_absolute_path_in_text(text: str) -> Optional[Tuple[str, str]]:
    """Return ``('windows' | 'posix', token)`` if free text contains a local OS absolute path.

    Checks whitespace-separated tokens (stripping wrapping quotes/punctuation and inspecting the
    value side of ``key=value`` pairs) for Windows drive paths and multi-segment POSIX paths rooted
    under :data:`POSIX_OS_ROOT_PREFIXES`. Single-segment slash commands (``/plan-review``) and
    HTTP/REST route literals (``/api/contracts/:id``, ``/users/:id/profile``) are permitted.
    """
    for token in text.split():
        stripped = token.lstrip(_TEXT_LEADING_PUNCT).rstrip(_TEXT_TRAILING_PUNCT)
        if not stripped:
            continue
        raw_parts = (
            (stripped, stripped.split("=", 1)[1]) if "=" in stripped else (stripped,)
        )
        for raw_part in raw_parts:
            cand = raw_part.lstrip(_TEXT_LEADING_PUNCT).rstrip(_TEXT_TRAILING_PUNCT)
            if not cand:
                continue
            if _WINDOWS_DRIVE_RE.search(cand):
                return ("windows", token)
            if cand.startswith("/") and not cand.startswith("//"):
                for prefix in POSIX_OS_ROOT_PREFIXES:
                    if cand.startswith(prefix) and len(cand) > len(prefix):
                        return ("posix", token)
    return None


def _check_no_absolute_paths_in_text(token_source: str, text: str) -> None:
    hit = find_absolute_path_in_text(text)
    if hit is None:
        return
    kind, token = hit
    if kind == "windows":
        raise ValueError(
            f"{token_source} must not contain absolute Windows drive path: {token!r}"
        )
    raise ValueError(
        f"{token_source} must not contain absolute multi-segment path: {token!r}"
    )


def _check_leak_sanitizer(
    text: str,
    prefix: str,
    ruleset: _leak.Ruleset,
    *,
    include_warn: bool = True,
) -> None:
    findings = _leak.scan_text(text, prefix, ruleset, include_warn=include_warn)
    if findings:
        first = findings[0]
        raise ValueError(
            f"leak sanitizer refusal ({first.rule}) in {prefix}: {first.snippet!r}"
        )


def terminal_statuses_for(record_type: Optional[str]) -> FrozenSet[str]:
    """Return the canonical terminal status set for ``record_type`` (spec 95cah-bic45 R-03)."""
    if record_type == "ipd":
        return frozenset(_plans.TERMINAL)
    if record_type == "spec":
        return frozenset(("implemented", "superseded"))
    if record_type == "backlog":
        return frozenset(("done",))
    if record_type == "research":
        return frozenset(("archive",))
    return frozenset()


def _is_allowed_terminal_oq_event(ev: Mapping[str, Any]) -> bool:
    """True only for opt-in migration oq_open/oq_resolve/oq_defer appends on terminal logs."""
    op = ev.get("op")
    if op not in ("oq_open", "oq_resolve", "oq_defer"):
        return False
    overrides = ev.get("overrides") or ()
    if _TERMINAL_OQ_MIGRATION_OVERRIDE not in overrides:
        return False
    if "resolution" in ev:
        res = ev.get("resolution")
        if not isinstance(res, Mapping) or res.get("resolution_source") != "migration":
            return False
    return True


def _check_oq_text_field(
    field_name: str,
    value: str,
    *,
    ruleset: "_leak.Ruleset",
    migration_import: bool,
    skip_leak_check: bool,
) -> None:
    """Validate one multiline-capable oq_* text field against control, bidi, path, and leak rules."""
    if not migration_import:
        if _qschema.has_disallowed_control_chars(value):
            raise ValueError(f"{field_name} contains disallowed control characters")
        if _BIDI_OVERRIDE_RE.search(value):
            raise ValueError(
                f"{field_name} contains disallowed bidirectional override/isolate characters"
            )
        _check_no_absolute_paths_in_text(field_name, value)
    if not skip_leak_check:
        _check_leak_sanitizer(
            value, field_name, ruleset, include_warn=not migration_import
        )


def _validate_oq_new_event(
    ev: Mapping[str, Any],
    *,
    repo_root: Path,
    ruleset: "_leak.Ruleset",
    migration_import: bool,
    skip_leak_check: bool,
) -> None:
    """Run writer-side text, path, and leak checks across all R-02 fields of an oq_* event."""
    op = ev.get("op")
    if op in ("oq_open", "oq_revise"):
        question = ev.get("question")
        if isinstance(question, Mapping):
            for key in (
                "subject_and_purpose",
                "evidence_none_reason",
                "recommendation_absence_reason",
                "uncertainty",
                "owner",
                "carrier_declined",
            ):
                val = question.get(key)
                if isinstance(val, str):
                    _check_oq_text_field(
                        key,
                        val,
                        ruleset=ruleset,
                        migration_import=migration_import,
                        skip_leak_check=skip_leak_check,
                    )
            ev_list = question.get("evidence")
            if isinstance(ev_list, list):
                for idx, item in enumerate(ev_list):
                    if isinstance(item, str):
                        _check_oq_text_field(
                            f"evidence[{idx}]",
                            item,
                            ruleset=ruleset,
                            migration_import=migration_import,
                            skip_leak_check=skip_leak_check,
                        )
            opts = question.get("options")
            if isinstance(opts, list):
                for idx, opt in enumerate(opts):
                    if isinstance(opt, Mapping):
                        for subkey in ("label", "description"):
                            subval = opt.get(subkey)
                            if isinstance(subval, str):
                                _check_oq_text_field(
                                    f"options[{idx}].{subkey}",
                                    subval,
                                    ruleset=ruleset,
                                    migration_import=migration_import,
                                    skip_leak_check=skip_leak_check,
                                )
            rec = question.get("recommendation")
            if isinstance(rec, Mapping):
                rec_reason = rec.get("reason")
                if isinstance(rec_reason, str):
                    _check_oq_text_field(
                        "recommendation.reason",
                        rec_reason,
                        ruleset=ruleset,
                        migration_import=migration_import,
                        skip_leak_check=skip_leak_check,
                    )
            fids = question.get("finding_ids")
            if isinstance(fids, list):
                for idx, fid in enumerate(fids):
                    if isinstance(fid, str):
                        _check_oq_text_field(
                            f"finding_ids[{idx}]",
                            fid,
                            ruleset=ruleset,
                            migration_import=migration_import,
                            skip_leak_check=skip_leak_check,
                        )
            cev = question.get("carrier_evidence")
            if cev is not None:
                _validate_path_value(
                    cev,
                    repo_root,
                    "carrier_evidence",
                    root_label="repository root",
                    ruleset=ruleset,
                    migration_import=migration_import,
                    skip_leak_check=skip_leak_check,
                )
        if op == "oq_revise":
            bcr = ev.get("blocking_change_reason")
            if isinstance(bcr, str):
                _check_oq_text_field(
                    "blocking_change_reason",
                    bcr,
                    ruleset=ruleset,
                    migration_import=migration_import,
                    skip_leak_check=skip_leak_check,
                )
    elif op in ("oq_resolve", "oq_defer"):
        res = ev.get("resolution")
        if isinstance(res, Mapping):
            for key in ("answer", "reason", "defer_trigger"):
                val = res.get(key)
                if isinstance(val, str):
                    _check_oq_text_field(
                        key,
                        val,
                        ruleset=ruleset,
                        migration_import=migration_import,
                        skip_leak_check=skip_leak_check,
                    )
        if op == "oq_defer":
            cdec = ev.get("carrier_declined")
            if isinstance(cdec, str):
                _check_oq_text_field(
                    "carrier_declined",
                    cdec,
                    ruleset=ruleset,
                    migration_import=migration_import,
                    skip_leak_check=skip_leak_check,
                )
            cev = ev.get("carrier_evidence")
            if cev is not None:
                _validate_path_value(
                    cev,
                    repo_root,
                    "carrier_evidence",
                    root_label="repository root",
                    ruleset=ruleset,
                    migration_import=migration_import,
                    skip_leak_check=skip_leak_check,
                )


def _check_path_safety(
    p_str: str,
    root: Path,
    label: str,
    *,
    root_label: str = "records root",
) -> None:
    if not isinstance(p_str, str):
        raise ValueError(f"{label} must be a string")
    if not p_str or not p_str.strip() or p_str == ".":
        raise ValueError(f"{label} must be a non-empty relative path (not '.')")
    p = Path(p_str)
    if (
        p.is_absolute()
        or p_str.startswith("/")
        or p_str.startswith("\\")
        or _WINDOWS_DRIVE_RE.match(p_str)
    ):
        raise ValueError(f"{label} must be relative: {p_str!r}")
    if ".." in p.parts:
        raise ValueError(f"{label} must not contain '..' segments: {p_str!r}")
    try:
        resolved = (root / p).resolve()
        resolved_root = root.resolve()
        if resolved_root not in resolved.parents:
            raise ValueError(f"{label} must resolve inside {root_label}: {p_str!r}")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"failed to resolve {label} {p_str!r}: {exc}") from exc


def _resolve_repo_root(
    records_root: Path,
    repo_root: Optional[Union[str, Path]] = None,
) -> Path:
    """Resolve repository root from explicit arg, standard .aw/.agents layout, owner, or git root."""
    if repo_root is not None:
        return Path(repo_root)
    abs_records = Path(os.path.abspath(records_root))
    if abs_records.name == "records" and abs_records.parent.name in (".aw", ".agents"):
        return abs_records.parent.parent
    return (
        _proj_ctx.record_owner_root(records_root)
        or _proj_ctx.record_git_root(records_root)
        or records_root
    )


def _validate_path_value(
    p_str: Any,
    root: Path,
    label: str,
    *,
    root_label: str,
    ruleset: "_leak.Ruleset",
    migration_import: bool,
    skip_leak_check: bool = False,
) -> None:
    """Validate one path string against single-line safety, root containment, and leak rules."""
    if not isinstance(p_str, str):
        raise ValueError(f"{label} must be a string")
    _check_string_safety(label, p_str, prose=False, migration_import=migration_import)
    _check_path_safety(p_str, root, label, root_label=root_label)
    if not skip_leak_check:
        _check_leak_sanitizer(p_str, label, ruleset)


#: Field values that are prose or carry a list, so they take the prose length class rather than the
#: 300-character single-line bound: `approval` embeds the approval `--message` (24nef-poc55 D-03), and
#: `item_dependencies`/`graduated_to`/`from_backlog` grow with their edge count.
_PROSE_FIELDS: FrozenSet[str] = frozenset(
    (
        "close_evidence",
        "gate_summary",
        "approval",
        "item_dependencies",
        "graduated_to",
        "from_backlog",
    )
)


_WRITER_RULESET_CACHE: Dict[Tuple[Any, ...], "_leak.Ruleset"] = {}
_WRITER_RULESET_CACHE_MAX = 64


def _stat_sig(path: Path) -> Optional[Tuple[int, int]]:
    try:
        st = path.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _writer_ruleset_cache_key(repo_root: Path) -> Tuple[Any, ...]:
    import socket as _socket

    resolved = _core._resolved_root(repo_root)
    git_entry = resolved / ".git"
    git_cfg_sig = _stat_sig(git_entry / "config")
    git_entry_sig: Any = None
    if git_cfg_sig is None and git_entry.is_file():
        try:
            raw_gd = git_entry.read_text(encoding="utf-8").strip()
            if raw_gd.startswith("gitdir:"):
                gd_path = Path(raw_gd.split(":", 1)[1].strip())
                if not gd_path.is_absolute():
                    gd_path = (resolved / gd_path).resolve()
                git_entry_sig = (
                    _stat_sig(git_entry),
                    _stat_sig(gd_path / "config"),
                    _stat_sig(gd_path.parent.parent / "config"),
                )
        except OSError:
            git_entry_sig = _stat_sig(git_entry)
    allowlist_path = _leak.resolve_allowlist_path(resolved)
    hints_path = _leak._config_dir() / _leak.USER_HINTS_FILENAME
    try:
        home_dir = Path.home()
    except Exception:
        home_dir = None
    home_gitconfig = _stat_sig(home_dir / ".gitconfig") if home_dir else None
    xdg_cfg = os.environ.get("XDG_CONFIG_HOME")
    xdg_gitconfig = (
        _stat_sig(Path(xdg_cfg) / "git" / "config")
        if xdg_cfg
        else (_stat_sig(home_dir / ".config" / "git" / "config") if home_dir else None)
    )
    try:
        hostname = _socket.gethostname()
    except Exception:
        hostname = ""
    return (
        str(resolved),
        hostname,
        os.environ.get("HOME"),
        os.environ.get("USERPROFILE"),
        os.environ.get("USER"),
        os.environ.get("USERNAME"),
        os.environ.get("XDG_CONFIG_HOME"),
        os.environ.get("AW_CONFIG_DIR"),
        os.environ.get("AW_HOME"),
        os.environ.get("GIT_CONFIG"),
        os.environ.get("GIT_CONFIG_GLOBAL"),
        os.environ.get("GIT_CONFIG_SYSTEM"),
        os.environ.get("GIT_CONFIG_NOSYSTEM"),
        os.environ.get("GIT_CONFIG_PARAMETERS"),
        os.environ.get("GIT_CONFIG_COUNT"),
        git_cfg_sig,
        git_entry_sig,
        str(allowlist_path),
        _stat_sig(allowlist_path),
        str(hints_path),
        _stat_sig(hints_path),
        home_gitconfig,
        xdg_gitconfig,
    )


def _writer_ruleset(repo_root: Path) -> "_leak.Ruleset":
    """The leak ruleset the writer scans with: every `fail` rule plus every auto-derived `warn`
    token EXCEPT sibling checkout directory names.

    Spec 4.2 lists what the writer refuses: session ids, command lines, absolute or home paths, user
    names and host names. A sibling directory name is none of those - whether inside `.aw/worktrees/`
    (where siblings are plan id6 lane dirs, 24nef-poc55 D-02) or in a normal workspace (where a sibling
    repo such as `../uri` would otherwise substring-refuse valid model identifiers like
    `uri/its_direct/...` and ordinary words like `during` or `security`). Sibling names remain
    advisory-only in `leak_sanitizer.derive_warn_tokens` for `aw check-local-leaks`."""
    cache_key: Optional[Tuple[Any, ...]] = None
    try:
        cache_key = _writer_ruleset_cache_key(repo_root)
        cached = _WRITER_RULESET_CACHE.get(cache_key)
        if cached is not None:
            return _leak.Ruleset(
                fail=dict(cached.fail),
                warn=dict(cached.warn),
                allow_line_substrings=cached.allow_line_substrings,
            )
    except Exception:
        cache_key = None

    try:
        derived = _leak.derive_warn_tokens(repo_root)
    except Exception:
        derived = None
    ruleset = _leak.build_ruleset(repo_root, include_warn=True, derived_tokens=derived)
    if derived is not None:
        for tok, reason in derived.items():
            if reason == "sibling checkout dir name":
                ruleset.warn.pop(f"derived:{tok}", None)
    if cache_key is not None:
        if len(_WRITER_RULESET_CACHE) >= _WRITER_RULESET_CACHE_MAX:
            _WRITER_RULESET_CACHE.clear()
        _WRITER_RULESET_CACHE[cache_key] = _leak.Ruleset(
            fail=dict(ruleset.fail),
            warn=dict(ruleset.warn),
            allow_line_substrings=ruleset.allow_line_substrings,
        )
    return ruleset


_REPLAY_RULESET_CACHE: Dict[Tuple[Any, ...], "_leak.Ruleset"] = {}
_REPLAY_RULESET_CACHE_MAX = 64


def _replay_ruleset(repo_root: Optional[Path]) -> "_leak.Ruleset":
    """Return a cached portable fail-only leak ruleset for ``replay()`` (spec 34yef-mak44 R-12).

    Uses ``include_warn=False`` so machine-local username or hostname warn tokens never
    reject valid committed logs across clones, and works when ``repo_root`` is ``None``.
    """
    if repo_root is None:
        return _leak.Ruleset(
            fail=dict(_leak._FAIL_PATTERNS),
            allow_line_substrings=_leak._ALLOWED_LINE_SUBSTRINGS,
        )
    cache_key: Optional[Tuple[Any, ...]] = None
    try:
        resolved = _core._resolved_root(repo_root)
        allowlist_path = _leak.resolve_allowlist_path(resolved)
        hints_path = _leak._config_dir() / _leak.USER_HINTS_FILENAME
        cache_key = (
            str(resolved),
            str(allowlist_path),
            _stat_sig(allowlist_path),
            str(hints_path),
            _stat_sig(hints_path),
        )
        cached = _REPLAY_RULESET_CACHE.get(cache_key)
        if cached is not None:
            return _leak.Ruleset(
                fail=dict(cached.fail),
                warn={},
                allow_line_substrings=cached.allow_line_substrings,
            )
    except Exception:
        cache_key = None

    rs = _leak.build_ruleset(repo_root, include_warn=False)
    if cache_key is not None:
        if len(_REPLAY_RULESET_CACHE) >= _REPLAY_RULESET_CACHE_MAX:
            _REPLAY_RULESET_CACHE.clear()
        _REPLAY_RULESET_CACHE[cache_key] = _leak.Ruleset(
            fail=dict(rs.fail),
            warn={},
            allow_line_substrings=rs.allow_line_substrings,
        )
    return rs


def _validate_finalize_path(
    p_str: Any,
    label: str,
    *,
    repo_root: Optional[Path] = None,
    ruleset: Optional["_leak.Ruleset"] = None,
    include_warn: bool = True,
    skip_leak_check: bool = False,
) -> None:
    """Validate one repository-relative path inside an ``op: finalize`` payload (spec 34yef-mak44 R-12)."""
    if not isinstance(p_str, str):
        raise ValueError(f"{label} must be a string")
    if not p_str or not p_str.strip() or p_str == ".":
        raise ValueError(f"{label} must be a non-empty relative path (not '.')")
    if p_str != p_str.strip():
        raise ValueError(
            f"{label} must not have leading or trailing whitespace: {p_str!r}"
        )
    _check_string_safety(label, p_str, prose=False, migration_import=False)
    p = Path(p_str)
    if (
        p.is_absolute()
        or p_str.startswith("/")
        or p_str.startswith("\\")
        or _FINALIZE_DRIVE_LETTER_RE.match(p_str)
        or _WINDOWS_DRIVE_RE.match(p_str)
    ):
        raise ValueError(f"{label} must be repository-relative: {p_str!r}")
    if ".." in p.parts or ".." in p_str.replace("\\", "/").split("/"):
        raise ValueError(f"{label} must not contain '..' segments: {p_str!r}")
    if repo_root is not None:
        try:
            resolved = (repo_root / p).resolve()
            resolved_root = repo_root.resolve()
            if resolved_root not in resolved.parents:
                raise ValueError(
                    f"{label} must resolve inside repository root: {p_str!r}"
                )
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"failed to resolve {label} {p_str!r}: {exc}") from exc
    if not skip_leak_check and ruleset is not None:
        _check_leak_sanitizer(p_str, label, ruleset, include_warn=include_warn)


def _validate_finalize_event(
    ev: Mapping[str, Any],
    *,
    artifact_type: Optional[str],
    repo_root: Optional[Path] = None,
    ruleset: Optional["_leak.Ruleset"] = None,
    include_warn: bool = True,
    migration_import: bool = False,
    skip_leak_check: bool = False,
) -> None:
    """Validate structural, schema, and R-12 security/privacy rules for an ``op: finalize`` event."""
    if artifact_type is not None and artifact_type != "ipd":
        raise ValueError(
            f"op 'finalize' is only allowed for artifact_type 'ipd', got {artifact_type!r}"
        )

    schema = OP_PAYLOAD_SCHEMAS["finalize"]
    for req_key, (req_type, _required) in schema.items():
        if req_key not in ev:
            raise ValueError(f"finalize event missing required key '{req_key}'")
        val = ev[req_key]
        if not isinstance(val, req_type):
            raise ValueError(
                f"finalize event '{req_key}' must be {_format_type_spec(req_type)}, "
                f"got {type(val).__name__}"
            )

    # 1. changed_paths: strictly sorted unique repo-relative paths with valid change kinds
    prev_cp_path: Optional[str] = None
    for idx, cp in enumerate(ev["changed_paths"]):
        if not isinstance(cp, dict):
            raise ValueError(
                f"finalize changed_paths[{idx}] must be a dict, got {type(cp).__name__}"
            )
        change = cp.get("change")
        if not isinstance(change, str) or change not in FINALIZE_CHANGE_KINDS:
            raise ValueError(
                f"finalize changed_paths[{idx}] invalid change {change!r}; "
                f"expected one of {sorted(FINALIZE_CHANGE_KINDS)}"
            )
        expected_keys = (
            frozenset(("path", "change", "from_path"))
            if change == "renamed"
            else frozenset(("path", "change"))
        )
        cp_keys = frozenset(cp.keys())
        if cp_keys != expected_keys:
            missing = sorted(expected_keys - cp_keys)
            extra = sorted(cp_keys - expected_keys)
            if change == "renamed" and "from_path" in missing:
                raise ValueError(
                    f"finalize changed_paths[{idx}] with change='renamed' requires 'from_path'"
                )
            if change != "renamed" and "from_path" in extra:
                raise ValueError(
                    f"finalize changed_paths[{idx}] with change={change!r} must not include 'from_path'"
                )
            raise ValueError(
                f"finalize changed_paths[{idx}] invalid keys (missing={missing}, extra={extra})"
            )
        cp_path = cp["path"]
        _validate_finalize_path(
            cp_path,
            f"finalize.changed_paths[{idx}].path",
            repo_root=repo_root,
            ruleset=ruleset,
            include_warn=include_warn,
            skip_leak_check=skip_leak_check,
        )
        if prev_cp_path is not None:
            if cp_path == prev_cp_path:
                raise ValueError(
                    f"finalize changed_paths contains duplicate path: {cp_path!r}"
                )
            if cp_path < prev_cp_path:
                raise ValueError(
                    f"finalize changed_paths must be strictly sorted by path: "
                    f"{cp_path!r} follows {prev_cp_path!r}"
                )
        prev_cp_path = cp_path
        if change == "renamed":
            from_path = cp["from_path"]
            _validate_finalize_path(
                from_path,
                f"finalize.changed_paths[{idx}].from_path",
                repo_root=repo_root,
                ruleset=ruleset,
                include_warn=include_warn,
                skip_leak_check=skip_leak_check,
            )
            if from_path == cp_path:
                raise ValueError(
                    f"finalize changed_paths[{idx}] renamed 'from_path' must differ from 'path': {cp_path!r}"
                )

    # 2. scope_result and path-with-reason exception lists
    sr = ev["scope_result"]
    if sr not in _FINALIZE_SCOPE_RESULTS:
        raise ValueError(
            f"finalize invalid scope_result {sr!r}; "
            f"expected one of {tuple(sorted(_FINALIZE_SCOPE_RESULTS))}"
        )

    for list_name in ("out_of_scope_paths", "widened_paths"):
        for idx, entry in enumerate(ev[list_name]):
            if not isinstance(entry, dict):
                raise ValueError(
                    f"finalize {list_name}[{idx}] must be a dict, got {type(entry).__name__}"
                )
            ekeys = frozenset(entry.keys())
            if ekeys != _FINALIZE_PATH_REASON_KEYS:
                missing = sorted(_FINALIZE_PATH_REASON_KEYS - ekeys)
                extra = sorted(ekeys - _FINALIZE_PATH_REASON_KEYS)
                raise ValueError(
                    f"finalize {list_name}[{idx}] must have exact keys ('path', 'reason') "
                    f"(missing={missing}, extra={extra})"
                )
            _validate_finalize_path(
                entry["path"],
                f"finalize.{list_name}[{idx}].path",
                repo_root=repo_root,
                ruleset=ruleset,
                include_warn=include_warn,
                skip_leak_check=skip_leak_check,
            )
            reason = entry["reason"]
            if not isinstance(reason, str):
                raise ValueError(
                    f"finalize {list_name}[{idx}].reason must be a string, "
                    f"got {type(reason).__name__}"
                )
            reason_label = f"finalize.{list_name}[{idx}].reason"
            if _qschema.has_disallowed_control_chars(reason):
                raise ValueError(
                    f"artifact_meta: {reason_label} must not contain control characters"
                )
            if _BIDI_OVERRIDE_RE.search(reason):
                raise ValueError(
                    f"artifact_meta: {reason_label} must not contain control characters"
                )
            if len(reason) > _att.MAX_PROSE_DESCRIPTIVE_LEN:
                raise ValueError(
                    f"artifact_meta: {reason_label} exceeds maximum length of "
                    f"{_att.MAX_PROSE_DESCRIPTIVE_LEN} characters "
                    f"({len(reason)} > {_att.MAX_PROSE_DESCRIPTIVE_LEN})"
                )
            _check_no_absolute_paths_in_text(reason_label, reason)
            if not skip_leak_check and ruleset is not None:
                _check_leak_sanitizer(
                    reason,
                    reason_label,
                    ruleset,
                    include_warn=include_warn,
                )

    # 3. items: strict closed-key execution and validation items, zero prose keys
    seen_item_ids: Set[str] = set()
    for idx, item in enumerate(ev["items"]):
        if not isinstance(item, dict):
            raise ValueError(
                f"finalize items[{idx}] must be a dict, got {type(item).__name__}"
            )
        item_id = item.get("item_id")
        if not isinstance(item_id, str) or not item_id or item_id != item_id.strip():
            raise ValueError(
                f"finalize items[{idx}].item_id must be a non-empty trimmed string"
            )
        _check_string_safety(
            f"finalize.items[{idx}].item_id",
            item_id,
            prose=False,
            migration_import=False,
        )
        if item_id in seen_item_ids:
            raise ValueError(f"finalize items contains duplicate item_id: {item_id!r}")
        seen_item_ids.add(item_id)

        item_kind = item.get("item_kind")
        ikeys = frozenset(item.keys())
        if item_kind == "execution":
            if ikeys != _FINALIZE_EXEC_ITEM_KEYS:
                missing = sorted(_FINALIZE_EXEC_ITEM_KEYS - ikeys)
                extra = sorted(ikeys - _FINALIZE_EXEC_ITEM_KEYS)
                raise ValueError(
                    f"finalize items[{idx}] execution item has invalid keys "
                    f"(missing={missing}, extra={extra})"
                )
            exec_state = item["execution_state"]
            if (
                not isinstance(exec_state, str)
                or exec_state not in _ipd_schema.EXEC_STATES
            ):
                raise ValueError(
                    f"finalize items[{idx}] invalid execution_state {exec_state!r}; "
                    f"expected one of {sorted(_ipd_schema.EXEC_STATES)}"
                )
        elif item_kind == "validation":
            if ikeys != _FINALIZE_VALID_ITEM_KEYS:
                missing = sorted(_FINALIZE_VALID_ITEM_KEYS - ikeys)
                extra = sorted(ikeys - _FINALIZE_VALID_ITEM_KEYS)
                raise ValueError(
                    f"finalize items[{idx}] validation item has invalid keys "
                    f"(missing={missing}, extra={extra})"
                )
            validates = item["validates"]
            if not isinstance(validates, list):
                raise ValueError(
                    f"finalize items[{idx}].validates must be a list, "
                    f"got {type(validates).__name__}"
                )
            for v_idx, v_target in enumerate(validates):
                if (
                    not isinstance(v_target, str)
                    or not v_target
                    or v_target != v_target.strip()
                ):
                    raise ValueError(
                        f"finalize items[{idx}].validates[{v_idx}] must be a non-empty trimmed string"
                    )
                _check_string_safety(
                    f"finalize.items[{idx}].validates[{v_idx}]",
                    v_target,
                    prose=False,
                    migration_import=False,
                )
            res_val = item["result"]
            if (
                not isinstance(res_val, str)
                or res_val not in _ipd_schema.VALIDATION_RESULTS
            ):
                raise ValueError(
                    f"finalize items[{idx}] invalid result {res_val!r}; "
                    f"expected one of {sorted(_ipd_schema.VALIDATION_RESULTS)}"
                )
            verif = item["verification"]
            if not isinstance(verif, dict):
                raise ValueError(
                    f"finalize items[{idx}].verification must be a dict, "
                    f"got {type(verif).__name__}"
                )
            vkeys = frozenset(verif.keys())
            if vkeys != _FINALIZE_VERIFICATION_KEYS:
                missing = sorted(_FINALIZE_VERIFICATION_KEYS - vkeys)
                extra = sorted(vkeys - _FINALIZE_VERIFICATION_KEYS)
                raise ValueError(
                    f"finalize items[{idx}].verification has invalid keys "
                    f"(missing={missing}, extra={extra})"
                )
            ev_present = verif["evidence_present"]
            if not isinstance(ev_present, bool):
                raise ValueError(
                    f"finalize items[{idx}].verification.evidence_present must be bool, "
                    f"got {type(ev_present).__name__}"
                )
            ev_digest = verif["evidence_digest"]
            if ev_present is False:
                if ev_digest is not None:
                    raise ValueError(
                        f"finalize items[{idx}].verification.evidence_digest must be null "
                        f"when evidence_present is false, got {ev_digest!r}"
                    )
            else:
                if not isinstance(ev_digest, str) or not _FINALIZE_SHA256_RE.match(
                    ev_digest
                ):
                    raise ValueError(
                        f"finalize items[{idx}].verification.evidence_digest must be a "
                        f"64-char lowercase hex SHA-256 string when evidence_present is true, "
                        f"got {ev_digest!r}"
                    )
            vv = verif["verifier_verdict"]
            if not isinstance(vv, str) or vv not in FINALIZE_VERIFIER_VERDICTS:
                raise ValueError(
                    f"finalize items[{idx}].verification invalid verifier_verdict {vv!r}; "
                    f"expected one of {sorted(FINALIZE_VERIFIER_VERDICTS)}"
                )
            db = verif["decided_by"]
            if not isinstance(db, str) or db not in FINALIZE_DECIDED_BY:
                raise ValueError(
                    f"finalize items[{idx}].verification invalid decided_by {db!r}; "
                    f"expected one of {sorted(FINALIZE_DECIDED_BY)}"
                )
            dec = verif["decision"]
            if not isinstance(dec, str) or dec not in FINALIZE_DECISIONS:
                raise ValueError(
                    f"finalize items[{idx}].verification invalid decision {dec!r}; "
                    f"expected one of {sorted(FINALIZE_DECISIONS)}"
                )
        else:
            raise ValueError(
                f"finalize items[{idx}] invalid item_kind {item_kind!r}; "
                "expected 'execution' or 'validation'"
            )

    # 4. turns: strictly sorted unique positive integers (excluding bool)
    prev_turn: Optional[int] = None
    for idx, t_seq in enumerate(ev["turns"]):
        if isinstance(t_seq, bool) or not isinstance(t_seq, int) or t_seq < 1:
            raise ValueError(
                f"finalize turns[{idx}] must be an integer >= 1 (not bool), got {t_seq!r}"
            )
        if prev_turn is not None:
            if t_seq == prev_turn:
                raise ValueError(f"finalize turns contains duplicate seq: {t_seq}")
            if t_seq < prev_turn:
                raise ValueError(
                    f"finalize turns must be strictly sorted ascending: {t_seq} follows {prev_turn}"
                )
        prev_turn = t_seq


def _turn_identity_key(ev: Mapping[str, Any]) -> Tuple[str, int, int, str, int]:
    """Return the unique turn-identity 5-tuple for an ``op: turn`` event (spec 11dih-koc76 R-01)."""
    return (
        str(ev["run_id"]),
        int(ev["item_position"]),
        int(ev["attempt"]),
        str(ev["turn_role"]),
        int(ev["turn_index"]),
    )


def _parse_turn_utc_timestamp(label: str, value: Any) -> datetime.datetime:
    """Validate and parse a UTC ISO-8601 timestamp string for ``op: turn``."""
    if not isinstance(value, str) or not _RFC3339_RE.match(value):
        raise ValueError(
            f"turn event '{label}' must be a valid UTC ISO-8601 timestamp, got {value!r}"
        )
    try:
        parsed = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(
            f"turn event '{label}' is not a valid calendar ISO-8601 timestamp: {value!r}"
        ) from exc
    if parsed.utcoffset() != datetime.timedelta(0):
        raise ValueError(
            f"turn event '{label}' must be in UTC (Z or +00:00), got {value!r}"
        )
    return parsed


def _validate_turn_string(
    label: str,
    value: Any,
    *,
    ruleset: Optional["_leak.Ruleset"] = None,
    include_warn: bool = True,
    skip_leak_check: bool = False,
) -> str:
    """Validate a required or present optional metadata string on an ``op: turn`` event."""
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"{label} must be a non-empty trimmed string, got {value!r}")
    _check_string_safety(label, value, prose=False, migration_import=False)
    _check_no_absolute_paths_in_text(label, value)
    if not skip_leak_check and ruleset is not None:
        _check_leak_sanitizer(value, label, ruleset, include_warn=include_warn)
    return value


def _validate_turn_money(
    label: str,
    obj: Any,
    *,
    ruleset: Optional["_leak.Ruleset"] = None,
    include_warn: bool = True,
    skip_leak_check: bool = False,
) -> Tuple[Decimal, str]:
    """Validate a canonical base-10 ``{amount, currency}`` money dict for ``op: turn``."""
    if not isinstance(obj, dict):
        raise ValueError(f"{label} must be a dict, got {type(obj).__name__}")
    ckeys = frozenset(obj.keys())
    if ckeys != _TURN_COST_KEYS:
        missing = sorted(_TURN_COST_KEYS - ckeys)
        extra = sorted(ckeys - _TURN_COST_KEYS)
        raise ValueError(
            f"{label} must have exact keys ('amount', 'currency') "
            f"(missing={missing}, extra={extra})"
        )
    raw_amount = obj["amount"]
    if not isinstance(
        raw_amount, str
    ) or not _turn_telemetry.CANONICAL_DECIMAL_RE.match(raw_amount):
        raise ValueError(
            f"{label}.amount must be a canonical non-negative base-10 decimal string "
            f"(no floats, no scientific notation, no trailing fractional zeros), got {raw_amount!r}"
        )
    try:
        dec_amount = Decimal(raw_amount)
    except InvalidOperation as exc:
        raise ValueError(
            f"{label}.amount is not a valid decimal: {raw_amount!r}"
        ) from exc
    raw_currency = obj["currency"]
    if not isinstance(raw_currency, str) or not _turn_telemetry.ISO_4217_RE.match(
        raw_currency
    ):
        raise ValueError(
            f"{label}.currency must be a 3-letter uppercase ISO 4217 code, got {raw_currency!r}"
        )
    _validate_turn_string(
        f"{label}.currency",
        raw_currency,
        ruleset=ruleset,
        include_warn=include_warn,
        skip_leak_check=skip_leak_check,
    )
    return dec_amount, raw_currency


def _validate_turn_event(
    ev: Mapping[str, Any],
    *,
    artifact_type: Optional[str],
    ruleset: Optional["_leak.Ruleset"] = None,
    include_warn: bool = True,
    skip_leak_check: bool = False,
) -> None:
    """Validate schema, numeric/currency/item invariants, and R-08 privacy for ``op: turn``."""
    if artifact_type is not None and artifact_type not in TURN_ARTIFACT_TYPES:
        raise ValueError(
            f"op 'turn' is not allowed for artifact_type {artifact_type!r}; "
            f"expected one of {sorted(TURN_ARTIFACT_TYPES)}"
        )

    # Actor rules (11dih-koc76 R-01): actor.tool required, actor.model strictly absent.
    actor = ev.get("actor")
    if not isinstance(actor, dict):
        raise ValueError(
            f"op 'turn' requires an 'actor' object, got {type(actor).__name__}"
        )
    actor_tool = actor.get("tool")
    if (
        not isinstance(actor_tool, str)
        or not actor_tool
        or actor_tool != actor_tool.strip()
    ):
        raise ValueError(
            "op 'turn' requires 'actor.tool' to be a non-empty trimmed driver/importer identifier"
        )
    _check_string_safety(
        "turn.actor.tool", actor_tool, prose=False, migration_import=False
    )
    _check_no_absolute_paths_in_text("turn.actor.tool", actor_tool)
    if "model" in actor:
        raise ValueError(
            "op 'turn' forbids 'actor.model'; record the executed model in payload key 'model'"
        )

    schema = OP_PAYLOAD_SCHEMAS["turn"]
    allowed_top_keys = _ENVELOPE_KEYS | frozenset(schema.keys())
    for k in ev:
        if k not in allowed_top_keys:
            raise ValueError(f"unknown payload key '{k}' for op 'turn'")

    for key, (req_type, is_required) in schema.items():
        if key not in ev:
            if is_required:
                raise ValueError(f"turn event missing required key '{key}'")
            continue
        val = ev[key]
        if val is None:
            if is_required:
                raise ValueError(f"turn event '{key}' must not be null")
            raise ValueError(
                f"turn event optional key '{key}' must be omitted rather than null"
            )
        if isinstance(val, bool) or not isinstance(val, req_type):
            raise ValueError(
                f"turn event '{key}' must be {_format_type_spec(req_type)} (not bool), "
                f"got {type(val).__name__}"
            )

    # Required and optional metadata strings (R-08).
    _validate_turn_string(
        "turn.run_id",
        ev["run_id"],
        ruleset=ruleset,
        include_warn=include_warn,
        skip_leak_check=skip_leak_check,
    )
    _validate_turn_string(
        "turn.host",
        ev["host"],
        ruleset=ruleset,
        include_warn=include_warn,
        skip_leak_check=skip_leak_check,
    )
    for opt_str_key in ("model", "requested_model", "variant"):
        if opt_str_key in ev:
            _validate_turn_string(
                f"turn.{opt_str_key}",
                ev[opt_str_key],
                ruleset=ruleset,
                include_warn=include_warn,
                skip_leak_check=skip_leak_check,
            )

    # Positive / non-negative integer invariants.
    for pos_key in ("item_position", "attempt", "turn_index"):
        if ev[pos_key] < 1:
            raise ValueError(
                f"turn event '{pos_key}' must be >= 1, got {ev[pos_key]!r}"
            )
    turn_step_count: int = ev["step_count"]
    if turn_step_count < 0:
        raise ValueError(
            f"turn event 'step_count' must be >= 0, got {turn_step_count!r}"
        )
    if ev["attribution_errors"] < 0:
        raise ValueError(
            f"turn event 'attribution_errors' must be >= 0, got {ev['attribution_errors']!r}"
        )

    # Closed enums.
    if ev["turn_role"] not in _TURN_ROLES_SET:
        raise ValueError(
            f"turn event invalid turn_role {ev['turn_role']!r}; "
            f"expected one of {list(_turn_telemetry.TURN_ROLES)}"
        )
    if ev["outcome"] not in TURN_OUTCOMES:
        raise ValueError(
            f"turn event invalid outcome {ev['outcome']!r}; "
            f"expected one of {sorted(TURN_OUTCOMES)}"
        )
    if ev["attribution"] != "self-reported":
        raise ValueError(
            f"turn event 'attribution' must be 'self-reported', got {ev['attribution']!r}"
        )

    # UTC timestamps and wall_seconds coupling.
    started_dt = _parse_turn_utc_timestamp("started_at", ev["started_at"])
    has_ended_at = "ended_at" in ev
    if has_ended_at:
        ended_dt = _parse_turn_utc_timestamp("ended_at", ev["ended_at"])
        if ended_dt < started_dt:
            raise ValueError(
                f"turn event 'ended_at' ({ev['ended_at']!r}) must be >= 'started_at' ({ev['started_at']!r})"
            )

    turn_wall_seconds: Optional[Union[int, float]] = None
    if "wall_seconds" in ev:
        if not has_ended_at:
            raise ValueError(
                "turn event 'wall_seconds' must be omitted when 'ended_at' is absent"
            )
        ws = ev["wall_seconds"]
        if not math.isfinite(ws) or ws < 0:
            raise ValueError(
                f"turn event 'wall_seconds' must be a finite non-negative number, got {ws!r}"
            )
        turn_wall_seconds = ws

    # Turn tokens: strict key allowlist, non-empty when present, non-negative ints.
    turn_tokens: Optional[Dict[str, int]] = None
    if "tokens" in ev:
        raw_tokens = ev["tokens"]
        if not raw_tokens:
            raise ValueError(
                "turn event 'tokens' must be omitted rather than an empty dict"
            )
        checked_tokens: Dict[str, int] = {}
        for tk, tval in raw_tokens.items():
            if not isinstance(tk, str) or tk not in TURN_TOKEN_KEYS:
                raise ValueError(
                    f"turn event unknown token key {tk!r}; "
                    f"expected subset of {sorted(TURN_TOKEN_KEYS)}"
                )
            if isinstance(tval, bool) or not isinstance(tval, int) or tval < 0:
                raise ValueError(
                    f"turn event tokens.{tk} must be a non-negative integer (not bool), "
                    f"got {tval!r}"
                )
            checked_tokens[tk] = tval
        turn_tokens = checked_tokens

    # Cost, cost_source, and price_rate_set invariants (11dih-koc76 R-04).
    has_cost = "cost" in ev
    has_cost_source = "cost_source" in ev
    if has_cost != has_cost_source:
        raise ValueError(
            "turn event 'cost' and 'cost_source' must appear together or both be omitted"
        )
    turn_cost_dec: Optional[Decimal] = None
    turn_cost_currency: Optional[str] = None
    if has_cost:
        turn_cost_dec, turn_cost_currency = _validate_turn_money(
            "turn.cost",
            ev["cost"],
            ruleset=ruleset,
            include_warn=include_warn,
            skip_leak_check=skip_leak_check,
        )
        cs = ev["cost_source"]
        if cs not in TURN_COST_SOURCES:
            raise ValueError(
                f"turn event invalid cost_source {cs!r}; "
                f"expected one of {sorted(TURN_COST_SOURCES)}"
            )
        if cs == "priced":
            if "price_rate_set" not in ev:
                raise ValueError(
                    "turn event requires 'price_rate_set' when cost_source is 'priced'"
                )
            _validate_turn_string(
                "turn.price_rate_set",
                ev["price_rate_set"],
                ruleset=ruleset,
                include_warn=include_warn,
                skip_leak_check=skip_leak_check,
            )
        else:
            if "price_rate_set" in ev:
                raise ValueError(
                    "turn event forbids 'price_rate_set' when cost_source is 'host-recorded'"
                )
    elif "price_rate_set" in ev:
        raise ValueError(
            "turn event forbids 'price_rate_set' when 'cost' and 'cost_source' are absent"
        )

    # Items array and exact reconciliation (11dih-koc76 R-03).
    items = ev["items"]
    if not items:
        raise ValueError("turn event 'items' must be a non-empty list")

    turn_token_key_set: Optional[FrozenSet[str]] = (
        frozenset(turn_tokens.keys()) if turn_tokens is not None else None
    )
    seen_item_ids: Set[str] = set()
    sum_steps = 0
    sum_tokens: Dict[str, int] = (
        {tk: 0 for tk in turn_tokens} if turn_tokens is not None else {}
    )
    sum_cost = Decimal("0")
    sum_wall_dec = Decimal("0")
    sum_wall_float = 0.0

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(
                f"turn event items[{idx}] must be a dict, got {type(item).__name__}"
            )
        ikeys = frozenset(item.keys())
        missing_ik = sorted(_TURN_ITEM_REQUIRED_KEYS - ikeys)
        extra_ik = sorted(ikeys - _TURN_ITEM_ALL_KEYS)
        if missing_ik or extra_ik:
            raise ValueError(
                f"turn event items[{idx}] has invalid keys "
                f"(missing={missing_ik}, extra={extra_ik})"
            )

        item_id = _validate_turn_string(
            f"turn.items[{idx}].item_id",
            item["item_id"],
            ruleset=ruleset,
            include_warn=include_warn,
            skip_leak_check=skip_leak_check,
        )
        if item_id != "unattributed" and not _turn_telemetry.VALID_AW_ITEM_ID_RE.match(
            item_id
        ):
            raise ValueError(
                f"turn event items[{idx}].item_id must be 'E-*', 'V-*', or 'unattributed', "
                f"got {item_id!r}"
            )
        if item_id in seen_item_ids:
            raise ValueError(
                f"turn event items contains duplicate item_id: {item_id!r}"
            )
        seen_item_ids.add(item_id)

        it_steps = item["step_count"]
        if isinstance(it_steps, bool) or not isinstance(it_steps, int) or it_steps < 0:
            raise ValueError(
                f"turn event items[{idx}].step_count must be a non-negative integer (not bool), "
                f"got {it_steps!r}"
            )
        sum_steps += it_steps

        # items[].tokens
        if turn_token_key_set is None:
            if "tokens" in item:
                raise ValueError(
                    f"turn event items[{idx}] must omit 'tokens' when turn 'tokens' is absent"
                )
        else:
            if "tokens" not in item:
                raise ValueError(
                    f"turn event items[{idx}] requires 'tokens' matching turn 'tokens' keys"
                )
            it_tok = item["tokens"]
            if not isinstance(it_tok, dict):
                raise ValueError(
                    f"turn event items[{idx}].tokens must be a dict, got {type(it_tok).__name__}"
                )
            it_tok_keys = frozenset(it_tok.keys())
            if it_tok_keys != turn_token_key_set:
                missing_tk = sorted(turn_token_key_set - it_tok_keys)
                extra_tk = sorted(it_tok_keys - turn_token_key_set)
                raise ValueError(
                    f"turn event items[{idx}].tokens keys must match turn tokens keys "
                    f"(missing={missing_tk}, extra={extra_tk})"
                )
            for tk, tval in it_tok.items():
                if isinstance(tval, bool) or not isinstance(tval, int) or tval < 0:
                    raise ValueError(
                        f"turn event items[{idx}].tokens.{tk} must be a non-negative integer "
                        f"(not bool), got {tval!r}"
                    )
                sum_tokens[tk] += tval

        # items[].cost
        if turn_cost_dec is None:
            if "cost" in item:
                raise ValueError(
                    f"turn event items[{idx}] must omit 'cost' when turn 'cost' is absent"
                )
        else:
            if "cost" not in item:
                raise ValueError(
                    f"turn event items[{idx}] requires 'cost' when turn 'cost' is present"
                )
            it_cost_dec, it_cost_cur = _validate_turn_money(
                f"turn.items[{idx}].cost",
                item["cost"],
                ruleset=ruleset,
                include_warn=include_warn,
                skip_leak_check=skip_leak_check,
            )
            if it_cost_cur != turn_cost_currency:
                raise ValueError(
                    f"turn event items[{idx}].cost.currency ({it_cost_cur!r}) must match "
                    f"turn cost.currency ({turn_cost_currency!r})"
                )
            sum_cost += it_cost_dec

        # items[].wall_seconds
        if turn_wall_seconds is None:
            if "wall_seconds" in item:
                raise ValueError(
                    f"turn event items[{idx}] must omit 'wall_seconds' when turn 'wall_seconds' is absent"
                )
        else:
            if "wall_seconds" not in item:
                raise ValueError(
                    f"turn event items[{idx}] requires 'wall_seconds' when turn 'wall_seconds' is present"
                )
            it_ws = item["wall_seconds"]
            if (
                isinstance(it_ws, bool)
                or not isinstance(it_ws, (int, float))
                or not math.isfinite(it_ws)
                or it_ws < 0
            ):
                raise ValueError(
                    f"turn event items[{idx}].wall_seconds must be a finite non-negative number "
                    f"(not bool), got {it_ws!r}"
                )
            sum_wall_dec += Decimal(repr(it_ws))
            sum_wall_float += float(it_ws)

    # Exact totals reconciliation.
    if sum_steps != turn_step_count:
        raise ValueError(
            f"turn event items step_count sum ({sum_steps}) does not equal turn step_count ({turn_step_count})"
        )
    if turn_tokens is not None:
        for tk, expected_tval in turn_tokens.items():
            if sum_tokens[tk] != expected_tval:
                raise ValueError(
                    f"turn event items tokens.{tk} sum ({sum_tokens[tk]}) does not equal "
                    f"turn tokens.{tk} ({expected_tval})"
                )
    if turn_cost_dec is not None and sum_cost != turn_cost_dec:
        raise ValueError(
            f"turn event items cost sum ({sum_cost}) does not equal turn cost ({turn_cost_dec})"
        )
    if turn_wall_seconds is not None:
        turn_wall_dec = Decimal(repr(turn_wall_seconds))
        if sum_wall_dec != turn_wall_dec and not math.isclose(
            sum_wall_float, float(turn_wall_seconds), rel_tol=0.0, abs_tol=1e-6
        ):
            raise ValueError(
                f"turn event items wall_seconds sum ({sum_wall_float}) does not equal "
                f"turn wall_seconds ({turn_wall_seconds})"
            )


def _validate_finalize_append_group(
    artifact_type: str,
    app_evs: Sequence[Mapping[str, Any]],
    *,
    prior_status: Optional[str] = None,
) -> None:
    """Enforce per-append placement rules for ``op: finalize`` (spec 34yef-mak44 R-01)."""
    finalize_evs = [e for e in app_evs if e.get("op") == "finalize"]
    if not finalize_evs:
        return
    if artifact_type != "ipd":
        raise ValueError(
            f"op 'finalize' is only allowed for artifact_type 'ipd', got {artifact_type!r}"
        )
    if len(finalize_evs) > 1:
        raise ValueError("at most one 'finalize' event is allowed per append")
    exec_transitions = [
        e for e in app_evs if e.get("op") == "transition" and e.get("to") == "executed"
    ]
    if not exec_transitions:
        raise ValueError(
            "op 'finalize' must be paired with a 'transition' to 'executed' in the same append"
        )
    if prior_status is not None and prior_status in _plans.TERMINAL:
        raise ValueError(
            f"op 'finalize' is not allowed on an already-terminal plan ({prior_status!r}) "
            "without reopening first via allow-terminal-reopen"
        )
    for t_ev in exec_transitions:
        from_s = t_ev.get("from")
        if from_s is None or from_s in _plans.TERMINAL:
            raise ValueError(
                f"op 'finalize' requires a 'transition' to 'executed' from a non-terminal "
                f"status, got from={from_s!r}"
            )


def validate_new_events(
    artifact_type: str,
    events: List[Dict[str, Any]],
    *,
    records_root: Path,
    repo_root: Optional[Union[str, Path]] = None,
    migration_import: bool = False,
    ruleset: Optional["_leak.Ruleset"] = None,
    skip_leak_check: bool = False,
) -> None:
    """Run writer-side refusals on events to be committed."""
    records_root = Path(records_root)
    repo_root = _resolve_repo_root(records_root, repo_root)

    # Build ruleset with include_warn=True once per call (or reuse caller-supplied ruleset)
    if ruleset is None:
        ruleset = _writer_ruleset(repo_root)

    seen_turn_identities: Set[Tuple[str, int, int, str, int]] = set()

    for ev in events:
        validate_event(ev, artifact_type)

        # Spec 34yef-mak44 R-10: refuse NEW op: set or op: unset of finalize-owned scope fields
        # (replay() continues accepting historical 45xew-rij49 logs and migration imports).
        if not migration_import:
            ev_op = ev.get("op")
            if ev_op == "set" and isinstance(ev.get("fields"), dict):
                for fk in ("scope_result", "out_of_scope_paths", "widened_paths"):
                    if fk in ev["fields"]:
                        raise ValueError(
                            f"refuse op 'set' of finalize-owned field {fk!r}; "
                            "record scope outcomes via op: finalize (spec 34yef-mak44 R-10)"
                        )
            elif ev_op == "unset" and isinstance(ev.get("fields"), list):
                for fk in ev["fields"]:
                    if fk in ("scope_result", "out_of_scope_paths", "widened_paths"):
                        raise ValueError(
                            f"refuse op 'unset' of finalize-owned field {fk!r}; "
                            "record scope outcomes via op: finalize (spec 34yef-mak44 R-10)"
                        )

        # Actor checks
        actor = ev["actor"]
        for ak, av in actor.items():
            if isinstance(av, str):
                _check_string_safety(
                    f"actor.{ak}", av, prose=False, migration_import=migration_import
                )
                _check_no_absolute_paths_in_text(f"actor.{ak}", av)
                if not skip_leak_check:
                    _check_leak_sanitizer(av, f"actor.{ak}", ruleset)

        # Message checks
        msg = ev.get("message")
        if msg:
            _check_string_safety(
                "message", msg, prose=True, migration_import=migration_import
            )
            _check_no_absolute_paths_in_text("message", msg)
            if not skip_leak_check:
                _check_leak_sanitizer(msg, "message", ruleset)

        # Path checks on event envelope (records-root-relative)
        if "path" in ev and ev["path"] is not None:
            _validate_path_value(
                ev["path"],
                records_root,
                f"{ev['op']}.path",
                root_label="records root",
                ruleset=ruleset,
                migration_import=migration_import,
                skip_leak_check=skip_leak_check,
            )

        # Payload checks
        if ev["op"] == "legacy":
            line_val = ev.get("line")
            if isinstance(line_val, str):
                # leak scan still runs on imported legacy lines (warn rules do not refuse import)
                if not skip_leak_check:
                    _check_leak_sanitizer(
                        line_val,
                        "legacy.line",
                        ruleset,
                        include_warn=not migration_import,
                    )
                if not migration_import:
                    _check_string_safety(
                        "legacy.line", line_val, prose=True, migration_import=False
                    )
        elif ev["op"] == "review":
            verdict = ev.get("verdict")
            if verdict:
                _check_string_safety(
                    "verdict", verdict, prose=False, migration_import=migration_import
                )
            leg_verdict = ev.get("legacy_verdict")
            if leg_verdict and isinstance(leg_verdict, str):
                if not skip_leak_check:
                    _check_leak_sanitizer(
                        leg_verdict,
                        "legacy_verdict",
                        ruleset,
                        include_warn=not migration_import,
                    )
                if not migration_import:
                    _check_string_safety(
                        "legacy_verdict",
                        leg_verdict,
                        prose=False,
                        migration_import=False,
                    )
            fs = ev.get("findings_summary")
            if fs:
                _check_string_safety(
                    "findings_summary",
                    fs,
                    prose=True,
                    migration_import=migration_import,
                )
        elif ev["op"] == "review_rebind":
            if "review_ref" in ev:
                rref = ev["review_ref"]
                _check_string_safety(
                    "review_ref", rref, prose=False, migration_import=migration_import
                )
                _check_no_absolute_paths_in_text("review_ref", rref)
                if not skip_leak_check:
                    _check_leak_sanitizer(rref, "review_ref", ruleset)
        elif ev["op"] in OQ_OPS:
            _validate_oq_new_event(
                ev,
                repo_root=repo_root,
                ruleset=ruleset,
                migration_import=migration_import,
                skip_leak_check=skip_leak_check,
            )
        elif ev["op"] == "finalize":
            _validate_finalize_event(
                ev,
                artifact_type=artifact_type,
                repo_root=repo_root,
                ruleset=ruleset,
                include_warn=not migration_import,
                migration_import=migration_import,
                skip_leak_check=skip_leak_check,
            )
        elif ev["op"] == "turn":
            _validate_turn_event(
                ev,
                artifact_type=artifact_type,
                ruleset=ruleset,
                include_warn=not migration_import,
                skip_leak_check=skip_leak_check,
            )
            tid = _turn_identity_key(ev)
            if tid in seen_turn_identities:
                raise ValueError(
                    f"duplicate turn identity in batch: "
                    f"(run_id={tid[0]!r}, item_position={tid[1]}, attempt={tid[2]}, "
                    f"turn_role={tid[3]!r}, turn_index={tid[4]})"
                )
            seen_turn_identities.add(tid)

        # Fields string safety
        fields = ev.get("fields")
        if isinstance(fields, dict):
            for fk, fv in fields.items():
                if fk in ("out_of_scope_paths", "widened_paths"):
                    if not isinstance(fv, list):
                        raise ValueError(f"fields.{fk} must be a list")
                    for item in fv:
                        if isinstance(item, dict):
                            p_val = item.get("path")
                            if "reason" in item and item["reason"] is not None:
                                r_val = item["reason"]
                                if not isinstance(r_val, str):
                                    raise ValueError(
                                        f"fields.{fk} item 'reason' must be a string"
                                    )
                                if not skip_leak_check:
                                    _check_leak_sanitizer(
                                        r_val, f"fields.{fk}.reason", ruleset
                                    )
                        elif isinstance(item, str):
                            p_val = item
                        else:
                            raise ValueError(
                                f"fields.{fk} entries must be dict or str, got {type(item).__name__}"
                            )
                        _validate_path_value(
                            p_val,
                            repo_root,
                            f"fields.{fk}",
                            root_label="repository root",
                            ruleset=ruleset,
                            migration_import=migration_import,
                            skip_leak_check=skip_leak_check,
                        )
                elif fk == "path":
                    _validate_path_value(
                        fv,
                        records_root,
                        "fields.path",
                        root_label="records root",
                        ruleset=ruleset,
                        migration_import=migration_import,
                        skip_leak_check=skip_leak_check,
                    )
                elif isinstance(fv, str):
                    is_prose = fk in _PROSE_FIELDS
                    _check_string_safety(
                        fk, fv, prose=is_prose, migration_import=migration_import
                    )
                    if not skip_leak_check:
                        _check_leak_sanitizer(
                            fv,
                            f"fields.{fk}",
                            ruleset,
                            include_warn=(
                                not migration_import or fk == "short_description"
                            ),
                        )
                elif isinstance(fv, list):
                    is_prose = fk in _PROSE_FIELDS
                    for elem in fv:
                        if isinstance(elem, str):
                            _check_string_safety(
                                fk,
                                elem,
                                prose=is_prose,
                                migration_import=migration_import,
                            )
                            if not skip_leak_check:
                                _check_leak_sanitizer(
                                    elem,
                                    f"fields.{fk}",
                                    ruleset,
                                    include_warn=(
                                        not migration_import
                                        or fk == "short_description"
                                    ),
                                )
                        elif isinstance(elem, dict) and fk == "item_dependencies":
                            raw_val = elem.get("raw")
                            if isinstance(raw_val, str):
                                _check_string_safety(
                                    fk,
                                    raw_val,
                                    prose=is_prose,
                                    migration_import=migration_import,
                                )
                                if not skip_leak_check:
                                    _check_leak_sanitizer(
                                        raw_val,
                                        f"fields.{fk}",
                                        ruleset,
                                        include_warn=not migration_import,
                                    )
                        else:
                            raise ValueError(
                                f"fields.{fk} entries must be strings, got {type(elem).__name__}"
                            )

    # Append-group placement checks (e.g. op: finalize pairing, uniqueness, non-terminal source)
    grouped_new: Dict[int, List[Dict[str, Any]]] = {}
    for ev in events:
        grouped_new.setdefault(ev["append"], []).append(ev)
    for app_evs in grouped_new.values():
        _validate_finalize_append_group(artifact_type, app_evs)


# --------------------------------------------------------------------------------------
# 5. Structured Relationships (E-04)
# --------------------------------------------------------------------------------------


def parse_item_dependencies_field(
    value: Any,
) -> Tuple[str, List[Dict[str, Any]]]:
    """Parse Item-Dependencies into (declaration, conditions).

    Distinguishes absent (None), 'none', 'unresolved', and listed edges (string or parsed list).
    """
    if value is None:
        return "absent", []
    if isinstance(value, list):
        stored_list: List[Dict[str, Any]] = []
        for entry in value:
            if not isinstance(entry, dict):
                raise ValueError(
                    f"malformed Item-Dependencies list entry: expected dict, got {type(entry).__name__}"
                )
            cond = entry.get("condition")
            ttype = entry.get("target_type")
            tid6 = entry.get("target_id6")
            raw = entry.get("raw")
            if (
                cond not in ("executed", "exists", "state")
                or not isinstance(ttype, str)
                or not isinstance(tid6, str)
                or not isinstance(raw, str)
            ):
                raise ValueError(f"malformed Item-Dependencies edge dict: {entry!r}")
            stored_list.append(
                {
                    "condition": cond,
                    "target_type": ttype,
                    "required_status": entry.get("required_status"),
                    "target_id6": tid6,
                    "raw": raw,
                }
            )
        return ("listed", stored_list) if stored_list else ("none", [])
    v = str(value).strip()
    if v == "none":
        return "none", []
    if v == "unresolved":
        return "unresolved", []
    edges, ready, err = _ipd_schema.parse_item_dependencies(v)
    if err:
        raise ValueError(f"malformed Item-Dependencies: {err}")
    stored_edges = [
        {
            "condition": e.kind,
            "target_type": e.target_type,
            "required_status": e.status,
            "target_id6": e.id6,
            "raw": e.canonical(),
        }
        for e in edges
    ]
    return "listed", stored_edges


def parse_graduated_to(value: Any) -> List[str]:
    """Parse graduated_to preserving duplicate and malformed declarations for diagnosis."""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x) for x in value]
    if isinstance(value, str):
        v = value.strip()
        if not v:
            return []
        return [tok.strip() for tok in v.split(",") if tok.strip()]
    return [str(value)]


# --------------------------------------------------------------------------------------
# 6. Replay Engine (E-05, E-06, 4.3, 4.4)
# --------------------------------------------------------------------------------------


@dataclasses.dataclass
class State:
    id6: str
    type: str
    status: Optional[str] = None
    path: Optional[str] = None
    title: Optional[str] = None
    short_description: Optional[str] = None
    set_id: Optional[str] = None
    order_nn: Optional[int] = None
    filename_date: Optional[str] = None
    created_day: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    last_history_day: Optional[str] = None
    last_seq: int = 0
    valid: int = 1
    defect: Optional[str] = None
    fields: Dict[str, Any] = dataclasses.field(default_factory=dict)
    disposition: Optional[str] = None
    id_derived: bool = False
    legacy_raw_status: Optional[str] = None
    legacy_raw_set: Optional[str] = None
    loose_id: Optional[str] = None
    loose_status: Optional[str] = None
    loose_blocks_release: Optional[str] = None
    mirror_status: Optional[str] = None
    open_questions: Dict[str, Dict[str, Any]] = dataclasses.field(default_factory=dict)
    history_events: List[Dict[str, Any]] = dataclasses.field(default_factory=list)
    lineage: List[Dict[str, Any]] = dataclasses.field(default_factory=list)


_LINEAGE_RELATIONS: Tuple[str, ...] = (
    "from_backlog",
    "from_spec",
    "from_plan",
    "supersedes",
    "assessment_subject",
    "reused_from",
)
_LINEAGE_BULLET_KEYS: Dict[str, str] = {
    "From-Backlog": "from_backlog",
    "From-Spec": "from_spec",
    "From-Plan": "from_plan",
    "Supersedes": "supersedes",
    "Assessment-Subject": "assessment_subject",
    "Reused-From": "reused_from",
}
_LINEAGE_MD_LINK_RE = re.compile(r"\A\[([^\]]+)\]\([^)]+\)\Z")


def _resolve_lineage_parent_id(relation: str, raw_s: str) -> Optional[str]:
    """Resolve one lineage entry to a canonical parent artifact ID, or None.

    ``from_backlog`` delegates to ``ipd_schema.classify_source_link`` so comma-bearing
    scalar values and absent sentinels yield ``None``. ``reused_from`` strips the trailing
    ``@r<digits>`` revision suffix and validates the base artifact ID. Other relations accept
    an exact canonical artifact ID, a quote- or backtick-wrapped single ID, or a whole-string
    Markdown link ``[<id>](...)`` whose label is a valid canonical artifact ID, without
    scanning free prose.
    """
    if relation == "from_backlog":
        cls = _ipd_schema.classify_source_link(raw_s)
        return cls.id6 if cls.verdict == _ipd_schema.SOURCE_LINK_USABLE else None
    if relation == "reused_from":
        cleaned = raw_s.strip("\"'`").strip()
        m_rf = _REUSED_FROM_RE.match(cleaned)
        if m_rf:
            cand_id = m_rf.group(1)
            if _core.is_valid_artifact_id(cand_id):
                return cand_id
        return None
    if _core.is_valid_artifact_id(raw_s):
        return raw_s
    cleaned = raw_s.strip("\"'`").strip()
    if _core.is_valid_artifact_id(cleaned):
        return cleaned
    m = _LINEAGE_MD_LINK_RE.match(raw_s)
    if m:
        label = m.group(1).strip()
        if _core.is_valid_artifact_id(label):
            return label
    return None


def _project_lineage_rows(
    child_id6: str,
    values_by_relation: Mapping[str, Any],
) -> List[Dict[str, Any]]:
    """Project lineage field values into sorted canonical ``lineage`` rows."""
    rows: List[Dict[str, Any]] = []
    for rel_field in _LINEAGE_RELATIONS:
        rel_raw = values_by_relation.get(rel_field)
        if not rel_raw:
            continue
        seen_raws: Set[str] = set()
        if rel_field == "from_backlog":
            if isinstance(rel_raw, (list, tuple)):
                cls = _ipd_schema.classify_from_backlog(rel_raw)
                has_malformed_comma_elem = any(
                    isinstance(elem, str)
                    and "," in elem
                    and _ipd_schema.classify_from_backlog(elem).verdict
                    == _ipd_schema.SOURCE_LINK_MALFORMED
                    for elem in rel_raw
                )
                if cls.malformed_tokens or has_malformed_comma_elem:
                    for item in rel_raw:
                        if item is None:
                            continue
                        raw_s = str(item).strip()
                        if not raw_s or raw_s in seen_raws:
                            continue
                        seen_raws.add(raw_s)
                        rows.append(
                            {
                                "child_id6": child_id6,
                                "relation": rel_field,
                                "parent_raw": raw_s,
                                "parent_id6": None,
                            }
                        )
                else:
                    for item in rel_raw:
                        if item is None:
                            continue
                        raw_s = str(item).strip()
                        if not raw_s:
                            continue
                        elem_cls = _ipd_schema.classify_from_backlog(raw_s)
                        if elem_cls.verdict == _ipd_schema.SOURCE_LINK_USABLE:
                            for bid in elem_cls.ids:
                                if bid in seen_raws:
                                    continue
                                seen_raws.add(bid)
                                rows.append(
                                    {
                                        "child_id6": child_id6,
                                        "relation": rel_field,
                                        "parent_raw": bid,
                                        "parent_id6": bid,
                                    }
                                )
                        else:
                            if raw_s in seen_raws:
                                continue
                            seen_raws.add(raw_s)
                            rows.append(
                                {
                                    "child_id6": child_id6,
                                    "relation": rel_field,
                                    "parent_raw": raw_s,
                                    "parent_id6": None,
                                }
                            )
            else:
                raw_s = str(rel_raw).strip()
                if not raw_s:
                    continue
                cls = _ipd_schema.classify_from_backlog(rel_raw)
                if cls.verdict == _ipd_schema.SOURCE_LINK_USABLE:
                    for bid in cls.ids:
                        if bid in seen_raws:
                            continue
                        seen_raws.add(bid)
                        rows.append(
                            {
                                "child_id6": child_id6,
                                "relation": rel_field,
                                "parent_raw": bid,
                                "parent_id6": bid,
                            }
                        )
                else:
                    rows.append(
                        {
                            "child_id6": child_id6,
                            "relation": rel_field,
                            "parent_raw": raw_s,
                            "parent_id6": None,
                        }
                    )
            continue

        items: Iterable[Any] = (
            rel_raw if isinstance(rel_raw, (list, tuple)) else [rel_raw]
        )
        for item in items:
            if item is None:
                continue
            raw_s = str(item).strip()
            if not raw_s or raw_s in seen_raws:
                continue
            seen_raws.add(raw_s)
            rows.append(
                {
                    "child_id6": child_id6,
                    "relation": rel_field,
                    "parent_raw": raw_s,
                    "parent_id6": _resolve_lineage_parent_id(rel_field, raw_s),
                }
            )
    rows.sort(key=lambda r: (r["relation"], r["parent_raw"]))
    return rows


def _oq_payload_digest(question: Mapping[str, Any]) -> str:
    """Return the SHA-256 hex digest of canonical sorted JSON for an active question payload."""
    encoded = json.dumps(
        question, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _oq_recommendation_strength(question: Mapping[str, Any]) -> str:
    rec = question.get("recommendation")
    if isinstance(rec, Mapping) and rec.get("strength"):
        return str(rec["strength"])
    top = question.get("recommendation_strength")
    if isinstance(top, str) and top:
        return top
    return _qschema.RECOMMENDATION_STRENGTH_NONE


def _oq_summary(text: Any, *, max_len: int = 160) -> str:
    """Collapse open-question prose to one line and truncate to ``max_len`` characters."""
    if not isinstance(text, str):
        return ""
    return " ".join(text.split())[:max_len]


def replay(
    id6: str,
    artifact_type: str,
    lines: Iterable[Union[str, Dict[str, Any]]],
    *,
    records_root: Optional[Path] = None,
    migration_import: bool = False,
) -> Tuple[
    State, List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, List[Dict[str, Any]]]
]:
    """Replay an event log for an artifact.

    Returns:
      (State, field_changes, artifact_paths, projection_data)
    """
    validate_id6(id6)
    if artifact_type not in SUPPORTED_TYPES:
        raise ValueError(f"unknown artifact type: {artifact_type!r}")

    # Parse and sort lines by seq
    events: List[Dict[str, Any]] = []
    for raw in lines:
        ev = decode_line(raw) if isinstance(raw, str) else raw
        validate_envelope(ev)
        events.append(ev)

    events.sort(key=lambda e: e["seq"])

    # Initial shape check
    if not events:
        raise ValueError("bad-initial-event: empty event log")

    first = events[0]
    if first["seq"] == 0:
        if first["op"] != "checkpoint":
            raise ValueError(
                f"bad-initial-event: seq 0 must be checkpoint, got {first['op']!r}"
            )
    elif first["seq"] == 1:
        if first["op"] != "create":
            raise ValueError(
                f"bad-initial-event: seq 1 must be create, got {first['op']!r}"
            )
    else:
        raise ValueError(
            f"bad-initial-event: initial event must be seq 0 (checkpoint) or seq 1 (create), got seq {first['seq']}"
        )

    # Check for duplicate seq, seq gaps, later create/checkpoint
    expected_seq = first["seq"]
    seen_seqs: Set[int] = set()
    for ev in events:
        s = ev["seq"]
        if s in seen_seqs:
            raise ValueError(f"seq-duplicate: duplicate sequence number {s}")
        if s != expected_seq:
            raise ValueError(
                f"seq-gap: expected sequence number {expected_seq}, got {s}"
            )
        seen_seqs.add(s)
        expected_seq += 1
        if ev is not first and ev["op"] in ("create", "checkpoint"):
            raise ValueError(f"bad-initial-event: later {ev['op']} event at seq {s}")

    # Check append runs
    # Contiguous runs sharing append, at, and actor must have append == first seq of run
    idx = 0
    while idx < len(events):
        run_append = events[idx]["append"]
        run_at = events[idx]["at"]
        run_actor = events[idx]["actor"]
        first_seq = events[idx]["seq"]
        if run_append != first_seq:
            raise ValueError(
                f"append-mismatch: event at seq {first_seq} has append {run_append} != {first_seq}"
            )
        # Advance while sharing append
        j = idx + 1
        while j < len(events) and events[j]["append"] == run_append:
            if events[j]["at"] != run_at or events[j]["actor"] != run_actor:
                raise ValueError(
                    f"append-mismatch: events in append {run_append} have differing at/actor"
                )
            j += 1
        idx = j

    # Replay state
    state = State(id6=id6, type=artifact_type)
    field_changes: List[Dict[str, Any]] = []
    artifact_paths: List[Dict[str, Any]] = []
    reviews_rows: List[Dict[str, Any]] = []
    coverage_rows: List[Dict[str, Any]] = []
    scope_exceptions: List[Dict[str, Any]] = []
    changed_paths_rows: List[Dict[str, Any]] = []
    plan_items_rows: List[Dict[str, Any]] = []
    turns_rows: List[Dict[str, Any]] = []
    turn_items_rows: List[Dict[str, Any]] = []
    seen_turn_identities: Dict[Tuple[str, int, int, str, int], int] = {}
    dependencies_rows: List[Dict[str, Any]] = []
    lineage_rows: List[Dict[str, Any]] = []
    graduation_targets_rows: List[Dict[str, Any]] = []
    release_gates_rows: List[Dict[str, Any]] = []
    gates_row: Optional[Dict[str, Any]] = None
    actors_map: Dict[str, Dict[str, Any]] = {}
    oq_states: Dict[str, Dict[str, Any]] = {}
    oq_summaries: Dict[str, str] = {}
    replay_repo_root: Optional[Path] = (
        _resolve_repo_root(records_root) if records_root is not None else None
    )
    replay_leak_ruleset: Optional["_leak.Ruleset"] = None

    current_fields: Dict[str, Any] = {}
    current_status: Optional[str] = None
    created_at_val: Optional[str] = None
    updated_at_val: Optional[str] = None

    # Track appends to validate event-owned fields across appends
    append_events: Dict[int, List[Dict[str, Any]]] = {}
    for ev in events:
        append_events.setdefault(ev["append"], []).append(ev)

    for app_id, app_evs in append_events.items():
        # Look ahead in this append for transitions
        trans_ev = next((e for e in app_evs if e["op"] == "transition"), None)
        to_approved = trans_ev is not None and trans_ev.get("to") == "approved"
        from_approved = trans_ev is not None and trans_ev.get("from") == "approved"
        to_executed = trans_ev is not None and trans_ev.get("to") == "executed"
        trans_from = trans_ev.get("from") if trans_ev is not None else None
        trans_to = trans_ev.get("to") if trans_ev is not None else None
        backward_to_draft_or_review = trans_ev is not None and (
            (
                trans_to in ("draft", "to-review")
                and trans_from in ("reviewed", "approved", "auto-approved", "executed")
            )
            or (trans_from == "to-review" and trans_to == "draft")
        )
        _validate_finalize_append_group(
            artifact_type, app_evs, prior_status=current_status
        )

        for ev in app_evs:
            s = ev["seq"]
            op = ev["op"]
            at_str = ev["at"]
            actor_obj = ev["actor"]
            by_human = bool(ev.get("by_human", False))
            overrides = ev.get("overrides", [])

            # Actor registration
            actor_canon = json.dumps(actor_obj, sort_keys=True)
            actor_id = hashlib.sha256(actor_canon.encode("utf-8")).hexdigest()[:16]
            if actor_id not in actors_map:
                actors_map[actor_id] = {
                    "actor_id": actor_id,
                    "tool": actor_obj.get("tool"),
                    "ace": actor_obj.get("ace"),
                    "host": actor_obj.get("host"),
                    "model": actor_obj.get("model"),
                    "variant": actor_obj.get("variant"),
                    "run_id": actor_obj.get("run_id"),
                    "attempt": actor_obj.get("attempt"),
                }

            if s == 1 and op == "create":
                created_at_val = at_str
            if s > 0:
                updated_at_val = at_str

            # Op payload validation against schema
            validate_event(ev, artifact_type)

            # Path-bearing ops
            if op in ("create", "checkpoint", "rename"):
                if "path" not in ev:
                    raise ValueError(f"path-bearing op '{op}' without path")
                ev_path = ev["path"]
                verb_val = ev.get("verb") if op == "rename" else None
                artifact_paths.append(
                    {
                        "id6": id6,
                        "seq": s,
                        "path": ev_path,
                        "at": at_str,
                        "actor_id": actor_id,
                        "by_human": 1 if by_human else 0,
                        "op": op,
                        "verb": verb_val,
                    }
                )
                state.path = ev_path

            # Handling ops
            if op in ("create", "checkpoint"):
                fdict = ev.get("fields", {})
                # Check identity if given
                if "id" in fdict and fdict["id"] != id6:
                    raise ValueError(
                        f"identity-changed: declared id {fdict['id']!r} != {id6!r}"
                    )
                if "type" in fdict and fdict["type"] != artifact_type:
                    raise ValueError(
                        f"identity-changed: declared type {fdict['type']!r} != {artifact_type!r}"
                    )
                if "status" in fdict:
                    current_status = fdict["status"]
                    state.status = current_status

                for fk, fv in fdict.items():
                    if fk in ("id", "type"):
                        continue
                    old_v = current_fields.get(fk)
                    current_fields[fk] = fv
                    field_changes.append(
                        {
                            "id6": id6,
                            "seq": s,
                            "field": fk,
                            "old_value": json.dumps(old_v)
                            if old_v is not None
                            else None,
                            "new_value": json.dumps(fv),
                            "unset": 0,
                        }
                    )

            elif op == "transition":
                from_s = ev.get("from")
                to_s = ev["to"]
                if from_s != current_status:
                    raise ValueError(
                        f"transition-from-mismatch: expected from={current_status!r}, got {from_s!r}"
                    )
                ok, reason = validate_transition_edge(
                    artifact_type, from_s, to_s, overrides=overrides
                )
                if not ok:
                    raise ValueError(f"illegal-transition: {reason}")

                old_s = current_status
                current_status = to_s
                state.status = current_status
                field_changes.append(
                    {
                        "id6": id6,
                        "seq": s,
                        "field": "status",
                        "old_value": json.dumps(old_s) if old_s is not None else None,
                        "new_value": json.dumps(to_s),
                        "unset": 0,
                    }
                )
                # If transition carries path
                if "path" in ev:
                    ev_path = ev["path"]
                    artifact_paths.append(
                        {
                            "id6": id6,
                            "seq": s,
                            "path": ev_path,
                            "at": at_str,
                            "actor_id": actor_id,
                            "by_human": 1 if by_human else 0,
                            "op": op,
                            "verb": None,
                        }
                    )
                    state.path = ev_path

            elif op == "set":
                fdict = ev["fields"]
                for fk, fv in fdict.items():
                    if fk in ("status", "id", "type"):
                        raise ValueError(
                            f"refuse generic set of identity/status field: {fk!r}"
                        )
                    # Event-owned field checks
                    if fk in ("readiness", "review_depth"):
                        raise ValueError(f"refuse set of review-owned field {fk!r}")
                    if fk in ("coverage", "coverage_fingerprint"):
                        raise ValueError(f"refuse set of coverage-owned field {fk!r}")
                    if fk == "approval":
                        if not to_approved:
                            raise ValueError(
                                "set of approval outside transition to approved append"
                            )
                    if fk in ("scope_result", "out_of_scope_paths", "widened_paths"):
                        if not to_executed:
                            raise ValueError(
                                f"set of {fk!r} outside transition to executed append"
                            )

                    old_v = current_fields.get(fk)
                    current_fields[fk] = fv
                    field_changes.append(
                        {
                            "id6": id6,
                            "seq": s,
                            "field": fk,
                            "old_value": json.dumps(old_v)
                            if old_v is not None
                            else None,
                            "new_value": json.dumps(fv),
                            "unset": 0,
                        }
                    )

            elif op == "unset":
                fnames = ev["fields"]
                for fk in fnames:
                    if fk in ("status", "id", "type"):
                        raise ValueError(
                            f"refuse generic unset of identity/status field: {fk!r}"
                        )
                    if fk in ("readiness", "review_depth"):
                        if not backward_to_draft_or_review:
                            raise ValueError(
                                f"refuse unset of {fk!r} outside backward transition append"
                            )
                    if fk == "approval":
                        if not from_approved:
                            raise ValueError(
                                "refuse unset of approval outside transition away from approved"
                            )
                    if fk in ("scope_result", "out_of_scope_paths", "widened_paths"):
                        raise ValueError(f"refuse unset of finalize-owned field {fk!r}")

                    old_v = current_fields.pop(fk, None)
                    field_changes.append(
                        {
                            "id6": id6,
                            "seq": s,
                            "field": fk,
                            "old_value": json.dumps(old_v)
                            if old_v is not None
                            else None,
                            "new_value": None,
                            "unset": 1,
                        }
                    )

            elif op == "review":
                # Gate or refinement review
                rkind = ev["review_kind"]
                r_rnd = ev["round"]
                r_ref = ev.get("review_ref")
                verdict = ev.get("verdict")
                leg_verdict = ev.get("legacy_verdict")
                obs_day = ev.get("observed_day")
                readiness = ev.get("readiness")
                rdepth = ev.get("review_depth")
                fsummary = ev.get("findings_summary")
                reviewer = ev.get("reviewer")

                reviews_rows.append(
                    {
                        "subject_id6": id6,
                        "source_path": "",
                        "seq": s,
                        "review_ref": r_ref,
                        "round": r_rnd,
                        "review_kind": rkind,
                        "verdict": verdict,
                        "legacy_verdict": leg_verdict,
                        "observed_day": obs_day,
                        "readiness": readiness,
                        "review_depth": rdepth,
                        "findings_summary": fsummary,
                        "reviewer": reviewer,
                    }
                )

                if rkind == "gate":
                    if readiness:
                        current_fields["readiness"] = readiness
                    if rdepth:
                        current_fields["review_depth"] = rdepth

            elif op == "review_rebind":
                target_seq = ev["target_seq"]
                if target_seq >= s:
                    raise ValueError(
                        f"review_rebind target_seq {target_seq} must be strictly earlier than seq {s}"
                    )
                target_row = next(
                    (r for r in reviews_rows if r["seq"] == target_seq), None
                )
                if target_row is None:
                    raise ValueError(
                        f"review_rebind target_seq {target_seq} does not reference a prior review event"
                    )
                new_ref = ev["review_ref"].strip() if "review_ref" in ev else None
                for other in reviews_rows:
                    if (
                        other["seq"] != target_seq
                        and other["review_ref"] == new_ref
                        and other["round"] == target_row["round"]
                    ):
                        raise ValueError(
                            f"review_rebind collision: round {target_row['round']} is already bound "
                            f"to review_ref {new_ref!r} at seq {other['seq']}"
                        )
                target_row["review_ref"] = new_ref

            elif op == "coverage":
                cov = ev["coverage"]
                cov_fp = ev["coverage_fingerprint"]
                current_fields["coverage"] = cov
                current_fields["coverage_fingerprint"] = cov_fp
                coverage_rows.append(
                    {
                        "id6": id6,
                        "seq": s,
                        "coverage": cov,
                        "coverage_fingerprint": cov_fp,
                    }
                )

            elif op in ("note", "legacy"):
                # note and legacy change no field
                pass

            elif op == "oq_open":
                q_payload = ev["question"]
                qid = ev.get("qid") or q_payload["qid"]
                if q_payload.get("artifact_id") != id6:
                    raise ValueError(
                        f"oq_open question.artifact_id {q_payload.get('artifact_id')!r} "
                        f"does not match log artifact_id {id6!r}"
                    )
                if qid in oq_states:
                    raise ValueError(
                        f"oq_open duplicate qid {qid!r} (already {oq_states[qid]['status']!r})"
                    )
                oq_states[qid] = {
                    "status": "open",
                    "blocking": bool(q_payload["blocking"]),
                    "active_seq": s,
                    "resolution_seq": None,
                    "created_at": at_str,
                    "resolved_at": None,
                    "resolved_by": None,
                    "recommendation_strength": _oq_recommendation_strength(q_payload),
                    "set_id": str(q_payload.get("set_id", "")),
                    "payload_digest": _oq_payload_digest(q_payload),
                }
                oq_summaries[qid] = _oq_summary(
                    q_payload.get("subject_and_purpose", "")
                )

            elif op == "oq_revise":
                qid = ev["qid"]
                q_payload = ev["question"]
                if q_payload.get("artifact_id") != id6:
                    raise ValueError(
                        f"oq_revise question.artifact_id {q_payload.get('artifact_id')!r} "
                        f"does not match log artifact_id {id6!r}"
                    )
                if qid not in oq_states:
                    raise ValueError(f"oq_revise unknown qid {qid!r}")
                cur_oq = oq_states[qid]
                if cur_oq["status"] != "open":
                    raise ValueError(
                        f"oq_revise refused for non-open qid {qid!r} (status={cur_oq['status']!r})"
                    )
                prev_seq = ev["previous_seq"]
                if prev_seq != cur_oq["active_seq"]:
                    raise ValueError(
                        f"oq_revise previous_seq {prev_seq} does not match "
                        f"active_seq {cur_oq['active_seq']} for qid {qid!r}"
                    )
                new_blocking = bool(q_payload["blocking"])
                if cur_oq["blocking"] and not new_blocking:
                    bcr = ev.get("blocking_change_reason")
                    if not isinstance(bcr, str) or not bcr.strip():
                        raise ValueError(
                            f"oq_revise changing blocking from true to false for qid {qid!r} "
                            "requires a non-empty blocking_change_reason"
                        )
                oq_states[qid] = {
                    "status": "open",
                    "blocking": new_blocking,
                    "active_seq": s,
                    "resolution_seq": None,
                    "created_at": cur_oq["created_at"],
                    "resolved_at": None,
                    "resolved_by": None,
                    "recommendation_strength": _oq_recommendation_strength(q_payload),
                    "set_id": str(q_payload.get("set_id", "")),
                    "payload_digest": _oq_payload_digest(q_payload),
                }
                oq_summaries[qid] = _oq_summary(
                    q_payload.get("subject_and_purpose", "")
                )

            elif op == "oq_resolve":
                qid = ev["qid"]
                res = ev["resolution"]
                if qid not in oq_states:
                    raise ValueError(f"oq_resolve unknown qid {qid!r}")
                cur_oq = oq_states[qid]
                if cur_oq["status"] == "resolved":
                    raise ValueError(
                        f"oq_resolve refused: qid {qid!r} is already resolved"
                    )
                if res.get("resolved_by") == "evidence":
                    reason_str = (
                        res.get("reason").strip()
                        if isinstance(res.get("reason"), str)
                        else ""
                    )
                    if not reason_str or reason_str == _qschema.NO_REASON_GIVEN:
                        raise ValueError(
                            f"oq_resolve for qid {qid!r} with resolved_by='evidence' "
                            "requires a non-empty rule citation in reason"
                        )
                cur_oq["status"] = "resolved"
                cur_oq["resolution_seq"] = s
                cur_oq["resolved_at"] = res.get("resolved_at") or at_str
                cur_oq["resolved_by"] = res.get("resolved_by")

            elif op == "oq_defer":
                qid = ev["qid"]
                res = ev["resolution"]
                if qid not in oq_states:
                    raise ValueError(f"oq_defer unknown qid {qid!r}")
                cur_oq = oq_states[qid]
                if cur_oq["status"] != "open":
                    raise ValueError(
                        f"oq_defer refused for non-open qid {qid!r} (status={cur_oq['status']!r})"
                    )
                if cur_oq["blocking"]:
                    raise ValueError(f"oq_defer refused: qid {qid!r} has blocking=true")
                trig = res.get("defer_trigger")
                if not isinstance(trig, str) or not trig.strip():
                    raise ValueError(
                        f"oq_defer refused: qid {qid!r} requires a non-empty defer_trigger"
                    )
                cur_oq["status"] = "deferred"
                cur_oq["resolution_seq"] = s
                cur_oq["resolved_at"] = res.get("resolved_at")
                cur_oq["resolved_by"] = res.get("resolved_by")

            elif op == "finalize":
                if replay_leak_ruleset is None:
                    replay_leak_ruleset = _replay_ruleset(replay_repo_root)
                _validate_finalize_event(
                    ev,
                    artifact_type=artifact_type,
                    repo_root=replay_repo_root,
                    ruleset=replay_leak_ruleset,
                    include_warn=False,
                    migration_import=migration_import,
                    skip_leak_check=False,
                )
                for fk in ("scope_result", "out_of_scope_paths", "widened_paths"):
                    fv = ev[fk]
                    old_v = current_fields.get(fk)
                    current_fields[fk] = fv
                    field_changes.append(
                        {
                            "id6": id6,
                            "seq": s,
                            "field": fk,
                            "old_value": json.dumps(old_v)
                            if old_v is not None
                            else None,
                            "new_value": json.dumps(fv),
                            "unset": 0,
                        }
                    )
                oos_map: Dict[str, str] = {
                    entry["path"]: entry["reason"] for entry in ev["out_of_scope_paths"]
                }
                widened_map: Dict[str, str] = {
                    entry["path"]: entry["reason"] for entry in ev["widened_paths"]
                }
                for cp in ev["changed_paths"]:
                    cp_path = cp["path"]
                    changed_paths_rows.append(
                        {
                            "id6": id6,
                            "finalize_seq": s,
                            "path": cp_path,
                            "change": cp["change"],
                            "from_path": cp.get("from_path"),
                            "in_scope": 0 if cp_path in oos_map else 1,
                            "scope_reason": oos_map.get(cp_path)
                            or widened_map.get(cp_path)
                            or None,
                        }
                    )
                new_plan_items: List[Dict[str, Any]] = []
                for ordinal_idx, it in enumerate(ev["items"], start=1):
                    if it["item_kind"] == "execution":
                        new_plan_items.append(
                            {
                                "id6": id6,
                                "item_id": it["item_id"],
                                "item_kind": "execution",
                                "ordinal": ordinal_idx,
                                "validates": None,
                                "execution_state": it["execution_state"],
                                "result": None,
                                "evidence_present": None,
                                "evidence_digest": None,
                                "verifier_verdict": None,
                                "decided_by": None,
                                "decision": None,
                                "source": "finalize",
                                "finalize_seq": s,
                            }
                        )
                    else:
                        verif = it["verification"]
                        new_plan_items.append(
                            {
                                "id6": id6,
                                "item_id": it["item_id"],
                                "item_kind": "validation",
                                "ordinal": ordinal_idx,
                                "validates": json.dumps(it["validates"]),
                                "execution_state": None,
                                "result": it["result"],
                                "evidence_present": 1
                                if verif["evidence_present"]
                                else 0,
                                "evidence_digest": verif["evidence_digest"],
                                "verifier_verdict": verif["verifier_verdict"],
                                "decided_by": verif["decided_by"],
                                "decision": verif["decision"],
                                "source": "finalize",
                                "finalize_seq": s,
                            }
                        )
                plan_items_rows = new_plan_items

            elif op == "turn":
                _validate_turn_event(
                    ev,
                    artifact_type=artifact_type,
                    ruleset=None,
                    include_warn=False,
                    skip_leak_check=True,
                )
                tid = _turn_identity_key(ev)
                if tid in seen_turn_identities:
                    raise ValueError(
                        f"duplicate turn identity in log {id6!r} at seq {s} "
                        f"(already recorded at seq {seen_turn_identities[tid]}): "
                        f"(run_id={tid[0]!r}, item_position={tid[1]}, attempt={tid[2]}, "
                        f"turn_role={tid[3]!r}, turn_index={tid[4]})"
                    )
                seen_turn_identities[tid] = s
                tok = ev.get("tokens") or {}
                cost_obj = ev.get("cost")
                cost_amount = cost_obj["amount"] if isinstance(cost_obj, dict) else None
                cost_currency = (
                    cost_obj["currency"] if isinstance(cost_obj, dict) else None
                )
                wall_val = float(ev["wall_seconds"]) if "wall_seconds" in ev else None
                turns_rows.append(
                    {
                        "id6": id6,
                        "seq": s,
                        "run_id": ev["run_id"],
                        "item_position": ev["item_position"],
                        "attempt": ev["attempt"],
                        "turn_role": ev["turn_role"],
                        "turn_index": ev["turn_index"],
                        "host": ev["host"],
                        "model": ev.get("model"),
                        "requested_model": ev.get("requested_model"),
                        "variant": ev.get("variant"),
                        "started_at": ev["started_at"],
                        "ended_at": ev.get("ended_at"),
                        "wall_seconds": wall_val,
                        "step_count": ev["step_count"],
                        "tokens_input": tok.get("input"),
                        "tokens_output": tok.get("output"),
                        "tokens_cache_read": tok.get("cache_read"),
                        "tokens_cache_write": tok.get("cache_write"),
                        "tokens_reasoning": tok.get("reasoning"),
                        "tokens_total": tok.get("total"),
                        "cost_amount": cost_amount,
                        "cost_currency": cost_currency,
                        "cost_source": ev.get("cost_source"),
                        "price_rate_set": ev.get("price_rate_set"),
                        "outcome": ev["outcome"],
                        "attribution_errors": ev["attribution_errors"],
                    }
                )
                for it in ev["items"]:
                    it_tok = it.get("tokens") or {}
                    it_cost = it.get("cost")
                    it_cost_amount = (
                        it_cost["amount"] if isinstance(it_cost, dict) else None
                    )
                    it_cost_currency = (
                        it_cost["currency"] if isinstance(it_cost, dict) else None
                    )
                    it_wall = (
                        float(it["wall_seconds"]) if "wall_seconds" in it else None
                    )
                    turn_items_rows.append(
                        {
                            "id6": id6,
                            "turn_seq": s,
                            "item_id": it["item_id"],
                            "step_count": it["step_count"],
                            "tokens_input": it_tok.get("input"),
                            "tokens_output": it_tok.get("output"),
                            "tokens_cache_read": it_tok.get("cache_read"),
                            "tokens_cache_write": it_tok.get("cache_write"),
                            "tokens_reasoning": it_tok.get("reasoning"),
                            "tokens_total": it_tok.get("total"),
                            "cost_amount": it_cost_amount,
                            "cost_currency": it_cost_currency,
                            "wall_seconds": it_wall,
                        }
                    )

        # Post-append invariants check:
        # 1. Spec 34yef-mak44 R-01 / OQ-29: every IPD transition to 'executed' (except
        #    migration imports, historical 45xew-rij49 op: set scope appends per R-10,
        #    and orchestrator rollup retirements carrying a non-empty trimmed path)
        #    must be paired with op: finalize in the same append group.
        if artifact_type == "ipd" and not migration_import:
            exec_transitions = [
                e
                for e in app_evs
                if e.get("op") == "transition"
                and isinstance(e.get("to"), str)
                and _plans.normalize_status(e["to"]) == "executed"
            ]
            if exec_transitions:
                has_finalize = any(e.get("op") == "finalize" for e in app_evs)
                has_historical_scope_set = any(
                    e.get("op") == "set"
                    and isinstance(e.get("fields"), dict)
                    and bool(_FINALIZE_SCOPE_FIELDS & set(e["fields"]))
                    for e in app_evs
                )
                if not has_finalize and not has_historical_scope_set:
                    if not is_orchestrator_fields(current_fields):
                        raise ValueError(
                            f"bare non-orchestrator transition to 'executed' in append {app_id} "
                            "requires companion `op: finalize` (spec 34yef-mak44 R-01)"
                        )
                    all_have_rollup_path = all(
                        isinstance(te.get("path"), str)
                        and bool(te["path"].strip())
                        and te["path"] == te["path"].strip()
                        for te in exec_transitions
                    )
                    if not all_have_rollup_path:
                        raise ValueError(
                            f"orchestrator transition to 'executed' in append {app_id} requires "
                            "companion `op: finalize` or a non-empty trimmed rollup-retirement "
                            "`path` (spec 34yef-mak44 R-01 / OQ-29)"
                        )
        # 2. If transitioning away from approved, approval must not survive!
        if from_approved and "approval" in current_fields:
            raise ValueError(
                "approval must be unset in the append containing a transition away from approved"
            )
        # 3. If backward transition to draft or to-review, readiness must be unset!
        if backward_to_draft_or_review and "readiness" in current_fields:
            raise ValueError(
                "readiness must be unset in the append of a backward plan transition"
            )

    # Set final state properties
    state.status = current_status
    state.fields = current_fields
    state.open_questions = oq_states
    state.last_seq = events[-1]["seq"]
    state.created_at = created_at_val
    state.updated_at = updated_at_val
    state.filename_date = current_fields.get("filename_date")
    state.created_day = current_fields.get("created_day")
    state.last_history_day = current_fields.get("last_history_day")
    state.short_description = current_fields.get("short_description")
    state.title = current_fields.get("title")
    state.set_id = current_fields.get("set")
    ord_val = current_fields.get("order")
    if ord_val is not None:
        try:
            state.order_nn = int(ord_val)
        except (ValueError, TypeError):
            state.order_nn = None

    # Relationship and child table projections
    # scope_paths
    if "scope_paths" in current_fields:
        sp = current_fields["scope_paths"]
        if isinstance(sp, list):
            for i, p_val in enumerate(sp, start=1):
                scope_exceptions.append({})  # not exception
        # Let's project scope_paths
    raw_sp = current_fields.get("scope_paths")
    sp_list: List[Dict[str, Any]] = []
    if isinstance(raw_sp, list):
        for i, p_val in enumerate(raw_sp, start=1):
            sp_list.append({"id6": id6, "ordinal": i, "path": str(p_val)})
    elif isinstance(raw_sp, str) and raw_sp.strip():
        for i, p_val in enumerate(
            [tok.strip() for tok in raw_sp.split(",") if tok.strip()], start=1
        ):
            sp_list.append({"id6": id6, "ordinal": i, "path": p_val})

    # scope_exceptions (from out_of_scope_paths and widened_paths or scope_exceeded_raw)
    se_list: List[Dict[str, Any]] = []
    ordinal = 1
    for item in current_fields.get("out_of_scope_paths", []):
        p_val = item.get("path") if isinstance(item, dict) else str(item)
        r_val = item.get("reason", "") if isinstance(item, dict) else ""
        se_list.append(
            {
                "id6": id6,
                "ordinal": ordinal,
                "path": p_val,
                "reason": r_val,
                "exception_kind": "out-of-scope",
                "source": "finalize" if events[-1]["seq"] > 0 else "checkpoint",
            }
        )
        ordinal += 1
    for item in current_fields.get("widened_paths", []):
        p_val = item.get("path") if isinstance(item, dict) else str(item)
        r_val = item.get("reason", "") if isinstance(item, dict) else ""
        se_list.append(
            {
                "id6": id6,
                "ordinal": ordinal,
                "path": p_val,
                "reason": r_val,
                "exception_kind": "widened",
                "source": "finalize" if events[-1]["seq"] > 0 else "checkpoint",
            }
        )
        ordinal += 1

    # dependencies
    raw_dep_val = current_fields.get("item_dependencies")
    explicit_decl = current_fields.get("dependency_declaration")
    dep_decl, dep_edges = parse_item_dependencies_field(raw_dep_val)
    if (
        raw_dep_val is None or (isinstance(raw_dep_val, list) and not raw_dep_val)
    ) and explicit_decl in ("none", "unresolved"):
        dep_decl = explicit_decl
    current_fields["dependency_declaration"] = dep_decl
    for i, e in enumerate(dep_edges, start=1):
        dependencies_rows.append(
            {
                "dependent_id6": id6,
                "ordinal": i,
                "condition": e["condition"],
                "target_type": e["target_type"],
                "required_status": e["required_status"],
                "target_raw": e["raw"],
                "target_id6": e["target_id6"],
            }
        )

    # lineage (from_backlog, from_spec, from_plan, supersedes)
    lineage_rows = _project_lineage_rows(id6, current_fields)
    state.lineage = list(lineage_rows)

    # graduation_targets
    grad_to = parse_graduated_to(current_fields.get("graduated_to"))
    for i, g_raw in enumerate(grad_to, start=1):
        graduation_targets_rows.append(
            {
                "source_id6": id6,
                "ordinal": i,
                "target_raw": g_raw,
                "target_set_id": g_raw,  # resolved dynamically later
            }
        )

    # release_gates
    br_raw = current_fields.get("blocks_release")
    if br_raw:
        br_str = str(br_raw).strip()
        release_gates_rows.append(
            {
                "id6": id6,
                "release_raw": br_str,
                "release_id6": None,  # resolved dynamically later
            }
        )

    # gates
    gk = current_fields.get("gate_kind")
    gr = current_fields.get("gate_ref")
    gs = current_fields.get("gate_summary")
    if gk or gr or gs:
        gates_row = {
            "id6": id6,
            "gate_kind": gk,
            "gate_ref": gr,
            "gate_summary": gs,
        }

    open_questions_rows: List[Dict[str, Any]] = []
    eff_oq_set_id = state.set_id or ""
    eff_oq_status = state.status or ""
    for oq_qid, oq_entry in oq_states.items():
        open_questions_rows.append(
            {
                "artifact_id": id6,
                "qid": oq_qid,
                "set_id": eff_oq_set_id,
                "artifact_type": state.type,
                "artifact_status": eff_oq_status,
                "format": "v2",
                "status": oq_entry["status"],
                "blocking": 1 if oq_entry["blocking"] else 0,
                "recommendation_strength": oq_entry.get("recommendation_strength")
                or "none",
                "created_at": oq_entry.get("created_at"),
                "resolved_at": oq_entry.get("resolved_at"),
                "resolved_by": oq_entry.get("resolved_by"),
                "summary": oq_summaries.get(oq_qid, ""),
                "source_seq": oq_entry["active_seq"],
            }
        )

    projection_data: Dict[str, Any] = {
        "scope_paths": sp_list,
        "scope_exceptions": se_list,
        "changed_paths": changed_paths_rows,
        "plan_items": plan_items_rows,
        "turns": turns_rows,
        "turn_items": turn_items_rows,
        "dependencies": dependencies_rows,
        "lineage": lineage_rows,
        "graduation_targets": graduation_targets_rows,
        "release_gates": release_gates_rows,
        "gates": [gates_row] if gates_row else [],
        "reviews": reviews_rows,
        "coverage": coverage_rows,
        "open_questions": open_questions_rows,
        "actors": list(actors_map.values()),
        "events": [
            {
                "id6": id6,
                "seq": e["seq"],
                "append": e["append"],
                "op": e["op"],
                "at": e["at"],
                "actor_id": hashlib.sha256(
                    json.dumps(e["actor"], sort_keys=True).encode("utf-8")
                ).hexdigest()[:16],
                "by_human": 1 if e.get("by_human") else 0,
                "from_status": e.get("from"),
                "to_status": e.get("to"),
                "path": e.get("path"),
                "message": e.get("message"),
                "raw": encode_event(e),
            }
            for e in events
        ],
    }

    return state, field_changes, artifact_paths, projection_data


# --------------------------------------------------------------------------------------
# 6b. Shared LF/CRLF-only line-splitting helpers
# --------------------------------------------------------------------------------------


def _strip_lf_eol(line: str) -> str:
    """Strip a single trailing CRLF or LF line ending, preserving any bare CR."""
    if line.endswith("\r\n"):
        return line[:-2]
    if line.endswith("\n"):
        return line[:-1]
    return line


def _split_lf_lines(text: str) -> List[str]:
    """Split text into lines on LF/CRLF only, matching str.splitlines() on empty/trailing LF."""
    if not text:
        return []
    norm = text.replace("\r\n", "\n")
    parts = norm.split("\n")
    if norm.endswith("\n"):
        parts.pop()
    return parts


def _split_lf_lines_keepends(text: str) -> List[str]:
    """Split text on LF only while preserving exact LF/CRLF line endings."""
    if not text:
        return []
    parts = text.split("\n")
    if text.endswith("\n"):
        return [f"{part}\n" for part in parts[:-1]]
    out = [f"{part}\n" for part in parts[:-1]]
    out.append(parts[-1])
    return out


def _split_lf_bytes_keepends(data: bytes) -> List[bytes]:
    """Split bytes on LF only while preserving exact LF/CRLF line endings."""
    if not data:
        return []
    parts = data.split(b"\n")
    if data.endswith(b"\n"):
        return [part + b"\n" for part in parts[:-1]]
    out = [part + b"\n" for part in parts[:-1]]
    out.append(parts[-1])
    return out


def _first_lf_line(text: str) -> str:
    """Return the first LF/CRLF-delimited line of text without splitting the remainder."""
    if not text:
        return ""
    nl = text.find("\n")
    if nl == -1:
        return text
    if nl > 0 and text[nl - 1] == "\r":
        return text[: nl - 1]
    return text[:nl]


# --------------------------------------------------------------------------------------
# 7. Mirror Parsers (E-07)
# --------------------------------------------------------------------------------------

_MANAGED_PROMPT_COMMENT_RE = re.compile(
    r"\A<!--[ \t]*aw-managed-prompt:[ \t]*(.*?)[ \t]*-->"
)
_MANAGED_BANNER_LINE_RE = re.compile(r"\A<!--\s*aw-managed:.*?-->\r?\n?", re.DOTALL)
_LEADING_PROMPT_COMMENT_LINE_RE = re.compile(
    r"\A<!--\s*(?:aw-managed-prompt|aw-prompt):.*?-->\r?\n?", re.DOTALL
)


def render_in_file_mirror(
    id6: str,
    artifact_type: str,
    status: Optional[str] = None,
) -> str:
    """Render the canonical 4.1 / OQ-25 in-file mirror and banner for ``artifact_type``."""
    validate_id6(id6)
    if artifact_type == "prompt":
        eff_status = (status or "pending").strip()
        return (
            f"<!-- aw-managed-prompt: id: {id6} | status: {eff_status} "
            f". Pipeline metadata only; not part of the prompt. "
            f"Metadata: .aw/records/meta/{id6}.jsonl -->\n"
        )
    banner = (
        f"<!-- aw-managed: metadata lives in .aw/records/meta/{id6}.jsonl; "
        f"use `aw show {id6}`; agents read .aw/AGENT_QUICKSTART.md -->\n"
    )
    if artifact_type in ("walkthrough", "roadmap") or (
        artifact_type == "research" and not (status or "").strip()
    ):
        return f"---\nid: {id6}\n---\n{banner}"
    eff_status = (status or "draft").strip()
    return f"---\nid: {id6}\nstatus: {eff_status}\n---\n{banner}"


def render_review_mirror(
    subject_id: str,
    subject_type: str,
    review_ref: Optional[str] = None,
) -> str:
    """Render the canonical 4.1 / 4.1a in-file mirror and banner for a review file."""
    validate_id6(subject_id)
    stype = (subject_type or "").strip().lower()
    if not stype:
        raise ValueError("review mirror requires non-empty subject_type")
    fm_lines = [
        "---",
        f"subject: {subject_id}",
        f"subject_type: {stype}",
    ]
    if review_ref is not None and str(review_ref).strip():
        fm_lines.append(f"ref: {str(review_ref).strip()}")
    fm_lines.append("---")
    banner = (
        f"<!-- aw-managed: review metadata lives in .aw/records/meta/{subject_id}.jsonl; "
        f"use aw show {subject_id}; agents read .aw/AGENT_QUICKSTART.md -->\n"
    )
    return "\n".join(fm_lines) + "\n" + banner


_META_BULLET_LINE_RE = re.compile(r"^- [A-Za-z][A-Za-z0-9 _/-]*:(?:\s.*)?$")
_HEADING_H2_PLUS_RE = re.compile(r"^#{2,}\s")
DEFAULT_META_LOG_DIRS: Tuple[str, ...] = (".aw/records/meta", ".agents/meta")


def meta_log_id6_from_path(
    rel_path: str, *, extra_meta_dirs: Sequence[str] = ()
) -> Optional[str]:
    """Return the ``<id6>`` stem when ``rel_path`` is a direct child ``*.jsonl`` of a metadata log directory.

    Recognizes ``.aw/records/meta`` and ``.agents/meta`` plus any caller-supplied
    ``extra_meta_dirs`` (such as a custom ``project_records_dir`` layout), and rejects
    nested subpaths.
    """
    norm = (rel_path or "").replace("\\", "/").removeprefix("./").rstrip("/")
    if not norm.endswith(".jsonl"):
        return None
    if "/" in norm:
        parent, filename = norm.rsplit("/", 1)
    else:
        parent, filename = "", norm
    stem = filename[: -len(".jsonl")]
    if not stem or "/" in stem:
        return None
    allowed = set(DEFAULT_META_LOG_DIRS)
    for d in extra_meta_dirs:
        d_norm = (d or "").replace("\\", "/").removeprefix("./").rstrip("/")
        if d_norm == ".":
            d_norm = ""
        if d_norm:
            allowed.add(d_norm)
    if parent in allowed:
        return stem
    return None


def is_meta_log_path(rel_path: str, *, extra_meta_dirs: Sequence[str] = ()) -> bool:
    """Return True when ``rel_path`` is a direct child ``*.jsonl`` of a metadata log directory."""
    return meta_log_id6_from_path(rel_path, extra_meta_dirs=extra_meta_dirs) is not None


def _strip_leading_yaml_mirror(text: str) -> str:
    """Strip a leading ``---`` front-matter block and any immediately following ``aw-managed`` banner."""
    rest = text
    if rest.startswith("---\n") or rest.startswith("---\r\n"):
        lines = _split_lf_lines_keepends(rest)
        for idx in range(1, len(lines)):
            if _strip_lf_eol(lines[idx]).strip(" \t") == "---":
                rest = "".join(lines[idx + 1 :])
                break
    rest = _MANAGED_BANNER_LINE_RE.sub("", rest, count=1)
    return rest


def strip_legacy_metadata_for_create(text: str, registry_type: str) -> str:
    """Strip legacy metadata bullets or leading prompt comment so ``body`` holds clean prose."""
    clean = (text or "").lstrip("\ufeff")
    if registry_type == "prompt":
        return _LEADING_PROMPT_COMMENT_LINE_RE.sub("", clean, count=1)
    clean = _strip_leading_yaml_mirror(clean)
    lines = _split_lf_lines_keepends(clean)
    pre: List[str] = []
    rest: List[str] = []
    in_stripped_bullet = False
    hit_h2 = False
    for line in lines:
        if hit_h2:
            rest.append(line)
            continue
        stripped = _strip_lf_eol(line)
        if _HEADING_H2_PLUS_RE.match(stripped):
            hit_h2 = True
            rest.append(line)
            continue
        if _META_BULLET_LINE_RE.match(stripped):
            in_stripped_bullet = True
            continue
        if (
            in_stripped_bullet
            and (line.startswith(" ") or line.startswith("\t"))
            and stripped.strip(" \t")
        ):
            continue
        in_stripped_bullet = False
        pre.append(line)
    # Collapse excess blank lines left behind where the bullet block was removed.
    collapsed: List[str] = []
    prev_blank = False
    for line in pre:
        is_blank = not _strip_lf_eol(line).strip(" \t")
        if is_blank and (not collapsed or prev_blank):
            continue
        collapsed.append(line)
        prev_blank = is_blank
    return "".join(collapsed + rest)


def apply_in_file_mirror(
    text: str,
    id6: str,
    artifact_type: str,
    status: Optional[str] = None,
) -> str:
    """Replace or prepend the canonical 4.1 in-file mirror and banner on ``text``."""
    prefix = render_in_file_mirror(id6, artifact_type, status)
    if artifact_type == "prompt":
        body = _LEADING_PROMPT_COMMENT_LINE_RE.sub("", text.lstrip("\ufeff"), count=1)
        return prefix + body
    body = _strip_leading_yaml_mirror(text)
    return prefix + body


def parse_artifact_mirror(
    text: str, *, allow_statusless: bool = False
) -> Dict[str, Any]:
    """Parse standard artifact front matter (id and status, or id-only when opted in).

    Strict line grammar: by default, requires exactly two keys 'id' and 'status' in that
    order. When ``allow_statusless=True`` (used for research records), accepts either a
    1-key 'id' mirror (returning ``status: None``) or the standard 2-key 'id' and
    'status' mirror.
    """
    lines = _split_lf_lines(text)
    if not lines or lines[0].strip(" \t") != "---":
        raise ValueError("artifact must start with '---' front matter")
    closing_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip(" \t") == "---":
            closing_idx = i
            break
    if closing_idx == -1:
        raise ValueError("unclosed '---' front matter")

    fmlines = lines[1:closing_idx]
    if allow_statusless:
        if len(fmlines) not in (1, 2):
            raise ValueError(
                f"mirror parse error: expected 1 or 2 front-matter keys, got {len(fmlines)}"
            )
    elif len(fmlines) != 2:
        raise ValueError(
            f"mirror parse error: expected exactly 2 front-matter keys, got {len(fmlines)}"
        )

    m1 = re.match(r"^id:[ \t]*(\S+)$", fmlines[0].strip(" \t"))
    if not m1:
        raise ValueError(
            f"mirror parse error: line 1 must be 'id: <id6>', got {fmlines[0]!r}"
        )
    id_val = m1.group(1)
    validate_id6(id_val)

    if len(fmlines) == 1:
        return {"id": id_val, "status": None}

    m2 = re.match(r"^status:[ \t]*(\S+)$", fmlines[1].strip(" \t"))
    if not m2:
        raise ValueError(
            f"mirror parse error: line 2 must be 'status: <status>', got {fmlines[1]!r}"
        )
    status_val = m2.group(1)

    return {"id": id_val, "status": status_val}


def parse_walkthrough_mirror(text: str) -> Dict[str, Any]:
    """Parse walkthrough front matter (exactly one key: id)."""
    lines = _split_lf_lines(text)
    if not lines or lines[0].strip(" \t") != "---":
        raise ValueError("walkthrough must start with '---' front matter")
    closing_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip(" \t") == "---":
            closing_idx = i
            break
    if closing_idx == -1:
        raise ValueError("unclosed '---' front matter")

    fmlines = lines[1:closing_idx]
    if len(fmlines) != 1:
        raise ValueError(
            f"mirror parse error: walkthrough front matter must have exactly 1 key, got {len(fmlines)}"
        )
    m = re.match(r"^id:[ \t]*(\S+)$", fmlines[0].strip(" \t"))
    if not m:
        raise ValueError(
            f"mirror parse error: line must be 'id: <id6>', got {fmlines[0]!r}"
        )
    id_val = m.group(1)
    validate_id6(id_val)
    return {"id": id_val, "status": None}


_REVIEW_MIRROR_ALLOWED_KEYS = frozenset({"subject", "subject_type", "ref"})


def parse_review_mirror(text: str) -> Dict[str, Any]:
    """Parse review front matter: subject, subject_type, and optional ref."""
    lines = _split_lf_lines((text or "").lstrip("\ufeff"))
    if not lines or lines[0].strip(" \t") != "---":
        raise ValueError("review must start with '---' front matter")
    closing_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip(" \t") == "---":
            closing_idx = i
            break
    if closing_idx == -1:
        raise ValueError("unclosed '---' front matter")

    fmlines = lines[1:closing_idx]
    if len(fmlines) not in (2, 3):
        raise ValueError(
            f"mirror parse error: review front matter must have 2 or 3 keys, got {len(fmlines)}"
        )
    data: Dict[str, str] = {}
    for line in fmlines:
        m = re.match(r"^([a-z_]+):[ \t]*(\S+)$", line.strip(" \t"))
        if not m:
            raise ValueError(
                f"mirror parse error: invalid review front matter line: {line!r}"
            )
        key, val = m.group(1), m.group(2)
        if key not in _REVIEW_MIRROR_ALLOWED_KEYS:
            raise ValueError(
                f"mirror parse error: unknown review front matter key: {key!r}"
            )
        if key in data:
            raise ValueError(
                f"mirror parse error: duplicate review front matter key: {key!r}"
            )
        data[key] = val

    if "subject" not in data or "subject_type" not in data:
        raise ValueError("review front matter requires 'subject' and 'subject_type'")
    validate_id6(data["subject"])
    return data


def parse_staged_prompt_mirror(text: str) -> Dict[str, Any]:
    """Parse the single leading HTML comment on a staged prompt:

    <!-- aw-managed-prompt: id: <id> | status: <status> ... -->
    """
    clean = (text or "").lstrip("\ufeff")
    if not clean:
        raise ValueError("empty prompt file")
    first_line = _first_lf_line(clean)
    m = _MANAGED_PROMPT_COMMENT_RE.match(first_line.strip(" \t"))
    if not m:
        raise ValueError(
            "staged prompt line 1 must be <!-- aw-managed-prompt: ... --> comment"
        )
    inner = m.group(1)
    parts = [p.strip(" \t") for p in inner.split("|")]
    result: Dict[str, Any] = {}
    for part in parts:
        if ":" in part:
            k, v = part.split(":", 1)
            k = k.strip(" \t")
            v_clean = v.strip(" \t")
            tokens = re.split(r"[ \t]+", v_clean) if v_clean else []
            if tokens and k in ("id", "status"):
                result[k] = tokens[0]
    if "id" not in result or "status" not in result:
        raise ValueError(f"managed prompt comment missing id or status: {first_line!r}")
    validate_id6(result["id"])
    return result


def _parse_v2_mirror(text: str, art_type: str) -> Tuple[str, Optional[str]]:
    """Strictly parse a v2 in-file mirror across all eight ``SUPPORTED_TYPES``.

    Returns ``(id6, mirror_status)`` or raises ``ValueError`` on any mirror validation error.
    """
    if art_type not in SUPPORTED_TYPES:
        raise ValueError(f"unsupported artifact type: {art_type!r}")
    clean = (text or "").lstrip("\ufeff")
    if art_type == "prompt":
        parsed = parse_staged_prompt_mirror(clean)
    elif art_type in ("walkthrough", "roadmap"):
        parsed = parse_walkthrough_mirror(clean)
    elif art_type == "research":
        parsed = parse_artifact_mirror(clean, allow_statusless=True)
    else:
        parsed = parse_artifact_mirror(clean, allow_statusless=False)
    status_val = parsed.get("status")
    return str(parsed["id"]), (str(status_val) if status_val is not None else None)


_REL_PATH_SUFFIX_TO_TYPE: Tuple[Tuple[str, str], ...] = (
    (".ipd.md", "ipd"),
    (".spec.md", "spec"),
    (".backlog.md", "backlog"),
    (".release.md", "release"),
    (".prompt.md", "prompt"),
    (".walkthrough.md", "walkthrough"),
    ("-walkthrough.md", "walkthrough"),
    (".roadmap.md", "roadmap"),
    (".research-report.md", "research"),
    (".research-prompt.md", "research"),
    (".findings.md", "research"),
    (".survey.md", "research"),
)


def _infer_record_type_from_rel_path(
    rel_path: str, *, rel_records: str = ""
) -> Optional[str]:
    """Infer a canonical record type from a repo- or records-relative path, or ``None``."""
    norm = _norm_git_rel_path(rel_path)
    if not norm:
        return None
    if norm.startswith("@repo/"):
        norm = norm[len("@repo/") :]
    rec_rel = norm
    rec_norm = _norm_git_rel_path(rel_records) if rel_records else ""
    if rec_norm and rec_norm != "." and norm.startswith(f"{rec_norm}/"):
        rec_rel = norm[len(rec_norm) + 1 :]
    else:
        for prefix in (".aw/records/", ".agents/"):
            if norm.startswith(prefix):
                rec_rel = norm[len(prefix) :]
                break

    parts = [p for p in rec_rel.split("/") if p]
    if parts and parts[0] in _LEGACY_PLURAL_TO_TYPE:
        return _LEGACY_PLURAL_TO_TYPE[parts[0]]
    name = parts[-1].lower() if parts else ""
    for suf, art_type in _REL_PATH_SUFFIX_TO_TYPE:
        if name.endswith(suf):
            return art_type
    if name == "roadmap.md":
        return "roadmap"
    return None


def read_mirror_id6(text: str) -> Optional[str]:
    """Read the declared ``id`` from a post-cutover in-file mirror, or ``None``.

    Handles an optional leading UTF-8 BOM (``\\ufeff``), a YAML front-matter mirror
    (``---\\nid: <id6>...``), and a staged-prompt mirror
    (``<!-- aw-managed-prompt: id: <id6> ... -->``).
    """
    if not text:
        return None
    stripped = text.lstrip("\ufeff")
    if stripped.startswith("---"):
        try:
            parsed = parse_artifact_mirror(stripped, allow_statusless=True)
            return str(parsed["id"])
        except ValueError:
            pass
        m = re.match(
            rf"\A---\r?\nid:[ \t]*({_core.ARTIFACT_ID_PATTERN})[ \t]*(?:\r?\n|\Z)",
            stripped,
            re.ASCII,
        )
        if m:
            return m.group(1)
        return None
    if stripped.startswith("<!--"):
        try:
            parsed_prompt = parse_staged_prompt_mirror(stripped)
            return str(parsed_prompt["id"])
        except ValueError:
            pass
        first_line = _first_lf_line(stripped)
        if _MANAGED_PROMPT_COMMENT_RE.match(first_line):
            cand = _first_token(_parse_metadata_comment(first_line).get("id"))
            if cand and _core.is_valid_artifact_id(cand):
                return cand
        return None
    return None


def read_declared_id6(text: str) -> Optional[str]:
    """Read an explicitly declared artifact ID from in-file front matter, or ``None``.

    Returns :func:`read_mirror_id6` when a post-cutover YAML or staged-prompt mirror declares a
    valid ID. Otherwise strips any leading UTF-8 Byte Order Mark (BOM, ``\\ufeff``), parses
    ``metadata_region(clean)`` through :func:`read_text`, and returns ``st.id6`` only under the
    strict YAML front-matter rule (``region.startswith("---")``, ``st.loose_id is None``, and
    ``"id" in st.fields``) or the strict bullet rule (``artifact_core.is_valid_artifact_id(st.id6)``
    and ``st.fields.get("id") == st.id6``).
    """
    mirror_id = read_mirror_id6(text)
    if mirror_id:
        return mirror_id
    clean = text.lstrip("\ufeff") if text else ""
    region = metadata_region(clean)
    st = read_text(region)
    if not st.id6:
        return None
    if region.startswith("---") and st.loose_id is None and "id" in st.fields:
        return st.id6
    if _core.is_valid_artifact_id(st.id6) and st.fields.get("id") == st.id6:
        return st.id6
    return None


# --------------------------------------------------------------------------------------
# 8. Cache Schema & SQLite Storage (E-08, E-09, 4.5, 4.5a)
# --------------------------------------------------------------------------------------

LAYOUT_VERSION = "layout_v1"

#: The loader's own version, folded into the schema hash so that a change to WHAT THE LOADER READS
#: rebuilds every existing cache (backlog `57fas-naj46`). "log_v1" (cutover, `97mac-xac31`): the loader reads
#: `meta/<id6>.jsonl` logs; the bullet-format loader and its `legacy_v*` history moved to
#: `migrations/m0001_metadata_v2.py`. "log_v2" (`68guy-yox20`): adds incrementally maintained
#: `body_metrics`, `research_citations`, and `review_staleness_cache` projections plus
#: `idx_artifacts_path`.
#: "log_v3" (96wev-not32): validates v2 `.md` mirrors before writing `rev_mirrors` and joins
#: `rev_mirrors` with `rev_log_states` in `read_at`, rebuilding pre-existing caches.
#: "log_v4" (93gim-xeb44): adds the rebuildable `open_questions` table and its three indexes
#: for unified `v2` and `legacy` open questions, and reconciles `body_metrics.oqs`/`rqs`.
#: "log_v5" (53vid-hag75): adds `reviews.source_path` and keys `reviews` by
#: `(subject_id6, source_path, seq)` with `idx_reviews_source_path`, causing
#: `compute_schema_hash` to rebuild pre-existing `.aw/state/index.db` caches automatically.
#: "log_v6" (41bem-tat88): resolves `release_gates.release_id6` directly from valid
#: `artifacts`/`release` cache rows inside `_load_sources` (`_recompute_release_gate_targets`)
#: and clears stale resolutions to `NULL`, rebuilding pre-existing caches so previously-`NULL`
#: `release_gates.release_id6` rows populate automatically.
#: "log_v7" (30nom-zax64): adds nullable `files.declared_id6` populated by `read_declared_id6`
#: for `artifact` and `walkthrough` rows so `query_record_files` preserves multi-file `id6`
#: collisions and keeps declared IDs separate from filename-only fallback IDs; rebuilds
#: pre-existing caches automatically via `compute_schema_hash`.
#: "log_v8" (87nuf-yiz96): adds the nine read-only local run-index tables (`runs`, `run_items`,
#: `attempts`, `run_events`, `run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`,
#: `run_files`) and their six indexes from specification `54kat-nex28`, so `compute_schema_hash`
#: rebuilds pre-existing `.aw/state/index.db` caches automatically.
#: "log_v9" (92gum-yiz22): adds the append-only `review_rebind` event operation to `replay()` so
#: existing SQLite caches rebuild with replayed `reviews.review_ref` bindings.
#: "log_v10" (99dob-kab27): discards cached `review_staleness_cache` rows computed before the
#: migrated-baseline fix so pre-fix verdicts are never served and `open_cache` rebuilds `index.db`.
#: "log_v11" (42buh-dik66, spec 34yef-mak44): adds `changed_paths` and `plan_items` SQLite
#: cache tables plus `idx_changed_paths_path` for tracked `op: finalize` execution records and
#: body-indexed plan checklist items, rebuilding pre-existing `log_v10` caches automatically.
#: "log_v12" (20yuw-hud44, spec 11dih-koc76): adds `turns` and `turn_items` SQLite cache tables
#: plus unique `idx_turns_identity` and `idx_turn_items_item_id` for tracked `op: turn` events,
#: rebuilding pre-existing `log_v11` caches automatically.
LOADER_VERSION = "log_v12"

RUN_READER_VERSION = "1.0.0"

RUN_INDEX_TABLES: Tuple[str, ...] = (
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

# The cache table set (4.5a core + 68guy-yox20 body/citation/staleness + 93gim-xeb44 open_questions + 87nuf-yiz96 run index + 42buh-dik66 finalize execution record + 20yuw-hud44 tracked turns): 44 tables
CACHE_TABLES_4_5A: Tuple[str, ...] = (
    "actors",
    "artifact_paths",
    "artifacts",
    "attempts",
    "backlog",
    "body_metrics",
    "changed_paths",
    "dependencies",
    "directories",
    "events",
    "field_changes",
    "files",
    "gates",
    "graduation_targets",
    "ipd",
    "lineage",
    "meta",
    "open_questions",
    "plan_items",
    "prompt",
    "release",
    "release_gates",
    "research",
    "research_citations",
    "rev_log_states",
    "rev_mirrors",
    "review_files",
    "review_staleness_cache",
    "reviews",
    "roadmap",
    "run_events",
    "run_files",
    "run_items",
    "run_outcomes",
    "run_questions",
    "run_telemetry",
    "runs",
    "scope_exceptions",
    "scope_paths",
    "spec",
    "turn_items",
    "turn_steps",
    "turns",
    "walkthrough",
)


_DEFAULT_SCHEMA_HASH: Optional[str] = None
_DEFAULT_SCHEMA_SQL: Optional[str] = None
_SCHEMA_TEMPLATE_LOCK = threading.Lock()
_SCHEMA_TEMPLATE_CONN: Optional[sqlite3.Connection] = None


def _get_schema_template() -> sqlite3.Connection:
    """Return a reusable in-memory SQLite DB pre-populated with the default schema."""
    global _SCHEMA_TEMPLATE_CONN
    if _SCHEMA_TEMPLATE_CONN is None:
        tmpl = sqlite3.connect(":memory:", check_same_thread=False)
        tmpl.executescript(f"BEGIN;\n{generate_schema(None)}\nCOMMIT;")
        _SCHEMA_TEMPLATE_CONN = tmpl
    return _SCHEMA_TEMPLATE_CONN


def compute_schema_hash(
    registry: Optional[Dict[str, Dict[str, FieldDef]]] = None,
) -> str:
    """Compute the SHA-256 hash of the canonical registry + layout version constant."""
    global _DEFAULT_SCHEMA_HASH
    use_default = registry is None or registry is REGISTRY
    if use_default and _DEFAULT_SCHEMA_HASH is not None:
        return _DEFAULT_SCHEMA_HASH
    reg = registry if registry is not None else REGISTRY
    items = []
    for t in sorted(reg.keys()):
        field_items = []
        for f in sorted(reg[t].keys()):
            fdef = reg[t][f]
            vals = sorted(list(fdef.allowed_values)) if fdef.allowed_values else []
            field_items.append((f, fdef.value_type, fdef.ownership, vals))
        items.append((t, field_items))
    canon_bytes = json.dumps(
        {"version": LAYOUT_VERSION, "loader": LOADER_VERSION, "registry": items},
        sort_keys=True,
    ).encode("utf-8")
    digest = hashlib.sha256(canon_bytes).hexdigest()
    if use_default:
        _DEFAULT_SCHEMA_HASH = digest
    return digest


def generate_schema(registry: Optional[Dict[str, Dict[str, FieldDef]]] = None) -> str:
    """Generate DDL for the 4.5a cache tables and indexes from the field registry."""
    global _DEFAULT_SCHEMA_SQL
    use_default = registry is None or registry is REGISTRY
    if use_default and _DEFAULT_SCHEMA_SQL is not None:
        return _DEFAULT_SCHEMA_SQL
    reg = registry if registry is not None else REGISTRY
    statements: List[str] = [
        """CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT
        );""",
        """CREATE TABLE IF NOT EXISTS directories (
            path TEXT PRIMARY KEY,
            mtime_ns INTEGER
        );""",
        """CREATE TABLE IF NOT EXISTS files (
            path TEXT PRIMARY KEY,
            file_role TEXT,
            id6 TEXT,
            declared_id6 TEXT,
            size INTEGER,
            mtime_ns INTEGER,
            content_digest TEXT,
            loaded_at TEXT,
            load_error TEXT
        );""",
        """CREATE TABLE IF NOT EXISTS artifacts (
            id6 TEXT PRIMARY KEY,
            type TEXT,
            path TEXT,
            disposition TEXT,
            status TEXT,
            title TEXT,
            short_description TEXT,
            set_id TEXT,
            order_nn INTEGER,
            filename_date TEXT,
            created_day TEXT,
            created_at TEXT,
            updated_at TEXT,
            last_history_day TEXT,
            last_seq INTEGER,
            valid INTEGER,
            defect TEXT,
            id_derived INTEGER DEFAULT 0,
            legacy_raw_status TEXT,
            legacy_raw_set TEXT
        );""",
    ]

    # Per-type tables
    for record_type in sorted(SUPPORTED_TYPES):
        col_defs = ["id6 TEXT PRIMARY KEY"]
        type_fields = reg.get(record_type, {})
        for fname in sorted(type_fields.keys()):
            fdef = type_fields[fname]
            sql_type = "INTEGER" if fdef.value_type == "integer" else "TEXT"
            col_defs.append(f'"{fname}" {sql_type}')
        cols_sql = ",\n            ".join(col_defs)
        statements.append(
            f"""CREATE TABLE IF NOT EXISTS "{record_type}" (\n            {cols_sql}\n        );"""
        )

    # Child and relationship tables
    statements.extend(
        [
            """CREATE TABLE IF NOT EXISTS scope_paths (
            id6 TEXT,
            ordinal INTEGER,
            path TEXT,
            PRIMARY KEY (id6, ordinal)
        );""",
            """CREATE TABLE IF NOT EXISTS artifact_paths (
            id6 TEXT,
            seq INTEGER,
            path TEXT,
            at TEXT,
            actor_id TEXT,
            by_human INTEGER,
            op TEXT,
            verb TEXT,
            PRIMARY KEY (id6, seq)
        );""",
            """CREATE TABLE IF NOT EXISTS scope_exceptions (
            id6 TEXT,
            ordinal INTEGER,
            path TEXT,
            reason TEXT,
            exception_kind TEXT,
            source TEXT,
            PRIMARY KEY (id6, ordinal)
        );""",
            """CREATE TABLE IF NOT EXISTS changed_paths (
            id6 TEXT NOT NULL,
            finalize_seq INTEGER NOT NULL,
            path TEXT NOT NULL,
            change TEXT NOT NULL,
            from_path TEXT,
            in_scope INTEGER NOT NULL,
            scope_reason TEXT,
            PRIMARY KEY (id6, finalize_seq, path)
        );""",
            """CREATE TABLE IF NOT EXISTS plan_items (
            id6 TEXT NOT NULL,
            item_id TEXT NOT NULL,
            item_kind TEXT NOT NULL,
            ordinal INTEGER NOT NULL,
            validates TEXT,
            execution_state TEXT,
            result TEXT,
            evidence_present INTEGER,
            evidence_digest TEXT,
            verifier_verdict TEXT,
            decided_by TEXT,
            decision TEXT,
            source TEXT NOT NULL,
            finalize_seq INTEGER,
            PRIMARY KEY (id6, item_id)
        );""",
            """CREATE TABLE IF NOT EXISTS turns (
            id6 TEXT NOT NULL,
            seq INTEGER NOT NULL,
            run_id TEXT NOT NULL,
            item_position INTEGER NOT NULL,
            attempt INTEGER NOT NULL,
            turn_role TEXT NOT NULL,
            turn_index INTEGER NOT NULL,
            host TEXT,
            model TEXT,
            requested_model TEXT,
            variant TEXT,
            started_at TEXT,
            ended_at TEXT,
            wall_seconds REAL,
            step_count INTEGER,
            tokens_input INTEGER,
            tokens_output INTEGER,
            tokens_cache_read INTEGER,
            tokens_cache_write INTEGER,
            tokens_reasoning INTEGER,
            tokens_total INTEGER,
            cost_amount TEXT,
            cost_currency TEXT,
            cost_source TEXT,
            price_rate_set TEXT,
            outcome TEXT,
            attribution_errors INTEGER,
            PRIMARY KEY (id6, seq)
        );""",
            """CREATE TABLE IF NOT EXISTS turn_items (
            id6 TEXT NOT NULL,
            turn_seq INTEGER NOT NULL,
            item_id TEXT NOT NULL,
            step_count INTEGER NOT NULL,
            tokens_input INTEGER,
            tokens_output INTEGER,
            tokens_cache_read INTEGER,
            tokens_cache_write INTEGER,
            tokens_reasoning INTEGER,
            tokens_total INTEGER,
            cost_amount TEXT,
            cost_currency TEXT,
            wall_seconds REAL,
            PRIMARY KEY (id6, turn_seq, item_id)
        );""",
            """CREATE TABLE IF NOT EXISTS dependencies (
            dependent_id6 TEXT,
            ordinal INTEGER,
            condition TEXT,
            target_type TEXT,
            required_status TEXT,
            target_raw TEXT,
            target_id6 TEXT,
            PRIMARY KEY (dependent_id6, ordinal)
        );""",
            """CREATE TABLE IF NOT EXISTS lineage (
            child_id6 TEXT,
            relation TEXT,
            parent_raw TEXT,
            parent_id6 TEXT,
            PRIMARY KEY (child_id6, relation, parent_raw)
        );""",
            """CREATE TABLE IF NOT EXISTS graduation_targets (
            source_id6 TEXT,
            ordinal INTEGER,
            target_raw TEXT,
            target_set_id TEXT,
            PRIMARY KEY (source_id6, ordinal)
        );""",
            """CREATE TABLE IF NOT EXISTS release_gates (
            id6 TEXT,
            release_raw TEXT,
            release_id6 TEXT,
            PRIMARY KEY (id6, release_raw)
        );""",
            """CREATE TABLE IF NOT EXISTS gates (
            id6 TEXT PRIMARY KEY,
            gate_kind TEXT,
            gate_ref TEXT,
            gate_summary TEXT
        );""",
            """CREATE TABLE IF NOT EXISTS actors (
            actor_id TEXT PRIMARY KEY,
            tool TEXT,
            ace TEXT,
            host TEXT,
            model TEXT,
            variant TEXT,
            run_id TEXT,
            attempt INTEGER
        );""",
            """CREATE TABLE IF NOT EXISTS events (
            id6 TEXT,
            seq INTEGER,
            append INTEGER,
            op TEXT,
            at TEXT,
            actor_id TEXT,
            by_human INTEGER,
            from_status TEXT,
            to_status TEXT,
            path TEXT,
            message TEXT,
            raw TEXT,
            PRIMARY KEY (id6, seq)
        );""",
            """CREATE TABLE IF NOT EXISTS field_changes (
            id6 TEXT,
            seq INTEGER,
            field TEXT,
            old_value TEXT,
            new_value TEXT,
            unset INTEGER,
            PRIMARY KEY (id6, seq, field)
        );""",
            """CREATE TABLE IF NOT EXISTS review_files (
            path TEXT PRIMARY KEY,
            subject_id6 TEXT,
            review_ref TEXT,
            round_count INTEGER,
            parse_ok INTEGER
        );""",
            """CREATE TABLE IF NOT EXISTS reviews (
            subject_id6 TEXT,
            source_path TEXT NOT NULL DEFAULT '',
            seq INTEGER,
            review_ref TEXT,
            round INTEGER,
            review_kind TEXT,
            verdict TEXT,
            legacy_verdict TEXT,
            observed_day TEXT,
            readiness TEXT,
            review_depth TEXT,
            findings_summary TEXT,
            reviewer TEXT,
            PRIMARY KEY (subject_id6, source_path, seq)
        );""",
            """CREATE TABLE IF NOT EXISTS rev_log_states (
            log_blob_sha TEXT PRIMARY KEY,
            id6 TEXT,
            status TEXT,
            last_seq INTEGER,
            state_json TEXT
        );""",
            """CREATE TABLE IF NOT EXISTS rev_mirrors (
            md_blob_sha TEXT PRIMARY KEY,
            id6 TEXT,
            status TEXT
        );""",
            """CREATE TABLE IF NOT EXISTS body_metrics (
            path TEXT PRIMARY KEY,
            id6 TEXT,
            mtime_ns INTEGER,
            size INTEGER,
            oqs INTEGER NOT NULL DEFAULT 0,
            rqs INTEGER NOT NULL DEFAULT 0,
            exec_checked INTEGER,
            exec_total INTEGER,
            valid_checked INTEGER,
            valid_total INTEGER,
            has_research_body INTEGER NOT NULL DEFAULT 0,
            detail_kind TEXT,
            detail_text TEXT
        );""",
            """CREATE TABLE IF NOT EXISTS research_citations (
            citer_path TEXT NOT NULL,
            citer_id6 TEXT,
            target_id6 TEXT NOT NULL,
            PRIMARY KEY (citer_path, target_id6)
        );""",
            """CREATE TABLE IF NOT EXISTS review_staleness_cache (
            rel_posix TEXT PRIMARY KEY,
            head_sha TEXT NOT NULL,
            plan_mtime_ns INTEGER NOT NULL,
            plan_size INTEGER NOT NULL,
            log_mtime_ns INTEGER NOT NULL,
            log_size INTEGER NOT NULL,
            reviewed_commit TEXT,
            reasons_json TEXT NOT NULL,
            question_ids_json TEXT NOT NULL
        );""",
            """CREATE TABLE IF NOT EXISTS open_questions (
            artifact_id TEXT NOT NULL,
            qid TEXT NOT NULL,
            set_id TEXT NOT NULL DEFAULT '',
            artifact_type TEXT NOT NULL,
            artifact_status TEXT NOT NULL,
            format TEXT NOT NULL,
            status TEXT NOT NULL,
            blocking INTEGER NOT NULL,
            recommendation_strength TEXT NOT NULL DEFAULT 'none',
            created_at TEXT,
            resolved_at TEXT,
            resolved_by TEXT,
            summary TEXT NOT NULL DEFAULT '',
            source_path TEXT NOT NULL,
            source_seq INTEGER,
            PRIMARY KEY (artifact_id, qid)
        );""",
            # Local run-index tables (spec 54kat-nex28, IPD 87nuf-yiz96)
            """CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            host TEXT,
            driver TEXT,
            driver_sha256 TEXT,
            schema_version INTEGER,
            created_at TEXT,
            updated_at TEXT,
            terminal INTEGER,
            source_fingerprint TEXT,
            selectors_json TEXT,
            options_json TEXT,
            run_order TEXT,
            driver_restarts INTEGER,
            git_commit TEXT,
            aw_version TEXT,
            git_dirty INTEGER,
            manifest_sha256 TEXT,
            runbook_sha256 TEXT,
            host_capabilities_json TEXT,
            extra_json TEXT
        );""",
            """CREATE TABLE IF NOT EXISTS run_items (
            run_id TEXT NOT NULL,
            position INTEGER NOT NULL,
            id6 TEXT,
            artifact_type TEXT,
            action TEXT,
            initial_status TEXT,
            item_status TEXT,
            plan_role TEXT,
            set_id TEXT,
            order_nn INTEGER,
            from_backlog TEXT,
            needs_input INTEGER,
            run_state_status TEXT,
            dependencies_json TEXT,
            extra_json TEXT,
            PRIMARY KEY (run_id, position)
        );""",
            """CREATE TABLE IF NOT EXISTS attempts (
            run_id TEXT NOT NULL,
            item_position INTEGER NOT NULL,
            attempt_no INTEGER NOT NULL,
            id6 TEXT,
            action TEXT,
            lane_id TEXT,
            worktree_branch TEXT,
            worktree_base TEXT,
            worktree_disposition TEXT,
            starting_head TEXT,
            ending_head TEXT,
            starting_status TEXT,
            ending_status TEXT,
            model TEXT,
            model_source TEXT,
            host_posture TEXT,
            prompt_digest TEXT,
            started_at TEXT,
            ended_at TEXT,
            exit_code INTEGER,
            disposition TEXT,
            finalized TEXT,
            integrated TEXT,
            integration_signal TEXT,
            integration_detail TEXT,
            corrections_made INTEGER,
            corroboration_verdict TEXT,
            verify_model TEXT,
            verify_exit_code INTEGER,
            verify_has_evidence INTEGER,
            verify_verdict_state TEXT,
            verify_verdict_recognized INTEGER,
            verification_status TEXT,
            questions_verdict TEXT,
            tests_run_json TEXT,
            extra_json TEXT,
            PRIMARY KEY (run_id, item_position, attempt_no)
        );""",
            """CREATE TABLE IF NOT EXISTS turn_steps (
            run_id TEXT NOT NULL,
            item_position INTEGER NOT NULL,
            attempt_no INTEGER NOT NULL,
            turn_role TEXT NOT NULL,
            turn_index INTEGER NOT NULL,
            step_index INTEGER NOT NULL,
            at TEXT,
            step_type TEXT,
            tool_name TEXT,
            duration_seconds REAL,
            tokens_input INTEGER,
            tokens_output INTEGER,
            tokens_cache_read INTEGER,
            tokens_cache_write INTEGER,
            tokens_reasoning INTEGER,
            tokens_total INTEGER,
            cost_amount TEXT,
            cost_currency TEXT,
            item_id TEXT,
            extra_json TEXT,
            PRIMARY KEY (run_id, item_position, attempt_no, turn_role, turn_index, step_index)
        );""",
            """CREATE TABLE IF NOT EXISTS run_events (
            run_id TEXT NOT NULL,
            ordinal INTEGER NOT NULL,
            at TEXT,
            event TEXT,
            id6 TEXT,
            position INTEGER,
            payload_json TEXT,
            PRIMARY KEY (run_id, ordinal)
        );""",
            """CREATE TABLE IF NOT EXISTS run_outcomes (
            run_id TEXT NOT NULL,
            item_position INTEGER NOT NULL,
            attempt_no INTEGER NOT NULL,
            outcome_role TEXT NOT NULL,
            disposition TEXT,
            summary_digest TEXT,
            files_changed_json TEXT,
            tests_json TEXT,
            commits_json TEXT,
            starting_head TEXT,
            ending_head TEXT,
            pushed INTEGER,
            verdict TEXT,
            corrections_made INTEGER,
            extra_json TEXT,
            PRIMARY KEY (run_id, item_position, attempt_no, outcome_role)
        );""",
            """CREATE TABLE IF NOT EXISTS run_questions (
            run_id TEXT NOT NULL,
            question_id TEXT NOT NULL,
            item_position INTEGER,
            id6 TEXT,
            oq_id TEXT,
            action TEXT,
            created_at TEXT,
            answered_at TEXT,
            status TEXT,
            gates_verdict INTEGER,
            fingerprint TEXT,
            artifact_hash TEXT,
            extra_json TEXT,
            PRIMARY KEY (run_id, question_id)
        );""",
            """CREATE TABLE IF NOT EXISTS run_telemetry (
            run_id TEXT NOT NULL,
            execution_id TEXT NOT NULL,
            event_kind TEXT NOT NULL,
            phase TEXT,
            item_position INTEGER,
            attempt_no INTEGER,
            at TEXT,
            duration_seconds REAL,
            cpu_seconds REAL,
            rss_bytes INTEGER,
            load_1m REAL,
            memory_available_bytes INTEGER,
            probe_error_count INTEGER,
            extra_json TEXT,
            PRIMARY KEY (run_id, execution_id, event_kind)
        );""",
            """CREATE TABLE IF NOT EXISTS run_files (
            run_id TEXT NOT NULL,
            rel_path TEXT NOT NULL,
            file_role TEXT,
            size INTEGER,
            content_digest TEXT,
            PRIMARY KEY (run_id, rel_path)
        );""",
            # Indexes
            "CREATE INDEX IF NOT EXISTS idx_artifacts_path ON artifacts(path);",
            "CREATE INDEX IF NOT EXISTS idx_artifacts_status ON artifacts(status);",
            "CREATE INDEX IF NOT EXISTS idx_artifacts_type_status ON artifacts(type, status);",
            "CREATE INDEX IF NOT EXISTS idx_artifacts_set_order ON artifacts(set_id, order_nn);",
            "CREATE INDEX IF NOT EXISTS idx_body_metrics_id6 ON body_metrics(id6);",
            "CREATE INDEX IF NOT EXISTS idx_research_citations_target ON research_citations(target_id6);",
            "CREATE INDEX IF NOT EXISTS idx_dependencies_target_id6 ON dependencies(target_id6);",
            "CREATE INDEX IF NOT EXISTS idx_lineage_parent_id6 ON lineage(parent_id6);",
            "CREATE INDEX IF NOT EXISTS idx_graduation_targets_set_id ON graduation_targets(target_set_id);",
            "CREATE INDEX IF NOT EXISTS idx_release_gates_release_id6 ON release_gates(release_id6);",
            "CREATE INDEX IF NOT EXISTS idx_events_id6_op ON events(id6, op);",
            "CREATE INDEX IF NOT EXISTS idx_reviews_subject_kind_seq ON reviews(subject_id6, review_kind, seq);",
            "CREATE INDEX IF NOT EXISTS idx_reviews_source_path ON reviews(source_path);",
            "CREATE INDEX IF NOT EXISTS idx_artifact_paths_path ON artifact_paths(path);",
            "CREATE INDEX IF NOT EXISTS idx_changed_paths_path ON changed_paths(path);",
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_turns_identity ON turns(run_id, item_position, attempt, turn_role, turn_index);",
            "CREATE INDEX IF NOT EXISTS idx_turn_items_item_id ON turn_items(item_id);",
            "CREATE INDEX IF NOT EXISTS idx_open_questions_status_blocking ON open_questions(status, blocking);",
            "CREATE INDEX IF NOT EXISTS idx_open_questions_set_status ON open_questions(set_id, status);",
            "CREATE INDEX IF NOT EXISTS idx_open_questions_artifact ON open_questions(artifact_id);",
            "CREATE INDEX IF NOT EXISTS idx_run_items_id6 ON run_items(id6);",
            "CREATE INDEX IF NOT EXISTS idx_attempts_id6 ON attempts(id6);",
            "CREATE INDEX IF NOT EXISTS idx_attempts_run_attempt ON attempts(run_id, attempt_no);",
            "CREATE INDEX IF NOT EXISTS idx_run_events_id6 ON run_events(id6);",
            "CREATE INDEX IF NOT EXISTS idx_run_questions_id6 ON run_questions(id6);",
            "CREATE INDEX IF NOT EXISTS idx_turn_steps_join ON turn_steps(run_id, item_position, attempt_no, turn_role, turn_index);",
        ]
    )
    ddl = "\n\n".join(statements)
    if use_default:
        _DEFAULT_SCHEMA_SQL = ddl
    return ddl


def init_cache(
    conn: sqlite3.Connection,
    records_root: Path,
    registry: Optional[Dict[str, Dict[str, FieldDef]]] = None,
) -> None:
    """Initialize or reset the SQLite cache schema and metadata."""
    use_default = registry is None or registry is REGISTRY
    cloned = False
    if use_default:
        try:
            is_empty = (
                conn.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone() is None
            )
        except Exception:
            is_empty = False
        if is_empty:
            with _SCHEMA_TEMPLATE_LOCK:
                _get_schema_template().backup(conn)
            cloned = True
    if not cloned:
        schema_sql = generate_schema(registry)
        # Wrap DDL statements in a single explicit transaction so `executescript` does not
        # issue a separate disk fsync per CREATE TABLE / CREATE INDEX statement.
        conn.executescript(f"BEGIN;\n{schema_sql}\nCOMMIT;")
    with conn:
        shash = compute_schema_hash(registry)
        now_str = datetime.datetime.now(timezone.utc).isoformat()
        conn.executemany(
            "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
            (
                ("schema_hash", shash),
                ("records_root", str(records_root.resolve())),
                ("built_at", now_str),
                ("tool_version", "1.0.0"),
                ("runs_root", ""),
                ("run_reader_version", RUN_READER_VERSION),
            ),
        )


_SQLITE_CONNECT_TIMEOUT = 30.0
_SQLITE_BUSY_TIMEOUT_MS = 30000
_CACHE_REFRESH_LOCK_TIMEOUT = 30.0


def _is_sqlite_lock_error(exc: BaseException) -> bool:
    if not isinstance(exc, sqlite3.OperationalError):
        return False
    msg = str(exc).lower()
    return "locked" in msg or "busy" in msg


def _db_file_path(conn: sqlite3.Connection) -> Optional[Path]:
    try:
        rows = conn.execute("PRAGMA database_list").fetchall()
    except Exception:
        return None
    for row in rows:
        if len(row) >= 3 and row[1] == "main" and row[2]:
            return Path(str(row[2]))
    return None


@contextlib.contextmanager
def _cache_refresh_lock(
    db_path: Path, *, timeout: float = _CACHE_REFRESH_LOCK_TIMEOUT
) -> Any:
    """Serialize persistent `index.db` rebuild/refresh writes across concurrent processes."""
    lock_path = db_path.parent / f"{db_path.name}.lock"
    deadline = time.monotonic() + max(0.0, timeout)
    held = None
    while True:
        try:
            held = _lock.acquire(lock_path)
            break
        except _lock.LockBusy:
            if time.monotonic() >= deadline:
                break
            time.sleep(0.02)
        except OSError:
            break
    try:
        yield held is not None
    finally:
        if held is not None:
            with contextlib.suppress(Exception):
                held.release()


def open_cache(
    records_root: Path,
    state_root: Optional[Path] = None,
    *,
    in_memory: bool = False,
    registry: Optional[Dict[str, Dict[str, FieldDef]]] = None,
) -> sqlite3.Connection:
    """Open or rebuild the SQLite cache. Falls back to in-memory on error."""
    records_root = Path(records_root).resolve()
    shash = compute_schema_hash(registry)

    if in_memory or state_root is None:
        conn = sqlite3.connect(":memory:")
        init_cache(conn, records_root, registry)
        return conn

    db_path = Path(state_root) / "index.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # Check if db_path is an unopenable directory (portable test case for failure)
    if db_path.is_dir():
        conn = sqlite3.connect(":memory:")
        init_cache(conn, records_root, registry)
        return conn

    def _try_open_existing() -> Tuple[Optional[sqlite3.Connection], bool, bool]:
        """Return (conn, need_rebuild, lock_contended)."""
        if not db_path.exists():
            return None, True, False
        conn_local: Optional[sqlite3.Connection] = None
        try:
            conn_local = sqlite3.connect(str(db_path), timeout=_SQLITE_CONNECT_TIMEOUT)
            conn_local.execute(f"PRAGMA busy_timeout={_SQLITE_BUSY_TIMEOUT_MS};")
            conn_local.execute("PRAGMA journal_mode=WAL;")
            conn_local.execute("PRAGMA synchronous=NORMAL;")
            row_hash = conn_local.execute(
                "SELECT value FROM meta WHERE key = 'schema_hash'"
            ).fetchone()
            row_root = conn_local.execute(
                "SELECT value FROM meta WHERE key = 'records_root'"
            ).fetchone()
            if (
                not row_hash
                or row_hash[0] != shash
                or not row_root
                or row_root[0] != str(records_root)
            ):
                conn_local.close()
                return None, True, False
            return conn_local, False, False
        except Exception as exc:
            if conn_local is not None:
                with contextlib.suppress(Exception):
                    conn_local.close()
            if _is_sqlite_lock_error(exc):
                # Lock contention is NOT corruption: never unlink an index.db actively held
                # by another process/worker; fall back to an in-memory cache instead.
                return None, False, True
            return None, True, False

    conn_ok, need_rebuild, lock_contended = _try_open_existing()
    if conn_ok is not None:
        return conn_ok
    if lock_contended:
        conn = sqlite3.connect(":memory:")
        init_cache(conn, records_root, registry)
        return conn

    if need_rebuild:
        try:
            with _cache_refresh_lock(db_path) as acquired:
                if acquired:
                    # Another worker may have already rebuilt index.db while we waited.
                    conn_rechecked, still_rebuild, still_locked = _try_open_existing()
                    if conn_rechecked is not None:
                        return conn_rechecked
                    if still_locked or not still_rebuild:
                        conn = sqlite3.connect(":memory:")
                        init_cache(conn, records_root, registry)
                        return conn
                    if db_path.exists():
                        if db_path.is_dir():
                            shutil.rmtree(db_path)
                        else:
                            with contextlib.suppress(FileNotFoundError):
                                db_path.unlink()
                            for suffix in ("-wal", "-shm"):
                                with contextlib.suppress(OSError):
                                    Path(f"{db_path}{suffix}").unlink()
                    conn = sqlite3.connect(
                        str(db_path), timeout=_SQLITE_CONNECT_TIMEOUT
                    )
                    conn.execute(f"PRAGMA busy_timeout={_SQLITE_BUSY_TIMEOUT_MS};")
                    conn.execute("PRAGMA journal_mode=WAL;")
                    conn.execute("PRAGMA synchronous=NORMAL;")
                    init_cache(conn, records_root, registry)
                    return conn
        except Exception:
            pass
        # Fallback to in-memory
        conn = sqlite3.connect(":memory:")
        init_cache(conn, records_root, registry)
        return conn

    conn = sqlite3.connect(":memory:")
    init_cache(conn, records_root, registry)
    return conn


# --------------------------------------------------------------------------------------
# 9. Legacy Loader (E-11, E-12, Section 7 Phase B)
# --------------------------------------------------------------------------------------

_BULLET_RE = re.compile(r"^\s*-\s*([A-Za-z0-9_-]+):\s*(.*)$")
_STRICT_BULLET_RE = re.compile(r"^- ([A-Za-z0-9_-]+):[ \t]*(.*)$")
_LOOSE_BULLET_RE = re.compile(r"^-[ \t]*([A-Za-z0-9_-]+):[ \t]*(.*)$")
_YAML_KEY_RE = re.compile(r"^[ \t]*([A-Za-z0-9_-]+):[ \t]*(.*)$")
_HEADING2_RE = re.compile(r"^#{2,}(?:[ \t]|$)")


def _normalize_yaml_scalar(value: str) -> str:
    """Strip symmetric outer quotes/backticks from a YAML scalar string."""
    out = value.strip(" \t")
    while len(out) >= 2 and out[0] == out[-1] and out[0] in "`\"'":
        out = out[1:-1].strip(" \t")
    return out


def _first_token(value: Optional[str]) -> Optional[str]:
    """Return the first whitespace-delimited token of ``value``, or None."""
    if not value:
        return None
    parts = value.strip().split()
    return parts[0] if parts else None


def _first_set_token(value: Optional[str]) -> Optional[str]:
    """Return the terse set-id before any '(' comment, matching plans_index."""
    if not value or not value.strip():
        return None
    head = value.split("(", 1)[0].strip()
    parts = head.split()
    return parts[0] if parts else None


#: The IPD metadata-block LINE grammar, owned here (moved with `parse_metadata_block` by 58dab-wuc96).
_IPD_META_LINE_RE = re.compile(r"^- (?P<field>[A-Za-z][A-Za-z /-]*?):\s?(?P<value>.*)$")


class MetadataBlockScan(NamedTuple):
    """Structured result from scanning a bounded Implementation Plan Document (IPD) metadata block.

    ``bullets`` holds every ``(field, value)`` pair matching ``_IPD_META_LINE_RE`` in file order,
    preserving original key spelling and duplicate keys. ``other_lines`` holds every non-matching
    line verbatim after stripping a single trailing Line Feed (LF) or Carriage Return plus Line
    Feed (CRLF) line ending.
    """

    bullets: Tuple[Tuple[str, str], ...]
    other_lines: Tuple[str, ...]


def scan_metadata_block(source: Union[str, Sequence[str]]) -> MetadataBlockScan:
    """Scan a bounded IPD metadata block in one pass into bullets and non-bullet lines.

    Accepts either a single ``str`` or a ``Sequence[str]`` of lines. For a ``str``, splits lines
    with ``_split_lf_lines`` (LF and CRLF only, never bare ``\\r``, ``\\x85``, U+2028, U+2029,
    or C0 vertical separators). For a ``Sequence[str]``, strips at most one trailing CRLF or LF
    per element with ``_strip_lf_eol``.

    Each line matching ``_IPD_META_LINE_RE`` appends ``(field, value)`` to ``bullets`` in file
    order with horizontal spaces and tabs stripped (``.strip(" \\t")``), preserving original key
    spelling (including space-, hyphen-, and slash-bearing IPD field names), duplicate keys, and
    non-LF characters inside values. Every non-matching line (including blank lines, headings,
    YAML Ain't Markup Language (YAML) fences ``---``, and prose) appends verbatim to
    ``other_lines``.

    Contract boundary with ``list_metadata_bullets``: use ``scan_metadata_block`` for a bounded
    IPD metadata region that requires ``_IPD_META_LINE_RE`` (space- and slash-bearing keys) and
    needs ``other_lines`` preserved. Use ``list_metadata_bullets`` for document-level spec and
    backlog scans that match single-token ``_TOP_BULLET_KEY_RE`` keys, stop at ``## `` or
    leading-block boundaries, and return raw unstripped values.
    """
    lines: Iterable[str]
    if isinstance(source, str):
        lines = _split_lf_lines(source)
    else:
        lines = (_strip_lf_eol(raw) for raw in source)
    bullets: List[Tuple[str, str]] = []
    other_lines: List[str] = []
    for line in lines:
        m = _IPD_META_LINE_RE.match(line)
        if m:
            bullets.append(
                (m.group("field").strip(" \t"), m.group("value").strip(" \t"))
            )
        else:
            other_lines.append(line)
    return MetadataBlockScan(bullets=tuple(bullets), other_lines=tuple(other_lines))


def _parse_metadata_block(
    lines: Sequence[str],
) -> Tuple[Dict[str, str], List[_ipd_schema.MetaError]]:
    """Parse the contiguous ``- Field: value`` run given the lines BETWEEN the H1 and the first H2.

    Returns (fields, errors). Duplicate fields and unknown fields are recorded as errors. Pure;
    the caller is responsible for locating the block.
    """
    fields: Dict[str, str] = {}
    errors: List[_ipd_schema.MetaError] = []
    seen: Dict[str, int] = {}
    for field, value in scan_metadata_block(lines).bullets:
        seen[field] = seen.get(field, 0) + 1
        if seen[field] == 2:
            errors.append(_ipd_schema.MetaError(field, "duplicate field"))
        if field not in _ipd_schema.META_RECOGNIZED:
            errors.append(_ipd_schema.MetaError(field, "unknown field"))
        # First occurrence wins for the value map; duplicates already flagged.
        fields.setdefault(field, value)
    return fields, errors


def parse_metadata_block(
    lines: Sequence[str],
) -> Tuple[Dict[str, str], List[_ipd_schema.MetaError]]:
    """Public wrapper for callers that need the line-level error list (``ipd_lint.parse``).

    The duplicate and unknown field diagnostics (IPD-M102/M103) are not part of `State`, so the
    linter reads them here rather than through `read_text`.
    """
    return _parse_metadata_block(lines)


_TOP_BULLET_KEY_RE = re.compile(r"^- ([A-Za-z0-9_-]+):(?:\s*(.*))?$")


def list_metadata_bullets(
    text: str, *, leading_block_only: bool = False
) -> List[Tuple[str, str]]:
    """Return top-level ``- Key: value`` metadata bullets in file order.

    Preserves original key spelling and every duplicate occurrence as ``(key, raw_value)``
    tuples. Normalizes ``\\r\\n`` to ``\\n`` and splits on ``\\n`` (never ``str.splitlines()``,
    which splits on bare ``\\r`` or U+2028).

    When ``leading_block_only`` is ``False`` (default, for specs and general metadata blocks),
    scans every line before the first ``## `` heading, skipping titles, blank lines, and
    non-bullet prose.

    When ``leading_block_only`` is ``True`` (for backlog items), stops at the first ``## ``
    heading or the first non-blank line that does not start with ``"- "`` (including indented
    sub-bullets).

    Contract boundary with ``scan_metadata_block``: ``list_metadata_bullets`` serves document-level
    spec and backlog reads using ``_TOP_BULLET_KEY_RE`` (single-token keys, raw unstripped values,
    heading and leading-block stopping). For bounded IPD metadata blocks that allow space- or
    slash-bearing keys (``_IPD_META_LINE_RE``) and need non-bullet ``other_lines`` preserved, use
    ``scan_metadata_block``.
    """
    out: List[Tuple[str, str]] = []
    if not text:
        return out
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.startswith("## "):
            break
        if leading_block_only and line.strip() and not line.startswith("- "):
            break
        m = _TOP_BULLET_KEY_RE.match(line)
        if m:
            out.append((m.group(1), m.group(2) or ""))
    return out


PROMPT_METADATA_TRAILER: str = (
    "This HTML comment is pipeline metadata only; it is invisible when pasted "
    "into a chat and is not part of the prompt."
)

_AW_PROMPT_OPEN_RE = re.compile(r"\A<!--\s*aw-prompt:")


def _has_legacy_aw_prompt_comment(text: str) -> bool:
    """Return True iff ``text`` opens on line 1 with a legacy ``<!-- aw-prompt: ... -->`` comment."""
    if not text:
        return False
    first_line = text.lstrip("\ufeff").split("\n", 1)[0]
    return bool(_AW_PROMPT_OPEN_RE.match(first_line))


def has_prompt_metadata_comment(text: str) -> bool:
    """Return True iff ``text`` opens on line 1 with a ``<!-- aw-managed-prompt: ... -->`` or legacy ``<!-- aw-prompt: ... -->`` comment."""
    if not text:
        return False
    first_line = text.lstrip("\ufeff").split("\n", 1)[0]
    return bool(
        _MANAGED_PROMPT_COMMENT_RE.match(first_line)
        or _AW_PROMPT_OPEN_RE.match(first_line)
    )


def inject_prompt_metadata_id6(
    text: str, *, id6: str, set_id: Optional[str] = None
) -> str:
    """Return ``text`` with ``Id:`` (and optionally ``Set:``) written into its metadata comment.

    Idempotent: a comment that already declares a valid ``Id:`` is returned unchanged.
    Commentless prompts, post-cutover ``<!-- aw-managed-prompt: ... -->`` mirrors, and prompts
    whose only ``aw-prompt`` comment appears after line 1 are returned unchanged.
    """
    if not _has_legacy_aw_prompt_comment(text):
        return text
    lines = text.split("\n")
    first = lines[0]
    parsed_fields = _parse_metadata_comment(first)
    existing_id = _first_token(parsed_fields.get("Id"))
    if existing_id and _core.is_valid_artifact_id(existing_id):
        return text

    additions = [f"Id: {id6}"]
    set_text = (set_id or "").strip()
    has_set = bool(parsed_fields.get("Set") or parsed_fields.get("set"))
    if set_text and not has_set:
        additions.append(f"Set: {set_text}")
    insert = " | ".join(additions)

    m_kind = re.search(r"(Kind:\s*[^|]+?)(\s*\|)", first)
    if m_kind:
        updated = first[: m_kind.end(1)] + f" | {insert}" + first[m_kind.end(1) :]
    else:
        updated = first.replace(
            f" . {PROMPT_METADATA_TRAILER}",
            f" | {insert} . {PROMPT_METADATA_TRAILER}",
            1,
        )
        if updated == first:
            updated = re.sub(r"\s*-->\s*\Z", f" | {insert} -->", first)
    lines[0] = " ".join(updated.split())
    return "\n".join(lines)


def update_prompt_metadata_status(text: str, status: str) -> str:
    """Return ``text`` with ``Status: <status>`` updated or inserted in its metadata comment.

    Idempotent: if the comment already declares ``status``, returns ``text`` unchanged.
    Commentless prompts, post-cutover ``<!-- aw-managed-prompt: ... -->`` mirrors, and prompts
    whose only ``aw-prompt`` comment appears after line 1 are returned unchanged.
    """
    if not _has_legacy_aw_prompt_comment(text):
        return text
    lines = text.split("\n")
    first = lines[0]
    current = read_text(first, record_type="prompt").legacy_raw_status
    if current == status:
        return text

    if current is not None:
        updated = re.sub(
            r"((?:\A|<!--\s*aw-prompt:|\|)\s*Status:\s*)(?:(?!-->)[^|.\s])+",
            rf"\g<1>{status}",
            first,
            count=1,
        )
    else:
        m_set = re.search(r"(Set:\s*[^|]+?)(\s*\|)", first)
        if m_set:
            updated = (
                first[: m_set.end(1)] + f" | Status: {status}" + first[m_set.end(1) :]
            )
        else:
            m_id = re.search(r"(Id:\s*[^|]+?)(\s*\|)", first)
            if m_id:
                updated = (
                    first[: m_id.end(1)] + f" | Status: {status}" + first[m_id.end(1) :]
                )
            else:
                m_kind = re.search(r"(Kind:\s*[^|]+?)(\s*\|)", first)
                if m_kind:
                    updated = (
                        first[: m_kind.end(1)]
                        + f" | Status: {status}"
                        + first[m_kind.end(1) :]
                    )
                else:
                    updated = first.replace(
                        f" . {PROMPT_METADATA_TRAILER}",
                        f" | Status: {status} . {PROMPT_METADATA_TRAILER}",
                        1,
                    )
                    if updated == first:
                        updated = re.sub(
                            r"\s*-->\s*\Z", f" | Status: {status} -->", first
                        )

    lines[0] = " ".join(updated.split())
    return "\n".join(lines)


def _parse_metadata_comment(first_line: str) -> Dict[str, str]:
    """Key/value pairs of a prompt's leading ``<!-- aw-managed-prompt: ... -->`` or
    ``<!-- aw-prompt: ... -->`` metadata comment, or ``{}`` when ``first_line`` carries neither.

    The trailing ``. Pipeline metadata only...`` or ``. This HTML comment is ...`` pipeline
    trailer is not part of the field list.
    """
    comment_bullets: Dict[str, str] = {}
    clean_line = (first_line or "").lstrip("\ufeff")
    m_prompt = _MANAGED_PROMPT_COMMENT_RE.match(clean_line)
    if m_prompt:
        inner = m_prompt.group(1)
        for marker in (
            " . Pipeline metadata only",
            ". Pipeline metadata only",
            f" . {PROMPT_METADATA_TRAILER}",
            " . This HTML comment is",
            PROMPT_METADATA_TRAILER,
        ):
            if marker in inner:
                inner = inner.split(marker, 1)[0].strip()
                break
        for item in inner.split("|"):
            if ":" in item:
                k, v = item.split(":", 1)
                k_s = k.strip()
                v_s = v.strip()
                if k_s in ("id", "status") and v_s:
                    v_s = v_s.split()[0]
                comment_bullets[k_s] = v_s
        return comment_bullets
    m_aw = re.match(r"\A<!--\s*aw-prompt:\s*(.*?)\s*-->", clean_line, re.DOTALL)
    if not m_aw:
        return comment_bullets
    inner = m_aw.group(1)
    split_aw = _split_prompt_comment(clean_line)
    if split_aw is not None and split_aw[2]:
        inner = split_aw[1]
    else:
        for marker in (
            f" . {PROMPT_METADATA_TRAILER}",
            " . This HTML comment is",
            PROMPT_METADATA_TRAILER,
        ):
            if marker in inner:
                inner = inner.split(marker, 1)[0].strip()
                break
    for item in inner.split("|"):
        if ":" in item:
            k, v = item.split(":", 1)
            comment_bullets[k.strip()] = v.strip()
    return comment_bullets


# --------------------------------------------------------------------------------------
# Workflow-history grammar (IPD `13sef-zad18`, spec `45xew-rij49` C5). Private copies, unchanged in
# behavior, of the ``attention_contract`` history-block reader (with its ``HistoryBlock`` result and
# the record pattern), newest-record rule and ``last_history_at`` derivation, so the one metadata
# reader owns the one history grammar. IPD ``49muh-rif51`` deleted those originals.
# A caller holding only TEXT reaches it through :func:`history_records`.
# --------------------------------------------------------------------------------------

_HISTORY_RECORD_RE = re.compile(r"^- (?P<date>\d{4}-\d{2}-\d{2}) .+$")
_HISTORY_HEADING_RE = re.compile(r"(?m)^## Workflow history[ \t]*\r?$")
_HISTORY_SECTION_HEADING_RE = re.compile(r"^##[ \t]+Workflow history[ \t]*$")
_HISTORY_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class HistoryBlock(NamedTuple):
    records: List[str]
    record_lines: List[str]
    body: str


class HistorySection(NamedTuple):
    before_heading: str
    block: HistoryBlock
    has_heading: bool


def _iter_unfenced_lines(text: str) -> List[Tuple[int, int, int, str]]:
    """Return ``(lineno, start, next_start, line)`` for lines outside fenced code blocks.

    ``lineno`` is 1-based; ``start`` and ``next_start`` are character offsets into ``text``.
    Splits only on ``\\n`` (stripping a trailing ``\\r``) so offsets remain exact and bare
    control characters never fabricate synthetic lines.
    """
    if not text:
        return []
    out: List[Tuple[int, int, int, str]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    lineno = 0
    pos = 0
    n = len(text)
    while pos < n:
        nl = text.find("\n", pos)
        if nl == -1:
            raw_with_eol = text[pos:]
            next_pos = n
        else:
            raw_with_eol = text[pos : nl + 1]
            next_pos = nl + 1
        lineno += 1
        line = _strip_lf_eol(raw_with_eol)
        stripped = line.strip(" \t")
        if not in_fence:
            if stripped.startswith("```") or stripped.startswith("~~~"):
                ch = stripped[0]
                flen = len(stripped) - len(stripped.lstrip(ch))
                # CommonMark: backtick fence info strings cannot contain backticks.
                if not (ch == "`" and "`" in stripped[flen:]):
                    in_fence = True
                    fence_char = ch
                    fence_len = flen
                    pos = next_pos
                    continue
        else:
            if (
                stripped.startswith(fence_char * fence_len)
                and stripped.lstrip(fence_char) == ""
            ):
                in_fence = False
                fence_char = ""
                fence_len = 0
            pos = next_pos
            continue
        out.append((lineno, pos, next_pos, line))
        pos = next_pos
    return out


def _history_block_from_after(after: str, *, need_body: bool = True) -> HistoryBlock:
    """Parse a :class:`HistoryBlock` from the slice immediately following the heading line."""
    records: List[str] = []
    record_lines: List[str] = []

    continuing = False
    current_bullet_is_record = False

    if not need_body:
        # Fast path when caller only needs records/record_lines: avoid splitting the entire
        # remainder of large documents after the terminating heading.
        pos = 0
        n = len(after)
        while pos < n:
            nl = after.find("\n", pos)
            if nl == -1:
                line = after[pos:]
                pos = n
            else:
                line = (
                    after[pos : nl - 1]
                    if (nl > pos and after[nl - 1] == "\r")
                    else after[pos:nl]
                )
                pos = nl + 1
            if line.startswith("## "):
                break
            is_indented = line.startswith(" ") or line.startswith("\t")
            is_blank = not line.strip(" \t")
            if not is_blank and not is_indented and not line.startswith("- "):
                break
            if not is_blank and is_indented and not continuing:
                break

            if is_blank:
                continuing = False
                current_bullet_is_record = False
            elif not is_indented and line.startswith("- "):
                stripped_line = line.rstrip(" \t")
                if _HISTORY_RECORD_RE.match(stripped_line):
                    records.append(stripped_line)
                    record_lines.append(stripped_line)
                    continuing = True
                    current_bullet_is_record = True
                else:
                    continuing = True
                    current_bullet_is_record = False
            elif is_indented:
                if current_bullet_is_record:
                    record_lines.append(line.rstrip(" \t"))
        return HistoryBlock(records, record_lines, "")

    lines = _split_lf_lines_keepends(after)
    terminating_idx: Optional[int] = None

    for idx, raw_line in enumerate(lines):
        line = _strip_lf_eol(raw_line)
        if line.startswith("## "):
            terminating_idx = idx
            break
        is_indented = line.startswith(" ") or line.startswith("\t")
        is_blank = not line.strip(" \t")
        if not is_blank and not is_indented and not line.startswith("- "):
            terminating_idx = idx
            break
        if not is_blank and is_indented and not continuing:
            terminating_idx = idx
            break

        if is_blank:
            continuing = False
            current_bullet_is_record = False
        elif not is_indented and line.startswith("- "):
            stripped_line = line.rstrip(" \t")
            if _HISTORY_RECORD_RE.match(stripped_line):
                records.append(stripped_line)
                record_lines.append(stripped_line)
                continuing = True
                current_bullet_is_record = True
            else:
                continuing = True
                current_bullet_is_record = False
        elif is_indented:
            if current_bullet_is_record:
                record_lines.append(line.rstrip(" \t"))

    if not need_body or terminating_idx is None:
        body = ""
    else:
        rem_lines = [_strip_lf_eol(ln) for ln in lines[terminating_idx:]]
        while rem_lines and not rem_lines[0].strip(" \t"):
            rem_lines.pop(0)
        body = "\n".join(rem_lines).rstrip()

    return HistoryBlock(records, record_lines, body)


def _history_block(text: str, *, need_body: bool = True) -> HistoryBlock:
    """The canonical, pure reader for an artifact's ``## Workflow history`` block.

    States the bounding rule ONCE and returns a :class:`HistoryBlock` with:
      - ``records``: column-zero records matching :data:`_HISTORY_RECORD_RE` against ``line.rstrip()``
        (never ``strip()``), returned with trailing whitespace stripped, in file order (newest-first).
      - ``record_lines``: flat, file-order list of every record line FOLLOWED BY its indented
        continuation lines (each ``rstrip()``ed, indentation KEPT, blank lines dropped; non-record
        bullets and their continuations excluded). `"\n".join(record_lines)` re-emits each record
        with its wrapped text.
      - ``body``: remaining text from the terminating line on with leading blank lines removed and
        trailing whitespace ``rstrip()``ed, but the first line's indentation PRESERVED (never
        ``.strip()``/``.lstrip()``; ``""`` when there is none).

    THE BOUNDING RULE (plan ``84wan-gut72``, Set ``histdedup``):
    1. Locate the heading with ``(?m)^## Workflow history[ \t]*$`` (missing heading yields
       ``HistoryBlock([], [], "")``).
    2. Scan subsequent lines. The block ENDS at:
       - the next line starting with ``## ``, OR
       - the first non-blank line starting at COLUMN ZERO that is not a ``- `` bullet, OR
       - an INDENTED non-blank line that does not directly continue a bullet (a blank line ends
         continuation, so a blank-separated indented quotation is NOT part of the block).
    3. Inside the block, a record is a column-zero line matching :data:`_HISTORY_RECORD_RE` against
       ``line.rstrip()``. Any following indented line directly continuing it is part of ``record_lines``.
       Non-record bullets and their continuations are dropped from both ``records`` and ``record_lines``.

    CANONICAL NEWEST RECORD:
    ``_newest_history_record(_history_block(t).records)`` is the canonical newest record.

    WHY THIS RULE WAS CHOSEN (findings F-01..F-07):
    - F-01: Disagreement between readers (column-zero bounding vs. heading-only section slicing)
      caused `status_set` to judge an indented-only line as a duplicate while the writer could not
      preserve it, suppressing writes.
    - F-02..F-04: Strict bounding was wrong for plans wrapping records onto continuation lines (155 plans,
      F-03), while loose bounding re-opened the `44xuc-tos33` defect where indented prose quotations in bodies
      were counted as records (F-04). This rule agrees with today's answers across all 2489 tracked
      artifacts carrying history, changing zero consumer answers.
    - F-06: Writers need `record_lines` (not `records` alone) and a shared body boundary (`_extract_body`,
      E-06) so wrapped records and their following records are not duplicated on reattachment.
    - F-07: De-indenting a blank-separated indented quotation in `body` turns it into a column-zero record
      on the next rewrite (`44xuc-tos33` defect by another route); preserving leading indentation prevents this.
    """
    m = _HISTORY_HEADING_RE.search(text)
    if not m:
        return HistoryBlock([], [], "")

    after = text[m.end() :]
    if after.startswith("\r\n"):
        after = after[2:]
    elif after.startswith("\n"):
        after = after[1:]

    return _history_block_from_after(after, need_body=need_body)


def _newest_history_record(history_lines: List[str]) -> Optional[str]:
    """THE ONE RULE for "which of these ``## Workflow history`` lines is the newest": the FIRST one
    matching :data:`_HISTORY_RECORD_RE`, or ``None`` when there is no record.

    NEWEST-FIRST IS THE WRITER'S CONTRACT, not an assumption. Every history writer PREPENDS its new
    record directly under the heading: ``status_set.apply_status_change`` does it with
    ``new_lines.insert(i + 1, hist_entry)`` and documents it at length, and
    ``ipd_lifecycle._plan_status_events`` REVERSES a plan's inline records to get oldest-first on
    exactly that premise. So the first record in file order is the most recent one.

    WHY THIS FUNCTION EXISTS AT ALL, since the answer is a measured bug and not a tidy-up. There used
    to be TWO readers of this one question and they DISAGREED: ``plan_readiness
    .extract_newest_history_entry`` took the FIRST record (and carries an explicit warning that
    taking the last one "is the bug this function replaced"), while ``last_history_at`` right below
    took the LAST. Measured over this repository at ``2362b102`` with the production parser, the
    last-in-file-order rule reported a date that was NOT the artifact's newest record for 373 of 679
    multi-record plans, 153 of 200 backlog items and 8 of 21 specs. The defect was invisible for
    specs and backlog only because their inline history had been slimmed to a single line, where the
    first and last record coincide - which is why plan ``36hub-bih34`` had to fix this reader BEFORE
    E-08 let those two trees keep a second line again.

    DELIBERATELY POSITIONAL, NOT MAX-BY-DATE, and this is a safety property rather than a style
    choice. A "newest = greatest date" scan was measured and REJECTED: it changes which record
    ``extract_newest_history_entry`` returns for 67 plans, and for 20 of those it flips
    ``plan_readiness.history_verdict_approves`` from False to True, because a plan's final dated
    ``approved``/``executed`` line would start being read as its newest REVIEW verdict. That function
    gates UNATTENDED promotion to an executable tier, so a date-max rule would silently widen a live
    approval gate. A record out of date order on disk is a data problem to report, never a licence
    for the reader to reorder history it cannot see the intent of.

    Pure and total; ``history_lines`` is an already-bounded section (see
    :func:`history_records` and :func:`history_section_lines`), never whole file text.
    """

    for line in history_lines:
        if _HISTORY_RECORD_RE.match(line):
            return line
    return None


def _last_history_at(
    history_lines: Sequence[Union[str, Dict[str, Any]]],
) -> Optional[str]:
    """Derive ``last_history_at`` from parsed ``## Workflow history`` lines or ``artifact_meta.history``
    event dicts: the date of the NEWEST record, or ``None`` when there is no record. Never uses file
    mtime (Section 8.5).

    The NAME is historical and is kept because it is the published field name in
    ``aw attention --format json`` and in the spec's Section 8.5; it means "the date this artifact was
    last touched", never "the date on the last line". :func:`_newest_history_record` is the single
    shared rule that decides which record that is, so no two readers in this toolkit can disagree
    about the answer.
    """

    if not history_lines:
        return None
    if isinstance(history_lines[0], dict):
        str_lines = [
            ev["line"]
            for ev in history_lines
            if isinstance(ev, dict) and isinstance(ev.get("line"), str) and ev["line"]
        ]
        if str_lines:
            newest = _newest_history_record(str_lines)
            if newest is None:
                return None
            m = _HISTORY_RECORD_RE.match(newest)
            return m.group("date") if m else None
        # Log-format events without legacy line records: newest event date (seq ASC -> last event).
        for ev in reversed(history_lines):
            if not isinstance(ev, dict):
                continue
            obs = ev.get("observed_day")
            if isinstance(obs, str) and _HISTORY_DATE_RE.match(obs.strip()):
                return obs.strip()
            at_val = ev.get("at")
            if isinstance(at_val, str) and len(at_val) >= 10:
                day = at_val[:10]
                if _HISTORY_DATE_RE.match(day):
                    return day
        return None
    newest = _newest_history_record(list(history_lines))  # type: ignore[arg-type]
    if newest is None:
        return None
    m = _HISTORY_RECORD_RE.match(newest)
    return m.group("date") if m else None


# A spec's status is a single front-matter bullet ``- Status: <bare-enum-token>`` with NO trailing
# prose. Moved here from ``attention_contract`` (IPD `49muh-rif51`, spec `45xew-rij49` C5); a caller reaches
# it through :func:`spec_status_bullet`.
_SPEC_STATUS_RE = re.compile(r"^- Status:[ \t]*(?P<value>\S+)[ \t]*$")


def spec_status_bullet(line: str) -> Optional[str]:
    """Return the bare status token when ``line`` is a spec ``- Status: <token>`` bullet, else ``None``.

    A bullet carrying trailing prose (``- Status: approved (2026-09-25)``) is not a bare-enum status
    and answers ``None``. For a caller that needs the LINE INDEX of the status bullet (for example a
    rewriter), which :func:`read_text` does not report.
    """

    m = _SPEC_STATUS_RE.match(line)
    return m.group("value") if m else None


def history_records(text: str) -> HistoryBlock:
    """Return the ``## Workflow history`` block of artifact ``text`` as a :class:`HistoryBlock`.

    THE SINGLE HISTORY GRAMMAR for a caller that holds only TEXT (for example staged text with no
    id6, or a migration rewriting a file). A caller that has an id6 uses :func:`history` or
    :func:`read` instead. See :func:`_history_block` for the bounding rule and
    :func:`_newest_history_record` for which record is newest.
    """

    return _history_block(text)


def split_history_section(text: str) -> HistorySection:
    """Split ``text`` at its first unfenced column-zero ``## Workflow history`` heading.

    Locates an unfenced column-zero heading matching ``^##[ \\t]+Workflow history[ \\t]*$``
    and returns ``HistorySection(before_heading, block, has_heading)``. When no unfenced
    heading is present, returns ``HistorySection(text, HistoryBlock([], [], ""), False)``.
    """

    for _lineno, start, next_start, line in _iter_unfenced_lines(text):
        if _HISTORY_SECTION_HEADING_RE.match(line):
            return HistorySection(
                before_heading=text[:start],
                block=_history_block_from_after(text[next_start:]),
                has_heading=True,
            )
    return HistorySection(text, HistoryBlock([], [], ""), False)


def history_record_blocks(text: str) -> List[List[str]]:
    """Split the unfenced ``## Workflow history`` section into blank-line-separated record blocks.

    Scans from the first unfenced column-zero ``## Workflow history`` heading through the next
    unfenced ``## `` heading. Each returned block is a contiguous list of column-zero
    ``- YYYY-MM-DD ...`` records; indented continuation lines stay attached to the current block
    without splitting it.
    """

    in_hist = False
    blocks: List[List[str]] = []
    current_block: List[str] = []

    for _lineno, _start, _next_start, line in _iter_unfenced_lines(text):
        if not in_hist:
            if _HISTORY_SECTION_HEADING_RE.match(line):
                in_hist = True
            continue
        if line.startswith("## "):
            break
        if not line.strip(" \t"):
            if current_block:
                blocks.append(current_block)
                current_block = []
            continue
        stripped_right = line.rstrip(" \t")
        if _HISTORY_RECORD_RE.match(stripped_right):
            current_block.append(stripped_right)

    if current_block:
        blocks.append(current_block)
    return blocks


def history_section_lines(text: str) -> List[Tuple[int, str]]:
    """Return 1-based ``(lineno, raw_line)`` tuples for ``- `` bullets in ``## Workflow history``.

    Scans the first unfenced column-zero ``## Workflow history`` section through the next
    unfenced ``## `` heading, skipping fenced code blocks and collecting every bullet line
    matching ``raw_line.lstrip().startswith("- ")``.
    """
    if not text or "## " not in text:
        return []

    raw_lines = _split_lf_lines(text)

    has_fences = ("```" in text) or ("~~~" in text)
    in_hist = False
    out: List[Tuple[int, str]] = []

    if not has_fences:
        for lineno, line in enumerate(raw_lines, 1):
            if not in_hist:
                if line.startswith("## ") and _HISTORY_SECTION_HEADING_RE.match(line):
                    in_hist = True
                continue
            if line.startswith("## "):
                break
            if line.lstrip(" \t").startswith("- "):
                out.append((lineno, line))
        return out

    in_fence = False
    fence_char = ""
    fence_len = 0
    for lineno, line in enumerate(raw_lines, 1):
        if "`" in line or "~" in line:
            stripped = line.strip(" \t")
            if not in_fence:
                if stripped.startswith("```") or stripped.startswith("~~~"):
                    ch = stripped[0]
                    flen = len(stripped) - len(stripped.lstrip(ch))
                    if not (ch == "`" and "`" in stripped[flen:]):
                        in_fence = True
                        fence_char = ch
                        fence_len = flen
                        continue
            else:
                if (
                    stripped.startswith(fence_char * fence_len)
                    and stripped.lstrip(fence_char) == ""
                ):
                    in_fence = False
                    fence_char = ""
                    fence_len = 0
                continue
        elif in_fence:
            continue
        if not in_hist:
            if line.startswith("## ") and _HISTORY_SECTION_HEADING_RE.match(line):
                in_hist = True
            continue
        if line.startswith("## "):
            break
        if line.lstrip(" \t").startswith("- "):
            out.append((lineno, line))

    return out


def history_record_date(line: str) -> Optional[str]:
    """The ``YYYY-MM-DD`` date of ``line`` when it is one ``## Workflow history`` record
    (``- YYYY-MM-DD <text>``), else ``None``.

    The record grammar for a caller that already holds a single line (for example a line-by-line
    scanner, or a test filtering lines). It is the grammar :func:`history_records` applies; it does
    not bound the section, so a caller holding whole text uses :func:`history_records` instead.
    """

    m = _HISTORY_RECORD_RE.match(line)
    return m.group("date") if m else None


def is_history_record(line: str) -> bool:
    """True iff ``line`` is one ``## Workflow history`` record (see :func:`history_record_date`)."""

    return history_record_date(line) is not None


def history_record_status_token(line: str) -> Optional[str]:
    """Return the normalized lowercase status token from a legacy history bullet, or ``None``.

    Parses ``- YYYY-MM-DD <status>[:] ...`` without a regex literal, validating an ASCII
    ``YYYY-MM-DD`` date, stripping trailing colons from the status token, and lowercasing it.
    Returns ``None`` for non-bullet lines, malformed dates, missing tokens, or colon-only tokens.
    """
    s = line.strip()
    if len(s) < 14 or not s.startswith("-") or not s[1].isspace():
        return None
    parts = s[1:].lstrip().split(None, 2)
    if len(parts) < 2:
        return None
    day, raw_tok = parts[0], parts[1]
    digits = day[:4] + day[5:7] + day[8:]
    if (
        len(day) != 10
        or day[4] != "-"
        or day[7] != "-"
        or not digits.isascii()
        or not digits.isdigit()
    ):
        return None
    cleaned = raw_tok.rstrip(":").lower()
    return cleaned if cleaned else None


def _history_records_to_events(records: Sequence[str]) -> List[Dict[str, Any]]:
    """Convert parsed ``## Workflow history`` record lines into event dicts in file order.

    Returns JSON-serializable legacy event dictionaries with 1-based ``seq`` in file order
    (newest-first), matching the ``seq``, ``line``, and ``observed_day`` fields used by
    ``m0001_metadata_v2.load_legacy_artifact`` and :func:`_last_history_at` alongside
    ``"op": "legacy"``.
    """
    return [
        {
            "op": "legacy",
            "seq": idx,
            "line": line,
            "observed_day": history_record_date(line),
        }
        for idx, line in enumerate(records, start=1)
    ]


def _parse_bullet_metadata_full(
    text: str,
) -> Tuple[
    Dict[str, str], Dict[str, str], Dict[str, List[str]], Optional[str], List[str]
]:
    """Parse strict `^- <Key>:`, loose `^-[ \\t]*<Key>:`, and multi-entry lineage bullets before first ##+ heading.

    Lines break only at `\\n` (after `\\r\\n` is normalized), as the deleted `specs._read_*` readers
    did. `str.splitlines()` also breaks at a bare `\\r`, C1 NEL, U+2028 and other separators, which
    would cut a bullet value short (hiding an unsafe control character from the descriptive-safety
    checks) and let text after it be read as a forged bullet.
    """
    bullets: Dict[str, str] = {}
    loose_bullets: Dict[str, str] = {}
    lineage_values: Dict[str, List[str]] = {}
    title: Optional[str] = None
    first_h1_done = False
    in_fence = False
    fence_char = ""
    fence_len = 0

    pos = 0
    n = len(text)
    while pos <= n:
        nl = text.find("\n", pos)
        if nl == -1:
            line = text[pos:]
            pos = n + 1
        else:
            line = text[pos:nl]
            if line.endswith("\r"):
                line = line[:-1]
            pos = nl + 1

        stripped = line.strip()
        if not in_fence:
            if stripped.startswith("```") or stripped.startswith("~~~"):
                ch = stripped[0]
                in_fence = True
                fence_char = ch
                fence_len = len(stripped) - len(stripped.lstrip(ch))
                continue
        else:
            if (
                stripped.startswith(fence_char * fence_len)
                and stripped.lstrip(fence_char) == ""
            ):
                in_fence = False
                fence_char = ""
                fence_len = 0
            continue

        if not first_h1_done and stripped.startswith("# "):
            title = stripped[2:].strip()
            first_h1_done = True
            continue

        if stripped.startswith("##") and _HEADING2_RE.match(stripped):
            break

        if line.startswith("-"):
            m_strict = _STRICT_BULLET_RE.match(line)
            if m_strict:
                k = m_strict.group(1).strip()
                v = m_strict.group(2).strip()
                bullets.setdefault(k, v)
                loose_bullets.setdefault(k, v)
                rel = _LINEAGE_BULLET_KEYS.get(k)
                if rel is None:
                    cand_rel = k.lower().replace("-", "_")
                    if cand_rel in _LINEAGE_RELATIONS:
                        rel = cand_rel
                if rel is not None and v:
                    lineage_values.setdefault(rel, []).append(v)
            else:
                m_loose = _LOOSE_BULLET_RE.match(line)
                if m_loose:
                    k_l = m_loose.group(1).strip()
                    v_l = m_loose.group(2).strip()
                    loose_bullets.setdefault(k_l, v_l)
                    if k_l in ("From-Backlog", "From-Spec") and v_l:
                        lineage_values.setdefault(_LINEAGE_BULLET_KEYS[k_l], []).append(
                            v_l
                        )

    history_lines = _history_block(text, need_body=False).records
    return bullets, loose_bullets, lineage_values, title, history_lines


def _parse_bullet_metadata_with_loose(
    text: str,
) -> Tuple[Dict[str, str], Dict[str, str], Optional[str], List[str]]:
    """Parse strict `^- <Key>:` and loose `^-[ \\t]*<Key>:` bullets before first ##+ heading."""
    bullets, loose_bullets, _, title, history_lines = _parse_bullet_metadata_full(text)
    return bullets, loose_bullets, title, history_lines


def _parse_bullet_metadata(
    text: str,
) -> Tuple[Dict[str, str], Optional[str], List[str]]:
    """Parse strict bullet block before first ## heading. Returns (bullets, title, history_lines).

    THE BULLET REGION STARTS AT THE TOP OF THE FILE, not after a `# ` title (backlog `57fas-naj46`).
    It is the same region `artifact_meta.metadata_region` bounds every other reader to: everything
    before the first `##` heading, with an optional leading `# ` title inside it. Backlog items
    carry no title line at all (they open with `- Id:`), so a loader that started reading only
    after a title dropped every backlog item's bullets; measured on this repository on 2026-11-07,
    that cost 1146 backlog records their status in the cache.
    """
    bullets, _, title, history_lines = _parse_bullet_metadata_with_loose(text)
    return bullets, title, history_lines


def _parse_frontmatter(text: str) -> Optional[Dict[str, object]]:
    """Parse a leading ``---`` frontmatter block into a mapping, or None if absent/malformed.

    Copy of ``research_contract.parse_frontmatter`` with unchanged behavior (IPD `26gar-guj54`), so the
    original can be deleted (IPD `13sef-zad18`) while its exact framing stays available here: scalars
    become ``str`` (empty string for an empty value), ``[a, b]`` becomes a ``list`` of trimmed
    strings (``[]`` for empty), a repeated key keeps its LAST value, and a block with no closing
    ``---`` is malformed (None). The loader's own `_parse_yaml_front_matter` differs (first value
    wins, lists stay strings) and is not replaced by this.
    """

    lines = _split_lf_lines(text)
    if not lines or lines[0].strip(" \t") != "---":
        return None
    data: Dict[str, object] = {}
    for line in lines[1:]:
        if line.strip(" \t") == "---":
            return data
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip(" \t")
        val = val.strip(" \t")
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip(" \t")
            data[key] = [x.strip(" \t") for x in inner.split(",")] if inner else []
        else:
            data[key] = val
    return None


def front_matter_mapping(text: str) -> Optional[Dict[str, object]]:
    """Return ``text``'s leading ``---`` block as a raw key/value mapping, or None.

    For a caller that holds only TEXT and needs the verbatim research front-matter keys and their
    last-wins values (record creation, adoption and the m0001 migration), rather than the normalized
    `State` that `read_text` returns. See `_parse_frontmatter` for the exact framing.
    """

    return _parse_frontmatter(text)


def _parse_yaml_front_matter(text: str) -> Tuple[Dict[str, str], Optional[str]]:
    """Parse YAML front matter (research reports)."""
    lines = _split_lf_lines(text)
    if not lines or lines[0].strip(" \t") != "---":
        return {}, None
    data: Dict[str, str] = {}
    closing_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip(" \t") == "---":
            closing_idx = i
            break
        m = _YAML_KEY_RE.match(lines[i])
        if m:
            data.setdefault(m.group(1).strip(" \t"), m.group(2).strip(" \t"))
    if closing_idx == -1:
        return {}, None
    title: Optional[str] = None
    for j in range(closing_idx + 1, len(lines)):
        stripped_j = lines[j].strip(" \t")
        if stripped_j.startswith("# "):
            title = stripped_j[2:].strip(" \t")
            break
    return data, title


def stored_path(
    abs_path: Union[str, Path],
    records_root: Union[str, Path],
    repo_root: Optional[Union[str, Path]] = None,
) -> str:
    """Return the cache-stored path for ``abs_path``: records-relative or ``@repo/...``."""
    rec_resolved = _core._resolved_root(Path(records_root))
    abs_p = Path(abs_path)
    # Fast path: when abs_path is already normalized under rec_resolved with no symlink
    # component (the common case inside os.walk loops), avoid repeating realpath().
    if not abs_p.is_symlink():
        abs_str = str(abs_p)
        rec_str = str(rec_resolved)
        sep = os.sep
        rec_prefix = rec_str if rec_str.endswith(sep) else rec_str + sep
        if abs_str.startswith(rec_prefix) and ".." not in abs_str:
            rel = abs_str[len(rec_prefix) :]
            if rel:
                return rel.replace("\\", "/") if sep == "\\" else rel
    resolved = abs_p.resolve()
    try:
        return resolved.relative_to(rec_resolved).as_posix()
    except ValueError:
        pass
    if repo_root is not None:
        repo_resolved = _core._resolved_root(Path(repo_root))
        try:
            return "@repo/" + resolved.relative_to(repo_resolved).as_posix()
        except ValueError:
            pass
    raise ValueError(
        f"path {abs_path!r} is inside neither records_root {records_root!r} nor repo_root {repo_root!r}"
    )


def source_path(
    stored: Union[str, Path],
    records_root: Union[str, Path],
    repo_root: Optional[Union[str, Path]] = None,
) -> Path:
    """Map a cache-stored path (records-relative or ``@repo/...``) back to a filesystem Path."""
    s = str(stored).replace("\\", "/")
    if s.startswith("@repo/"):
        if repo_root is None:
            raise ValueError(f"repo_root is required to resolve stored path {s!r}")
        rel = s[len("@repo/") :]
        if not rel or rel.startswith("/") or ".." in Path(rel).parts:
            raise ValueError(f"unsafe @repo/ stored path: {s!r}")
        return Path(repo_root) / rel
    if not s or Path(s).is_absolute() or ".." in Path(s).parts:
        raise ValueError(f"unsafe stored path: {s!r}")
    return Path(records_root) / s


def _scan_repo_root(ctx: Any, records_root: Path) -> Optional[Path]:
    """Return the repository root for extra-root scanning and ``@repo/`` resolution."""
    if ctx is not None:
        raw_repo = getattr(ctx, "repo_root", None)
        if raw_repo:
            return _resolve_root_path(Path(raw_repo))
        raw_target = getattr(ctx, "target_repo", None)
        if raw_target:
            return _resolve_root_path(Path(raw_target))
    return _proj_ctx.record_git_root(records_root)


def _meta_state_root(ctx: Any) -> Path:
    """Resolve the state root for artifact metadata locks, operation journals, and index.db.

    When ``ctx`` is a resolved ProjectContext with stored ``records_backend == "home"``
    (or ``clean-delta`` delivery mode) and ``logical_roots["state"]`` still points to the
    default tracked in-target path ``<target_repo>/.aw/state``, route metadata state to
    ``<effective_aw_home>/projects/<project_id>/state`` so metadata locks and caches never
    dirty a clean home-backed target checkout. Any explicit ``local.json`` ``state_root``
    override (external or custom in-target), ``companion``, ``repository``,
    ``repository-untracked``, unconfigured repositories (``builtin_defaults``), and
    synthetic contexts without ``target_repo``/``records_backend`` keep
    ``logical_roots["state"]`` unchanged.
    """
    state = Path(ctx.logical_roots["state"])
    target_repo = getattr(ctx, "target_repo", None)
    if not target_repo:
        return state
    try:
        default_in_target_state = _resolve_root_path(
            _resolve_root_path(Path(target_repo)) / ".aw" / "state"
        )
        is_default_in_target = _resolve_root_path(state) == default_in_target_state
    except OSError:
        return state
    if not is_default_in_target:
        return state
    rec_prov = (getattr(ctx, "provenance", None) or {}).get("records_backend")
    rec_src = (
        rec_prov.get("source")
        if isinstance(rec_prov, dict)
        else getattr(rec_prov, "source", None)
    )
    if getattr(
        ctx, "records_backend", None
    ) == _proj_ctx.RecordsBackend.HOME.value and (
        rec_src in ("project_durable_config", "machine_local_binding")
        or getattr(ctx, "delivery_mode", None) == "clean-delta"
    ):
        effective_aw_home = getattr(ctx, "effective_aw_home", None)
        project_id = getattr(ctx, "project_id", None)
        if effective_aw_home and project_id:
            return Path(effective_aw_home) / "projects" / project_id / "state"
    return state


def _meta_records_root(ctx: Any) -> Path:
    """Resolve the records root for artifact metadata operations.

    When ``ctx`` is a resolved ProjectContext with ``target_repo`` and mapping-typed
    ``provenance["records_backend"]`` whose source is unstored
    (``builtin_defaults``, ``global_defaults``, or ``named_global_profile``) and
    ``delivery_mode != "clean-delta"``, align the records root to
    ``<target_repo>/.aw/records`` so ``artifact_meta`` matches
    ``project_context.project_records_dir(target_repo)`` on bare repositories.
    Otherwise (explicit flags, stored ``project.json`` or ``local.json`` placements,
    ``clean-delta`` delivery mode, unrecognized provenance, or synthetic contexts
    such as ``LegacyContext``, ``meta_cli.MetaContext``, and ``_GitReadAtCtx``),
    return ``Path(ctx.logical_roots["records"])`` unchanged.
    """
    records = Path(ctx.logical_roots["records"])
    target_repo = getattr(ctx, "target_repo", None)
    if not target_repo:
        return records
    provenance = getattr(ctx, "provenance", None)
    if not isinstance(provenance, Mapping) or "records_backend" not in provenance:
        return records
    rec_prov = provenance["records_backend"]
    rec_src = (
        rec_prov.get("source")
        if isinstance(rec_prov, Mapping)
        else getattr(rec_prov, "source", None)
    )
    if (
        rec_src in ("builtin_defaults", "global_defaults", "named_global_profile")
        and getattr(ctx, "delivery_mode", None) != "clean-delta"
    ):
        return Path(target_repo) / ".aw" / "records"
    return records


def _default_meta_context() -> Any:
    """Build the default records-aligned metadata context for the current working directory.

    Locates the repository root via ``project_context.find_project_root()``, falling back
    to ``project_context._find_git_root(os.getcwd())`` and then ``Path.cwd().resolve()``,
    and returns ``legacy_context(repo_root)``.
    """
    repo_root = _proj_ctx.find_project_root()
    if repo_root is None:
        git_root = _proj_ctx._find_git_root(os.getcwd())
        repo_root = Path(git_root) if git_root is not None else Path.cwd().resolve()
    return legacy_context(repo_root)


def _resolve_ctx_and_roots(project_context: Any) -> Tuple[Any, Path, Path]:
    """Resolve ``(ctx, records_root, state_root)`` for an ``artifact_meta`` entry point."""
    if project_context is None:
        ctx = _default_meta_context()
        return ctx, Path(ctx.logical_roots["records"]), _meta_state_root(ctx)
    return (
        project_context,
        _meta_records_root(project_context),
        _meta_state_root(project_context),
    )


def load_legacy_review(
    path: Path,
    records_root: Path,
    text: Optional[str] = None,
    *,
    repo_root: Optional[Path] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Load a `.review.md` file (spec 4.1a YAML mirror or legacy 5-bullet) into review_files and reviews rows."""
    if text is None:
        text = path.read_text(encoding="utf-8")

    filename = path.name
    scan_repo = (
        Path(repo_root)
        if repo_root is not None
        else _scan_repo_root(None, records_root)
    )
    rel_path = stored_path(path, records_root, scan_repo)

    # Filename id6 (4.1a K4 fallback when filename id6 != subject_id)
    m_attr = _naming.parse_attributed(filename)
    filename_id = m_attr.id6 if m_attr else None
    if not filename_id:
        m_c = _naming.parse_clustered(filename)
        filename_id = m_c.group("id6") if m_c else None

    mirror: Optional[Dict[str, Any]] = None
    try:
        mirror = parse_review_mirror(text)
    except ValueError:
        mirror = None

    bullets: Dict[str, str] = {}
    if mirror is not None:
        subject_id = str(mirror["subject"])
    else:
        bullets, _, _ = _parse_bullet_metadata(text)
        subject_id = bullets.get("Subject-Id") or bullets.get("Subject") or ""
        if not subject_id and filename_id:
            subject_id = filename_id

    validate_id6(subject_id)

    # Parse review text once for parse_ok and anchored round headings outside code fences
    parse_ok = 1
    parsed_rounds: List[int] = []
    try:
        doc = _rev_findings.parse_review_text(text)
        parse_ok = 0 if doc.diagnostics else 1
        parsed_rounds = [r.number for r in doc.rounds]
    except Exception:
        parse_ok = 0
        parsed_rounds = []

    rounds = sorted(set(parsed_rounds)) if parsed_rounds else [1]
    round_count = len(rounds)
    last_round = max(rounds)

    # Binding ref (4.1a K4):
    review_ref = _extract_review_file_ref(
        filename, subject_id, mirror=mirror, bullets=bullets
    )

    review_file_row = {
        "path": rel_path,
        "subject_id6": subject_id,
        "review_ref": review_ref,
        "round_count": round_count,
        "parse_ok": parse_ok,
    }

    # For spec 4.1a YAML mirrors, the subject's `.aw/records/meta/<subject_id>.jsonl` owns
    # `op: "review"` rows; do not synthesize rows from the mirror file.
    if mirror is not None:
        return review_file_row, []

    review_kind = review_kind_of_file(rel_path)

    # One row per round. Verdict, Reviewer, Reviewed-At on LAST round only (K5a)
    reviews_list: List[Dict[str, Any]] = []
    verdict_raw = bullets.get("Verdict")
    reviewer_raw = bullets.get("Reviewer")
    reviewed_at_raw = bullets.get("Reviewed-At") or bullets.get("Date")
    readiness_raw = bullets.get("Readiness")
    rdepth_raw = bullets.get("Review-Depth")
    fsummary_raw = bullets.get("Findings")

    for seq, r in enumerate(rounds, start=1):
        is_last = r == last_round
        reviews_list.append(
            {
                "subject_id6": subject_id,
                "source_path": rel_path,
                "seq": seq,
                "review_ref": review_ref,
                "round": r,
                "review_kind": review_kind,
                "verdict": verdict_raw
                if is_last and verdict_raw in GATE_VERDICTS
                else None,
                "legacy_verdict": verdict_raw if is_last else None,
                "observed_day": reviewed_at_raw if is_last else None,
                "readiness": readiness_raw if is_last else None,
                "review_depth": rdepth_raw if is_last else None,
                "findings_summary": fsummary_raw if is_last else None,
                "reviewer": reviewer_raw if is_last else None,
            }
        )

    return review_file_row, reviews_list


# --------------------------------------------------------------------------------------
# 10. Freshness Check & Source Loader (E-07, E-10, 4.3)
# --------------------------------------------------------------------------------------


def _compute_digest(path: Path) -> str:
    """Compute SHA-256 digest of working-tree bytes."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _compute_oq_rel_prefix(records_root: Path, scan_repo: Optional[Path]) -> str:
    """Return the repo-relative POSIX prefix for ``records_root``, or ``""``."""
    repo_dir = scan_repo
    if repo_dir is None:
        repo_dir = _proj_ctx.record_owner_root(records_root)
        if (
            repo_dir is None
            and records_root.name == "records"
            and records_root.parent.name in (".aw", ".agents")
        ):
            repo_dir = records_root.parent.parent
    return _records_rel_prefix(records_root, repo_dir) if repo_dir is not None else ""


def _oq_source_path(path_str: str, rel_prefix: str) -> str:
    """Convert a cache-stored path into a repo-relative POSIX ``open_questions.source_path``."""
    p_norm = path_str.replace("\\", "/")
    if p_norm.startswith("@repo/"):
        return p_norm[len("@repo/") :]
    return f"{rel_prefix}/{p_norm}" if rel_prefix else p_norm


_LEGACY_OQ_INDEXED_TYPES: FrozenSet[str] = frozenset(("ipd", "spec", "backlog"))


def _sync_body_metrics_oq_counts(
    conn: sqlite3.Connection,
    artifact_id: str,
    *,
    only_if_present: bool = False,
) -> None:
    """Recompute ``body_metrics.oqs`` and ``rqs`` for ``artifact_id`` from ``open_questions``.

    When ``only_if_present`` is True (for record types whose legacy Markdown questions are not
    indexed in ``open_questions``, such as ``research``/``release``/``prompt``), leave
    ``body_metrics`` untouched if ``open_questions`` has no rows for ``artifact_id``.
    """
    row = conn.execute(
        """SELECT
               COUNT(*),
               COALESCE(SUM(CASE WHEN status IN ('open', 'deferred') THEN 1 ELSE 0 END), 0),
               COALESCE(SUM(CASE WHEN status = 'resolved' THEN 1 ELSE 0 END), 0)
           FROM open_questions
           WHERE artifact_id = ?""",
        (artifact_id,),
    ).fetchone()
    total = int(row[0] or 0) if row else 0
    if only_if_present and total == 0:
        return
    oqs = int(row[1] or 0) if row else 0
    rqs = int(row[2] or 0) if row else 0
    conn.execute(
        "UPDATE body_metrics SET oqs = ?, rqs = ? WHERE id6 = ?",
        (oqs, rqs, artifact_id),
    )


def _delete_artifact_projection(
    conn: sqlite3.Connection,
    id6: str,
    *,
    include_legacy_reviews: bool = False,
) -> None:
    """Remove cached projection rows for ``id6`` (preserving ``legacy`` open questions and,
    unless ``include_legacy_reviews`` is True, legacy review-file rows keyed by ``source_path``)."""
    conn.execute("DELETE FROM artifacts WHERE id6 = ?", (id6,))
    for t in SUPPORTED_TYPES:
        conn.execute(f'DELETE FROM "{t}" WHERE id6 = ?', (id6,))
    conn.execute("DELETE FROM scope_paths WHERE id6 = ?", (id6,))
    conn.execute("DELETE FROM artifact_paths WHERE id6 = ?", (id6,))
    conn.execute("DELETE FROM scope_exceptions WHERE id6 = ?", (id6,))
    conn.execute("DELETE FROM changed_paths WHERE id6 = ?", (id6,))
    conn.execute(
        "DELETE FROM plan_items WHERE id6 = ? AND source = 'finalize'",
        (id6,),
    )
    conn.execute("DELETE FROM turns WHERE id6 = ?", (id6,))
    conn.execute("DELETE FROM turn_items WHERE id6 = ?", (id6,))
    conn.execute("DELETE FROM dependencies WHERE dependent_id6 = ?", (id6,))
    conn.execute("DELETE FROM lineage WHERE child_id6 = ?", (id6,))
    conn.execute("DELETE FROM graduation_targets WHERE source_id6 = ?", (id6,))
    conn.execute("DELETE FROM release_gates WHERE id6 = ?", (id6,))
    conn.execute("DELETE FROM gates WHERE id6 = ?", (id6,))
    conn.execute("DELETE FROM events WHERE id6 = ?", (id6,))
    conn.execute("DELETE FROM field_changes WHERE id6 = ?", (id6,))
    if include_legacy_reviews:
        conn.execute("DELETE FROM reviews WHERE subject_id6 = ?", (id6,))
    else:
        conn.execute(
            "DELETE FROM reviews WHERE subject_id6 = ? AND source_path = ''",
            (id6,),
        )
    conn.execute(
        "DELETE FROM open_questions WHERE artifact_id = ? AND format = 'v2'",
        (id6,),
    )


def _project_artifact_body(
    conn: sqlite3.Connection,
    path_str: str,
    file_id6: Optional[str],
    st: os.stat_result,
    text_s: str,
    *,
    oq_source_path: Optional[str] = None,
) -> None:
    """Project Markdown body metrics, legacy open questions, and outgoing research citations.

    Runs inside ``_load_sources`` on already-decoded text whenever a tracked artifact or
    walkthrough Markdown file is added or modified, inheriting ``files`` table
    ``(size, mtime_ns)`` invalidation with zero extra file opens.
    """
    p_norm = path_str.replace("\\", "/")
    is_research = p_norm.startswith("research/") or "/research/" in p_norm
    is_plan = not is_research and (p_norm.startswith("plans/") or "/plans/" in p_norm)
    is_spec = not is_research and (p_norm.startswith("specs/") or "/specs/" in p_norm)
    is_backlog = not is_research and (
        p_norm.startswith("backlog/") or "/backlog/" in p_norm
    )

    legacy_oqs: List[Dict[str, Any]] = []
    if is_plan or is_spec or is_backlog:
        legacy_oqs = _open_questions.parse_legacy_open_questions(text_s)
        oqs = sum(1 for r in legacy_oqs if r["status"] in ("open", "deferred"))
        rqs = sum(1 for r in legacy_oqs if r["status"] == "resolved")
    else:
        oqs, rqs = _attention_mod.count_question_stats(text_s)

    if is_plan:
        exec_prog, valid_prog = _attention_mod._extract_checklist_progress(text_s)
    else:
        exec_prog, valid_prog = None, None
    exec_checked, exec_total = exec_prog if exec_prog is not None else (None, None)
    valid_checked, valid_total = valid_prog if valid_prog is not None else (None, None)
    has_rb = 1 if (is_research and _res_index.has_research_body(text_s)) else 0
    detail_kind, detail_text = _attention_mod._extract_detail(text_s)

    conn.execute(
        """INSERT OR REPLACE INTO body_metrics (
            path, id6, mtime_ns, size, oqs, rqs,
            exec_checked, exec_total, valid_checked, valid_total,
            has_research_body, detail_kind, detail_text
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            path_str,
            file_id6,
            st.st_mtime_ns,
            st.st_size,
            int(oqs),
            int(rqs),
            exec_checked,
            exec_total,
            valid_checked,
            valid_total,
            has_rb,
            detail_kind,
            detail_text,
        ),
    )

    if is_plan or is_spec or is_backlog:
        eff_oq_src = oq_source_path if oq_source_path is not None else p_norm
        if file_id6:
            conn.execute(
                "DELETE FROM open_questions WHERE (artifact_id = ? OR source_path = ?) AND format = 'legacy'",
                (file_id6, eff_oq_src),
            )
            v2_qids = {
                r[0]
                for r in conn.execute(
                    "SELECT qid FROM open_questions WHERE artifact_id = ? AND format = 'v2'",
                    (file_id6,),
                ).fetchall()
            }
            if legacy_oqs:
                art_row = conn.execute(
                    "SELECT type, status, set_id FROM artifacts WHERE id6 = ?",
                    (file_id6,),
                ).fetchone()
                default_art_type = (
                    "ipd" if is_plan else ("spec" if is_spec else "backlog")
                )
                art_type = art_row[0] if art_row and art_row[0] else default_art_type
                art_status = (art_row[1] if art_row and art_row[1] else "") or ""
                art_set_id = (art_row[2] if art_row and art_row[2] else "") or ""
                to_insert = [
                    (
                        file_id6,
                        rec["qid"],
                        art_set_id,
                        art_type,
                        art_status,
                        "legacy",
                        rec["status"],
                        1 if rec["blocking"] else 0,
                        "none",
                        None,
                        None,
                        None,
                        rec["summary"],
                        eff_oq_src,
                        None,
                    )
                    for rec in legacy_oqs
                    if rec["qid"] not in v2_qids
                ]
                if to_insert:
                    conn.executemany(
                        """INSERT OR REPLACE INTO open_questions (
                            artifact_id, qid, set_id, artifact_type, artifact_status,
                            format, status, blocking, recommendation_strength,
                            created_at, resolved_at, resolved_by,
                            summary, source_path, source_seq
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        to_insert,
                    )
            _sync_body_metrics_oq_counts(conn, file_id6)
        else:
            conn.execute(
                "DELETE FROM open_questions WHERE source_path = ? AND format = 'legacy'",
                (eff_oq_src,),
            )
    elif is_research and file_id6:
        _sync_body_metrics_oq_counts(conn, file_id6, only_if_present=True)

    conn.execute("DELETE FROM research_citations WHERE citer_path = ?", (path_str,))
    if is_plan or is_spec or is_backlog:
        targets = set(_res_contract.iter_id6_citations(text_s))
        if targets:
            conn.executemany(
                """INSERT OR REPLACE INTO research_citations (
                    citer_path, citer_id6, target_id6
                ) VALUES (?, ?, ?)""",
                [(path_str, file_id6, tid) for tid in sorted(targets)],
            )

    if is_plan and file_id6:
        has_finalize_items = (
            conn.execute(
                "SELECT 1 FROM plan_items WHERE id6 = ? AND source = 'finalize' LIMIT 1",
                (file_id6,),
            ).fetchone()
            is not None
        )
        if not has_finalize_items:
            conn.execute(
                "DELETE FROM plan_items WHERE id6 = ? AND source = 'body'",
                (file_id6,),
            )
            body_items = extract_plan_items_from_text(text_s)
            if body_items:
                seen_item_ids: Set[str] = set()
                pi_rows: List[Tuple[Any, ...]] = []
                for it in body_items:
                    iid = it["item_id"]
                    if iid in seen_item_ids:
                        continue
                    seen_item_ids.add(iid)
                    is_val = it["item_kind"] == "validation"
                    validates_json = (
                        json.dumps(it["validates"])
                        if is_val and it["validates"] is not None
                        else None
                    )
                    ev_pres = (
                        (1 if it["evidence_present"] else 0)
                        if is_val and it["evidence_present"] is not None
                        else None
                    )
                    pi_rows.append(
                        (
                            file_id6,
                            iid,
                            it["item_kind"],
                            it["ordinal"],
                            validates_json,
                            it["execution_state"],
                            it["result"],
                            ev_pres,
                            it["evidence_digest"],
                            None,
                            None,
                            None,
                            "body",
                            None,
                        )
                    )
                if pi_rows:
                    conn.executemany(
                        """INSERT OR REPLACE INTO plan_items (
                            id6, item_id, item_kind, ordinal, validates,
                            execution_state, result, evidence_present, evidence_digest,
                            verifier_verdict, decided_by, decision, source, finalize_seq
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        pi_rows,
                    )


def _recompute_release_gate_targets(conn: sqlite3.Connection) -> None:
    """Resolve every distinct release_gates.release_raw against valid release rows in conn."""
    raw_rows = conn.execute("SELECT DISTINCT release_raw FROM release_gates").fetchall()
    if not raw_rows:
        return

    rel_rows: List[Tuple[str, Optional[str], Optional[str]]] = conn.execute(
        """SELECT a.id6, a.status, r.version
           FROM artifacts a
           LEFT JOIN release r ON r.id6 = a.id6
           WHERE a.type = 'release' AND a.valid = 1"""
    ).fetchall()

    planned_ids = [rel_id for rel_id, status, _ver in rel_rows if status == "planned"]
    next_release_id: Optional[str] = planned_ids[0] if len(planned_ids) == 1 else None
    valid_release_ids = {rel_id for rel_id, _status, _ver in rel_rows}

    for (raw_val,) in raw_rows:
        resolved_id: Optional[str]
        if not raw_val:
            resolved_id = None
        elif raw_val == "next":
            resolved_id = next_release_id
        elif _core.is_valid_artifact_id(raw_val) and raw_val in valid_release_ids:
            resolved_id = raw_val
        else:
            val_clean = raw_val.lstrip("v")
            matches = [
                rel_id
                for rel_id, _status, ver in rel_rows
                if ver and (ver == raw_val or ver.lstrip("v") == val_clean)
            ]
            resolved_id = matches[0] if len(matches) == 1 else None

        conn.execute(
            """UPDATE release_gates
               SET release_id6 = ?
               WHERE release_raw = ? AND release_id6 IS NOT ?""",
            (resolved_id, raw_val, resolved_id),
        )


def _load_sources(
    conn: sqlite3.Connection,
    changed_sources: List[Dict[str, Any]],
    records_root: Path,
    *,
    repo_root: Optional[Path] = None,
) -> None:
    """One loader entry point: validate, replay and project changed sources."""
    records_root = Path(records_root)
    scan_repo = (
        Path(repo_root)
        if repo_root is not None
        else _scan_repo_root(None, records_root)
    )
    oq_rel_prefix = _compute_oq_rel_prefix(records_root, scan_repo)
    pre_reads: Dict[str, Tuple[os.stat_result, str, bytes]] = {}
    for item in changed_sources:
        p_s = item["path"]
        if item.get("role") == "removed" or p_s in pre_reads:
            continue
        ap = source_path(p_s, records_root, scan_repo)
        if not ap.exists():
            continue
        st_i = ap.stat()
        raw_b = ap.read_bytes()
        dig_i = hashlib.sha256(raw_b).hexdigest()
        pre_reads[p_s] = (st_i, dig_i, raw_b)

    # Track (id6 <-> path) in memory across this batch so legacy loading does not run an
    # O(N^2) `SELECT id6 FROM artifacts WHERE path != ?` full table scan on every file.
    _art_id_by_path: Dict[str, str] = {}
    _art_path_by_id: Dict[str, str] = {}
    for _r_id, _r_p in conn.execute("SELECT id6, path FROM artifacts").fetchall():
        _art_id_by_path[_r_p] = _r_id
        _art_path_by_id[_r_id] = _r_p

    def _track_del_id(removed_id: str) -> None:
        old_p = _art_path_by_id.pop(removed_id, None)
        if old_p is not None and _art_id_by_path.get(old_p) == removed_id:
            _art_id_by_path.pop(old_p, None)

    def _track_put(put_id: str, put_path: str) -> None:
        _track_del_id(put_id)
        old_id_for_path = _art_id_by_path.get(put_path)
        if old_id_for_path is not None and old_id_for_path != put_id:
            _track_del_id(old_id_for_path)
        _art_id_by_path[put_path] = put_id
        _art_path_by_id[put_id] = put_path

    def _other_ids_for(cur_path: str) -> Iterable[str]:
        cur_id = _art_id_by_path.get(cur_path)
        if cur_id is None:
            return _art_path_by_id.keys()
        return set(_art_path_by_id.keys()) - {cur_id}

    with conn:
        for item in changed_sources:
            path_str = item["path"]
            abs_p = source_path(path_str, records_root, scan_repo)
            role = item["role"]
            id6 = item.get("id6")

            # If id6 was not provided (e.g. for removed file), fetch it from files table
            if not id6:
                row = conn.execute(
                    "SELECT id6 FROM files WHERE path = ?", (path_str,)
                ).fetchone()
                if row and row[0]:
                    id6 = row[0]

            # Remove prior projection of this file/artifact, but ONLY when this source is the one
            # that owns the projection (90pak-fox29, fixing three measured clobbers): a review file is
            # keyed by its SUBJECT's id6 and owns no artifact row; an in-file mirror (`.md`) whose
            # `meta/<id6>.jsonl` log exists is a mirror, and the log is the authority (4.3); and a
            # removed path only owns the row if that row still points at it, since a `git mv`
            # loads the new path first and the old path's removal must not delete it.
            owns_projection = bool(id6)
            if id6 and role == "review":
                owns_projection = False
            elif id6 and role in ("artifact", "walkthrough"):
                if (records_root / "meta" / f"{id6}.jsonl").exists():
                    owns_projection = False
                else:
                    cur = conn.execute(
                        "SELECT path FROM artifacts WHERE id6 = ?", (id6,)
                    ).fetchone()
                    if cur is not None and cur[0] != path_str:
                        owns_projection = False
            elif id6 and role == "removed":
                if path_str.startswith("meta/") and path_str.endswith(".jsonl"):
                    owns_projection = True
                elif (records_root / "meta" / f"{id6}.jsonl").exists():
                    owns_projection = False
                else:
                    prior = conn.execute(
                        "SELECT file_role FROM files WHERE path = ?", (path_str,)
                    ).fetchone()
                    cur = conn.execute(
                        "SELECT path FROM artifacts WHERE id6 = ?", (id6,)
                    ).fetchone()
                    if prior is not None and prior[0] == "review":
                        owns_projection = False
                    elif cur is not None and cur[0] != path_str:
                        owns_projection = False
            if owns_projection:
                _delete_artifact_projection(
                    conn, id6, include_legacy_reviews=(role == "log")
                )
                _track_del_id(id6)

            if role == "removed" or not abs_p.exists():
                # Removed or newly-excluded file (e.g. comms/, runs/, .data/ pruned by
                # check_freshness). A removed source arrives with role "removed", so its former
                # role is read from the files table (90pak-fox29: a deleted review file kept its row).
                # Checking `role == "removed"` BEFORE `abs_p.exists()` is critical: files in
                # excluded directories still exist on disk, and falling through would re-read and
                # SHA-256 hash them on every query without ever deleting their zombie rows.
                prior_role = role
                if role == "removed":
                    pr = conn.execute(
                        "SELECT file_role FROM files WHERE path = ?", (path_str,)
                    ).fetchone()
                    prior_role = pr[0] if pr else role
                conn.execute("DELETE FROM files WHERE path = ?", (path_str,))
                conn.execute("DELETE FROM body_metrics WHERE path = ?", (path_str,))
                conn.execute(
                    "DELETE FROM research_citations WHERE citer_path = ?", (path_str,)
                )
                oq_src = _oq_source_path(path_str, oq_rel_prefix)
                if prior_role == "log" or (
                    path_str.startswith("meta/") and path_str.endswith(".jsonl")
                ):
                    if id6:
                        conn.execute(
                            "DELETE FROM changed_paths WHERE id6 = ?",
                            (id6,),
                        )
                        conn.execute(
                            "DELETE FROM plan_items WHERE id6 = ? AND source = 'finalize'",
                            (id6,),
                        )
                        conn.execute(
                            "DELETE FROM turns WHERE id6 = ?",
                            (id6,),
                        )
                        conn.execute(
                            "DELETE FROM turn_items WHERE id6 = ?",
                            (id6,),
                        )
                        conn.execute(
                            "DELETE FROM open_questions WHERE artifact_id = ? AND format = 'v2'",
                            (id6,),
                        )
                        has_md = conn.execute(
                            "SELECT 1 FROM files WHERE id6 = ? AND file_role IN ('artifact', 'walkthrough') LIMIT 1",
                            (id6,),
                        ).fetchone()
                        if not has_md:
                            conn.execute(
                                "DELETE FROM open_questions WHERE artifact_id = ?",
                                (id6,),
                            )
                            conn.execute(
                                "DELETE FROM plan_items WHERE id6 = ?",
                                (id6,),
                            )
                        else:
                            _sync_body_metrics_oq_counts(conn, id6)
                elif prior_role in ("artifact", "walkthrough"):
                    conn.execute(
                        "DELETE FROM open_questions WHERE source_path = ? AND format = 'legacy'",
                        (oq_src,),
                    )
                    if id6:
                        has_other_artifact = conn.execute(
                            "SELECT 1 FROM files WHERE id6 = ? AND file_role = 'artifact' LIMIT 1",
                            (id6,),
                        ).fetchone()
                        if not has_other_artifact:
                            conn.execute(
                                "DELETE FROM plan_items WHERE id6 = ? AND source = 'body'",
                                (id6,),
                            )
                        _sync_body_metrics_oq_counts(conn, id6)
                if prior_role == "review":
                    if path_str:
                        conn.execute(
                            "DELETE FROM reviews WHERE source_path = ?",
                            (path_str,),
                        )
                    conn.execute("DELETE FROM review_files WHERE path = ?", (path_str,))
                continue

            # Update files table
            if path_str in pre_reads:
                st, digest, pre_bytes = pre_reads[path_str]
            else:
                st = abs_p.stat()
                pre_bytes = abs_p.read_bytes()
                digest = hashlib.sha256(pre_bytes).hexdigest()
            now_str = datetime.datetime.now(timezone.utc).isoformat()

            if role == "log":
                # Load jsonl log (normalize CRLF -> LF like read_text() in append/repair so
                # Windows checkouts with core.autocrlf=true do not trip decode_line).
                sp_active = False
                try:
                    lines = _split_lf_lines_keepends(
                        pre_bytes.decode("utf-8").replace("\r\n", "\n")
                    )
                    art_type = item.get("type")
                    if not art_type and lines:
                        ev0 = decode_line(lines[0])
                        art_type = ev0.get("fields", {}).get("type", "ipd")
                    if not art_type:
                        art_type = "ipd"
                    state, f_changes, a_paths, proj = replay(
                        id6, art_type, lines, records_root=records_root
                    )

                    conn.execute("SAVEPOINT load_log_proj")
                    sp_active = True

                    # Insert artifacts row
                    conn.execute(
                        """INSERT OR REPLACE INTO artifacts (
                            id6, type, path, disposition, status, title, short_description,
                            set_id, order_nn, filename_date, created_day, created_at, updated_at,
                            last_history_day, last_seq, valid, defect, id_derived,
                            legacy_raw_status, legacy_raw_set
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            state.id6,
                            state.type,
                            state.path,
                            state.disposition,
                            state.status,
                            state.title,
                            state.short_description,
                            state.set_id,
                            state.order_nn,
                            state.filename_date,
                            state.created_day,
                            state.created_at,
                            state.updated_at,
                            state.last_history_day,
                            state.last_seq,
                            1,
                            None,
                            0,
                            state.status,
                            state.set_id,
                        ),
                    )

                    # Insert per-type table row
                    reg_fields = registry_fields(art_type)
                    col_names = ["id6"] + [f'"{f}"' for f in reg_fields]
                    placeholders = ["?"] * len(col_names)
                    col_values = [state.id6] + [
                        json.dumps(state.fields[f])
                        if isinstance(state.fields.get(f), (list, dict))
                        else state.fields.get(f)
                        for f in reg_fields
                    ]
                    conn.execute(
                        f"""INSERT OR REPLACE INTO "{art_type}" ({", ".join(col_names)}) VALUES ({", ".join(placeholders)})""",
                        col_values,
                    )

                    # Insert projection data
                    for sp in proj["scope_paths"]:
                        conn.execute(
                            "INSERT OR REPLACE INTO scope_paths VALUES (?, ?, ?)",
                            (sp["id6"], sp["ordinal"], sp["path"]),
                        )
                    for ap in a_paths:
                        conn.execute(
                            "INSERT OR REPLACE INTO artifact_paths VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (
                                ap["id6"],
                                ap["seq"],
                                ap["path"],
                                ap["at"],
                                ap["actor_id"],
                                ap["by_human"],
                                ap["op"],
                                ap["verb"],
                            ),
                        )
                    for se in proj["scope_exceptions"]:
                        conn.execute(
                            "INSERT OR REPLACE INTO scope_exceptions VALUES (?, ?, ?, ?, ?, ?)",
                            (
                                se["id6"],
                                se["ordinal"],
                                se["path"],
                                se["reason"],
                                se["exception_kind"],
                                se["source"],
                            ),
                        )
                    cp_rows = proj.get("changed_paths") or []
                    if cp_rows:
                        conn.executemany(
                            """INSERT OR REPLACE INTO changed_paths (
                                id6, finalize_seq, path, change, from_path, in_scope, scope_reason
                            ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                            [
                                (
                                    cp["id6"],
                                    cp["finalize_seq"],
                                    cp["path"],
                                    cp["change"],
                                    cp["from_path"],
                                    cp["in_scope"],
                                    cp["scope_reason"],
                                )
                                for cp in cp_rows
                            ],
                        )
                    pi_rows = proj.get("plan_items") or []
                    if pi_rows:
                        conn.execute("DELETE FROM plan_items WHERE id6 = ?", (id6,))
                        conn.executemany(
                            """INSERT OR REPLACE INTO plan_items (
                                id6, item_id, item_kind, ordinal, validates,
                                execution_state, result, evidence_present, evidence_digest,
                                verifier_verdict, decided_by, decision, source, finalize_seq
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            [
                                (
                                    pi["id6"],
                                    pi["item_id"],
                                    pi["item_kind"],
                                    pi["ordinal"],
                                    pi["validates"],
                                    pi["execution_state"],
                                    pi["result"],
                                    pi["evidence_present"],
                                    pi["evidence_digest"],
                                    pi["verifier_verdict"],
                                    pi["decided_by"],
                                    pi["decision"],
                                    pi["source"],
                                    pi["finalize_seq"],
                                )
                                for pi in pi_rows
                            ],
                        )
                    turns_rows = proj.get("turns") or []
                    if turns_rows:
                        for tr in turns_rows:
                            try:
                                conn.execute(
                                    """INSERT INTO turns (
                                        id6, seq, run_id, item_position, attempt, turn_role,
                                        turn_index, host, model, requested_model, variant,
                                        started_at, ended_at, wall_seconds, step_count,
                                        tokens_input, tokens_output, tokens_cache_read,
                                        tokens_cache_write, tokens_reasoning, tokens_total,
                                        cost_amount, cost_currency, cost_source, price_rate_set,
                                        outcome, attribution_errors
                                    ) VALUES (
                                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                                    )""",
                                    (
                                        tr["id6"],
                                        tr["seq"],
                                        tr["run_id"],
                                        tr["item_position"],
                                        tr["attempt"],
                                        tr["turn_role"],
                                        tr["turn_index"],
                                        tr["host"],
                                        tr["model"],
                                        tr["requested_model"],
                                        tr["variant"],
                                        tr["started_at"],
                                        tr["ended_at"],
                                        tr["wall_seconds"],
                                        tr["step_count"],
                                        tr["tokens_input"],
                                        tr["tokens_output"],
                                        tr["tokens_cache_read"],
                                        tr["tokens_cache_write"],
                                        tr["tokens_reasoning"],
                                        tr["tokens_total"],
                                        tr["cost_amount"],
                                        tr["cost_currency"],
                                        tr["cost_source"],
                                        tr["price_rate_set"],
                                        tr["outcome"],
                                        tr["attribution_errors"],
                                    ),
                                )
                            except sqlite3.IntegrityError as ie:
                                existing = conn.execute(
                                    """SELECT id6, seq FROM turns
                                       WHERE run_id = ? AND item_position = ? AND attempt = ?
                                         AND turn_role = ? AND turn_index = ?""",
                                    (
                                        tr["run_id"],
                                        tr["item_position"],
                                        tr["attempt"],
                                        tr["turn_role"],
                                        tr["turn_index"],
                                    ),
                                ).fetchone()
                                if existing is not None:
                                    other_id6, other_seq = existing[0], existing[1]
                                    raise ValueError(
                                        f"turn-identity-collision: turn "
                                        f"(run_id={tr['run_id']!r}, item_position={tr['item_position']}, "
                                        f"attempt={tr['attempt']}, turn_role={tr['turn_role']!r}, "
                                        f"turn_index={tr['turn_index']}) in artifact {id6!r} "
                                        f"(seq {tr['seq']}) conflicts with existing artifact "
                                        f"{other_id6!r} (seq {other_seq})"
                                    ) from ie
                                raise
                    ti_rows = proj.get("turn_items") or []
                    if ti_rows:
                        conn.executemany(
                            """INSERT INTO turn_items (
                                id6, turn_seq, item_id, step_count,
                                tokens_input, tokens_output, tokens_cache_read,
                                tokens_cache_write, tokens_reasoning, tokens_total,
                                cost_amount, cost_currency, wall_seconds
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            [
                                (
                                    ti["id6"],
                                    ti["turn_seq"],
                                    ti["item_id"],
                                    ti["step_count"],
                                    ti["tokens_input"],
                                    ti["tokens_output"],
                                    ti["tokens_cache_read"],
                                    ti["tokens_cache_write"],
                                    ti["tokens_reasoning"],
                                    ti["tokens_total"],
                                    ti["cost_amount"],
                                    ti["cost_currency"],
                                    ti["wall_seconds"],
                                )
                                for ti in ti_rows
                            ],
                        )
                    for dep in proj["dependencies"]:
                        conn.execute(
                            "INSERT OR REPLACE INTO dependencies VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (
                                dep["dependent_id6"],
                                dep["ordinal"],
                                dep["condition"],
                                dep["target_type"],
                                dep["required_status"],
                                dep["target_raw"],
                                dep["target_id6"],
                            ),
                        )
                    for lin in proj["lineage"]:
                        conn.execute(
                            "INSERT OR REPLACE INTO lineage VALUES (?, ?, ?, ?)",
                            (
                                lin["child_id6"],
                                lin["relation"],
                                lin["parent_raw"],
                                lin["parent_id6"],
                            ),
                        )
                    for gt in proj["graduation_targets"]:
                        conn.execute(
                            "INSERT OR REPLACE INTO graduation_targets VALUES (?, ?, ?, ?)",
                            (
                                gt["source_id6"],
                                gt["ordinal"],
                                gt["target_raw"],
                                gt["target_set_id"],
                            ),
                        )
                    for rg in proj["release_gates"]:
                        conn.execute(
                            "INSERT OR REPLACE INTO release_gates VALUES (?, ?, ?)",
                            (rg["id6"], rg["release_raw"], rg["release_id6"]),
                        )
                    for g in proj["gates"]:
                        conn.execute(
                            "INSERT OR REPLACE INTO gates VALUES (?, ?, ?, ?)",
                            (
                                g["id6"],
                                g["gate_kind"],
                                g["gate_ref"],
                                g["gate_summary"],
                            ),
                        )
                    for act in proj["actors"]:
                        conn.execute(
                            "INSERT OR REPLACE INTO actors VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (
                                act["actor_id"],
                                act["tool"],
                                act["ace"],
                                act["host"],
                                act["model"],
                                act["variant"],
                                act["run_id"],
                                act["attempt"],
                            ),
                        )
                    for ev in proj["events"]:
                        conn.execute(
                            "INSERT OR REPLACE INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (
                                ev["id6"],
                                ev["seq"],
                                ev["append"],
                                ev["op"],
                                ev["at"],
                                ev["actor_id"],
                                ev["by_human"],
                                ev["from_status"],
                                ev["to_status"],
                                ev["path"],
                                ev["message"],
                                ev["raw"],
                            ),
                        )
                    for fc in f_changes:
                        conn.execute(
                            "INSERT OR REPLACE INTO field_changes VALUES (?, ?, ?, ?, ?, ?)",
                            (
                                fc["id6"],
                                fc["seq"],
                                fc["field"],
                                fc["old_value"],
                                fc["new_value"],
                                fc["unset"],
                            ),
                        )
                    for rrow in proj["reviews"]:
                        conn.execute(
                            """INSERT OR REPLACE INTO reviews (
                                subject_id6, source_path, seq, review_ref, round, review_kind, verdict,
                                legacy_verdict, observed_day, readiness, review_depth,
                                findings_summary, reviewer
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            (
                                rrow["subject_id6"],
                                rrow.get("source_path", ""),
                                rrow["seq"],
                                rrow["review_ref"],
                                rrow["round"],
                                rrow["review_kind"],
                                rrow["verdict"],
                                rrow["legacy_verdict"],
                                rrow["observed_day"],
                                rrow["readiness"],
                                rrow["review_depth"],
                                rrow["findings_summary"],
                                rrow["reviewer"],
                            ),
                        )

                    oq_log_src = _oq_source_path(path_str, oq_rel_prefix)
                    conn.execute(
                        "DELETE FROM open_questions WHERE artifact_id = ? AND format = 'v2'",
                        (id6,),
                    )
                    oq_rows = proj.get("open_questions") or []
                    if oq_rows:
                        conn.executemany(
                            """INSERT OR REPLACE INTO open_questions (
                                artifact_id, qid, set_id, artifact_type, artifact_status,
                                format, status, blocking, recommendation_strength,
                                created_at, resolved_at, resolved_by,
                                summary, source_path, source_seq
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            [
                                (
                                    oq_r["artifact_id"],
                                    oq_r["qid"],
                                    oq_r["set_id"],
                                    oq_r["artifact_type"],
                                    oq_r["artifact_status"],
                                    oq_r["format"],
                                    oq_r["status"],
                                    oq_r["blocking"],
                                    oq_r["recommendation_strength"],
                                    oq_r["created_at"],
                                    oq_r["resolved_at"],
                                    oq_r["resolved_by"],
                                    oq_r["summary"],
                                    oq_log_src,
                                    oq_r["source_seq"],
                                )
                                for oq_r in oq_rows
                            ],
                        )
                        v2_qids = [oq_r["qid"] for oq_r in oq_rows]
                        placeholders = ", ".join("?" for _ in v2_qids)
                        conn.execute(
                            f"DELETE FROM open_questions WHERE artifact_id = ? AND format = 'legacy' AND qid IN ({placeholders})",
                            (id6, *v2_qids),
                        )
                    conn.execute(
                        "UPDATE open_questions SET artifact_status = ?, set_id = ?, artifact_type = ? WHERE artifact_id = ?",
                        (state.status or "", state.set_id or "", state.type, id6),
                    )
                    _sync_body_metrics_oq_counts(
                        conn,
                        id6,
                        only_if_present=(state.type not in _LEGACY_OQ_INDEXED_TYPES),
                    )

                    conn.execute(
                        """INSERT OR REPLACE INTO files (
                            path, file_role, id6, size, mtime_ns, content_digest, loaded_at, load_error
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            path_str,
                            role,
                            id6,
                            st.st_size,
                            st.st_mtime_ns,
                            digest,
                            now_str,
                            None,
                        ),
                    )
                    conn.execute("RELEASE SAVEPOINT load_log_proj")
                    sp_active = False

                except Exception as exc:
                    if sp_active:
                        conn.execute("ROLLBACK TO SAVEPOINT load_log_proj")
                        conn.execute("RELEASE SAVEPOINT load_log_proj")
                        sp_active = False
                    err_msg = str(exc)
                    if id6:
                        _sync_body_metrics_oq_counts(conn, id6, only_if_present=True)
                    conn.execute(
                        """INSERT OR REPLACE INTO files (
                            path, file_role, id6, size, mtime_ns, content_digest, loaded_at, load_error
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            path_str,
                            role,
                            id6,
                            st.st_size,
                            st.st_mtime_ns,
                            digest,
                            now_str,
                            err_msg,
                        ),
                    )
                    conn.execute(
                        """INSERT OR REPLACE INTO artifacts (
                            id6, type, path, valid, defect, id_derived
                        ) VALUES (?, ?, ?, ?, ?, 0)""",
                        (id6, item.get("type", "unknown"), path_str, 0, err_msg),
                    )

            elif role == "review":
                try:
                    review_text = pre_bytes.decode("utf-8")
                    rf_row, rev_rows = load_legacy_review(
                        abs_p,
                        records_root,
                        text=review_text,
                        repo_root=scan_repo,
                    )
                    subj_id = rf_row["subject_id6"]
                    is_mirror_review = False
                    try:
                        parse_review_mirror(review_text)
                        is_mirror_review = True
                    except ValueError:
                        pass
                    has_subject_log = bool(
                        conn.execute(
                            "SELECT 1 FROM files WHERE file_role = 'log' AND id6 = ? LIMIT 1",
                            (subj_id,),
                        ).fetchone()
                        or (records_root / "meta" / f"{subj_id}.jsonl").exists()
                    )
                    # Clear prior legacy rows owned by this review file (never matching log-sourced
                    # rows where source_path == '') before inserting any replacement rows, so reducing
                    # rounds, changing Subject-Id, or converting a legacy file in place to a YAML mirror
                    # removes stale rows without affecting sibling files.
                    if path_str:
                        conn.execute(
                            "DELETE FROM reviews WHERE source_path = ?",
                            (path_str,),
                        )
                    rf_path = rf_row["path"]
                    if rf_path and rf_path != path_str:
                        conn.execute(
                            "DELETE FROM reviews WHERE source_path = ?",
                            (rf_path,),
                        )
                    conn.execute(
                        """INSERT OR REPLACE INTO review_files (
                            path, subject_id6, review_ref, round_count, parse_ok
                        ) VALUES (?, ?, ?, ?, ?)""",
                        (
                            rf_row["path"],
                            subj_id,
                            rf_row["review_ref"],
                            rf_row["round_count"],
                            rf_row["parse_ok"],
                        ),
                    )
                    if not is_mirror_review and not has_subject_log:
                        for rrow in rev_rows:
                            conn.execute(
                                """INSERT OR REPLACE INTO reviews (
                                    subject_id6, source_path, seq, review_ref, round, review_kind, verdict,
                                    legacy_verdict, observed_day, readiness, review_depth, findings_summary, reviewer
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                                (
                                    rrow["subject_id6"],
                                    rrow["source_path"],
                                    rrow["seq"],
                                    rrow["review_ref"],
                                    rrow["round"],
                                    rrow["review_kind"],
                                    rrow["verdict"],
                                    rrow["legacy_verdict"],
                                    rrow["observed_day"],
                                    rrow["readiness"],
                                    rrow["review_depth"],
                                    rrow["findings_summary"],
                                    rrow["reviewer"],
                                ),
                            )
                    conn.execute(
                        """INSERT OR REPLACE INTO files (
                            path, file_role, id6, size, mtime_ns, content_digest, loaded_at, load_error
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            path_str,
                            role,
                            rf_row["subject_id6"],
                            st.st_size,
                            st.st_mtime_ns,
                            digest,
                            now_str,
                            None,
                        ),
                    )
                except Exception as exc:
                    conn.execute(
                        """INSERT OR REPLACE INTO files (
                            path, file_role, id6, size, mtime_ns, content_digest, loaded_at, load_error
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            path_str,
                            role,
                            id6,
                            st.st_size,
                            st.st_mtime_ns,
                            digest,
                            now_str,
                            str(exc),
                        ),
                    )

            elif role in ("artifact", "walkthrough"):
                # Post-cutover (spec 4.3, 4.6): the `.md` file carries only the in-file mirror; its
                # `meta/<id6>.jsonl` log owns the projection. A file without a log is an orphan
                # error, recorded as an invalid row so `aw check meta` reports it.
                text_s = pre_bytes.decode("utf-8", errors="replace")
                file_id6 = read_mirror_id6(text_s) or id6
                declared_id6 = read_declared_id6(text_s)
                load_error: Optional[str] = None
                if not file_id6:
                    load_error = "orphan: no in-file id mirror and no metadata log"
                elif not (records_root / "meta" / f"{file_id6}.jsonl").exists():
                    load_error = f"orphan: no metadata log meta/{file_id6}.jsonl"
                conn.execute(
                    """INSERT OR REPLACE INTO files (
                        path, file_role, id6, declared_id6, size, mtime_ns, content_digest, loaded_at, load_error
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        path_str,
                        role,
                        file_id6,
                        declared_id6,
                        st.st_size,
                        st.st_mtime_ns,
                        digest,
                        now_str,
                        load_error,
                    ),
                )
                _project_artifact_body(
                    conn,
                    path_str,
                    file_id6,
                    st,
                    text_s,
                    oq_source_path=_oq_source_path(path_str, oq_rel_prefix),
                )
                if load_error is not None and file_id6:
                    conn.execute(
                        """INSERT OR IGNORE INTO artifacts (
                            id6, type, path, valid, defect, id_derived
                        ) VALUES (?, ?, ?, ?, ?, 0)""",
                        (
                            file_id6,
                            item.get("type") or "unknown",
                            path_str,
                            0,
                            load_error,
                        ),
                    )
                    _track_put(file_id6, path_str)

        _recompute_release_gate_targets(conn)


def _require_schema(project_context: Any, records_root: Path) -> None:
    """Enforce the repository metadata_schema gate before reading metadata."""
    from agent_workflows.migrations import chain as _chain

    records_path = Path(records_root)
    repo: Any = getattr(project_context, "target_repo", None) or getattr(
        project_context, "repo_root", None
    )
    if not repo:
        owner = _proj_ctx.record_owner_root(records_path)
        if owner is not None:
            repo = owner
        elif records_path.name == "records" and records_path.parent.name in (
            ".aw",
            ".agents",
        ):
            repo = records_path.parent.parent
        else:
            repo = records_path
    physical = getattr(project_context, "physical_classes", None) or {}
    config_project = (
        physical.get("config_project") if isinstance(physical, dict) else None
    )
    if config_project is not None and not Path(config_project).exists():
        config_project = None
    _chain.require_current_schema(
        repo,
        config_project=config_project,
        records_root=records_path,
    )


def _detect_file_role(
    fname: str, *, is_meta: bool = False
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    if is_meta:
        if fname.endswith(".jsonl"):
            return "log", fname[:-6], None
        return None, None, None
    from agent_workflows import selectors as _sel

    if fname in _sel._SKIP_NAMES or _att.is_nonartifact_name(fname):
        return None, None, None
    if fname.endswith(".review.md"):
        return "review", None, None
    if fname.endswith(".walkthrough.md"):
        return "walkthrough", None, None
    if fname.endswith(".md"):
        if not _naming._LEGACY_TIMESTAMP_RE.match(fname):
            m_attr = _naming.parse_attributed(fname)
            if m_attr:
                return "artifact", m_attr.id6, m_attr.type
            m_clust = _naming.parse_clustered(fname)
            if m_clust:
                return "artifact", m_clust.group("id6"), m_clust.group("type")
        return "artifact", None, None
    return None, None, None


_FRESHNESS_EXCLUDED_DIRS: FrozenSet[str] = frozenset(
    _layout.TRAVERSAL_EXCLUSIONS
) | frozenset({"comms", "prompt-library", "untracked"})


_RACY_MTIME_WINDOW_NS = 2_000_000_000


def _is_source_stale(
    fpath: Path,
    prev_info: Optional[Union[Tuple[int, int], Tuple[int, int, str]]],
    force: bool,
    *,
    now_ns: Optional[int] = None,
    conn: Optional[sqlite3.Connection] = None,
    stored_rel_path: Optional[str] = None,
) -> bool:
    if force or prev_info is None:
        return True
    st_f = fpath.stat()
    if len(prev_info) == 3:
        prev_size, prev_mtime_f, prev_digest = prev_info
    else:
        prev_size, prev_mtime_f = prev_info
        prev_digest = None
    if prev_size != st_f.st_size or prev_mtime_f != st_f.st_mtime_ns:
        return True
    # Standard racy-git fast path: when size and mtime_ns match and the file has not been
    # modified within the last 2 seconds, skip re-hashing its full contents on every check.
    if now_ns is not None and (now_ns - st_f.st_mtime_ns) > _RACY_MTIME_WINDOW_NS:
        return False
    if prev_digest is None:
        if conn is None or stored_rel_path is None:
            return True
        row = conn.execute(
            "SELECT content_digest FROM files WHERE path = ?", (stored_rel_path,)
        ).fetchone()
        if not row or row[0] is None:
            return True
        prev_digest = row[0]
    return _compute_digest(fpath) != prev_digest


def check_freshness(
    conn: sqlite3.Connection,
    records_root: Path,
    *,
    force: bool = False,
    project_context: Any = None,
    repo_root: Optional[Path] = None,
) -> None:
    """Run directory membership and file content freshness checks before read operations."""
    records_root = Path(records_root)
    _require_schema(project_context, records_root)

    scan_repo = (
        Path(repo_root).resolve()
        if repo_root is not None
        else (
            _scan_repo_root(project_context, records_root)
            if project_context is not None
            else None
        )
    )

    extra_root_dirs: List[Tuple[str, Path]] = []
    if scan_repo is not None:
        from agent_workflows import selectors as _sel

        rec_res_str = os.path.realpath(str(records_root))
        rec_resolved = Path(rec_res_str)
        # Fast path: `_sel.record_dirs(scan_repo, etype)` can only return directories
        # outside `records_root` if the repo's resolved records dir differs from
        # `records_root` or if `scan_repo/.agents/` holds a legacy record dir or `.md`.
        skip_extra_scan = False
        std_rec_str = os.path.realpath(str(scan_repo / ".aw" / "records"))
        if std_rec_str == rec_res_str:
            rec_matches = False
            if project_context is not None:
                l_resolved_rec = getattr(project_context, "_resolved_records_dir", None)
                if l_resolved_rec is not None:
                    lroots = getattr(project_context, "logical_roots", None)
                    if (
                        isinstance(lroots, dict)
                        and os.path.realpath(str(lroots.get("records", "")))
                        == rec_res_str
                        and (
                            l_resolved_rec == rec_res_str
                            or not os.path.isdir(l_resolved_rec)
                        )
                    ):
                        rec_matches = True
                if not rec_matches:
                    phys = getattr(project_context, "physical_classes", None)
                    prov = getattr(project_context, "provenance", None)
                    rb_prov = (
                        prov.get("records_backend") if isinstance(prov, dict) else None
                    )
                    rb_src = (
                        rb_prov.get("source")
                        if isinstance(rb_prov, dict)
                        else getattr(rb_prov, "source", None)
                    )
                    if (
                        isinstance(phys, dict)
                        and getattr(project_context, "records_backend", None)
                        == "repository"
                        and rb_src != "explicit_flags"
                        and os.path.realpath(str(phys.get("records", "")))
                        == rec_res_str
                    ):
                        rec_matches = True
            else:
                rec_dir, _ = _proj_ctx.project_records_dir_and_stored(scan_repo)
                if os.path.realpath(str(rec_dir)) == rec_res_str:
                    rec_matches = True

            if rec_matches:
                agents_dir = scan_repo / ".agents"
                if not agents_dir.is_dir():
                    skip_extra_scan = True
                else:
                    non_record_names = (
                        _sel._LEGACY_AGENTS_NON_RECORD_DIRS | _sel.EXCLUDED_RECORD_DIRS
                    )
                    has_possible_legacy = False
                    try:
                        with os.scandir(agents_dir) as it:
                            for entry in it:
                                if entry.is_dir(follow_symlinks=True):
                                    if entry.name not in non_record_names:
                                        has_possible_legacy = True
                                        break
                                elif (
                                    entry.name.endswith(".md")
                                    and entry.name not in _sel._SKIP_NAMES
                                ):
                                    has_possible_legacy = True
                                    break
                    except OSError:
                        has_possible_legacy = True
                    if not has_possible_legacy:
                        skip_extra_scan = True

        if not skip_extra_scan:
            seen_extra_dirs: Set[Path] = set()
            with _sel.scan_once():
                for etype in (
                    "plans",
                    "specs",
                    "prompts",
                    "backlog",
                    "releases",
                    "research",
                    "walkthroughs",
                    "roadmaps",
                    "other",
                ):
                    for d in _sel.record_dirs(scan_repo, etype):
                        try:
                            d_res = d.resolve()
                        except OSError:
                            continue
                        if d_res == rec_resolved or d_res.is_relative_to(rec_resolved):
                            continue
                        if d_res in seen_extra_dirs or not d.is_dir():
                            continue
                        seen_extra_dirs.add(d_res)
                        extra_root_dirs.append((etype, d))

    if not records_root.exists() and not extra_root_dirs:
        return

    # Check 1: Directory membership
    known_dirs: Dict[str, int] = dict(
        conn.execute("SELECT path, mtime_ns FROM directories").fetchall()
    )
    known_files: Dict[str, Tuple[int, int]] = {
        row[0]: (row[1], row[2])
        for row in conn.execute("SELECT path, size, mtime_ns FROM files").fetchall()
    }

    changed_sources: List[Dict[str, Any]] = []
    current_files_set: Set[str] = set()
    seen_files: Set[str] = set()
    dirty_dirs: List[Tuple[str, int]] = []
    need_seen_files = bool(extra_root_dirs)
    now_ns = time.time_ns()

    # Discover directories and files inside records_root using os.scandir so unchanged
    # files skip Path construction, _detect_file_role/parse_attributed, and redundant stat joins.
    if records_root.exists():
        records_root_str = str(records_root)
        dir_stack: List[Tuple[str, str]] = [(records_root_str, "")]
        while dir_stack:
            cur_dir, rel_dir = dir_stack.pop()
            try:
                st_dir = os.stat(cur_dir)
            except OSError:
                continue
            current_mtime = st_dir.st_mtime_ns
            if known_dirs.get(rel_dir) != current_mtime:
                dirty_dirs.append((rel_dir, current_mtime))

            is_meta_dir = rel_dir == "meta" or rel_dir.startswith("meta/")
            rel_prefix = f"{rel_dir}/" if rel_dir else ""
            try:
                with os.scandir(cur_dir) as it:
                    entries = list(it)
            except OSError:
                continue
            subdirs: List[Tuple[str, str]] = []
            for entry in entries:
                fname = entry.name
                try:
                    is_dir = entry.is_dir(follow_symlinks=False)
                except OSError:
                    continue
                if is_dir:
                    if (
                        not fname.startswith(".")
                        and fname not in _FRESHNESS_EXCLUDED_DIRS
                        and not fname.endswith(".data")
                    ):
                        subdirs.append((entry.path, f"{rel_prefix}{fname}"))
                    continue
                if fname.startswith(".") or fname in _layout.RECORD_SCAN_SKIP_NAMES:
                    continue
                rel_f = f"{rel_prefix}{fname}"
                current_files_set.add(rel_f)
                if need_seen_files:
                    with contextlib.suppress(OSError):
                        seen_files.add(os.path.realpath(entry.path))

                known = known_files.get(rel_f)
                if known is not None and not force:
                    try:
                        st_f = entry.stat(follow_symlinks=True)
                    except OSError:
                        st_f = None
                    if (
                        st_f is not None
                        and st_f.st_size == known[0]
                        and st_f.st_mtime_ns == known[1]
                        and (now_ns - st_f.st_mtime_ns) >= _RACY_MTIME_WINDOW_NS
                    ):
                        continue

                role, f_id6, f_type = _detect_file_role(fname, is_meta=is_meta_dir)
                if not role:
                    continue

                if _is_source_stale(
                    Path(entry.path),
                    known,
                    force,
                    now_ns=now_ns,
                    conn=conn,
                    stored_rel_path=rel_f,
                ):
                    changed_sources.append(
                        {
                            "path": rel_f,
                            "role": role,
                            "id6": f_id6,
                            "type": f_type,
                        }
                    )
            if subdirs:
                dir_stack.extend(reversed(subdirs))

    # Discover directories and files in extra roots (e.g., legacy .agents/ trees)
    if extra_root_dirs:
        from agent_workflows import research_contract as _rc
        from agent_workflows import selectors as _sel

        for extra_type, extra_dir in extra_root_dirs:
            for root, dirs, files in os.walk(extra_dir):
                dirs[:] = [
                    d
                    for d in dirs
                    if not d.startswith(".")
                    and d not in _FRESHNESS_EXCLUDED_DIRS
                    and not d.endswith(".data")
                ]
                root_p = Path(root)
                try:
                    dir_stored = stored_path(root_p, records_root, scan_repo)
                except ValueError:
                    continue
                st_dir = os.stat(root)
                current_mtime = st_dir.st_mtime_ns
                if known_dirs.get(dir_stored) != current_mtime:
                    dirty_dirs.append((dir_stored, current_mtime))

                for fname in files:
                    if fname.startswith(".") or not fname.endswith(".md"):
                        continue
                    fpath = root_p / fname
                    try:
                        resolved_f = os.path.realpath(str(fpath))
                    except OSError:
                        continue
                    if resolved_f in seen_files:
                        continue
                    seen_files.add(resolved_f)

                    if fname in _sel._SKIP_NAMES:
                        continue
                    if (
                        extra_type == "research"
                        and _rc.companion_owner_stem(fpath, extra_dir) is not None
                    ):
                        continue

                    try:
                        rel_f = stored_path(fpath, records_root, scan_repo)
                    except ValueError:
                        continue
                    current_files_set.add(rel_f)

                    role, f_id6, f_type = _detect_file_role(fname, is_meta=False)
                    if not role:
                        continue

                    if _is_source_stale(
                        fpath,
                        known_files.get(rel_f),
                        force,
                        now_ns=now_ns,
                        conn=conn,
                        stored_rel_path=rel_f,
                    ):
                        changed_sources.append(
                            {
                                "path": rel_f,
                                "role": role,
                                "id6": f_id6,
                                "type": f_type,
                            }
                        )

    # Detect deleted files
    for old_path in known_files:
        if old_path not in current_files_set:
            changed_sources.append(
                {
                    "path": old_path,
                    "role": "removed",
                    "id6": None,
                }
            )

    if not dirty_dirs and not changed_sources:
        return

    def _apply_refresh_writes(
        dirs_to_write: List[Tuple[str, int]],
        sources_to_load: List[Dict[str, Any]],
    ) -> None:
        if dirs_to_write:
            with conn:
                conn.executemany(
                    "INSERT OR REPLACE INTO directories (path, mtime_ns) VALUES (?, ?)",
                    dirs_to_write,
                )
        if sources_to_load:
            _load_sources(conn, sources_to_load, records_root, repo_root=scan_repo)

            # Recompute resolved references after target inventory change
            with conn:
                # 1. dependencies.target_id6: resolve if NULL or if target_raw was a path/set
                conn.execute(
                    """UPDATE dependencies
                       SET target_id6 = (
                           SELECT a.id6 FROM artifacts a
                           WHERE a.path = dependencies.target_raw
                              OR EXISTS (SELECT 1 FROM artifact_paths ap WHERE ap.id6 = a.id6 AND ap.path = dependencies.target_raw)
                       )
                       WHERE target_id6 IS NULL"""
                )
                # 2. lineage.parent_id6: resolve if NULL or if parent_raw was a path/citation
                conn.execute(
                    """UPDATE lineage
                       SET parent_id6 = (
                           SELECT a.id6 FROM artifacts a
                           WHERE a.path = lineage.parent_raw
                              OR EXISTS (SELECT 1 FROM artifact_paths ap WHERE ap.id6 = a.id6 AND ap.path = lineage.parent_raw)
                       )
                       WHERE parent_id6 IS NULL"""
                )
                # 3. release_gates.release_id6 is recomputed atomically inside _load_sources
                #    via _recompute_release_gate_targets(conn).

    db_file = _db_file_path(conn)
    if db_file is None:
        _apply_refresh_writes(dirty_dirs, changed_sources)
        return

    with _cache_refresh_lock(db_file):
        # Re-read DB state inside the refresh lock: if a peer worker just completed
        # refreshing index.db while we waited, skip already-applied directories and files.
        fresh_dirs: Dict[str, int] = dict(
            conn.execute("SELECT path, mtime_ns FROM directories").fetchall()
        )
        fresh_files: Dict[str, Tuple[int, int]] = {
            row[0]: (row[1], row[2])
            for row in conn.execute("SELECT path, size, mtime_ns FROM files").fetchall()
        }
        remaining_dirs = [
            (d_path, m_ns)
            for d_path, m_ns in dirty_dirs
            if fresh_dirs.get(d_path) != m_ns
        ]
        remaining_sources: List[Dict[str, Any]] = []
        now_ns_locked = time.time_ns()
        for src in changed_sources:
            p_str = src["path"]
            if src["role"] == "removed":
                if p_str in fresh_files:
                    remaining_sources.append(src)
            else:
                abs_p = source_path(p_str, records_root, scan_repo)
                if not abs_p.exists() or _is_source_stale(
                    abs_p,
                    fresh_files.get(p_str),
                    force,
                    now_ns=now_ns_locked,
                    conn=conn,
                    stored_rel_path=p_str,
                ):
                    remaining_sources.append(src)
        if remaining_dirs or remaining_sources:
            _apply_refresh_writes(remaining_dirs, remaining_sources)


# --------------------------------------------------------------------------------------
# 11. Public Read Interface (E-13, E-14, 4.3, 4.4)
# --------------------------------------------------------------------------------------


_SCAN_ONCE_FRESH: contextvars.ContextVar[Optional[Set[Tuple[str, str]]]] = (
    contextvars.ContextVar("_SCAN_ONCE_FRESH", default=None)
)
_SCAN_ONCE_CONNS: contextvars.ContextVar[
    Optional[Dict[Tuple[str, str], sqlite3.Connection]]
] = contextvars.ContextVar("_SCAN_ONCE_CONNS", default=None)
_SCAN_ONCE_KEYS: contextvars.ContextVar[
    Optional[Dict[Tuple[str, str], Tuple[str, str]]]
] = contextvars.ContextVar("_SCAN_ONCE_KEYS", default=None)
_SCAN_ONCE_RESOLVED: contextvars.ContextVar[Optional[Dict[str, Path]]] = (
    contextvars.ContextVar("_SCAN_ONCE_RESOLVED", default=None)
)
_SCAN_ONCE_TABLE_COLS: contextvars.ContextVar[
    Optional[Dict[Tuple[int, str], Tuple[str, ...]]]
] = contextvars.ContextVar("_SCAN_ONCE_TABLE_COLS", default=None)
_SCAN_ONCE_LEGACY_CTX: contextvars.ContextVar[Optional[Dict[str, Any]]] = (
    contextvars.ContextVar("_SCAN_ONCE_LEGACY_CTX", default=None)
)
_SCAN_ONCE_UNINDEXED: contextvars.ContextVar[
    Optional[Dict[Tuple[str, str], Tuple[str, ...]]]
] = contextvars.ContextVar("_SCAN_ONCE_UNINDEXED", default=None)
_EPHEMERAL_IF_ABSENT: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "_EPHEMERAL_IF_ABSENT", default=False
)
_FORCE_IN_MEMORY: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "_FORCE_IN_MEMORY", default=False
)
_BATCH_WRITES: contextvars.ContextVar[
    Optional[Dict[Tuple[str, str], Dict[str, Any]]]
] = contextvars.ContextVar("_BATCH_WRITES", default=None)

_SQLITE_IN_CHUNK_SIZE = 500


def _resolve_root_path(path: Path) -> Path:
    """Resolve a repository or target root path, caching per raw string inside ``scan_once()``."""
    resolved_map = _SCAN_ONCE_RESOLVED.get()
    if resolved_map is not None:
        key = str(path)
        cached = resolved_map.get(key)
        if cached is not None:
            return cached
        resolved = path.resolve()
        resolved_map[key] = resolved
        return resolved
    return path.resolve()


def _table_columns(
    conn: sqlite3.Connection, table_name: str, cursor: sqlite3.Cursor
) -> Tuple[str, ...]:
    """Return column names for ``table_name`` on ``conn``, cached inside ``scan_once()``."""
    cols_map = _SCAN_ONCE_TABLE_COLS.get()
    if cols_map is not None:
        cache_key = (id(conn), table_name)
        cached = cols_map.get(cache_key)
        if cached is not None:
            return cached
        cols = tuple(d[0] for d in cursor.description)
        cols_map[cache_key] = cols
        return cols
    return tuple(d[0] for d in cursor.description)


def _scan_root_key(records_root: Path, state_root: Path) -> Tuple[str, str]:
    raw_key = (str(records_root), str(state_root))
    keys_map = _SCAN_ONCE_KEYS.get()
    if keys_map is not None:
        cached = keys_map.get(raw_key)
        if cached is not None:
            return cached
        resolved = (os.path.realpath(raw_key[0]), os.path.realpath(raw_key[1]))
        keys_map[raw_key] = resolved
        return resolved
    return (os.path.realpath(raw_key[0]), os.path.realpath(raw_key[1]))


@contextlib.contextmanager
def ephemeral_if_uninitialized() -> Any:
    """Use an in-memory cache during read queries if neither state dir nor meta/ exists."""
    token = _EPHEMERAL_IF_ABSENT.set(True)
    try:
        yield
    finally:
        _EPHEMERAL_IF_ABSENT.reset(token)


@contextlib.contextmanager
def force_in_memory_cache() -> Any:
    """Force an in-memory SQLite cache so strictly read-only callers never touch index.db."""
    token = _FORCE_IN_MEMORY.set(True)
    try:
        yield
    finally:
        _FORCE_IN_MEMORY.reset(token)


@contextlib.contextmanager
def scan_once() -> Any:
    """Coalesce repeated freshness scans across `read`/`query`/`resolve` within a call."""
    existing = _SCAN_ONCE_FRESH.get()
    if existing is not None:
        yield
        return
    token_f = _SCAN_ONCE_FRESH.set(set())
    conns_map: Dict[Tuple[str, str], sqlite3.Connection] = {}
    token_c = _SCAN_ONCE_CONNS.set(conns_map)
    token_k = _SCAN_ONCE_KEYS.set({})
    token_r = _SCAN_ONCE_RESOLVED.set({})
    token_tc = _SCAN_ONCE_TABLE_COLS.set({})
    token_l = _SCAN_ONCE_LEGACY_CTX.set({})
    token_u = _SCAN_ONCE_UNINDEXED.set({})
    try:
        yield
    finally:
        for conn in conns_map.values():
            with contextlib.suppress(Exception):
                conn.close()
        _SCAN_ONCE_UNINDEXED.reset(token_u)
        _SCAN_ONCE_LEGACY_CTX.reset(token_l)
        _SCAN_ONCE_TABLE_COLS.reset(token_tc)
        _SCAN_ONCE_RESOLVED.reset(token_r)
        _SCAN_ONCE_KEYS.reset(token_k)
        _SCAN_ONCE_CONNS.reset(token_c)
        _SCAN_ONCE_FRESH.reset(token_f)


def drop_scan_freshness() -> None:
    """Clear the active `scan_once()` freshness set so the next read re-checks disk."""
    fresh_set = _SCAN_ONCE_FRESH.get()
    if fresh_set is not None:
        fresh_set.clear()
    cols_map = _SCAN_ONCE_TABLE_COLS.get()
    if cols_map is not None:
        cols_map.clear()
    unidx_map = _SCAN_ONCE_UNINDEXED.get()
    if unidx_map is not None:
        unidx_map.clear()
    leg_map = _SCAN_ONCE_LEGACY_CTX.get()
    if leg_map is not None:
        leg_map.clear()


def _open_for_write_cache(
    records_root: Path,
    state_root: Path,
) -> Tuple[sqlite3.Connection, bool]:
    """Reuse an open on-disk ``scan_once()`` connection for cache writes, or open a new one."""
    conns_map = _SCAN_ONCE_CONNS.get()
    if conns_map is not None:
        key = _scan_root_key(records_root, state_root)
        existing = conns_map.get(key)
        if existing is not None:
            if _db_file_path(existing) is not None:
                return existing, False
            return open_cache(records_root, state_root), True
        conn = open_cache(records_root, state_root)
        conns_map[key] = conn
        return conn, False
    return open_cache(records_root, state_root), True


def _flush_batch_writes_map(pending: Dict[Tuple[str, str], Dict[str, Any]]) -> None:
    """Flush queued ``batch_writes()`` source updates in one SQLite transaction per root."""
    if not pending:
        return
    role_rank = {"log": 0, "artifact": 1, "walkthrough": 1, "review": 2, "removed": 3}
    for entry in list(pending.values()):
        sources_by_key: Dict[Tuple[str, str], Dict[str, Any]] = entry["sources"]
        if not sources_by_key:
            continue
        records_root: Path = entry["records_root"]
        state_root: Path = entry["state_root"]
        scan_repo: Optional[Path] = entry["scan_repo"]
        ordered = sorted(
            sources_by_key.values(),
            key=lambda it: role_rank.get(str(it.get("role") or ""), 9),
        )
        conn, should_close = _open_for_write_cache(records_root, state_root)
        try:
            db_file = _db_file_path(conn)
            if db_file is not None:
                with _cache_refresh_lock(db_file):
                    _load_sources(conn, ordered, records_root, repo_root=scan_repo)
            else:
                _load_sources(conn, ordered, records_root, repo_root=scan_repo)
        finally:
            if should_close:
                conn.close()
    pending.clear()


def flush_batch_writes() -> None:
    """Flush any pending ``batch_writes()`` cache updates immediately while keeping the batch open."""
    pending = _BATCH_WRITES.get()
    if pending:
        _flush_batch_writes_map(pending)


@contextlib.contextmanager
def batch_writes() -> Any:
    """Coalesce SQLite index updates and skip per-file ``os.fsync()`` across a multi-record write batch.

    Safe for multi-artifact verbs (e.g. bulk ``aw set``) that write N records before a single git
    commit: each ``append()`` still writes atomically via temp-file + ``os.replace()``, and all
    mutated logs, mirrors, and disposition moves are loaded into ``index.db`` in ONE SQLite
    transaction on exit (even if a later write fails partway through). Re-entrant when nested.
    """
    if _BATCH_WRITES.get() is not None:
        yield
        return
    pending: Dict[Tuple[str, str], Dict[str, Any]] = {}
    with scan_once():
        token = _BATCH_WRITES.set(pending)
        try:
            yield
        finally:
            _BATCH_WRITES.reset(token)
            _flush_batch_writes_map(pending)


def _open_for_read(
    records_root: Path,
    state_root: Path,
    *,
    cache_key: Optional[Tuple[str, str]] = None,
) -> Tuple[sqlite3.Connection, bool]:
    """Open or reuse a cache connection for a read operation; returns (conn, should_close)."""
    key = (
        cache_key if cache_key is not None else _scan_root_key(records_root, state_root)
    )
    conns_map = _SCAN_ONCE_CONNS.get()
    if conns_map is not None and key in conns_map:
        return conns_map[key], False
    use_mem = _FORCE_IN_MEMORY.get() or (
        _EPHEMERAL_IF_ABSENT.get() and not (state_root / "index.db").exists()
    )
    conn = open_cache(records_root, state_root, in_memory=use_mem)
    if conns_map is not None:
        conns_map[key] = conn
        return conn, False
    return conn, True


def _maybe_check_freshness(
    conn: sqlite3.Connection,
    records_root: Path,
    state_root: Path,
    *,
    project_context: Any = None,
    repo_root: Optional[Path] = None,
    cache_key: Optional[Tuple[str, str]] = None,
) -> None:
    fresh_set = _SCAN_ONCE_FRESH.get()
    key = (
        cache_key if cache_key is not None else _scan_root_key(records_root, state_root)
    )
    if fresh_set is not None and key in fresh_set:
        return
    check_freshness(
        conn,
        records_root,
        project_context=project_context,
        repo_root=repo_root,
    )
    if fresh_set is not None:
        fresh_set.add(key)


class QueryResult(list):
    """List of State objects with an incomplete attribute naming invalid/missing records."""

    def __init__(self, items: Iterable[State], incomplete: Optional[List[str]] = None):
        super().__init__(items)
        self.rows: List[State] = list(items)
        self.incomplete: List[str] = list(incomplete or [])


def _normalize_read_text_record_type(record_type: Optional[str]) -> str:
    """Normalize and validate ``record_type`` for ``read_text``.

    Maps ``None`` to ``"ipd"``. Accepts any canonical singular name in
    ``SUPPORTED_TYPES`` or plural tree name in ``_LEGACY_PLURAL_TO_TYPE``
    (case-insensitively after stripping surrounding whitespace) and returns the
    canonical singular name. Raises ``ValueError`` for unrecognized, empty,
    whitespace-only, or non-string values.
    """
    if record_type is None:
        return "ipd"
    if isinstance(record_type, str):
        token = record_type.strip().lower()
        if token in SUPPORTED_TYPES:
            return token
        if token in _LEGACY_PLURAL_TO_TYPE:
            return _LEGACY_PLURAL_TO_TYPE[token]
    accepted_singular = ", ".join(SUPPORTED_TYPES)
    accepted_plural = ", ".join(sorted(_LEGACY_PLURAL_TO_TYPE))
    raise ValueError(
        f"invalid record_type {record_type!r}: expected None, a canonical "
        f"type ({accepted_singular}), or a plural tree name ({accepted_plural})"
    )


def read_text(text: str, *, record_type: Optional[str] = None) -> State:
    """Parse an in-memory record's metadata region using the phase-B two-dialect loader.

    Runs the same front-matter region and two-dialect rules as `read_at`, caches nothing,
    and returns a `State` carrying `legacy_raw_status`, `legacy_raw_set`, separate strict
    vs loose (`loose_id`, `loose_status`, `loose_blocks_release`) bullet fields,
    `history_events` parsed with `_history_block` (`history_records`) in file order
    (newest-first), `lineage` rows projected in canonical `(relation, parent_raw)` order
    (preserving multi-bullet entries and YAML flow lists while keeping `State.fields`
    scalar first-wins), alongside `last_history_day` and `last_seq`. Callers that need
    a general loose bullet-field presence check outside `loose_id`, `loose_status`, and
    `loose_blocks_release` should use `has_loose_field`.

    `record_type` defaults to `"ipd"` when `None`. It accepts canonical singular
    `SUPPORTED_TYPES` names and plural `_LEGACY_PLURAL_TO_TYPE` tree names
    (case-insensitively after stripping surrounding whitespace) and normalizes
    `State.type` to the canonical singular name. Any unrecognized, empty,
    whitespace-only, or non-string `record_type` raises `ValueError`.
    """
    art_type = _normalize_read_text_record_type(record_type)
    if not text:
        return State(id6="", type=art_type)

    text = text.lstrip("\ufeff")
    first_line = _first_lf_line(text)
    _yaml_probe: Dict[str, str] = {}
    yaml_title: Optional[str] = None
    if first_line.strip(" \t") == "---":
        _yaml_probe, yaml_title = _parse_yaml_front_matter(text)
    _after_fence = text.split("\n", 1)[1][:200] if "\n" in text else ""
    is_yaml_record = bool(_yaml_probe and not _BULLET_RE.search(_after_fence))

    if is_yaml_record:
        raw_y_id = _yaml_probe.get("id")
        y_id = _first_token(_normalize_yaml_scalar(raw_y_id)) if raw_y_id else None
        raw_y_status = _yaml_probe.get("status")
        y_status = (
            _normalize_yaml_scalar(raw_y_status) or None if raw_y_status else None
        )
        clean_status: Optional[str] = None
        if y_status and len(y_status.split()) == 1:
            clean_status = y_status.split()[0].lower()
        raw_y_set = _yaml_probe.get("set")
        tok_y_set = (
            _first_set_token(_normalize_yaml_scalar(raw_y_set)) if raw_y_set else None
        )
        legacy_raw_set = (
            _normalize_yaml_scalar(tok_y_set) or None if tok_y_set else None
        )
        order_nn: Optional[int] = None
        if "order" in _yaml_probe:
            with contextlib.suppress(Exception):
                order_nn = int(_normalize_yaml_scalar(_yaml_probe["order"]))
        fields = {
            k.lower().replace("-", "_"): _normalize_yaml_scalar(v)
            for k, v in _yaml_probe.items()
        }
        if "kind" in _yaml_probe:
            fields["research_kind"] = _normalize_yaml_scalar(_yaml_probe["kind"])
        yaml_lineage: Dict[str, Any] = {}
        for k, v in _yaml_probe.items():
            rel = k.lower().replace("-", "_")
            if rel not in _LINEAGE_RELATIONS:
                continue
            raw_v = v.strip(" \t")
            if raw_v.startswith("[") and raw_v.endswith("]"):
                inner = raw_v[1:-1].strip(" \t")
                parsed_items = (
                    [
                        elem
                        for elem in (
                            _normalize_yaml_scalar(tok) for tok in inner.split(",")
                        )
                        if elem
                    ]
                    if inner
                    else []
                )
                if rel in yaml_lineage:
                    existing = yaml_lineage[rel]
                    yaml_lineage[rel] = (
                        list(existing) if isinstance(existing, list) else [existing]
                    ) + parsed_items
                else:
                    yaml_lineage[rel] = parsed_items
            else:
                norm_v = _normalize_yaml_scalar(raw_v)
                if norm_v:
                    if rel in yaml_lineage:
                        existing = yaml_lineage[rel]
                        yaml_lineage[rel] = (
                            list(existing) if isinstance(existing, list) else [existing]
                        ) + [norm_v]
                    else:
                        yaml_lineage[rel] = norm_v
        yaml_history = _history_block(text, need_body=False).records
        return State(
            id6=y_id or "",
            type=art_type,
            status=clean_status,
            title=yaml_title,
            short_description=fields.get("short_description"),
            set_id=legacy_raw_set,
            order_nn=order_nn,
            last_history_day=_last_history_at(yaml_history),
            last_seq=len(yaml_history),
            fields=fields,
            legacy_raw_status=y_status,
            legacy_raw_set=legacy_raw_set,
            loose_id=None,
            loose_status=None,
            loose_blocks_release=None,
            history_events=_history_records_to_events(yaml_history),
            lineage=_project_lineage_rows(y_id or "", yaml_lineage),
        )

    comment_bullets: Dict[str, str] = {}
    if art_type == "prompt" and text.startswith("<!--"):
        comment_bullets = _parse_metadata_comment(first_line.strip(" \t"))

    bullets, loose_bullets, lineage_values, title, history_lines = (
        _parse_bullet_metadata_full(text)
    )
    if comment_bullets:
        merged_bullets = dict(bullets)
        merged_bullets.update(comment_bullets)
        if bullets.get("Status") or bullets.get("status"):
            merged_bullets["Status"] = bullets.get("Status") or bullets["status"]
        bullets = merged_bullets
        for ck, cv in comment_bullets.items():
            rel = ck.lower().replace("-", "_")
            if rel in _LINEAGE_RELATIONS and rel not in lineage_values:
                cv_s = cv.strip()
                if cv_s:
                    lineage_values[rel] = [cv_s]
    strict_id = _first_token(bullets.get("Id") or bullets.get("id"))
    raw_status = bullets.get("Status") or (
        bullets.get("status") if comment_bullets else None
    )
    raw_status_legacy = raw_status.strip() or None if raw_status else None
    clean_bullet_status: Optional[str] = None
    if raw_status_legacy and len(raw_status_legacy.split()) == 1:
        clean_bullet_status = raw_status_legacy.split()[0].lower()
    legacy_raw_set = _first_set_token(bullets.get("Set"))

    raw_l_id = (loose_bullets.get("Id") or "").strip()
    loose_id = raw_l_id if _core.is_valid_artifact_id(raw_l_id) else None
    raw_l_st = (loose_bullets.get("Status") or "").strip()
    loose_status = raw_l_st if (raw_l_st and len(raw_l_st.split()) == 1) else None
    raw_l_br = (loose_bullets.get("Blocks-Release") or "").strip()
    loose_blocks_release = (
        raw_l_br if (raw_l_br and len(raw_l_br.split()) == 1) else None
    )

    fields_out: Dict[str, Any] = {}
    for bk, bv in bullets.items():
        if bk == "Kind":
            if art_type == "backlog":
                if "Work-Kind" not in bullets:
                    fields_out["work_kind"] = bv
            else:
                fields_out["plan_role"] = bv
        elif bk.lower() == "kind" and art_type == "ipd":
            fields_out.setdefault("plan_role", bv)
        else:
            fields_out[bk.lower().replace("-", "_")] = bv
    for loose_key in (
        "Subject-Id",
        "Target-Id",
        "References",
        "From-Backlog",
        "From-Spec",
        "Reviewed-Id",
    ):
        fk = loose_key.lower().replace("-", "_")
        if fk not in fields_out and loose_key in loose_bullets:
            fields_out[fk] = loose_bullets[loose_key]

    return State(
        id6=strict_id or "",
        type=art_type,
        status=clean_bullet_status,
        title=title,
        short_description=bullets.get("Short-Description") or None,
        set_id=legacy_raw_set,
        last_history_day=_last_history_at(history_lines),
        fields=fields_out,
        last_seq=len(history_lines),
        legacy_raw_status=raw_status_legacy,
        legacy_raw_set=legacy_raw_set,
        loose_id=loose_id,
        loose_status=loose_status,
        loose_blocks_release=loose_blocks_release,
        history_events=_history_records_to_events(history_lines),
        lineage=_project_lineage_rows(strict_id or "", lineage_values),
    )


def read_loose_id(text: str) -> Optional[str]:
    """Return the declared id6 from a post-cutover mirror or loose `- Id:` bullet, or ``None``.

    Checks `read_mirror_id6(text)` first so post-cutover YAML front-matter and staged-prompt
    mirrors resolve cleanly, then falls back to the loose `- Id:` bullet (`^-\\s*Id:`) bounded
    to `metadata_region` (so a QUOTED `- Id:` in a body is not read). The permissive spelling
    the host runners re-export as `_read_id` (both hosts bind this one function).
    """
    mirror_id = read_mirror_id6(text)
    if mirror_id is not None:
        return mirror_id
    return read_text(metadata_region(text)).loose_id


def read_loose_status(text: str) -> Optional[str]:
    """Return the single-token loose `- Status:` value from `text`'s metadata region, or ``None``.

    A multi-word status (e.g. ``EXECUTED (approved ...)``) yields ``None``; a YAML-only record
    yields ``None`` (bullet dialect only, like `read_loose_id`).
    """
    return read_text(metadata_region(text)).loose_status


def read_loose_blocks_release(text: str) -> Optional[str]:
    """Return the loose `- Blocks-Release:` value from `text`'s metadata region, or ``None``.

    The value is a release id6 or the literal `next`; `-` means ABSENT at every consumer. A
    QUOTED `- Blocks-Release:` in a body is not read as a declaration.
    """
    return read_text(metadata_region(text)).loose_blocks_release


def has_loose_field(text: str, field: str) -> bool:
    """Return whether a strict or loose bullet with exact key `field` appears in `text`'s metadata region.

    Strips any leading UTF-8 Byte Order Mark (BOM), extracts the leading metadata region
    through `metadata_region`, and checks whether `field.strip()` appears as an exact-case
    strict (`- <Key>:`) or loose (`-<Key>:`, `-  <Key>:`, `-\\t<Key>:`) bullet key,
    regardless of value (including empty or out-of-vocabulary values). Returns `False` for
    empty `text` or `field`, YAML Ain't Markup Language (YAML)-only front-matter records,
    bullets inside fenced code blocks before the first `##` heading, bullets after the
    first `##` heading, and bullets following a bare Carriage Return or Unicode line
    separator. Pure and side-effect free.
    """
    if not text or not field:
        return False
    key = field.strip()
    if not key:
        return False
    clean = text.lstrip("\ufeff")
    if f"{key}:" not in clean:
        return False
    region = metadata_region(clean)
    _, loose_bullets, _, _, _ = _parse_bullet_metadata_full(region)
    return key in loose_bullets


_DETAIL_FIELD_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("summary", re.compile(r"(?mi)^-\s*Summary:\s*(.+)$")),
    ("scope", re.compile(r"(?mi)^-\s*Scope:\s*(.+)$")),
    ("concern", re.compile(r"(?mi)^-\s*Concern:\s*(.+)$")),
    ("question", re.compile(r"(?mi)^-\s*Question:\s*(.+)$")),
    ("title", re.compile(r"(?mi)^-\s*Title:\s*(.+)$")),
)

_FRONT_MATTER_BULLET_FORGE_RE: re.Pattern[str] = re.compile(
    r"^(-\s*[A-Za-z0-9_-]+:.*)$", re.MULTILINE
)


_DETAIL_KEY_RANK: Dict[str, int] = {
    "summary": 0,
    "scope": 1,
    "concern": 2,
    "question": 3,
    "title": 4,
}
_DETAIL_KEY_ORDER: Tuple[str, ...] = (
    "summary",
    "scope",
    "concern",
    "question",
    "title",
)
_DETAIL_FIRST_CHARS: frozenset[str] = frozenset("sScCqQtT")


def extract_detail_fields(text: str) -> Tuple[Optional[str], Optional[str]]:
    """Extract ``(detail_kind, detail_text)`` using the metadata detail cascade.

    Checks ``Summary -> Scope -> Concern -> Question -> Title`` case-insensitively. At each
    step, a bulleted ``- <Key>: <value>`` entry wins over an unbulleted leading YAML
    front-matter ``<key>: <value>`` entry. Returns ``(None, None)`` when none of the five
    fields has a non-empty value.
    """
    if not text:
        return None, None
    best_rank = 99
    best_pair: Tuple[Optional[str], Optional[str]] = (None, None)
    n = len(text)
    pos = 0 if text.startswith("-") else text.find("\n-")
    while pos != -1:
        ls = pos if pos == 0 else pos + 1
        i = ls + 1
        while i < n and text[i] in " \t":
            i += 1
        if i < n and text[i] in _DETAIL_FIRST_CHARS:
            colon = text.find(":", i, i + 10)
            if colon != -1:
                key = text[i:colon].lower()
                rank = _DETAIL_KEY_RANK.get(key)
                if rank is not None and rank < best_rank:
                    nl = text.find("\n", colon + 1)
                    val = (
                        text[colon + 1 :] if nl == -1 else text[colon + 1 : nl]
                    ).strip()
                    if val:
                        best_rank = rank
                        best_pair = (key, val)
                        if rank == 0:
                            return best_pair
        pos = text.find("\n-", ls + 1)
    if text.startswith("---"):
        yaml_fields = read_text(metadata_region(text), record_type="research").fields
        for rank, tag in enumerate(_DETAIL_KEY_ORDER):
            if rank >= best_rank:
                break
            uval = str(yaml_fields.get(tag) or "").strip()
            if uval:
                return tag, uval
    return best_pair


def read_multiline_bullets(text: str, keys: Sequence[str]) -> List[str]:
    """Extract each top-level ``- <Key>:`` bullet value plus its continuation lines.

    Captures the text after ``:`` on each matching header line and all immediately following
    continuation lines until the next ``- `` bullet, ``#`` heading, or blank line. Returns one
    ``"\\n"``-joined string per matched bullet in document order.
    """
    cleaned_keys = [k for k in keys if k]
    if not text or not cleaned_keys:
        return []
    pat = re.compile(
        r"^-[ \t]*(?:" + "|".join(re.escape(k) for k in cleaned_keys) + r"):[ \t]*(.*)$"
    )
    blocks: List[str] = []
    current: Optional[List[str]] = None
    for line in _split_lf_lines(text):
        m = pat.match(line)
        if m:
            if current is not None:
                blocks.append("\n".join(current))
            current = [m.group(1)]
            continue
        if current is not None:
            if line.startswith("- ") or line.startswith("#") or not line.strip(" \t"):
                blocks.append("\n".join(current))
                current = None
            else:
                current.append(line)
    if current is not None:
        blocks.append("\n".join(current))
    return blocks


def read_review_subject_id(text: str) -> Optional[str]:
    """Return the canonical subject artifact ID declared in a review record's front matter, or None."""
    if not text:
        return None
    if _first_lf_line(text.lstrip("\ufeff")).strip(" \t") == "---":
        try:
            mirror = parse_review_mirror(text)
            subj = str(mirror.get("subject") or "").strip()
            return subj if _core.is_valid_artifact_id(subj) else None
        except ValueError:
            return None
    raw = str(read_text(metadata_region(text)).fields.get("subject_id") or "").strip()
    return raw if _core.is_valid_artifact_id(raw) else None


def neutralize_front_matter_bullets(text: str) -> str:
    """Indent any top-level ``- <Key>:`` line by two spaces to prevent front-matter forgery.

    Any line starting with ``-`` and optional whitespace followed by ``<Key>:`` (for example
    ``- Status:``, ``- Readiness:``, ``- Id:``, or ``- Blocks-Release:``) is indented by two
    spaces so untrusted text cannot be parsed as a front-matter field when appended to a record.
    """
    if not text:
        return text
    return _FRONT_MATTER_BULLET_FORGE_RE.sub(r"  \1", text)


def read(id6: str, *, project_context: Any = None) -> State:
    """Read current state of an artifact. Fails closed on invalid record."""
    validate_id6(id6)
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)

    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=_scan_repo_root(ctx, records_root),
            cache_key=cache_key,
        )

        row = conn.execute(
            """SELECT id6, type, path, disposition, status, title, short_description,
                      set_id, order_nn, filename_date, created_day, created_at, updated_at,
                      last_history_day, last_seq, valid, defect, id_derived,
                      legacy_raw_status, legacy_raw_set
               FROM artifacts WHERE id6 = ?""",
            (id6,),
        ).fetchone()

        if not row:
            raise ValueError(f"artifact not found: {id6}")

        valid = row[15]
        defect = row[16]
        if valid == 0 or defect:
            raise ValueError(f"invalid record {id6}: {defect}")

        st = State(
            id6=row[0],
            type=row[1],
            path=row[2],
            disposition=row[3],
            status=row[4],
            title=row[5],
            short_description=row[6],
            set_id=row[7],
            order_nn=row[8],
            filename_date=row[9],
            created_day=row[10],
            created_at=row[11],
            updated_at=row[12],
            last_history_day=row[13],
            last_seq=row[14],
            valid=valid,
            defect=defect,
            id_derived=bool(row[17]),
            legacy_raw_status=row[18],
            legacy_raw_set=row[19],
        )

        # Populate type-specific fields
        t = row[1]
        if t in SUPPORTED_TYPES:
            t_cur = conn.execute(f'SELECT * FROM "{t}" WHERE id6 = ?', (id6,))
            t_row = t_cur.fetchone()
            if t_row:
                col_names = _table_columns(conn, t, t_cur)
                for col, val in zip(col_names, t_row):
                    if col == "id6":
                        continue
                    if isinstance(val, str) and (
                        val.startswith("{") or val.startswith("[")
                    ):
                        with contextlib.suppress(Exception):
                            val = json.loads(val)
                    st.fields[col] = val

        lin_rows = conn.execute(
            """SELECT child_id6, relation, parent_raw, parent_id6
               FROM lineage
               WHERE child_id6 = ?
               ORDER BY relation, parent_raw""",
            (id6,),
        ).fetchall()
        st.lineage = [
            {
                "child_id6": r[0],
                "relation": r[1],
                "parent_raw": r[2],
                "parent_id6": r[3],
            }
            for r in lin_rows
        ]

        return st
    finally:
        if should_close:
            conn.close()


def last_history(
    id6: str,
    *,
    project_context: Any = None,
    state: Optional[State] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Post-cutover `last_history_at` of a log-format record (spec 4.4): ``(value, precision)``.

    The value is the `at` of the newest event written after the cutover, precision ``time``. The
    migration's own append (`append` 0: the seq-0 checkpoint and its imported events) does not count,
    because every migrated event carries the migration's `at`. With no later event, the value is the
    checkpoint's `last_history_day`, precision ``day``; with neither, ``(None, None)``."""
    validate_id6(id6)
    for ev in reversed(history(id6, project_context=project_context)):
        if not isinstance(ev, dict) or ev.get("append") == 0:
            continue
        if ev.get("op") in ("legacy", "checkpoint"):
            continue
        at_val = ev.get("at")
        if isinstance(at_val, str) and _RFC3339_RE.match(at_val):
            return at_val, "time"
    st = state if state is not None else read(id6, project_context=project_context)
    day = getattr(st, "last_history_day", None)
    if isinstance(day, str) and day:
        return day, "day"
    return None, None


def history(id6: str, *, project_context: Any = None) -> List[Dict[str, Any]]:
    """Return ordered event history of an artifact."""
    validate_id6(id6)
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)

    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )

        # Check if we have events
        events = conn.execute(
            """SELECT seq, append, op, at, actor_id, by_human, from_status, to_status, path, message, raw
               FROM events WHERE id6 = ? ORDER BY seq ASC""",
            (id6,),
        ).fetchall()

        if events:
            res: List[Dict[str, Any]] = []
            for r in events:
                raw_json = r[10]
                if raw_json:
                    res.append(json.loads(raw_json))
                else:
                    res.append(
                        {
                            "seq": r[0],
                            "append": r[1],
                            "op": r[2],
                            "at": r[3],
                            "actor_id": r[4],
                            "by_human": bool(r[5]),
                            "from": r[6],
                            "to": r[7],
                            "path": r[8],
                            "message": r[9],
                        }
                    )
            return res

        # No events: the record has no log. Fail closed on an invalid (orphan) record (4.6);
        # the bullet-format history reader lives in migration 0001 only.
        art = conn.execute(
            "SELECT path, last_history_day, valid, defect FROM artifacts WHERE id6 = ?",
            (id6,),
        ).fetchone()
        if art and (art[2] == 0 or art[3]):
            raise ValueError(f"invalid record {id6}: {art[3]}")
        legacy_rows: List[Dict[str, Any]] = []

        # A review ROUND of a review file is a `review` event of its SUBJECT of a legacy review file is a `review` event of its SUBJECT
        # (4.1a), appended after the history lines in file order, with no inferred ordering.
        for rv in conn.execute(
            """SELECT r.seq, r.round, r.review_kind, r.verdict, r.legacy_verdict, r.observed_day,
                      r.readiness, r.review_depth, r.reviewer, r.review_ref
               FROM reviews r
               WHERE r.subject_id6 = ? ORDER BY r.source_path, r.seq""",
            (id6,),
        ).fetchall():
            row: Dict[str, Any] = {
                "id6": id6,
                "op": "review",
                "round": rv[1],
                "review_kind": rv[2],
                "observed_day": rv[5],
                "source": "review-file",
            }
            for k, v in (
                ("verdict", rv[3]),
                ("legacy_verdict", rv[4]),
                ("readiness", rv[6]),
                ("review_depth", rv[7]),
                ("reviewer", rv[8]),
                ("review_ref", rv[9]),
            ):
                if v is not None:
                    row[k] = v
            legacy_rows.append(row)

        return legacy_rows
    finally:
        if should_close:
            conn.close()


_ORIGINAL_READ = read
_ORIGINAL_HISTORY = history


def last_history_batch(
    id6s: Collection[str],
    *,
    project_context: Any = None,
    states: Optional[Mapping[str, State]] = None,
) -> Dict[str, Tuple[Optional[str], Optional[str]]]:
    """Return post-cutover ``(last_history_at, precision)`` for a batch of artifact IDs.

    Resolves the newest post-cutover event (``append != 0`` and
    ``op NOT IN ('legacy', 'checkpoint')``) for each ID from the SQLite ``events`` table in
    chunks of 500 IDs, falling back to ``last_history_day`` (from ``states`` or ``artifacts``)
    with precision ``"day"`` and returning ``(None, None)`` for absent or unknown IDs without
    raising. When ``artifact_meta.history`` or ``artifact_meta.read`` is monkeypatched,
    delegates to :func:`last_history` per valid ``id6``.
    """
    if not id6s:
        return {}
    unique_ids: Tuple[str, ...] = (
        (id6s,) if isinstance(id6s, str) else tuple(dict.fromkeys(id6s))
    )
    if not unique_ids:
        return {}

    if history is not _ORIGINAL_HISTORY or read is not _ORIGINAL_READ:
        out_patched: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
        for id6 in unique_ids:
            if not _core.is_valid_artifact_id(id6):
                out_patched[id6] = (None, None)
                continue
            st_arg = states.get(id6) if states is not None else None
            try:
                out_patched[id6] = last_history(
                    id6, project_context=project_context, state=st_arg
                )
            except ValueError:
                out_patched[id6] = (None, None)
        return out_patched

    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )

        result: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
        valid_ids = [i for i in unique_ids if _core.is_valid_artifact_id(i)]
        for idx in range(0, len(valid_ids), _SQLITE_IN_CHUNK_SIZE):
            chunk = valid_ids[idx : idx + _SQLITE_IN_CHUNK_SIZE]
            placeholders = ", ".join("?" for _ in chunk)
            rows = conn.execute(
                f"""SELECT id6, at
                    FROM events
                    WHERE id6 IN ({placeholders})
                      AND (append IS NULL OR append != 0)
                      AND (op IS NULL OR op NOT IN ('legacy', 'checkpoint'))
                      AND at IS NOT NULL
                    ORDER BY id6, seq DESC""",
                chunk,
            ).fetchall()
            for r_id6, at_val in rows:
                if r_id6 in result:
                    continue
                if isinstance(at_val, str) and _RFC3339_RE.match(at_val):
                    result[r_id6] = (at_val, "time")

        need_artifact_lookup: List[str] = []
        for id6 in valid_ids:
            if id6 in result:
                continue
            if states is not None and id6 in states:
                day = getattr(states[id6], "last_history_day", None)
                if isinstance(day, str) and day:
                    result[id6] = (day, "day")
                else:
                    result[id6] = (None, None)
            else:
                need_artifact_lookup.append(id6)

        for idx in range(0, len(need_artifact_lookup), _SQLITE_IN_CHUNK_SIZE):
            chunk = need_artifact_lookup[idx : idx + _SQLITE_IN_CHUNK_SIZE]
            placeholders = ", ".join("?" for _ in chunk)
            rows = conn.execute(
                f"""SELECT id6, last_history_day
                    FROM artifacts
                    WHERE id6 IN ({placeholders}) AND valid = 1""",
                chunk,
            ).fetchall()
            for r_id6, day in rows:
                if isinstance(day, str) and day:
                    result[r_id6] = (day, "day")

        for id6 in unique_ids:
            result.setdefault(id6, (None, None))
        return result
    finally:
        if should_close:
            conn.close()


def resolve(
    path_or_id6: Union[str, Path], *, project_context: Any = None
) -> Optional[str]:
    """Resolve a path or id6 to its canonical records-root-relative path."""
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)

    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )

        raw_val = str(path_or_id6)
        norm_id = _core.normalize_artifact_id_lookup(raw_val)
        if norm_id is not None:
            row = conn.execute(
                "SELECT path FROM artifacts WHERE id6 = ?", (norm_id,)
            ).fetchone()
            return row[0] if row else None

        # Path lookup
        clean = raw_val.strip(" \t").replace("\\", "/")
        # Exact path in artifacts
        row = conn.execute(
            "SELECT path FROM artifacts WHERE path = ?", (clean,)
        ).fetchone()
        if row:
            return row[0]

        # Check artifact_paths historical paths
        row = conn.execute(
            "SELECT path FROM artifact_paths WHERE path = ? ORDER BY seq DESC LIMIT 1",
            (clean,),
        ).fetchone()
        if row:
            return row[0]

        return None
    finally:
        if should_close:
            conn.close()


def query(
    *,
    project_context: Any = None,
    include_fields: bool = False,
    **filters,
) -> QueryResult:
    """Query metadata cache with typed filters. Returns QueryResult.

    Supported filters (all bound through parameterized SQLite placeholders):
      - ``id6``: exact artifact ``id6`` match.
      - ``id6s``: collection of artifact ``id6`` strings (deduplicated; an empty collection
        short-circuits to an empty ``QueryResult``; chunked at 500 parameters per SQL query).
      - ``type`` / ``types``: exact type or sequence of canonical ``SUPPORTED_TYPES``
        (an empty ``types`` sequence short-circuits to an empty ``QueryResult``).
      - ``status`` / ``statuses``: exact status or sequence of status strings matching
        ``a.status`` or ``a.legacy_raw_status`` (an empty ``statuses`` sequence
        short-circuits to an empty ``QueryResult``).
      - ``status_not``: collection of excluded status strings; omitted when empty, otherwise
        applies ``(a.status IS NULL OR a.status NOT IN (?, ...))``.
      - ``disposition`` / ``dispositions``: exact ``a.disposition`` match or collection of
        disposition strings (an empty ``dispositions`` collection short-circuits to an empty
        ``QueryResult``).
      - ``set_id`` / ``set``: exact ``a.set_id`` match; pass ``match_legacy_raw_set=True``
        to match ``(a.set_id = ? OR a.legacy_raw_set = ?)``.
      - ``set_ids``: collection of ``set_id`` strings (deduplicated; an empty collection
        short-circuits to an empty ``QueryResult``; chunked at 500 parameters per SQL query).
      - ``order_nn`` / ``order``: exact integer order match.
      - ``path``: exact path lookup in ``artifact_paths``.
      - ``path_contains``: non-empty case-sensitive substring match via ``INSTR(a.path, ?) > 0``.
      - ``depends_on``: dependency target ``id6`` match.
      - ``has_release_gate``: when ``True``, require an entry in ``release_gates`` for ``a.id6``.
      - ``from_backlog_ids``: collection of parent backlog ``id6`` strings matched through the
        indexed ``lineage`` table (``relation = 'from_backlog'``; deduplicated; an empty
        collection short-circuits to an empty ``QueryResult``; chunked at 500 parameters).
      - ``latest_gate_review_of``: subject ``id6`` with a gate review.
      - ``include_invalid``: when ``True``, include ``valid = 0`` rows (defaults to ``False``).
    """
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)

    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )

        include_invalid = bool(filters.get("include_invalid", False))
        where_clauses: List[str] = [] if include_invalid else ["a.valid = 1"]
        params: List[Any] = []

        # Map supported filters
        if "id6" in filters:
            where_clauses.append("a.id6 = ?")
            params.append(filters["id6"])

        id6s_tuple: Optional[Tuple[str, ...]] = None
        if "id6s" in filters and filters["id6s"] is not None:
            raw_id6s = filters["id6s"]
            id6s_tuple = (
                (raw_id6s,)
                if isinstance(raw_id6s, str)
                else tuple(sorted(set(raw_id6s)))
            )
            if not id6s_tuple:
                incomplete_rows = conn.execute(
                    "SELECT id6 FROM artifacts WHERE valid = 0"
                ).fetchall()
                return QueryResult([], [ir[0] for ir in incomplete_rows])

        if "type" in filters:
            where_clauses.append("a.type = ?")
            params.append(filters["type"])

        if "types" in filters and filters["types"] is not None:
            raw_types = filters["types"]
            types_list = [raw_types] if isinstance(raw_types, str) else list(raw_types)
            if not types_list:
                incomplete_rows = conn.execute(
                    "SELECT id6 FROM artifacts WHERE valid = 0"
                ).fetchall()
                return QueryResult([], [ir[0] for ir in incomplete_rows])
            placeholders = ", ".join("?" for _ in types_list)
            where_clauses.append(f"a.type IN ({placeholders})")
            params.extend(types_list)

        if "status" in filters:
            where_clauses.append("a.status = ?")
            params.append(filters["status"])

        if "statuses" in filters and filters["statuses"] is not None:
            raw_statuses = filters["statuses"]
            statuses_list = (
                [raw_statuses] if isinstance(raw_statuses, str) else list(raw_statuses)
            )
            if not statuses_list:
                incomplete_rows = conn.execute(
                    "SELECT id6 FROM artifacts WHERE valid = 0"
                ).fetchall()
                return QueryResult([], [ir[0] for ir in incomplete_rows])
            placeholders = ", ".join("?" for _ in statuses_list)
            where_clauses.append(
                f"(a.status IN ({placeholders}) OR a.legacy_raw_status IN ({placeholders}))"
            )
            params.extend(statuses_list)
            params.extend(statuses_list)

        if "status_not" in filters and filters["status_not"] is not None:
            raw_snot = filters["status_not"]
            snot_list = (
                [raw_snot]
                if isinstance(raw_snot, str)
                else list(dict.fromkeys(raw_snot))
            )
            if snot_list:
                for i in range(0, len(snot_list), _SQLITE_IN_CHUNK_SIZE):
                    chunk = snot_list[i : i + _SQLITE_IN_CHUNK_SIZE]
                    placeholders = ", ".join("?" for _ in chunk)
                    where_clauses.append(
                        f"(a.status IS NULL OR a.status NOT IN ({placeholders}))"
                    )
                    params.extend(chunk)

        if "disposition" in filters and filters["disposition"] is not None:
            where_clauses.append("a.disposition = ?")
            params.append(filters["disposition"])

        if "dispositions" in filters and filters["dispositions"] is not None:
            raw_disps = filters["dispositions"]
            disps_list = (
                [raw_disps]
                if isinstance(raw_disps, str)
                else list(dict.fromkeys(raw_disps))
            )
            if not disps_list:
                incomplete_rows = conn.execute(
                    "SELECT id6 FROM artifacts WHERE valid = 0"
                ).fetchall()
                return QueryResult([], [ir[0] for ir in incomplete_rows])
            placeholders = ", ".join("?" for _ in disps_list)
            where_clauses.append(f"a.disposition IN ({placeholders})")
            params.extend(disps_list)

        match_legacy_raw_set = bool(filters.get("match_legacy_raw_set", False))
        if "set_id" in filters or "set" in filters:
            set_val = filters["set_id"] if "set_id" in filters else filters["set"]
            if match_legacy_raw_set:
                where_clauses.append("(a.set_id = ? OR a.legacy_raw_set = ?)")
                params.extend([set_val, set_val])
            else:
                where_clauses.append("a.set_id = ?")
                params.append(set_val)

        set_ids_tuple: Optional[Tuple[str, ...]] = None
        if "set_ids" in filters and filters["set_ids"] is not None:
            raw_set_ids = filters["set_ids"]
            set_ids_tuple = (
                (raw_set_ids,)
                if isinstance(raw_set_ids, str)
                else tuple(sorted(set(raw_set_ids)))
            )
            if not set_ids_tuple:
                incomplete_rows = conn.execute(
                    "SELECT id6 FROM artifacts WHERE valid = 0"
                ).fetchall()
                return QueryResult([], [ir[0] for ir in incomplete_rows])

        if "order_nn" in filters:
            where_clauses.append("a.order_nn = ?")
            params.append(int(filters["order_nn"]))
        elif "order" in filters:
            where_clauses.append("a.order_nn = ?")
            params.append(int(filters["order"]))

        if "path" in filters:
            where_clauses.append(
                "EXISTS (SELECT 1 FROM artifact_paths ap WHERE ap.id6 = a.id6 AND ap.path = ?)"
            )
            params.append(filters["path"])

        if "path_contains" in filters and filters["path_contains"]:
            where_clauses.append("INSTR(a.path, ?) > 0")
            params.append(str(filters["path_contains"]))

        if "depends_on" in filters:
            where_clauses.append(
                "EXISTS (SELECT 1 FROM dependencies d WHERE d.dependent_id6 = a.id6 AND d.target_id6 = ?)"
            )
            params.append(filters["depends_on"])

        if filters.get("has_release_gate"):
            where_clauses.append(
                "EXISTS (SELECT 1 FROM release_gates rg WHERE rg.id6 = a.id6)"
            )

        if filters.get("require_file_exists"):
            where_clauses.append(
                "(a.valid = 0 OR EXISTS (SELECT 1 FROM files f WHERE f.path = a.path))"
            )

        from_backlog_tuple: Optional[Tuple[str, ...]] = None
        if "from_backlog_ids" in filters and filters["from_backlog_ids"] is not None:
            raw_fb = filters["from_backlog_ids"]
            from_backlog_tuple = (
                (raw_fb,) if isinstance(raw_fb, str) else tuple(sorted(set(raw_fb)))
            )
            if not from_backlog_tuple:
                incomplete_rows = conn.execute(
                    "SELECT id6 FROM artifacts WHERE valid = 0"
                ).fetchall()
                return QueryResult([], [ir[0] for ir in incomplete_rows])

        if "latest_gate_review_of" in filters:
            subj_id = filters["latest_gate_review_of"]
            where_clauses.append(
                "EXISTS (SELECT 1 FROM reviews r WHERE r.subject_id6 = a.id6 AND r.subject_id6 = ? AND r.review_kind = 'gate')"
            )
            params.append(subj_id)

        id6_chunks: List[Optional[Tuple[str, ...]]] = (
            [
                id6s_tuple[i : i + _SQLITE_IN_CHUNK_SIZE]
                for i in range(0, len(id6s_tuple), _SQLITE_IN_CHUNK_SIZE)
            ]
            if id6s_tuple is not None
            else [None]
        )
        fb_chunks: List[Optional[Tuple[str, ...]]] = (
            [
                from_backlog_tuple[i : i + _SQLITE_IN_CHUNK_SIZE]
                for i in range(0, len(from_backlog_tuple), _SQLITE_IN_CHUNK_SIZE)
            ]
            if from_backlog_tuple is not None
            else [None]
        )
        set_chunk_size = (
            _SQLITE_IN_CHUNK_SIZE // 2
            if match_legacy_raw_set
            else _SQLITE_IN_CHUNK_SIZE
        )
        set_id_chunks: List[Optional[Tuple[str, ...]]] = (
            [
                set_ids_tuple[i : i + set_chunk_size]
                for i in range(0, len(set_ids_tuple), set_chunk_size)
            ]
            if set_ids_tuple is not None
            else [None]
        )
        select_kw = "SELECT DISTINCT" if from_backlog_tuple is not None else "SELECT"
        from_sql = (
            "FROM artifacts a JOIN lineage l ON l.child_id6 = a.id6"
            if from_backlog_tuple is not None
            else "FROM artifacts a"
        )
        multi_chunk = len(id6_chunks) * len(fb_chunks) * len(set_id_chunks) > 1
        states: List[State] = []
        seen_id6s: Optional[Set[str]] = set() if multi_chunk else None

        for id6_chunk in id6_chunks:
            for fb_chunk in fb_chunks:
                for set_id_chunk in set_id_chunks:
                    chunk_where = list(where_clauses)
                    chunk_params = list(params)
                    if id6_chunk is not None:
                        placeholders = ", ".join("?" for _ in id6_chunk)
                        chunk_where.append(f"a.id6 IN ({placeholders})")
                        chunk_params.extend(id6_chunk)
                    if fb_chunk is not None:
                        placeholders = ", ".join("?" for _ in fb_chunk)
                        chunk_where.append(
                            f"l.relation = 'from_backlog' AND l.parent_id6 IN ({placeholders})"
                        )
                        chunk_params.extend(fb_chunk)
                    if set_id_chunk is not None:
                        placeholders = ", ".join("?" for _ in set_id_chunk)
                        if match_legacy_raw_set:
                            chunk_where.append(
                                f"(a.set_id IN ({placeholders}) OR a.legacy_raw_set IN ({placeholders}))"
                            )
                            chunk_params.extend(set_id_chunk)
                            chunk_params.extend(set_id_chunk)
                        else:
                            chunk_where.append(f"a.set_id IN ({placeholders})")
                            chunk_params.extend(set_id_chunk)
                    where_sql = (
                        f"WHERE {' AND '.join(chunk_where)}" if chunk_where else ""
                    )
                    order_sql = (
                        "" if multi_chunk else "ORDER BY a.set_id, a.order_nn, a.id6"
                    )
                    sql = f"""{select_kw} a.id6, a.type, a.path, a.disposition, a.status, a.title, a.short_description,
                                     a.set_id, a.order_nn, a.filename_date, a.created_day, a.created_at, a.updated_at,
                                     a.last_history_day, a.last_seq, a.valid, a.defect, a.id_derived,
                                     a.legacy_raw_status, a.legacy_raw_set
                              {from_sql}
                              {where_sql}
                              {order_sql}"""
                    for r in conn.execute(sql, chunk_params).fetchall():
                        if seen_id6s is not None:
                            if r[0] in seen_id6s:
                                continue
                            seen_id6s.add(r[0])
                        states.append(
                            State(
                                id6=r[0],
                                type=r[1],
                                path=r[2],
                                disposition=r[3],
                                status=r[4],
                                title=r[5],
                                short_description=r[6],
                                set_id=r[7],
                                order_nn=r[8],
                                filename_date=r[9],
                                created_day=r[10],
                                created_at=r[11],
                                updated_at=r[12],
                                last_history_day=r[13],
                                last_seq=r[14],
                                valid=r[15],
                                defect=r[16],
                                id_derived=bool(r[17]),
                                legacy_raw_status=r[18],
                                legacy_raw_set=r[19],
                            )
                        )

        if multi_chunk and states:
            states.sort(
                key=lambda st: (
                    st.set_id is not None,
                    st.set_id or "",
                    st.order_nn is not None,
                    st.order_nn if st.order_nn is not None else 0,
                    st.id6 or "",
                )
            )

        if include_fields and states:
            by_type: Dict[str, Dict[str, State]] = {}
            for st in states:
                if st.type in SUPPORTED_TYPES and st.id6:
                    by_type.setdefault(st.type, {})[st.id6] = st
            for t, state_by_id in by_type.items():
                if len(state_by_id) <= _SQLITE_IN_CHUNK_SIZE:
                    id_list = tuple(state_by_id.keys())
                    placeholders = ", ".join("?" for _ in id_list)
                    cur = conn.execute(
                        f'SELECT * FROM "{t}" WHERE id6 IN ({placeholders})',
                        id_list,
                    )
                else:
                    cur = conn.execute(f'SELECT * FROM "{t}"')
                col_names = _table_columns(conn, t, cur)
                try:
                    id_idx = col_names.index("id6")
                except ValueError:
                    continue
                for t_row in cur.fetchall():
                    st_obj = state_by_id.get(t_row[id_idx])
                    if st_obj is None:
                        continue
                    for idx, col in enumerate(col_names):
                        if idx == id_idx:
                            continue
                        val = t_row[idx]
                        if isinstance(val, str) and (
                            val.startswith("{") or val.startswith("[")
                        ):
                            with contextlib.suppress(Exception):
                                val = json.loads(val)
                        st_obj.fields[col] = val

        # Check for invalid records that matched the domain
        incomplete_rows = conn.execute(
            "SELECT id6 FROM artifacts WHERE valid = 0"
        ).fetchall()
        incomplete = [ir[0] for ir in incomplete_rows]

        return QueryResult(states, incomplete)
    finally:
        if should_close:
            conn.close()


def query_lineage(
    *,
    relation: Optional[str] = None,
    child_type: Optional[str] = None,
    project_context: Any = None,
) -> List[Dict[str, Any]]:
    """Query cached lineage rows joined with valid artifact metadata."""
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        where_clauses = ["a.valid = 1"]
        params: List[Any] = []
        if relation is not None:
            where_clauses.append("l.relation = ?")
            params.append(relation)
        if child_type is not None:
            where_clauses.append("a.type = ?")
            params.append(child_type)
        sql = f"""SELECT l.child_id6, l.relation, l.parent_raw, l.parent_id6,
                         a.type, a.path, a.status, a.id_derived,
                         a.legacy_raw_status, a.legacy_raw_set, a.set_id
                  FROM lineage l
                  JOIN artifacts a ON a.id6 = l.child_id6
                  WHERE {" AND ".join(where_clauses)}
                  ORDER BY a.type, a.path, l.relation, l.parent_raw"""
        rows = conn.execute(sql, params).fetchall()
        return [
            {
                "child_id6": r[0],
                "relation": r[1],
                "parent_raw": r[2],
                "parent_id6": r[3],
                "type": r[4],
                "path": r[5],
                "status": r[6],
                "id_derived": bool(r[7]),
                "legacy_raw_status": r[8],
                "legacy_raw_set": r[9],
                "set_id": r[10],
            }
            for r in rows
        ]
    finally:
        if should_close:
            conn.close()


class BodyMetrics(NamedTuple):
    """Cached Markdown body metrics projected in the SQLite ``body_metrics`` table."""

    path: str
    id6: Optional[str]
    mtime_ns: Optional[int]
    size: Optional[int]
    oqs: int
    rqs: int
    exec_progress: Optional[Tuple[int, int]]
    valid_progress: Optional[Tuple[int, int]]
    has_research_body: bool
    detail_kind: Optional[str]
    detail_text: Optional[str]


def _row_to_body_metrics(row: Tuple[Any, ...]) -> BodyMetrics:
    exec_prog = (
        (int(row[6]), int(row[7]))
        if (row[6] is not None and row[7] is not None)
        else None
    )
    valid_prog = (
        (int(row[8]), int(row[9]))
        if (row[8] is not None and row[9] is not None)
        else None
    )
    return BodyMetrics(
        path=row[0],
        id6=row[1],
        mtime_ns=row[2],
        size=row[3],
        oqs=int(row[4] or 0),
        rqs=int(row[5] or 0),
        exec_progress=exec_prog,
        valid_progress=valid_prog,
        has_research_body=bool(row[10]),
        detail_kind=row[11],
        detail_text=row[12],
    )


def body_metrics_batch(
    *,
    paths: Optional[Collection[str]] = None,
    id6s: Optional[Collection[str]] = None,
    project_context: Any = None,
) -> Dict[str, BodyMetrics]:
    """Return cached :class:`BodyMetrics` rows keyed by stored ``path`` or by ``id6``.

    Supply either ``paths`` or ``id6s`` (passing both raises ``ValueError``). Returns ``{}``
    immediately without opening SQLite when both inputs are omitted or the supplied collection
    is empty. Lookups are chunked at 500 parameters using parameterized ``?`` placeholders.
    """
    if paths is not None and id6s is not None:
        raise ValueError("body_metrics_batch accepts either paths or id6s, not both")
    if paths is None and id6s is None:
        return {}

    by_path = paths is not None
    raw_keys = paths if by_path else id6s
    assert raw_keys is not None
    keys: Tuple[str, ...] = (
        (raw_keys,)
        if isinstance(raw_keys, str)
        else tuple(dict.fromkeys(k for k in raw_keys if k))
    )
    if not keys:
        return {}

    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        out: Dict[str, BodyMetrics] = {}
        col = "path" if by_path else "id6"
        order_sql = "" if by_path else " ORDER BY path"
        for idx in range(0, len(keys), _SQLITE_IN_CHUNK_SIZE):
            chunk = keys[idx : idx + _SQLITE_IN_CHUNK_SIZE]
            placeholders = ", ".join("?" for _ in chunk)
            rows = conn.execute(
                f"""SELECT path, id6, mtime_ns, size, oqs, rqs,
                           exec_checked, exec_total, valid_checked, valid_total,
                           has_research_body, detail_kind, detail_text
                    FROM body_metrics
                    WHERE {col} IN ({placeholders}){order_sql}""",
                chunk,
            ).fetchall()
            for r in rows:
                bm = _row_to_body_metrics(r)
                if by_path:
                    out[bm.path] = bm
                elif bm.id6 is not None and bm.id6 not in out:
                    out[bm.id6] = bm
        return out
    finally:
        if should_close:
            conn.close()


def open_question_rows(
    *,
    status: Optional[str] = None,
    blocking: Optional[bool] = None,
    set_id: Optional[str] = None,
    artifact_id: Optional[str] = None,
    fmt: Optional[str] = None,
    project_context: Any = None,
) -> List[Dict[str, Any]]:
    """Return indexed ``open_questions`` rows matching the supplied filters.

    Syncs cache freshness through the standard read path so unchanged files incur zero
    re-reads. ``status="all"`` or ``None`` and ``fmt="all"`` or ``None`` are unfiltered;
    ``blocking`` accepts ``True``, ``False``, or ``None``.
    """
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        clauses: List[str] = []
        params: List[Any] = []
        if status is not None and status != "all":
            clauses.append("status = ?")
            params.append(status)
        if blocking is not None:
            clauses.append("blocking = ?")
            params.append(1 if blocking else 0)
        if set_id is not None:
            clauses.append("set_id = ?")
            params.append(set_id)
        if artifact_id is not None:
            clauses.append("artifact_id = ?")
            params.append(artifact_id)
        if fmt is not None and fmt != "all":
            clauses.append("format = ?")
            params.append(fmt)
        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = conn.execute(
            f"""SELECT artifact_id, qid, set_id, artifact_type, artifact_status,
                       format, status, blocking, recommendation_strength,
                       created_at, resolved_at, resolved_by,
                       summary, source_path, source_seq
                FROM open_questions{where_sql}
                ORDER BY artifact_id, qid""",
            params,
        ).fetchall()
        return [
            {
                "artifact_id": r[0],
                "qid": r[1],
                "set_id": r[2],
                "artifact_type": r[3],
                "artifact_status": r[4],
                "format": r[5],
                "status": r[6],
                "blocking": bool(r[7]),
                "recommendation_strength": r[8],
                "created_at": r[9],
                "resolved_at": r[10],
                "resolved_by": r[11],
                "summary": r[12],
                "source_path": r[13],
                "source_seq": r[14],
            }
            for r in rows
        ]
    finally:
        if should_close:
            conn.close()


def open_question_counts(
    id6s: Collection[str],
    *,
    project_context: Any = None,
) -> Dict[str, Dict[str, str]]:
    """Return per-artifact ``v2`` open-question statuses keyed as ``{artifact_id: {qid: status}}``.

    Reads ``format = 'v2'`` rows from ``open_questions`` via the standard read path without
    requiring a warm ``body_metrics`` row. Returns ``{}`` immediately when ``id6s`` is empty.
    """
    keys: Tuple[str, ...] = (
        (id6s,) if isinstance(id6s, str) else tuple(dict.fromkeys(k for k in id6s if k))
    )
    if not keys:
        return {}

    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        out: Dict[str, Dict[str, str]] = {}
        for idx in range(0, len(keys), _SQLITE_IN_CHUNK_SIZE):
            chunk = keys[idx : idx + _SQLITE_IN_CHUNK_SIZE]
            placeholders = ", ".join("?" for _ in chunk)
            rows = conn.execute(
                f"""SELECT artifact_id, qid, status
                    FROM open_questions
                    WHERE format = 'v2' AND artifact_id IN ({placeholders})
                    ORDER BY artifact_id, qid""",
                chunk,
            ).fetchall()
            for art_id, qid, st in rows:
                out.setdefault(str(art_id), {})[str(qid)] = str(st)
        return out
    finally:
        if should_close:
            conn.close()


def query_research_citations(
    candidate_ids: Optional[Collection[str]] = None,
    *,
    project_context: Any = None,
) -> Set[str]:
    """Return research ``id6`` values cited by executed plans, implemented specs, or done backlog items.

    Uses an indexed join between ``research_citations`` and ``artifacts`` (via
    ``idx_research_citations_target`` and ``idx_artifacts_path``) so status transitions on
    existing Markdown files become visible immediately without re-reading Markdown bodies.
    Returns ``set()`` immediately when ``candidate_ids`` is provided and empty.
    """
    cand_tuple: Optional[Tuple[str, ...]] = None
    if candidate_ids is not None:
        cand_tuple = (
            (candidate_ids,)
            if isinstance(candidate_ids, str)
            else tuple(sorted(set(c for c in candidate_ids if c)))
        )
        if not cand_tuple:
            return set()

    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        base_sql = """SELECT DISTINCT rc.target_id6
                      FROM research_citations rc
                      JOIN artifacts a ON a.path = rc.citer_path
                      WHERE a.valid = 1
                        AND (
                            (a.type = 'ipd' AND (
                                a.disposition = 'executed'
                                OR a.path LIKE 'plans/executed/%'
                                OR a.path LIKE '%/plans/executed/%'
                            ))
                            OR (a.type = 'spec' AND a.status = 'implemented')
                            OR (a.type = 'backlog' AND (
                                a.status = 'done'
                                OR a.path LIKE 'backlog/done/%'
                                OR a.path LIKE '%/backlog/done/%'
                            ))
                        )"""
        cited: Set[str] = set()
        if cand_tuple is None:
            for (tid,) in conn.execute(base_sql).fetchall():
                if tid:
                    cited.add(tid)
        else:
            for idx in range(0, len(cand_tuple), _SQLITE_IN_CHUNK_SIZE):
                chunk = cand_tuple[idx : idx + _SQLITE_IN_CHUNK_SIZE]
                placeholders = ", ".join("?" for _ in chunk)
                rows = conn.execute(
                    f"{base_sql} AND rc.target_id6 IN ({placeholders})", chunk
                ).fetchall()
                for (tid,) in rows:
                    if tid:
                        cited.add(tid)
        return cited
    finally:
        if should_close:
            conn.close()


def query_research_citers(
    candidate_ids: Optional[Collection[str]] = None,
    *,
    project_context: Any = None,
) -> Dict[str, List[str]]:
    """Return ``{target_id6: sorted(unique_citer_id6s)}`` for executed citers of research docs.

    Joins ``research_citations`` to ``artifacts`` on ``citer_path`` using the same executed-artifact
    predicate as ``query_research_citations`` (executed plans, implemented specs, and done backlog
    items) while restricting citers to valid records with non-empty, non-derived ``id6`` values.
    Returns ``{}`` immediately when ``candidate_ids`` is supplied and empty.
    """
    cand_tuple: Optional[Tuple[str, ...]] = None
    if candidate_ids is not None:
        cand_tuple = (
            (candidate_ids,)
            if isinstance(candidate_ids, str)
            else tuple(sorted(set(c for c in candidate_ids if c)))
        )
        if not cand_tuple:
            return {}

    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        base_sql = """SELECT DISTINCT rc.target_id6, a.id6
                      FROM research_citations rc
                      JOIN artifacts a ON a.path = rc.citer_path
                      WHERE a.valid = 1
                        AND a.id6 IS NOT NULL
                        AND a.id6 != ''
                        AND COALESCE(a.id_derived, 0) = 0
                        AND (
                            (a.type = 'ipd' AND (
                                a.disposition = 'executed'
                                OR a.path LIKE 'plans/executed/%'
                                OR a.path LIKE '%/plans/executed/%'
                            ))
                            OR (a.type = 'spec' AND a.status = 'implemented')
                            OR (a.type = 'backlog' AND (
                                a.status = 'done'
                                OR a.path LIKE 'backlog/done/%'
                                OR a.path LIKE '%/backlog/done/%'
                            ))
                        )"""
        by_target: Dict[str, Set[str]] = {}
        if cand_tuple is None:
            for tid, citer_id in conn.execute(base_sql).fetchall():
                if tid and citer_id:
                    by_target.setdefault(str(tid), set()).add(str(citer_id))
        else:
            for idx in range(0, len(cand_tuple), _SQLITE_IN_CHUNK_SIZE):
                chunk = cand_tuple[idx : idx + _SQLITE_IN_CHUNK_SIZE]
                placeholders = ", ".join("?" for _ in chunk)
                rows = conn.execute(
                    f"{base_sql} AND rc.target_id6 IN ({placeholders})", chunk
                ).fetchall()
                for tid, citer_id in rows:
                    if tid and citer_id:
                        by_target.setdefault(str(tid), set()).add(str(citer_id))
        return {tid: sorted(citers) for tid, citers in sorted(by_target.items())}
    finally:
        if should_close:
            conn.close()


def _open_existing_staleness_db(
    project_context: Any,
) -> Tuple[Optional[sqlite3.Connection], bool]:
    """Open or reuse an already-existing on-disk ``index.db`` for ``review_staleness_cache``.

    Never creates ``.aw/state/`` or ``index.db``. Returns ``(None, False)`` when in-memory
    cache mode is forced, ``index.db`` does not exist, SQLite cannot open the file, or the
    stored ``meta.schema_hash`` row is missing, unreadable, or does not match
    :func:`compute_schema_hash`. An active ``scan_once`` connection is reused directly because
    :func:`open_cache` already validated its ``schema_hash``.
    """
    if _FORCE_IN_MEMORY.get():
        return None, False
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    db_path = state_root / "index.db"
    if not db_path.is_file():
        return None, False

    conns_map = _SCAN_ONCE_CONNS.get()
    if conns_map is not None:
        key = _scan_root_key(records_root, state_root)
        existing = conns_map.get(key)
        if existing is not None:
            existing_file = _db_file_path(existing)
            if existing_file is not None:
                with contextlib.suppress(OSError):
                    if os.path.realpath(str(existing_file)) == os.path.realpath(
                        str(db_path)
                    ):
                        return existing, False

    try:
        conn = sqlite3.connect(str(db_path), timeout=_SQLITE_CONNECT_TIMEOUT)
        conn.execute(f"PRAGMA busy_timeout={_SQLITE_BUSY_TIMEOUT_MS};")
    except (sqlite3.Error, OSError):
        return None, False
    try:
        row = conn.execute(
            "SELECT value FROM meta WHERE key = 'schema_hash'"
        ).fetchone()
    except sqlite3.Error:
        with contextlib.suppress(sqlite3.Error):
            conn.close()
        return None, False
    if row is None or row[0] != compute_schema_hash():
        with contextlib.suppress(sqlite3.Error):
            conn.close()
        return None, False
    return conn, True


def read_review_staleness_cache(
    rel_paths: Sequence[str],
    *,
    project_context: Any = None,
) -> Dict[str, Dict[str, Any]]:
    """Read cached ``review_staleness_cache`` rows for ``rel_paths`` from an existing ``index.db``.

    Short-circuits to ``{}`` when ``rel_paths`` is empty, chunks lookups at 500 parameters,
    never creates ``.aw/state/`` or ``index.db``, and fails open to ``{}`` on SQLite or
    read-only filesystem errors.
    """
    if not rel_paths:
        return {}
    unique_paths: Tuple[str, ...] = (
        (rel_paths,)
        if isinstance(rel_paths, str)
        else tuple(dict.fromkeys(p for p in rel_paths if p))
    )
    if not unique_paths:
        return {}

    conn, should_close = _open_existing_staleness_db(project_context)
    if conn is None:
        return {}
    try:
        out: Dict[str, Dict[str, Any]] = {}
        for idx in range(0, len(unique_paths), _SQLITE_IN_CHUNK_SIZE):
            chunk = unique_paths[idx : idx + _SQLITE_IN_CHUNK_SIZE]
            placeholders = ", ".join("?" for _ in chunk)
            rows = conn.execute(
                f"""SELECT rel_posix, head_sha, plan_mtime_ns, plan_size,
                           log_mtime_ns, log_size, reviewed_commit,
                           reasons_json, question_ids_json
                    FROM review_staleness_cache
                    WHERE rel_posix IN ({placeholders})""",
                chunk,
            ).fetchall()
            for r in rows:
                out[r[0]] = {
                    "rel_posix": r[0],
                    "head_sha": r[1],
                    "plan_mtime_ns": r[2],
                    "plan_size": r[3],
                    "log_mtime_ns": r[4],
                    "log_size": r[5],
                    "reviewed_commit": r[6],
                    "reasons_json": r[7],
                    "question_ids_json": r[8],
                }
        return out
    except (sqlite3.Error, OSError):
        return {}
    finally:
        if should_close:
            conn.close()


def write_review_staleness_cache(
    entries: Sequence[Mapping[str, Any]],
    *,
    project_context: Any = None,
) -> None:
    """Persist ``review_staleness_cache`` rows into an existing writable ``index.db``.

    Short-circuits immediately when ``entries`` is empty, never creates ``.aw/state/`` or
    ``index.db``, and silently no-ops on ``sqlite3.OperationalError`` or read-only filesystems.
    """
    if not entries:
        return
    conn, should_close = _open_existing_staleness_db(project_context)
    if conn is None:
        return
    try:
        rows_to_write = [
            (
                str(e["rel_posix"]),
                str(e["head_sha"]),
                int(e["plan_mtime_ns"]),
                int(e["plan_size"]),
                int(e["log_mtime_ns"]),
                int(e["log_size"]),
                e.get("reviewed_commit"),
                str(e["reasons_json"]),
                str(e["question_ids_json"]),
            )
            for e in entries
        ]
        with conn:
            conn.executemany(
                """INSERT OR REPLACE INTO review_staleness_cache (
                    rel_posix, head_sha, plan_mtime_ns, plan_size,
                    log_mtime_ns, log_size, reviewed_commit,
                    reasons_json, question_ids_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                rows_to_write,
            )
    except (sqlite3.Error, OSError):
        return
    finally:
        if should_close:
            conn.close()


def clear_review_staleness_cache_rows(*, project_context: Any = None) -> None:
    """Delete all rows from ``review_staleness_cache`` in an existing writable ``index.db``.

    Never creates ``.aw/state/`` or ``index.db``, and silently no-ops on SQLite or read-only
    filesystem errors.
    """
    conn, should_close = _open_existing_staleness_db(project_context)
    if conn is None:
        return
    try:
        with conn:
            conn.execute("DELETE FROM review_staleness_cache")
    except (sqlite3.Error, OSError):
        return
    finally:
        if should_close:
            conn.close()


def query_changed_paths(
    path: Optional[str] = None,
    *,
    id6: Optional[str] = None,
    project_context: Any = None,
) -> List[Dict[str, Any]]:
    """Query ``changed_paths`` from the SQLite cache, ordered by ``(id6, finalize_seq, path)``."""
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        where_clauses: List[str] = []
        params: List[Any] = []
        if path is not None:
            where_clauses.append("path = ?")
            params.append(path)
        if id6 is not None:
            where_clauses.append("id6 = ?")
            params.append(id6)
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        rows = conn.execute(
            f"SELECT id6, finalize_seq, path, change, from_path, in_scope, scope_reason "
            f"FROM changed_paths {where_sql} ORDER BY id6, finalize_seq, path",
            params,
        ).fetchall()
    finally:
        if should_close:
            conn.close()
    return [
        {
            "id6": r[0],
            "finalize_seq": r[1],
            "path": r[2],
            "change": r[3],
            "from_path": r[4],
            "in_scope": bool(r[5]),
            "scope_reason": r[6],
        }
        for r in rows
    ]


def query_plan_items(
    *,
    decision: Optional[str] = None,
    verifier_verdict: Optional[str] = None,
    item_kind: Optional[str] = None,
    id6: Optional[str] = None,
    source: Optional[str] = None,
    project_context: Any = None,
) -> List[Dict[str, Any]]:
    """Query ``plan_items`` from the SQLite cache, ordered by ``(id6, ordinal)``."""
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        where_clauses: List[str] = []
        params: List[Any] = []
        if decision is not None:
            where_clauses.append("decision = ?")
            params.append(decision)
        if verifier_verdict is not None:
            where_clauses.append("verifier_verdict = ?")
            params.append(verifier_verdict)
        if item_kind is not None:
            where_clauses.append("item_kind = ?")
            params.append(item_kind)
        if id6 is not None:
            where_clauses.append("id6 = ?")
            params.append(id6)
        if source is not None:
            where_clauses.append("source = ?")
            params.append(source)
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        rows = conn.execute(
            f"SELECT id6, item_id, item_kind, ordinal, validates, execution_state, "
            f"result, evidence_present, evidence_digest, verifier_verdict, "
            f"decided_by, decision, source, finalize_seq "
            f"FROM plan_items {where_sql} ORDER BY id6, ordinal",
            params,
        ).fetchall()
    finally:
        if should_close:
            conn.close()
    out: List[Dict[str, Any]] = []
    for r in rows:
        raw_validates = r[4]
        validates_decoded: Optional[List[str]]
        if raw_validates is None:
            validates_decoded = None
        else:
            try:
                parsed_v = json.loads(raw_validates)
                validates_decoded = parsed_v if isinstance(parsed_v, list) else None
            except ValueError:
                validates_decoded = None
        ev_present_val: Optional[bool] = None if r[7] is None else bool(r[7])
        out.append(
            {
                "id6": r[0],
                "item_id": r[1],
                "item_kind": r[2],
                "ordinal": r[3],
                "validates": validates_decoded,
                "execution_state": r[5],
                "result": r[6],
                "evidence_present": ev_present_val,
                "evidence_digest": r[8],
                "verifier_verdict": r[9],
                "decided_by": r[10],
                "decision": r[11],
                "source": r[12],
                "finalize_seq": r[13],
            }
        )
    return out


def query_turns(
    *,
    id6: Optional[str] = None,
    run_id: Optional[str] = None,
    turn_role: Optional[str] = None,
    host: Optional[str] = None,
    model: Optional[str] = None,
    project_context: Any = None,
) -> List[Dict[str, Any]]:
    """Query tracked ``turns`` rows from the SQLite cache, ordered by ``(id6, seq)``."""
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        where_clauses: List[str] = []
        params: List[Any] = []
        if id6 is not None:
            where_clauses.append("id6 = ?")
            params.append(id6)
        if run_id is not None:
            where_clauses.append("run_id = ?")
            params.append(run_id)
        if turn_role is not None:
            where_clauses.append("turn_role = ?")
            params.append(turn_role)
        if host is not None:
            where_clauses.append("host = ?")
            params.append(host)
        if model is not None:
            where_clauses.append("model = ?")
            params.append(model)
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        rows = conn.execute(
            f"SELECT id6, seq, run_id, item_position, attempt, turn_role, turn_index, "
            f"host, model, requested_model, variant, started_at, ended_at, wall_seconds, "
            f"step_count, tokens_input, tokens_output, tokens_cache_read, "
            f"tokens_cache_write, tokens_reasoning, tokens_total, cost_amount, "
            f"cost_currency, cost_source, price_rate_set, outcome, attribution_errors "
            f"FROM turns {where_sql} ORDER BY id6, seq",
            params,
        ).fetchall()
    finally:
        if should_close:
            conn.close()
    return [
        {
            "id6": r[0],
            "seq": r[1],
            "run_id": r[2],
            "item_position": r[3],
            "attempt": r[4],
            "turn_role": r[5],
            "turn_index": r[6],
            "host": r[7],
            "model": r[8],
            "requested_model": r[9],
            "variant": r[10],
            "started_at": r[11],
            "ended_at": r[12],
            "wall_seconds": r[13],
            "step_count": r[14],
            "tokens_input": r[15],
            "tokens_output": r[16],
            "tokens_cache_read": r[17],
            "tokens_cache_write": r[18],
            "tokens_reasoning": r[19],
            "tokens_total": r[20],
            "cost_amount": r[21],
            "cost_currency": r[22],
            "cost_source": r[23],
            "price_rate_set": r[24],
            "outcome": r[25],
            "attribution_errors": r[26],
        }
        for r in rows
    ]


def query_turn_items(
    *,
    id6: Optional[str] = None,
    item_id: Optional[str] = None,
    item_prefix: Optional[str] = None,
    turn_role: Optional[str] = None,
    project_context: Any = None,
) -> List[Dict[str, Any]]:
    """Query tracked ``turn_items`` rows from the SQLite cache, ordered by ``(id6, turn_seq, item_id)``."""
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        join_sql = (
            "JOIN turns t ON t.id6 = ti.id6 AND t.seq = ti.turn_seq"
            if turn_role is not None
            else ""
        )
        where_clauses: List[str] = []
        params: List[Any] = []
        if id6 is not None:
            where_clauses.append("ti.id6 = ?")
            params.append(id6)
        if item_id is not None:
            where_clauses.append("ti.item_id = ?")
            params.append(item_id)
        if item_prefix is not None:
            escaped_prefix = (
                item_prefix.replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            where_clauses.append("ti.item_id LIKE ? ESCAPE '\\'")
            params.append(f"{escaped_prefix}%")
        if turn_role is not None:
            where_clauses.append("t.turn_role = ?")
            params.append(turn_role)
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        rows = conn.execute(
            f"SELECT ti.id6, ti.turn_seq, ti.item_id, ti.step_count, "
            f"ti.tokens_input, ti.tokens_output, ti.tokens_cache_read, "
            f"ti.tokens_cache_write, ti.tokens_reasoning, ti.tokens_total, "
            f"ti.cost_amount, ti.cost_currency, ti.wall_seconds "
            f"FROM turn_items ti {join_sql} {where_sql} "
            f"ORDER BY ti.id6, ti.turn_seq, ti.item_id",
            params,
        ).fetchall()
    finally:
        if should_close:
            conn.close()
    return [
        {
            "id6": r[0],
            "turn_seq": r[1],
            "item_id": r[2],
            "step_count": r[3],
            "tokens_input": r[4],
            "tokens_output": r[5],
            "tokens_cache_read": r[6],
            "tokens_cache_write": r[7],
            "tokens_reasoning": r[8],
            "tokens_total": r[9],
            "cost_amount": r[10],
            "cost_currency": r[11],
            "wall_seconds": r[12],
        }
        for r in rows
    ]


def query_review_files(
    *,
    subject_id6: Optional[str] = None,
    path_contains: Optional[str] = None,
    project_context: Any = None,
) -> List[Dict[str, Any]]:
    """Read-only query over ``review_files`` with metadata-first ``review_kind`` resolution.

    Uses parameterized SQLite placeholders (``subject_id6 = ?``, ``INSTR(path, ?) > 0``),
    ordered by ``path``. Resolves each file's ``review_kind`` from logged ``op: "review"`` rows
    in ``reviews`` (``source_path = ''``, matched by ``(subject_id6, review_ref)``) first,
    returning ``"gate"`` if any matching logged event is ``"gate"`` and ``"refinement"`` if all
    matching logged events are ``"refinement"``, and falling back to :func:`review_kind_of_file`
    only when no matching logged event exists. Performs zero schema changes and writes nothing
    under ``.aw/state/`` when called inside ``ephemeral_if_uninitialized()``.
    """
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        where_clauses: List[str] = []
        params: List[Any] = []
        if subject_id6 is not None:
            where_clauses.append("subject_id6 = ?")
            params.append(subject_id6)
        if path_contains:
            where_clauses.append("INSTR(path, ?) > 0")
            params.append(str(path_contains))
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        rows = conn.execute(
            f"SELECT path, subject_id6, review_ref, round_count, parse_ok "
            f"FROM review_files {where_sql} ORDER BY path",
            params,
        ).fetchall()
        logged_by_key: Dict[Tuple[str, Optional[str]], List[str]] = {}
        if rows:
            rev_sql = (
                "SELECT DISTINCT subject_id6, review_ref, review_kind FROM reviews "
                "WHERE source_path = '' AND review_kind IS NOT NULL"
            )
            rev_params: List[Any] = []
            if subject_id6 is not None:
                rev_sql += " AND subject_id6 = ?"
                rev_params.append(subject_id6)
            elif path_contains:
                rev_sql += (
                    " AND subject_id6 IN "
                    "(SELECT subject_id6 FROM review_files WHERE INSTR(path, ?) > 0)"
                )
                rev_params.append(str(path_contains))
            for subj_id, rev_ref, rev_kind in conn.execute(
                rev_sql, rev_params
            ).fetchall():
                logged_by_key.setdefault((subj_id, rev_ref), []).append(rev_kind)
    finally:
        if should_close:
            conn.close()
    return [
        {
            "path": r[0],
            "subject_id6": r[1],
            "review_ref": r[2],
            "round_count": r[3],
            "parse_ok": bool(r[4]),
            "review_kind": _resolve_review_file_kind_from_events(
                logged_by_key.get((r[1], r[2])), r[0]
            ),
        }
        for r in rows
    ]


def query_review_file_paths(
    *,
    subject_id6: Optional[str] = None,
    path_contains: Optional[str] = None,
    project_context: Any = None,
) -> List[str]:
    """Read-only path-only query over ``review_files`` ordered by ``path``."""
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        where_clauses: List[str] = []
        params: List[Any] = []
        if subject_id6 is not None:
            where_clauses.append("subject_id6 = ?")
            params.append(subject_id6)
        if path_contains:
            where_clauses.append("INSTR(path, ?) > 0")
            params.append(str(path_contains))
        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        rows = conn.execute(
            f"SELECT path FROM review_files {where_sql} ORDER BY path",
            params,
        ).fetchall()
    finally:
        if should_close:
            conn.close()
    return [r[0] for r in rows]


_VALID_FILE_ROLES: FrozenSet[str] = frozenset(
    ("artifact", "walkthrough", "review", "log")
)


class RecordFileEntry(NamedTuple):
    """One path-keyed row from the SQLite ``files`` table preserving duplicate declared IDs."""

    path: str
    file_role: str
    declared_id6: Optional[str]


def query_record_files(
    *,
    project_context: Any = None,
    file_roles: Sequence[str] = ("artifact", "walkthrough"),
    force_freshness: bool = False,
) -> Tuple[RecordFileEntry, ...]:
    """Return every cached ``files`` row matching ``file_roles``, preserving multi-file ``id6`` collisions.

    Reads the path-keyed ``files`` table directly so two distinct files declaring the same ``id6``
    both appear in the result (unlike ``artifacts``, whose primary key is ``id6``). Validates
    ``file_roles`` against ``("artifact", "walkthrough", "review", "log")``, binds all SQL values
    with ``?``, and runs :func:`check_freshness` directly when ``force_freshness=True``.
    """
    if isinstance(file_roles, str):
        raise ValueError(
            f"file_roles must be a sequence of role names, not str: {file_roles!r}"
        )
    roles = tuple(dict.fromkeys(file_roles))
    if not roles:
        raise ValueError("file_roles must contain at least one valid role")
    unknown = [r for r in roles if r not in _VALID_FILE_ROLES]
    if unknown:
        raise ValueError(
            f"unknown file_roles {unknown!r}; expected a subset of {sorted(_VALID_FILE_ROLES)!r}"
        )
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        if force_freshness:
            check_freshness(
                conn,
                records_root,
                project_context=ctx,
                repo_root=scan_repo,
            )
            unidx_map = _SCAN_ONCE_UNINDEXED.get()
            if unidx_map is not None:
                unidx_map.pop(cache_key, None)
            fresh_set = _SCAN_ONCE_FRESH.get()
            if fresh_set is not None:
                fresh_set.add(cache_key)
        else:
            _maybe_check_freshness(
                conn,
                records_root,
                state_root,
                project_context=ctx,
                repo_root=scan_repo,
                cache_key=cache_key,
            )
        placeholders = ", ".join("?" for _ in roles)
        rows = conn.execute(
            f"SELECT path, file_role, declared_id6 FROM files "
            f"WHERE file_role IN ({placeholders}) ORDER BY path",
            roles,
        ).fetchall()
    finally:
        if should_close:
            conn.close()
    return tuple(
        RecordFileEntry(
            path=str(r[0]),
            file_role=str(r[1]),
            declared_id6=str(r[2]) if r[2] is not None else None,
        )
        for r in rows
        if r and r[0]
    )


def query_unindexed_record_files(
    *,
    project_context: Any = None,
) -> Tuple[str, ...]:
    """Return stored paths from ``files`` that lack a matching valid row in ``artifacts``.

    Detects unlogged artifacts, orphan/invalid artifacts (``valid = 0``), unlogged
    walkthroughs, and secondary claimants of an ``id6`` collision (where ``artifacts.id6``
    primary key holds only one claimant). Cached per root inside ``scan_once()`` and
    returns ``()`` on clean metadata-v2 repositories with zero directory walks and zero
    Markdown reads.
    """
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    unidx_map = _SCAN_ONCE_UNINDEXED.get()
    if unidx_map is not None and cache_key in unidx_map:
        return unidx_map[cache_key]
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        rows = conn.execute(
            """SELECT f.path
               FROM files f
               LEFT JOIN artifacts a
                 ON a.id6 = f.id6 AND a.path = f.path AND a.valid = 1
               WHERE f.file_role IN ('artifact', 'walkthrough')
                 AND a.id6 IS NULL
               ORDER BY f.path"""
        ).fetchall()
    finally:
        if should_close:
            conn.close()
    result = tuple(str(r[0]) for r in rows if r and r[0])
    if unidx_map is not None:
        unidx_map[cache_key] = result
    return result


def review_rows(
    subject_id6: str, *, project_context: Any = None
) -> List[Dict[str, Any]]:
    """Return one row per cached review file of ``subject_id6`` with metadata-first ``review_kind``.

    The read behind the ``->reviewed`` attestation (spec ``45xew-rij49`` Section 4.4 SR-601).
    Runs the freshness check first, then reads ``review_files`` and logged ``op: "review"`` rows
    from ``reviews`` (``source_path = ''``, matched by ``(subject_id6, review_ref)``). Resolves
    each file's ``review_kind`` from matching logged review events first (``"gate"`` if any
    matching event is ``"gate"``, else ``"refinement"`` if any is ``"refinement"``) and falls back
    to :func:`review_kind_of_file` only when no matching logged event exists.
    """
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    scan_repo = _scan_repo_root(ctx, records_root)
    cache_key = _scan_root_key(records_root, state_root)
    conn, should_close = _open_for_read(records_root, state_root, cache_key=cache_key)
    try:
        _maybe_check_freshness(
            conn,
            records_root,
            state_root,
            project_context=ctx,
            repo_root=scan_repo,
            cache_key=cache_key,
        )
        rows = conn.execute(
            "SELECT path, review_ref, parse_ok, round_count "
            "FROM review_files WHERE subject_id6 = ? ORDER BY path",
            (subject_id6,),
        ).fetchall()
        logged_by_ref: Dict[Optional[str], List[str]] = {}
        if rows:
            for rev_ref, rev_kind in conn.execute(
                "SELECT review_ref, review_kind FROM reviews "
                "WHERE subject_id6 = ? AND source_path = '' AND review_kind IS NOT NULL",
                (subject_id6,),
            ).fetchall():
                logged_by_ref.setdefault(rev_ref, []).append(rev_kind)
    finally:
        if should_close:
            conn.close()
    return [
        {
            "path": r[0],
            "parse_ok": bool(r[2]),
            "round_count": r[3],
            "review_kind": _resolve_review_file_kind_from_events(
                logged_by_ref.get(r[1]), r[0]
            ),
        }
        for r in rows
    ]


def _extract_review_file_ref(
    filename: str,
    subject_id: str,
    *,
    mirror: Optional[Dict[str, Any]] = None,
    bullets: Optional[Dict[str, str]] = None,
) -> Optional[str]:
    """Compute a review file's binding ``review_ref`` (spec ``45xew-rij49`` Section 4.1a K4)."""
    m_attr = _naming.parse_attributed(filename)
    filename_id = m_attr.id6 if m_attr else None
    if not filename_id:
        m_c = _naming.parse_clustered(filename)
        filename_id = m_c.group("id6") if m_c else None

    if mirror is not None:
        explicit_ref = str(mirror.get("ref") or "").strip()
        if explicit_ref:
            return explicit_ref
        if filename_id and filename_id != subject_id:
            return filename_id
        return None
    if filename_id and filename_id != subject_id:
        return filename_id
    if bullets is not None and "Ref" in bullets:
        return bullets["Ref"]
    return None


def _resolve_review_file_kind_from_events(
    logged_kinds: Optional[Iterable[str]],
    path: Union[str, Path],
) -> str:
    """Resolve ``review_kind`` from matching logged review events first, else :func:`review_kind_of_file`."""
    if logged_kinds is not None:
        has_refinement = False
        for kind in logged_kinds:
            norm = kind.strip().lower() if isinstance(kind, str) else ""
            if norm == "gate":
                return "gate"
            if norm == "refinement":
                has_refinement = True
        if has_refinement:
            return "refinement"
    return review_kind_of_file(path)


def review_kind_of_file(path: Union[str, Path]) -> str:
    """Classify a review file's fallback ``review_kind`` from explicit path markers only.

    Pure function with zero disk I/O used when no bound logged ``op: "review"`` event supplies
    ``review_kind``. Returns ``"refinement"`` only when ``path`` carries one of three explicit
    markers, and ``"gate"`` otherwise:

    1. A subdirectory strictly after the last ``"reviews"`` parent segment equals ``"refinement"``
       or ``"spec-refinement"`` (case-insensitive); ancestor directories above ``"reviews"`` are
       ignored.
    2. A dot-separated filename facet strictly between the first segment and the final ``"md"``
       segment equals ``"refinement"`` or ``"spec-refinement"`` (case-insensitive).
    3. The lowercased parsed filename slug (via ``parse_attributed``, then ``parse_clustered``,
       else the stem before the first ``"."``) equals ``"refinement"`` or ``"spec-refinement"``,
       starts with ``"spec-refinement-"``, or ends with ``"-spec-refinement"``.
    """
    p = str(path).replace("\\", "/")
    raw_parts = p.split("/")
    name = raw_parts[-1]
    parent_parts_lc = [seg.lower() for seg in raw_parts[:-1] if seg and seg != "."]

    last_reviews_idx = -1
    for idx, seg in enumerate(parent_parts_lc):
        if seg == "reviews":
            last_reviews_idx = idx
    if last_reviews_idx >= 0 and any(
        seg in ("refinement", "spec-refinement")
        for seg in parent_parts_lc[last_reviews_idx + 1 :]
    ):
        return "refinement"

    name_lc = name.lower()
    dot_segments = name_lc.split(".")
    if (
        len(dot_segments) >= 3
        and dot_segments[-1] == "md"
        and any(seg in ("refinement", "spec-refinement") for seg in dot_segments[1:-1])
    ):
        return "refinement"

    m_attr = _naming.parse_attributed(name_lc)
    if m_attr is not None:
        slug = m_attr.slug
    else:
        m_clust = _naming.parse_clustered(name_lc)
        if m_clust is not None:
            slug = m_clust.group("slug")
        else:
            slug = name_lc.split(".", 1)[0]

    if (
        slug in ("refinement", "spec-refinement")
        or slug.startswith("spec-refinement-")
        or slug.endswith("-spec-refinement")
    ):
        return "refinement"
    return "gate"


def review_kind_for_file(
    path: Union[str, Path],
    *,
    subject_id6: Optional[str] = None,
    records_root: Optional[Path] = None,
    review_ref: Optional[str] = None,
    review_text: Optional[str] = None,
) -> str:
    """Resolve a review file's ``review_kind`` from logged metadata events first, else explicit markers.

    When ``records_root`` is provided, ``subject_id6`` is a valid artifact id, and
    ``records_root/meta/<subject_id6>.jsonl`` exists, reads logged ``op: "review"`` events whose
    ``review_ref`` equals the file's binding ref (exact match including ``None == None``) and
    resolves via :func:`_resolve_review_file_kind_from_events`. Fails open to
    :func:`review_kind_of_file` when no metadata log exists, no matching event carries
    ``review_kind``, or the log cannot be read or decoded.
    """
    if (
        records_root is not None
        and subject_id6 is not None
        and _core.is_valid_artifact_id(subject_id6)
    ):
        log_path = Path(records_root) / "meta" / f"{subject_id6}.jsonl"
        try:
            has_log = log_path.is_file()
        except OSError:
            has_log = False
        if has_log:
            effective_ref: Optional[str] = review_ref
            if effective_ref is None:
                text = review_text
                if text is None:
                    try:
                        text = Path(path).read_text(encoding="utf-8")
                    except (OSError, UnicodeDecodeError):
                        text = None
                mirror: Optional[Dict[str, Any]] = None
                bullets: Optional[Dict[str, str]] = None
                if text is not None:
                    try:
                        mirror = parse_review_mirror(text)
                    except ValueError:
                        mirror = None
                    if mirror is None:
                        try:
                            bullets, _, _ = _parse_bullet_metadata(text)
                        except Exception:
                            bullets = None
                effective_ref = _extract_review_file_ref(
                    Path(path).name,
                    subject_id6,
                    mirror=mirror,
                    bullets=bullets,
                )

            try:
                raw_text = log_path.read_bytes().decode("utf-8").replace("\r\n", "\n")
                logged_kinds: List[str] = []
                for line in _split_lf_lines_keepends(raw_text):
                    if not line.strip():
                        continue
                    ev = decode_line(line)
                    if ev.get("op") != "review":
                        continue
                    if ev.get("review_ref") != effective_ref:
                        continue
                    kind = ev.get("review_kind")
                    if isinstance(kind, str) and kind:
                        logged_kinds.append(kind)
            except (OSError, UnicodeDecodeError, ValueError):
                return review_kind_of_file(path)

            return _resolve_review_file_kind_from_events(logged_kinds, path)

    return review_kind_of_file(path)


@dataclasses.dataclass
class ReadAtResult:
    kind: str  # ok, absent, invalid-revision, unversioned, corrupt
    state: Optional[State] = None
    error: Optional[str] = None
    history: List[Dict[str, Any]] = dataclasses.field(default_factory=list)


def _norm_git_rel_path(path: str) -> str:
    norm = path.strip().replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.lstrip("/")


def _index_stage_of(rev: str) -> Optional[str]:
    """Return index stage digit ('0'..'3') for ':<stage>:' revisions, else None."""
    if (
        len(rev) == 3
        and rev[0] == ":"
        and rev[2] == ":"
        and rev[1] in ("0", "1", "2", "3")
    ):
        return rev[1]
    return None


def _git_blob_sha(repo_dir: Path, rev: str, repo_rel_path: str) -> Optional[str]:
    """Return the git blob SHA for ``repo_rel_path`` at commit/tree ``rev`` or index stage ``:<stage>:``."""
    norm = _norm_git_rel_path(repo_rel_path)
    if not norm:
        return None
    stage = _index_stage_of(rev)
    if stage is not None:
        res = subprocess.run(
            ["git", "ls-files", "-s", "--", norm],
            cwd=repo_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode != 0 or not res.stdout.strip():
            return None
        for line in _split_lf_lines(res.stdout):
            meta_part, sep, path_part = line.partition("\t")
            if not sep or path_part.strip() != norm:
                continue
            cols = meta_part.split()
            if len(cols) >= 3 and cols[2] == stage:
                return cols[1]
        return None

    res = subprocess.run(
        ["git", "rev-parse", "--verify", f"{rev}:{norm}"],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        return None
    sha = res.stdout.strip()
    return sha or None


def _read_git_blob_bytes(repo_dir: Path, blob_sha: str) -> Optional[bytes]:
    """Read exact raw bytes of git object ``blob_sha`` via ``git cat-file -p``."""
    cat = subprocess.run(
        ["git", "cat-file", "-p", blob_sha],
        cwd=repo_dir,
        capture_output=True,
    )
    return cat.stdout if cat.returncode == 0 else None


def _read_git_blob(repo_dir: Path, blob_sha: str) -> Optional[str]:
    """Read strict UTF-8 text of git object ``blob_sha`` via ``git cat-file -p``.

    Returns ``None`` when the object cannot be read or contains invalid UTF-8 bytes so
    ``read_at`` / ``read_path_at`` fail closed as ``corrupt`` without caching a valid row.
    """
    raw = _read_git_blob_bytes(repo_dir, blob_sha)
    if raw is None:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _cache_rev_write(
    conn: sqlite3.Connection, sql: str, params: Tuple[Any, ...]
) -> None:
    """Commit a single revision-cache row, tolerating transient SQLite lock contention."""
    try:
        with conn:
            conn.execute(sql, params)
    except sqlite3.OperationalError as exc:
        if not _is_sqlite_lock_error(exc):
            raise


def _records_rel_prefix(records_root: Path, repo_dir: Path) -> str:
    """Return ``records_root`` relative to ``repo_dir`` in POSIX form, or ``""``."""
    try:
        rel = str(records_root.resolve().relative_to(repo_dir.resolve())).replace(
            "\\", "/"
        )
        return "" if rel == "." else rel
    except Exception:
        return ""


def _peek_log_type(repo_dir: Path, log_blob_sha: str) -> Optional[str]:
    """Return the declared ``fields.type`` from the first non-empty event of a log blob."""
    raw_log = _read_git_blob(repo_dir, log_blob_sha)
    if not raw_log:
        return None
    for raw_ln in _split_lf_lines_keepends(raw_log.replace("\r\n", "\n")):
        if raw_ln.strip():
            with contextlib.suppress(Exception):
                ev = decode_line(raw_ln)
                cand_type = (ev.get("fields") or {}).get("type")
                if cand_type in SUPPORTED_TYPES:
                    return str(cand_type)
            break
    return None


def resolve_mirror_at(
    rel_path: str,
    rev: str,
    *,
    project_context: Any = None,
) -> Tuple[Optional[str], Optional[str], bool]:
    """Return ``(declared_id6, status, exists_at_rev)`` for ``rel_path`` at commit ``rev`` or ``:0:``.

    Uses the git blob SHA keyed against ``rev_mirrors``, validates v2 mirrors strictly before
    caching whenever ``meta/<declared>.jsonl`` exists at ``rev``, and falls back to best-effort
    ``read_text`` (without caching) when a v2 mirror fails strict parsing.
    """
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    repo_dir = _proj_ctx.record_git_root(records_root)
    if repo_dir is None:
        return None, None, False

    if _index_stage_of(rev) is None:
        chk = subprocess.run(
            ["git", "rev-parse", "--verify", f"{rev}^{{tree}}"],
            cwd=repo_dir,
            capture_output=True,
            text=True,
        )
        if chk.returncode != 0:
            return None, None, False

    blob_sha = _git_blob_sha(repo_dir, rev, rel_path)
    if blob_sha is None:
        return None, None, False

    rel_repo = _records_rel_prefix(records_root, repo_dir)
    conn, should_close = _open_for_read(records_root, state_root)
    try:
        cached = conn.execute(
            "SELECT id6, status FROM rev_mirrors WHERE md_blob_sha = ?",
            (blob_sha,),
        ).fetchone()
        if cached is not None:
            cid = (
                cached[0]
                if (cached[0] and _core.is_valid_artifact_id(cached[0]))
                else None
            )
            return cid, cached[1], True

        text = _read_git_blob(repo_dir, blob_sha)
        if text is None:
            return None, None, False

        inferred_type = _infer_record_type_from_rel_path(rel_path, rel_records=rel_repo)
        first_line = _first_lf_line(text.lstrip("\ufeff")).strip(" \t")
        if inferred_type is None and _MANAGED_PROMPT_COMMENT_RE.match(first_line):
            inferred_type = "prompt"
        art_type = inferred_type or "ipd"

        rt = read_text(text, record_type=art_type)
        fallback_id = (
            rt.id6 if (rt.id6 and _core.is_valid_artifact_id(rt.id6)) else None
        )
        cand_id = fallback_id or read_mirror_id6(text)

        if cand_id is not None:
            rel_log = (
                f"meta/{cand_id}.jsonl"
                if not rel_repo
                else f"{rel_repo}/meta/{cand_id}.jsonl"
            )
            log_blob_sha = _git_blob_sha(repo_dir, rev, rel_log)
            if log_blob_sha is not None:
                eff_type = (
                    inferred_type or _peek_log_type(repo_dir, log_blob_sha) or "ipd"
                )
                try:
                    strict_id, strict_status = _parse_v2_mirror(text, eff_type)
                except ValueError:
                    fb = (
                        rt
                        if eff_type == art_type
                        else read_text(text, record_type=eff_type)
                    )
                    fb_id = (
                        fb.id6
                        if (fb.id6 and _core.is_valid_artifact_id(fb.id6))
                        else None
                    )
                    return fb_id, fb.status, True
                _cache_rev_write(
                    conn,
                    "INSERT OR REPLACE INTO rev_mirrors VALUES (?, ?, ?)",
                    (blob_sha, strict_id, strict_status),
                )
                return strict_id, strict_status, True

        mirror_status = rt.status or (
            rt.legacy_raw_status.strip().split()[0].lower()
            if rt.legacy_raw_status and rt.legacy_raw_status.strip()
            else None
        )
        if fallback_id is not None:
            _cache_rev_write(
                conn,
                "INSERT OR REPLACE INTO rev_mirrors VALUES (?, ?, ?)",
                (blob_sha, fallback_id, mirror_status),
            )
        return fallback_id, mirror_status, True
    finally:
        if should_close:
            conn.close()


def resolve_id_at(
    rel_path: str,
    rev: str,
    *,
    project_context: Any = None,
) -> Optional[str]:
    """Resolve the declared ``id6`` of ``rel_path`` inside commit ``rev`` or staged index ``:0:``."""
    declared, _status, _exists = resolve_mirror_at(
        rel_path, rev, project_context=project_context
    )
    return declared


def _mirror_id6_at_blob(
    conn: sqlite3.Connection,
    repo_dir: Path,
    rev: str,
    md_file_path: str,
    *,
    rel_records: str = "",
) -> Optional[str]:
    """The ``id`` the in-file mirror of ``md_file_path`` declares at ``rev`` (cached in
    ``rev_mirrors``), or ``None`` when the path is absent there or carries no valid mirror."""
    md_blob_sha = _git_blob_sha(repo_dir, rev, md_file_path)
    if md_blob_sha is None:
        return None
    cached = conn.execute(
        "SELECT id6 FROM rev_mirrors WHERE md_blob_sha = ?", (md_blob_sha,)
    ).fetchone()
    if cached and cached[0]:
        return str(cached[0])
    blob_text = _read_git_blob(repo_dir, md_blob_sha)
    if blob_text is None:
        return None
    declared = read_mirror_id6(blob_text)
    if declared is None:
        return None
    inferred_type = _infer_record_type_from_rel_path(
        md_file_path, rel_records=rel_records
    )
    first_line = _first_lf_line(blob_text.lstrip("\ufeff")).strip(" \t")
    if inferred_type is None and _MANAGED_PROMPT_COMMENT_RE.match(first_line):
        inferred_type = "prompt"
    rec_prefix = _norm_git_rel_path(rel_records) if rel_records else ""
    rel_log = (
        f"meta/{declared}.jsonl"
        if not rec_prefix or rec_prefix == "."
        else f"{rec_prefix}/meta/{declared}.jsonl"
    )
    log_blob_sha = _git_blob_sha(repo_dir, rev, rel_log)
    if log_blob_sha is not None:
        eff_type = inferred_type or _peek_log_type(repo_dir, log_blob_sha) or "ipd"
        try:
            strict_id, strict_status = _parse_v2_mirror(blob_text, eff_type)
        except ValueError:
            return declared
        if strict_id == declared:
            _cache_rev_write(
                conn,
                "INSERT OR REPLACE INTO rev_mirrors VALUES (?, ?, ?)",
                (md_blob_sha, strict_id, strict_status),
            )
        return declared
    art_type = inferred_type or "ipd"
    rt = read_text(blob_text, record_type=art_type)
    _cache_rev_write(
        conn,
        "INSERT OR REPLACE INTO rev_mirrors VALUES (?, ?, ?)",
        (md_blob_sha, declared, rt.status),
    )
    return declared


def read_path_at(
    rel_path: str,
    rev: str,
    *,
    project_context: Any = None,
) -> ReadAtResult:
    """Read metadata state for a path at ``rev`` (``:0:`` or commit) when no valid id6 is declared."""
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    _require_schema(ctx, records_root)

    repo_dir = _proj_ctx.record_git_root(records_root)
    if repo_dir is None:
        return ReadAtResult(
            kind="unversioned", error="unversioned placement: no git repository found"
        )

    stage = _index_stage_of(rev)
    if stage is None:
        res = subprocess.run(
            ["git", "rev-parse", "--verify", f"{rev}^{{tree}}"],
            cwd=repo_dir,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            return ReadAtResult(
                kind="invalid-revision", error=f"invalid revision {rev!r}"
            )

    rel_repo = _records_rel_prefix(records_root, repo_dir)
    conn, should_close = _open_for_read(records_root, state_root)
    try:
        norm = _norm_git_rel_path(rel_path)
        declared = _mirror_id6_at_blob(conn, repo_dir, rev, norm, rel_records=rel_repo)
    finally:
        if should_close:
            conn.close()
    if declared is None:
        return ReadAtResult(
            kind="absent", error=f"path {rel_path!r} not found in revision {rev}"
        )
    return read_at(declared, rev, project_context=ctx, path_hint=rel_path)


def _stored_path_to_repo_rel(stored_path: str, rel_repo: str) -> str:
    """Convert a log's stored ``path`` (records-relative or ``@repo/...``) to a repo-relative POSIX path."""
    sp = str(stored_path).strip()
    if sp.startswith("@repo/"):
        return _norm_git_rel_path(sp[len("@repo/") :])
    rec_prefix = "" if not rel_repo or rel_repo == "." else f"{rel_repo}/"
    return _norm_git_rel_path(rec_prefix + sp)


def _lookup_mirror_blob_sha(repo_dir: Path, rev: str, md_rel: str) -> Optional[str]:
    """Look up ``md_rel``'s blob SHA at ``rev``, falling back to ``:0:`` for merge-stage revisions."""
    sha = _git_blob_sha(repo_dir, rev, md_rel)
    if sha is None and _index_stage_of(rev) in ("1", "2", "3"):
        sha = _git_blob_sha(repo_dir, ":0:", md_rel)
    return sha


def _read_log_state_at(
    id6: str,
    rev: str,
    *,
    project_context: Any = None,
    path_hint: Optional[str] = None,
    _conn: Optional[sqlite3.Connection] = None,
    _persist: bool = True,
    _meta_out: Optional[Dict[str, Any]] = None,
) -> ReadAtResult:
    """Read and replay only ``meta/<id6>.jsonl`` at git revision ``rev`` (no ``.md`` mirror)."""
    del path_hint  # accepted for signature parity with read_at
    validate_id6(id6)
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    _require_schema(ctx, records_root)

    repo_dir = _proj_ctx.record_git_root(records_root)
    if repo_dir is None:
        return ReadAtResult(
            kind="unversioned", error="unversioned placement: no git repository found"
        )

    stage = _index_stage_of(rev)
    is_index = stage is not None
    if _conn is None:
        conn, should_close = _open_for_read(records_root, state_root)
    else:
        conn, should_close = _conn, False
    try:
        # Verify tree-ish revision exists (index stages `:0:`..`:3:` are valid even with unborn HEAD)
        if not is_index:
            res = subprocess.run(
                ["git", "rev-parse", "--verify", f"{rev}^{{tree}}"],
                cwd=repo_dir,
                capture_output=True,
                text=True,
            )
            if res.returncode != 0:
                return ReadAtResult(
                    kind="invalid-revision", error=f"invalid revision {rev!r}"
                )

        rel_repo = _records_rel_prefix(records_root, repo_dir)
        log_path = f"meta/{id6}.jsonl"
        rel_log = log_path if not rel_repo else f"{rel_repo}/{log_path}"

        log_blob_sha = _git_blob_sha(repo_dir, rev, rel_log)
        if log_blob_sha:
            cached = conn.execute(
                "SELECT id6, status, last_seq, state_json FROM rev_log_states WHERE log_blob_sha = ?",
                (log_blob_sha,),
            ).fetchone()
            if cached:
                s_dict = json.loads(cached[3])
                s_dict["mirror_status"] = None
                st = State(**s_dict)
                hist_events: List[Dict[str, Any]] = []
                raw_log = _read_git_blob(repo_dir, log_blob_sha)
                if raw_log is not None:
                    for raw_ln in _split_lf_lines_keepends(
                        raw_log.replace("\r\n", "\n")
                    ):
                        if raw_ln.strip():
                            with contextlib.suppress(Exception):
                                hist_events.append(decode_line(raw_ln))
                if _meta_out is not None:
                    _meta_out.update(
                        {
                            "repo_dir": repo_dir,
                            "rel_repo": rel_repo,
                            "log_blob_sha": log_blob_sha,
                            "log_was_cached": True,
                        }
                    )
                return ReadAtResult(kind="ok", state=st, history=hist_events)

            raw_log = _read_git_blob(repo_dir, log_blob_sha)
            if raw_log is None:
                return ReadAtResult(
                    kind="corrupt", error=f"cannot read git blob {log_blob_sha}"
                )

            try:
                lines = _split_lf_lines_keepends(raw_log.replace("\r\n", "\n"))
                decoded_events = [decode_line(ln) for ln in lines if ln.strip()]
                art_type = "ipd"
                if decoded_events:
                    cand_type = (decoded_events[0].get("fields") or {}).get("type")
                    if cand_type in SUPPORTED_TYPES:
                        art_type = cand_type
                state, _, _, _ = replay(id6, art_type, lines, records_root=records_root)
                state.mirror_status = None
                if _persist:
                    _cache_rev_write(
                        conn,
                        "INSERT OR REPLACE INTO rev_log_states VALUES (?, ?, ?, ?, ?)",
                        (
                            log_blob_sha,
                            id6,
                            state.status,
                            state.last_seq,
                            json.dumps(dataclasses.asdict(state)),
                        ),
                    )
                if _meta_out is not None:
                    _meta_out.update(
                        {
                            "repo_dir": repo_dir,
                            "rel_repo": rel_repo,
                            "log_blob_sha": log_blob_sha,
                            "log_was_cached": False,
                        }
                    )
                return ReadAtResult(kind="ok", state=state, history=decoded_events)
            except Exception as exc:
                return ReadAtResult(kind="corrupt", error=str(exc))

        # Post-cutover (spec 4.4): a record is its log. With no `meta/<id6>.jsonl` at the
        # revision the record is absent there; the bullet-format reader lives in migration 0001.
        return ReadAtResult(
            kind="absent", error=f"record {id6} not found in revision {rev}"
        )
    finally:
        if should_close:
            conn.close()


def read_at(
    id6: str,
    rev: str,
    *,
    project_context: Any = None,
    path_hint: Optional[str] = None,
) -> ReadAtResult:
    """Read metadata state at a git revision (``:0:`` staged index, HEAD, SHA, branch, etc.).

    Replays ``meta/<id6>.jsonl`` via ``_read_log_state_at``, resolves and validates the
    ``.md`` mirror blob at ``rev``, caches validated misses, and joins ``rev_log_states``
    with ``rev_mirrors`` onto ``State.mirror_status`` (spec ``45xew-rij49`` 4.4, 4.5a, AC-33).
    """
    validate_id6(id6)
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)
    _require_schema(ctx, records_root)

    repo_dir = _proj_ctx.record_git_root(records_root)
    if repo_dir is None:
        return ReadAtResult(
            kind="unversioned", error="unversioned placement: no git repository found"
        )

    conn, should_close = _open_for_read(records_root, state_root)
    try:
        log_meta: Dict[str, Any] = {}
        log_res = _read_log_state_at(
            id6,
            rev,
            project_context=ctx,
            path_hint=path_hint,
            _conn=conn,
            _persist=False,
            _meta_out=log_meta,
        )
        if log_res.kind != "ok" or log_res.state is None:
            return log_res

        state = log_res.state
        rel_repo = str(log_meta.get("rel_repo", ""))
        log_blob_sha = str(log_meta["log_blob_sha"])
        log_was_cached = bool(log_meta.get("log_was_cached", False))

        md_rel: Optional[str] = (
            _stored_path_to_repo_rel(state.path, rel_repo) if state.path else None
        )
        md_blob_sha: Optional[str] = (
            _lookup_mirror_blob_sha(repo_dir, rev, md_rel) if md_rel else None
        )
        if md_blob_sha is None and path_hint:
            hint_stripped = path_hint.strip()
            hint_direct = (
                _norm_git_rel_path(hint_stripped[len("@repo/") :])
                if hint_stripped.startswith("@repo/")
                else _norm_git_rel_path(hint_stripped)
            )
            if hint_direct:
                md_blob_sha = _lookup_mirror_blob_sha(repo_dir, rev, hint_direct)
            if (
                md_blob_sha is None
                and rel_repo
                and hint_direct
                and not hint_direct.startswith(f"{rel_repo}/")
            ):
                md_blob_sha = _lookup_mirror_blob_sha(
                    repo_dir, rev, f"{rel_repo}/{hint_direct}"
                )

        if md_blob_sha is None:
            return ReadAtResult(
                kind="corrupt",
                error=(
                    f"mirror-missing: no .md mirror blob for {id6} at {rev} "
                    f"(path={md_rel or path_hint!r})"
                ),
            )

        cached_mirror = conn.execute(
            "SELECT id6, status FROM rev_mirrors WHERE md_blob_sha = ?",
            (md_blob_sha,),
        ).fetchone()
        if cached_mirror is not None:
            mirror_id = str(cached_mirror[0] or "")
            mirror_status = cached_mirror[1]
            mirror_was_cached = True
        else:
            mirror_was_cached = False
            md_text = _read_git_blob(repo_dir, md_blob_sha)
            if md_text is None:
                return ReadAtResult(
                    kind="corrupt",
                    error=f"mirror-invalid: cannot read git blob {md_blob_sha} for {id6} at {rev}",
                )
            try:
                mirror_id, mirror_status = _parse_v2_mirror(md_text, state.type)
            except ValueError as exc:
                return ReadAtResult(kind="corrupt", error=f"mirror-invalid: {exc}")

        if mirror_id != id6:
            return ReadAtResult(
                kind="corrupt",
                error=(
                    f"mirror-id-mismatch: mirror declares id {mirror_id!r}, "
                    f"expected {id6!r}"
                ),
            )

        if not log_was_cached:
            state.mirror_status = None
            _cache_rev_write(
                conn,
                "INSERT OR REPLACE INTO rev_log_states VALUES (?, ?, ?, ?, ?)",
                (
                    log_blob_sha,
                    id6,
                    state.status,
                    state.last_seq,
                    json.dumps(dataclasses.asdict(state)),
                ),
            )
        if not mirror_was_cached:
            _cache_rev_write(
                conn,
                "INSERT OR REPLACE INTO rev_mirrors VALUES (?, ?, ?)",
                (md_blob_sha, mirror_id, mirror_status),
            )

        joined = conn.execute(
            "SELECT l.state_json, m.status "
            "FROM rev_log_states l JOIN rev_mirrors m ON l.id6 = m.id6 "
            "WHERE l.log_blob_sha = ? AND m.md_blob_sha = ?",
            (log_blob_sha, md_blob_sha),
        ).fetchone()
        if joined is not None:
            s_dict = json.loads(joined[0])
            s_dict["mirror_status"] = joined[1]
            joined_state = State(**s_dict)
        else:
            joined_state = dataclasses.replace(state, mirror_status=mirror_status)
        return ReadAtResult(kind="ok", state=joined_state, history=log_res.history)
    finally:
        if should_close:
            conn.close()


def check_staged_log_append(
    id6: str,
    *,
    project_context: Any = None,
) -> List[str]:
    """Validate that a staged ``meta/<id6>.jsonl`` change only appends valid whole event lines.

    Reads the HEAD and staged (``:0:``) log blobs through ``read_at``'s blob path and the
    ``artifact_meta`` loader so no caller outside ``artifact_meta`` opens log bytes (spec
    ``45xew-rij49`` 4.3, 4.8).

    Returns a list of teaching refusal messages naming the log path; an empty list means
    the staged log change is acceptable (or no staged log change exists for ``id6``).
    """
    validate_id6(id6)
    ctx, records_root, _ = _resolve_ctx_and_roots(project_context)
    _require_schema(ctx, records_root)

    repo_dir = _proj_ctx.record_git_root(records_root)
    if repo_dir is None:
        return [
            f"meta/{id6}.jsonl: unversioned placement (no git repository found); "
            "cannot validate staged append rules."
        ]

    try:
        rel_repo = str(records_root.resolve().relative_to(repo_dir.resolve())).replace(
            "\\", "/"
        )
    except Exception:
        rel_repo = ""
    log_path = f"meta/{id6}.jsonl"
    rel_log = log_path if not rel_repo or rel_repo == "." else f"{rel_repo}/{log_path}"

    head_blob_sha = _git_blob_sha(repo_dir, "HEAD", rel_log)
    staged_blob_sha = _git_blob_sha(repo_dir, ":0:", rel_log)

    if head_blob_sha is None and staged_blob_sha is None:
        return []

    if head_blob_sha is not None and staged_blob_sha is None:
        return [
            f"{rel_log}: staged commit deletes an existing metadata event log; "
            "metadata event logs are append-only. Restore the HEAD log with "
            f"`git checkout HEAD -- {rel_log}` and record changes through aw tools."
        ]

    if head_blob_sha is not None and staged_blob_sha == head_blob_sha:
        return []

    assert staged_blob_sha is not None
    staged_bytes = _read_git_blob_bytes(repo_dir, staged_blob_sha)
    if staged_bytes is None:
        return [f"{rel_log}: cannot read staged git blob {staged_blob_sha}."]

    try:
        staged_text = staged_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return [
            f"{rel_log}: staged metadata event log is not valid UTF-8 ({exc}); "
            "append valid canonical JSONL events through aw tools."
        ]

    if head_blob_sha is not None:
        head_bytes = _read_git_blob_bytes(repo_dir, head_blob_sha)
        if head_bytes is None:
            return [f"{rel_log}: cannot read HEAD git blob {head_blob_sha}."]

        if not staged_bytes.startswith(head_bytes):
            head_lines = _split_lf_bytes_keepends(head_bytes)
            staged_lines = _split_lf_bytes_keepends(staged_bytes)
            first_diff = 0
            while (
                first_diff < len(head_lines)
                and first_diff < len(staged_lines)
                and head_lines[first_diff] == staged_lines[first_diff]
            ):
                first_diff += 1
            if len(staged_lines) < len(head_lines) and (
                staged_lines == head_lines[: len(staged_lines)]
                or all(ln in head_lines for ln in staged_lines)
            ):
                return [
                    f"{rel_log}: staged log deleted line(s) from HEAD "
                    f"(HEAD has {len(head_lines)} line(s), staged has {len(staged_lines)}); "
                    "metadata event logs are append-only. Restore the HEAD lines unchanged "
                    "and append new events through aw tools instead of editing the log by hand."
                ]
            if first_diff < len(head_lines):
                return [
                    f"{rel_log}: staged log rewrote earlier line {first_diff + 1} "
                    "(staged bytes do not preserve the HEAD prefix verbatim); "
                    "metadata event logs are append-only. Restore the HEAD bytes unchanged "
                    "and append new events through aw tools instead of editing the log by hand."
                ]
            return [
                f"{rel_log}: staged bytes do not preserve the HEAD log prefix verbatim; "
                "metadata event logs are append-only. Restore HEAD and append new events "
                "through aw tools."
            ]

        if head_bytes and not head_bytes.endswith(b"\n"):
            return [
                f"{rel_log}: HEAD log does not end with LF, so staged bytes cannot append "
                "whole new lines; repair the log before appending."
            ]

        appended_bytes = staged_bytes[len(head_bytes) :]
        if not appended_bytes.endswith(b"\n"):
            return [
                f"{rel_log}: appended line in staged log does not end with LF "
                "(whole new lines only); append canonical JSONL events through aw tools."
            ]

        appended_text = appended_bytes.decode("utf-8")
        appended_lines = _split_lf_lines_keepends(appended_text)
        appended_events: List[Dict[str, Any]] = []
        for offset, raw_ln in enumerate(appended_lines, start=1):
            try:
                ev = decode_line(raw_ln)
            except Exception as exc:
                return [
                    f"{rel_log}: invalid appended event at new line {offset} ({exc}); "
                    "append valid canonical JSONL events through aw tools."
                ]
            appended_events.append(ev)

        head_res = _read_log_state_at(id6, "HEAD", project_context=ctx)
        if head_res.kind == "ok" and head_res.state is not None:
            expected_seq = head_res.state.last_seq + 1
            for offset, ev in enumerate(appended_events, start=1):
                ev_seq = ev.get("seq")
                if isinstance(ev_seq, bool) or ev_seq != expected_seq:
                    return [
                        f"{rel_log}: appended event at new line {offset} has seq {ev_seq!r}, "
                        f"expected consecutive seq {expected_seq} after HEAD seq "
                        f"{head_res.state.last_seq}; append events with consecutive seq "
                        "numbers through aw tools."
                    ]
                expected_seq += 1
            if appended_events and appended_events[0].get("append") != appended_events[
                0
            ].get("seq"):
                first_app = appended_events[0]
                return [
                    f"{rel_log}: first appended event at seq {first_app.get('seq')!r} "
                    f"has append {first_app.get('append')!r} (a new staged write must start "
                    "a fresh append run with append == seq); append events through aw tools."
                ]
    else:
        if not staged_bytes:
            return [
                f"{rel_log}: new metadata event log is empty; a new log must start with "
                "a `create` event (seq 1) or a `checkpoint` event (seq 0)."
            ]
        if not staged_bytes.endswith(b"\n"):
            return [
                f"{rel_log}: new staged log does not end with LF (whole canonical JSONL "
                "lines only); create metadata event logs through aw tools."
            ]
        staged_lines = _split_lf_lines_keepends(staged_text)
        try:
            first_ev = decode_line(staged_lines[0])
        except Exception as exc:
            return [
                f"{rel_log}: invalid first event in new log ({exc}); a new log must start "
                "with a `create` event (seq 1) or a `checkpoint` event (seq 0)."
            ]
        first_op = first_ev.get("op")
        first_seq = first_ev.get("seq")
        if not (
            (
                first_op == "create"
                and not isinstance(first_seq, bool)
                and first_seq == 1
            )
            or (
                first_op == "checkpoint"
                and not isinstance(first_seq, bool)
                and first_seq == 0
            )
        ):
            return [
                f"{rel_log}: bad first event in new log (got op={first_op!r}, "
                f"seq={first_seq!r}); a new metadata event log must start with `create` "
                "at seq 1 or `checkpoint` at seq 0."
            ]
        expected_seq = first_seq
        for line_no, raw_ln in enumerate(staged_lines, start=1):
            try:
                ev = decode_line(raw_ln)
            except Exception as exc:
                return [
                    f"{rel_log}: invalid event at line {line_no} ({exc}); "
                    "write valid canonical JSONL events through aw tools."
                ]
            ev_seq = ev.get("seq")
            if isinstance(ev_seq, bool) or ev_seq != expected_seq:
                return [
                    f"{rel_log}: event at line {line_no} has seq {ev_seq!r}, "
                    f"expected consecutive seq {expected_seq}; events in a staged log "
                    "must have consecutive seq numbers."
                ]
            expected_seq += 1

    staged_res = _read_log_state_at(id6, ":0:", project_context=ctx)
    if staged_res.kind != "ok":
        detail = staged_res.error or f"staged log validation failed ({staged_res.kind})"
        return [
            f"{rel_log}: loader refused staged log ({detail}); "
            "append only valid events with consecutive seq and valid append values through aw tools."
        ]
    if staged_res.state is None or staged_res.state.id6 != id6:
        declared = staged_res.state.id6 if staged_res.state is not None else None
        return [
            f"{rel_log}: loader refused staged log (identity-changed: declared id "
            f"{declared!r} != {id6!r}); append only valid events for `{id6}` through aw tools."
        ]
    return []


# --------------------------------------------------------------------------------------
# 12. Write Path, Journal & Repair (E-15, E-16, 4.3, 4.7)
# --------------------------------------------------------------------------------------


def _atomic_replace_fsync(path: Path, content: str, *, fsync: bool = True) -> None:
    """Write content to temporary file in path.parent, optionally fsync, and replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.parent / f".tmp-{path.name}-{os.getpid()}"
    with open(temp_path, "wb") as f:
        f.write(content.encode("utf-8"))
        f.flush()
        if fsync:
            os.fsync(f.fileno())
    os.replace(temp_path, path)


def _journal_dir(state_root: Path) -> Path:
    d = state_root / "operation_journal"
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclasses.dataclass
class WritePreview:
    """What a write WOULD do: the rendered text, its destination and whether anything changes."""

    text: str
    destination: Path
    source: Path
    changed: bool
    events: List[Dict[str, Any]]
    #: The replayed post-write :class:`State` of a dry run (fields included), for judges that read
    #: field values: after the cutover the file carries only the in-file mirror.
    state: Any = None


#: `status_set` plural record types -> registry types (only unmapped `other` has no registry
#: entry; it is written without field validation, exactly as the setter wrote it before).
_LEGACY_PLURAL_TO_TYPE: Dict[str, str] = {
    "plans": "ipd",
    "specs": "spec",
    "backlog": "backlog",
    "research": "research",
    "releases": "release",
    "prompts": "prompt",
    "walkthroughs": "walkthrough",
    "roadmaps": "roadmap",
}

_TYPE_TO_PLURAL: Dict[str, str] = {v: k for k, v in _LEGACY_PLURAL_TO_TYPE.items()}

_YAML_FENCE_OPEN_RE = re.compile(r"\A---[ \t]*\r?\n")

_METADATA_END_RE = re.compile(r"(?m)^#{2,}\s")


def metadata_region(text: str) -> str:
    """Return the leading METADATA REGION of a record: where it DECLARES its own identity."""

    if not text:
        return text or ""
    m_open = _YAML_FENCE_OPEN_RE.match(text)
    if m_open is not None:
        pos = m_open.end()
        for line in _split_lf_lines_keepends(text[pos:]):
            stripped = _strip_lf_eol(line)
            pos += len(line)
            if stripped.rstrip(" \t") == "---":
                return text[: pos - (len(line) - len(stripped))]
        return text  # fence unterminated within the input -> the region continues
    m_end = _METADATA_END_RE.search(text)
    if m_end is None:
        return text  # no `##` in the input -> the region continues (the common 25-record case)
    return text[: m_end.start()]


def _normalize_legacy_types(
    record_type: Optional[str],
    target_path: Optional[Path] = None,
    records_root: Optional[Path] = None,
) -> Tuple[Optional[str], str]:
    """Map a singular or plural record type (or target path) to `(registry_type, plural_dir)`."""
    if record_type:
        if record_type in _LEGACY_PLURAL_TO_TYPE:
            return _LEGACY_PLURAL_TO_TYPE[record_type], record_type
        if record_type in _TYPE_TO_PLURAL:
            return record_type, _TYPE_TO_PLURAL[record_type]
        return record_type, record_type
    if target_path is not None:
        if records_root is not None:
            with contextlib.suppress(ValueError):
                rel_parts = (
                    target_path.resolve().relative_to(records_root.resolve()).parts
                )
                if rel_parts and rel_parts[0] in _LEGACY_PLURAL_TO_TYPE:
                    plural = rel_parts[0]
                    return _LEGACY_PLURAL_TO_TYPE[plural], plural
        name = target_path.name
        suffix_map = (
            (".ipd.md", "plans"),
            (".spec.md", "specs"),
            (".backlog.md", "backlog"),
            (".release.md", "releases"),
            (".prompt.md", "prompts"),
            (".walkthrough.md", "walkthroughs"),
            (".roadmap.md", "roadmaps"),
        )
        for suf, plural in suffix_map:
            if name.endswith(suf):
                return _LEGACY_PLURAL_TO_TYPE[plural], plural
        if "research" in target_path.parts or name.endswith(
            (".research-report.md", ".research-prompt.md", ".findings.md", ".survey.md")
        ):
            return "research", "research"
    return "ipd", "plans"


def legacy_context(repo_root: Union[str, Path]) -> Any:
    """Build the canonical records-aligned metadata context for ``repo_root``.

    Resolves the records root through ``project_context.project_records_dir`` and the
    state root through ``_meta_state_root`` so readers, setters, and ``artifact_meta``
    entry points agree on both roots across bare repositories (including explicit
    ``local.json`` ``state_root`` overrides) and configured ``repository``,
    ``repository-untracked``, ``home``, ``companion``, and ``clean-delta`` layouts."""
    raw_repo = str(repo_root)
    lctx_cache = _SCAN_ONCE_LEGACY_CTX.get()
    if lctx_cache is not None and raw_repo in lctx_cache:
        return lctx_cache[raw_repo]
    root = Path(repo_root).resolve()
    records = Path(_proj_ctx.project_records_dir(root))
    records_res = records.resolve()
    state: Optional[Path] = None
    resolved_records_dir: Optional[str] = None
    with contextlib.suppress(Exception):
        resolved = _proj_ctx.resolve_project_context(target_repo=str(root))
        resolved_rec_path = Path(resolved.logical_roots["records"]).resolve()
        resolved_records_dir = str(resolved_rec_path)
        if resolved_rec_path == records_res or records_res.is_relative_to(root):
            state = _meta_state_root(resolved)
    if state is None:
        if not records_res.is_relative_to(root):
            # External records root when resolve_project_context failed or disagreed on
            # records: keep meta locks/cache beside the external records root rather than
            # creating untracked `.aw/state/` inside a clean target repo.
            state = records_res.parent / "state"
        else:
            state = root / ".aw" / "state"
    ctx_obj = type(
        "LegacyContext",
        (),
        {
            "logical_roots": {"records": str(records), "state": str(state)},
            "repo_root": root,
            "_resolved_records_dir": resolved_records_dir,
        },
    )()
    if lctx_cache is not None:
        lctx_cache[raw_repo] = ctx_obj
    return ctx_obj


def _storage_format(records_root: Path, target: Any) -> str:
    """`log` when the target has `<records_root>/meta/<id6>.jsonl`, else `legacy` (phase B)."""
    id6 = target if isinstance(target, str) else getattr(target, "id6", None)
    if id6 and (Path(records_root) / "meta" / f"{id6}.jsonl").exists():
        return "log"
    return "legacy"


def _check_owned_fields(
    record_type: str, events: List[Dict[str, Any]], from_status: Optional[str]
) -> None:
    """The event-owned field rules of 4.2/4.4 (AC-15, AC-14a (1)-(3)), applied to ONE append before
    any write. These are the rules `replay` enforces for a log, stated over a single append so the
    legacy branch refuses the same appends the log branch would refuse."""
    trans = next((e for e in events if e.get("op") == "transition"), None)
    to_s = trans.get("to") if trans else None
    from_s = trans.get("from") if trans else from_status
    to_approved = to_s == "approved"
    leaving_approved = trans is not None and from_s == "approved" and to_s != "approved"
    # `approval` may only be cleared by an append that leaves the record NOT approved: a transition
    # to another status, or (cleanup of a stale value, 24nef-poc55 D-05) a write to a record that is not
    # approved. It can never be cleared from a record that stays or ends approved.
    ends_approved = to_approved or (trans is None and from_status == "approved")
    backward = (
        record_type == "ipd"
        and trans is not None
        and (from_s, to_s) in _ipd_life._LEGAL_BACKWARD_EDGES
        and to_s in ("draft", "to-review")
    )
    unset_fields: Set[str] = set()
    for ev in events:
        op = ev.get("op")
        if op == "set":
            for fk in ev.get("fields", {}):
                if fk in ("status", "id", "type"):
                    raise ValueError(
                        f"refuse generic set of identity/status field: {fk!r}"
                    )
                if fk in ("readiness", "review_depth"):
                    raise ValueError(f"refuse set of review-owned field {fk!r}")
                if fk in ("coverage", "coverage_fingerprint"):
                    raise ValueError(f"refuse set of coverage-owned field {fk!r}")
                # A same-status write to a plan that IS approved but lacks the bullet keeps today's
                # backfill (24nef-poc55 D-06); any other append outside a transition to approved is refused.
                if fk == "approval" and not ends_approved:
                    raise ValueError(
                        "set of approval outside transition to approved append"
                    )
                if fk in ("scope_result", "out_of_scope_paths", "widened_paths"):
                    raise ValueError(
                        f"refuse op 'set' of finalize-owned field {fk!r}; "
                        "record scope outcomes via op: finalize (spec 34yef-mak44 R-10)"
                    )
        elif op == "unset":
            for fk in ev.get("fields", []):
                if fk in ("status", "id", "type"):
                    raise ValueError(
                        f"refuse generic unset of identity/status field: {fk!r}"
                    )
                if fk in ("readiness", "review_depth") and not backward:
                    raise ValueError(
                        f"refuse unset of {fk!r} outside backward transition append"
                    )
                if fk == "approval" and ends_approved:
                    raise ValueError(
                        "refuse unset of approval outside transition away from approved"
                    )
                if fk in ("scope_result", "out_of_scope_paths", "widened_paths"):
                    raise ValueError(
                        f"refuse op 'unset' of finalize-owned field {fk!r}; "
                        "record scope outcomes via op: finalize (spec 34yef-mak44 R-10)"
                    )
                unset_fields.add(fk)
    if leaving_approved and record_type == "ipd" and "approval" not in unset_fields:
        raise ValueError(
            "approval must be unset in the append containing a transition away from approved"
        )
    if backward and "readiness" not in unset_fields:
        raise ValueError(
            "readiness must be unset in the append of a backward plan transition"
        )


def _split_prompt_comment(first_line: str) -> Optional[Tuple[str, str, str, str]]:
    """Return `(prefix, fields_part, trailer_part, suffix)` for an `<!-- aw-prompt: ... -->` line."""
    m = re.match(r"^(<!--\s*aw-prompt:\s*)(.*?)(\s*-->)\s*$", first_line)
    if not m:
        return None
    prefix, inner, suffix = m.group(1), m.group(2), m.group(3)
    trailer_marker = f" . {PROMPT_METADATA_TRAILER}"
    if trailer_marker in inner:
        fields_part, tail = inner.split(trailer_marker, 1)
        return prefix, fields_part, trailer_marker + tail, suffix
    m_tr = re.search(r"(\s*\.\s*This HTML comment is pipeline metadata only.*)$", inner)
    if m_tr:
        return (
            prefix,
            inner[: m_tr.start()],
            m_tr.group(1),
            suffix,
        )
    return prefix, inner, "", suffix


def validate_actor_string(
    field_name: str,
    value: str,
    *,
    repo_root: Path,
    ruleset: Optional["_leak.Ruleset"] = None,
) -> "_leak.Ruleset":
    """Validate a raw actor or display attribution string against safety, path, and leak rules."""
    _check_string_safety(field_name, value, prose=False, migration_import=False)
    _check_no_absolute_paths_in_text(field_name, value)
    resolved_ruleset = ruleset if ruleset is not None else _writer_ruleset(repo_root)
    _check_leak_sanitizer(value, field_name, resolved_ruleset)
    return resolved_ruleset


def _git_target_root(path: Path, repo_root: Path) -> Path:
    """The git root a move is staged in: the actual enclosing git repository for the record.

    Consults ``resolve_project_context(target_repo=str(repo_root))`` first (falling back to
    ``record_owner_root(path)``) so unregistered custom companions under ``--dir``, ``home``
    local-git repositories, and coordinator worktrees (``record_git_root(path)``) stage moves
    in their own enclosing git root rather than falling back to ``repo_root``.
    """
    try:
        path_res = Path(path).resolve()
        repo_res = Path(repo_root).resolve()
    except OSError:
        return repo_root

    gr = _proj_ctx.record_git_root(path_res)
    gr_res = gr.resolve() if gr is not None else None

    for target_cand in (repo_res, _proj_ctx.record_owner_root(path_res)):
        if target_cand is None:
            continue
        with contextlib.suppress(Exception):
            c = _proj_ctx.resolve_project_context(target_repo=str(target_cand))
            if c.records_backend in (
                _proj_ctx.RecordsBackend.COMPANION.value,
                _proj_ctx.RecordsBackend.HOME.value,
            ):
                if gr_res is not None and path_res.is_relative_to(gr_res):
                    if c.records_backend == _proj_ctx.RecordsBackend.HOME.value:
                        eff_home = getattr(c, "effective_aw_home", None)
                        if (
                            eff_home
                            and not gr_res.is_relative_to(Path(eff_home).resolve())
                            and not (gr_res / ".git").is_file()
                        ):
                            return repo_root
                    return gr_res
                break

    if (
        gr_res is not None
        and gr_res != repo_res
        and not path_res.is_relative_to(repo_res)
        and path_res.is_relative_to(gr_res)
    ):
        return gr_res

    return repo_root


def file_id6(path: Union[str, Path], declared: Optional[str] = None) -> str:
    """Return the artifact ID (id6) that keys the metadata log for the record at ``path``.

    Returns ``str(declared)`` when ``declared`` is a valid artifact ID without reading ``path``.
    Otherwise reads ``path`` as UTF-8 and returns the ID declared in its in-file mirror. Raises
    ``ValueError`` naming ``path`` and the failure detail if ``path`` cannot be read or decoded as
    UTF-8, and raises ``ValueError`` if neither ``declared`` nor the in-file mirror supplies a
    valid artifact ID (an unmigrated or orphan record after the cutover; spec 4.6).
    """
    if declared and _core.is_valid_artifact_id(str(declared)):
        return str(declared)
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"cannot read record {path}: {exc}") from exc
    found = read_mirror_id6(text)
    if found:
        return found
    raise ValueError(
        f"{path}: the record declares no id in its in-file mirror; "
        "run `aw migrate metadata` to convert it"
    )


def append(
    id6: str,
    events: List[Dict[str, Any]],
    *,
    expect_seq: Optional[int] = None,
    dry_run: bool = False,
    project_context: Any = None,
    actor: Optional[Dict[str, Any]] = None,
    message: Optional[str] = None,
    by_human: bool = False,
    overrides: Optional[List[str]] = None,
    migration_import: bool = False,
    _from_create: bool = False,
) -> Dict[str, Any]:
    """Append events to an artifact's ``meta/<id6>.jsonl`` log under its lock.

    Write order is spec 4.3: (1) the log, via temp file, fsync and ``os.replace`` (the commit
    point); (2) the in-file mirror of the artifact's file; (3) the disposition move, when the
    append carries a ``path`` that differs from the file's current path; (4) the cache. A dry run
    validates and replays the append and returns the prepared events and the mirror-applied text
    of the file without writing anything."""
    validate_id6(id6)
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)

    log_path = records_root / "meta" / f"{id6}.jsonl"
    lock_path = state_root / "locks" / f"meta-{id6}.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    # Check for pending repair/recovery before mutation
    j_file = _journal_dir(state_root) / f"{id6}.json"
    if j_file.exists() and not _from_create:
        raise RuntimeError(
            f"cannot mutate artifact {id6}: recovery is pending; run repair first"
        )

    # Hold artifact lock
    with _lock.held(lock_path):
        existing_lines: List[str] = []
        current_seq = 0
        if log_path.exists():
            existing_lines = _split_lf_lines_keepends(
                log_path.read_bytes().decode("utf-8").replace("\r\n", "\n")
            )
            if existing_lines:
                last_ev = decode_line(existing_lines[-1])
                current_seq = last_ev["seq"]
        elif not _from_create:
            raise ValueError(
                f"artifact {id6} has no metadata log (meta/{id6}.jsonl); "
                "run `aw migrate metadata` or create the record first"
            )

        if expect_seq is not None and current_seq != expect_seq:
            raise ValueError(
                f"optimistic concurrency failure: expected seq {expect_seq}, log is at {current_seq}"
            )

        # Assign consecutive seq, single append, at, and actor
        now_utc = datetime.datetime.now(timezone.utc).isoformat()
        append_seq = current_seq + 1
        default_actor = actor or {"tool": "artifact_meta"}

        prepared_events: List[Dict[str, Any]] = []
        for i, ev in enumerate(events):
            e = dict(ev)
            e["v"] = 1
            e["seq"] = current_seq + 1 + i
            e["append"] = append_seq
            e["at"] = now_utc
            e["actor"] = default_actor
            if by_human:
                e["by_human"] = True
            if overrides:
                e["overrides"] = overrides
            if message and "message" not in e:
                e["message"] = message
            prepared_events.append(e)

        # Validate with writer-side refusals
        art_type = "ipd"
        if existing_lines:
            ev0 = decode_line(existing_lines[0])
            f0 = ev0.get("fields", {})
            art_type = f0.get("type", "ipd")
        elif prepared_events and prepared_events[0].get("op") == "create":
            art_type = prepared_events[0].get("fields", {}).get("type", "ipd")

        validate_new_events(
            art_type,
            prepared_events,
            records_root=records_root,
            repo_root=(
                getattr(ctx, "repo_root", None) or getattr(ctx, "target_repo", None)
            ),
            migration_import=migration_import,
        )

        # Replay full log before dry_run or commit so illegal transitions/owned-field
        # mutations raise ValueError before touching meta/<id6>.jsonl.
        has_oq_event = any(e.get("op") in OQ_OPS for e in prepared_events)
        prior: Optional[State] = None
        if existing_lines and (
            has_oq_event
            or any("path" in e and e.get("op") != "create" for e in prepared_events)
        ):
            prior, _, _, _ = replay(
                id6,
                art_type,
                existing_lines,
                records_root=records_root,
                migration_import=migration_import,
            )

        if has_oq_event:
            terminal_set = terminal_statuses_for(art_type)
            cur_status: Optional[str] = prior.status if prior is not None else None
            for ev in prepared_events:
                ev_op = ev.get("op")
                if ev_op in ("create", "checkpoint"):
                    ev_fields = ev.get("fields")
                    if isinstance(ev_fields, dict) and "status" in ev_fields:
                        cur_status = ev_fields["status"]
                elif ev_op == "transition" and ev.get("to"):
                    cur_status = ev["to"]
                elif ev_op in OQ_OPS and cur_status in terminal_set:
                    if not _is_allowed_terminal_oq_event(ev):
                        if ev_op == "oq_revise":
                            raise ValueError(
                                f"cannot append 'oq_revise' to terminal {art_type} "
                                f"({cur_status!r}); oq_revise is never permitted on a "
                                f"terminal artifact even with {_TERMINAL_OQ_MIGRATION_OVERRIDE!r}"
                            )
                        raise ValueError(
                            f"cannot append {ev_op!r} to terminal {art_type} "
                            f"({cur_status!r}) without override "
                            f"{_TERMINAL_OQ_MIGRATION_OVERRIDE!r} (and "
                            "resolution_source='migration' on resolutions)"
                        )

        all_lines = existing_lines + [encode_event(e) for e in prepared_events]
        state, _, _, _ = replay(
            id6,
            art_type,
            all_lines,
            records_root=records_root,
            migration_import=migration_import,
        )
        # The file's path BEFORE this append: a path-carrying event (a disposition `transition`,
        # spec 4.2) makes the replayed path differ, and step 3 moves the file there.
        old_path = (prior.path or state.path) if prior is not None else state.path

        scan_repo = _scan_repo_root(ctx, records_root)
        cur_abs: Optional[Path] = None

        # Dry run check
        if dry_run:
            preview_text: Optional[str] = None
            if old_path:
                cur_abs = source_path(old_path, records_root, scan_repo)
                if cur_abs.is_file():
                    preview_text = apply_in_file_mirror(
                        cur_abs.read_text(encoding="utf-8"),
                        id6,
                        art_type,
                        state.status,
                    )
            return {
                "committed": False,
                "dry_run": True,
                "events": prepared_events,
                "status": state.status,
                "path": state.path,
                "old_path": old_path,
                "text": preview_text,
                "state": state,
            }

        # Step 1: Write log via temp file, fsync (unless coalesced in batch_writes), os.replace (THE COMMIT POINT)
        batch_map = _BATCH_WRITES.get()
        log_content = "".join(all_lines)
        try:
            _atomic_replace_fsync(log_path, log_content, fsync=(batch_map is None))
        except Exception as exc:
            return {"committed": False, "error": f"no change; write failed: {exc}"}

        # After step 1: Change is recorded. Subsequent steps are best effort/recovery
        try:
            # Step 2: In-file mirror, on the file where it is now.
            cur_abs = None
            mirror_updated = False
            if old_path:
                cur_abs = source_path(old_path, records_root, scan_repo)
                if cur_abs.exists():
                    txt = cur_abs.read_text(encoding="utf-8")
                    new_txt = apply_in_file_mirror(txt, id6, art_type, state.status)
                    if new_txt != txt:
                        _core.atomic_write(cur_abs, new_txt)
                        mirror_updated = True

            # Step 3: Disposition move, when the append moved the record.
            moved_record = False
            if cur_abs is not None and state.path and state.path != old_path:
                dest_abs = source_path(state.path, records_root, scan_repo)
                if cur_abs.exists() and not dest_abs.exists():
                    dest_abs.parent.mkdir(parents=True, exist_ok=True)
                    git_root = _git_target_root(
                        cur_abs, Path(scan_repo) if scan_repo else records_root
                    )
                    try:
                        git_root_res = git_root.resolve()
                        rel_src = str(cur_abs.resolve().relative_to(git_root_res))
                        rel_dst = str(dest_abs.resolve().relative_to(git_root_res))
                    except ValueError:
                        rel_src, rel_dst = str(cur_abs), str(dest_abs)
                    _core.git_mv(git_root, rel_src, rel_dst)
                    moved_record = True

            # Step 4: Cache update (deferred into one SQLite transaction when batch_writes() is active)
            log_source = {
                "path": f"meta/{id6}.jsonl",
                "role": "log",
                "id6": id6,
                "type": art_type,
            }
            if batch_map is not None:
                bkey = _scan_root_key(records_root, state_root)
                bucket = batch_map.get(bkey)
                if bucket is None:
                    bucket = {
                        "records_root": records_root,
                        "state_root": state_root,
                        "scan_repo": scan_repo,
                        "sources": {},
                    }
                    batch_map[bkey] = bucket
                sources_by_key = bucket["sources"]
                sources_by_key[(log_source["path"], "log")] = log_source
                if moved_record and old_path and state.path:
                    sources_by_key[(old_path, "removed")] = {
                        "path": old_path,
                        "role": "removed",
                        "id6": id6,
                        "type": art_type,
                    }
                    sources_by_key.pop((old_path, "artifact"), None)
                    sources_by_key[(state.path, "artifact")] = {
                        "path": state.path,
                        "role": "artifact",
                        "id6": id6,
                        "type": art_type,
                    }
                elif mirror_updated and old_path:
                    sources_by_key[(old_path, "artifact")] = {
                        "path": old_path,
                        "role": "artifact",
                        "id6": id6,
                        "type": art_type,
                    }
            else:
                sources_to_load = [log_source]
                if moved_record and old_path and state.path:
                    sources_to_load.append(
                        {
                            "path": state.path,
                            "role": "artifact",
                            "id6": id6,
                            "type": art_type,
                        }
                    )
                    sources_to_load.append(
                        {
                            "path": old_path,
                            "role": "removed",
                            "id6": id6,
                            "type": art_type,
                        }
                    )
                elif mirror_updated and old_path:
                    sources_to_load.append(
                        {
                            "path": old_path,
                            "role": "artifact",
                            "id6": id6,
                            "type": art_type,
                        }
                    )
                conn, should_close = _open_for_write_cache(records_root, state_root)
                try:
                    _load_sources(
                        conn,
                        sources_to_load,
                        records_root,
                        repo_root=scan_repo,
                    )
                finally:
                    if should_close:
                        conn.close()

            return {
                "committed": True,
                "seq": state.last_seq,
                "status": state.status,
                "path": state.path,
            }

        except Exception as step_exc:
            return {
                "committed": True,
                "warning": f"change recorded; run repair ({step_exc})",
            }


def create(
    id6: str,
    artifact_type: str,
    fields: Dict[str, Any],
    body: str,
    *,
    destination: Optional[Union[str, Path]] = None,
    dry_run: bool = False,
    project_context: Any = None,
    actor: Optional[Dict[str, Any]] = None,
    message: Optional[str] = None,
    by_human: bool = False,
    migration_import: bool = False,
    overwrite: bool = False,
    verbatim: bool = False,
) -> Dict[str, Any]:
    """Create a new artifact: its ``meta/<id6>.jsonl`` log (the create event), then its file (the
    in-file mirror followed by ``body``), retaining a recovery journal until both exist.

    ``body`` is the artifact's prose only; the writer owns the metadata and renders nothing else.
    A dry run returns the prepared events and the text the file would hold."""
    validate_id6(id6)
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)

    if not destination:
        destination = f"{artifact_type}s/pending/{id6}.md"
    dest_str = str(destination).replace("\\", "/")
    if Path(destination).is_absolute():
        try:
            dest_str = (
                Path(destination)
                .resolve()
                .relative_to(records_root.resolve())
                .as_posix()
            )
        except (OSError, ValueError):
            pass
    scan_repo = _scan_repo_root(ctx, records_root)
    dest_path = source_path(dest_str, records_root, scan_repo)
    mirror_prefix = render_in_file_mirror(id6, artifact_type, fields.get("status"))
    if dest_path.exists() and not overwrite:
        raise FileExistsError(f"refusing to overwrite existing path: {dest_path}")

    create_ev: Dict[str, Any] = {
        "op": "create",
        "path": dest_str,
        "fields": {**fields, "id": id6, "type": artifact_type},
    }
    if message:
        create_ev["message"] = message

    if dry_run:
        res = append(
            id6,
            [create_ev],
            expect_seq=0,
            dry_run=True,
            project_context=ctx,
            actor=actor,
            by_human=by_human,
            migration_import=migration_import,
            _from_create=True,
        )
        res["text"] = mirror_prefix + body
        res["destination"] = str(dest_path)
        return res

    # Retain operation journal before step 1
    j_dir = _journal_dir(state_root)
    j_file = j_dir / f"{id6}.json"
    journal_data: Dict[str, Any] = {
        "op": "create",
        "id6": id6,
        "type": artifact_type,
        "destination": dest_str,
        "body": body,
    }
    if verbatim:
        journal_data["verbatim"] = True
    j_file.write_text(json.dumps(journal_data, indent=2), encoding="utf-8")

    try:
        res = append(
            id6,
            [create_ev],
            expect_seq=0,
            project_context=ctx,
            actor=actor,
            by_human=by_human,
            migration_import=migration_import,
            _from_create=True,
        )

        if not res.get("committed"):
            j_file.unlink(missing_ok=True)
            return res

        # Materialize artifact body, behind its in-file mirror
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        if verbatim:
            _core.atomic_write(dest_path, mirror_prefix + body, verbatim=True)
        else:
            _core.atomic_write(dest_path, mirror_prefix + body)

        # Clear journal on success
        j_file.unlink(missing_ok=True)
        res["destination"] = str(dest_path)
        res["text"] = mirror_prefix + body
        return res
    except Exception:
        # Journal remains on failure
        raise


def repair(
    id6: str, *, confirm: Optional[bool] = None, project_context: Any = None
) -> Dict[str, Any]:
    """Repair drift, journaled incomplete operations, or diverged tails for an artifact."""
    validate_id6(id6)
    ctx, records_root, state_root = _resolve_ctx_and_roots(project_context)

    log_path = records_root / "meta" / f"{id6}.jsonl"
    lock_path = state_root / "locks" / f"meta-{id6}.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    scan_repo = _scan_repo_root(ctx, records_root)
    with _lock.held(lock_path):
        # 1. Check operation journal
        j_file = _journal_dir(state_root) / f"{id6}.json"
        journal_verbatim = False
        if j_file.exists():
            j_data = json.loads(j_file.read_text(encoding="utf-8"))
            if j_data.get("op") == "create":
                body = j_data.get("body")
                dest = j_data.get("destination")
                if not body:
                    raise RuntimeError(
                        "refused repair: missing recovery source (empty body)"
                    )
                journal_verbatim = bool(j_data.get("verbatim", False))
                dest_path = source_path(dest, records_root, scan_repo)
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                if journal_verbatim:
                    _core.atomic_write(dest_path, body, verbatim=True)
                else:
                    _core.atomic_write(dest_path, body)
                j_file.unlink(missing_ok=True)

        if not log_path.exists():
            return {"status": "no log", "repaired": False}

        lines = _split_lf_lines_keepends(
            log_path.read_bytes().decode("utf-8").replace("\r\n", "\n")
        )
        events = [decode_line(line) for line in lines]

        # Check for diverged merge (duplicate seq)
        seqs = [e["seq"] for e in events]
        has_duplicate_seq = len(seqs) != len(set(seqs))

        if has_duplicate_seq:
            if not confirm:
                return {
                    "diverged": True,
                    "repaired": False,
                    "message": "tail divergence detected; confirm=True required to resequence tail",
                }
            # Confirmed tail repair
            # Find the winning prefix: consecutive unique seqs starting at 0 or 1
            winning_prefix: List[Dict[str, Any]] = []
            seen: Set[int] = set()
            tail_events: List[Dict[str, Any]] = []
            for ev in events:
                s = ev["seq"]
                if s not in seen and not tail_events:
                    seen.add(s)
                    winning_prefix.append(ev)
                else:
                    tail_events.append(ev)

            # Resequence tail
            last_k = winning_prefix[-1]["seq"] if winning_prefix else 0
            resequenced: List[Dict[str, Any]] = []
            for i, ev in enumerate(tail_events, start=1):
                ev_copy = dict(ev)
                ev_copy["seq"] = last_k + i
                ev_copy["append"] = last_k + i
                resequenced.append(ev_copy)

            repaired_events = winning_prefix + resequenced
            # Validate replay of whole sequence
            art_type = winning_prefix[0].get("fields", {}).get("type", "ipd")
            replay(id6, art_type, repaired_events, records_root=records_root)

            # Write reconciled log
            new_log_text = "".join(encode_event(e) for e in repaired_events)
            _atomic_replace_fsync(log_path, new_log_text)
            lines = _split_lf_lines_keepends(new_log_text)

        # Deterministic mirror repair
        art_type = "ipd"
        ev0 = decode_line(lines[0])
        f0 = ev0.get("fields", {})
        art_type = f0.get("type", "ipd")
        state, _, _, _ = replay(id6, art_type, lines, records_root=records_root)

        if state.path:
            p = source_path(state.path, records_root, scan_repo)
            if p.exists():
                txt = p.read_text(encoding="utf-8")
                new_txt = apply_in_file_mirror(txt, id6, art_type, state.status)
                if journal_verbatim:
                    _core.atomic_write(p, new_txt, verbatim=True)
                else:
                    _core.atomic_write(p, new_txt)

        # Update cache
        conn = open_cache(records_root, state_root)
        try:
            _load_sources(
                conn,
                [
                    {
                        "path": f"meta/{id6}.jsonl",
                        "role": "log",
                        "id6": id6,
                        "type": art_type,
                    }
                ],
                records_root,
                repo_root=scan_repo,
            )
        finally:
            conn.close()

        return {"repaired": True, "status": state.status, "seq": state.last_seq}


# --------------------------------------------------------------------------------------
# Local run-index lazy entry points (spec 54kat-nex28, IPD 87nuf-yiz96)
# --------------------------------------------------------------------------------------


def refresh_run_index(
    conn: sqlite3.Connection,
    repo_root: Union[Path, str],
    *,
    runs_root: Optional[Union[Path, str]] = None,
    force: bool = False,
) -> Any:
    """Refresh the nine local run-index tables in SQLite via lazy run_index import."""
    return _run_index.refresh_run_index(
        conn,
        repo_root,
        runs_root=runs_root,
        force=force,
    )


def join_event_attempt(
    conn: sqlite3.Connection,
    run_id: str,
    attempt: int,
    *,
    item_position: Optional[int] = None,
    id6: Optional[str] = None,
    runs_root: Optional[Union[Path, str]] = None,
    incomplete_runs: Sequence[Any] = (),
) -> Any:
    """Join (run_id, attempt) to indexed attempts rows, surfacing ambiguity explicitly."""
    return _run_index.join_event_attempt(
        conn,
        run_id,
        attempt,
        item_position=item_position,
        id6=id6,
        runs_root=runs_root,
        incomplete_runs=incomplete_runs,
    )


def read_run_coverage(
    conn: sqlite3.Connection,
    repo_root: Union[Path, str],
    *,
    runs_root: Optional[Union[Path, str]] = None,
    incomplete_runs: Sequence[Any] = (),
) -> Any:
    """Read local run-index coverage metadata via lazy run_index import."""
    return _run_index.read_run_coverage(
        conn,
        repo_root,
        runs_root=runs_root,
        incomplete_runs=incomplete_runs,
    )


def query_artifact_runs(
    conn: sqlite3.Connection,
    id6: str,
    repo_root: Union[Path, str],
    *,
    runs_root: Optional[Union[Path, str]] = None,
    refresh: bool = True,
    include_tracked: bool = True,
    incomplete_runs: Sequence[Any] = (),
) -> Any:
    """Query local run-index rows, ambiguous joins, and optional tracked rows for *id6*."""
    return _run_index.query_artifact_runs(
        conn,
        id6,
        repo_root,
        runs_root=runs_root,
        refresh=refresh,
        include_tracked=include_tracked,
        incomplete_runs=incomplete_runs,
    )


def query_artifacts_run_summary(
    conn: sqlite3.Connection,
    id6s: Sequence[str],
    repo_root: Union[Path, str],
    *,
    runs_root: Optional[Union[Path, str]] = None,
    refresh: bool = True,
    incomplete_runs: Sequence[Any] = (),
) -> Any:
    """Return per-id6 local run/attempt counts plus one shared RunCoverage envelope."""
    return _run_index.query_artifacts_run_summary(
        conn,
        id6s,
        repo_root,
        runs_root=runs_root,
        refresh=refresh,
        incomplete_runs=incomplete_runs,
    )


def list_indexed_run_ids(conn: sqlite3.Connection) -> List[str]:
    """Return all run_id values stored in the SQLite runs table via lazy run_index import."""
    return _run_index.list_indexed_run_ids(conn)


def load_indexed_run_bundle(
    conn: sqlite3.Connection,
    run_id: str,
) -> Any:
    """Load one indexed run's structured rows from all nine SQLite run tables."""
    return _run_index.load_indexed_run_bundle(conn, run_id)


def load_indexed_runs(
    conn: sqlite3.Connection,
    run_ids: Optional[Sequence[str]] = None,
) -> List[Any]:
    """Load structured run bundles for selected run_ids or all indexed runs."""
    return _run_index.load_indexed_runs(conn, run_ids=run_ids)
