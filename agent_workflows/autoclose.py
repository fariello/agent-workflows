"""Shared deterministic, zero-agent backlog and specification auto-closeout engine.

Implements backlog ``24nub-wum69`` (Set ``autoclose``, plan ``17kad-cid50``): evaluates parent
backlog items and parent specifications over tracked ``.aw/records/`` metadata and executes
fail-closed ``done`` and ``approved -> implementing -> implemented`` / ``implementing -> implemented``
transitions through :mod:`agent_workflows.lifecycle_policy` (condition ``C-7``) and
:func:`agent_workflows.status_set.run_set_command` in-process with zero Large Language Model (LLM),
agent-subprocess, or network calls.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import subprocess
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
)

from agent_workflows import (
    artifact_core,
    artifact_meta,
    artifact_naming,
    attention_contract,
    check_engine,
    commit_lock,
    config,
    contention_wait,
    git_commit_helper,
    ipd_lifecycle,
    ipd_schema,
    lifecycle_policy,
    production_checks,
    project_context,
    selectors,
    specs,
    status_set,
)
from agent_workflows.term import Term

#: Automated actor recorded by deterministic closeout transitions (matches
#: ``status_set._AUTOMATED_ACTOR_PREFIX_RE`` and is parenthesis-free and non-human-looking).
DEFAULT_AUTOCLOSE_ACTOR: str = "aw autoclose run"

#: Registered site IDs in ``lifecycle_policy.AUTOMATED_TRANSITION_INVENTORY``.
SITE_BACKLOG_CLOSE: str = "autoclose.close_backlog_item"
SITE_SPEC_IMPLEMENTING: str = "autoclose.spec_implementing"
SITE_SPEC_IMPLEMENTED: str = "autoclose.spec_implemented"

_PLAN_BUCKETS: Tuple[str, ...] = (
    "executed",
    "superseded",
    "not-executed",
    "pending",
    "reusable",
    "active",
    "reviewed",
    "approved",
)
_IGNORED_SIDECAR_NAMES: frozenset[str] = frozenset(("history.jsonl",))


# --------------------------------------------------------------------------------------
# Immutable data structures (E-01)
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ParentTargets:
    """Deterministic parent artifacts discovered for a triggering plan."""

    plan_id6: str
    set_id: Optional[str]
    backlog_ids: Tuple[str, ...]
    spec_ids: Tuple[str, ...]


@dataclass(frozen=True)
class _CarrierSetEvaluation:
    """Result of evaluating a set of Implementation Plan Document (IPD) carriers."""

    eligible: bool
    reason: str
    evidence_path: Optional[str]
    evidence_blocks_release: Optional[str]
    executed_paths: Tuple[Path, ...]
    pending_paths: Tuple[str, ...]
    unreplaced_retired: Tuple[str, ...]
    all_carriers: Tuple[str, ...]
    diagnostics: Tuple[str, ...] = ()


@dataclass(frozen=True)
class BacklogCloseDecision:
    """Read-only eligibility decision for auto-closing one parent backlog item."""

    item_id6: str
    close: bool
    item_path: Optional[Path]
    current_status: Optional[str]
    evidence: Optional[str]
    reason: str
    diagnostics: Tuple[str, ...] = ()
    carriers: Tuple[str, ...] = ()
    policy_verdict: Optional[lifecycle_policy.PolicyVerdict] = None


@dataclass(frozen=True)
class SpecCloseDecision:
    """Read-only eligibility decision for auto-advancing one parent specification."""

    spec_id6: str
    close: bool
    spec_path: Optional[Path]
    current_status: Optional[str]
    evidence: Optional[str]
    reason: str
    diagnostics: Tuple[str, ...] = ()
    carriers: Tuple[str, ...] = ()
    required_steps: Tuple[Tuple[str, str], ...] = ()
    policy_verdicts: Tuple[lifecycle_policy.PolicyVerdict, ...] = ()
    finding_code: Optional[str] = None


@dataclass(frozen=True)
class AutoCloseItemResult:
    """Outcome of attempting deterministic auto-closeout for one parent artifact."""

    artifact_type: str
    id6: str
    closed: bool
    previous_status: Optional[str]
    new_status: Optional[str]
    evidence: Optional[str]
    commit_sha: Optional[str]
    touched_paths: Tuple[str, ...]
    reason: str
    diagnostics: Tuple[str, ...]


@dataclass(frozen=True)
class AutoClosePassResult:
    """Combined outcome of one deterministic closeout pass triggered by a plan."""

    plan_id6: str
    backlog_results: Tuple[AutoCloseItemResult, ...]
    spec_results: Tuple[AutoCloseItemResult, ...]
    touched_paths: Tuple[str, ...]
    diagnostics: Tuple[str, ...]


# --------------------------------------------------------------------------------------
# Internal parsing and path helpers
# --------------------------------------------------------------------------------------


def _normalize_id(raw: object) -> str:
    if raw is None:
        return ""
    text = str(raw).strip()
    if not text:
        return ""
    return artifact_core.normalize_artifact_id_lookup(text) or text


def _parse_from_backlog(value: object) -> Tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, (list, tuple, set, frozenset)):
        seen: List[str] = []
        for elem in value:
            for bid in ipd_schema.parse_from_backlog_ids(elem):
                if bid not in seen:
                    seen.append(bid)
        return tuple(seen)
    return ipd_schema.parse_from_backlog_ids(value)


def _parse_from_spec_ids(value: object) -> Tuple[str, ...]:
    """Parse one or comma-separated ``from_spec`` IDs via ``normalize_artifact_id_lookup``."""
    if value is None:
        return ()
    raw_segments: List[str] = []
    if isinstance(value, str):
        raw_segments = value.split(",")
    elif isinstance(value, (list, tuple, set, frozenset)):
        for elem in value:
            if isinstance(elem, str):
                raw_segments.extend(elem.split(","))
    else:
        raw_segments = str(value).split(",")

    seen: List[str] = []
    for seg in raw_segments:
        cleaned = seg.strip().strip("\"'").strip()
        if not cleaned or ipd_schema.source_link_is_absent(cleaned):
            continue
        norm = artifact_core.normalize_artifact_id_lookup(cleaned)
        if norm and norm not in seen:
            seen.append(norm)
    return tuple(seen)


def _extract_replacement_parent_ids(raw: object) -> List[str]:
    """Extract normalized parent plan IDs from ``supersedes`` or ``split_from`` metadata."""
    if raw is None:
        return []
    raw_items: List[str] = []
    if isinstance(raw, str):
        raw_items = raw.split(",")
    elif isinstance(raw, (list, tuple, set, frozenset)):
        for elem in raw:
            if isinstance(elem, str):
                raw_items.extend(elem.split(","))
    out: List[str] = []
    for seg in raw_items:
        cleaned = seg.strip().strip("\"'").strip()
        if not cleaned or cleaned == "-":
            continue
        norm = artifact_core.normalize_artifact_id_lookup(cleaned) or cleaned
        if norm and norm not in out:
            out.append(norm)
    return out


def _rel_path(repo_root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except (ValueError, OSError):
        return path.as_posix().replace("\\", "/")


def _to_logical_evidence(repo_root: Path, rel_or_abs: str) -> str:
    text = str(rel_or_abs).strip().replace("\\", "/")
    if text.startswith(".aw/records/") or text.startswith(".agents/"):
        return text
    try:
        p = Path(text)
        if p.is_absolute():
            rec_root = project_context.project_records_dir(repo_root).resolve()
            rel = p.resolve().relative_to(rec_root).as_posix()
            return f".aw/records/{rel}"
    except Exception:
        pass
    return text


def _plan_bucket_for_path(repo_root: Path, path: Path) -> Optional[str]:
    rel = _rel_path(repo_root, path)
    parts = Path(rel).parts
    for idx in range(len(parts) - 1, -1, -1):
        if parts[idx] == "plans" and idx + 1 < len(parts):
            cand = parts[idx + 1]
            if cand in _PLAN_BUCKETS:
                return cand
    for bucket in _PLAN_BUCKETS:
        if bucket in parts:
            return bucket
    return None


def _is_orchestrator_plan(path: Path, state: Any) -> bool:
    fields = getattr(state, "fields", None) or {}
    raw_role = fields.get("plan_role")
    if isinstance(raw_role, str) and raw_role.strip().lower() == "orchestrator":
        return True
    parsed = artifact_naming.parse_clustered(path.name)
    if parsed is not None:
        order_raw = parsed.groupdict().get("order")
        if order_raw is not None:
            try:
                if int(order_raw) == 0:
                    return True
            except ValueError:
                pass
    return False


def _plan_set_id(path: Path, state: Any) -> Optional[str]:
    if state is not None:
        raw = getattr(state, "legacy_raw_set", None) or getattr(state, "set_id", None)
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
    parsed = artifact_naming.parse_clustered(path.name)
    if parsed is not None:
        raw_set = parsed.groupdict().get("setid")
        if raw_set and raw_set.strip():
            return raw_set.strip()
    return None


def _plan_id6(path: Path, state: Any) -> Optional[str]:
    declared = check_engine._meta_declared_id6(state)
    if declared:
        return declared
    if state is not None:
        raw_id = getattr(state, "id6", None)
        if isinstance(raw_id, str) and raw_id.strip():
            return _normalize_id(raw_id)
    parsed = artifact_naming.parse_clustered(path.name)
    if parsed is not None:
        raw_id = parsed.groupdict().get("id6")
        if raw_id:
            return _normalize_id(raw_id)
    return None


def _plan_blocks_release(state: Any) -> Optional[str]:
    fields = getattr(state, "fields", None) or {}
    br = check_engine._meta_single_token(fields.get("blocks_release"))
    if not br or br == "-":
        return None
    return br


def _merge_policy_override(
    policy_override: Optional[lifecycle_policy.PolicyOverride] = None,
    policy_allow: Optional[Sequence[str]] = None,
    policy_deny: Optional[Sequence[str]] = None,
) -> lifecycle_policy.PolicyOverride:
    allow_items: List[str] = []
    deny_items: List[str] = []
    if policy_override is not None:
        allow_items.extend(str(t) for t in policy_override.allow if str(t).strip())
        deny_items.extend(str(t) for t in policy_override.deny if str(t).strip())
    if policy_allow:
        allow_items.extend(str(t) for t in policy_allow if str(t).strip())
    if policy_deny:
        deny_items.extend(str(t) for t in policy_deny if str(t).strip())
    return lifecycle_policy.PolicyOverride(
        allow=tuple(dict.fromkeys(allow_items)),
        deny=tuple(dict.fromkeys(deny_items)),
    )


def _normalize_overrides(
    repo_root: Path,
    executed_overrides: Optional[Mapping[str, str]],
) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not executed_overrides:
        return out
    for raw_k, raw_v in executed_overrides.items():
        if not raw_k or not raw_v:
            continue
        k = str(raw_k).replace("\\", "/")
        v = str(raw_v).replace("\\", "/")
        out[k] = v
        kp = Path(raw_k)
        if kp.is_absolute():
            rel_k = _rel_path(repo_root, kp)
            out[rel_k] = v
    return out


def _meta_log_path_for(repo_root: Path, id6: str) -> Optional[Path]:
    if not id6:
        return None
    try:
        rec_dir = project_context.project_records_dir(repo_root)
    except Exception:
        rec_dir = repo_root / ".aw" / "records"
    return rec_dir / "meta" / f"{id6}.jsonl"


def _resolve_backlog_record(
    repo_root: Path, item_id6: str
) -> Tuple[Optional[Path], Optional[str], Optional[Any]]:
    norm_id = _normalize_id(item_id6)
    if not norm_id:
        return None, None, None
    ctx = artifact_meta.legacy_context(repo_root)
    path: Optional[Path] = None
    res = selectors.resolve(repo_root, "backlog", norm_id)
    if res.kind == "id6" and res.paths:
        path = res.paths[0].resolve()
    if path is None or not path.is_file():
        for cand_path, st in check_engine._meta_records_with_fields(
            repo_root, "backlog", suffix=".backlog.md", id6s=(norm_id,)
        ):
            if cand_path.is_file():
                path = cand_path.resolve()
                break
    if path is None or not path.is_file():
        return None, None, None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return path, None, None
    st = None
    try:
        st = artifact_meta.read(norm_id, project_context=ctx)
    except Exception:
        st = None
    if st is None:
        try:
            st = artifact_meta.read_text(text, record_type="backlog")
        except Exception:
            st = None
    return path, text, st


def _resolve_spec_record(
    repo_root: Path, spec_id6: str
) -> Tuple[Optional[Path], Optional[str], Optional[Any]]:
    norm_id = _normalize_id(spec_id6)
    if not norm_id:
        return None, None, None
    ctx = artifact_meta.legacy_context(repo_root)
    path: Optional[Path] = None
    res = selectors.resolve(repo_root, "specs", norm_id)
    if res.kind == "id6" and res.paths:
        path = res.paths[0].resolve()
    if path is None or not path.is_file():
        for cand_path, st in check_engine._meta_records_with_fields(
            repo_root, "spec", suffix=".spec.md", id6s=(norm_id,)
        ):
            if cand_path.is_file():
                path = cand_path.resolve()
                break
    if path is None or not path.is_file():
        return None, None, None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return path, None, None
    st = None
    try:
        st = artifact_meta.read(norm_id, project_context=ctx)
    except Exception:
        st = None
    if st is None:
        try:
            st = artifact_meta.read_text(text, record_type="spec")
        except Exception:
            st = None
    return path, text, st


def _record_status_from(path: Path, state: Any, record_type: str) -> Optional[str]:
    if state is not None:
        raw = getattr(state, "status", None) or getattr(
            state, "legacy_raw_status", None
        )
        if isinstance(raw, str) and raw.strip():
            return status_set.normalize_target_status(raw, record_type).strip().lower()
    if record_type == "backlog":
        parent = path.parent.name.strip().lower()
        if parent in ("open", "blocked", "graduated", "parked", "done"):
            return parent
    return None


def _plans_in_sets(repo_root: Path, set_ids: Sequence[str]) -> List[Path]:
    if not set_ids:
        return []
    wanted = {s.strip() for s in set_ids if s and s.strip()}
    if not wanted:
        return []
    psi = check_engine.build_plan_setid_index(repo_root)
    out: List[Path] = []
    seen: Set[Path] = set()
    for sid in sorted(wanted):
        for art in psi.get(sid, ()):
            p = Path(art.path)
            if not p.is_absolute():
                p = repo_root / p
            try:
                rp = p.resolve()
            except OSError:
                rp = p
            if rp.is_file() and rp not in seen:
                seen.add(rp)
                out.append(rp)
    return sorted(out, key=lambda p: _rel_path(repo_root, p))


def _find_from_spec_plans_all(repo_root: Path, spec_id6: str) -> List[Path]:
    """Find every plan naming ``spec_id6`` in ``from_spec`` (single or comma-separated)."""
    norm_id = _normalize_id(spec_id6)
    if not norm_id:
        return []
    found: List[Path] = []
    seen: Set[Path] = set()
    for p, _br in check_engine.find_from_spec_plans(repo_root, norm_id):
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            found.append(rp)
    for p, st in check_engine._meta_records_with_fields(
        repo_root, "ipd", suffix=".ipd.md"
    ):
        raw_fs = (getattr(st, "fields", None) or {}).get("from_spec")
        if norm_id in _parse_from_spec_ids(raw_fs):
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(rp)
    return sorted(found, key=lambda p: _rel_path(repo_root, p))


# --------------------------------------------------------------------------------------
# Parent discovery and carrier-graph evaluation (E-01)
# --------------------------------------------------------------------------------------


def discover_parent_targets(
    repo_root: Path | str,
    plan_id6: str,
    *,
    plan_path: Optional[Path | str] = None,
    set_id: Optional[str] = None,
    from_backlog: object = None,
    from_spec: object = None,
) -> ParentTargets:
    """Discover candidate parent backlog items and specifications for a triggering plan.

    Combines direct ``from_backlog`` / ``from_spec`` links on the plan with reverse
    ``graduated_to`` Set links on active (``open``/``graduated``) backlog items and active
    (``approved``/``implementing``) specifications. Deterministic, sorted, and deduplicated.
    """
    root = Path(repo_root)
    norm_plan_id = _normalize_id(plan_id6)
    ctx = artifact_meta.legacy_context(root)

    resolved_plan_path: Optional[Path] = None
    if plan_path is not None:
        pp = Path(plan_path)
        resolved_plan_path = pp if pp.is_absolute() else (root / pp)

    plan_state: Any = None
    backlog_set: Set[str] = set()
    spec_set: Set[str] = set()

    with (
        artifact_meta.scan_once(),
        artifact_meta.ephemeral_if_uninitialized(),
        selectors.scan_once(),
    ):
        if norm_plan_id:
            try:
                plan_state = artifact_meta.read(norm_plan_id, project_context=ctx)
            except Exception:
                plan_state = None
            if resolved_plan_path is None:
                res = selectors.resolve(root, "plans", norm_plan_id)
                if res.kind == "id6" and res.paths:
                    resolved_plan_path = res.paths[0].resolve()
        if (
            plan_state is None
            and resolved_plan_path is not None
            and resolved_plan_path.is_file()
        ):
            try:
                plan_state = artifact_meta.read_text(
                    resolved_plan_path.read_text(encoding="utf-8"), record_type="ipd"
                )
            except OSError:
                plan_state = None

        fields = getattr(plan_state, "fields", None) or {}
        eff_set_id = (set_id or "").strip() or None
        if eff_set_id is None:
            if plan_state is not None:
                raw_set = getattr(plan_state, "legacy_raw_set", None) or getattr(
                    plan_state, "set_id", None
                )
                if isinstance(raw_set, str) and raw_set.strip():
                    eff_set_id = raw_set.strip()
            if eff_set_id is None and resolved_plan_path is not None:
                eff_set_id = _plan_set_id(resolved_plan_path, None)

        raw_fb = (
            from_backlog if from_backlog is not None else fields.get("from_backlog")
        )
        for bid in _parse_from_backlog(raw_fb):
            backlog_set.add(bid)

        raw_fs = from_spec if from_spec is not None else fields.get("from_spec")
        for sid in _parse_from_spec_ids(raw_fs):
            spec_set.add(sid)

        if eff_set_id:
            for bpath, bst in check_engine._meta_records_with_fields(
                root, "backlog", suffix=".backlog.md"
            ):
                bstatus = _record_status_from(bpath, bst, "backlog")
                if bstatus not in ("open", "graduated"):
                    continue
                bid_opt = check_engine._meta_declared_id6(bst) or _plan_id6(bpath, bst)
                if not bid_opt:
                    continue
                grad_sets = check_engine.read_source_graduated_to(
                    root, bid_opt, source_kind="backlog"
                )
                if eff_set_id in grad_sets:
                    backlog_set.add(bid_opt)

            for spath, sst in check_engine._meta_records_with_fields(
                root, "spec", suffix=".spec.md"
            ):
                sstatus = _record_status_from(spath, sst, "specs")
                if sstatus not in ("approved", "implementing"):
                    continue
                sid_opt = check_engine._meta_declared_id6(sst) or _plan_id6(spath, sst)
                if not sid_opt:
                    continue
                grad_sets = check_engine.read_source_graduated_to(
                    root, sid_opt, source_kind="spec"
                )
                if eff_set_id in grad_sets:
                    spec_set.add(sid_opt)

    return ParentTargets(
        plan_id6=norm_plan_id,
        set_id=eff_set_id,
        backlog_ids=tuple(sorted(backlog_set)),
        spec_ids=tuple(sorted(spec_set)),
    )


def _evaluate_plan_carrier_set(
    repo_root: Path | str,
    ipd_paths: Sequence[Path],
    *,
    executed_overrides: Optional[Mapping[str, str]] = None,
    triggering_plan_id6: Optional[str] = None,
    preferred_release_gate: Optional[str] = None,
) -> _CarrierSetEvaluation:
    """Evaluate a carrier set of IPDs with BFS replacement traversal and orchestrator coverage.

    Refuses fail-closed when:
    (a) any carrier is non-terminal (``pending`` or unrecognized bucket), naming each;
    (b) zero carriers are ``executed``;
    (c) any ``not-executed`` carrier lacks a reachable ``executed`` successor via BFS over
        ``supersedes`` and ``split_from``;
    (d) any standalone ``superseded`` carrier (not belonging to a Set with an ``executed``
        Order-00 orchestrator) lacks a reachable ``executed`` successor via ``supersedes``
        or ``split_from``.
    """
    root = Path(repo_root)
    overrides = _normalize_overrides(root, executed_overrides)
    norm_trigger = _normalize_id(triggering_plan_id6) if triggering_plan_id6 else ""

    unique_carriers: List[Path] = []
    seen_carriers: Set[Path] = set()
    for raw_p in ipd_paths:
        p = Path(raw_p)
        if not p.is_absolute():
            p = root / p
        try:
            rp = p.resolve()
        except OSError:
            rp = p
        if rp not in seen_carriers:
            seen_carriers.add(rp)
            unique_carriers.append(rp)
    unique_carriers.sort(key=lambda p: _rel_path(root, p))

    all_rel = tuple(_rel_path(root, p) for p in unique_carriers)
    if not unique_carriers:
        return _CarrierSetEvaluation(
            eligible=False,
            reason="no IPD carriers found",
            evidence_path=None,
            evidence_blocks_release=None,
            executed_paths=(),
            pending_paths=(),
            unreplaced_retired=(),
            all_carriers=(),
            diagnostics=("no IPD carriers found",),
        )

    with artifact_meta.scan_once(), artifact_meta.ephemeral_if_uninitialized():
        all_ipds = check_engine._meta_records_with_fields(root, "ipd", suffix=".ipd.md")

        # Build lookup maps across the whole IPD corpus for BFS replacement traversal
        # and executed Order-00 orchestrator Set detection.
        state_by_path: Dict[Path, Any] = {}
        bucket_by_id: Dict[str, str] = {}
        successors: Dict[str, List[str]] = {}
        executed_orch_sets: Set[str] = set()

        for p, st in all_ipds:
            try:
                rp = p.resolve()
            except OSError:
                rp = p
            state_by_path[rp] = st
            rel = _rel_path(root, rp)
            eff_bucket = (
                "executed" if rel in overrides else _plan_bucket_for_path(root, rp)
            )
            pid = _plan_id6(rp, st)
            if pid and eff_bucket:
                # Prefer "executed" if duplicate id6 ever appears.
                if pid not in bucket_by_id or eff_bucket == "executed":
                    bucket_by_id[pid] = eff_bucket
            if eff_bucket == "executed" and _is_orchestrator_plan(rp, st):
                sid = _plan_set_id(rp, st)
                if sid:
                    executed_orch_sets.add(sid)
            if pid:
                fields = getattr(st, "fields", None) or {}
                parent_ids: Set[str] = set()
                for field_name in ("supersedes", "split_from"):
                    parent_ids.update(
                        _extract_replacement_parent_ids(fields.get(field_name))
                    )
                for parent_id in sorted(parent_ids):
                    bucket_list = successors.setdefault(parent_id, [])
                    if pid not in bucket_list:
                        bucket_list.append(pid)

        def _has_executed_successor(start_id: Optional[str]) -> bool:
            if not start_id:
                return False
            visited: Set[str] = {start_id}
            queue: deque[str] = deque([start_id])
            while queue:
                cur = queue.popleft()
                for succ_id in successors.get(cur, ()):
                    if succ_id in visited:
                        continue
                    visited.add(succ_id)
                    if bucket_by_id.get(succ_id) == "executed":
                        return True
                    queue.append(succ_id)
            return False

        executed_entries: List[
            Tuple[Path, str, Optional[str], bool, Optional[str]]
        ] = []
        pending_rels: List[str] = []
        superseded_entries: List[
            Tuple[Path, str, Optional[str], Optional[str], bool]
        ] = []
        not_executed_entries: List[Tuple[Path, str, Optional[str]]] = []

        for rp in unique_carriers:
            rel = _rel_path(root, rp)
            st = state_by_path.get(rp)
            if st is None and rp.is_file():
                try:
                    st = artifact_meta.read_text(
                        rp.read_text(encoding="utf-8"), record_type="ipd"
                    )
                except OSError:
                    st = None
            pid = _plan_id6(rp, st)
            sid = _plan_set_id(rp, st)
            is_orch = _is_orchestrator_plan(rp, st)
            br = _plan_blocks_release(st)

            if rel in overrides:
                cited = _to_logical_evidence(root, overrides[rel])
                executed_entries.append((rp, cited, pid, is_orch, br))
                if is_orch and sid:
                    executed_orch_sets.add(sid)
                continue

            bucket = _plan_bucket_for_path(root, rp)
            if bucket == "executed":
                cited = _to_logical_evidence(root, rel)
                executed_entries.append((rp, cited, pid, is_orch, br))
            elif bucket == "superseded":
                superseded_entries.append((rp, rel, pid, sid, is_orch))
            elif bucket == "not-executed":
                not_executed_entries.append((rp, rel, pid))
            else:
                pending_rels.append(rel)

        unreplaced_retired: List[str] = []
        unreplaced_reasons: List[str] = []

        for _rp, rel, pid in not_executed_entries:
            if not _has_executed_successor(pid):
                label = f"{pid} ({rel})" if pid else rel
                unreplaced_retired.append(rel)
                unreplaced_reasons.append(
                    f"not-executed carrier {label} has no executed replacement via supersedes/split_from"
                )

        for _rp, rel, pid, sid, is_orch in superseded_entries:
            covered_by_orch = bool(not is_orch and sid and sid in executed_orch_sets)
            if not covered_by_orch and not _has_executed_successor(pid):
                label = f"{pid} ({rel})" if pid else rel
                unreplaced_retired.append(rel)
                unreplaced_reasons.append(
                    f"superseded carrier {label} has no executed replacement via supersedes/split_from or executed orchestrator"
                )

        diagnostics: List[str] = []
        if pending_rels:
            diagnostics.append(
                f"pending carrier(s) remain non-terminal: {', '.join(pending_rels)}"
            )
        if not executed_entries:
            diagnostics.append("zero executed IPD carriers prove the work")
        if unreplaced_reasons:
            diagnostics.extend(unreplaced_reasons)

        if diagnostics:
            return _CarrierSetEvaluation(
                eligible=False,
                reason="; ".join(diagnostics),
                evidence_path=None,
                evidence_blocks_release=None,
                executed_paths=tuple(e[0] for e in executed_entries),
                pending_paths=tuple(pending_rels),
                unreplaced_retired=tuple(unreplaced_retired),
                all_carriers=all_rel,
                diagnostics=tuple(diagnostics),
            )

        # Select canonical evidence path:
        # 1. If preferred_release_gate is given, prefer executed carriers carrying that matching gate.
        # 2. Prefer an executed Order-00 orchestrator.
        # 3. Else prefer the triggering executed plan.
        # 4. Else the sorted first executed carrier path.
        candidates = list(executed_entries)
        if preferred_release_gate:
            release_cache: Dict[str, Optional[Path]] = {}
            gated = [
                entry
                for entry in candidates
                if entry[4] is not None
                and check_engine._same_release(
                    root, entry[4], preferred_release_gate, cache=release_cache
                )
            ]
            if gated:
                candidates = gated

        orchs = [entry for entry in candidates if entry[3]]
        if orchs:
            selected = sorted(orchs, key=lambda e: e[1])[0]
        elif norm_trigger:
            matching_trigger = [
                entry for entry in candidates if entry[2] == norm_trigger
            ]
            if matching_trigger:
                selected = sorted(matching_trigger, key=lambda e: e[1])[0]
            else:
                selected = sorted(candidates, key=lambda e: e[1])[0]
        else:
            selected = sorted(candidates, key=lambda e: e[1])[0]

        return _CarrierSetEvaluation(
            eligible=True,
            reason=f"all {len(unique_carriers)} IPD carrier(s) satisfied; evidence: {selected[1]}",
            evidence_path=selected[1],
            evidence_blocks_release=selected[4],
            executed_paths=tuple(e[0] for e in executed_entries),
            pending_paths=(),
            unreplaced_retired=(),
            all_carriers=all_rel,
            diagnostics=(),
        )


# --------------------------------------------------------------------------------------
# Pure read-only evaluators (E-02)
# --------------------------------------------------------------------------------------


def _override_evidence_resolvable(
    repo_root: Path,
    spec_path: Path,
    evidence_path: str,
    *,
    executed_overrides: Mapping[str, str],
    lane_repo: Optional[Path] = None,
) -> bool:
    """Verify an ``executed_overrides`` evidence path against the lane/target tree."""
    if not attention_contract.is_safe_descriptive(evidence_path):
        return False
    norm = evidence_path.replace("\\", "/").strip()
    if not norm or norm.startswith("/") or ".." in Path(norm).parts:
        return False
    if not norm.endswith(".ipd.md"):
        return False
    if (
        ".aw/records/plans/executed/" not in norm
        and ".agents/plans/executed/" not in norm
    ):
        return False

    if specs._evidence_resolvable(spec_path, norm, repo_root=repo_root):
        return True

    if lane_repo is not None:
        lane_root = Path(lane_repo).resolve()
        try:
            cand = (lane_root / norm).resolve()
            cand.relative_to(lane_root)
        except (ValueError, OSError):
            return False
        if not cand.is_file():
            return False
        cand_norm = str(cand).replace("\\", "/")
        return (
            ".agents/plans/executed/" in cand_norm
            or ".aw/records/plans/executed/" in cand_norm
        )

    # Without an explicit lane_repo, accept only when `norm` matches an override value whose
    # source key exists as an IPD file inside `repo_root`.
    for raw_k, raw_v in executed_overrides.items():
        if (
            _to_logical_evidence(repo_root, raw_v) != norm
            and raw_v.replace("\\", "/") != norm
        ):
            continue
        src = Path(raw_k)
        if not src.is_absolute():
            src = repo_root / src
        try:
            src_res = src.resolve()
            src_res.relative_to(repo_root.resolve())
        except (ValueError, OSError):
            continue
        if src_res.is_file() and src_res.name.endswith(".ipd.md"):
            return True
    return False


def evaluate_backlog_autoclose(
    repo_root: Path | str,
    item_id6: str,
    *,
    triggering_plan_id6: Optional[str] = None,
    executed_overrides: Optional[Mapping[str, str]] = None,
    lane_carrier_ref: Optional[str] = None,
    lane_carrier_path: Optional[str] = None,
    policy_override: Optional[lifecycle_policy.PolicyOverride] = None,
    policy_allow: Optional[Sequence[str]] = None,
    policy_deny: Optional[Sequence[str]] = None,
    actor: str = DEFAULT_AUTOCLOSE_ACTOR,
    env: Optional[Mapping[str, str]] = None,
) -> BacklogCloseDecision:
    """Pure read-only predicate deciding whether a parent backlog item may auto-close to ``done``."""
    root = Path(repo_root)
    norm_id = _normalize_id(item_id6)
    eff_actor = (actor or "").strip() or DEFAULT_AUTOCLOSE_ACTOR
    eff_override = _merge_policy_override(policy_override, policy_allow, policy_deny)
    overrides = _normalize_overrides(root, executed_overrides)

    try:
        with (
            artifact_meta.scan_once(),
            artifact_meta.ephemeral_if_uninitialized(),
            selectors.scan_once(),
        ):
            item_path, item_text, item_state = _resolve_backlog_record(root, norm_id)
            if item_path is None:
                msg = f"backlog item {norm_id or item_id6!r} not found"
                return BacklogCloseDecision(
                    item_id6=norm_id or str(item_id6),
                    close=False,
                    item_path=None,
                    current_status=None,
                    evidence=None,
                    reason=msg,
                    diagnostics=(msg,),
                )
            if item_text is None:
                msg = f"backlog item {norm_id} could not be read"
                return BacklogCloseDecision(
                    item_id6=norm_id,
                    close=False,
                    item_path=item_path,
                    current_status=None,
                    evidence=None,
                    reason=msg,
                    diagnostics=(msg,),
                )

            current_status = _record_status_from(item_path, item_state, "backlog")
            if current_status not in ("open", "graduated"):
                msg = (
                    f"backlog item {norm_id} has status {current_status!r}; "
                    "auto-closeout applies only to 'open' or 'graduated' items"
                )
                return BacklogCloseDecision(
                    item_id6=norm_id,
                    close=False,
                    item_path=item_path,
                    current_status=current_status,
                    evidence=None,
                    reason=msg,
                    diagnostics=(msg,),
                )

            # Collect union of carriers from From-Backlog and Graduated-To Sets.
            carrier_paths: List[Path] = []
            seen_paths: Set[Path] = set()
            for p, _br in check_engine.find_from_backlog_artifacts(root, norm_id):
                rp = p.resolve()
                if rp not in seen_paths:
                    seen_paths.add(rp)
                    carrier_paths.append(rp)

            grad_sets = check_engine.read_source_graduated_to(
                root, norm_id, source_kind="backlog"
            )
            for p in _plans_in_sets(root, grad_sets):
                rp = p.resolve()
                if rp not in seen_paths:
                    seen_paths.add(rp)
                    carrier_paths.append(rp)

            carrier_paths.sort(key=lambda p: _rel_path(root, p))
            all_carriers = tuple(_rel_path(root, p) for p in carrier_paths)
            ipd_paths = [p for p in carrier_paths if p.name.endswith(".ipd.md")]
            other_paths = [p for p in carrier_paths if not p.name.endswith(".ipd.md")]

            if not ipd_paths:
                msg = (
                    f"backlog item {norm_id} has no linked IPD carriers "
                    "(zero-IPD items are not auto-closed)"
                )
                return BacklogCloseDecision(
                    item_id6=norm_id,
                    close=False,
                    item_path=item_path,
                    current_status=current_status,
                    evidence=None,
                    reason=msg,
                    diagnostics=(msg,),
                    carriers=all_carriers,
                )

            fields = getattr(item_state, "fields", None) or {}
            item_br = check_engine._meta_single_token(fields.get("blocks_release"))
            if item_br == "-":
                item_br = None

            carrier_eval = _evaluate_plan_carrier_set(
                root,
                ipd_paths,
                executed_overrides=overrides,
                triggering_plan_id6=triggering_plan_id6,
                preferred_release_gate=item_br,
            )

            # Check every linked spec / non-IPD carrier is implemented.
            unimplemented_specs: List[str] = []
            for other in other_paths:
                other_rel = _rel_path(root, other)
                if other_rel in overrides:
                    continue
                if not check_engine._carrier_is_executed(other):
                    unimplemented_specs.append(other_rel)

            if not carrier_eval.eligible or unimplemented_specs:
                diags = list(carrier_eval.diagnostics)
                if unimplemented_specs:
                    diags.append(
                        "linked spec carrier(s) not implemented: "
                        + ", ".join(sorted(unimplemented_specs))
                    )
                reason = "; ".join(diags)
                return BacklogCloseDecision(
                    item_id6=norm_id,
                    close=False,
                    item_path=item_path,
                    current_status=current_status,
                    evidence=None,
                    reason=reason,
                    diagnostics=tuple(diags),
                    carriers=all_carriers,
                )

            evidence_path = carrier_eval.evidence_path
            if not evidence_path:
                msg = f"backlog item {norm_id} has no selectable executed IPD evidence"
                return BacklogCloseDecision(
                    item_id6=norm_id,
                    close=False,
                    item_path=item_path,
                    current_status=current_status,
                    evidence=None,
                    reason=msg,
                    diagnostics=(msg,),
                    carriers=all_carriers,
                )

            # Release-gate preservation check (prevent un-gated carrier bypassing evaluate_blocking_close).
            if item_br:
                if (
                    carrier_eval.evidence_blocks_release is None
                    or not check_engine._same_release(
                        root, carrier_eval.evidence_blocks_release, item_br
                    )
                ):
                    msg = (
                        f"backlog item {norm_id} carries Blocks-Release: {item_br}, but selected "
                        f"executed carrier {evidence_path} does not carry the matching release gate"
                    )
                    return BacklogCloseDecision(
                        item_id6=norm_id,
                        close=False,
                        item_path=item_path,
                        current_status=current_status,
                        evidence=evidence_path,
                        reason=msg,
                        diagnostics=(msg,),
                        carriers=all_carriers,
                    )

                close_verdict = check_engine.evaluate_blocking_close(
                    root,
                    item_path,
                    "done",
                    evidence=evidence_path,
                    item_state=item_state,
                    lane_carrier_ref=lane_carrier_ref,
                    lane_carrier_path=lane_carrier_path,
                    policy_override=eff_override,
                    actor=eff_actor,
                )
                if not close_verdict.legitimate:
                    msg = f"release-gate close check refused backlog {norm_id}: {close_verdict.reason}"
                    return BacklogCloseDecision(
                        item_id6=norm_id,
                        close=False,
                        item_path=item_path,
                        current_status=current_status,
                        evidence=evidence_path,
                        reason=msg,
                        diagnostics=(msg,),
                        carriers=all_carriers,
                    )

            # Pre-evaluate lifecycle automation policy before any write.
            policy_verdict = lifecycle_policy.evaluate_transition(
                "backlog",
                current_status,
                "done",
                lifecycle_policy.ConditionState(is_automated=True),
                lambda: config.read_lifecycle_automation_policy(root),
                eff_override,
                actor=eff_actor,
            )
            if not policy_verdict.permitted:
                msg = f"lifecycle policy refused backlog {norm_id} ({current_status} -> done): {policy_verdict.reason}"
                return BacklogCloseDecision(
                    item_id6=norm_id,
                    close=False,
                    item_path=item_path,
                    current_status=current_status,
                    evidence=evidence_path,
                    reason=msg,
                    diagnostics=(msg,),
                    carriers=all_carriers,
                    policy_verdict=policy_verdict,
                )

            return BacklogCloseDecision(
                item_id6=norm_id,
                close=True,
                item_path=item_path,
                current_status=current_status,
                evidence=evidence_path,
                reason=f"all linked carriers satisfied; evidence: {evidence_path}",
                diagnostics=(),
                carriers=all_carriers,
                policy_verdict=policy_verdict,
            )
    except Exception as exc:  # noqa: BLE001 - fail closed on any unreadable record/tree
        msg = (
            f"backlog auto-closeout evaluation failed for {norm_id or item_id6}: {exc}"
        )
        return BacklogCloseDecision(
            item_id6=norm_id or str(item_id6),
            close=False,
            item_path=None,
            current_status=None,
            evidence=None,
            reason=msg,
            diagnostics=(msg,),
        )


def evaluate_spec_autoclose(
    repo_root: Path | str,
    spec_id6: str,
    *,
    triggering_plan_id6: Optional[str] = None,
    executed_overrides: Optional[Mapping[str, str]] = None,
    lane_repo: Optional[Path | str] = None,
    policy_override: Optional[lifecycle_policy.PolicyOverride] = None,
    policy_allow: Optional[Sequence[str]] = None,
    policy_deny: Optional[Sequence[str]] = None,
    actor: str = DEFAULT_AUTOCLOSE_ACTOR,
    env: Optional[Mapping[str, str]] = None,
) -> SpecCloseDecision:
    """Pure read-only predicate deciding whether a parent specification may advance to ``implemented``."""
    root = Path(repo_root)
    norm_id = _normalize_id(spec_id6)
    eff_actor = (actor or "").strip() or DEFAULT_AUTOCLOSE_ACTOR
    eff_override = _merge_policy_override(policy_override, policy_allow, policy_deny)
    overrides = _normalize_overrides(root, executed_overrides)
    eff_lane_repo = Path(lane_repo) if lane_repo is not None else None

    try:
        with (
            artifact_meta.scan_once(),
            artifact_meta.ephemeral_if_uninitialized(),
            selectors.scan_once(),
        ):
            spec_path, spec_text, spec_state = _resolve_spec_record(root, norm_id)
            if spec_path is None:
                msg = f"spec {norm_id or spec_id6!r} not found"
                return SpecCloseDecision(
                    spec_id6=norm_id or str(spec_id6),
                    close=False,
                    spec_path=None,
                    current_status=None,
                    evidence=None,
                    reason=msg,
                    diagnostics=(msg,),
                    finding_code="SPEC-IMPLEMENTED-TRANSITION",
                )
            if spec_text is None:
                msg = f"spec {norm_id} could not be read"
                return SpecCloseDecision(
                    spec_id6=norm_id,
                    close=False,
                    spec_path=spec_path,
                    current_status=None,
                    evidence=None,
                    reason=msg,
                    diagnostics=(msg,),
                    finding_code="SPEC-IMPLEMENTED-TRANSITION",
                )

            current_status = _record_status_from(spec_path, spec_state, "specs")
            if current_status not in ("approved", "implementing"):
                msg = (
                    f"spec {norm_id} has status {current_status!r}; "
                    "auto-closeout applies only to 'approved' or 'implementing' specs"
                )
                return SpecCloseDecision(
                    spec_id6=norm_id,
                    close=False,
                    spec_path=spec_path,
                    current_status=current_status,
                    evidence=None,
                    reason=msg,
                    diagnostics=(msg,),
                    finding_code="SPEC-IMPLEMENTED-TRANSITION",
                )

            # Collect union of linked implementing plans from From-Spec and Graduated-To Sets.
            ipd_paths: List[Path] = []
            seen_paths: Set[Path] = set()
            for p in _find_from_spec_plans_all(root, norm_id):
                rp = p.resolve()
                if rp not in seen_paths:
                    seen_paths.add(rp)
                    ipd_paths.append(rp)

            grad_sets = check_engine.read_source_graduated_to(
                root, norm_id, source_kind="spec"
            )
            for p in _plans_in_sets(root, grad_sets):
                rp = p.resolve()
                if rp not in seen_paths:
                    seen_paths.add(rp)
                    ipd_paths.append(rp)

            ipd_paths.sort(key=lambda p: _rel_path(root, p))
            all_carriers = tuple(_rel_path(root, p) for p in ipd_paths)
            if not ipd_paths:
                msg = f"spec {norm_id} has no linked implementing plans"
                return SpecCloseDecision(
                    spec_id6=norm_id,
                    close=False,
                    spec_path=spec_path,
                    current_status=current_status,
                    evidence=None,
                    reason=msg,
                    diagnostics=(msg,),
                    carriers=(),
                    finding_code="SPEC-LINKED-PLANS",
                )

            carrier_eval = _evaluate_plan_carrier_set(
                root,
                ipd_paths,
                executed_overrides=overrides,
                triggering_plan_id6=triggering_plan_id6,
            )
            if not carrier_eval.eligible:
                return SpecCloseDecision(
                    spec_id6=norm_id,
                    close=False,
                    spec_path=spec_path,
                    current_status=current_status,
                    evidence=None,
                    reason=carrier_eval.reason,
                    diagnostics=carrier_eval.diagnostics,
                    carriers=all_carriers,
                    finding_code="SPEC-CHILD-OUTCOMES",
                )

            # Refuse unresolved [Deferred] requirement/acceptance IDs.
            deferred_refusal = specs._deferred_ids_refusal(spec_path, spec_text)
            if deferred_refusal is not None:
                return SpecCloseDecision(
                    spec_id6=norm_id,
                    close=False,
                    spec_path=spec_path,
                    current_status=current_status,
                    evidence=carrier_eval.evidence_path,
                    reason=deferred_refusal,
                    diagnostics=(deferred_refusal,),
                    carriers=all_carriers,
                    finding_code="SPEC-IMPLEMENTED-EVIDENCE",
                )

            # Check requirement/acceptance TRACE coverage across executed plans from BOTH
            # from_spec and graduated_to (honoring executed_overrides and lane_repo).
            trace_paths: List[Path] = []
            for ep in carrier_eval.executed_paths:
                ep_rel = _rel_path(root, ep)
                if eff_lane_repo is not None and ep_rel in overrides:
                    lane_cand = (eff_lane_repo / overrides[ep_rel]).resolve()
                    if lane_cand.is_file():
                        trace_paths.append(lane_cand)
                        continue
                trace_paths.append(ep)
            cov = production_checks._compute_spec_trace_coverage(
                root, norm_id, produced_paths=tuple(trace_paths)
            )
            if cov.is_traceable:
                uncited = sorted(cov.uncovered_reqs | cov.uncovered_acs)
                if uncited:
                    msg = (
                        f"spec {norm_id} has uncited mandatory TRACE ID(s) across executed "
                        f"implementing plans: {', '.join(uncited)}"
                    )
                    return SpecCloseDecision(
                        spec_id6=norm_id,
                        close=False,
                        spec_path=spec_path,
                        current_status=current_status,
                        evidence=carrier_eval.evidence_path,
                        reason=msg,
                        diagnostics=(msg,),
                        carriers=all_carriers,
                        finding_code="SPEC-IMPLEMENTED-EVIDENCE",
                    )

            evidence_path = carrier_eval.evidence_path
            if not evidence_path:
                msg = f"spec {norm_id} has no selectable executed IPD evidence"
                return SpecCloseDecision(
                    spec_id6=norm_id,
                    close=False,
                    spec_path=spec_path,
                    current_status=current_status,
                    evidence=None,
                    reason=msg,
                    diagnostics=(msg,),
                    carriers=all_carriers,
                    finding_code="SPEC-IMPLEMENTED-EVIDENCE",
                )

            override_targets = {
                _to_logical_evidence(root, v) for v in overrides.values()
            } | {v.replace("\\", "/") for v in overrides.values()}
            if evidence_path in override_targets:
                ev_ok = _override_evidence_resolvable(
                    root,
                    spec_path,
                    evidence_path,
                    executed_overrides=overrides,
                    lane_repo=eff_lane_repo,
                )
            else:
                ev_ok = specs._evidence_resolvable(
                    spec_path, evidence_path, repo_root=root
                )
            if not ev_ok:
                msg = (
                    f"spec {norm_id} evidence {evidence_path!r} is not a resolvable "
                    "executed IPD path"
                )
                return SpecCloseDecision(
                    spec_id6=norm_id,
                    close=False,
                    spec_path=spec_path,
                    current_status=current_status,
                    evidence=evidence_path,
                    reason=msg,
                    diagnostics=(msg,),
                    carriers=all_carriers,
                    finding_code="SPEC-IMPLEMENTED-EVIDENCE",
                )

            required_steps: Tuple[Tuple[str, str], ...] = (
                (("approved", "implementing"), ("implementing", "implemented"))
                if current_status == "approved"
                else (("implementing", "implemented"),)
            )

            # Pre-evaluate lifecycle policy for EVERY required step BEFORE any write,
            # so a refusal on ->implemented never leaves an approved spec at implementing.
            policy_loader = lambda: config.read_lifecycle_automation_policy(root)  # noqa: E731
            verdicts: List[lifecycle_policy.PolicyVerdict] = []
            for src_status, dst_status in required_steps:
                verdict = lifecycle_policy.evaluate_transition(
                    "spec",
                    src_status,
                    dst_status,
                    lifecycle_policy.ConditionState(is_automated=True),
                    policy_loader,
                    eff_override,
                    actor=eff_actor,
                )
                verdicts.append(verdict)
                if not verdict.permitted:
                    msg = (
                        f"lifecycle policy refused spec {norm_id} "
                        f"({src_status} -> {dst_status}): {verdict.reason}"
                    )
                    return SpecCloseDecision(
                        spec_id6=norm_id,
                        close=False,
                        spec_path=spec_path,
                        current_status=current_status,
                        evidence=evidence_path,
                        reason=msg,
                        diagnostics=(msg,),
                        carriers=all_carriers,
                        required_steps=required_steps,
                        policy_verdicts=tuple(verdicts),
                        finding_code="SPEC-IMPLEMENTED-TRANSITION",
                    )

            return SpecCloseDecision(
                spec_id6=norm_id,
                close=True,
                spec_path=spec_path,
                current_status=current_status,
                evidence=evidence_path,
                reason=f"all linked plans satisfied; evidence: {evidence_path}",
                diagnostics=(),
                carriers=all_carriers,
                required_steps=required_steps,
                policy_verdicts=tuple(verdicts),
                finding_code=None,
            )
    except Exception as exc:  # noqa: BLE001 - fail closed on any unreadable record/tree
        msg = f"spec auto-closeout evaluation failed for {norm_id or spec_id6}: {exc}"
        return SpecCloseDecision(
            spec_id6=norm_id or str(spec_id6),
            close=False,
            spec_path=None,
            current_status=None,
            evidence=None,
            reason=msg,
            diagnostics=(msg,),
            finding_code="SPEC-IMPLEMENTED-TRANSITION",
        )


# --------------------------------------------------------------------------------------
# In-process transition and worktree-commit performers (E-03)
# --------------------------------------------------------------------------------------


def _run_git(repo: Path, args: Sequence[str]) -> Tuple[int, str, str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _evidence_commit_sha(
    repo_root: Path, evidence_path: Optional[str]
) -> Optional[str]:
    """Return the latest git commit SHA touching ``evidence_path`` (or HEAD), or ``None``."""
    if evidence_path:
        rc, out, _ = _run_git(
            repo_root, ["log", "-n", "1", "--format=%H", "--", evidence_path]
        )
        sha = out.strip()
        if rc == 0 and sha:
            return sha
    rc_h, out_h, _ = _run_git(repo_root, ["rev-parse", "HEAD"])
    sha_h = out_h.strip()
    return sha_h if rc_h == 0 and sha_h else None


def _build_status_set_namespace(
    *,
    repo_root: Path,
    actor: str,
    message: str,
    evidence: Optional[str],
    policy_override: lifecycle_policy.PolicyOverride,
    run_id: Optional[str],
    gate_root: Optional[Path] = None,
    lane_carrier_ref: Optional[str] = None,
    lane_carrier_path: Optional[str] = None,
) -> argparse.Namespace:
    return argparse.Namespace(
        dir=str(repo_root),
        no_commit=True,
        commit=False,
        yes=True,
        dry_run=False,
        actor=actor,
        message=message,
        evidence=evidence,
        policy_allow=list(policy_override.allow) if policy_override.allow else None,
        policy_deny=list(policy_override.deny) if policy_override.deny else None,
        by_human=False,
        run_id=run_id,
        gate_dir=str(gate_root) if gate_root is not None else None,
        lane_carrier_ref=lane_carrier_ref,
        lane_carrier_path=lane_carrier_path,
        agent=False,
        as_agent=False,
        json=False,
        quiet=True,
        force=False,
    )


def _run_status_set_in_process(
    raw_args: List[str],
    *,
    scoped_type: str,
    write_repo: Path,
    args: argparse.Namespace,
    gate_root: Optional[Path] = None,
    lane_carrier_ref: Optional[str] = None,
    lane_carrier_path: Optional[str] = None,
) -> Tuple[int, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    silent_term = Term(stream=out_buf, color=False, unicode=False)
    artifact_meta.drop_scan_freshness()
    with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
        rc = status_set.run_set_command(
            raw_args,
            scoped_type=scoped_type,
            repo_root=write_repo,
            args=args,
            term=silent_term,
            gate_root=gate_root,
            lane_carrier_ref=lane_carrier_ref,
            lane_carrier_path=lane_carrier_path,
        )
    artifact_meta.drop_scan_freshness()
    combined = "\n".join(
        s for s in (err_buf.getvalue().strip(), out_buf.getvalue().strip()) if s
    )
    return rc, combined


def _collect_touched_paths(
    write_repo: Path,
    old_path: Optional[Path],
    new_path: Optional[Path],
    log_path: Optional[Path],
    old_log_bytes: Optional[bytes],
) -> Tuple[str, ...]:
    touched: List[str] = []

    def _add(p: Optional[Path]) -> None:
        if p is None:
            return
        if p.name in _IGNORED_SIDECAR_NAMES:
            return
        rel = _rel_path(write_repo, p)
        if rel and rel not in touched:
            touched.append(rel)

    if old_path is not None and new_path is not None:
        try:
            moved = old_path.resolve() != new_path.resolve()
        except OSError:
            moved = old_path != new_path
        if moved:
            _add(old_path)
            _add(new_path)
        else:
            _add(new_path)
    elif new_path is not None:
        _add(new_path)

    if log_path is not None and log_path.is_file():
        try:
            new_log_bytes = log_path.read_bytes()
        except OSError:
            new_log_bytes = None
        if new_log_bytes != old_log_bytes:
            _add(log_path)

    return tuple(touched)


def _land_in_coordinator_worktree(
    repo_root: Path,
    *,
    label: str,
    commit_message: str,
    run_id: Optional[str],
    triggering_plan_id6: Optional[str],
    apply_in_tree: Callable[[Path], AutoCloseItemResult],
    max_raced_attempts: int = 5,
    rebuild_on_race: bool = True,
) -> AutoCloseItemResult:
    """Apply a transition inside a throwaway coordinator worktree, commit, and fast-forward land."""
    rc_head, _, err_head = _run_git(repo_root, ["rev-parse", "HEAD"])
    if rc_head != 0:
        msg = f"worktree commit mode requires a git repository with HEAD: {err_head.strip()}"
        return AutoCloseItemResult(
            artifact_type="",
            id6="",
            closed=False,
            previous_status=None,
            new_status=None,
            evidence=None,
            commit_sha=None,
            touched_paths=(),
            reason=msg,
            diagnostics=(msg,),
        )

    trailers = git_commit_helper.run_item_trailers(run_id, triggering_plan_id6)
    attempts = 0
    last_result: Optional[AutoCloseItemResult] = None
    last_landing: Any = None

    def _attempt() -> Tuple[bool, Any]:
        nonlocal attempts, last_result, last_landing
        if attempts >= max_raced_attempts:
            return True, "raced-exhausted"
        attempts += 1

        rc_base, base_out, base_err = _run_git(repo_root, ["rev-parse", "HEAD"])
        if rc_base != 0:
            msg = f"could not resolve HEAD before coordinator worktree: {base_err.strip()}"
            last_result = AutoCloseItemResult(
                artifact_type="",
                id6="",
                closed=False,
                previous_status=None,
                new_status=None,
                evidence=None,
                commit_sha=None,
                touched_paths=(),
                reason=msg,
                diagnostics=(msg,),
            )
            return True, "head-error"
        cur_base = base_out.strip()

        with commit_lock.coordinator_worktree(
            repo_root, label=label, base=cur_base
        ) as coord:
            item_res = apply_in_tree(coord.path)
            last_result = item_res
            if not item_res.closed:
                return True, "not-closed"

            commit_paths = [
                p
                for p in item_res.touched_paths
                if Path(p).name not in _IGNORED_SIDECAR_NAMES
            ]
            if not commit_paths:
                msg = "closeout produced no committable paths in coordinator worktree"
                last_result = AutoCloseItemResult(
                    artifact_type=item_res.artifact_type,
                    id6=item_res.id6,
                    closed=False,
                    previous_status=item_res.previous_status,
                    new_status=item_res.previous_status,
                    evidence=item_res.evidence,
                    commit_sha=None,
                    touched_paths=(),
                    reason=msg,
                    diagnostics=(msg,),
                )
                return True, "no-paths"

            outcome = git_commit_helper.offer_commit(
                coord.path,
                commit_paths,
                message=commit_message,
                assume_yes=True,
                interactive=False,
                trailers=trailers,
            )
            if (
                outcome.status != git_commit_helper.STATUS_COMMITTED
                or not outcome.commit
            ):
                msg = f"coordinator worktree commit failed ({outcome.status}): {outcome.detail}"
                last_result = AutoCloseItemResult(
                    artifact_type=item_res.artifact_type,
                    id6=item_res.id6,
                    closed=False,
                    previous_status=item_res.previous_status,
                    new_status=item_res.previous_status,
                    evidence=item_res.evidence,
                    commit_sha=None,
                    touched_paths=(),
                    reason=msg,
                    diagnostics=(msg,),
                )
                return True, "commit-failed"

            commit_sha = outcome.commit
            landing = ipd_lifecycle.land_worktree_commit(
                repo_root, commit_sha, expected_base=cur_base
            )
            last_landing = landing
            if landing.status == ipd_lifecycle.RECONCILED_OK:
                artifact_meta.drop_scan_freshness()
                last_result = AutoCloseItemResult(
                    artifact_type=item_res.artifact_type,
                    id6=item_res.id6,
                    closed=True,
                    previous_status=item_res.previous_status,
                    new_status=item_res.new_status,
                    evidence=item_res.evidence,
                    commit_sha=commit_sha,
                    touched_paths=tuple(commit_paths),
                    reason=item_res.reason,
                    diagnostics=item_res.diagnostics,
                )
                return True, "ok"

            if landing.status == ipd_lifecycle.RECONCILED_REFUSED:
                msg = f"fast-forward landing refused: {landing.detail}"
                last_result = AutoCloseItemResult(
                    artifact_type=item_res.artifact_type,
                    id6=item_res.id6,
                    closed=False,
                    previous_status=item_res.previous_status,
                    new_status=item_res.previous_status,
                    evidence=item_res.evidence,
                    commit_sha=None,
                    touched_paths=(),
                    reason=msg,
                    diagnostics=(msg,),
                )
                return True, "refused"

            if landing.status == ipd_lifecycle.RECONCILED_RACED:
                if not rebuild_on_race or attempts >= max_raced_attempts:
                    return True, "raced-exhausted"
                return False, landing

            msg = f"unexpected landing status {landing.status}: {landing.detail}"
            last_result = AutoCloseItemResult(
                artifact_type=item_res.artifact_type,
                id6=item_res.id6,
                closed=False,
                previous_status=item_res.previous_status,
                new_status=item_res.previous_status,
                evidence=item_res.evidence,
                commit_sha=None,
                touched_paths=(),
                reason=msg,
                diagnostics=(msg,),
            )
            return True, "unexpected"

    wait_res = contention_wait.wait_until(
        _attempt,
        what=f"coordinator autoclose landing for {label}",
        holder=lambda: (
            f"new tip {_run_git(repo_root, ['rev-parse', '--short', 'HEAD'])[1].strip()}"
        ),
        timeout=contention_wait.TIMEOUT_SECONDS,
        poll=contention_wait.POLL_SECONDS,
        report_every=contention_wait.REPORT_SECONDS,
    )

    if wait_res.value == "raced-exhausted" or (
        not wait_res.ok and last_landing is not None
    ):
        detail = last_landing.detail if last_landing is not None else wait_res.detail
        msg = f"fast-forward landing raced: {detail} (exhausted {attempts} attempts)"
        base = last_result
        return AutoCloseItemResult(
            artifact_type=base.artifact_type if base else "",
            id6=base.id6 if base else "",
            closed=False,
            previous_status=base.previous_status if base else None,
            new_status=base.previous_status if base else None,
            evidence=base.evidence if base else None,
            commit_sha=None,
            touched_paths=(),
            reason=msg,
            diagnostics=(msg,),
        )

    assert last_result is not None
    return last_result


def close_backlog_autoclose(
    repo_root: Path | str,
    item_id6: str,
    *,
    triggering_plan_id6: Optional[str] = None,
    write_repo: Optional[Path | str] = None,
    commit_mode: str = "worktree",
    executed_overrides: Optional[Mapping[str, str]] = None,
    lane_carrier_ref: Optional[str] = None,
    lane_carrier_path: Optional[str] = None,
    policy_override: Optional[lifecycle_policy.PolicyOverride] = None,
    policy_allow: Optional[Sequence[str]] = None,
    policy_deny: Optional[Sequence[str]] = None,
    actor: str = DEFAULT_AUTOCLOSE_ACTOR,
    run_id: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    max_raced_attempts: int = 5,
    rebuild_on_race: bool = True,
) -> AutoCloseItemResult:
    """Deterministically close one parent backlog item to ``done`` if eligible.

    Registered under ``lifecycle_policy.AUTOMATED_TRANSITION_INVENTORY`` site
    ``autoclose.close_backlog_item``. Refuses fail-closed under ``AW_EXECUTION_ROLE=worker``.
    """
    if commit_mode not in ("defer", "worktree"):
        raise ValueError(
            f"commit_mode must be 'defer' or 'worktree', got {commit_mode!r}"
        )

    root = Path(repo_root)
    norm_id = _normalize_id(item_id6) or str(item_id6)
    eff_actor = (actor or "").strip() or DEFAULT_AUTOCLOSE_ACTOR
    eff_override = _merge_policy_override(policy_override, policy_allow, policy_deny)
    eff_env = os.environ if env is None else env

    if ipd_lifecycle.worker_role_active(eff_env):
        msg = (
            f"refusing backlog auto-closeout for {norm_id} under worker-role invariant C-8 "
            "(AW_EXECUTION_ROLE=worker)"
        )
        return AutoCloseItemResult(
            artifact_type="backlog",
            id6=norm_id,
            closed=False,
            previous_status=None,
            new_status=None,
            evidence=None,
            commit_sha=None,
            touched_paths=(),
            reason=msg,
            diagnostics=(msg,),
        )

    # Guard through module attribute lookup so behavioral inventory spies observe this site.
    lifecycle_policy.assert_registered_site(SITE_BACKLOG_CLOSE)

    def _apply_defer(
        eval_root: Path, target_write_repo: Path, target_gate_root: Path
    ) -> AutoCloseItemResult:
        decision = evaluate_backlog_autoclose(
            eval_root,
            norm_id,
            triggering_plan_id6=triggering_plan_id6,
            executed_overrides=executed_overrides,
            lane_carrier_ref=lane_carrier_ref,
            lane_carrier_path=lane_carrier_path,
            policy_override=eff_override,
            actor=eff_actor,
            env=eff_env,
        )
        if not decision.close:
            return AutoCloseItemResult(
                artifact_type="backlog",
                id6=decision.item_id6,
                closed=False,
                previous_status=decision.current_status,
                new_status=decision.current_status,
                evidence=decision.evidence,
                commit_sha=None,
                touched_paths=(),
                reason=decision.reason,
                diagnostics=decision.diagnostics,
            )

        old_path, _, _ = _resolve_backlog_record(target_write_repo, decision.item_id6)
        log_path = _meta_log_path_for(target_write_repo, decision.item_id6)
        old_log_bytes = (
            log_path.read_bytes()
            if (log_path is not None and log_path.is_file())
            else None
        )

        trigger_clause = (
            f" after plan {triggering_plan_id6}" if triggering_plan_id6 else ""
        )
        ev_sha = _evidence_commit_sha(target_write_repo, decision.evidence)
        sha_clause = f" (commit {ev_sha[:12]})" if ev_sha else ""
        msg = (
            f"auto-closed backlog {decision.item_id6}{trigger_clause}; "
            f"evidence: {decision.evidence}{sha_clause}"
        )
        ns = _build_status_set_namespace(
            repo_root=target_write_repo,
            actor=eff_actor,
            message=msg,
            evidence=decision.evidence,
            policy_override=eff_override,
            run_id=run_id,
            gate_root=target_gate_root,
            lane_carrier_ref=lane_carrier_ref,
            lane_carrier_path=lane_carrier_path,
        )
        rc, output = _run_status_set_in_process(
            ["done", decision.item_id6],
            scoped_type="backlog",
            write_repo=target_write_repo,
            args=ns,
            gate_root=target_gate_root,
            lane_carrier_ref=lane_carrier_ref,
            lane_carrier_path=lane_carrier_path,
        )
        if rc != 0:
            err_msg = (
                f"status_set refused backlog {decision.item_id6} -> done (exit {rc}): "
                f"{output or 'no diagnostic output'}"
            )
            return AutoCloseItemResult(
                artifact_type="backlog",
                id6=decision.item_id6,
                closed=False,
                previous_status=decision.current_status,
                new_status=decision.current_status,
                evidence=decision.evidence,
                commit_sha=None,
                touched_paths=(),
                reason=err_msg,
                diagnostics=(err_msg,),
            )

        new_path, _, new_state = _resolve_backlog_record(
            target_write_repo, decision.item_id6
        )
        new_status = (
            _record_status_from(new_path, new_state, "backlog")
            if new_path is not None
            else None
        )
        touched = _collect_touched_paths(
            target_write_repo, old_path, new_path, log_path, old_log_bytes
        )
        return AutoCloseItemResult(
            artifact_type="backlog",
            id6=decision.item_id6,
            closed=new_status == "done",
            previous_status=decision.current_status,
            new_status=new_status,
            evidence=decision.evidence,
            commit_sha=None,
            touched_paths=touched,
            reason=decision.reason,
            diagnostics=(),
        )

    if commit_mode == "defer":
        eff_write = Path(write_repo) if write_repo is not None else root
        return _apply_defer(root, eff_write, root)

    # Pre-check read-only before paying coordinator worktree setup cost when ineligible.
    pre_decision = evaluate_backlog_autoclose(
        root,
        norm_id,
        triggering_plan_id6=triggering_plan_id6,
        executed_overrides=executed_overrides,
        lane_carrier_ref=lane_carrier_ref,
        lane_carrier_path=lane_carrier_path,
        policy_override=eff_override,
        actor=eff_actor,
        env=eff_env,
    )
    if not pre_decision.close:
        return AutoCloseItemResult(
            artifact_type="backlog",
            id6=pre_decision.item_id6,
            closed=False,
            previous_status=pre_decision.current_status,
            new_status=pre_decision.current_status,
            evidence=pre_decision.evidence,
            commit_sha=None,
            touched_paths=(),
            reason=pre_decision.reason,
            diagnostics=pre_decision.diagnostics,
        )

    trigger_part = f" (plan {triggering_plan_id6})" if triggering_plan_id6 else ""
    commit_msg = (
        f"chore(autoclose): close backlog {pre_decision.item_id6} to done{trigger_part}\n\n"
        f"Evidence: {pre_decision.evidence}\n"
        f"Actor: {eff_actor}"
    )
    res = _land_in_coordinator_worktree(
        root,
        label=f"backlog-{pre_decision.item_id6}",
        commit_message=commit_msg,
        run_id=run_id,
        triggering_plan_id6=triggering_plan_id6,
        apply_in_tree=lambda coord_path: _apply_defer(
            coord_path, coord_path, coord_path
        ),
        max_raced_attempts=max_raced_attempts,
        rebuild_on_race=rebuild_on_race,
    )
    if not res.artifact_type:
        res = AutoCloseItemResult(
            artifact_type="backlog",
            id6=pre_decision.item_id6,
            closed=res.closed,
            previous_status=pre_decision.current_status,
            new_status=res.new_status or pre_decision.current_status,
            evidence=pre_decision.evidence,
            commit_sha=res.commit_sha,
            touched_paths=res.touched_paths,
            reason=res.reason,
            diagnostics=res.diagnostics,
        )
    return res


def close_spec_autoclose(
    repo_root: Path | str,
    spec_id6: str,
    *,
    triggering_plan_id6: Optional[str] = None,
    write_repo: Optional[Path | str] = None,
    commit_mode: str = "worktree",
    executed_overrides: Optional[Mapping[str, str]] = None,
    lane_repo: Optional[Path | str] = None,
    policy_override: Optional[lifecycle_policy.PolicyOverride] = None,
    policy_allow: Optional[Sequence[str]] = None,
    policy_deny: Optional[Sequence[str]] = None,
    actor: str = DEFAULT_AUTOCLOSE_ACTOR,
    run_id: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    max_raced_attempts: int = 5,
    rebuild_on_race: bool = True,
) -> AutoCloseItemResult:
    """Deterministically advance one parent specification to ``implemented`` if eligible.

    Registered under ``lifecycle_policy.AUTOMATED_TRANSITION_INVENTORY`` sites
    ``autoclose.spec_implementing`` and ``autoclose.spec_implemented``. Refuses fail-closed
    under ``AW_EXECUTION_ROLE=worker``.
    """
    if commit_mode not in ("defer", "worktree"):
        raise ValueError(
            f"commit_mode must be 'defer' or 'worktree', got {commit_mode!r}"
        )

    root = Path(repo_root)
    norm_id = _normalize_id(spec_id6) or str(spec_id6)
    eff_actor = (actor or "").strip() or DEFAULT_AUTOCLOSE_ACTOR
    eff_override = _merge_policy_override(policy_override, policy_allow, policy_deny)
    eff_env = os.environ if env is None else env

    if ipd_lifecycle.worker_role_active(eff_env):
        msg = (
            f"refusing spec auto-closeout for {norm_id} under worker-role invariant C-8 "
            "(AW_EXECUTION_ROLE=worker)"
        )
        return AutoCloseItemResult(
            artifact_type="spec",
            id6=norm_id,
            closed=False,
            previous_status=None,
            new_status=None,
            evidence=None,
            commit_sha=None,
            touched_paths=(),
            reason=msg,
            diagnostics=(msg,),
        )

    def _refusal_diagnostics(
        eval_root: Path, decision: SpecCloseDecision
    ) -> Tuple[str, ...]:
        """Invoke the matching Section 4.8 verifier on pre-close refusal and keep diagnostics."""
        code = decision.finding_code
        verifier_findings: List[Tuple[str, str, str]] = []
        if code == "SPEC-LINKED-PLANS":
            verifier_findings = production_checks.spec_linked_plans(
                eval_root, decision.spec_id6
            )
        elif code == "SPEC-CHILD-OUTCOMES":
            verifier_findings = production_checks.spec_child_outcomes(
                eval_root, decision.spec_id6
            )
        elif code == "SPEC-IMPLEMENTED-EVIDENCE":
            verifier_findings = production_checks.spec_implemented_evidence(
                eval_root, decision.spec_id6, run_id=run_id or "<run-id>"
            )
        elif code == "SPEC-IMPLEMENTED-TRANSITION":
            verifier_findings = production_checks.spec_implemented_transition(
                eval_root, decision.spec_id6, run_id=run_id or "<run-id>"
            )
        if not verifier_findings:
            return decision.diagnostics
        merged = list(decision.diagnostics)
        for _f_code, _f_id, f_msg in verifier_findings:
            if f_msg not in merged:
                merged.append(f_msg)
        return tuple(merged)

    def _apply_defer(eval_root: Path, target_write_repo: Path) -> AutoCloseItemResult:
        decision = evaluate_spec_autoclose(
            eval_root,
            norm_id,
            triggering_plan_id6=triggering_plan_id6,
            executed_overrides=executed_overrides,
            lane_repo=lane_repo,
            policy_override=eff_override,
            actor=eff_actor,
            env=eff_env,
        )
        if not decision.close:
            return AutoCloseItemResult(
                artifact_type="spec",
                id6=decision.spec_id6,
                closed=False,
                previous_status=decision.current_status,
                new_status=decision.current_status,
                evidence=decision.evidence,
                commit_sha=None,
                touched_paths=(),
                reason=decision.reason,
                diagnostics=_refusal_diagnostics(eval_root, decision),
            )

        # Register-check every required site before mutating anything.
        for _src, dst in decision.required_steps:
            site_id = (
                SITE_SPEC_IMPLEMENTING
                if dst == "implementing"
                else SITE_SPEC_IMPLEMENTED
            )
            lifecycle_policy.assert_registered_site(site_id)

        old_path, _, _ = _resolve_spec_record(target_write_repo, decision.spec_id6)
        log_path = _meta_log_path_for(target_write_repo, decision.spec_id6)
        old_log_bytes = (
            log_path.read_bytes()
            if (log_path is not None and log_path.is_file())
            else None
        )

        trigger_clause = (
            f" after plan {triggering_plan_id6}" if triggering_plan_id6 else ""
        )
        for _src, dst in decision.required_steps:
            step_evidence = decision.evidence if dst == "implemented" else None
            msg = (
                f"auto-advanced spec {decision.spec_id6} to {dst}{trigger_clause}; "
                f"evidence: {decision.evidence}"
            )
            ns = _build_status_set_namespace(
                repo_root=target_write_repo,
                actor=eff_actor,
                message=msg,
                evidence=step_evidence,
                policy_override=eff_override,
                run_id=run_id,
            )
            rc, output = _run_status_set_in_process(
                [dst, decision.spec_id6],
                scoped_type="specs",
                write_repo=target_write_repo,
                args=ns,
            )
            if rc != 0:
                err_msg = (
                    f"status_set refused spec {decision.spec_id6} -> {dst} (exit {rc}): "
                    f"{output or 'no diagnostic output'}"
                )
                cur_path, _, cur_state = _resolve_spec_record(
                    target_write_repo, decision.spec_id6
                )
                cur_status = (
                    _record_status_from(cur_path, cur_state, "specs")
                    if cur_path is not None
                    else decision.current_status
                )
                return AutoCloseItemResult(
                    artifact_type="spec",
                    id6=decision.spec_id6,
                    closed=False,
                    previous_status=decision.current_status,
                    new_status=cur_status,
                    evidence=decision.evidence,
                    commit_sha=None,
                    touched_paths=(),
                    reason=err_msg,
                    diagnostics=(err_msg,),
                )

        new_path, _, new_state = _resolve_spec_record(
            target_write_repo, decision.spec_id6
        )
        new_status = (
            _record_status_from(new_path, new_state, "specs")
            if new_path is not None
            else None
        )
        touched = _collect_touched_paths(
            target_write_repo, old_path, new_path, log_path, old_log_bytes
        )
        post_findings: List[Tuple[str, str, str]] = []
        if new_status == "implemented":
            post_findings = production_checks.spec_implemented_transition(
                target_write_repo,
                decision.spec_id6,
                run_id=run_id or "<run-id>",
            )
        if post_findings:
            post_diags = tuple(f_msg for _fc, _fid, f_msg in post_findings)
            return AutoCloseItemResult(
                artifact_type="spec",
                id6=decision.spec_id6,
                closed=False,
                previous_status=decision.current_status,
                new_status=new_status,
                evidence=decision.evidence,
                commit_sha=None,
                touched_paths=touched,
                reason=post_diags[0],
                diagnostics=post_diags,
            )
        return AutoCloseItemResult(
            artifact_type="spec",
            id6=decision.spec_id6,
            closed=new_status == "implemented",
            previous_status=decision.current_status,
            new_status=new_status,
            evidence=decision.evidence,
            commit_sha=None,
            touched_paths=touched,
            reason=decision.reason,
            diagnostics=(),
        )

    if commit_mode == "defer":
        eff_write = Path(write_repo) if write_repo is not None else root
        return _apply_defer(root, eff_write)

    # Pre-check read-only before creating a throwaway worktree.
    pre_decision = evaluate_spec_autoclose(
        root,
        norm_id,
        triggering_plan_id6=triggering_plan_id6,
        executed_overrides=executed_overrides,
        lane_repo=lane_repo,
        policy_override=eff_override,
        actor=eff_actor,
        env=eff_env,
    )
    if not pre_decision.close:
        return AutoCloseItemResult(
            artifact_type="spec",
            id6=pre_decision.spec_id6,
            closed=False,
            previous_status=pre_decision.current_status,
            new_status=pre_decision.current_status,
            evidence=pre_decision.evidence,
            commit_sha=None,
            touched_paths=(),
            reason=pre_decision.reason,
            diagnostics=_refusal_diagnostics(root, pre_decision),
        )

    trigger_part = f" (plan {triggering_plan_id6})" if triggering_plan_id6 else ""
    commit_msg = (
        f"chore(autoclose): mark spec {pre_decision.spec_id6} implemented{trigger_part}\n\n"
        f"Evidence: {pre_decision.evidence}\n"
        f"Actor: {eff_actor}"
    )
    res = _land_in_coordinator_worktree(
        root,
        label=f"spec-{pre_decision.spec_id6}",
        commit_message=commit_msg,
        run_id=run_id,
        triggering_plan_id6=triggering_plan_id6,
        apply_in_tree=lambda coord_path: _apply_defer(coord_path, coord_path),
        max_raced_attempts=max_raced_attempts,
        rebuild_on_race=rebuild_on_race,
    )
    if not res.artifact_type:
        res = AutoCloseItemResult(
            artifact_type="spec",
            id6=pre_decision.spec_id6,
            closed=res.closed,
            previous_status=pre_decision.current_status,
            new_status=res.new_status or pre_decision.current_status,
            evidence=pre_decision.evidence,
            commit_sha=res.commit_sha,
            touched_paths=res.touched_paths,
            reason=res.reason,
            diagnostics=res.diagnostics,
        )
    return res


def run_autoclose_for_plan(
    repo_root: Path | str,
    plan_id6: str,
    *,
    plan_path: Optional[Path | str] = None,
    set_id: Optional[str] = None,
    from_backlog: object = None,
    from_spec: object = None,
    write_repo: Optional[Path | str] = None,
    commit_mode: str = "worktree",
    executed_overrides: Optional[Mapping[str, str]] = None,
    lane_repo: Optional[Path | str] = None,
    lane_carrier_ref: Optional[str] = None,
    lane_carrier_path: Optional[str] = None,
    policy_override: Optional[lifecycle_policy.PolicyOverride] = None,
    policy_allow: Optional[Sequence[str]] = None,
    policy_deny: Optional[Sequence[str]] = None,
    actor: str = DEFAULT_AUTOCLOSE_ACTOR,
    run_id: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    max_raced_attempts: int = 5,
    rebuild_on_race: bool = True,
    skip_backlog_ids: Optional[Iterable[str]] = None,
) -> AutoClosePassResult:
    """Run one full deterministic closeout pass for a plan reaching a terminal state.

    1. Discovers parent specs (``from_spec`` and ``graduated_to``) and parent backlog items
       (``from_backlog`` and ``graduated_to``).
    2. Evaluates and advances eligible parent specs first.
    3. For any spec that advanced to ``implemented``, adds any ``open`` or ``graduated``
       backlog item carried by that spec's ``from_backlog`` field to the backlog candidates.
    4. Evaluates and closes eligible parent backlog items.
    5. Isolates per-parent errors so one parent's refusal never aborts an independent sibling.
    """
    if commit_mode not in ("defer", "worktree"):
        raise ValueError(
            f"commit_mode must be 'defer' or 'worktree', got {commit_mode!r}"
        )

    root = Path(repo_root)
    norm_plan_id = _normalize_id(plan_id6) or str(plan_id6)
    eff_env = os.environ if env is None else env
    eff_override = _merge_policy_override(policy_override, policy_allow, policy_deny)
    eff_actor = (actor or "").strip() or DEFAULT_AUTOCLOSE_ACTOR

    if ipd_lifecycle.worker_role_active(eff_env):
        msg = (
            f"refusing auto-closeout for plan {norm_plan_id} under worker-role invariant C-8 "
            "(AW_EXECUTION_ROLE=worker)"
        )
        return AutoClosePassResult(
            plan_id6=norm_plan_id,
            backlog_results=(),
            spec_results=(),
            touched_paths=(),
            diagnostics=(msg,),
        )

    targets = discover_parent_targets(
        root,
        norm_plan_id,
        plan_path=plan_path,
        set_id=set_id,
        from_backlog=from_backlog,
        from_spec=from_spec,
    )

    spec_results: List[AutoCloseItemResult] = []
    backlog_results: List[AutoCloseItemResult] = []
    touched: List[str] = []
    diagnostics: List[str] = []
    backlog_candidates: Set[str] = set(targets.backlog_ids)
    eff_overrides: Dict[str, str] = dict(executed_overrides or {})

    def _record_touched(paths: Iterable[str]) -> None:
        for p in paths:
            if p and p not in touched:
                touched.append(p)

    # Step 1: evaluate and advance eligible parent specifications first.
    for sid in targets.spec_ids:
        try:
            sres = close_spec_autoclose(
                root,
                sid,
                triggering_plan_id6=norm_plan_id,
                write_repo=write_repo,
                commit_mode=commit_mode,
                executed_overrides=executed_overrides,
                lane_repo=lane_repo,
                policy_override=eff_override,
                actor=eff_actor,
                run_id=run_id,
                env=eff_env,
                max_raced_attempts=max_raced_attempts,
                rebuild_on_race=rebuild_on_race,
            )
        except Exception as exc:  # noqa: BLE001 - isolate per-parent failures
            msg = f"spec {sid} auto-closeout failed unexpectedly: {exc}"
            sres = AutoCloseItemResult(
                artifact_type="spec",
                id6=sid,
                closed=False,
                previous_status=None,
                new_status=None,
                evidence=None,
                commit_sha=None,
                touched_paths=(),
                reason=msg,
                diagnostics=(msg,),
            )
        spec_results.append(sres)
        _record_touched(sres.touched_paths)
        if not sres.closed and sres.reason:
            diagnostics.append(f"spec {sid}: {sres.reason}")

        # Cascade: include open/graduated backlog items carried by newly implemented specs.
        if sres.closed:
            if commit_mode == "defer" and write_repo is not None:
                orig_spath, _, _ = _resolve_spec_record(root, sid)
                if orig_spath is not None:
                    orig_rel = _rel_path(root, orig_spath)
                    eff_overrides[orig_rel] = orig_rel
                for tp in sres.touched_paths:
                    if tp.endswith(".spec.md"):
                        eff_overrides[tp] = tp
            eval_tree = (
                Path(write_repo)
                if (commit_mode == "defer" and write_repo is not None)
                else root
            )
            artifact_meta.drop_scan_freshness()
            _spath, _stext, sstate = _resolve_spec_record(eval_tree, sid)
            spec_fb = _parse_from_backlog(
                (getattr(sstate, "fields", None) or {}).get("from_backlog")
                if sstate is not None
                else None
            )
            for bid in spec_fb:
                bpath, _btext, bstate = _resolve_backlog_record(eval_tree, bid)
                if bpath is not None:
                    bstat = _record_status_from(bpath, bstate, "backlog")
                    if bstat in ("open", "graduated"):
                        backlog_candidates.add(bid)

    skipped_backlog_ids: Set[str] = {
        _normalize_id(bid) or str(bid).strip()
        for bid in (skip_backlog_ids or ())
        if str(bid).strip()
    }

    # Step 2: evaluate and close eligible parent backlog items.
    for bid in sorted(backlog_candidates):
        if bid in skipped_backlog_ids:
            continue
        try:
            bres = close_backlog_autoclose(
                root,
                bid,
                triggering_plan_id6=norm_plan_id,
                write_repo=write_repo,
                commit_mode=commit_mode,
                executed_overrides=eff_overrides,
                lane_carrier_ref=lane_carrier_ref,
                lane_carrier_path=lane_carrier_path,
                policy_override=eff_override,
                actor=eff_actor,
                run_id=run_id,
                env=eff_env,
                max_raced_attempts=max_raced_attempts,
                rebuild_on_race=rebuild_on_race,
            )
        except Exception as exc:  # noqa: BLE001 - isolate per-parent failures
            msg = f"backlog {bid} auto-closeout failed unexpectedly: {exc}"
            bres = AutoCloseItemResult(
                artifact_type="backlog",
                id6=bid,
                closed=False,
                previous_status=None,
                new_status=None,
                evidence=None,
                commit_sha=None,
                touched_paths=(),
                reason=msg,
                diagnostics=(msg,),
            )
        backlog_results.append(bres)
        _record_touched(bres.touched_paths)
        if not bres.closed and bres.reason:
            diagnostics.append(f"backlog {bid}: {bres.reason}")

    return AutoClosePassResult(
        plan_id6=norm_plan_id,
        backlog_results=tuple(backlog_results),
        spec_results=tuple(spec_results),
        touched_paths=tuple(touched),
        diagnostics=tuple(diagnostics),
    )


__all__ = [
    "AutoCloseItemResult",
    "AutoClosePassResult",
    "BacklogCloseDecision",
    "DEFAULT_AUTOCLOSE_ACTOR",
    "ParentTargets",
    "SITE_BACKLOG_CLOSE",
    "SITE_SPEC_IMPLEMENTED",
    "SITE_SPEC_IMPLEMENTING",
    "SpecCloseDecision",
    "close_backlog_autoclose",
    "close_spec_autoclose",
    "discover_parent_targets",
    "evaluate_backlog_autoclose",
    "evaluate_spec_autoclose",
    "run_autoclose_for_plan",
]
