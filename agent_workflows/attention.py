"""The read-only cross-tree attention view (Set attnview, Order 03).

`aw attention` scans the tracked `.agents/` trees on demand, validates each artifact against its tree
contract, maps each native status onto the five-value attention class, and renders the result to
STDOUT as a human board or versioned JSON. It writes NOTHING to disk and never touches git. `--check`
(and `--check --agent`) fail closed on any contract violation.

Stdlib-only, Python 3.9 (D46). Reuses `artifact_core` (scan, Drift, render, exit code) and consumes
the Order 01 contracts (`attention_contract`) and the Order 02 specs validator (`specs.validate_spec`).

Determinism (spec Section 8.5): full scan every run; repo-relative POSIX paths; default order
sorts by class order, then normalized path, then id, with no timestamps, mtime, or locale;
UTF-8; LF; one final newline; fixed JSON key order/indent/separators; `-o mtime` and `-o ctime`
read `selectors.batched_artifact_timestamps`; `last_history_at` is parsed from history, never mtime.
"""

from __future__ import annotations

import contextlib
import contextvars
import difflib
import functools
import json
import os
import posixpath
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import (
    Any,
    Collection,
    Dict,
    FrozenSet,
    List,
    Mapping,
    NamedTuple,
    Optional,
    Sequence,
    Tuple,
)

from agent_workflows import artifact_core as core
from agent_workflows import artifact_naming as _naming
from agent_workflows.artifact_types import EXIT_CANNOT_RUN
from agent_workflows import attention_contract as A
from agent_workflows import check_engine as _ce
from agent_workflows import federation as _fed
from agent_workflows.federation import QualifiedId
from agent_workflows import ipd_schema as _schema
from agent_workflows import lifecycle_style as LS
from agent_workflows import plans as plans_mod
from agent_workflows import research_contract
from agent_workflows import selectors as _sel
from agent_workflows import specs as specs_mod
from agent_workflows import term as T

# 3: items gained readiness + oqs + rqs (2 was priority + blocks_release).
# 4 (lanestrand-01 `28har-haj56` E-05): the payload gained the top-level `stranded_lanes` key. BUMPED
# rather than added silently, on this payload's OWN precedent: both earlier bumps were purely ADDITIVE
# too (items gained fields; nothing was removed or renamed), so "additive" has never been this
# repository's reason to skip a bump. The decisive argument is that a consumer must be able to tell
# whether `stranded_lanes` is ABSENT because this repository has no stranded lane or because the
# producer predates the key, and only the version distinguishes those. Every pre-existing key keeps its
# name, its position and its value.
# 5 (rereview `45hes-hab67` E-04): items gained the `review_stale` field (list of reasons). BUMPED on the
# same additive precedent so consumers can distinguish absence from pre-dating the field.
# 6: items gained `attended` ("required" or null) and `attended_waiting_on` (list of attended child id6s
# for Set orchestrators waiting exclusively on attended children). BUMPED on the same additive precedent.
# 7 (orchcovfix): items gained plan_role ("child" or "orchestrator" for plans, null for non-plans). BUMPED on the same additive precedent.
# 8 (multifrombk `87qas-dah17` E-01): items gained `gate_discharged` ({"target_id", "target_type", "target_status"} or null) for blocked backlog items and deferred specs whose artifact gate target has reached a terminal DONE status. BUMPED on the same additive precedent.
# 9 (revattention `99rup-tof18` E-02): under `--details`, items gain optional `review_context` (versioned object for applicable no-go plans, null for non-applicable items; omitted without `--details`). BUMPED on the same additive precedent.
SCHEMA_VERSION = 9
# MAPPING_VERSION is deliberately UNCHANGED at 1. It versions the native-status -> attention-class
# mapping, and no existing `(tree, native_status)` pair maps anywhere new: `attention_contract`'s new
# `lanes` fragment adds a SYNTHETIC tree whose states never previously had a class at all, and no
# scanned artifact's class changed. Bumping it would tell every consumer to re-derive a mapping that is
# byte-identical for every artifact they can see.
MAPPING_VERSION = 1

# attsel `63pem-zir15` E-06: THE EXIT CODE FOR A SELECTOR THAT MATCHED NO ARTIFACT.
#
# THE DECISION, WITH THE REJECTED ALTERNATIVES NAMED, so a later reader sees this was decided rather
# than defaulted. `aw attention <selector>` used to print an empty view and exit 0 for a token that
# matched nothing, byte-identical to a token that matched and was then narrowed away downstream, so an
# operator could not tell a typo from a quiet repository and a machine consumer recorded a typo as a
# clean audit.
#
# CHOSEN: 2, with outcome `cannot-run` on the machine surfaces. FOLLOWING THE PRECEDENT spec `76hik-sih74`
# (`Status: approved`) Section 2.3 sets: "Zero matches return exit 2", with the single Section 2.4a
# exemption for STATUS selectors because such a token is "a standing question about repository state
# rather than an assertion that a named item exists", closing "A misspelled id6 still exits 2; only
# the status selectors are exempt". That spec governs `aw <host> run` rather than this verb, so it is
# PRECEDENT and not binding contract; it is adopted because `aw runs` already implements exactly it for
# the identical condition (an unresolvable read-only target: `run_viewer.py`
# `emit_unresolvable_target_refusal`, exit 2, `cannot-run`, `unresolved_targets`).
#
# REJECTED, exit 1 folded into the drift/findings code: `agent_schema.validate_agent_record`'s parity
# rule makes `exit:1` incompatible with `cannot-run`, so this would force a `findings` outcome for a
# request that was never answered - the same greenwash the fix exists to remove - and it would be
# indistinguishable from a genuine contract violation.
#
# REJECTED, exit 0 with a message only, which is the live `aw find` convention (`aw find plans zzzzzz`
# prints `no matching plans` and exits 0): a script that greps for an id6 and gets exit 0 with empty
# output concludes "nothing to do", which is exactly the wrong conclusion, and this plan's execution
# contract mandates the fail-closed form. OQ-01 leaves the relaxation to the maintainer; it is one
# constant and its pinning tests.
#
# IT COMPOSES WITH DRIFT rather than masking it (F12). 2 dominates `core.drift_exit_code`'s 0/1, so a
# no-match on a drifty view can never be read as a clean view, and the drift findings are still carried
# in the record's diagnostics and in the human message, so neither code hides the other.
EXIT_UNRESOLVED_SELECTOR = 2


class Item(NamedTuple):
    id: str
    path: str  # repo-relative POSIX
    tree: str
    native_status: str
    attention_class: str
    gate: Optional[Dict[str, str]]
    last_history_at: Optional[str]
    # awdoctorfix Order 01: surface priority + release-blocker on the board. Optional + trailing so
    # the existing positional Item(...) constructions keep working; readers set them where they apply.
    priority: Optional[str] = None
    blocks_release: Optional[str] = None
    detail_kind: Optional[str] = None
    detail_text: Optional[str] = None
    readiness: Optional[str] = None
    oqs: int = 0
    rqs: int = 0
    # worksequence 80bup-tip78 E-07: the artifact's DECLARED `Item-Dependencies` edges, in canonical token
    # form, so `aw next -o depth` can sequence prerequisites before dependents.
    #
    # WHY THE FIELD LIVES HERE rather than being looked up when sorting: `scan()` already holds each
    # artifact's full text (it reads it once and then discards it), whereas a sort-time lookup would
    # have to call `check_engine.build_dependency_index`, which re-reads EVERY artifact through
    # `status_set.inventory_all_artifacts`. That second full-tree pass is exactly what the
    # single-authority rule forbids (see `releases.py`: "a second scan could drift from the answer
    # `aw attention` and `aw doctor` give"), and it would be INVISIBLE in the output, so no assertion
    # on what the command prints could catch it. Extracting the edges during the one existing pass
    # keeps the order a pure function of the same scan result the view itself renders.
    #
    # Appended LAST with a default, matching the pattern `priority`/`blocks_release` used, so every
    # existing positional `Item(...)` construction (including the ones in the test suite and in
    # `releases.get_release_blockers`' callers) keeps working unchanged. `None` means "no
    # Item-Dependencies field present"; an empty tuple means the field was present and declared no
    # edges (`none`), a distinction `-o depth` does not need but which costs nothing to preserve.
    item_dependencies: Optional[Tuple[str, ...]] = None
    exec_progress: Optional[Tuple[int, int]] = None
    valid_progress: Optional[Tuple[int, int]] = None
    review_stale: Tuple[str, ...] = ()
    # metastore 63wuw-yup46 E-02 (spec 45xew-rij49 4.4): `time` when `last_history_at` is a post-cutover event
    # `at`, `day` when it is the checkpoint `last_history_day`. Set only on log-format records at
    # metadata_schema 2, and emitted only when set, so legacy output keeps its bytes.
    last_history_precision: Optional[str] = None
    attended: Optional[str] = None
    attended_waiting_on: Tuple[str, ...] = ()
    plan_role: Optional[str] = None
    gate_discharged: Optional[Dict[str, str]] = None
    project: Optional[str] = None


_OQ_SECTION_RE = re.compile(
    r"^##\s+(?:[0-9]+\.\s*)?(?:Open|Resolved)\s+questions\b", re.IGNORECASE
)
_OQ_SECTION_SEARCH_RE = re.compile(
    r"(?m)^##\s+(?:[0-9]+\.\s*)?(?:Open|Resolved)\s+questions\b", re.IGNORECASE
)
_OQ_HEADING_RE = re.compile(
    r"^###\s+((?:OQ|RQ)-[0-9]+|(?:OQ|RQ)-[A-Za-z0-9_-]+):?\s*(.*)$", re.IGNORECASE
)
_OQ_STATUS_RE = re.compile(r"^-[ \t]*Status:[ \t]*(\S+)", re.IGNORECASE)


def _find_oq_section_span(text: str) -> Optional[Tuple[int, int]]:
    """Return ``(start, end)`` of the first Open/Resolved questions H2 heading line, or None.

    Uses C-level ``str.find`` to jump directly between ``##`` headings instead of scanning the
    entire document with a case-insensitive multiline regex.
    """
    pos = 0 if text.startswith("##") else text.find("\n##")
    while pos != -1:
        line_start = pos if pos == 0 else pos + 1
        nl = text.find("\n", line_start)
        line = text[line_start:] if nl == -1 else text[line_start:nl]
        m = _OQ_SECTION_RE.match(line)
        if m:
            return line_start, line_start + m.end()
        pos = text.find("\n##", line_start + 2)
    return None


def count_question_stats(text: str) -> Tuple[int, int]:
    """Count (unresolved_oqs, resolved_rqs) in an artifact's '## Open questions' section."""
    if not text:
        return 0, 0
    span = _find_oq_section_span(text)
    if span is None:
        return 0, 0
    start_idx, end_idx = span
    next_h2 = re.search(r"(?m)^##\s+", text[end_idx:])
    if next_h2:
        section_text = text[start_idx : end_idx + next_h2.start()]
    else:
        section_text = text[start_idx:]

    sec_lower = section_text.lower()
    if "oq-" not in sec_lower and "rq-" not in sec_lower:
        return 0, 0

    in_section = False
    unresolved_count = 0
    resolved_count = 0
    in_question_block = False
    is_resolved = False
    explicit_status = False

    def _flush_question():
        nonlocal \
            unresolved_count, \
            resolved_count, \
            in_question_block, \
            is_resolved, \
            explicit_status
        if in_question_block:
            if is_resolved:
                resolved_count += 1
            else:
                unresolved_count += 1
        in_question_block = False
        is_resolved = False
        explicit_status = False

    for line in section_text.splitlines():
        if line.startswith("## "):
            _flush_question()
            in_section = bool(_OQ_SECTION_RE.match(line.strip()))
            continue
        if not in_section:
            continue
        if line.startswith("### "):
            _flush_question()
            m_h = _OQ_HEADING_RE.match(line.strip())
            if m_h:
                in_question_block = True
                prefix = m_h.group(1).upper()
                rest = m_h.group(2)
                if prefix.startswith("RQ-") or re.search(
                    r"\bRESOLVED\b", rest, re.IGNORECASE
                ):
                    is_resolved = True
                else:
                    is_resolved = False
                explicit_status = False
            continue
        if in_question_block:
            m_s = _OQ_STATUS_RE.match(line.strip())
            if m_s and not explicit_status:
                status_val = m_s.group(1).lower().strip("[]().,")
                if status_val in ("resolved", "closed", "done", "answered"):
                    is_resolved = True
                elif status_val in ("open", "deferred", "pending", "unresolved"):
                    is_resolved = False
                explicit_status = True
            elif not explicit_status:
                if re.search(r"^-[ \t]*Blocking:.*\(resolved\)", line, re.IGNORECASE):
                    is_resolved = True
                elif re.search(
                    r"^-[ \t]*Resolution(?:\s+or\s+deferral\s+rationale)?:\s*RESOLVED\b",
                    line,
                    re.IGNORECASE,
                ):
                    is_resolved = True

    _flush_question()
    return unresolved_count, resolved_count


def _normalize_readiness_value(raw: Any) -> Optional[str]:
    """Normalize a cached readiness string against the closed schema enum, or None."""
    if raw is None:
        return None
    val = str(raw).strip().lower()
    return val if val in _schema.READINESS_VALUES else None


def read_readiness(text: str) -> Optional[str]:
    """The artifact's `- Readiness:` value normalized to the closed enum, or None.

    Reads through `artifact_meta.read_text` and validates against `ipd_schema.READINESS_VALUES`
    so absent and out-of-vocabulary values both fail closed to None. Pure.
    """
    if not text or "readiness:" not in text.lower():
        return None
    from agent_workflows import artifact_meta as _meta

    st = _meta.read_text(text, record_type="ipd")
    return _normalize_readiness_value(st.fields.get("readiness"))


def _readiness_from_state(state: Any, text: str) -> Optional[str]:
    """Read normalized readiness from cached `artifact_meta.State` (with read_text for non-IPD)."""
    if state is not None:
        raw = state.fields.get("readiness")
        if raw is not None:
            return _normalize_readiness_value(raw)
        if state.type == "ipd":
            return None
        if state.type in ("spec", "backlog") and text and "readiness:" in text.lower():
            from agent_workflows import artifact_meta as _meta

            return _normalize_readiness_value(
                _meta.read_text(text, record_type=state.type).fields.get("readiness")
            )
    return None


def _detail_from_state(state: Any, text: str) -> Tuple[Optional[str], Optional[str]]:
    """Return `(detail_kind, detail_text)`: cached `short_description` wins (D-3), else `_extract_detail`."""
    if state is not None:
        sd = getattr(state, "short_description", None)
        if isinstance(sd, str) and sd.strip():
            return "summary", sd.strip()
    return _extract_detail(text)


def _last_history_at_for_state(
    state: Any, *, project_context: Any = None
) -> Optional[str]:
    """Derive `last_history_at` from `artifact_meta` state and `artifact_meta.history`."""
    if state is None:
        return None
    # Log-format record (replayed from meta/<id6>.jsonl): query artifact_meta.history via the
    # artifact_meta history grammar.
    if (
        getattr(state, "updated_at", None) is not None
        or getattr(state, "created_at", None) is not None
    ):
        id6 = getattr(state, "id6", None)
        if id6 and project_context is not None:
            from agent_workflows import artifact_meta as _meta

            try:
                events = _meta.history(id6, project_context=project_context)
            except Exception:
                events = []
            # Phase B: prefer legacy history lines through the unchanged newest-record rule,
            # then checkpoint last_history_day, then newest event date.
            legacy_lines = [
                ev["line"]
                for ev in events
                if isinstance(ev, dict)
                and isinstance(ev.get("line"), str)
                and ev["line"]
            ]
            if legacy_lines:
                return _meta._last_history_at(legacy_lines)
            if state.last_history_day:
                return state.last_history_day
            return _meta._last_history_at(events)
        return state.last_history_day
    # Legacy .md record: last_history_day is the cached projection of the newest-record date over
    # artifact_meta's parsed history lines.
    return state.last_history_day


def _with_post_cutover_history(it: Item, state: Any, project_context: Any) -> Item:
    """Spec 4.4: a log-format record's `last_history_at` is its newest post-cutover event `at`
    (precision `time`), else the checkpoint `last_history_day` (precision `day`)."""
    from agent_workflows import artifact_meta as _meta

    id6 = getattr(state, "id6", None)
    if not id6 or project_context is None:
        return it
    try:
        records_root = Path(project_context.logical_roots["records"])
        if _meta._storage_format(records_root, id6) != "log":
            return it
        value, precision = _meta.last_history(
            id6, project_context=project_context, state=state
        )
    except Exception:
        return it
    return it._replace(last_history_at=value, last_history_precision=precision)


def _post_cutover_history_applies(repo_root: Path) -> bool:
    from agent_workflows.migrations import chain as _chain

    try:
        return (_chain.read_metadata_schema(repo_root) or 0) >= 2
    except Exception:
        return False


def _attended_from_fields(fields: Optional[Mapping[str, Any]]) -> Optional[str]:
    """Return normalized ``attended`` metadata value (e.g. ``'required'``) or None."""
    if not fields:
        return None
    raw = fields.get("attended")
    if raw is None:
        return None
    val = str(raw).strip().lower()
    return val or None


def _plan_role_from_fields(fields: Optional[Mapping[str, Any]], rel: str) -> str:
    """Return canonical plan role (``'child'`` or ``'orchestrator'``) for a plan item.

    Reads ``fields["plan_role"]`` when present and recognized in ``ipd_schema.KINDS``,
    falling back to filename order (``order == 0`` -> ``'orchestrator'``, else ``'child'``)
    for legacy plans that lack explicit ``plan_role`` metadata.
    """
    if fields:
        raw = fields.get("plan_role")
        if raw is not None:
            norm = str(raw).strip().lower()
            if norm in _schema.KINDS:
                return norm
    _set_id, order_int = _plan_set_and_order(rel)
    return _schema.KIND_ORCHESTRATOR if order_int == 0 else _schema.KIND_CHILD


def _plan_set_and_order(path: str) -> Tuple[Optional[str], Optional[int]]:
    """Extract ``(set_id, order_int)`` from a plan path's filename grammar."""
    parts = _naming.identity_parts(posixpath.basename(path))
    if not parts or len(parts) < 3:
        return None, None
    _date_tok, set_id, order_tok = parts[0], parts[1], parts[2]
    try:
        order_int = int(order_tok)
    except (TypeError, ValueError):
        order_int = None
    return (set_id or None), order_int


def _annotate_attended_orchestrators(
    items: List[Item],
    *,
    meta_ctx: Any = None,
    records_rel_prefix: str = ".aw/records",
) -> List[Item]:
    """Populate ``attended_waiting_on`` on non-terminal Set orchestrators whose remaining open
    children are ALL marked ``attended: required`` (leaving zero unattended-runnable children)."""
    orch_sets: set = set()
    for it in items:
        if it.tree != "plans" or it.attention_class in (A.DONE, A.PARKED):
            continue
        set_id, order_int = _plan_set_and_order(it.path)
        if set_id and order_int == 0:
            orch_sets.add(set_id)
    if not orch_sets:
        return items

    # Collect (id6, order_int, attention_class, attended) per set from `items`, augmented by
    # DB-indexed siblings when selector pushdown narrowed `items`.
    by_set: Dict[str, Dict[str, Tuple[str, Optional[int], str, Optional[str]]]] = {}
    for it in items:
        if it.tree != "plans":
            continue
        set_id, order_int = _plan_set_and_order(it.path)
        if not set_id or set_id not in orch_sets:
            continue
        key = it.id or it.path
        by_set.setdefault(set_id, {})[key] = (
            it.id,
            order_int,
            it.attention_class,
            it.attended,
        )

    if meta_ctx is not None:
        try:
            from agent_workflows import artifact_meta as _meta

            qres = _meta.query(
                project_context=meta_ctx,
                type="ipd",
                set_ids=sorted(orch_sets),
                include_fields=True,
            )
            for st in qres:
                rel = (
                    _stored_path_to_rel(st.path, records_rel_prefix)
                    if getattr(st, "path", None)
                    else None
                )
                if not rel:
                    continue
                set_id, order_int = _plan_set_and_order(rel)
                if not set_id or set_id not in orch_sets:
                    continue
                sid = "" if getattr(st, "id_derived", False) else (st.id6 or "")
                key = sid or rel
                if key in by_set.get(set_id, {}):
                    continue
                raw_st = (
                    st.legacy_raw_status
                    if st.legacy_raw_status is not None
                    else st.status
                )
                ns = (
                    plans_mod.normalize_status(str(raw_st).strip().split()[0])
                    if (raw_st and str(raw_st).strip())
                    else None
                )
                if not ns or ns not in plans_mod.RECOGNIZED:
                    continue
                ac = A.class_of("plans", ns)
                att = _attended_from_fields(getattr(st, "fields", None))
                by_set.setdefault(set_id, {})[key] = (sid, order_int, ac, att)
        except Exception:
            pass

    waiting_by_set: Dict[str, Tuple[str, ...]] = {}
    for set_id, members in by_set.items():
        attended_children: List[str] = []
        unattended_children: List[str] = []
        for sid, order_int, ac, att in members.values():
            if order_int is None or order_int == 0:
                continue
            if ac in (A.DONE, A.PARKED):
                continue
            if att == _schema.ATTENDED_REQUIRED:
                if sid:
                    attended_children.append(sid)
            else:
                unattended_children.append(sid or "?")
        if attended_children and not unattended_children:
            waiting_by_set[set_id] = tuple(sorted(attended_children))

    if not waiting_by_set:
        return items

    out: List[Item] = []
    for it in items:
        if it.tree == "plans" and it.attention_class not in (A.DONE, A.PARKED):
            set_id, order_int = _plan_set_and_order(it.path)
            if set_id and order_int == 0 and set_id in waiting_by_set:
                out.append(it._replace(attended_waiting_on=waiting_by_set[set_id]))
                continue
        out.append(it)
    return out


_DISCHARGED_GATE_LEGEND = (
    "legend: [gate-discharged: ...] artifact gate target is done "
    "(aw backlog set <id> --status open | --status done --evidence <path>)"
)


def _extract_gate_target_id(ref: str) -> Optional[str]:
    """Extract a canonical artifact ID from an artifact ``Gate-Ref`` value, or None."""
    if not isinstance(ref, str):
        return None
    raw = ref.strip(" \t")
    if not raw or "\n" in raw or "\r" in raw:
        return None
    clean = raw.split("#", 1)[0].strip(" \t")
    if not clean:
        return None
    norm = core.normalize_artifact_id_lookup(clean)
    if norm is not None:
        return norm
    base = clean.replace("\\", "/").rsplit("/", 1)[-1]
    parts = _naming.identity_parts(base)
    if parts is not None:
        part_norm = core.normalize_artifact_id_lookup(parts[3])
        if part_norm is not None:
            return part_norm
    m = _ID6_IN_NAME_RE.search(clean)
    if m:
        match_norm = core.normalize_artifact_id_lookup(m.group(1))
        if match_norm is not None:
            return match_norm
    return None


def _normalize_target_tree_status(
    tree: Optional[str],
    raw_status: Any,
    *,
    path: Optional[str] = None,
) -> Optional[Tuple[str, str]]:
    """Normalize a resolved target artifact's ``(tree, native_status)`` pair, or None."""
    if not tree:
        return None
    if tree == "plans":
        if not raw_status or not str(raw_status).strip():
            return None
        status = plans_mod.normalize_status(str(raw_status).strip().split()[0])
        return (tree, status) if status in plans_mod.RECOGNIZED else None
    if tree == "research":
        if raw_status in (None, ""):
            return None
        norm = research_contract.normalize_status(str(raw_status))
        if not norm.ok:
            return None
        return (tree, norm.value or str(raw_status))
    if tree == "prompts":
        if raw_status and str(raw_status).strip():
            tok = str(raw_status).strip()
            return (tree, "executed" if tok == "done" else tok)
        if path:
            disp = _prompt_disposition_from_rel(path)
            if disp:
                return (tree, "executed" if disp == "done" else disp)
        return None
    if raw_status is None:
        return None
    raw_str = str(raw_status).strip()
    if not raw_str or len(raw_str.split()) != 1:
        return None
    return (tree, raw_str)


def _annotate_discharged_gates(
    items: List[Item],
    *,
    repo_root: Path,
    meta_ctx: Any = None,
) -> List[Item]:
    """Read-only pass annotating ``Item.gate_discharged`` when a live artifact gate target is DONE.

    Applies to ``blocked`` backlog items and ``deferred`` specs carrying ``Gate-Kind: artifact``.
    Checks the already-scanned item map first, then O(1) ``artifact_meta.read``, then lazily-built
    ``check_engine.resolve_gate_ref`` when metadata logs are absent. Mutates nothing on disk.
    """
    candidates = [
        idx
        for idx, it in enumerate(items)
        if isinstance(it.gate, dict)
        and it.gate.get("kind") == "artifact"
        and (
            (it.tree == "backlog" and it.native_status == "blocked")
            or (it.tree == "specs" and it.native_status == "deferred")
        )
    ]
    if not candidates:
        return items

    by_id: Dict[str, Tuple[str, str]] = {}
    for it in items:
        if it.id:
            norm_id = core.normalize_artifact_id_lookup(it.id) or it.id
            by_id[norm_id] = (it.tree, it.native_status)
            by_id[it.id] = (it.tree, it.native_status)

    meta_type_to_tree: Dict[str, str] = {v: k for k, v in _TREE_TO_META_TYPE.items()}
    lookup_cache: Dict[str, Optional[Tuple[str, str]]] = {}
    dep_index: Any = None
    dep_index_built = False

    from agent_workflows import artifact_meta as _meta

    ctx = meta_ctx if meta_ctx is not None else _meta.legacy_context(repo_root)

    def _resolve_target(target_id: str) -> Optional[Tuple[str, str]]:
        nonlocal dep_index, dep_index_built
        if target_id in by_id:
            return by_id[target_id]
        if target_id in lookup_cache:
            return lookup_cache[target_id]

        resolved: Optional[Tuple[str, str]] = None
        try:
            st = _meta.read(target_id, project_context=ctx)
            if getattr(st, "valid", 1) != 0:
                t_tree = meta_type_to_tree.get(getattr(st, "type", "") or "")
                raw_st = (
                    st.legacy_raw_status
                    if getattr(st, "legacy_raw_status", None) is not None
                    else getattr(st, "status", None)
                )
                if raw_st is None and t_tree == "plans":
                    raw_st = getattr(st, "loose_status", None)
                resolved = _normalize_target_tree_status(
                    t_tree, raw_st, path=getattr(st, "path", None)
                )
        except Exception:
            resolved = None

        if resolved is None:
            try:
                if not dep_index_built:
                    dep_index = _ce.build_dependency_index(repo_root)
                    dep_index_built = True
                gate_res = _ce.resolve_gate_ref(
                    repo_root, "artifact", target_id, index=dep_index
                )
                if (
                    gate_res.verdict == "resolved"
                    and gate_res.record_type
                    and gate_res.status
                ):
                    resolved = _normalize_target_tree_status(
                        gate_res.record_type,
                        gate_res.status,
                        path=gate_res.path,
                    )
            except Exception:
                resolved = None

        lookup_cache[target_id] = resolved
        return resolved

    out = list(items)
    changed = False
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for idx in candidates:
            it = out[idx]
            assert isinstance(it.gate, dict)
            target_id = _extract_gate_target_id(str(it.gate.get("ref", "")))
            if not target_id:
                continue
            target = _resolve_target(target_id)
            if target is None:
                continue
            target_tree, target_status = target
            try:
                target_cls = A.class_of(target_tree, target_status)
            except Exception:
                target_cls = None
            if target_cls == A.DONE:
                out[idx] = it._replace(
                    gate_discharged={
                        "target_id": target_id,
                        "target_type": target_tree,
                        "target_status": target_status,
                    }
                )
                changed = True
    return out if changed else items


def _item_dict(it: Item, *, include_project: bool = False) -> Dict[str, Any]:
    d = it._asdict()
    if d.get("last_history_precision") is None:
        d.pop("last_history_precision", None)
    if not include_project and d.get("project") is None:
        d.pop("project", None)
    d["attended_waiting_on"] = list(it.attended_waiting_on)
    return d


def count_unresolved_open_questions(text: str) -> int:
    """Count open/unresolved questions in an artifact's '## Open questions' section."""
    oqs, _ = count_question_stats(text)
    return oqs


_EV_LEAF_RE = re.compile(r"^-\s*\[([ xX])\]\s*([EV])-[0-9]{2,}\b", re.MULTILINE)
_EV_LINE_RE = re.compile(r"^-\s*\[([ xX])\]\s*([EV])-[0-9]{2,}\b")


def _extract_checklist_progress(
    text: str,
) -> Tuple[Optional[Tuple[int, int]], Optional[Tuple[int, int]]]:
    """Extract (exec_progress, valid_progress) as ((checked, total), (checked, total)) for a plan.

    Returns (None, None) if no E or V items are present respectively.
    """
    if not text or ("E-" not in text and "V-" not in text):
        return None, None
    e_checked = 0
    e_total = 0
    v_checked = 0
    v_total = 0
    pos = text.find("[")
    n = len(text)
    last_ls = -1
    while pos != -1:
        if pos + 2 < n and text[pos + 2] == "]" and text[pos + 1] in " xX":
            ls = text.rfind("\n", 0, pos) + 1
            if ls != last_ls and text[ls] == "-":
                last_ls = ls
                nl = text.find("\n", pos)
                line = text[ls:] if nl == -1 else text[ls:nl]
                m = _EV_LINE_RE.match(line)
                if m:
                    mark, kind = m.group(1), m.group(2)
                    if kind == "E":
                        e_total += 1
                        if mark != " ":
                            e_checked += 1
                    else:
                        v_total += 1
                        if mark != " ":
                            v_checked += 1
                if nl == -1:
                    break
                pos = text.find("[", nl + 1)
                continue
        pos = text.find("[", pos + 1)

    exec_prog = (e_checked, e_total) if e_total else None
    valid_prog = (v_checked, v_total) if v_total else None
    return exec_prog, valid_prog


def count_resolved_questions(text: str) -> int:
    """Count resolved questions in an artifact's '## Open questions' section."""
    _, rqs = count_question_stats(text)
    return rqs


_H1_RX = re.compile(r"(?m)^#\s+(?:[A-Za-z0-9_-]+:\s*)?(.+)$")


def _extract_detail(text: str) -> Tuple[Optional[str], Optional[str]]:
    """Extract (detail_kind, detail_text) using the fallback cascade:
    Summary -> Scope -> Concern -> Question -> Title -> H1 header.

    Delegates metadata field extraction (bulleted `- Key: value` over leading YAML front-matter
    `key: value`) to `artifact_meta.extract_detail_fields`, then falls back to the first H1 heading.
    """
    from agent_workflows import artifact_meta as _meta

    kind, val = _meta.extract_detail_fields(text)
    if kind is not None and val:
        return kind, val
    if "# " in text:
        m = _H1_RX.search(text)
        if m:
            val = m.group(1).strip()
            if val:
                return "title", val
    return None, None


def _safe_detail(text: str) -> str:
    """Neutralize control characters and escape Markdown metacharacters for detail display.

    Applies neutralize_control_characters first and escape_markdown_inline second,
    ensuring that raw control characters (C0, C1, DEL, bidi controls) are replaced
    with U+FFFD before any escape backslashes are inserted.
    """
    return A.escape_markdown_inline(A.neutralize_control_characters(text))


def _rel_posix(repo_root: Path, p: Path) -> str:
    """Return ``p`` relative to ``repo_root`` (POSIX).

    Delegates to :func:`artifact_core.repo_relative_posix` (IPD ``90bov-cak69``) so out-of-root
    inputs, relative inputs when ``os.getcwd() != repo_root``, and in-root symlinked files
    under a symlinked root return a leak-free string instead of raising ``ValueError``,
    allowing ``attention.item_for_path`` to return ``None`` via ``_classify_tree`` on
    out-of-root inputs.
    """
    return core.repo_relative_posix(p, repo_root)


_DOCS_FAMILY_PREFIXES = frozenset(
    {"specs", "research", "walkthroughs", "roadmaps", "prompt-library"}
)
_TREE_POLICY_NORM: Tuple[Tuple[str, str, A.TreePolicy], ...] = tuple(
    sorted(
        (
            (pol.root.replace("\\", "/"), pol.root.replace("\\", "/") + "/", pol)
            for pol in A.TREE_POLICY
        ),
        key=lambda item: len(item[0]),
        reverse=True,
    )
)


def _classify_tree(rel_posix: str) -> Optional[A.TreePolicy]:
    """Return the TreePolicy whose root is a path-prefix of the file, or None (unclassified)."""

    norm_rel = rel_posix
    if norm_rel.startswith(".aw/records/"):
        tail = norm_rel[len(".aw/records/") :]
        # Order 07 flattened the doc-family types out of docs/ in the .aw/ layout, but the
        # TreePolicy keys (and legacy .agents/) keep the docs/ grouping. Re-insert docs/ for those
        # types so the flat .aw/records/<type> classifies under the same policy as .agents/docs/<type>.
        slash = tail.find("/")
        first = tail if slash == -1 else tail[:slash]
        if first in _DOCS_FAMILY_PREFIXES:
            # prompt-library maps to the legacy docs/prompts policy key (renamed in Order 07).
            legacy_type = "prompts" if first == "prompt-library" else first
            norm_rel = ".agents/docs/" + legacy_type + tail[len(first) :]
        else:
            norm_rel = ".agents/" + tail

    for root, root_slash, pol in _TREE_POLICY_NORM:
        if norm_rel.startswith(root_slash) or norm_rel == root:
            return pol
    return None


@functools.lru_cache(maxsize=4096)
def _canonical_dep_edge(raw: str) -> Optional[str]:
    """Parse one raw dependency edge token into canonical form (pure, cached)."""
    edge, err = _schema._parse_item_dependency_edge(raw)
    return edge.canonical() if (not err and edge is not None) else None


def _format_structured_dependency(entry: Any) -> Optional[str]:
    """Format one cached structured dependency entry into canonical token form."""
    if isinstance(entry, str):
        return _canonical_dep_edge(entry)
    if isinstance(entry, dict):
        cond = entry.get("condition")
        target = entry.get("target_raw") or entry.get("target_id6") or entry.get("id6")
        if cond == "state":
            ttype = entry.get("target_type")
            req_status = entry.get("required_status")
            if ttype and req_status and target:
                return _canonical_dep_edge(f"state:{ttype}:{req_status}:{target}")
            return None
        if cond == "exists":
            ttype = entry.get("target_type")
            if ttype and target:
                return _canonical_dep_edge(f"exists:{ttype}:{target}")
            return None
        if cond and target:
            return _canonical_dep_edge(f"{cond}:{target}")
        return None
    return None


def _extract_item_dependencies(
    text: str = "", *, state: Any = None
) -> Optional[Tuple[str, ...]]:
    """The artifact's declared `Item-Dependencies` edges in canonical token form, or None.

    Reads the cached `item_dependencies` field from `artifact_meta.State` (falling back to
    `artifact_meta.read_text(text)` when called without a `State`). Returns None when the field
    is ABSENT, and a (possibly empty) tuple when it is present. Reuses
    `ipd_schema.parse_item_dependencies` so the edge grammar, sentinels, target types, and
    canonical token spelling all come from the one owning module. Pure.
    """
    if state is None:
        if "Item-Dependencies:" not in text and "item-dependencies:" not in text:
            return None
        from agent_workflows import artifact_meta as _meta

        state = _meta.read_text(text)
    raw = state.fields.get("item_dependencies")
    if raw is None:
        dep_decl = state.fields.get("dependency_declaration")
        if dep_decl in ("none", "unresolved"):
            return ()
        return None
    if isinstance(raw, (list, tuple)):
        if not raw:
            return ()
        out = []
        for entry in raw:
            tok = _format_structured_dependency(entry)
            if tok is not None:
                out.append(tok)
        return tuple(out)
    if isinstance(raw, str):
        edges, _ready, err = _schema.parse_item_dependencies(raw)
        if err:
            return ()
        return tuple(e.canonical() for e in edges)
    return ()


def _plans_id(text: str) -> Optional[str]:
    """Return the plan's declared `- Id:` value via `artifact_meta.read_text`, or None."""
    if not text:
        return None
    from agent_workflows import artifact_meta as _meta

    st = _meta.read_text(text, record_type="ipd")
    return st.id6 or st.loose_id or None


_TREE_TO_SCAN_ROOTS: Dict[str, Tuple[str, ...]] = {
    "plans": (".aw/records/plans", ".agents/plans"),
    "specs": (".aw/records/specs", ".agents/docs/specs"),
    "research": (".aw/records/research", ".agents/docs/research"),
    "backlog": (".aw/records/backlog", ".agents/backlog"),
    "releases": (".aw/records/releases", ".agents/releases"),
    "walkthroughs": (".aw/records/walkthroughs", ".agents/docs/walkthroughs"),
    "roadmaps": (".aw/records/roadmaps", ".agents/docs/roadmaps"),
    "prompts": (
        ".aw/records/prompt-library",
        ".agents/docs/prompts",
        ".aw/records/prompts",
        ".agents/prompts",
    ),
    "prompt-library": (".aw/records/prompt-library", ".agents/docs/prompts"),
    "comms": (".aw/records/comms", ".agents/comms"),
}


#: The fatal status-parse drift rules that cause an artifact to fail its per-tree status
#: parse. When one of these fires and no Item was produced, attention.scan synthesizes a
#: degraded Item so the broken artifact is visible across CLI surfaces.
FATAL_STATUS_PARSE_RULES: FrozenSet[str] = frozenset(
    {"attention.missing-status", "attention.unknown-status"}
)


#: Framework-owned non-record top-level directories under legacy `.agents/` layouts.
#: Shallow uninventoried-tree discovery skips these names only when `scan()` falls back
#: to `.agents/` because `project_records_dir(repo_root)` does not exist on disk:
#: - `workflows`: legacy system workflow bundle (modern counterpart: `.aw/system/workflows/`).
#: - `skills`: host skill packages (modern counterpart: `.agents/skills/`, also present
#:   on modern installs before `.aw/records/` exists).
#: - `agent-workflows`: legacy install manifest directory holding `managed-sections.json`
#:   (modern counterpart: `.aw/system/managed-sections.json`).
#: - `inbox`: legacy raw-drop inbox (modern counterpart: `.aw/inbox/`).
#: - `runs`: legacy run history (modern counterpart: `.aw/runs/`).
#: - `state`: legacy durable runtime state (modern counterpart: `.aw/state/`).
_LEGACY_AGENTS_NON_RECORD_DIRS: FrozenSet[str] = frozenset(
    {"workflows", "skills", "agent-workflows", "inbox", "runs", "state"}
)


_TREE_TO_META_TYPE: Dict[str, str] = {
    "plans": "ipd",
    "specs": "spec",
    "backlog": "backlog",
    "research": "research",
    "releases": "release",
    "prompts": "prompt",
}


_ACTIVE_META_CTX: contextvars.ContextVar[Optional[Tuple[Any, Any]]] = (
    contextvars.ContextVar("_ACTIVE_META_CTX", default=None)
)


def _filename_id6(name: str) -> Optional[str]:
    """Extract an id6 from an attributed or clustered artifact filename, or None."""
    m_attr = _naming.parse_attributed(name)
    if m_attr is not None:
        return m_attr.id6
    m = _naming.parse_clustered(name)
    if m is None:
        m = _naming.parse_clustered_prefix(name)
    return m.group("id6") if m else None


def _is_metadata_v2_repo(repo_root: Path, records_root: Path) -> bool:
    """Return True when ``records_root`` uses metadata-v2 (``meta/`` log directory present)."""
    return (records_root / "meta").is_dir()


def _compute_records_rel_prefix(repo_root_res: Path, records_root_res: Path) -> str:
    """Compute the repo-relative POSIX prefix for ``records_root_res`` once outside loops.

    Falls back to ``.aw/records`` for companion repositories whose ``records_root`` sits outside
    ``repo_root_res``, matching :func:`artifact_core.repo_relative_posix`.
    """
    try:
        prefix = records_root_res.relative_to(repo_root_res).as_posix()
        return "" if prefix == "." else prefix.rstrip("/")
    except ValueError:
        return ".aw/records"


def _stored_path_to_rel(stored: str, records_rel_prefix: str) -> Optional[str]:
    """Lexically map a cache-stored path (records-relative or ``@repo/...``) to repo-relative POSIX."""
    if not stored:
        return None
    if (
        "\\" not in stored
        and "//" not in stored
        and "/." not in stored
        and not stored.startswith(("@repo/", "/", "./", "../"))
        and stored not in (".", "..")
        and not stored.endswith("/")
    ):
        return f"{records_rel_prefix}/{stored}" if records_rel_prefix else stored
    s = stored.replace("\\", "/")
    if s.startswith("@repo/"):
        tail = s[len("@repo/") :]
        if not tail or tail.startswith("/"):
            return None
        norm = posixpath.normpath(tail)
        if norm in (".", "..") or norm.startswith("../"):
            return None
        return norm
    if s.startswith("/"):
        return None
    norm_s = posixpath.normpath(s)
    if norm_s in (".", "..") or norm_s.startswith("../"):
        return None
    if records_rel_prefix:
        return posixpath.normpath(f"{records_rel_prefix}/{norm_s}")
    return norm_s


def _state_is_log_backed(state: Any, records_root: Optional[Path] = None) -> bool:
    """Return True when ``state`` represents a metadata-v2 log-backed record."""
    if state is None:
        return False
    id6 = getattr(state, "id6", None)
    if not id6 or getattr(state, "id_derived", False):
        return False
    if (
        getattr(state, "created_at", None) is not None
        or getattr(state, "updated_at", None) is not None
        or (getattr(state, "last_seq", 0) or 0) > 0
    ):
        return True
    if records_root is not None:
        from agent_workflows import artifact_meta as _meta

        return _meta._storage_format(records_root, id6) == "log"
    return False


def _item_from_state(
    tree: str,
    rel: str,
    state: Any,
    *,
    repo_root: Path,
    hist_entry: Tuple[Optional[str], Optional[str]] = (None, None),
    post_cutover: bool = False,
    records_root: Optional[Path] = None,
    project_context: Any = None,
    is_log_backed: Optional[bool] = None,
) -> Tuple[Optional[Item], List[core.Drift]]:
    """Build an attention ``Item`` and per-record ``Drift`` directly from ``artifact_meta.State``.

    Reads no Markdown body on metadata-v2 log-backed records: body-derived fields (``oqs``,
    ``rqs``, ``exec_progress``, ``valid_progress``, and fallback ``detail_kind``/``detail_text``
    when ``short_description`` is absent) are left at defaults for :func:`_enrich_body_metrics`.
    """
    from agent_workflows import artifact_meta as _meta

    fields = getattr(state, "fields", None) or {}
    if is_log_backed is None:
        is_log_backed = _state_is_log_backed(state, records_root=records_root)

    if post_cutover and is_log_backed:
        lha, lha_precision = hist_entry
    else:
        lha_precision = None
        if (
            _meta.history is not _meta._ORIGINAL_HISTORY
            or getattr(state, "last_history_day", None) is None
        ):
            lha = _last_history_at_for_state(state, project_context=project_context)
        else:
            lha = state.last_history_day

    sd = getattr(state, "short_description", None)
    if isinstance(sd, str) and sd.strip():
        d_kind: Optional[str] = "summary"
        d_text: Optional[str] = sd.strip()
    else:
        d_kind, d_text = None, None

    deps = _extract_item_dependencies("", state=state)
    rd = _normalize_readiness_value(fields.get("readiness"))

    if tree == "plans":
        status, drift = _resolve_plan_status(rel, state, repo_root)
        if status is None:
            return None, drift
        pid = (
            ""
            if getattr(state, "id_derived", False)
            else (state.id6 or getattr(state, "loose_id", None) or "")
        )
        br_raw = fields.get("blocks_release") or getattr(
            state, "loose_blocks_release", None
        )
        br = str(br_raw).strip() if br_raw not in (None, "") else None
        pr_val = fields.get("priority")
        pr = str(pr_val).strip().split()[0] if pr_val and str(pr_val).strip() else None
        att = _attended_from_fields(fields)
        prole = _plan_role_from_fields(fields, rel)
        return Item(
            pid,
            rel,
            "plans",
            status,
            A.class_of("plans", status),
            None,
            lha,
            blocks_release=br,
            priority=pr,
            detail_kind=d_kind,
            detail_text=d_text,
            readiness=rd,
            oqs=0,
            rqs=0,
            item_dependencies=deps,
            exec_progress=None,
            valid_progress=None,
            last_history_precision=lha_precision,
            attended=att,
            plan_role=prole,
        ), drift

    if tree == "specs":
        if is_log_backed:
            spec_has_history = bool(lha)
            if not spec_has_history:
                spec_has_history = bool(
                    _last_history_at_for_state(state, project_context=project_context)
                )
            drift = specs_mod.validate_spec_state(
                repo_root / rel, state, has_history=spec_has_history
            )
        else:
            spec_text = ""
            if records_root is not None and getattr(state, "path", None):
                try:
                    scan_repo = (
                        _meta._scan_repo_root(project_context, records_root)
                        if project_context is not None
                        else repo_root
                    )
                    spec_abs = _meta.source_path(state.path, records_root, scan_repo)
                    spec_text = spec_abs.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError, ValueError):
                    spec_text = ""
            drift = specs_mod.validate_spec(repo_root / rel, spec_text)
        raw_status = (
            state.status
            if is_log_backed
            else (
                state.legacy_raw_status
                if state.legacy_raw_status is not None
                else state.status
            )
        )
        status = (
            str(raw_status).strip()
            if (raw_status is not None and len(str(raw_status).split()) == 1)
            else None
        )
        if status is None or status not in A.SPEC_STATUSES:
            return None, drift
        kind = fields.get("gate_kind") or None
        ref = fields.get("gate_ref") or None
        summary = fields.get("gate_summary") or None
        gate = None
        if status == "deferred" and kind and ref:
            gate = {"kind": kind, "ref": ref}
            if summary:
                gate["summary"] = summary
        br_val = fields.get("blocks_release")
        br = str(br_val).strip() if br_val not in (None, "") else None
        pr_val = fields.get("priority")
        pr = str(pr_val).strip().split()[0] if pr_val and str(pr_val).strip() else None
        sid = "" if getattr(state, "id_derived", False) else (state.id6 or "")
        return Item(
            sid,
            rel,
            "specs",
            status,
            A.class_of("specs", status),
            gate,
            lha,
            blocks_release=br,
            priority=pr,
            detail_kind=d_kind,
            detail_text=d_text,
            readiness=rd,
            oqs=0,
            rqs=0,
            item_dependencies=deps,
            last_history_precision=lha_precision,
        ), drift

    if tree == "research":
        drift = []
        has_yaml = is_log_backed or bool(
            fields or state.status is not None or state.legacy_raw_status is not None
        )
        if not has_yaml:
            drift.append(
                core.Drift(
                    rel, "attention.missing-status", "no research frontmatter status"
                )
            )
            return None, drift
        is_prompt = fields.get("research_kind") == "research-prompt"
        raw_status = (
            state.legacy_raw_status
            if state.legacy_raw_status is not None
            else state.status
        )
        if raw_status in (None, ""):
            if is_prompt:
                status = ""
                cls = A.READY
            else:
                drift.append(
                    core.Drift(
                        rel,
                        "attention.missing-status",
                        "no research frontmatter status",
                    )
                )
                return None, drift
        else:
            raw_status_str = str(raw_status)
            norm = research_contract.normalize_status(raw_status_str)
            if not norm.ok:
                drift.append(
                    core.Drift(
                        rel,
                        "attention.unknown-status",
                        f"research status {raw_status_str!r}",
                    )
                )
                return None, drift
            status = norm.value or raw_status_str
            cls = A.class_of("research", status)
        rid = "" if getattr(state, "id_derived", False) else (state.id6 or "")
        pr_val = fields.get("priority")
        pr = str(pr_val).strip() if pr_val not in (None, "") else None
        br_val = fields.get("blocks_release")
        br = str(br_val).strip() if br_val not in (None, "") else None
        return Item(
            rid,
            rel,
            "research",
            status,
            cls,
            None,
            lha,
            priority=pr,
            blocks_release=br,
            detail_kind=d_kind,
            detail_text=d_text,
            readiness=rd,
            oqs=0,
            rqs=0,
            item_dependencies=deps,
            last_history_precision=lha_precision,
        ), drift

    if tree == "backlog":
        from agent_workflows import backlog as backlog_mod

        drift = []
        raw_status = (
            state.legacy_raw_status
            if state.legacy_raw_status is not None
            else state.status
        )
        status = (
            str(raw_status).strip()
            if (raw_status is not None and len(str(raw_status).split()) == 1)
            else None
        )
        if status is None:
            drift.append(
                core.Drift(rel, "attention.missing-status", "no backlog Status")
            )
            return None, drift
        if status not in backlog_mod.STATUSES:
            drift.append(
                core.Drift(
                    rel,
                    "attention.unknown-status",
                    f"backlog status {status!r}",
                )
            )
            return None, drift
        gate = None
        g_kind = fields.get("gate_kind") or None
        g_ref = fields.get("gate_ref") or None
        if status == "blocked" and g_kind and g_ref:
            gate = {"kind": g_kind, "ref": g_ref}
        bid = "" if getattr(state, "id_derived", False) else (state.id6 or "")
        pr_val = fields.get("priority")
        pr = str(pr_val).strip() if pr_val not in (None, "") else None
        br_val = fields.get("blocks_release")
        br = str(br_val).strip() if br_val not in (None, "") else None
        return Item(
            bid,
            rel,
            "backlog",
            status,
            A.class_of("backlog", status),
            gate,
            lha,
            priority=pr,
            blocks_release=br,
            detail_kind=d_kind,
            detail_text=d_text,
            readiness=rd,
            oqs=0,
            rqs=0,
            item_dependencies=deps,
            last_history_precision=lha_precision,
        ), drift

    if tree == "releases":
        drift = []
        raw_status = (
            state.legacy_raw_status
            if state.legacy_raw_status is not None
            else state.status
        )
        status = (
            str(raw_status).strip()
            if (raw_status is not None and len(str(raw_status).split()) == 1)
            else None
        )
        if status is None:
            drift.append(
                core.Drift(rel, "attention.missing-status", "no release Status")
            )
            return None, drift
        try:
            cls = A.class_of("releases", status)
        except A.UnknownNativeStatus:
            drift.append(
                core.Drift(
                    rel,
                    "attention.unknown-status",
                    f"release status {status!r}",
                )
            )
            return None, drift
        rid = "" if getattr(state, "id_derived", False) else (state.id6 or "")
        return Item(
            rid,
            rel,
            "releases",
            status,
            cls,
            None,
            lha,
            detail_kind=d_kind,
            detail_text=d_text,
            oqs=0,
            rqs=0,
            item_dependencies=deps,
            last_history_precision=lha_precision,
        ), drift

    if tree == "prompts":
        drift = []
        disp = _prompt_disposition_from_rel(rel)
        if not disp:
            drift.append(
                core.Drift(
                    rel, "attention.missing-status", "prompt has no bucket directory"
                )
            )
            return None, drift
        status = "executed" if disp == "done" else disp
        try:
            cls = A.class_of("prompts", status)
        except A.UnknownNativeStatus:
            drift.append(
                core.Drift(
                    rel,
                    "attention.unknown-status",
                    f"prompt disposition {disp!r}",
                )
            )
            return None, drift
        id6 = "" if getattr(state, "id_derived", False) else (state.id6 or "")
        return Item(
            id6,
            rel,
            "prompts",
            status,
            cls,
            None,
            lha,
            detail_kind=d_kind,
            detail_text=d_text,
            oqs=0,
            rqs=0,
            item_dependencies=deps,
            last_history_precision=lha_precision,
        ), drift

    return None, []


def _is_terminal_state_row(tree_name: str, rel: str, st: Any) -> bool:
    """Fast pure check: True only when ``st`` unambiguously maps to ``DONE`` or ``PARKED``."""
    if tree_name == "specs":
        return False
    if tree_name == "backlog" and "open" in rel.replace("\\", "/").split("/")[:-1]:
        return False
    if tree_name == "prompts":
        disp = _prompt_disposition_from_rel(rel)
        if not disp:
            return False
        status = "executed" if disp == "done" else disp
        try:
            return A.class_of("prompts", status) in (A.DONE, A.PARKED)
        except A.UnknownNativeStatus:
            return False
    raw_status = st.legacy_raw_status if st.legacy_raw_status is not None else st.status
    if tree_name == "plans":
        if raw_status is None:
            raw_status = getattr(st, "loose_status", None)
        if not raw_status or not str(raw_status).strip():
            return False
        status = plans_mod.normalize_status(str(raw_status).strip().split()[0])
        if status not in plans_mod.RECOGNIZED:
            return False
        return A.class_of("plans", status) in (A.DONE, A.PARKED)
    if tree_name == "research":
        if raw_status in (None, ""):
            return False
        norm = research_contract.normalize_status(str(raw_status))
        if not norm.ok:
            return False
        status = norm.value or str(raw_status)
        return A.class_of("research", status) in (A.DONE, A.PARKED)
    if not raw_status or len(str(raw_status).split()) != 1:
        return False
    status = str(raw_status).strip()
    try:
        return A.class_of(tree_name, status) in (A.DONE, A.PARKED)
    except A.UnknownNativeStatus:
        return False


def _scan_db_first(
    repo_root: Path,
    *,
    type_filters: Optional[Collection[str]] = None,
    resolved_selectors: Optional[_sel.BatchSelectorResolution] = None,
    selectors_arg: Optional[Sequence[str]] = None,
    status_filters: Optional[Collection[str]] = None,
    status_not_filters: Optional[Collection[str]] = None,
    extra_id6s: Optional[Collection[str]] = None,
    need_terminal_fields: bool = True,
) -> Tuple[List[Item], List[core.Drift], Dict[str, Any]]:
    """Select and construct attention ``Item`` records directly from SQLite via ``artifact_meta.query``.

    Avoids ``iter_scan_files`` directory walks, per-item ``Path.resolve()`` calls, eager Markdown
    body reads, and N+1 ``artifact_meta.history`` queries on metadata-v2 repositories while
    preserving degraded-item synthesis for both ``valid == 1`` status failures and ``valid == 0``
    / ``incomplete`` records.
    """
    from agent_workflows import artifact_meta as _meta

    all_tracked_meta_types = tuple(_TREE_TO_META_TYPE.values())
    if type_filters:
        meta_types = tuple(
            dict.fromkeys(
                _TREE_TO_META_TYPE[t] for t in type_filters if t in _TREE_TO_META_TYPE
            )
        )
        if not meta_types:
            return [], [], {}
    else:
        meta_types = all_tracked_meta_types
    allowed_meta_types = frozenset(meta_types)
    type_kwargs: Dict[str, Any] = (
        {"type": meta_types[0]} if len(meta_types) == 1 else {"types": meta_types}
    )

    ctx = _meta.legacy_context(repo_root)
    records_root = Path(ctx.logical_roots["records"])
    scan_repo = _meta._scan_repo_root(ctx, records_root)
    scan_repo_str = str(scan_repo) if scan_repo is not None else None
    repo_root_res = Path(repo_root).resolve()
    records_root_res = records_root.resolve()
    records_rel_prefix = _compute_records_rel_prefix(repo_root_res, records_root_res)

    tokens = [str(t).strip(" \t") for t in (selectors_arg or ()) if str(t).strip(" \t")]
    token_lowers = [t.lower() for t in tokens]
    can_pushdown = False
    if extra_id6s is not None:
        can_pushdown = True
    elif tokens and resolved_selectors is not None and resolved_selectors.used_sqlite:
        vocab = selector_vocabulary()
        prefix_lower = (records_rel_prefix + "/").lower() if records_rel_prefix else ""
        if not any(
            (tl in vocab) or (prefix_lower and tl in prefix_lower) or (tl in ".agents/")
            for tl in token_lowers
        ):
            can_pushdown = True

    rows_by_id: Dict[str, Any] = {}
    ordered_rows: List[Any] = []
    incomplete_ids: List[str] = []
    incomplete_seen: set = set()

    def _merge_qres(qr: Any) -> None:
        for inc in getattr(qr, "incomplete", ()) or ():
            if inc not in incomplete_seen:
                incomplete_seen.add(inc)
                incomplete_ids.append(inc)
        for st in qr:
            st_id = getattr(st, "id6", None)
            if st_id:
                if st_id in rows_by_id:
                    continue
                rows_by_id[st_id] = st
            ordered_rows.append(st)

    fetch_fields_eagerly = bool(need_terminal_fields or not can_pushdown)

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        if extra_id6s is not None:
            id_batch = tuple(dict.fromkeys(str(i) for i in extra_id6s if i))
            if id_batch:
                _merge_qres(
                    _meta.query(
                        project_context=ctx,
                        include_fields=True,
                        include_invalid=True,
                        require_file_exists=True,
                        id6s=id_batch,
                        **type_kwargs,
                    )
                )
        elif can_pushdown:
            matched_ids: List[str] = []
            seen_mid: set = set()
            assert resolved_selectors is not None
            for tok, tok_low in zip(tokens, token_lowers):
                tok_res = resolved_selectors.by_token.get(tok)
                if tok_res is not None:
                    for mid in tok_res.matched_ids:
                        if mid not in seen_mid:
                            seen_mid.add(mid)
                            matched_ids.append(mid)
                canonical_id = core.normalize_artifact_id_lookup(tok)
                if canonical_id is not None and canonical_id not in seen_mid:
                    seen_mid.add(canonical_id)
                    matched_ids.append(canonical_id)

            queried_substrings: set = set()
            did_query = False
            for tok in tokens:
                tok_norm = _normalize_rel_posix(tok)
                tok_rel = tok_norm
                for pfx in (
                    (records_rel_prefix + "/") if records_rel_prefix else "",
                    ".aw/records/",
                    ".agents/",
                ):
                    if pfx and tok_rel.lower().startswith(pfx.lower()):
                        tok_rel = tok_rel[len(pfx) :]
                        break
                if not tok_rel or _needs_root_resolution(tok_rel):
                    continue
                for cand_sub in dict.fromkeys((tok_rel, tok_rel.lower())):
                    if cand_sub and cand_sub not in queried_substrings:
                        queried_substrings.add(cand_sub)
                        did_query = True
                        _merge_qres(
                            _meta.query(
                                project_context=ctx,
                                include_fields=fetch_fields_eagerly,
                                include_invalid=True,
                                require_file_exists=True,
                                path_contains=cand_sub,
                                **type_kwargs,
                            )
                        )

            remaining_ids = [mid for mid in matched_ids if mid not in rows_by_id]
            if remaining_ids:
                did_query = True
                _merge_qres(
                    _meta.query(
                        project_context=ctx,
                        include_fields=fetch_fields_eagerly,
                        include_invalid=True,
                        require_file_exists=True,
                        id6s=remaining_ids,
                        **type_kwargs,
                    )
                )

            if not did_query:
                _merge_qres(_meta.query(project_context=ctx, id6s=()))
        else:
            _merge_qres(
                _meta.query(
                    project_context=ctx,
                    include_fields=True,
                    include_invalid=True,
                    require_file_exists=True,
                    **type_kwargs,
                )
            )

        invalid_rows_by_id: Dict[str, Any] = {}
        raw_valid_entries: List[Tuple[str, str, Any]] = []
        for st in ordered_rows:
            if getattr(st, "valid", 1) == 0:
                if getattr(st, "id6", None):
                    invalid_rows_by_id[st.id6] = st
                    if st.id6 not in incomplete_seen:
                        incomplete_seen.add(st.id6)
                        incomplete_ids.append(st.id6)
                continue
            if getattr(st, "type", None) not in allowed_meta_types:
                continue
            if not getattr(st, "path", None):
                continue
            rel = _stored_path_to_rel(st.path, records_rel_prefix)
            if not rel:
                continue
            pol = _classify_tree(rel)
            if pol is None or not pol.tracked:
                continue
            if type_filters and pol.name not in type_filters:
                continue
            if A.is_nonartifact_name(posixpath.basename(rel)):
                continue
            if (
                pol.name == "research"
                and ".data" in rel
                and research_contract.companion_owner_stem(rel) is not None
            ):
                continue
            if st.path.startswith("@repo/") and scan_repo_str is None:
                continue
            raw_valid_entries.append((pol.name, rel, st))

        # Sort by repo-relative path for deterministic duplicate-path/id reporting matching scan().
        raw_valid_entries.sort(key=lambda tup: tup[1])

        items: List[Item] = []
        drift: List[core.Drift] = []
        seen_paths: set = set()
        seen_ids: Dict[str, str] = {}
        state_by_rel: Dict[str, Any] = {}
        valid_candidates: List[Tuple[str, str, Any]] = []

        for tree_name, rel, st in raw_valid_entries:
            if rel in seen_paths:
                drift.append(
                    core.Drift(
                        rel, "attention.duplicate-path", "duplicate normalized path"
                    )
                )
                continue
            seen_paths.add(rel)
            state_by_rel[rel] = st
            valid_candidates.append((tree_name, rel, st))

        if not fetch_fields_eagerly and valid_candidates:
            tok_set_low = set(token_lowers)
            tok_norm_low = {_normalize_rel_posix(t).lower() for t in tokens}
            if len(valid_candidates) <= 25:
                detail_ids = [
                    st.id6
                    for _tn, _r, st in valid_candidates
                    if getattr(st, "id6", None)
                ]
            else:
                detail_ids = [
                    st.id6
                    for tn, r, st in valid_candidates
                    if getattr(st, "id6", None)
                    and (
                        not _is_terminal_state_row(tn, r, st)
                        or _matches_direct_selector_token(
                            st.id6, r, tok_set_low, tok_norm_low
                        )
                    )
                ]
            if detail_ids:
                det_qres = _meta.query(
                    project_context=ctx,
                    include_fields=True,
                    include_invalid=False,
                    id6s=detail_ids,
                    **type_kwargs,
                )
                det_by_id = {st.id6: st for st in det_qres if getattr(st, "id6", None)}
                if det_by_id:
                    updated_candidates: List[Tuple[str, str, Any]] = []
                    for tn, r, st in valid_candidates:
                        full_st = det_by_id.get(getattr(st, "id6", ""))
                        if full_st is not None:
                            state_by_rel[r] = full_st
                            updated_candidates.append((tn, r, full_st))
                        else:
                            updated_candidates.append((tn, r, st))
                    valid_candidates = updated_candidates

        post_cutover = _post_cutover_history_applies(repo_root)
        log_flags = [
            _state_is_log_backed(st, records_root=records_root)
            for _tree_name, _rel, st in valid_candidates
        ]
        hist_by_id: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
        if post_cutover and valid_candidates:
            if fetch_fields_eagerly or len(valid_candidates) <= 25:
                log_states_by_id: Dict[str, Any] = {
                    st.id6: st
                    for (_tree_name, _rel, st), is_log in zip(
                        valid_candidates, log_flags
                    )
                    if is_log
                }
            else:
                detail_id_set = set(detail_ids) if detail_ids else set()
                log_states_by_id = {
                    st.id6: st
                    for (_tree_name, _rel, st), is_log in zip(
                        valid_candidates, log_flags
                    )
                    if is_log and st.id6 in detail_id_set
                }
            if log_states_by_id:
                hist_by_id = _meta.last_history_batch(
                    tuple(log_states_by_id.keys()),
                    project_context=ctx,
                    states=log_states_by_id,
                )

        for (tree_name, rel, st), is_log in zip(valid_candidates, log_flags):
            hist_entry = (
                hist_by_id.get(st.id6, (None, None))
                if (post_cutover and is_log)
                else (None, None)
            )
            rec, rec_drift = _item_from_state(
                tree_name,
                rel,
                st,
                repo_root=repo_root,
                hist_entry=hist_entry,
                post_cutover=post_cutover,
                records_root=records_root,
                project_context=ctx,
                is_log_backed=is_log,
            )
            drift.extend(rec_drift)
            if rec is None:
                state_by_rel.pop(rel, None)
                if any(d.rule in FATAL_STATUS_PARSE_RULES for d in rec_drift):
                    deg_id = _filename_id6(posixpath.basename(rel)) or ""
                    deg_lha, deg_prec = (
                        hist_entry if (post_cutover and is_log) else (None, None)
                    )
                    items.append(
                        Item(
                            id=deg_id,
                            path=rel,
                            tree=tree_name,
                            native_status="-",
                            attention_class=A.BLOCKED,
                            gate=None,
                            last_history_at=deg_lha,
                            last_history_precision=deg_prec,
                        )
                    )
                continue

            if rec.id:
                if rec.id in seen_ids:
                    drift.append(
                        core.Drift(
                            rel,
                            "attention.duplicate-id",
                            A.escape_detail(f"id {rec.id} also on {seen_ids[rec.id]}"),
                        )
                    )
                else:
                    seen_ids[rec.id] = rel
            items.append(rec)

        if incomplete_ids:
            bm_inc = _meta.body_metrics_batch(id6s=incomplete_ids, project_context=ctx)
            for inc_id in incomplete_ids:
                inc_stored: Optional[str] = None
                bm_row = bm_inc.get(inc_id)
                if bm_row is not None and bm_row.path:
                    inc_stored = bm_row.path
                elif inc_id in invalid_rows_by_id:
                    cand_path = getattr(invalid_rows_by_id[inc_id], "path", None)
                    if cand_path:
                        inc_stored = cand_path

                inc_rel = (
                    _stored_path_to_rel(inc_stored, records_rel_prefix)
                    if inc_stored
                    else None
                )
                inc_pol = _classify_tree(inc_rel) if inc_rel else None
                if (
                    inc_rel
                    and inc_pol is not None
                    and inc_pol.tracked
                    and not A.is_nonartifact_name(posixpath.basename(inc_rel))
                    and not (
                        inc_pol.name == "research"
                        and ".data" in inc_rel
                        and research_contract.companion_owner_stem(inc_rel) is not None
                    )
                ):
                    if type_filters and inc_pol.name not in type_filters:
                        continue
                    if can_pushdown and extra_id6s is None:
                        inc_id_low = inc_id.lower()
                        inc_rel_low = inc_rel.lower()
                        if not any(
                            tl == inc_id_low or tl in inc_rel_low for tl in token_lowers
                        ):
                            continue
                    elif extra_id6s is not None and inc_id not in set(extra_id6s):
                        continue
                    if inc_rel in seen_paths:
                        continue
                    seen_paths.add(inc_rel)
                    drift.append(
                        core.Drift(
                            inc_rel,
                            "attention.missing-status",
                            f"incomplete metadata record {inc_id}",
                        )
                    )
                    items.append(
                        Item(
                            id=inc_id,
                            path=inc_rel,
                            tree=inc_pol.name,
                            native_status="-",
                            attention_class=A.BLOCKED,
                            gate=None,
                            last_history_at=None,
                        )
                    )
                else:
                    if type_filters:
                        continue
                    log_rel = (
                        f"{records_rel_prefix}/meta/{inc_id}.jsonl"
                        if records_rel_prefix
                        else f"meta/{inc_id}.jsonl"
                    )
                    if can_pushdown and extra_id6s is None:
                        inc_id_low = inc_id.lower()
                        log_rel_low = log_rel.lower()
                        if not any(
                            tl == inc_id_low or tl in log_rel_low for tl in token_lowers
                        ):
                            continue
                    elif extra_id6s is not None and inc_id not in set(extra_id6s):
                        continue
                    log_path = records_root / "meta" / f"{inc_id}.jsonl"
                    loc = log_rel if log_path.exists() else inc_id
                    drift.append(
                        core.Drift(
                            loc,
                            "attention.missing-status",
                            f"incomplete metadata record {inc_id}",
                        )
                    )

    if not type_filters and not tokens and extra_id6s is None:
        from agent_workflows.project_context import project_records_dir

        records_dir = project_records_dir(repo_root)
        using_legacy_agents_fallback = False
        if not records_dir.is_dir():
            records_dir = repo_root / ".agents"
            using_legacy_agents_fallback = True
        if records_dir.is_dir():
            for entry in sorted(records_dir.iterdir(), key=lambda p: p.name):
                if not entry.is_dir():
                    continue
                if (
                    using_legacy_agents_fallback
                    and entry.name in _LEGACY_AGENTS_NON_RECORD_DIRS
                ):
                    continue
                if core.is_ignored_path(entry, repo_root):
                    continue
                rel_dir = (
                    f"{records_rel_prefix}/{entry.name}"
                    if records_rel_prefix
                    else entry.name
                )
                if _classify_tree(rel_dir) is None and not any(
                    pol.root.startswith(rel_dir + "/") for pol in A.TREE_POLICY
                ):
                    drift.append(
                        core.Drift(
                            rel_dir,
                            "attention.uninventoried-tree",
                            "tree directory under records root matching no policy",
                        )
                    )

    items = _annotate_discharged_gates(items, repo_root=repo_root, meta_ctx=ctx)
    items = sort_items(items)
    drift.sort(key=lambda d: (d.location, d.rule))
    return items, drift, state_by_rel


def _count_merged_question_stats(
    text: str,
    v2_statuses: Optional[Mapping[str, str]] = None,
) -> Tuple[int, int]:
    """Compute ``(unresolved_oqs, resolved_rqs)`` merging legacy Markdown with ``v2`` statuses.

    Uses exact ``v2``-over-``legacy`` precedence so a ``v2`` question shadowing a legacy
    Markdown ``qid`` is never double-counted.
    """
    from agent_workflows import open_questions as _oq_mod

    merged: Dict[str, str] = {
        rec["qid"]: rec["status"] for rec in _oq_mod.parse_legacy_open_questions(text)
    }
    if v2_statuses:
        for qid, st in v2_statuses.items():
            merged[str(qid)] = str(st)
    oqs = sum(1 for st in merged.values() if st in ("open", "deferred"))
    rqs = sum(1 for st in merged.values() if st == "resolved")
    return oqs, rqs


def _enrich_body_metrics(
    repo_root: Path,
    items: List[Item],
    state_by_rel: Mapping[str, Any],
    ctx: Any,
    *,
    only_paths: Optional[Collection[str]] = None,
) -> List[Item]:
    """Populate body-derived metrics for target rows from ``body_metrics_batch`` or lazy file reads.

    Skips non-target rows (when ``only_paths`` is provided) and degraded items
    (``native_status == "-"``), looks up stored ``state.path`` keys in one batched SQLite query
    opening zero Markdown files on cache hit, preserves ``short_description`` precedence when
    ``it.detail_text`` is already populated, and falls back to single-file reads via
    :func:`artifact_meta.source_path` only for individual cache misses.
    """
    if not items:
        return items
    only_set: Optional[set[str]] = None
    if only_paths is not None:
        only_set = set(only_paths)
        if not only_set:
            return items

    target_paths: List[str] = []
    has_targets = False
    for it in items:
        if only_set is not None and it.path not in only_set:
            continue
        if it.native_status == "-":
            continue
        has_targets = True
        st = state_by_rel.get(it.path)
        if st is not None and getattr(st, "path", None):
            target_paths.append(st.path)

    if not has_targets:
        return items

    from agent_workflows import artifact_meta as _meta

    metrics_by_path: Dict[str, Any] = {}
    v2_oq_by_id: Dict[str, Dict[str, str]] = {}
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        if target_paths:
            metrics_by_path = _meta.body_metrics_batch(
                paths=target_paths, project_context=ctx
            )
        missed_ids: List[str] = []
        for it in items:
            if (only_set is not None and it.path not in only_set) or (
                it.native_status == "-"
            ):
                continue
            st = state_by_rel.get(it.path)
            stored_path = getattr(st, "path", None) if st is not None else None
            if stored_path and stored_path in metrics_by_path:
                continue
            art_id = it.id or (getattr(st, "id6", None) if st is not None else None)
            if art_id:
                missed_ids.append(art_id)
        if missed_ids and ctx is not None:
            v2_oq_by_id = _meta.open_question_counts(missed_ids, project_context=ctx)

    records_root: Optional[Path] = None
    scan_repo: Optional[Path] = None

    out: List[Item] = []
    for it in items:
        if (only_set is not None and it.path not in only_set) or (
            it.native_status == "-"
        ):
            out.append(it)
            continue

        st = state_by_rel.get(it.path)
        stored_path = getattr(st, "path", None) if st is not None else None
        bm = metrics_by_path.get(stored_path) if stored_path else None
        if bm is not None:
            exec_prog = bm.exec_progress if it.tree == "plans" else it.exec_progress
            valid_prog = bm.valid_progress if it.tree == "plans" else it.valid_progress
            if it.detail_text is None:
                d_kind, d_text = bm.detail_kind, bm.detail_text
            else:
                d_kind, d_text = it.detail_kind, it.detail_text
            out.append(
                it._replace(
                    oqs=bm.oqs,
                    rqs=bm.rqs,
                    exec_progress=exec_prog,
                    valid_progress=valid_prog,
                    detail_kind=d_kind,
                    detail_text=d_text,
                )
            )
            continue

        # Cache miss (unindexed file, cleared body_metrics, or legacy fixture): read one file lazily.
        if records_root is None and ctx is not None:
            records_root = Path(ctx.logical_roots["records"])
            scan_repo = _meta._scan_repo_root(ctx, records_root)
        if stored_path and records_root is not None:
            try:
                abs_p = _meta.source_path(stored_path, records_root, scan_repo)
            except Exception:
                abs_p = resolve_logical_record_path(
                    repo_root, it.path, records_root=records_root
                )
        else:
            abs_p = resolve_logical_record_path(
                repo_root, it.path, records_root=records_root
            )
        try:
            text = abs_p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            text = ""

        art_id = it.id or (getattr(st, "id6", None) if st is not None else None)
        oqs, rqs = _count_merged_question_stats(
            text, v2_oq_by_id.get(art_id) if art_id else None
        )
        if it.tree == "plans":
            exec_prog, valid_prog = _extract_checklist_progress(text)
        else:
            exec_prog, valid_prog = it.exec_progress, it.valid_progress
        if it.detail_text is None:
            d_kind, d_text = _extract_detail(text)
            if d_text is None and st is not None:
                title_val = getattr(st, "title", None)
                if isinstance(title_val, str) and title_val.strip():
                    d_kind, d_text = "title", title_val.strip()
        else:
            d_kind, d_text = it.detail_kind, it.detail_text

        out.append(
            it._replace(
                oqs=oqs,
                rqs=rqs,
                exec_progress=exec_prog,
                valid_progress=valid_prog,
                detail_kind=d_kind,
                detail_text=d_text,
            )
        )
    return out


def scan(
    repo_root: Path, type_filters: Optional[Collection[str]] = None
) -> Tuple[List[Item], List[core.Drift]]:
    """Full deterministic scan of the tracked trees via `artifact_meta.query`. Pure read."""

    from agent_workflows import artifact_meta as _meta

    items: List[Item] = []
    drift: List[core.Drift] = []
    seen_ids: Dict[str, str] = {}
    seen_paths: set = set()

    scan_roots = None
    query_type: Optional[str] = None
    if type_filters:
        collected = []
        meta_types = []
        for t in type_filters:
            if t in _TREE_TO_SCAN_ROOTS:
                collected.extend(_TREE_TO_SCAN_ROOTS[t])
            else:
                collected = None
                break
            mt = _TREE_TO_META_TYPE.get(t)
            if mt:
                meta_types.append(mt)
        if collected is not None and collected:
            scan_roots = tuple(dict.fromkeys(collected))
        unique_mt = tuple(dict.fromkeys(meta_types))
        if len(unique_mt) == 1 and len(type_filters) == 1:
            query_type = unique_mt[0]

    ctx = _meta.legacy_context(repo_root)
    records_root = Path(ctx.logical_roots["records"])
    repo_root_res = Path(repo_root).resolve()
    records_root_res = records_root.resolve()
    records_rel_prefix = _compute_records_rel_prefix(repo_root_res, records_root_res)
    is_v2 = _is_metadata_v2_repo(repo_root, records_root)
    post_cutover = _post_cutover_history_applies(repo_root)

    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        q_kwargs: Dict[str, Any] = {"project_context": ctx, "include_fields": True}
        if query_type is not None:
            q_kwargs["type"] = query_type
        qres = _meta.query(**q_kwargs)

        state_by_rel: Dict[str, Any] = {}
        for st in qres:
            if not st.path:
                continue
            st_rel = _stored_path_to_rel(st.path, records_rel_prefix)
            if st_rel is None:
                continue
            state_by_rel[st_rel] = st

        hist_by_id: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
        bm_by_path: Dict[str, Any] = {}
        scan_v2_oq_by_id: Optional[Dict[str, Dict[str, str]]] = None
        if is_v2 and state_by_rel:
            if post_cutover:
                log_states_by_id = {
                    st.id6: st
                    for st in state_by_rel.values()
                    if _state_is_log_backed(st, records_root=records_root)
                }
                if log_states_by_id:
                    hist_by_id = _meta.last_history_batch(
                        tuple(log_states_by_id.keys()),
                        project_context=ctx,
                        states=log_states_by_id,
                    )
            stored_paths = [
                st.path for st in state_by_rel.values() if getattr(st, "path", None)
            ]
            if stored_paths:
                bm_by_path = _meta.body_metrics_batch(
                    paths=stored_paths, project_context=ctx
                )

        incomplete_ids: List[str] = list(getattr(qres, "incomplete", ()) or ())
        incomplete_set = set(incomplete_ids)
        handled_incomplete: set = set()
        batched_history_paths: set = set()

        scan_files = (
            core.iter_scan_files(repo_root, scan_roots=scan_roots)
            if scan_roots
            else core.iter_scan_files(repo_root)
        )

        for f in scan_files:
            rel = _rel_posix(repo_root, f)
            # only artifacts under an inventoried tree matter; the four root docs + READMEs are not artifacts
            pol = _classify_tree(rel)
            if pol is None:
                if not A.is_exempt_unclassified(rel):
                    drift.append(
                        core.Drift(
                            rel,
                            "attention.unclassified-tree",
                            "file under no inventoried tree",
                        )
                    )
                continue
            if not pol.tracked:
                continue
            if A.is_nonartifact_name(Path(rel).name):
                continue

            # IPD 33juw-zon88 E-06 (Set rescomp): companion files belonging to a research document
            # companion directory (<doc-stem>.data/) are not artifacts and are not tracked by
            # attention (an orphaned companion is policed by check.research-companion-orphaned).
            if pol.name == "research" and ".data" in rel:
                from agent_workflows import research_contract as _rc

                try:
                    f_res = f.resolve()
                except OSError:
                    f_res = f
                if f_res.is_relative_to(records_root_res):
                    res_root_dir = (
                        records_root_res / "research"
                        if f_res.is_relative_to(records_root_res / "research")
                        else records_root_res
                    )
                else:
                    res_root_dir = repo_root_res / ".agents" / "docs" / "research"
                if _rc.companion_owner_stem(f, res_root_dir) is not None:
                    continue

            try:
                text = f.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                drift.append(
                    core.Drift(rel, "attention.unreadable", "cannot read/decode")
                )
                unr_id = _filename_id6(f.name)
                if unr_id and unr_id in incomplete_set:
                    handled_incomplete.add(unr_id)
                continue

            if rel in seen_paths:
                drift.append(
                    core.Drift(
                        rel, "attention.duplicate-path", "duplicate normalized path"
                    )
                )
                continue
            seen_paths.add(rel)

            meta_type = _TREE_TO_META_TYPE.get(pol.name, "ipd")
            state = state_by_rel.get(rel)
            state_from_db = state is not None
            if state is None:
                cand_id = _filename_id6(f.name)
                if not cand_id:
                    st_probe = _meta.read_text(text, record_type=meta_type)
                    cand_id = st_probe.id6 or st_probe.loose_id
                if cand_id and cand_id in incomplete_set:
                    handled_incomplete.add(cand_id)
                    drift.append(
                        core.Drift(
                            rel,
                            "attention.missing-status",
                            f"incomplete metadata record {cand_id}",
                        )
                    )
                    items.append(
                        Item(
                            id=cand_id,
                            path=rel,
                            tree=pol.name,
                            native_status="-",
                            attention_class=A.BLOCKED,
                            gate=None,
                            last_history_at=None,
                        )
                    )
                    continue
                state = _meta.read_text(text, record_type=meta_type)

            if (
                is_v2
                and state_from_db
                and (_record_for is _ORIGINAL_RECORD_FOR)
                and _state_is_log_backed(state, records_root=records_root)
            ):
                hist_entry = (
                    hist_by_id.get(state.id6, (None, None))
                    if post_cutover
                    else (None, None)
                )
                rec, rec_drift = _item_from_state(
                    pol.name,
                    rel,
                    state,
                    repo_root=repo_root,
                    hist_entry=hist_entry,
                    post_cutover=post_cutover,
                    records_root=records_root,
                    project_context=ctx,
                )
                if rec is None:
                    drift.extend(rec_drift)
                    if any(d.rule in FATAL_STATUS_PARSE_RULES for d in rec_drift):
                        deg_id = _filename_id6(f.name) or ""
                        if post_cutover:
                            batched_history_paths.add(rel)
                        deg_lha, deg_prec = hist_entry if post_cutover else (None, None)
                        items.append(
                            Item(
                                id=deg_id,
                                path=rel,
                                tree=pol.name,
                                native_status="-",
                                attention_class=A.BLOCKED,
                                gate=None,
                                last_history_at=deg_lha,
                                last_history_precision=deg_prec,
                            )
                        )
                    continue
                if post_cutover:
                    batched_history_paths.add(rel)
                bm = (
                    bm_by_path.get(state.path) if getattr(state, "path", None) else None
                )
                bm_match = None
                if bm is not None and bm.mtime_ns is not None and bm.size is not None:
                    try:
                        fst = f.stat()
                        if fst.st_mtime_ns == bm.mtime_ns and fst.st_size == bm.size:
                            bm_match = bm
                    except OSError:
                        bm_match = None
                if bm_match is not None:
                    exec_prog = (
                        bm_match.exec_progress
                        if pol.name == "plans"
                        else rec.exec_progress
                    )
                    valid_prog = (
                        bm_match.valid_progress
                        if pol.name == "plans"
                        else rec.valid_progress
                    )
                    if rec.detail_text is None:
                        d_kind, d_text = bm_match.detail_kind, bm_match.detail_text
                    else:
                        d_kind, d_text = rec.detail_kind, rec.detail_text
                    rec = rec._replace(
                        oqs=bm_match.oqs,
                        rqs=bm_match.rqs,
                        exec_progress=exec_prog,
                        valid_progress=valid_prog,
                        detail_kind=d_kind,
                        detail_text=d_text,
                    )
                else:
                    if scan_v2_oq_by_id is None:
                        all_v2_ids = [
                            st.id6
                            for st in state_by_rel.values()
                            if getattr(st, "id6", None)
                        ]
                        scan_v2_oq_by_id = (
                            _meta.open_question_counts(all_v2_ids, project_context=ctx)
                            if all_v2_ids
                            else {}
                        )
                    oqs, rqs = _count_merged_question_stats(
                        text, scan_v2_oq_by_id.get(state.id6)
                    )
                    if pol.name == "plans":
                        exec_prog, valid_prog = _extract_checklist_progress(text)
                    else:
                        exec_prog, valid_prog = rec.exec_progress, rec.valid_progress
                    if rec.detail_text is None:
                        d_kind, d_text = _extract_detail(text)
                    else:
                        d_kind, d_text = rec.detail_kind, rec.detail_text
                    rec = rec._replace(
                        oqs=oqs,
                        rqs=rqs,
                        exec_progress=exec_prog,
                        valid_progress=valid_prog,
                        detail_kind=d_kind,
                        detail_text=d_text,
                    )
            else:
                tok = _ACTIVE_META_CTX.set((state, ctx))
                try:
                    rec, rec_drift = _record_for(pol.name, rel, f, text)
                finally:
                    _ACTIVE_META_CTX.reset(tok)
                if rec is not None:
                    deps = _extract_item_dependencies(text, state=state)
                    if deps is not None:
                        rec = rec._replace(item_dependencies=deps)

            drift.extend(rec_drift)
            if rec is None:
                if any(d.rule in FATAL_STATUS_PARSE_RULES for d in rec_drift):
                    deg_id = _filename_id6(f.name) or ""
                    items.append(
                        Item(
                            id=deg_id,
                            path=rel,
                            tree=pol.name,
                            native_status="-",
                            attention_class=A.BLOCKED,
                            gate=None,
                            last_history_at=None,
                        )
                    )
                continue

            if rec.id:
                if rec.id in seen_ids:
                    drift.append(
                        core.Drift(
                            rel,
                            "attention.duplicate-id",
                            A.escape_detail(f"id {rec.id} also on {seen_ids[rec.id]}"),
                        )
                    )
                else:
                    seen_ids[rec.id] = rel
            items.append(rec)

        # Report any remaining invalid/incomplete records from artifact_meta.query() so an
        # invalid record is never silently dropped (44ham-gex85 E-02).
        for inc_id in incomplete_ids:
            if inc_id in handled_incomplete:
                continue
            log_path = records_root / "meta" / f"{inc_id}.jsonl"
            loc = _rel_posix(repo_root, log_path) if log_path.exists() else inc_id
            drift.append(
                core.Drift(
                    loc,
                    "attention.missing-status",
                    f"incomplete metadata record {inc_id}",
                )
            )

    # E-04 (IPD 86tef-qic15): shallow discovery of uninventoried records trees.
    # When a tree exists on disk but has no entry in SCAN_ROOTS, iter_scan_files never opens it,
    # so no per-file check can see it. A shallow listing of the records root surfaces such trees.
    if not type_filters:
        from agent_workflows.project_context import project_records_dir

        records_dir = project_records_dir(repo_root)
        using_legacy_agents_fallback = False
        if not records_dir.is_dir():
            records_dir = repo_root / ".agents"
            using_legacy_agents_fallback = True
        if records_dir.is_dir():
            for entry in sorted(records_dir.iterdir(), key=lambda p: p.name):
                if not entry.is_dir():
                    continue
                if (
                    using_legacy_agents_fallback
                    and entry.name in _LEGACY_AGENTS_NON_RECORD_DIRS
                ):
                    continue
                if core.is_ignored_path(entry, repo_root):
                    continue
                rel_dir = _rel_posix(repo_root, entry)
                if _classify_tree(rel_dir) is None and not any(
                    pol.root.startswith(rel_dir + "/") for pol in A.TREE_POLICY
                ):
                    drift.append(
                        core.Drift(
                            rel_dir,
                            "attention.uninventoried-tree",
                            "tree directory under records root matching no policy",
                        )
                    )

    # setupmarker Order 01: the operational-action ledger was DELETED (it was redundant with backlog
    # and its eager mkdir made this read path stamp `.aw/state/` into every scanned repo - write-on-
    # read). "Setup pending" is now DERIVED read-only from the `.aw/setup-repo-needed.md` marker
    # (see `setup_needed`), not scanned as an action tree here.

    # IPD 80tig-rad41 E-02: reclassify STALE research so finished-but-unpromoted `todo` no longer
    # masquerades as `ready`. The RUN/cited-by-executed signal is manifest-level + cross-tree, so it
    # cannot live in the status-only, pure/total `class_of`; instead we apply it here as a post-scan
    # pass keyed by research id6 (the lower-drift option per the IPD WIRING note + OQ-01). A RUN or
    # cited-by-executed `todo` doc is reclassed READY -> PARKED (dropped from the default actionable
    # board; child 01's `aw check`/`aw research index --check` owns the fail-closed stale-state drift,
    # so attention does NOT re-emit it). `active` is a genuine live state and is NOT touched; a
    # genuinely-unrun `todo` prompt stays READY (actionable). No new attention class is introduced.
    # (rstodo 28fuq-tuh32: the hot state was renamed `intake` -> `todo`; native_status is normalized to the
    # canonical `todo` at the scanner, so a legacy `intake` doc is handled identically here.)
    items = _reclassify_stale_research(repo_root, items)

    # rereview 45hes-hab67 E-04: bulk-resolve review staleness for candidate reviewed/approved plans in one call.
    # Only plans in reviewed/approved/auto-approved can ever be review-stale; skipping terminal and
    # draft/to-review plans avoids reading and parsing ~1,900 executed plans on every attention scan.
    items = _annotate_attended_orchestrators(items)
    items = _annotate_discharged_gates(items, repo_root=repo_root, meta_ctx=ctx)
    plan_items = [
        it
        for it in items
        if it.tree == "plans"
        and it.native_status in ("reviewed", "approved", "auto-approved")
    ]
    if plan_items:
        try:
            from agent_workflows.plan_readiness import review_staleness_index

            stale_map = review_staleness_index(
                repo_root,
                [
                    resolve_logical_record_path(
                        repo_root, it.path, records_root=records_root_res
                    )
                    for it in plan_items
                ],
            )
            if stale_map:
                items = [
                    (
                        it._replace(review_stale=stale_map[it.path].reasons)
                        if it.tree == "plans" and it.path in stale_map
                        else it
                    )
                    for it in items
                ]
        except Exception:
            pass

    # worksequence 80bup-tip78 E-04: the default order is unchanged. `sort_items` with the default key
    # reproduces exactly the `(class order, path, id)` tuple this line always used, which is what makes
    # `aw next` byte-identical to the pre-rename `aw attention`.
    if post_cutover:
        remaining_hist = [it for it in items if it.path not in batched_history_paths]
        if remaining_hist:
            with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
                items = [
                    (
                        it
                        if it.path in batched_history_paths
                        else _with_post_cutover_history(
                            it, state_by_rel.get(it.path), ctx
                        )
                    )
                    for it in items
                ]

    items = sort_items(items)
    drift.sort(key=lambda d: (d.location, d.rule))
    return items, drift


_ORIGINAL_SCAN = scan


# --------------------------------------------------------------------------------------
# Multi-project federation scan (Set awfed Order 05, 46gay-suz87; R6.1-R6.3, D1, D2, D6)
# --------------------------------------------------------------------------------------


class FederatedScanResult(NamedTuple):
    """Result of scanning the current project plus selected federation peers read-only."""

    local_project: Optional[str]
    items: List[Item]
    drift: List[core.Drift]
    local_drift: List[core.Drift]
    peer_drift: List[core.Drift]
    peers: List[A.PeerSummary]
    known_paths: Tuple[str, ...] = ()


def parse_federation_projects(
    raw: Optional[Any],
) -> Optional[Tuple[str, ...]]:
    """Parse ``--projects`` values into an ordered, deduplicated tuple of federation names.

    Returns ``None`` when ``raw`` was not supplied (``None`` or empty list). Raises
    ``ValueError`` if supplied with no valid names (e.g. ``--projects ""``).
    """
    if raw is None:
        return None
    if isinstance(raw, str):
        chunks = [raw]
    else:
        chunks = [str(v) for v in raw if v is not None]
        if not chunks:
            return None
    out: List[str] = []
    seen: set[str] = set()
    for chunk in chunks:
        for part in chunk.split(","):
            tok = part.strip()
            if tok and tok not in seen:
                seen.add(tok)
                out.append(tok)
    if not out:
        raise ValueError("--projects requires at least one federation name")
    return tuple(out)


def _peer_artifact_to_item(
    peer_name: str,
    art: _fed.PeerArtifact,
) -> Tuple[Optional[Item], List[core.Drift]]:
    """Convert one read-only ``PeerArtifact`` into an attention ``Item`` and per-artifact drift."""
    tree = art.artifact_type
    if tree not in A.TRACKED_TREES:
        return None, []

    loc = f"{peer_name}:{art.rel_path}"
    drift: List[core.Drift] = []

    if tree == "plans":
        raw_st = (art.status or "").strip()
        if not raw_st:
            return None, [core.Drift(loc, "attention.missing-status", "no plan Status")]
        status = plans_mod.normalize_status(raw_st.split()[0])
        if status not in plans_mod.RECOGNIZED:
            return None, [
                core.Drift(
                    loc,
                    "attention.unknown-status",
                    f"plan status {status!r}",
                )
            ]
        disp = _plan_disposition_from_rel(art.rel_path) or (art.bucket or "")
        norm_disp = "executed" if disp == "done" else disp
        canonical_terminal_dir = plans_mod.DIR_TERMINAL.get(norm_disp)
        if (
            canonical_terminal_dir is not None
            and canonical_terminal_dir != status
            and status in plans_mod.TERMINAL
        ):
            drift.append(
                core.Drift(
                    loc,
                    "attention.disposition-mismatch",
                    f"dir {disp} vs status {status}",
                )
            )
    elif tree == "specs":
        raw_st = (art.status or "").strip()
        if not raw_st or len(raw_st.split()) != 1:
            return None, [core.Drift(loc, "attention.missing-status", "no spec Status")]
        if raw_st not in A.SPEC_STATUSES:
            return None, [
                core.Drift(
                    loc,
                    "attention.unknown-status",
                    f"spec status {raw_st!r}",
                )
            ]
        status = raw_st
    elif tree == "research":
        raw_st = (art.status or "").strip()
        if not raw_st:
            return None, [
                core.Drift(
                    loc, "attention.missing-status", "no research frontmatter status"
                )
            ]
        norm = research_contract.normalize_status(raw_st)
        if not norm.ok:
            return None, [
                core.Drift(
                    loc,
                    "attention.unknown-status",
                    f"research status {raw_st!r}",
                )
            ]
        status = norm.value or raw_st
    elif tree == "backlog":
        from agent_workflows import backlog as backlog_mod

        raw_st = (art.status or "").strip()
        if not raw_st or len(raw_st.split()) != 1:
            return None, [
                core.Drift(loc, "attention.missing-status", "no backlog Status")
            ]
        if raw_st not in backlog_mod.STATUSES:
            return None, [
                core.Drift(
                    loc,
                    "attention.unknown-status",
                    f"backlog status {raw_st!r}",
                )
            ]
        status = raw_st
    elif tree == "releases":
        raw_st = (art.status or "").strip()
        if not raw_st or len(raw_st.split()) != 1:
            return None, [
                core.Drift(loc, "attention.missing-status", "no release Status")
            ]
        status = raw_st
    elif tree == "prompts":
        disp = (
            _prompt_disposition_from_rel(art.rel_path)
            or (art.bucket or "")
            or (art.status or "").strip()
        )
        if not disp:
            return None, [
                core.Drift(
                    loc, "attention.missing-status", "prompt has no bucket directory"
                )
            ]
        status = "executed" if disp == "done" else disp
    else:
        return None, []

    try:
        cls = A.class_of(tree, status)
    except A.UnknownNativeStatus:
        drift.append(
            core.Drift(loc, "attention.unknown-status", f"{tree} status {status!r}")
        )
        return None, drift

    item_deps: Optional[Tuple[str, ...]] = None
    if art.item_dependencies:
        canon_deps: List[str] = []
        for raw_dep in art.item_dependencies:
            tok = _canonical_dep_edge(raw_dep)
            canon_deps.append(tok if tok is not None else raw_dep)
        item_deps = tuple(canon_deps)

    prole = (
        _plan_role_from_fields(
            {"plan_role": art.plan_role} if art.plan_role else None,
            art.rel_path,
        )
        if tree == "plans"
        else None
    )
    detail_kind = "title" if art.title else None
    detail_text = art.title if art.title else None

    return (
        Item(
            id=art.id6,
            path=art.rel_path,
            tree=tree,
            native_status=status,
            attention_class=cls,
            gate=None,
            last_history_at=None,
            priority=art.priority,
            blocks_release=None,
            detail_kind=detail_kind,
            detail_text=detail_text,
            readiness=None,
            oqs=0,
            rqs=0,
            item_dependencies=item_deps,
            plan_role=prole,
            project=peer_name,
        ),
        drift,
    )


def scan_federation(
    repo_root: Path,
    *,
    projects: Optional[Sequence[str]] = None,
    type_filters: Optional[Collection[str]] = None,
    check_peers: bool = False,
    aw_home: Optional[str] = None,
) -> FederatedScanResult:
    """Scan the current project and selected federation peers strictly read-only (R6.1-R6.3).

    Reads tracked ``federation.name`` and ``federation.peers`` through
    ``project_context.resolve_project_context`` (via ``federation.read_project_federation_config``),
    scans the current project normally (tagging local items with ``project=local_project``),
    resolves each selected peer via ``federation.resolve_peer`` (D8(a)), and reads resolved peer
    items at the peer's integration ref via ``federation.inventory_peer_at_ref`` (D6, R4.6).

    Raises ``ValueError`` if ``projects`` names an undeclared peer (D1). Keeps ``local_drift``
    and ``peer_drift`` separate so gating ``drift`` includes peer violations only when
    ``check_peers=True`` (R6.3); ``unavailable`` peers never produce gating drift (R3.3).
    """
    from agent_workflows import config as _cfg

    repo_path = Path(repo_root)
    fed_cfg = _fed.read_project_federation_config(repo_path, aw_home=aw_home)
    local_project: Optional[str] = (
        str(fed_cfg["name"])
        if isinstance(fed_cfg, dict) and isinstance(fed_cfg.get("name"), str)
        else None
    )
    declared_peers: List[str] = (
        [str(p) for p in fed_cfg.get("peers", []) if isinstance(p, str)]
        if isinstance(fed_cfg, dict) and isinstance(fed_cfg.get("peers"), list)
        else []
    )
    declared_set = set(declared_peers)

    if projects is not None:
        requested = parse_federation_projects(projects) or ()
        for name in requested:
            if local_project and name == local_project:
                continue
            if name not in declared_set:
                declared_str = ", ".join(declared_peers) if declared_peers else "(none)"
                raise ValueError(
                    f"undeclared federation peer {name!r}; declared peers: {declared_str}"
                )
        target_peers = [name for name in requested if name != local_project]
    else:
        target_peers = list(declared_peers)

    local_items_raw, local_drift = scan(repo_path, type_filters=type_filters)
    local_items = [it._replace(project=local_project) for it in local_items_raw]

    known_paths: List[str] = [str(repo_path)]
    try:
        known_paths.append(str(repo_path.resolve()))
    except OSError:
        pass
    main_repo_for_paths: Optional[Path] = None
    try:
        from agent_workflows import project_context as _pc

        main_wt = _pc.checkout_main_root(repo_path)
        if main_wt is not None:
            main_repo_for_paths = main_wt
            known_paths.append(str(main_wt))
            known_paths.append(str(main_wt.resolve()))
    except Exception:
        pass
    try:
        eff_aw_home = aw_home if aw_home is not None else str(_cfg.get_aw_home()[0])
        if eff_aw_home:
            known_paths.append(eff_aw_home)
    except Exception:
        pass
    for pin_repo in (repo_path, main_repo_for_paths):
        if pin_repo is None:
            continue
        try:
            _, local_paths_map, _ = _cfg.get_project_federation_value(
                "federation.paths", repo_dir=pin_repo
            )
            if isinstance(local_paths_map, dict):
                for raw_p in local_paths_map.values():
                    if isinstance(raw_p, str) and raw_p:
                        known_paths.append(raw_p)
        except Exception:
            pass

    peers: List[A.PeerSummary] = []
    peer_items: List[Item] = []
    peer_drift: List[core.Drift] = []

    for peer_name in target_peers:
        res = _fed.resolve_peer(repo_path, peer_name, aw_home=aw_home)
        if res.peer_root is not None:
            known_paths.append(str(res.peer_root))
        for cand in res.candidates:
            known_paths.append(str(cand))

        peers.append(
            A.PeerSummary(
                name=res.name,
                status=res.status,
                root_source=res.root_source,
                ref_name=res.ref_name,
                commit_hash=res.commit_hash,
                local_ahead_hint=res.local_ahead_hint,
                reason=res.reason,
            )
        )

        if (
            res.status == _fed.PEER_STATUS_RESOLVED
            and res.peer_root is not None
            and res.ref_name
        ):
            try:
                inv = _fed.inventory_peer_at_ref(
                    res.peer_root,
                    res.ref_name,
                    records_rel=res.records_rel or ".aw/records",
                )
            except ValueError as exc:
                peer_drift.append(
                    core.Drift(
                        f"{peer_name}:{res.records_rel or '.aw/records'}",
                        "attention.unreadable",
                        str(exc),
                    )
                )
                continue

            peer_seen_ids: Dict[str, str] = {}
            for art in inv.artifacts:
                if art.artifact_type not in A.TRACKED_TREES:
                    continue
                if type_filters and art.artifact_type not in type_filters:
                    continue
                rec, rec_drift = _peer_artifact_to_item(peer_name, art)
                peer_drift.extend(rec_drift)
                if rec is None:
                    continue
                if rec.id:
                    if rec.id in peer_seen_ids:
                        peer_drift.append(
                            core.Drift(
                                f"{peer_name}:{rec.path}",
                                "attention.duplicate-id",
                                A.escape_detail(
                                    f"id {rec.id} also on {peer_seen_ids[rec.id]}"
                                ),
                            )
                        )
                    else:
                        peer_seen_ids[rec.id] = rec.path
                peer_items.append(rec)

    all_items = sort_items(local_items + peer_items)
    local_drift_sorted = sorted(local_drift, key=lambda d: (d.location, d.rule))
    peer_drift_sorted = sorted(peer_drift, key=lambda d: (d.location, d.rule))
    gating_drift = (
        sorted(
            local_drift_sorted + peer_drift_sorted, key=lambda d: (d.location, d.rule)
        )
        if check_peers
        else list(local_drift_sorted)
    )

    dedup_known = tuple(dict.fromkeys(kp for kp in known_paths if kp))
    return FederatedScanResult(
        local_project=local_project,
        items=all_items,
        drift=gating_drift,
        local_drift=local_drift_sorted,
        peer_drift=peer_drift_sorted,
        peers=peers,
        known_paths=dedup_known,
    )


# --------------------------------------------------------------------------------------
# Ordering (worksequence 80bup-tip78, E-04 .. E-08)
# --------------------------------------------------------------------------------------

# The filename grammar `YYYYMMDD-<setid>-NN-<id6>-<slug>`, from which `-o set` and `-o order` read.
#
# `set` and `order` are legitimately PARTIAL keys: a name that does not match sorts as ABSENT rather
# than raising. The non-matching population is the RESEARCH corpus, whose grammar is the shared
# clustered CORE followed by its own `.<model>.<kind>.md` facets (see `research_contract.parse_name`),
# plus genuinely grandfathered pre-cutover names.
#
# THE COMMENT THAT USED TO SIT HERE WAS WRONG ABOUT WHY, and attcor `83tuz-din21` E-08 corrects it rather
# than preserving a misleading attribution. It blamed all 156 non-matching names on "grandfathered
# pre-cutover names"; re-measured on this tree, 103 of them were FULLY CONFORMANT modern names that
# this module's own regex rejected because it spelled the set id `[A-Za-z0-9]+`, excluding the HYPHEN
# that `artifact_naming.build_clustered_name` PRODUCES (it kebab-cases the set id) and that
# `artifact_naming._CLUSTERED_RE` accepts. Those 103 (88 plans, 15 backlog) all sorted as absent under
# `-o set` and `-o order`, so the defect was a second private copy of a shared grammar, not history.
#
# THE FIX IS DELEGATION to `artifact_naming`, the SINGLE naming authority, so a third copy of the
# grammar cannot drift from it again. NO REGEX IS WRITTEN IN THIS MODULE: the full-name reading uses
# `parse_clustered`, and the prefix reading uses `parse_clustered_prefix`, which is DEFINED IN THE
# AUTHORITY for this purpose. A prefix reading is needed at all because `parse_clustered` anchors at
# the tail with a CLOSED facet enum and therefore rejects a research name like
# `...-<id6>-<slug>.gpt5.survey.md` whose PREFIX is nonetheless perfectly parseable. (Re-encoding that
# prefix here would have re-created the very duplication this item removes, which
# `tests/test_naming_authority_single_source.py` (deleted in `19313eed`; no live guard currently
# asserts this structural property) formerly refused.)
#
# MEASURED AFTER THE FIX on this tree: 0 disagreements with `parse_clustered` across all 1148
# clustered-conformant items, and 127 items that previously sorted as absent now sort under their true
# set, with 0 items losing a key they previously had.

# `-o priority` ranks high > medium > low. DERIVED from the one shared vocabulary
# (`attention_contract.PRIORITY_ORDER`, itself aligned with `backlog.PRIORITIES` and
# `check_engine._PRIORITY_RANK`) rather than a second hardcoded rank table, which is the mistake
# `ipd_schema` recorded when a duplicated status copy desynced.
_PRIORITY_SORT_RANK = {name: i for i, name in enumerate(A.PRIORITY_ORDER)}
_READINESS_SORT_RANK = {
    name: i
    for i, name in enumerate(
        getattr(A, "READINESS_ORDER", ("go", "go-pending-approval", "no-go"))
    )
}
_RUN_SORT_RANK = {
    name: i
    for i, name in enumerate(
        getattr(
            A,
            "RUN_SORT_ORDER",
            (
                "running",
                "merge-retry",
                "interrupted",
                "merge-unchecked",
                "queued",
                "reviewed",
                "approved",
                "executed",
                "already-landed",
                "fail-gate",
                "fail-depend",
                "fail-lane",
                "fail-begin",
                "fail-merge",
                "fail-verify",
                "failed",
                "not-run",
                "retired",
                "verified-split",
            ),
        )
    )
}

# The sentinel for "this item has no value for the selected key". Sorting is done on a
# `(absent_flag, value, default_tail...)` tuple, where `absent_flag` is 1 for a missing value, so
# absent items land LAST under EVERY key without their value ever being compared (which also avoids
# comparing None with str on Python 3).
_ABSENT = 1
_PRESENT = 0


def _name_grammar_fields(path: str) -> Tuple[Optional[str], Optional[int]]:
    """(set_id, order) parsed from an artifact's FILENAME, or (None, None) when it does not match.

    DELEGATES to the single naming authority first (`artifact_naming.parse_clustered`), so `-o set`
    and `-o order` can never again disagree with the grammar that BUILDS these names (attcor
    `83tuz-din21` E-08). Falls back to the authority's clustered PREFIX only for a name whose tail the
    authority's closed facet enum rejects but whose prefix is well-formed, which is the research
    corpus's `.<model>.<kind>.md` shape.
    """

    name = path.rsplit("/", 1)[-1]
    m = _naming.parse_clustered(name)
    if m is not None:
        try:
            return m.group("set"), int(m.group("nn"))
        except ValueError:  # pragma: no cover - the grammar already pins two digits
            return m.group("set"), None
    m = _naming.parse_clustered_prefix(name)
    if m is None:
        return None, None
    try:
        return m.group("set"), int(m.group("nn"))
    except ValueError:  # pragma: no cover - the grammar already pins two digits
        return m.group("set"), None


def _format_cycle_node(node: Any) -> str:
    """Format a cycle node (bare ``str`` or ``QualifiedId``) for human/agent notices."""
    if isinstance(node, QualifiedId):
        return f"{node.project}/{node.id6}" if node.project else node.id6
    return str(node)


def dependency_depths(items: Sequence[Item]) -> Tuple[Dict[Any, int], List[List[Any]]]:
    """Longest declared prerequisite chain ending at each item, plus any cycles found.

    Returns ``(depth_by_key, cycles)``. When no item carries ``project``, keys are bare ``id6``
    strings (``Dict[str, int]``, ``List[List[str]]``) with byte-identical single-project behavior.
    When items carry ``project`` (federated mode), keys are ``QualifiedId(project, id6)`` (D2),
    every artifact edge resolves relative to the declaring item's own project
    (``edge.project if edge.project is not None else it.project``), and self-edge skipping
    compares full ``QualifiedId`` keys so cross-project colliding IDs still connect.

    Depth 0 means the item declares no prerequisite that is itself present in the view, so roots
    sort first and a dependent always follows what it depends on: the ordering the work must
    actually be done in (spec 76hik-sih74 5.4 rule 4, and the same direction
    `oc_runipd.queue_sort_key` puts `dependency_depth` first in).

    Cycle-safe and non-recursive-on-the-caller's-behalf: a node already on the current path
    contributes 0 rather than recursing forever, so a hand-edited cyclic edge set cannot hang the
    view. Cycles are DETECTED and returned via ``ipd_schema.item_dependency_cycles`` so the caller
    can REPORT them (E-08) instead of silently reordering around a real defect that `aw check` has
    its own rule for. Pure.
    """
    federated_mode = any(it.project is not None for it in items)

    if not federated_mode:
        # Single-project path: keep bare str keys and byte-identical behavior.
        present: Dict[str, Item] = {it.id: it for it in items if it.id}
        edges_by_id: Dict[str, List[str]] = {}
        for it in items:
            if not it.id:
                continue
            targets: List[str] = []
            for token in it.item_dependencies or ():
                edge, err = _schema._parse_item_dependency_edge(token)
                if err or edge is None or edge.is_set_target:
                    continue
                if edge.project is None and edge.id6 in present and edge.id6 != it.id:
                    targets.append(edge.id6)
            edges_by_id[it.id] = sorted(set(targets))

        cycles = _schema.item_dependency_cycles(edges_by_id)
        in_cycle = {node for cyc in cycles for node in cyc}

        depths: Dict[str, int] = {}

        def _depth(node: str, on_path: frozenset) -> int:
            if node in on_path:
                return 0
            cached = depths.get(node)
            if cached is not None:
                return cached
            best = 0
            for target in edges_by_id.get(node, ()):
                best = max(best, 1 + _depth(target, on_path | {node}))
            if not (on_path & in_cycle) and node not in in_cycle:
                depths[node] = best
            return best

        out: Dict[str, int] = {}
        for node in sorted(edges_by_id):
            out[node] = _depth(node, frozenset())
        return out, cycles

    # Federated path (D2): key nodes by QualifiedId(project, id6) so colliding id6s stay distinct.
    present_q: Dict[QualifiedId, Item] = {
        QualifiedId(it.project, it.id): it for it in items if it.id
    }
    edges_by_q: Dict[QualifiedId, List[QualifiedId]] = {}
    for it in items:
        if not it.id:
            continue
        item_key = QualifiedId(it.project, it.id)
        targets_q: List[QualifiedId] = []
        for token in it.item_dependencies or ():
            edge, err = _schema._parse_item_dependency_edge(token)
            if err or edge is None or edge.is_set_target:
                continue
            target_project = edge.project if edge.project is not None else it.project
            target_key = QualifiedId(target_project, edge.id6)
            if target_key in present_q and target_key != item_key:
                targets_q.append(target_key)
        edges_by_q[item_key] = sorted(
            set(targets_q), key=lambda q: (q.project or "", q.id6)
        )

    cycles_q = _schema.item_dependency_cycles(edges_by_q)
    in_cycle_q = {node for cyc in cycles_q for node in cyc}

    depths_q: Dict[QualifiedId, int] = {}

    def _depth_q(node: QualifiedId, on_path: frozenset) -> int:
        if node in on_path:
            return 0
        cached = depths_q.get(node)
        if cached is not None:
            return cached
        best = 0
        for target in edges_by_q.get(node, ()):
            best = max(best, 1 + _depth_q(target, on_path | {node}))
        if not (on_path & in_cycle_q) and node not in in_cycle_q:
            depths_q[node] = best
        return best

    out_q: Dict[QualifiedId, int] = {}
    for node in sorted(edges_by_q, key=lambda q: (q.project or "", q.id6)):
        out_q[node] = _depth_q(node, frozenset())
    return out_q, cycles_q


def _order_key(
    it: Item,
    order_by: str,
    depths: Optional[Mapping[Any, int]],
    repo_root: Optional[Path] = None,
    run_map: Optional[Dict[str, str]] = None,
    times_map: Optional[Mapping[str, _sel.ArtifactTimes]] = None,
) -> Tuple:
    """The PRIMARY sort component for one item under ``order_by``.

    Every branch returns ``(absent_flag, value)`` where ``absent_flag`` is `_ABSENT` for an item that
    carries no value for this key, which is what places it LAST (maintainer ruling: absent is never
    hidden and never defaulted, matching the `xprio` ruling that an absent Priority renders as
    UNPRIORITIZED rather than being defaulted to `medium`). Values are made directly comparable
    (ints/strs, never None), so no branch can raise a TypeError on a mixed comparison.
    """
    if order_by in ("runs", "run"):
        st = _item_run_status(it, run_map)
        if st and st != "-":
            rank = _RUN_SORT_RANK.get(st.lower())
            if rank is not None:
                return (_PRESENT, rank)
            return (_PRESENT, len(_RUN_SORT_RANK))
        return (_ABSENT, len(_RUN_SORT_RANK))
    if order_by == "priority":
        rank = _PRIORITY_SORT_RANK.get((it.priority or "").lower())
        # PRIORITY_ORDER is high-first, so its index is already the descending position.
        return (_PRESENT, rank) if rank is not None else (_ABSENT, 0)
    if order_by == "date":
        # Newest first: ISO dates sort lexicographically, so reverse the string order by negating
        # via a descending comparison on the inverted key. Using the raw string with a reversed
        # comparator would flip the whole tuple, so invert only this component.
        return (
            (_PRESENT, _invert_str(it.last_history_at))
            if it.last_history_at
            else (_ABSENT, "")
        )
    if order_by in ("set", "setid"):
        set_id, _order = _name_grammar_fields(it.path)
        return (_PRESENT, set_id) if set_id else (_ABSENT, "")
    if order_by == "order":
        _set_id, order = _name_grammar_fields(it.path)
        return (_PRESENT, order) if order is not None else (_ABSENT, 0)
    if order_by == "blocking":
        # Release blockers first, then everything else. `blocks_release` is the DECLARED gate field.
        #
        # attcor `83tuz-din21` E-09: `"-"` means ABSENT, not "gated on a release named '-'". A bare
        # truthiness test sorted the literal string as PRESENT, and `-` (0x2D) collates below every
        # alphanumeric, so an item DECLARING ITSELF A NON-BLOCKER sorted ABOVE every real blocker.
        # This aligns the one reader of four that omitted the guard: `matches_blocking`,
        # `release_blockers`, `_resolve_release_version` and the render-time flag all exclude `"-"`.
        #
        # LATENT, recorded so nobody over-claims the impact: the `artifact_meta` writer
        # (`artifact_meta.append`) UNSETS the field for value `-`, and 0 artifacts in this
        # tree carry `Blocks-Release: -`, so only a hand-edit produces the condition. It is a
        # consistency fix, not an observed outage.
        blk = it.blocks_release
        return (_PRESENT, blk) if (blk and blk != "-") else (_ABSENT, "")
    if order_by == "depth":
        if depths is None or not it.id:
            return (_ABSENT, 0)
        qkey = QualifiedId(it.project, it.id)
        if qkey in depths:
            return (_PRESENT, depths[qkey])
        return (_PRESENT, depths.get(it.id, 0))
    if order_by == "id6":
        return (_PRESENT, it.id) if it.id else (_ABSENT, "")
    if order_by == "path":
        return (_PRESENT, it.path) if it.path else (_ABSENT, "")
    if order_by == "file":
        return (_PRESENT, Path(it.path).name) if it.path else (_ABSENT, "")
    if order_by == "status":
        return (_PRESENT, it.native_status) if it.native_status else (_ABSENT, "")
    if order_by in ("tree", "type"):
        return (_PRESENT, it.tree) if it.tree else (_ABSENT, "")
    if order_by == "readiness":
        rank = _READINESS_SORT_RANK.get((it.readiness or "").lower())
        return (
            (_PRESENT, rank)
            if rank is not None
            else (_ABSENT, len(_READINESS_SORT_RANK))
        )
    if order_by == "oqs":
        oqs = getattr(it, "oqs", 0) or 0
        return (_PRESENT, -oqs) if oqs > 0 else (_ABSENT, 0)
    if order_by == "rqs":
        rqs = getattr(it, "rqs", 0) or 0
        return (_PRESENT, -rqs) if rqs > 0 else (_ABSENT, 0)
    if order_by in ("ctime", "mtime"):
        resolved_times = times_map
        if resolved_times is None:
            eff_root = repo_root
            if eff_root is None:
                try:
                    from agent_workflows.project_context import (
                        is_project_dir,
                        resolve_verb_repo_root,
                    )

                    cand = resolve_verb_repo_root(None)
                    if is_project_dir(cand):
                        eff_root = cand
                except Exception:
                    pass
            base_root = eff_root if eff_root is not None else Path.cwd()
            try:
                phys_key = str(resolve_logical_record_path(base_root, it.path))
            except ValueError:
                phys_key = it.path
            raw_times = _sel.batched_artifact_timestamps(base_root, [phys_key])
            resolved_times = (
                {it.path: raw_times[phys_key]} if phys_key in raw_times else {}
            )
        at = resolved_times.get(it.path)
        if at is None:
            return (_ABSENT, 0.0)
        ts_dt = at.created if order_by == "ctime" else at.modified
        return (_PRESENT, -ts_dt.timestamp())
    # `class` (the default) adds no primary component; the default tail alone decides.
    return ()


def _invert_str(value: str) -> Tuple[int, ...]:
    """Map a string to a key that sorts in DESCENDING order under an ascending sort.

    Used by `-o date` so the newest `last_history_at` comes first WITHOUT reversing the whole sort
    tuple (which would also reverse the default `(class, path, id)` tail and so break determinism
    expectations). Negating each code point is exact and locale-free, honoring this module's stated
    determinism contract (no locale, no timestamps).
    """
    return tuple(-ord(ch) for ch in value)


def sort_items(
    items: Sequence[Item],
    order_by: str = A.ORDER_CLASS,
    repo_root: Optional[Path] = None,
    run_map: Optional[Dict[str, str]] = None,
) -> List[Item]:
    """Return ``items`` ordered by ``order_by``. Never filters: the result is a PERMUTATION.

    The DEFAULT (`class`) reproduces the historical `(class order, path, id)` tuple exactly, byte for
    byte, because that order is a pinned contract (`xprio`) and not merely a default. The default
    order uses no timestamps, mtime, or locale; `-o mtime` and `-o ctime` read
    `selectors.batched_artifact_timestamps` once per sort. Every non-default key prepends its own
    component and then FALLS THROUGH to that same tail, so every order is TOTAL and deterministic.

    `-o depth` needs the whole item set to compute a graph, so the depths are computed ONCE here
    rather than per comparison. Cycles are reported through `sort_items_with_notices`; this function
    keeps the plain signature for callers that only want the order.
    """
    ordered, _notices = sort_items_with_notices(
        items, order_by, repo_root=repo_root, run_map=run_map
    )
    return ordered


def sort_items_with_notices(
    items: Sequence[Item],
    order_by: str = A.ORDER_CLASS,
    repo_root: Optional[Path] = None,
    run_map: Optional[Dict[str, str]] = None,
) -> Tuple[List[Item], List[str]]:
    """`sort_items` plus any human-facing notices the ordering produced (E-08).

    A notice is currently emitted only for a dependency CYCLE under `-o depth`. A cycle degrades to
    the default order for the affected nodes and is REPORTED rather than silently absorbed, because a
    view that quietly reorders around a cycle hides a defect `aw check` has a rule for. Notices are
    advisory and never change the exit code, which stays owned by the drift set.
    """
    keys = [k.strip() for k in order_by.split(",") if k.strip()]
    if not keys:
        keys = [A.ORDER_CLASS]

    for k in keys:
        if k not in A.ORDER_KEYS:
            # An out-of-vocabulary key cannot reach here through the CLI (argparse `choices` refuses it),
            # so this is a programming error rather than user input; fail loudly instead of silently
            # falling back to an order the caller did not ask for.
            raise ValueError(
                "unknown order key {0!r}; valid keys: {1}".format(
                    k, ", ".join(A.ORDER_KEYS)
                )
            )

    if any(k in ("runs", "run") for k in keys) and run_map is None:
        if repo_root is None:
            try:
                from agent_workflows.project_context import (
                    is_project_dir,
                    resolve_verb_repo_root,
                )

                cand = resolve_verb_repo_root(None)
                if is_project_dir(cand):
                    repo_root = cand
            except Exception:
                pass
        run_map = get_active_runs_map(repo_root) if repo_root else {}

    notices: List[str] = []
    depths: Optional[Dict[Any, int]] = None
    if "depth" in keys:
        depths, cycles = dependency_depths(items)
        for cyc in cycles:
            notices.append(
                "dependency cycle: "
                + " -> ".join(_format_cycle_node(n) for n in cyc)
                + " (those items keep the default order; run `aw check plans` for the fail-closed finding)"
            )

    times_map: Optional[Dict[str, _sel.ArtifactTimes]] = None
    if any(k in ("mtime", "ctime") for k in keys):
        eff_root = repo_root
        if eff_root is None:
            try:
                from agent_workflows.project_context import (
                    is_project_dir,
                    resolve_verb_repo_root,
                )

                cand = resolve_verb_repo_root(None)
                if is_project_dir(cand):
                    eff_root = cand
            except Exception:
                pass
        if eff_root is None:
            eff_root = Path.cwd()
        try:
            from agent_workflows.project_context import project_records_dir

            _order_rec_root: Optional[Path] = project_records_dir(eff_root)
        except Exception:
            _order_rec_root = None
        phys_by_item: Dict[str, str] = {}
        for it in items:
            try:
                phys_by_item[it.path] = str(
                    resolve_logical_record_path(
                        eff_root, it.path, records_root=_order_rec_root
                    )
                )
            except ValueError:
                phys_by_item[it.path] = it.path
        raw_times = _sel.batched_artifact_timestamps(
            eff_root, list(phys_by_item.values())
        )
        times_map = {
            orig: raw_times[phys]
            for orig, phys in phys_by_item.items()
            if phys in raw_times
        }

    def key(it: Item) -> Tuple:
        return (
            tuple(
                _order_key(it, k, depths, repo_root, run_map, times_map) for k in keys
            ),
            A.ATTENTION_CLASS_ORDER.index(it.attention_class),
            it.project or "",
            it.path,
            it.id,
        )

    return sorted(items, key=key), notices


def _reclassify_stale_research(repo_root: Path, items: List[Item]) -> List[Item]:
    """Return ``items`` with STALE research ``todo`` rows moved from READY to PARKED,
    and statusless prompts classified by derived pipeline position (or DONE if absent).

    Delegates to :func:`research_index.scoped_pipeline_state` (scoped strictly to the candidate
    research ``set_id`` values when all candidate filenames resolve a set, else ``set_ids=None``)
    and indexed :func:`research_index.cited_by_executed_ids` so interactive attention queries avoid
    full-corpus research and executed-artifact disk walks. Shelf status outranks position: prompts
    with reference/archive keep their class.
    """

    research_items = [it for it in items if it.tree == "research"]
    if not research_items:
        return items
    candidate_items = [
        it
        for it in research_items
        if (it.native_status == "todo" and it.attention_class == A.READY)
        or (not it.native_status)
    ]
    if not candidate_items:
        return items

    try:
        from agent_workflows import research_index as _ridx

        candidate_sets: List[str] = []
        all_have_set = True
        for it in candidate_items:
            base = posixpath.basename(it.path.replace("\\", "/"))
            parsed, _err = research_contract.parse_name(base, repo_root=repo_root)
            sid = (
                parsed.set_id
                if parsed is not None
                else _name_grammar_fields(it.path)[0]
            )
            if sid:
                candidate_sets.append(sid)
            else:
                all_have_set = False
        set_ids_arg: Optional[Tuple[str, ...]] = (
            tuple(dict.fromkeys(candidate_sets))
            if (all_have_set and candidate_sets)
            else None
        )

        research_root = research_contract.resolve_research_root(repo_root)
        by_id, positions, run_sets = _ridx.scoped_pipeline_state(
            repo_root, research_root, set_ids=set_ids_arg
        )
        # Only query executed plans/specs/backlog for research citations when at least one
        # ready `todo` research doc is not already covered by `run_sets`.
        candidate_todo_ids = {
            it.id
            for it in candidate_items
            if it.native_status == "todo"
            and it.attention_class == A.READY
            and it.id in by_id
            and by_id[it.id].set_id not in run_sets
        }
        cited_exec = (
            _ridx.cited_by_executed_ids(
                repo_root, research_root, candidate_ids=candidate_todo_ids
            )
            if candidate_todo_ids
            else set()
        )
    except Exception:
        return items

    out: List[Item] = []
    for it in items:
        if it.tree != "research":
            out.append(it)
            continue

        # 1. Statusless prompts: classified by pipeline position (shelf outranks position)
        if not it.native_status:
            entry = by_id.get(it.id)
            if (
                entry is not None
                and entry.kind == "research-prompt"
                and not entry.status
            ):
                pos = positions.get(entry.set_id)
                if pos in A._PROMPT_PIPELINE_MAP:
                    cls = A._PROMPT_PIPELINE_MAP[pos]
                else:
                    # Statusless prompt whose set has NO position (provenance/absent) -> DONE
                    cls = A.DONE
                out.append(it._replace(attention_class=cls))
                continue

        # 2. Todo answer docs: stale if set is RUN or cited by executed artifact -> PARKED
        if it.native_status == "todo" and it.attention_class == A.READY:
            entry = by_id.get(it.id)
            stale = entry is not None and (
                entry.set_id in run_sets or it.id in cited_exec
            )
            if stale:
                out.append(it._replace(attention_class=A.PARKED))
                continue

        out.append(it)
    return out


def _record_for(
    tree: str,
    rel: str,
    path: Path,
    text: str,
) -> Tuple[Optional[Item], List[core.Drift]]:
    meta_pair = _ACTIVE_META_CTX.get()
    state, project_context = meta_pair if meta_pair is not None else (None, None)
    if tree == "specs":
        return _spec_record(
            rel, path, text, state=state, project_context=project_context
        )
    if tree == "plans":
        return _plans_record(
            rel, path, text, state=state, project_context=project_context
        )
    if tree == "research":
        return _research_record(
            rel, path, text, state=state, project_context=project_context
        )
    if tree == "backlog":
        return _backlog_record(
            rel, path, text, state=state, project_context=project_context
        )
    if tree == "releases":
        return _release_record(
            rel, path, text, state=state, project_context=project_context
        )
    if tree == "prompts":
        return _prompts_record(
            rel, path, text, state=state, project_context=project_context
        )
    return None, []


_ORIGINAL_RECORD_FOR = _record_for


def item_for_path(path: Path, repo_root: Optional[Path] = None) -> Optional[Item]:
    """Build an Item for a single artifact file path via `artifact_meta`."""
    if repo_root is None:
        try:
            from agent_workflows.project_context import resolve_verb_repo_root

            repo_root = resolve_verb_repo_root(None)
        except Exception:
            repo_root = Path(".")
    rel = _rel_posix(repo_root, path)
    pol = _classify_tree(rel)
    if pol is None or not pol.tracked:
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None

    from agent_workflows import artifact_meta as _meta

    meta_type = _TREE_TO_META_TYPE.get(pol.name, "ipd")
    ctx = _meta.legacy_context(repo_root)
    records_root = Path(ctx.logical_roots["records"])
    scan_repo = _meta._scan_repo_root(ctx, records_root)

    state = None
    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        try:
            qres = _meta.query(type=meta_type, project_context=ctx, include_fields=True)
            for st in qres:
                if not st.path:
                    continue
                if (
                    _rel_posix(
                        repo_root, _meta.source_path(st.path, records_root, scan_repo)
                    )
                    == rel
                ):
                    state = st
                    break
        except Exception:
            state = None
        if state is None:
            state = _meta.read_text(text, record_type=meta_type)
        tok = _ACTIVE_META_CTX.set((state, ctx))
        try:
            rec, _ = _record_for(pol.name, rel, path, text)
        finally:
            _ACTIVE_META_CTX.reset(tok)
    if rec is not None:
        if rec.tree == "research":
            reclassed = _reclassify_stale_research(repo_root, [rec])
            if reclassed:
                rec = reclassed[0]
        deps = _extract_item_dependencies(text, state=state)
        if deps is not None:
            rec = rec._replace(item_dependencies=deps)
        if _post_cutover_history_applies(repo_root):
            with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
                rec = _with_post_cutover_history(rec, state, ctx)
    return rec


def format_plan_detail_line(
    plan_path: Path, term: Optional[T.Term] = None
) -> Optional[str]:
    """Format the detail line for a plan identically to `aw att --details`."""
    try:
        text = plan_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    from agent_workflows import artifact_meta as _meta

    st = _meta.read_text(text, record_type="ipd")
    d_kind, d_text = _detail_from_state(st, text)
    if not d_text:
        return None
    safe_text = _safe_detail(d_text)
    tag = d_kind or "summary"
    if term is not None and getattr(term, "color", False):
        tag_txt = term.color256(f"{tag}:", 244)
        detail_txt = term.color256(safe_text, 250)
        return f"      {tag_txt} {detail_txt}"
    return f"      {tag}: {safe_text}"


_PROMPTS_DIR_PREFIXES = (".aw/records/prompts/", ".agents/prompts/")


def _prompt_disposition_from_rel(rel: str) -> str:
    """The prompt's lifecycle DISPOSITION (``pending``/``executed``/...) from its repo-relative path.

    Recognizes both modern `.aw/records/prompts/<disp>/...` and legacy `.agents/prompts/<disp>/...`.
    Returns `""` when the path names no disposition directory.
    Takes the first component under the prompts dir (sharding-safe).
    """
    norm = rel.replace("\\", "/")
    for prefix in _PROMPTS_DIR_PREFIXES:
        if norm.startswith(prefix):
            tail = norm[len(prefix) :]
            return tail.split("/", 1)[0] if "/" in tail else ""
    return ""


def _prompts_record(
    rel: str,
    path: Path,
    text: str,
    *,
    state: Any = None,
    project_context: Any = None,
) -> Tuple[Optional[Item], List[core.Drift]]:
    """Attention record for a staged prompt (plan 68cub-siw37). Reads id and history from `artifact_meta`."""
    drift: List[core.Drift] = []
    disp = _prompt_disposition_from_rel(rel)
    if not disp:
        drift.append(
            core.Drift(
                rel, "attention.missing-status", "prompt has no bucket directory"
            )
        )
        return None, drift
    status = "executed" if disp == "done" else disp
    try:
        cls = A.class_of("prompts", status)
    except A.UnknownNativeStatus:
        drift.append(
            core.Drift(
                rel,
                "attention.unknown-status",
                f"prompt disposition {disp!r}",
            )
        )
        return None, drift
    if state is None:
        from agent_workflows import artifact_meta as _meta

        state = _meta.read_text(text, record_type="prompt")
    id6 = "" if getattr(state, "id_derived", False) else (state.id6 or "")
    lha = _last_history_at_for_state(state, project_context=project_context)
    d_kind, d_text = _detail_from_state(state, text)
    oqs, rqs = count_question_stats(text)
    return Item(
        id6,
        rel,
        "prompts",
        status,
        cls,
        None,
        lha,
        detail_kind=d_kind,
        detail_text=d_text,
        oqs=oqs,
        rqs=rqs,
    ), drift


def _release_record(
    rel: str,
    path: Path,
    text: str,
    *,
    state: Any = None,
    project_context: Any = None,
) -> Tuple[Optional[Item], List[core.Drift]]:
    """Attention record for a release record (ship-gate anchor, awrelease). Reads cached fields via `artifact_meta`."""
    if state is None:
        from agent_workflows import artifact_meta as _meta

        state = _meta.read_text(text, record_type="release")
    drift: List[core.Drift] = []
    raw_status = (
        state.legacy_raw_status if state.legacy_raw_status is not None else state.status
    )
    status = (
        raw_status.strip()
        if (raw_status is not None and len(str(raw_status).split()) == 1)
        else None
    )
    if status is None:
        drift.append(core.Drift(rel, "attention.missing-status", "no release Status"))
        return None, drift
    try:
        cls = A.class_of("releases", status)
    except A.UnknownNativeStatus:
        drift.append(
            core.Drift(
                rel,
                "attention.unknown-status",
                f"release status {status!r}",
            )
        )
        return None, drift
    rid = "" if getattr(state, "id_derived", False) else (state.id6 or "")
    lha = _last_history_at_for_state(state, project_context=project_context)
    d_kind, d_text = _detail_from_state(state, text)
    oqs, rqs = count_question_stats(text)
    return Item(
        rid,
        rel,
        "releases",
        status,
        cls,
        None,
        lha,
        detail_kind=d_kind,
        detail_text=d_text,
        oqs=oqs,
        rqs=rqs,
    ), drift


def _spec_record(
    rel: str,
    path: Path,
    text: str,
    *,
    state: Any = None,
    project_context: Any = None,
) -> Tuple[Optional[Item], List[core.Drift]]:
    if state is None:
        from agent_workflows import artifact_meta as _meta

        state = _meta.read_text(text, record_type="spec")
    is_log_backed = False
    if project_context is not None:
        if getattr(state, "id6", None) and not getattr(state, "id_derived", False):
            from agent_workflows import artifact_meta as _meta

            records_root = Path(project_context.logical_roots["records"])
            is_log_backed = _meta._storage_format(records_root, state) == "log"
    else:
        is_log_backed = bool(
            getattr(state, "created_at", None) or getattr(state, "updated_at", None)
        )
    lha = _last_history_at_for_state(state, project_context=project_context)
    if is_log_backed:
        drift = specs_mod.validate_spec_state(path, state, has_history=bool(lha))
    else:
        drift = specs_mod.validate_spec(path, text)
    raw_status = (
        state.status
        if is_log_backed
        else (
            state.legacy_raw_status
            if state.legacy_raw_status is not None
            else state.status
        )
    )
    status = (
        str(raw_status).strip()
        if (raw_status is not None and len(str(raw_status).split()) == 1)
        else None
    )
    if status is None or status not in A.SPEC_STATUSES:
        return (
            None,
            drift,
        )  # violations already recorded by validate_spec / validate_spec_state
    kind = state.fields.get("gate_kind") or None
    ref = state.fields.get("gate_ref") or None
    summary = state.fields.get("gate_summary") or None
    gate = None
    if status == "deferred" and kind and ref:
        gate = {"kind": kind, "ref": ref}
        if summary:
            gate["summary"] = summary
    br_val = state.fields.get("blocks_release")
    br = str(br_val).strip() if br_val not in (None, "") else None
    pr_val = state.fields.get("priority")
    pr = str(pr_val).strip().split()[0] if pr_val and str(pr_val).strip() else None
    d_kind, d_text = _detail_from_state(state, text)
    rd = _readiness_from_state(state, text)
    oqs, rqs = count_question_stats(text)
    sid = "" if getattr(state, "id_derived", False) else (state.id6 or "")
    return Item(
        sid,
        rel,
        "specs",
        status,
        A.class_of("specs", status),
        gate,
        lha,
        blocks_release=br,
        priority=pr,
        detail_kind=d_kind,
        detail_text=d_text,
        readiness=rd,
        oqs=oqs,
        rqs=rqs,
    ), drift


_PLANS_DIR_PREFIXES = (".aw/records/plans/", ".agents/plans/")


def _plan_disposition_from_rel(rel: str) -> str:
    """The plan's lifecycle DISPOSITION (``executed``/``superseded``/...) from its repo-relative path.

    attcor `83tuz-din21` E-05. Recognizes BOTH layouts: the modern `.aw/records/plans/<disp>/...` and the
    legacy `.agents/plans/<disp>/...`. Returns ``""`` when the path names no disposition directory
    (a plan sitting directly in the plans dir, or a path under neither prefix).

    THE FIRST COMPONENT UNDER THE PLANS DIR, deliberately, NOT the parent directory name: `aw archive
    plans` shards a terminal plan into ``<disposition>/YYYYMM/``, so a `parent.name` test would read
    ``202609`` and silently stop recognizing every sharded plan. This is the derivation
    `check_engine._plan_disposition` and `plans_index.scan_plans` already use, reused rather than
    invented a third time.
    """

    norm = rel.replace("\\", "/")
    for prefix in _PLANS_DIR_PREFIXES:
        if norm.startswith(prefix):
            tail = norm[len(prefix) :]
            return tail.split("/", 1)[0] if "/" in tail else ""
    return ""


_PLAN_DATE_PREFIX_RE = re.compile(r"^(\d{4}-?\d{2}-?\d{2})(?!\d)")


def _resolve_plan_status(
    rel: str,
    state: Any,
    repo_root: Optional[Path],
) -> Tuple[Optional[str], List[core.Drift]]:
    """Resolve a plan's canonical status and status-related drift.

    Shared by both the metadata-v2 path (``_item_from_state``) and the legacy Markdown path
    (``_plans_record``). Applies the documented pre-cutover terminal-disposition rule:
    when a plan resides in a terminal disposition directory (``executed/``, ``done/``,
    ``superseded/``, or ``not-executed/``) and its date strictly predates the repository's
    stamped ``cutovers.ipd_plan_format`` boundary (evaluated via
    ``agent_workflows.config.plan_predates_cutover``), a missing status, legacy/unknown
    status wording (such as ``implemented``), or stale non-terminal status (such as
    ``draft`` inside ``superseded/``) resolves to the directory's canonical terminal status
    so the item classifies as terminal (``done`` for ``executed``/``done``, ``parked`` for
    ``superseded``/``not-executed``; never ``ready``) without mutating historical plan files. Explicit
    conflicting terminal statuses (such as ``superseded`` inside ``executed/`` or ``done/``)
    still emit ``attention.disposition-mismatch``. Post-cutover plans, unstamped cutovers,
    non-terminal directories, and calls with ``repo_root is None`` fail closed to the
    strict validation rules.
    """
    drift: List[core.Drift] = []
    fields = getattr(state, "fields", None) or {}
    raw_status = (
        state.legacy_raw_status
        if getattr(state, "legacy_raw_status", None) is not None
        else getattr(state, "status", None)
    )
    if raw_status is None:
        raw_status = getattr(state, "loose_status", None)
    if raw_status is None:
        raw_status = fields.get("status")
    if raw_status and str(raw_status).strip():
        status: Optional[str] = plans_mod.normalize_status(
            str(raw_status).strip().split()[0]
        )
    else:
        status = None

    disp = _plan_disposition_from_rel(rel)
    norm_disp = "executed" if disp == "done" else disp
    canonical_terminal_dir = plans_mod.DIR_TERMINAL.get(norm_disp)

    is_pre_cutover_terminal = False
    if (
        canonical_terminal_dir is not None
        and repo_root is not None
        and (status is None or status not in plans_mod.TERMINAL)
    ):
        plan_date = getattr(state, "filename_date", None)
        if not plan_date:
            m_date = _PLAN_DATE_PREFIX_RE.match(Path(rel).name)
            if m_date:
                plan_date = m_date.group(1)
        if plan_date:
            from agent_workflows import config as _config

            is_pre_cutover_terminal = _config.plan_predates_cutover(
                repo_root, "ipd_plan_format", plan_date
            )

    if is_pre_cutover_terminal and canonical_terminal_dir is not None:
        if (
            status is None
            or status not in plans_mod.RECOGNIZED
            or status not in plans_mod.TERMINAL
        ):
            return canonical_terminal_dir, drift

    if status is None:
        drift.append(core.Drift(rel, "attention.missing-status", "no plan Status"))
        return None, drift
    if status not in plans_mod.RECOGNIZED:
        drift.append(
            core.Drift(
                rel,
                "attention.unknown-status",
                f"plan status {status!r}",
            )
        )
        return None, drift
    if (
        canonical_terminal_dir is not None
        and canonical_terminal_dir != status
        and status in plans_mod.TERMINAL
    ):
        drift.append(
            core.Drift(
                rel,
                "attention.disposition-mismatch",
                f"dir {disp} vs status {status}",
            )
        )
    return status, drift


def _plans_record(
    rel: str,
    path: Path,
    text: str,
    *,
    state: Any = None,
    project_context: Any = None,
    repo_root: Optional[Path] = None,
) -> Tuple[Optional[Item], List[core.Drift]]:
    if state is None:
        from agent_workflows import artifact_meta as _meta

        state = _meta.read_text(text, record_type="ipd")
    if repo_root is None and project_context is not None:
        ctx_root = getattr(project_context, "repo_root", None)
        if ctx_root is not None:
            repo_root = Path(ctx_root)
        else:
            target_repo = getattr(project_context, "target_repo", None)
            if target_repo is not None:
                repo_root = Path(target_repo)
    status, drift = _resolve_plan_status(rel, state, repo_root)
    if status is None:
        return None, drift
    pid = (
        ""
        if getattr(state, "id_derived", False)
        else (state.id6 or getattr(state, "loose_id", None) or "")
    )
    lha = _last_history_at_for_state(state, project_context=project_context)
    br_raw = state.fields.get("blocks_release") or getattr(
        state, "loose_blocks_release", None
    )
    br = str(br_raw).strip() if br_raw not in (None, "") else None
    pr_val = state.fields.get("priority")
    pr = str(pr_val).strip().split()[0] if pr_val and str(pr_val).strip() else None
    d_kind, d_text = _detail_from_state(state, text)
    rd = _readiness_from_state(state, text)
    oqs, rqs = count_question_stats(text)
    exec_prog, valid_prog = _extract_checklist_progress(text)
    att = _attended_from_fields(state.fields)
    prole = _plan_role_from_fields(state.fields, rel)
    return Item(
        pid,
        rel,
        "plans",
        status,
        A.class_of("plans", status),
        None,
        lha,
        blocks_release=br,
        priority=pr,
        detail_kind=d_kind,
        detail_text=d_text,
        readiness=rd,
        oqs=oqs,
        rqs=rqs,
        exec_progress=exec_prog,
        valid_progress=valid_prog,
        attended=att,
        plan_role=prole,
    ), drift


def _research_record(
    rel: str,
    path: Path,
    text: str,
    *,
    state: Any = None,
    project_context: Any = None,
) -> Tuple[Optional[Item], List[core.Drift]]:
    from agent_workflows import artifact_meta as _meta

    if state is None:
        state = _meta.read_text(text, record_type="research")
    drift: List[core.Drift] = []
    is_log = bool(
        getattr(state, "created_at", None) or getattr(state, "updated_at", None)
    )
    has_yaml = is_log or (
        text.startswith("---") and bool(_meta.front_matter_mapping(text))
    )
    if not has_yaml:
        drift.append(
            core.Drift(
                rel, "attention.missing-status", "no research frontmatter status"
            )
        )
        return None, drift

    is_prompt = state.fields.get("research_kind") == "research-prompt"
    raw_status = (
        state.legacy_raw_status if state.legacy_raw_status is not None else state.status
    )

    if raw_status in (None, ""):
        if is_prompt:
            # Two-axis research: prompts carry no hot status. Native status is empty,
            # and initial class is READY (reclassified by pipeline position in post-scan).
            status = ""
            cls = A.READY
        else:
            drift.append(
                core.Drift(
                    rel, "attention.missing-status", "no research frontmatter status"
                )
            )
            return None, drift
    else:
        raw_status_str = str(raw_status)
        norm = research_contract.normalize_status(raw_status_str)
        if not norm.ok:
            drift.append(
                core.Drift(
                    rel,
                    "attention.unknown-status",
                    f"research status {raw_status_str!r}",
                )
            )
            return None, drift
        status = norm.value or raw_status_str
        cls = A.class_of("research", status)

    rid = "" if getattr(state, "id_derived", False) else (state.id6 or "")
    lha = _last_history_at_for_state(state, project_context=project_context)
    pr_val = state.fields.get("priority")
    pr = str(pr_val).strip() if pr_val not in (None, "") else None
    br_val = state.fields.get("blocks_release")
    br = str(br_val).strip() if br_val not in (None, "") else None
    d_kind, d_text = _detail_from_state(state, text)
    rd = _readiness_from_state(state, text)
    oqs, rqs = count_question_stats(text)
    return Item(
        rid,
        rel,
        "research",
        status,
        cls,
        None,
        lha,
        priority=pr,
        blocks_release=br,
        detail_kind=d_kind,
        detail_text=d_text,
        readiness=rd,
        oqs=oqs,
        rqs=rqs,
    ), drift


def _backlog_record(
    rel: str,
    path: Path,
    text: str,
    *,
    state: Any = None,
    project_context: Any = None,
) -> Tuple[Optional[Item], List[core.Drift]]:
    """Attention record for a backlog item. Reads cached fields via `artifact_meta`."""

    from agent_workflows import backlog as backlog_mod

    if state is None:
        from agent_workflows import artifact_meta as _meta

        state = _meta.read_text(text, record_type="backlog")
    drift: List[core.Drift] = []
    raw_status = (
        state.legacy_raw_status if state.legacy_raw_status is not None else state.status
    )
    status = (
        str(raw_status).strip()
        if (raw_status is not None and len(str(raw_status).split()) == 1)
        else None
    )
    if status is None:
        drift.append(core.Drift(rel, "attention.missing-status", "no backlog Status"))
        return None, drift
    if status not in backlog_mod.STATUSES:
        drift.append(
            core.Drift(
                rel,
                "attention.unknown-status",
                f"backlog status {status!r}",
            )
        )
        return None, drift
    gate = None
    g_kind = state.fields.get("gate_kind") or None
    g_ref = state.fields.get("gate_ref") or None
    if status == "blocked" and g_kind and g_ref:
        gate = {"kind": g_kind, "ref": g_ref}
    lha = _last_history_at_for_state(state, project_context=project_context)
    d_kind, d_text = _detail_from_state(state, text)
    rd = _readiness_from_state(state, text)
    oqs, rqs = count_question_stats(text)
    bid = "" if getattr(state, "id_derived", False) else (state.id6 or "")
    pr_val = state.fields.get("priority")
    pr = str(pr_val).strip() if pr_val not in (None, "") else None
    br_val = state.fields.get("blocks_release")
    br = str(br_val).strip() if br_val not in (None, "") else None
    return Item(
        bid,
        rel,
        "backlog",
        status,
        A.class_of("backlog", status),
        gate,
        lha,
        priority=pr,
        blocks_release=br,
        detail_kind=d_kind,
        detail_text=d_text,
        readiness=rd,
        oqs=oqs,
        rqs=rqs,
    ), drift


# --------------------------------------------------------------------------------------
# Stranded lanes (lanestrand-01 `28har-haj56` E-04/E-05/E-06)
# --------------------------------------------------------------------------------------
#
# THE ONE CROSS-TREE VIEW COULD NOT SEE UNINTEGRATED WORK. Measured before this landed: `aw attention
# --check` exited 0 while dozens of `aw/lane/*` branches held commits that had never reached main, and
# plan `79boq-raf31` was paid for TWICE ($16.59 then $32.83) because the first lane stranded silently.
#
# THE VERDICT COMES FROM THE RUN RECORD, NEVER FROM A FILESYSTEM WALK, and `SCAN_ROOTS` is deliberately
# UNCHANGED. `.aw/worktrees` and `.aw/records/runs` stay outside the scan set: a verdict derived from
# today's filesystem reports a RECOVERED run clean and rewrites history, which is what `21xig-cog77`'s
# review measured. So lanes join at RENDER time from the run records, not as scanned files.
#
# THE PREDICATE IS NOT DEFINED HERE. `runner_shared.classify_lane_integration` owns it (one reader; see
# its docstring for why `holds_work` alone cannot answer "did it land"), and this module only renders
# and gates on the result.

#: The stable rule id for a stranded lane, in the house `location<TAB>rule<TAB>detail` form (spec F4).
#: STABLE because tests and agent remediation key on it.
LANE_STRANDED_RULE = "attention.lane-stranded"

#: The stable rule id for a lane whose landing question could not be answered. Separate from the
#: stranded rule so a consumer can tell "provably unintegrated" from "unprovable", which are different
#: human actions even though both fail the gate.
LANE_UNKNOWN_RULE = "attention.lane-unknown"

#: The stable rule id for a SUPERSEDED lane: its own commits never landed, but its plan reached a
#: terminal directory, so a later attempt redid the work. SEPARATE from the stranded rule because the
#: operator action differs ("prune this husk" vs "recover this work"), and because a consumer keying on
#: `attention.lane-stranded` must not start matching lanes that hold nothing at risk. Graded `info` by
#: `lane_drift_severity`, so it reports without failing `--check`.
LANE_SUPERSEDED_RULE = "attention.lane-superseded"

#: The stable rule id for a lane legitimately parked `awaiting-human` (an unanswered gating
#: question in `.aw/records/runs/<run-id>/answers.md`). Graded `info` by `lane_drift_severity`,
#: so it reports with an answer/resume hint without failing `--check` as a crashed stranded lane.
LANE_AWAITING_HUMAN_RULE = "attention.lane-awaiting-human"


def lane_drift_severity(lane_state: str) -> str:
    """The `Drift` severity for a lane state. STRANDED and UNKNOWN FAIL the gate; SUPERSEDED and
    AWAITING_HUMAN do not.

    FAIL CLOSED, on `13woc-sub95` ask 3 and on the spec's G3. `artifact_core.drift_exit_code` exempts
    exactly `info`, so an `info` severity would report the lane and still exit 0, which is the
    self-contradiction (`valid: true` beside lost work) this whole surface exists to remove. UNKNOWN
    fails too rather than warning: a landing question we cannot answer is not evidence the work landed.

    SUPERSEDED IS THE ONE EXEMPTION, AND IT IS NOT A WEAKENING. It means the lane's own commits did not
    reach the target AND its plan has since reached a terminal lifecycle directory, so the work was
    redone by a later attempt and landed another way (see `runner_shared.LANE_SUPERSEDED` for the
    measurement: ten such lanes on 2026-09-22, all with live, tested deliverables on `main`). Nothing
    is at risk, so failing the gate on it would assert a loss that did not happen.
    THE REASON THIS MATTERS RATHER THAN BEING COSMETIC: those ten held the board at `VIEW INVALID`
    indefinitely, and a gate that reds forever on landed work is precisely what teaches an operator to
    stop reading it - the failure mode that lets the NEXT real stranding through. It stays REPORTED at
    `info` (the lane still exists and should still be pruned), so this trades a false failure for a true
    notice and never hides a lane.
    ONLY AN EXPLICIT SUPERSEDED VERDICT QUALIFIES. `classify_lane_integration` sets it only when the
    plan is PROVABLY in a terminal directory; an unresolvable plan leaves the state STRANDED, so an
    unreadable record can never buy a lane an exemption.
    """
    if lane_state in (rs_lane_superseded(), rs_lane_awaiting_human()):
        return "info"
    return "error"


def rs_lane_awaiting_human() -> str:
    """The `AWAITING_HUMAN` lane-state token, read from its owner rather than re-spelled here."""
    try:
        from agent_workflows import runner_shared as rs

        return str(rs.LANE_AWAITING_HUMAN)
    except Exception:  # pragma: no cover - fail closed
        return "\x00-unavailable"


def rs_lane_superseded() -> str:
    """The `SUPERSEDED` lane-state token, read from its owner rather than re-spelled here.

    ONE DEFINITION. `runner_shared` owns the lane-state vocabulary and this module only renders and
    gates on it, so the literal lives there; a copy here is the F-4 drift class this repository has
    already paid for (a renderer reading one spelling while the producer writes another). Imported
    lazily for the reason every `runner_shared` reference in this module is lazy: `attention` must stay
    importable without pulling the runner in.
    """

    try:
        from agent_workflows import runner_shared as rs

        return str(rs.LANE_SUPERSEDED)
    except (
        Exception
    ):  # pragma: no cover - defensive; an unimportable runner cannot grant an exemption
        # FAIL CLOSED: returning a token nothing matches means every lane keeps `error`, which is the
        # pre-existing behavior rather than a silent exemption.
        return "\x00-unavailable"


def stranded_lane_drift(repo_root: Path) -> List[core.Drift]:
    """Every stranded (or unprovable) lane, as `Drift` records. Read-only; never touches git state.

    WHY A `Drift` AND NOT AN `Item`, which is the whole implementation question for E-05/E-06 and is
    settled by MEASUREMENT rather than taste. `render_json` computes `valid` as `len(drift) == 0`, and
    every `--check` exit path returns `core.drift_exit_code(drift)`. So emitting a stranded lane as a
    non-`info` `Drift` makes the payload's honesty and the gate's exit code follow AUTOMATICALLY and by
    the SAME mechanism, with no second definition of validity; an `Item`-only design would leave
    `valid: true` and `--check` at 0 beside a stranded lane.

    NO ABSOLUTE PATH REACHES EITHER SURFACE. `location` is the lane BRANCH (a git ref such as
    `aw/lane/79boq-raf31`, safe by construction) and the worktree is rendered repository-relative through
    `runner_shared.lane_worktree_display`, which returns None rather than an absolute path. The
    recorded `preserved_worktree` is an absolute home path in most run items, and `integration_detail`
    embeds an absolute repository path, so NEITHER is printed. A worktree omitted from display has
    three distinct causes (never recorded, absent from disk, or existing outside the repository); only
    the provably absent case reports an explicit 'no worktree remains' marker, while the other two
    remain omitted.

    Returns `[]` on any failure to read the run records, which is the honest answer for a repository
    that has never run a driver: absence of run records is not evidence of a stranded lane.
    """
    try:
        from agent_workflows import run_viewer
        from agent_workflows import runner_shared as rs
    except Exception:
        return []

    target_root = _resolve_runs_repo_root(repo_root)
    try:
        run_dirs = run_viewer.discover_run_dirs(target_root)
    except Exception:
        return []
    if not run_dirs:
        return []

    states: List[Dict] = []
    for run_dir in run_dirs:
        state_file = run_dir / "state.json"
        if not state_file.is_file():
            continue
        # A LIVE run's lanes must not fail the gate: a driver in progress legitimately owns them, and a
        # check that reds during every normal run is a check that gets bypassed. The lane classifier
        # ALSO excludes a live-owned lane on `owner_live`, so this is belt and braces on the cheaper
        # signal (`driver.lock` holder liveness, the same one `get_active_runs_map` consumes).
        try:
            if run_viewer.driver_holder_state(run_dir) == run_viewer.HOLDER_LIVE:
                continue
        except Exception:
            continue
        try:
            states.append(json.loads(state_file.read_text(encoding="utf-8")))
        except Exception:
            continue
    if not states:
        return []

    try:
        from agent_workflows import worktree_lease

        with worktree_lease.memoize_worktrees(target_root):
            records = rs.stranded_lane_records(target_root, states)
    except Exception:
        return []

    out: List[core.Drift] = []
    for rec in records:
        branch = str(rec.get("branch") or rec.get("lane_id") or "(unnamed lane)")
        state = str(rec.get("lane_state") or rs.LANE_UNKNOWN)
        if state == rs.LANE_STRANDED:
            rule = LANE_STRANDED_RULE
        elif state == rs.LANE_SUPERSEDED:
            rule = LANE_SUPERSEDED_RULE
        elif state == rs.LANE_AWAITING_HUMAN:
            rule = LANE_AWAITING_HUMAN_RULE
        else:
            rule = LANE_UNKNOWN_RULE
        bits = ["{0} lane".format(state)]
        if rec.get("id6"):
            bits.append("plan {0}".format(rec["id6"]))
        if rec.get("commits_ahead"):
            bits.append("{0} commit(s) beyond base".format(rec["commits_ahead"]))
        if rec.get("dirty"):
            bits.append("uncommitted changes")
        if rec.get("integration_signal"):
            bits.append("integration_signal={0}".format(rec["integration_signal"]))
        display = rs.lane_worktree_display(target_root, rec.get("worktree"))
        if display:
            bits.append("worktree {0}".format(display))
        elif rs.lane_worktree_is_absent(target_root, rec.get("worktree")):
            bits.append("no worktree remains")
        if rec.get("run_id"):
            # ONE ROW PER LANE, so the row must say how many runs touched it: the per-branch collapse in
            # `stranded_lane_records` replaced N identical-in-substance rows with one, and dropping the
            # count would lose the fact that the lane recurred rather than merely reformat it.
            try:
                run_count = int(rec.get("run_count") or 1)
            except (TypeError, ValueError):
                run_count = 1
            if run_count > 1:
                bits.append(
                    "newest run {0} of {1} runs".format(rec["run_id"], run_count)
                )
            else:
                bits.append("run {0}".format(rec["run_id"]))
        if state == rs.LANE_SUPERSEDED:
            remedy = "Prune worktree + branch." if display else "Prune branch."
        elif state == rs.LANE_AWAITING_HUMAN:
            rid_hint = str(rec.get("run_id") or "<run-id>")
            remedy = (
                f"Answer with `aw runs answer {rid_hint}` and resume the run "
                f"(do not integrate directly)."
            )
        else:
            remedy = lane_remedy_hint(str(rec["id6"]) if rec.get("id6") else None)
        detail = "{0}: {1}. {2}".format(
            "; ".join(bits),
            rec.get("why") or "",
            remedy,
        )
        out.append(
            core.Drift(
                branch,
                rule,
                A.escape_detail(detail),
                severity=lane_drift_severity(state),
            )
        )
    out.sort(key=lambda d: (d.location, d.rule))
    return out


#: The symbol whose presence PROVES `aw <host> integrate` is really wired, probed by
#: :func:`lane_remedy_hint`. NAMED AS A CONSTANT so the probe is observable: the previous probe was a
#: bare `hasattr` against `cmd_integrate`, a name NOTHING ELSE IN THE REPOSITORY REFERENCES, so when the
#: verb shipped under a different name the conditional froze in its pre-`44wux-qiz50` state and kept printing
#: "no `aw integrate` verb exists yet" for a verb that existed. That UNOBSERVABILITY was the defect, not
#: the wrong string, which is why a test pins this name (plan `27riw-gat65` E-06).
LANE_INTEGRATE_PROBE_SYMBOL = "handle_integrate_command"


def lane_remedy_hint(id6: Optional[str] = None) -> str:
    """The remedy to print beside a stranded lane. An alarm with no route trains its own dismissal.

    NAMES ONLY A VERB THAT EXISTS AT RUNTIME, which is the rule that survived unchanged; what changed is
    that the probe now names a symbol that is really there. `44wux-qiz50` shipped the verb as
    `handle_integrate_command` (the CLI forwards `aw oc integrate` as REMAINDER args rather than binding
    a `cmd_*` function), so the old `cmd_integrate` probe could never be True. Do not print a verb that
    does not exist, and do not probe a name nothing else references.

    HOST-NEUTRAL BY DEFAULT: both hosts carry the verb (`oc_runipd` and `agy_runipd` both define
    `handle_integrate_command`), so the hint names `aw oc integrate` as the concrete route rather than
    claiming only one host has it.

    ``id6`` is OPTIONAL so the no-argument call keeps working; when given, the hint names the concrete
    command instead of a `<id6>` placeholder the reader must substitute.
    """
    try:
        from agent_workflows import cli as _cli  # noqa: F401
    except Exception:
        return "Recover it by hand: inspect the branch, then merge it."
    integrate_exists = False
    try:
        from agent_workflows.runners import oc as _oc

        integrate_exists = hasattr(_oc, LANE_INTEGRATE_PROBE_SYMBOL)
    except Exception:
        integrate_exists = False
    if integrate_exists:
        return "Recover it with `aw oc integrate {0}`.".format(id6 if id6 else "<id6>")
    return (
        "Recover it by hand: `git log main..<branch>` to see the work, then merge that branch "
        "(no `aw integrate` verb exists yet)."
    )


def render_stranded_lane_section(drift: List[core.Drift]) -> str:
    """The LOUD human section for stranded lanes, or `""` when none. One row per lane."""
    from agent_workflows import runner_shared as rs

    lanes = [
        d
        for d in drift
        if d.rule
        in (
            LANE_STRANDED_RULE,
            LANE_UNKNOWN_RULE,
            LANE_SUPERSEDED_RULE,
            LANE_AWAITING_HUMAN_RULE,
        )
    ]
    if not lanes:
        return ""
    # THE HEADER MUST NOT OVER-CLAIM. It used to hardcode `STRANDED ... work that never reached the
    # integration target`, which is FALSE for a SUPERSEDED lane: that lane's work DID reach the target,
    # by a later attempt. So the words follow the states actually present, and the at-risk sentence is
    # printed only when an at-risk state is among them.
    at_risk = [
        d
        for d in lanes
        if d.rule not in (LANE_SUPERSEDED_RULE, LANE_AWAITING_HUMAN_RULE)
    ]
    awaiting = [d for d in lanes if d.rule == LANE_AWAITING_HUMAN_RULE]
    superseded = [d for d in lanes if d.rule == LANE_SUPERSEDED_RULE]
    if at_risk and len(at_risk) != len(lanes):
        title = "{0} + {1} LANES".format(rs.LANE_STRANDED, rs.LANE_SUPERSEDED)
        gloss = "some hold work that never reached the integration target; superseded or awaiting-human lanes are noted separately"
    elif at_risk:
        title = "{0} LANES".format(rs.LANE_STRANDED)
        gloss = "work that never reached the integration target"
    elif awaiting and not superseded:
        title = "{0} LANES".format(rs.LANE_AWAITING_HUMAN)
        gloss = (
            "parked awaiting human answers; answer pending questions and resume the run"
        )
    elif awaiting and superseded:
        title = "{0} + {1} LANES".format(rs.LANE_AWAITING_HUMAN, rs.LANE_SUPERSEDED)
        gloss = "some await human answers; superseded ones can be pruned"
    else:
        title = "{0} LANES".format(rs.LANE_SUPERSEDED)
        gloss = "redone by a later attempt and already landed; safe to prune, nothing at risk"
    header = "## {0} ({1}): {2}\n".format(title, len(lanes), gloss)
    body = "".join("- {0}: {1}\n".format(d.location, d.detail) for d in lanes)
    return header + body


# --------------------------------------------------------------------------------------
# Opt-in review context for no-go plans (Set revattention, plan 99rup-tof18)
# --------------------------------------------------------------------------------------

REVIEW_CONTEXT_VERSION = 1
_REVIEW_CONTEXT_MAX_LINE_CHARS = 300
_REVIEW_CONTEXT_TRUNC_MARKER = " ... [truncated]"
_REVIEW_CONTEXT_MAX_LIST_ITEMS = 20
_SAFE_CLI_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _is_review_context_applicable(it: Item) -> bool:
    """Return True iff ``it`` is a plan whose review readiness is ``no-go``."""
    return it.tree == "plans" and it.readiness == "no-go"


def _safe_resolve_path(p: Path) -> Path:
    try:
        return p.resolve()
    except OSError:
        return p


def _scrub_review_context_paths(
    text: str,
    *,
    repo_root: Optional[Path] = None,
    records_root: Optional[Path] = None,
    plan_abs: Optional[Path] = None,
    plan_rel: Optional[str] = None,
) -> str:
    """Replace local absolute paths with repo-relative paths and redact home prefixes."""
    from agent_workflows import agent_schema as _agent_schema

    if not text:
        return ""
    out = text
    replacements: List[Tuple[str, str]] = []
    seen_prefixes: set = set()

    def _add(prefix: str, repl: str) -> None:
        if prefix and prefix not in seen_prefixes:
            seen_prefixes.add(prefix)
            replacements.append((prefix, repl))

    if plan_abs is not None and plan_rel:
        for cand in (plan_abs, _safe_resolve_path(plan_abs)):
            _add(str(cand), plan_rel)
            _add(cand.as_posix(), plan_rel)
    if records_root is not None:
        for cand in (records_root, _safe_resolve_path(records_root)):
            posix_r = cand.as_posix().rstrip("/")
            if posix_r:
                _add(posix_r + "/", ".aw/records/")
                _add(posix_r, ".aw/records")
            raw_r = str(cand).rstrip("/\\")
            if raw_r and raw_r != posix_r:
                _add(raw_r + os.sep, ".aw/records/")
                _add(raw_r, ".aw/records")
    if repo_root is not None:
        for cand in (repo_root, _safe_resolve_path(repo_root)):
            posix_r = cand.as_posix().rstrip("/")
            if posix_r:
                _add(posix_r + "/", "")
                _add(posix_r, ".")
            raw_r = str(cand).rstrip("/\\")
            if raw_r and raw_r != posix_r:
                _add(raw_r + os.sep, "")
                _add(raw_r, ".")

    replacements.sort(key=lambda pair: len(pair[0]), reverse=True)
    for prefix, repl in replacements:
        if prefix in out:
            out = out.replace(prefix, repl)

    return str(_agent_schema.redact_home_paths(out))


def _bound_review_context_line(
    text: str,
    *,
    repo_root: Optional[Path] = None,
    records_root: Optional[Path] = None,
    plan_abs: Optional[Path] = None,
    plan_rel: Optional[str] = None,
) -> str:
    """Produce one control-char-neutralized, path-safe line of at most 300 chars."""
    scrubbed = _scrub_review_context_paths(
        str(text or ""),
        repo_root=repo_root,
        records_root=records_root,
        plan_abs=plan_abs,
        plan_rel=plan_rel,
    )
    neutralized = A.neutralize_control_characters(scrubbed).strip()
    if len(neutralized) <= _REVIEW_CONTEXT_MAX_LINE_CHARS:
        return neutralized
    keep = _REVIEW_CONTEXT_MAX_LINE_CHARS - len(_REVIEW_CONTEXT_TRUNC_MARKER)
    return neutralized[:keep].rstrip() + _REVIEW_CONTEXT_TRUNC_MARKER


def _bound_review_context_list(
    entries: Sequence[str],
    *,
    repo_root: Optional[Path] = None,
    records_root: Optional[Path] = None,
    plan_abs: Optional[Path] = None,
    plan_rel: Optional[str] = None,
) -> List[str]:
    """Bound a list of review-context strings to 20 entries, each at most 300 chars."""
    cleaned: List[str] = []
    for entry in entries:
        line = _bound_review_context_line(
            entry,
            repo_root=repo_root,
            records_root=records_root,
            plan_abs=plan_abs,
            plan_rel=plan_rel,
        )
        if line:
            cleaned.append(line)
    if len(cleaned) <= _REVIEW_CONTEXT_MAX_LIST_ITEMS:
        return cleaned
    keep_n = _REVIEW_CONTEXT_MAX_LIST_ITEMS - 1
    omitted = len(cleaned) - keep_n
    return cleaned[:keep_n] + [f"... ({omitted} more omitted)"]


def _resolve_plan_disk_path(
    repo_root: Path,
    it: Item,
    *,
    meta_ctx: Any = None,
    records_root: Optional[Path] = None,
    state_by_rel: Optional[Mapping[str, Any]] = None,
) -> Path:
    """Resolve an attention plan item's physical path through active records storage."""
    if state_by_rel is not None and records_root is not None:
        st = state_by_rel.get(it.path)
        if st is not None and getattr(st, "path", None):
            from agent_workflows import artifact_meta as _meta

            scan_repo = (
                _meta._scan_repo_root(meta_ctx, records_root)
                if meta_ctx is not None
                else repo_root
            )
            return _meta.source_path(st.path, records_root, scan_repo)
    return resolve_logical_record_path(repo_root, it.path, records_root=records_root)


def _is_terminal_plan_for_context(it: Item, refusals: Sequence[str]) -> bool:
    """Return True when ``it`` is in a terminal disposition or carries a terminal refusal."""
    if it.attention_class in (A.DONE, A.PARKED):
        return True
    if plans_mod.normalize_status(it.native_status) in plans_mod.TERMINAL:
        return True
    disp = _plan_disposition_from_rel(it.path)
    if disp and plans_mod.normalize_status(disp) in plans_mod.TERMINAL:
        return True
    return any("terminal disposition" in str(r).lower() for r in refusals)


def _inspection_command_for_plan(
    it: Item,
    *,
    snap_id6: Optional[str],
    refusals: Sequence[str],
) -> Optional[str]:
    """Return conservative read-only recheck inspection command, or None when inapplicable."""
    if _is_terminal_plan_for_context(it, refusals):
        return None
    plan_id = (it.id or snap_id6 or "").strip()
    if not plan_id or not _SAFE_CLI_ID_RE.match(plan_id):
        return None
    return f"aw ipd recheck-readiness {plan_id}"


def _build_review_context(
    it: Item,
    *,
    repo_root: Optional[Path],
    meta_ctx: Any = None,
    records_root: Optional[Path] = None,
    state_by_rel: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Build bounded, read-only review context for one applicable ``no-go`` plan."""
    from agent_workflows import config as _cfg
    from agent_workflows import plan_readiness as _pr
    from agent_workflows import review_findings as _rf

    stale_reasons = _bound_review_context_list(
        list(it.review_stale),
        repo_root=repo_root,
        records_root=records_root,
        plan_rel=it.path,
    )

    def _unreadable(reason_msg: str, plan_abs: Optional[Path] = None) -> Dict[str, Any]:
        bounded = _bound_review_context_line(
            reason_msg,
            repo_root=repo_root,
            records_root=records_root,
            plan_abs=plan_abs,
            plan_rel=it.path,
        )
        refusals_out = _bound_review_context_list(
            [bounded],
            repo_root=repo_root,
            records_root=records_root,
            plan_abs=plan_abs,
            plan_rel=it.path,
        )
        return {
            "version": REVIEW_CONTEXT_VERSION,
            "verdict": None,
            "conditions": [
                {
                    "code": _pr.C_BLOCKING_QUESTION,
                    "state": "unknown",
                    "reason": bounded,
                },
                {
                    "code": _pr.C_GATING_FINDING,
                    "state": "unknown",
                    "reason": bounded,
                },
                {
                    "code": _pr.C_NEGATIVE_VERDICT,
                    "state": "unknown",
                    "reason": bounded,
                },
            ],
            "refusals": refusals_out,
            "stale_reasons": stale_reasons,
            "inspection_command": _inspection_command_for_plan(
                it, snap_id6=None, refusals=refusals_out
            ),
        }

    if repo_root is None:
        return _unreadable(
            f"plan file {it.path} could not be read because repository root is unavailable"
        )

    eff_meta_ctx = meta_ctx
    eff_records_root = records_root
    if eff_records_root is None:
        try:
            from agent_workflows import artifact_meta as _meta

            if eff_meta_ctx is None:
                eff_meta_ctx = _meta.legacy_context(repo_root)
            eff_records_root = Path(eff_meta_ctx.logical_roots["records"])
        except Exception:
            eff_records_root = None

    try:
        plan_abs = _resolve_plan_disk_path(
            repo_root,
            it,
            meta_ctx=eff_meta_ctx,
            records_root=eff_records_root,
            state_by_rel=state_by_rel,
        )
    except Exception as exc:
        return _unreadable(f"plan path {it.path} could not be resolved: {exc}")

    try:
        plan_text = plan_abs.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return _unreadable(
            f"plan file {it.path} could not be read: {exc}",
            plan_abs=plan_abs,
        )

    try:
        snap = _pr._read_readiness_and_review(repo_root, plan_abs, plan_text)
        recheck = _pr.recheck_conditions(repo_root, plan_abs, plan_text=plan_text)
    except Exception as exc:
        return _unreadable(
            f"review context for {it.path} could not be evaluated: {exc}",
            plan_abs=plan_abs,
        )

    if len(recheck.conditions) < 3:
        msg = (
            recheck.refusals[0]
            if recheck.refusals
            else f"plan file {it.path} could not be evaluated"
        )
        return _unreadable(msg, plan_abs=plan_abs)

    cond_by_name = {c.name: c for c in recheck.conditions}
    c1_raw = cond_by_name.get(_pr.C_BLOCKING_QUESTION)
    c2_raw = cond_by_name.get(_pr.C_GATING_FINDING)

    # Condition 1: unresolved-blocking-question
    if c1_raw is None:
        c1_state = "unknown"
        c1_reason = "blocking open-question condition could not be evaluated"
    elif c1_raw.holds:
        c1_state = "holding"
        c1_reason = c1_raw.reason
    else:
        c1_state = "clear"
        c1_reason = c1_raw.reason

    # Condition 2: unresolved-gating-finding
    # Independently distinguish disabled gate, missing typed review, lookup errors,
    # and malformed typed reviews so none of them are reported as clear.
    plan_id = (snap.id6 or it.id or "").strip()
    threshold_err: Optional[str] = None
    threshold: Optional[str] = None
    try:
        threshold = str(_cfg.findings_gate_threshold(repo_root)).strip().lower()
    except Exception as exc:
        threshold_err = str(exc)

    if threshold_err is not None:
        c2_state = "unknown"
        c2_reason = (
            f"findings gate threshold could not be read ({threshold_err}); "
            "cannot verify whether gating findings are resolved"
        )
    elif threshold in ("off", ""):
        c2_state = "disabled"
        c2_reason = (
            "findings gate is disabled (review_findings_gate.block_at is 'off'); "
            "unresolved review findings are not evaluated"
        )
    elif not plan_id:
        c2_state = "unknown"
        c2_reason = "plan has no artifact id, so typed review records cannot be matched"
    else:
        records_err: Optional[str] = None
        review_records: Tuple[Path, ...] = ()
        try:
            review_records = tuple(_rf.subject_review_records(repo_root, plan_id))
        except Exception as exc:
            records_err = str(exc)

        blocks_err: Optional[str] = None
        gating_blocks: Tuple[Any, ...] = ()
        if records_err is None:
            try:
                gating_blocks = tuple(
                    _rf.subject_gating_blocks(repo_root, plan_id, threshold)
                )
            except Exception as exc:
                blocks_err = str(exc)

        if records_err is not None:
            c2_state = "unknown"
            c2_reason = (
                f"typed review lookup failed ({records_err}); "
                "cannot verify whether gating findings are resolved"
            )
        elif blocks_err is not None:
            c2_state = "unknown"
            c2_reason = (
                f"gating findings lookup failed ({blocks_err}); "
                "cannot verify whether gating findings are resolved"
            )
        else:
            finding_blocks = [
                b for b in gating_blocks if getattr(b, "kind", "") == "finding"
            ]
            malformed_blocks = [
                b for b in gating_blocks if getattr(b, "kind", "") == "malformed"
            ]
            parse_problems: List[str] = []
            for rp in review_records:
                try:
                    doc = _rf.parse_review_file(rp)
                except Exception as exc:
                    parse_problems.append(f"{rp}: {exc}")
                    continue
                if doc.diagnostics:
                    diag_summary = "; ".join(
                        f"{d.code} ({d.message})" for d in doc.diagnostics[:3]
                    )
                    parse_problems.append(f"{rp}: {diag_summary}")

            if finding_blocks:
                c2_state = "holding"
                c2_reason = (
                    "typed review records unresolved gating finding(s): "
                    + "; ".join(b.describe() for b in finding_blocks)
                )
            elif malformed_blocks or parse_problems:
                c2_state = "unknown"
                if parse_problems:
                    c2_reason = (
                        "typed review artifact is malformed and cannot be verified: "
                        + "; ".join(parse_problems)
                    )
                else:
                    c2_reason = (
                        "typed review artifact is malformed and cannot be verified: "
                        + "; ".join(b.describe() for b in malformed_blocks)
                    )
            elif not review_records:
                c2_state = "unknown"
                c2_reason = (
                    f"no typed review record found for {plan_id} (absent or unreadable); "
                    "findings clearance cannot be established"
                )
            elif c2_raw is not None and c2_raw.holds:
                c2_state = "unknown"
                c2_reason = c2_raw.reason
            else:
                c2_state = "clear"
                c2_reason = (
                    f"no unresolved gating finding at threshold '{threshold}' in "
                    f"{len(review_records)} typed review record(s)"
                )

    # Condition 3: negative-review-verdict
    verdict_token: Optional[str] = (
        snap.verdict_token
        if (snap.verdict_token and snap.verdict_token in _pr.VERDICTS)
        else None
    )
    if snap.verdict_polarity == _pr.NEGATIVE:
        c3_state = "holding"
        v_label = verdict_token or "negative verdict"
        c3_reason = (
            f"newest review verdict is {v_label}; revise or replace the plan and run "
            "a new review (applying recheck-readiness cannot substitute for a new review)"
        )
    elif verdict_token is not None and snap.verdict_polarity in (
        _pr.POSITIVE,
        _pr.NEUTRAL,
    ):
        c3_state = "clear"
        c3_reason = (
            f"newest review verdict is {verdict_token} "
            f"({snap.verdict_polarity}, not negative)"
        )
    else:
        c3_state = "unknown"
        if (
            snap.has_log
            and snap.readiness is None
            and snap.readiness_present
            and not snap.reviewed_entry
        ):
            c3_reason = (
                "companion metadata log could not be read or has invalid readiness; "
                "review verdict is unknown"
            )
        elif snap.reviewed_entry:
            c3_reason = (
                "newest review record carries no recognized verdict token "
                f"({', '.join(_pr.VERDICTS)}); review verdict is unknown"
            )
        else:
            c3_reason = (
                "no review record found in metadata log or workflow history; "
                "review verdict is unknown"
            )

    conditions_out = [
        {
            "code": _pr.C_BLOCKING_QUESTION,
            "state": c1_state,
            "reason": _bound_review_context_line(
                c1_reason,
                repo_root=repo_root,
                records_root=eff_records_root,
                plan_abs=plan_abs,
                plan_rel=it.path,
            ),
        },
        {
            "code": _pr.C_GATING_FINDING,
            "state": c2_state,
            "reason": _bound_review_context_line(
                c2_reason,
                repo_root=repo_root,
                records_root=eff_records_root,
                plan_abs=plan_abs,
                plan_rel=it.path,
            ),
        },
        {
            "code": _pr.C_NEGATIVE_VERDICT,
            "state": c3_state,
            "reason": _bound_review_context_line(
                c3_reason,
                repo_root=repo_root,
                records_root=eff_records_root,
                plan_abs=plan_abs,
                plan_rel=it.path,
            ),
        },
    ]

    refusals_out = _bound_review_context_list(
        recheck.refusals,
        repo_root=repo_root,
        records_root=eff_records_root,
        plan_abs=plan_abs,
        plan_rel=it.path,
    )
    verdict_out = (
        _bound_review_context_line(
            verdict_token,
            repo_root=repo_root,
            records_root=eff_records_root,
            plan_abs=plan_abs,
            plan_rel=it.path,
        )
        if verdict_token is not None
        else None
    )

    return {
        "version": REVIEW_CONTEXT_VERSION,
        "verdict": verdict_out,
        "conditions": conditions_out,
        "refusals": refusals_out,
        "stale_reasons": stale_reasons,
        "inspection_command": _inspection_command_for_plan(
            it, snap_id6=snap.id6, refusals=recheck.refusals
        ),
    }


def _collect_review_contexts(
    items: Sequence[Item],
    *,
    repo_root: Optional[Path],
    meta_ctx: Any = None,
    records_root: Optional[Path] = None,
    state_by_rel: Optional[Mapping[str, Any]] = None,
    local_project: Optional[str] = None,
    federated: bool = False,
) -> Dict[Any, Dict[str, Any]]:
    """Enrich only applicable ``no-go`` plans in ``items`` (read-only).

    Keyed by ``it.path`` in single-project mode and ``(it.project, it.path)`` in federated
    mode (D2) so colliding relative paths across projects never overwrite each other; peer
    items read from git refs are skipped because their files do not live in ``repo_root``.
    """
    out: Dict[Any, Dict[str, Any]] = {}
    for it in items:
        if not _is_review_context_applicable(it):
            continue
        if federated and it.project != local_project:
            continue
        key: Any = (it.project, it.path) if federated else it.path
        if key in out:
            continue
        out[key] = _build_review_context(
            it,
            repo_root=repo_root,
            meta_ctx=meta_ctx,
            records_root=records_root,
            state_by_rel=state_by_rel,
        )
    return out


def _lookup_review_context(
    review_contexts: Optional[Mapping[Any, Dict[str, Any]]],
    it: Item,
) -> Optional[Dict[str, Any]]:
    """Look up an item's review context using ``(it.project, it.path)`` first, then ``it.path``."""
    if review_contexts is None:
        return None
    pair_key = (it.project, it.path)
    if pair_key in review_contexts:
        return review_contexts[pair_key]
    if it.project is None:
        return review_contexts.get(it.path)
    return None


def _format_review_context_lines(
    review_context: Mapping[str, Any],
    *,
    term: T.Term,
    colored: bool,
) -> List[str]:
    """Render bounded, Markdown-escaped review-context lines beneath an applicable human row."""
    lines: List[str] = []

    def _emit(tag: str, text: str, *, text_color: int = 250) -> None:
        safe = _safe_detail(text)
        if colored:
            lines.append(
                f"      {term.color256(f'{tag}:', 244)} {term.color256(safe, text_color)}"
            )
        else:
            lines.append(f"      {tag}: {safe}")

    verdict = review_context.get("verdict")
    verdict_txt = verdict if isinstance(verdict, str) and verdict else "none"
    _emit("review-verdict", verdict_txt)

    state_colors = {
        "holding": 203,
        "clear": 40,
        "unknown": 214,
        "disabled": 244,
    }
    for cond in review_context.get("conditions") or ():
        code = str(cond.get("code") or "")
        state = str(cond.get("state") or "unknown")
        reason = str(cond.get("reason") or "")
        safe_code = _safe_detail(code)
        safe_reason = _safe_detail(reason)
        if colored:
            tag_txt = term.color256("review-condition:", 244)
            st_txt = term.color256(
                f"({state})",
                state_colors.get(state, 244),
                bold=(state == "holding"),
            )
            code_txt = term.color256(safe_code, 250)
            reason_txt = term.color256(safe_reason, 250)
            lines.append(f"      {tag_txt} {code_txt} {st_txt}: {reason_txt}")
        else:
            lines.append(
                f"      review-condition: {safe_code} ({state}): {safe_reason}"
            )

    for refusal in review_context.get("refusals") or ():
        _emit("review-refusal", str(refusal), text_color=203)

    for stale in review_context.get("stale_reasons") or ():
        _emit("review-stale", str(stale), text_color=214)

    inspect_cmd = review_context.get("inspection_command")
    if isinstance(inspect_cmd, str) and inspect_cmd:
        _emit("review-inspect", inspect_cmd, text_color=39)

    return lines


# --------------------------------------------------------------------------------------
# Renderers (deterministic)
# --------------------------------------------------------------------------------------


_PUBLIC_WIN_PATH_RE = re.compile(r"[A-Za-z]:[\\/][^\s,)'\";:]+")
_PUBLIC_FILE_URI_RE = re.compile(r"file://[^\s,)'\";:]+")
# Match multi-segment absolute POSIX paths (e.g. /tmp/x, /home/u/repo, /mnt/md1/x) while
# preserving URLs (https://...), relative paths (.aw/...), ratios (0/5), qualified IDs
# (alpha/id6), and single-segment slash commands (/aw-setup-repo).
_PUBLIC_POSIX_ABS_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9._:/-])/(?:[A-Za-z0-9._~+@%-]+/)+[A-Za-z0-9._~+@%-]+"
)


def _collect_public_known_paths(
    repo_root: Optional[Path], known_paths: Sequence[str] = ()
) -> Tuple[str, ...]:
    out: List[str] = list(known_paths)
    if repo_root is not None:
        out.append(str(repo_root))
        try:
            out.append(str(repo_root.resolve()))
        except OSError:
            pass
    return tuple(dict.fromkeys(p for p in out if p))


def _scrub_public_text(
    text: Optional[str], known_paths: Sequence[str] = ()
) -> Optional[str]:
    """Scrub all local absolute filesystem paths from ``text`` for ``--public`` output (R6.2)."""
    if text is None:
        return None
    from agent_workflows import agent_schema as _agent_schema

    out = str(text)
    expanded: List[str] = []
    for raw_p in known_paths:
        if not raw_p:
            continue
        s = str(raw_p).rstrip("/\\")
        if s and s != "/":
            expanded.append(s)
            posix_s = s.replace("\\", "/")
            if posix_s != s:
                expanded.append(posix_s)
    for kp in sorted(set(expanded), key=len, reverse=True):
        if kp in out:
            out = out.replace(kp, "<redacted-path>")
    out = _PUBLIC_FILE_URI_RE.sub("<redacted-path>", out)
    out = _PUBLIC_WIN_PATH_RE.sub("<redacted-path>", out)
    out = str(_agent_schema.redact_home_paths(out))
    out = _PUBLIC_POSIX_ABS_PATH_RE.sub("<redacted-path>", out)
    return out


def _scrub_public_value(val: Any, known_paths: Sequence[str] = ()) -> Any:
    """Recursively scrub all absolute filesystem paths from JSON/agent payload values (R6.2)."""
    if isinstance(val, str):
        return _scrub_public_text(val, known_paths)
    if isinstance(val, list):
        return [_scrub_public_value(v, known_paths) for v in val]
    if isinstance(val, tuple):
        return [_scrub_public_value(v, known_paths) for v in val]
    if isinstance(val, dict):
        return {k: _scrub_public_value(v, known_paths) for k, v in val.items()}
    return val


def _format_unavailable_peers_header(
    peers: Optional[Sequence[A.PeerSummary]],
    *,
    term: T.Term,
    colored: bool,
    public: bool = False,
    known_paths: Sequence[str] = (),
) -> Optional[str]:
    """Format a visible top header line listing unavailable or ambiguous federation peers (R6.1)."""
    if not peers:
        return None
    problem = [p for p in peers if p.status != _fed.PEER_STATUS_RESOLVED]
    if not problem:
        return None
    parts: List[str] = []
    for p in problem:
        reason = p.reason
        if public and reason:
            reason = _scrub_public_text(reason, known_paths)
        if reason:
            parts.append(f"{p.name} ({p.status}: {A.escape_detail(reason)})")
        else:
            parts.append(f"{p.name} ({p.status})")
    line = "Unavailable peers: " + ", ".join(parts)
    return term.color256(line, 214, bold=True) if colored else line


def render_json(
    items: List[Item],
    drift: List[core.Drift],
    repo_root: Path | None = None,
    parked_questions: List[Dict[str, Any]] | None = None,
    *,
    details: bool = False,
    review_contexts: Optional[Mapping[Any, Dict[str, Any]]] = None,
    peers: Optional[Sequence[A.PeerSummary]] = None,
    public: bool = False,
    known_paths: Sequence[str] = (),
) -> str:
    if parked_questions is None:
        if repo_root is not None:
            pq_map = get_parked_question_counts(repo_root)
            parked_questions = [
                {"run_id": rid, "count": cnt} for rid, cnt in sorted(pq_map.items())
            ]
        else:
            parked_questions = []

    federated = (peers is not None) or any(it.project is not None for it in items)
    eff_known = _collect_public_known_paths(repo_root, known_paths) if public else ()

    eff_review_contexts: Optional[Mapping[Any, Dict[str, Any]]] = None
    if details:
        eff_review_contexts = (
            review_contexts
            if review_contexts is not None
            else _collect_review_contexts(
                items, repo_root=repo_root, federated=federated
            )
        )

    item_objs: List[Dict[str, Any]] = [
        {
            "id": it.id,
            "path": it.path,
            "tree": it.tree,
            "native_status": it.native_status,
            "attention_class": it.attention_class,
            "gate": it.gate,
            "last_history_at": it.last_history_at,
            "priority": it.priority,
            "blocks_release": it.blocks_release,
            "readiness": it.readiness,
            "oqs": it.oqs,
            "rqs": it.rqs,
            "detail_kind": it.detail_kind,
            "detail_text": it.detail_text,
            "review_stale": list(it.review_stale),
            "attended": it.attended,
            "attended_waiting_on": list(it.attended_waiting_on),
            "plan_role": it.plan_role,
            "gate_discharged": it.gate_discharged,
            **({"project": it.project} if federated else {}),
            **(
                {"last_history_precision": it.last_history_precision}
                if it.last_history_precision is not None
                else {}
            ),
            **(
                {
                    "review_context": (
                        _lookup_review_context(eff_review_contexts, it)
                        if eff_review_contexts is not None
                        else None
                    )
                }
                if details
                else {}
            ),
        }
        for it in items
    ]
    violation_objs: List[Dict[str, Any]] = [
        {"location": d.location, "rule": d.rule, "detail": d.detail} for d in drift
    ]
    stranded_objs: List[Dict[str, Any]] = [
        {"branch": d.location, "rule": d.rule, "detail": d.detail}
        for d in drift
        if d.rule
        in (
            LANE_STRANDED_RULE,
            LANE_UNKNOWN_RULE,
            LANE_SUPERSEDED_RULE,
            LANE_AWAITING_HUMAN_RULE,
        )
    ]
    pq_objs: List[Dict[str, Any]] = (
        list(parked_questions) if parked_questions is not None else []
    )

    obj: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "mapping_version": MAPPING_VERSION,
        # THE SAME CONVENTION AS THE EXIT CODE, deliberately. `core.drift_exit_code` exempts exactly
        # `info`, so computing `valid` from the raw LENGTH would report `valid: false` beside an exit 0
        # for an advisory-only run. That is the same payload/gate contradiction this surface exists to
        # remove, pointing the other way. Any non-`info` drift still makes this false.
        "valid": core.drift_exit_code(drift) == 0,
        "items": item_objs,
        "violations": violation_objs,
        # lanestrand-01 (`28har-haj56`) E-05: the machine-readable stranded-lane set. APPENDED, never a
        # repurposed key, so an existing consumer parsing this payload is byte-unchanged in every
        # pre-existing field and every pre-existing key keeps its position.
        #
        # DERIVED FROM `drift`, NOT RE-COMPUTED. That is what makes `valid` (computed as
        # `len(drift) == 0` above) unable to contradict this list by construction: a stranded lane is
        # in the payload if and only if it is in the drift set that decided `valid` and decides the
        # `--check` exit code. A second derivation here could disagree, and only one of them would be
        # wrong at a time.
        #
        # `location` is a git BRANCH and never a path, so nothing absolute can reach this payload.
        "stranded_lanes": stranded_objs,
        # qchan-06 (`90gug-dit65`) E-05: live runs holding parked questions. APPENDED, never a
        # repurposed key, [] when none.
        "parked_questions": pq_objs,
    }
    if federated:
        obj["peers"] = [p.to_dict() for p in (peers or ())]
    if public:
        obj["items"] = _scrub_public_value(obj["items"], eff_known)
        obj["violations"] = _scrub_public_value(obj["violations"], eff_known)
        obj["stranded_lanes"] = _scrub_public_value(obj["stranded_lanes"], eff_known)
        obj["parked_questions"] = _scrub_public_value(
            obj["parked_questions"], eff_known
        )
        if "peers" in obj:
            obj["peers"] = _scrub_public_value(obj["peers"], eff_known)
    # canonical: fixed key order (insertion order above), 2-space indent, sorted item keys off, LF, final newline
    return json.dumps(obj, indent=2, ensure_ascii=True) + "\n"


# xterm-256 palette indices for the five ATTENTION CLASSES. This is NOT a lifecycle status table
# and it is deliberately RETAINED (plan `16viz-qob77` E-02): its keys are the `A.*` cross-tree attention
# class constants, and spec `40guz-bip54` Section 3 lists "attention classes" as an explicit NON-GOAL,
# so R10.3's "local `_STATUS_COLOR_256` lifecycle tables MUST be removed" does not reach it. It
# colors the section HEADERS (`## ready (12)`) by class and nothing else.
#
# THE OBVIOUS CHECK ON THIS TABLE IS A TRAP, recorded because an agent reading only the keys draws
# the wrong conclusion. All five `A.*` constants are BARE STRINGS whose values (`'active'`,
# `'ready'`, `'blocked'`, `'done'`, `'parked'`) are ALSO native status words in several trees, so a
# "do the keys look like statuses?" test answers YES for all five and deletes a vocabulary the spec
# protects. Trace the keys to the `A.*` constants, never pattern-match them.
#
# NO LIFECYCLE SITE CONSULTS THIS TABLE ANY MORE (E-02). It used to sit as the second rung of every
# lifecycle fallback chain (`_STATUS_COLOR_256.get(status, _CLASS_COLOR_256.get(cls, 244))`), which
# was invisible while the two palettes agreed and became a silent re-introduction of the class
# palette into lifecycle rendering the moment they diverged - which spec Section 5 makes them do
# (`active` moves to 220, `blocked` to 208, `done` to 46). The shared resolver now owns every
# lifecycle color, and an unrecognized status resolves `unknown` with a diagnostic (R10.4) rather
# than borrowing a class color.
_CLASS_COLOR_256 = {
    A.ACTIVE: 39,  # bright azure
    A.READY: 40,  # green
    A.BLOCKED: 203,  # salmon/red
    A.DONE: 244,  # gray
    A.PARKED: 244,  # gray
}

#: Bold blue for the tree-name SEGMENT OF A PATH. This is the "existing independent convention"
#: spec `40guz-bip54` Section 11 item 5 exempts, and the exemption is scoped to a PATH: coloring one
#: directory segment inside `.aw/records/backlog/open/x.md` adds no width and identifies the tree
#: within a longer string. It is NOT a licence to color a bare artifact TYPE word in a row, which
#: Section 9.1 says does not inherit lifecycle color and criterion A10 tests for directly; see
#: `_render_item_row` / `_render_table_row`, where the type column is now plain (E-03).
_TREE_COLOR_256 = 33  # bold blue for the tree-name path segment

#: The `lifecycle_style` FAMILY for each attention tree. The names already coincide (both vocabularies
#: use `plans`/`specs`/`backlog`/`research`/`releases`), so this is an explicit identity map rather
#: than a translation: naming it makes the coincidence a CHECKED fact instead of an assumption, and
#: gives a tree that is not a lifecycle family somewhere to be absent from.
_LIFECYCLE_FAMILY_BY_TREE = {
    # The five TRACKED trees (`A.TRACKED_TREES`), i.e. every tree that actually builds an `Item`.
    "plans": LS.FAMILY_PLANS,
    "specs": LS.FAMILY_SPECS,
    "backlog": LS.FAMILY_BACKLOG,
    "research": LS.FAMILY_RESEARCH,
    "releases": LS.FAMILY_RELEASES,
    # Trees `TREE_POLICY` EXCLUDES today, mapped anyway so that if one is ever tracked it resolves
    # through the shared table rather than through this module's unknown branch. `walkthroughs` and
    # `roadmaps` are `lifecycle_style`'s NO-LIFECYCLE families and therefore resolve `none` (`·`),
    # which is the spec Section 6.7 answer and NOT the same thing as `unknown` (R10.4).
    "prompts": LS.FAMILY_PROMPTS,
    "walkthroughs": LS.FAMILY_WALKTHROUGHS,
    "roadmaps": LS.FAMILY_ROADMAPS,
}


def _resolve_item_lifecycle(tree: str, native_status: str) -> LS.Resolved:
    """Resolve one item's lifecycle presentation through the SHARED resolver (spec R10.3).

    THE ONE LIFECYCLE RESOLUTION PATH IN THIS MODULE. Every rendered status word, id6, date, SetID
    and Order number takes its color from the `Resolved` this returns, so Section 9.1's "the glyph,
    id6, and status word use the same lifecycle color and weight" holds by CONSTRUCTION rather than
    by three call sites agreeing on a lookup.

    A TREE THAT IS NOT A LIFECYCLE FAMILY RESOLVES `unknown`, NOT A BORROWED CLASS COLOR. R10.4 makes
    that distinction load-bearing, and `term.resolve_lifecycle` RAISES `UnknownFamily` for a family it
    has no policy for, which would be a crash in a read-only view. So an unmapped tree is translated
    into the `unknown` stage here (`?`, gray 244, plus the resolver's own diagnostic shape) instead of
    propagating: a view that cannot classify a row must say so, not fail.
    """

    family = _LIFECYCLE_FAMILY_BY_TREE.get(tree)
    if family is None:
        return LS.Resolved(
            stage=LS.UNKNOWN,
            style=LS.style_for(LS.UNKNOWN),
            family=tree,
            native_status=native_status or None,
            diagnostic="attention tree {0!r} is not a lifecycle family".format(tree),
        )
    return T.resolve_lifecycle(family, native_status)


_SINGULAR_TYPE = {
    "plans": "plan",
    "specs": "spec",
    "prompts": "prompt",
    "research": "research",
    "backlog": "backlog",
    "walkthroughs": "walkthrough",
    "roadmaps": "roadmap",
    "comms": "comms",
    "actions": "action",
}

TYPE_ALIASES: dict[str, str] = _sel.TYPE_ALIASES


def parse_type_filters(raw_types: Sequence[str] | None) -> set[str]:
    """Delegate to ``selectors.parse_type_filters`` (single authority)."""
    return _sel.parse_type_filters(raw_types)


def parse_filter_tokens(raw_values: Sequence[str] | None) -> set[str]:
    """Delegate to ``selectors.parse_filter_tokens`` (single authority)."""
    return _sel.parse_filter_tokens(raw_values)


def valid_status_tokens(
    trees: Optional[Collection[str]] = None,
    *,
    not_trees: Optional[Collection[str]] = None,
) -> FrozenSet[str]:
    """Return canonical lowercase status and attention-class tokens valid for the selected tracked trees."""
    norm_trees = {
        _sel.TYPE_ALIASES.get(str(t).strip().lower(), str(t).strip().lower())
        for t in (trees or ())
        if str(t).strip()
    }
    norm_not_trees = {
        _sel.TYPE_ALIASES.get(str(t).strip().lower(), str(t).strip().lower())
        for t in (not_trees or ())
        if str(t).strip()
    }
    if norm_trees:
        selected = {t for t in norm_trees if t in A.CLASS_MAPS and t != "lanes"}
    else:
        selected = set(A.TRACKED_TREES)
    if norm_not_trees:
        selected -= norm_not_trees
    if not selected:
        selected = set(A.TRACKED_TREES)

    tokens: set[str] = set()
    for tree in selected:
        for native_st in A.CLASS_MAPS.get(tree, {}):
            tokens.add(native_st.lower())
    if "plans" in selected:
        tokens.add("pending")
    if "research" in selected:
        for pipe_st in A._PROMPT_PIPELINE_MAP:
            tokens.add(pipe_st.lower())
        for legacy_st in research_contract.STATUS_NORMALIZATIONS:
            tokens.add(legacy_st.lower())
    for att_cls in A.ATTENTION_CLASSES:
        tokens.add(att_cls.lower())
    return frozenset(tokens)


def validate_status_tokens(
    raw_statuses: Sequence[str] | None,
    *,
    flag: str = "--status",
    trees: Optional[Collection[str]] = None,
    not_trees: Optional[Collection[str]] = None,
) -> None:
    """Validate raw ``--status`` / ``--not-status`` tokens fail-closed in deterministic input order."""
    if not raw_statuses:
        return
    raw_items: Sequence[str] = (
        [raw_statuses] if isinstance(raw_statuses, str) else raw_statuses
    )
    valid = valid_status_tokens(trees=trees, not_trees=not_trees)
    valid_sorted = sorted(valid)
    for raw in raw_items:
        if not raw:
            continue
        for part in str(raw).split(","):
            tok = part.strip()
            if not tok:
                continue
            low = tok.lower()
            if low in valid or low.replace("_", "-") in valid:
                continue
            close = difflib.get_close_matches(
                low.replace("_", "-"), valid_sorted, n=1, cutoff=0.6
            )
            hint = f" Did you mean '{close[0]}'?" if close else ""
            valid_str = ", ".join(valid_sorted)
            raise ValueError(
                f"Unrecognized {flag} '{tok}'.{hint} Valid statuses: {valid_str}."
            )


def parse_status_filters(
    raw_statuses: Sequence[str] | None,
    *,
    trees: Optional[Collection[str]] = None,
    not_trees: Optional[Collection[str]] = None,
) -> set[str]:
    """Validate status tokens fail-closed and delegate to ``selectors.parse_status_filters``."""
    validate_status_tokens(
        raw_statuses, flag="--status", trees=trees, not_trees=not_trees
    )
    return _sel.parse_status_filters(raw_statuses)


_PRIORITY_FILTER_ALIASES = _sel._PRIORITY_FILTER_ALIASES


def parse_priority_filters(raw_priorities: Sequence[str] | None) -> set[str]:
    """Delegate to ``selectors.parse_priority_filters`` (single authority)."""
    return _sel.parse_priority_filters(raw_priorities)


def parse_blocking_filters(raw_blocking: Sequence[str] | None) -> set[str]:
    """Parse blocking filter arguments."""
    return parse_filter_tokens(raw_blocking)


def parse_readiness_filters(raw_readiness: Sequence[str] | None) -> set[str]:
    """Delegate to ``selectors.parse_readiness_filters`` (single authority)."""
    return _sel.parse_readiness_filters(raw_readiness)


def parse_plan_kind_filters(
    raw_values: Optional[Sequence[str]], *, flag: str = "--kind"
) -> FrozenSet[str]:
    """Parse and validate repeatable comma-separated plan-kind tokens fail-closed."""
    if raw_values is None or not raw_values:
        return frozenset()
    raw_items: Sequence[str] = (
        [raw_values] if isinstance(raw_values, str) else raw_values
    )
    tokens: List[str] = []
    for raw in raw_items:
        for part in str(raw).split(","):
            tok = part.strip().lower()
            if not tok:
                continue
            if tok not in _schema.KINDS:
                raise ValueError(
                    f"{flag}: unrecognized plan kind {tok!r}. Valid kinds: child, orchestrator."
                )
            tokens.append(tok)
    if not tokens:
        raise ValueError(
            f"{flag}: empty plan kind value. Valid kinds: child, orchestrator."
        )
    return frozenset(tokens)


_RUN_STATUS_ALIASES = {
    # Canonical runner item statuses (identity mappings so selector_vocabulary and filters see them)
    "running": "running",
    "awaiting-human": "awaiting-human",
    "question": "awaiting-human",
    "queued": "queued",
    "failed": "failed",
    "executed": "executed",
    "approved": "approved",
    "reviewed": "reviewed",
    "already-landed": "already-landed",
    "interrupted": "interrupted",
    "merge-retry": "merge-retry",
    "fail-gate": "fail-gate",
    "fail-begin": "fail-begin",
    "fail-lane": "fail-lane",
    "fail-verify": "fail-verify",
    "fail-depend": "fail-depend",
    "fail-merge": "fail-merge",
    "not-run": "not-run",
    "retired": "retired",
    "verified-split": "verified-split",
    # Legacy terminal status aliases (spec 40guz-bip54 Section 7.2)
    "substantially-complete": "fail-gate",
    "partial": "fail-verify",
    "failed-safely": "fail-gate",
    "blocked": "fail-gate",
    "dependency-blocked": "fail-depend",
    "integration-blocked": "fail-merge",
    "merge-conflict": "fail-merge",
    "merge-needs-human": "fail-merge",
    "merge-refused": "fail-merge",
    "not-attempted": "not-run",
    # Legacy integration status aliases
    "integration-deferred": "merge-retry",
    "integration-unmeasured": "merge-unchecked",
    # Legacy completion synonyms
    "completed": "executed",
    "done": "executed",
}


def parse_run_status_filters(raw_run_statuses: Sequence[str] | None) -> set[str]:
    """Parse run status filter arguments, normalizing hyphens, underscores, and synonyms."""
    tokens = parse_filter_tokens(raw_run_statuses)
    result: set[str] = set()
    for t in tokens:
        result.add(t)
        if "_" in t:
            result.add(t.replace("_", "-"))
        elif "-" in t:
            result.add(t.replace("-", "_"))
        t_norm = t.replace("_", "-")
        if t_norm in _RUN_STATUS_ALIASES:
            result.add(_RUN_STATUS_ALIASES[t_norm])
    return result


def matches_status(it: Item, status_filters: set[str]) -> bool:
    """Delegate to ``selectors.matches_status`` (single authority)."""
    return _sel.matches_status(it, status_filters)


def matches_priority(it: Item, priority_filters: set[str]) -> bool:
    """Delegate to ``selectors.matches_priority`` (single authority)."""
    return _sel.matches_priority(it, priority_filters)


@functools.lru_cache(maxsize=32)
def _get_planned_release_info(repo_root: Optional[Path]) -> Tuple[str, str]:
    if not repo_root:
        return "", ""
    try:
        from agent_workflows import releases as _releases

        desc = _releases.describe_planned_release(repo_root)
        if desc:
            return (desc[0] or "").lower(), (desc[1] or "").lower()
    except (AttributeError, OSError, ValueError):
        pass
    return "", ""


def matches_blocking(
    it: Item, blocking_filters: set[str], repo_root: Path | None = None
) -> bool:
    """Return True if item matches any of the given blocking filters."""
    if not blocking_filters:
        return True
    is_blk = bool(it.blocks_release and it.blocks_release != "-")
    raw_blk = (it.blocks_release or "").lower()
    resolved_ver = (
        _resolve_release_version(repo_root, it.blocks_release).lower() if is_blk else ""
    )
    planned_id, planned_ver = _get_planned_release_info(repo_root)

    for tok in blocking_filters:
        if tok in ("true", "yes", "1", "any", "blocking"):
            if is_blk:
                return True
        elif tok in ("false", "no", "0", "none", "-", "non-blocking"):
            if not is_blk:
                return True
        elif is_blk:
            tok_clean = tok.lstrip("v")
            raw_clean = raw_blk.lstrip("v")
            res_clean = resolved_ver.lstrip("v")
            plan_clean = planned_ver.lstrip("v")

            if tok == "next":
                # attcor `83tuz-din21` E-04: `next` RESOLVES against the PLANNED release; it used to
                # `return True` unconditionally, so `--blocking next` matched every gated item no
                # matter which release it named (a shipped or a past one included).
                #
                # `next` is the SYMBOL for "the single planned release", which is exactly what
                # `releases.resolve_blocks_release`/`describe_planned_release` mean by it, so the
                # correct predicate is "this item gates the planned release". The reasoning below for
                # a version/id6 token already did this; only the `next` branch bypassed it.
                #
                # WHEN THERE IS NO PLANNED RELEASE, `next` MATCHES NOTHING, and that is the honest
                # answer rather than a behavior-preserving dodge: `next` names a release record that
                # does not exist, so no item can gate it. (`--blocking any` remains the way to ask
                # "gated on anything at all".)
                if not (planned_id or plan_clean):
                    continue
                if raw_blk == "next":
                    return True
                if planned_id and raw_blk == planned_id:
                    return True
                if plan_clean and res_clean == plan_clean:
                    return True
                continue
            if tok in (raw_blk, resolved_ver) or tok_clean in (raw_clean, res_clean):
                return True
            if plan_clean and tok_clean == plan_clean:
                if raw_blk in ("next", planned_id) or raw_clean == plan_clean:
                    return True
            if planned_id and tok == planned_id:
                if raw_blk in ("next", planned_id) or raw_clean == plan_clean:
                    return True
    return False


def matches_readiness(it: Item, readiness_filters: set[str]) -> bool:
    """Delegate to ``selectors.matches_readiness`` (single authority)."""
    return _sel.matches_readiness(it, readiness_filters)


def matches_run_status(
    it: Item, run_status_filters: set[str], run_map: Optional[Dict[str, str]]
) -> bool:
    """Return True if item matches any of the given run status filters."""
    if not run_status_filters:
        return True
    st = _item_run_status(it, run_map)
    st = (st or "").lower()
    has_run = bool(st and st != "-")
    if not has_run:
        return bool(run_status_filters & {"-", "none", "no", "false"})
    if "any" in run_status_filters:
        return True
    candidates = {
        st,
        st.replace("_", "-"),
        st.replace("-", "_"),
    }
    return bool(candidates & run_status_filters)


def _colorize_tree_segment(term: T.Term, path: str, tree: str) -> str:
    """Color the tree-name directory segment WITHIN ``path`` bold blue, in place.

    e.g. ``.agents/backlog/open/x.md`` with tree ``backlog`` colors just the ``backlog``
    segment (slashes stay uncolored), adding no width. If the tree name is not a distinct
    ``/tree/`` path segment (some logical trees live under a differently-named directory),
    the path is returned uncolored rather than mis-coloring a partial match.
    """
    seg = f"/{tree}/"
    idx = path.find(seg)
    if idx == -1:
        return path
    start = idx + 1  # first char of the tree name (after the leading slash)
    end = start + len(tree)
    return path[:start] + term.color256(tree, _TREE_COLOR_256, bold=True) + path[end:]


def setup_needed(repo_root: Path) -> bool:
    """setupmarker Order 01 (was awdoctor Order 02): True iff the per-repo reminder marker
    `.aw/setup-repo-needed.md` is present (written by `aw install`, cleared by the `/aw-setup-repo`
    workflow's successful terminal pass or by the user deleting it; NOT by `aw setup`, which is the
    machine-wide install wizard and never touches the marker). DERIVED read-only from the marker;
    NEVER creates anything. Replaces the old open-`setup-repo`-action check (the ledger was
    deleted)."""
    try:
        from agent_workflows.engine import setup_marker_path

        return setup_marker_path(repo_root).is_file()
    except Exception:
        return False


_INBOX_BOOKKEEPING_NAMES = frozenset({"README.md", ".gitkeep"})


def inbox_waiting(repo_root: Path) -> int:
    """awinbox Order 03 (`34zac-dux11`, recovering `13not-xay60`): how many RAW drops are waiting in `<repo>/.aw/inbox/`.

    Structural twin of `setup_needed` above: DERIVED on demand, read-only, swallows its own
    exceptions, NEVER creates anything (in particular it must not create `.aw/inbox/` by looking
    for it), and feeds one advisory footer nudge that touches neither the item list nor the exit
    code.

    LISTS DIRECTORY ENTRIES ONLY; OPENS NO FILE, EVER. Inbox drops are VISIBLE AS FILES here and
    are NEVER INTERPRETED AS RECORDS, and that distinction is the whole safety property of this
    function rather than a style preference. `.aw/inbox/` holds unvetted third-party text, and
    `selectors._ID_RE` is position-unanchored (`(?m)^- Id:\\s*([0-9a-z]{6})\\s*$` applied with
    `.search()` over a whole body), so a `- Id:` line anywhere in a drop - INCLUDING one merely
    QUOTED inside an external report as an example - is harvested as an identity claim and can
    collide with a real artifact's id6, making that artifact unresolvable to `aw set`/`aw show`
    (see `.aw/.gitignore`, which records exactly this hazard as the reason the inbox sits OUTSIDE
    `.aw/records/`). Listing a directory cannot forge an identity; parsing a drop can. So do NOT
    "improve" this by reading front matter, sniffing a body, or classifying a drop by type: use
    `os.scandir`, which yields names without opening anything.

    A MISSING DIRECTORY MEANS ZERO. `.aw/inbox/` is gitignored and therefore per-checkout, so it
    is simply absent in a fresh worktree; absent must not raise, and the caller must print nothing
    for zero, because a nudge that fires when there is nothing to nudge about is noise that trains
    readers to ignore it.

    ONE ANCHORED PATH, NEVER A SEARCH BY NAME. Resolves exactly `<repo>/.aw/inbox/` and never looks
    for directories called `inbox` anywhere else: `.aw/records/comms/*/inbox/` is the TRACKED
    inter-agent comms lane and is unrelated (an unanchored `inbox/` gitignore pattern once
    threatened exactly that path and would have broken `aw install`).

    A NESTED DIRECTORY COUNTS AS ONE ENTRY AND IS NOT WALKED (OQ-02). The number's job is to be
    nonzero and roughly right, not exact; counting a directory as one entry keeps the whole
    operation a single shallow `scandir` that cannot recurse unboundedly.

    BUT THE TREE'S OWN BOOKKEEPING FILES ARE EXCLUDED (`README.md`, `.gitkeep`), because they are
    not waiting for anyone. `.aw/inbox/README.md` is committed scaffolding that documents the lane
    (`git ls-files .aw/inbox` shows it tracked), so counting it would make this nudge fire FOREVER
    on a fully drained inbox on every machine, defeating the silent-when-empty rule above. Every
    other entry counts, including hidden files and non-`.md` drops: a genuine hidden drop (say
    `.report.md`) must not be missed.
    """
    try:
        from agent_workflows.artifact_adopt import resolve_inbox_dir

        inbox, _label = resolve_inbox_dir(Path(repo_root))
        with os.scandir(inbox) as entries:
            return sum(1 for e in entries if e.name not in _INBOX_BOOKKEEPING_NAMES)
    except Exception:
        return 0


def release_blockers(items: List[Item], repo_root: Path) -> List[Item]:
    """awdoctor Order 02: items carrying a `- Blocks-Release: next|<id6>` field that are still LIVE.
    Reads the field from each item's file (the awrelease Set defines it). Returns the blocking items.

    Both TERMINAL classes are excluded, not just ``DONE``. A retired artifact keeps its
    ``Blocks-Release`` field on purpose, because the field records what the artifact was FOR and
    erasing it would falsify the record; but a superseded plan or a parked backlog item cannot gate a
    release, since nobody is going to do it. Skipping only ``DONE`` counted a plan retired to
    ``superseded/`` as an outstanding blocker, which is how a split plan kept appearing in the
    release-blocker list after its replacements were filed."""
    out: List[Item] = []
    for it in items:
        if it.attention_class in (A.DONE, A.PARKED):
            continue
        if it.blocks_release and it.blocks_release != "-":
            out.append(it)
    return out


_FACET_STRIP_RE = re.compile(r"(\.[a-z0-9-]+)*\.md$")


def _identity_stem(path: str) -> str:
    """awdoctorfix Order 02: the compact, tree-independent identity of a board line's file:
    `YYYYMMDD-<setid>-NN-<id6>` when the basename matches the clustering grammar, else the basename
    with its trailing `.md` / `.<type>.md` facet(s) stripped (e.g. `setup-repo-v1`)."""
    base = path.replace("\\", "/").rsplit("/", 1)[-1]
    parts = _naming.identity_parts(base)
    if parts:
        return "-".join(parts)
    return _FACET_STRIP_RE.sub("", base)


def _shared_gate_ref(items: Sequence["Item"], *, long: bool) -> str:
    """The ONE gate ref shared by every gated item in ``items``, or '' when there is no single one.

    THE FOLD DECISION, in one place, because the section header and the item rows must agree: the
    header hoists this ref only when it is shared, and each row suppresses its own gate suffix only
    when the header hoisted it. Deriving that twice is how the two drifted before, with the header
    folding while every row still repeated the ref, so the hoist added a line instead of removing
    noise.

    Returns '' when the group has no gate, only ONE gated item, several distinct refs, or a mix of
    gated and ungated items. Two of those bear explaining. A SINGLE item is not folded because the
    hoist trades one row suffix for one header line and saves nothing, while moving the ref away from
    the row it describes. The MIXED case is excluded because hoisting a ref into a header that also
    covers ungated rows would attribute a gate to items that do not have one.
    """
    gated = [it for it in items if it.gate]
    if len(gated) < 2 or len(gated) != len(items):
        return ""
    refs = {
        _gate_ref_display(A.escape_detail((it.gate or {}).get("ref", "")), long=long)
        for it in gated
    }
    refs.discard("")
    return next(iter(refs)) if len(refs) == 1 else ""


def _gate_ref_display(ref: str, *, long: bool) -> str:
    """A gate ref shortened for the compact board, or returned verbatim.

    The board's identity column already honors `--long` (compact `_identity_stem` by default, full
    path with `--long`), and the gate ref did NOT: it always printed the raw `Gate-Ref:` value, so a
    row showing a 30-char compact identity carried a 110-char repo-relative path for its gate. This
    applies the SAME rule to the ref so one flag governs both.

    ONLY a ref that is actually a path inside the records tree is compacted, which is why this is not
    just `_identity_stem`. A gate ref is a TYPED reference whose kind may be `todo`, `issue`, `date`,
    `decision`, or `external`, so most refs are not paths at all: `TODO.md` must stay `TODO.md` (a
    stem would render it as a bare `TODO`, naming a file that does not exist) and an issue reference
    or a date must survive byte-for-byte. The test is a directory separator, so only a genuinely
    nested path is shortened.
    """
    text = (ref or "").strip()
    if long or "/" not in text.replace("\\", "/"):
        return text
    return _identity_stem(text)


def _common_dir_prefix(paths: List[str]) -> str:
    """The common directory prefix (posix, trailing '/') shared by all paths, or '' if none.
    awdoctor Order 01: folded into a colored section header so per-item lines can be bare names."""
    if not paths:
        return ""
    import posixpath

    norm = [p.replace("\\", "/") for p in paths]
    dirs = [p.rsplit("/", 1)[0] if "/" in p else "" for p in norm]
    common = posixpath.commonpath(dirs) if all(dirs) else ""
    return (common + "/") if common else ""


# awdoctorfix Order 03: trees with no workflow-history lifecycle (research is commonly at todo with
# no history; actions carry status, not a history block) - a None last_history_at is NORMAL there, so
# suppress the `?` unknown-age marker rather than showing noise.
_HISTORYLESS_TREES = {"actions", "research"}


def _age_marker(
    last_history_at: Optional[str],
    tree: str = "",
    today: Optional[date] = None,
) -> str:
    """awdoctor Order 01 + awdoctorfix Order 03: a compact staleness marker from last_history_at.
    '!' when older than ~30 days, '?' when unknown (None) EXCEPT on a history-less tree (returns ''),
    else '' (recent). Reads the UTC clock per spec 45xew-rij49 Section 4.2b so verdicts are invariant under reader timezone."""
    if last_history_at is None:
        return "" if tree in _HISTORYLESS_TREES else "?"
    try:
        ref_date = today if today is not None else datetime.now(timezone.utc).date()
        y, m, d = (int(x) for x in last_history_at[:10].split("-")[:3])
        age_days = (ref_date - date(y, m, d)).days
        return "!" if age_days > 30 else ""
    except (ValueError, TypeError):
        return "?"


def _format_discharged_gate_badge(it: Item, term: T.Term, colored: bool) -> str:
    """Format the ``[gate-discharged: <id> (<status>)]`` badge, or ``""`` when absent."""
    gd = it.gate_discharged
    if not gd:
        return ""
    tid = A.escape_detail(str(gd.get("target_id", "")))
    tst = A.escape_detail(str(gd.get("target_status", "")))
    badge = f"[gate-discharged: {tid} ({tst})]"
    return term.color256(badge, 214, bold=True) if colored else badge


def _render_item_row(
    it: Item,
    cls: str,
    term: T.Term,
    colored: bool,
    long: bool,
    details: bool = False,
    gate_in_header: bool = False,
    runs_mode: bool = False,
    run_state: Optional[str] = None,
    review_context: Optional[Mapping[str, Any]] = None,
    *,
    federated: bool = False,
    public: bool = False,
    known_paths: Sequence[str] = (),
) -> str:
    """Render ONE board row for an item, in the compact columnar human form (colored) or the
    stable machine form (uncolored). Extracted so the release-blockers section renders items
    identically to the active/ready/blocked sections, not as raw paths.

    ``gate_in_header`` is True only when the caller ALREADY hoisted this group's single shared gate
    ref into the section header, in which case repeating it on every row is the noise the hoist
    exists to remove. It is passed explicitly rather than re-derived from ``cls`` because the two
    conditions are different: the hoist requires the whole group to share ONE ref, so a blocked group
    with several distinct refs is not folded and each row must still name its own gate.
    """
    status_word = it.native_status
    if colored:
        # THE SHARED RESOLVER, not a local table (spec `40guz-bip54` R10.3). The lifecycle marker, the
        # status word and (below) the identity columns all take their color and weight from this ONE
        # `Resolved`, which is what makes Section 9.1's "same lifecycle color and weight" structural.
        resolved = _resolve_item_lifecycle(it.tree, it.native_status)
        marker = term.format_lifecycle_marker(resolved, width=2)
        status_txt = term.style_lifecycle_text(status_word, resolved)
        # PADDED BY VISIBLE COLUMNS (Section 9.4), never by `len()` on styled text.
        status_padded = T.pad_visible(status_txt, 12)
        age = _age_marker(it.last_history_at, it.tree)
        gate_glyph = "#" if it.gate else ""
        rb_glyph = ">" if it.blocks_release else ""
        blk = (age + gate_glyph + rb_glyph).strip()
        lead = f"{blk:<3}" if blk else "   "
        if long:
            path_txt = _colorize_tree_segment(term, it.path, it.tree)
            type_prefix = ""
        else:
            path_txt = _identity_stem(it.path)
            type_word = _SINGULAR_TYPE.get(it.tree, it.tree)
            # THE ARTIFACT TYPE CARRIES NO COLOR (criterion A10; Section 9.1 "The artifact type and
            # title do not inherit lifecycle color"). It used to be painted `_TREE_COLOR_256` bold,
            # and Section 11 item 5's "existing independent convention" exemption does NOT stretch to
            # cover it: that convention is for the tree SEGMENT OF A PATH (`_colorize_tree_segment`),
            # and a bare type word in a row is not a path. Coloring it made A10 untestable here.
            type_prefix = type_word + (" " * max(0, 10 - len(type_word))) + "  "
        inline_gate = ""
        if it.gate and not gate_in_header:
            g = it.gate
            ref_txt = _gate_ref_display(
                A.escape_detail(g.get("ref", "")), long=bool(long)
            )
            inline_gate = f"  [gate {g.get('kind')}: {ref_txt}]"
        discharged_gate = ""
        if it.gate_discharged:
            discharged_gate = "  " + _format_discharged_gate_badge(it, term, True)
        run_txt = ""
        if runs_mode and run_state and run_state != "-":
            run_resolved = _resolve_run_lifecycle(run_state)
            run_txt = "  " + term.style_lifecycle_text(
                f"[run:{run_state}]", run_resolved
            )
        prio = ""
        if it.priority:
            pcode = {"high": 196, "medium": 214, "low": 244}.get(it.priority, 244)
            prio = "  " + term.color256(f"[{it.priority}]", pcode, bold=True)
        blocking = ""
        if it.blocks_release:
            blocking = "  " + term.color256("[blocking]", 196, bold=True)
        stale_review = ""
        if it.review_stale:
            stale_review = "  " + term.color256("[stale-review]", 214, bold=True)
        attended_badge = ""
        if it.attended == _schema.ATTENDED_REQUIRED:
            attended_badge = "  " + term.color256("[attended]", 214, bold=True)
        elif it.attended_waiting_on:
            ids_str = ", ".join(it.attended_waiting_on)
            attended_badge = "  " + term.color256(
                f"[waits-attended: {ids_str}]", 214, bold=True
            )
        proj_prefix = (
            f"[{it.project or '-'}] " if (federated or it.project is not None) else ""
        )
        # The GLYPH IMMEDIATELY PRECEDES THE STATUS WORD (Section 9.1: "glyph MUST immediately
        # precede either id6 or status so its referent is obvious"), and it is padded by RENDERED
        # width by `format_lifecycle_marker`, so the two glyphs carrying U+FE0E (`⚠︎`, `↩︎`) occupy
        # the same column count as the single-codepoint ones.
        line = f"- {lead}{marker} {status_padded}  {proj_prefix}{type_prefix}{path_txt}{run_txt}{prio}{blocking}{stale_review}{attended_badge}{inline_gate}{discharged_gate}"
        if details and it.detail_text:
            tag = it.detail_kind or "summary"
            tag_txt = term.color256(f"{tag}:", 244)
            safe_text = _safe_detail(it.detail_text)
            detail_txt = term.color256(safe_text, 250)
            line += f"\n      {tag_txt} {detail_txt}"
        if details and review_context:
            rc_lines = _format_review_context_lines(
                review_context, term=term, colored=True
            )
            if rc_lines:
                line += "\n" + "\n".join(rc_lines)
        return (_scrub_public_text(line, known_paths) or "") if public else line
    suffix = ""
    if it.gate:
        g = it.gate
        suffix = f"  [gate {g.get('kind')}: {A.escape_detail(g.get('ref', ''))}]"
    discharged_sfx = ""
    if it.gate_discharged:
        discharged_sfx = "  " + _format_discharged_gate_badge(it, term, False)
    run_sfx = ""
    if runs_mode and run_state and run_state != "-":
        run_sfx = f"  [run: {run_state}]"
    stale_sfx = ""
    if it.review_stale:
        stale_sfx = "  [stale-review]"
    attended_sfx = ""
    if it.attended == _schema.ATTENDED_REQUIRED:
        attended_sfx = "  [attended]"
    elif it.attended_waiting_on:
        attended_sfx = f"  [waits-attended: {', '.join(it.attended_waiting_on)}]"
    proj_tag = (
        f"[{it.project or '-'}] " if (federated or it.project is not None) else ""
    )
    line = f"- {proj_tag}[{it.tree}] {it.path} ({status_word}){run_sfx}{stale_sfx}{attended_sfx}{suffix}{discharged_sfx}"
    if details and it.detail_text:
        tag = it.detail_kind or "summary"
        line += f"\n      {tag}: {_safe_detail(it.detail_text)}"
    if details and review_context:
        rc_lines = _format_review_context_lines(
            review_context, term=term, colored=False
        )
        if rc_lines:
            line += "\n" + "\n".join(rc_lines)
    return (_scrub_public_text(line, known_paths) or "") if public else line


@functools.lru_cache(maxsize=256)
def _resolve_release_version(repo_root: Optional[Path], val: Optional[str]) -> str:
    """Resolve a Blocks-Release value to a concrete release version string (e.g. '2.0.0'),
    or '-' if absent/None."""
    if not val or val == "-":
        return "-"
    if repo_root:
        try:
            from agent_workflows import releases as _releases

            p = _releases.resolve_release(repo_root, val)
            if p and p.is_file():
                version = _releases.parse_release(
                    p, p.read_text(encoding="utf-8")
                ).version
                if version:
                    return version
            if val == "next":
                desc = _releases.describe_planned_release(repo_root)
                if desc and desc[1] and desc[1] != "?":
                    return desc[1]
            rec = _releases.get_release(repo_root, val)
            if rec and rec.version:
                return rec.version
        except Exception:
            pass
    return val


PRIORITY_RANK = {"": 0, "-": 0, "none": 0, "low": 1, "medium": 2, "med": 2, "high": 3}


_ID6_IN_NAME_RE = re.compile(rf"-({core.ARTIFACT_ID_PATTERN})-", re.ASCII)


def extract_id6(it: Item) -> Optional[str]:
    """Extract id6 for an item, from it.id or filename."""
    if it.id and it.id != "-":
        return it.id
    _, _, _, id6 = _extract_identity_parts(it)
    if id6 and id6 != "-":
        return id6
    return None


def _extract_identity_parts(it: Item) -> Tuple[str, str, str, str]:
    """Extract (Date, SetID, Num, ID6) from an Item's path and metadata."""
    base = it.path.replace("\\", "/").rsplit("/", 1)[-1]
    # The ONE file-name library reads the identity (maintainer ruling 2026-11-09: no private grammar).
    leg = _naming.legacy_identity_parts(base)
    if leg:
        return leg[0], leg[2], leg[1], it.id or "-"
    parts = _naming.identity_parts(base)
    if parts:
        return parts[0], parts[1], parts[2], it.id or parts[3]
    date = base[:8] if len(base) >= 8 and base[:8].isdigit() else "-"
    raw_stem = _FACET_STRIP_RE.sub("", base)
    set_id = raw_stem if raw_stem else "-"
    num = "-"
    id6 = it.id if it.id else "-"
    return date, set_id, num, id6


def _item_run_status(it: Item, run_map: Optional[Dict[str, str]]) -> Optional[str]:
    """Look up an item's run status in run_map using id, id6 stem, path, or filename."""
    if not run_map:
        return None
    _, _, _, it_id6 = _extract_identity_parts(it)
    for cand in (it.id, it_id6, it.path, Path(it.path).name):
        if cand and cand in run_map:
            return run_map[cand]
    return None


def _color_dep_id(dep: str, target: Optional[Item], term: T.Term, colored: bool) -> str:
    """Color a dependency id6 to match the lifecycle color of its TARGET's status.

    THIS IS A COMPACT id6 REFERENCE (spec Section 9.2): an id6 standing alone, carrying its
    artifact's lifecycle stage, and it takes the SAME treatment the target's own row gives its
    status word, through the shared resolver (R10.3).

    An UNMATCHED dependency stays neutral gray, and that is deliberately NOT the `unknown` stage:
    `unknown` means "this artifact has a lifecycle I could not read", whereas an unmatched id6 means
    no artifact was found at all, so there is no lifecycle to report and painting `?` here would
    claim there is.
    """
    if not colored:
        return dep
    if target is None:
        return term.color256(dep, 244)
    resolved = _resolve_item_lifecycle(target.tree, target.native_status)
    return term.style_lifecycle_text(dep, resolved)


def _extract_dependency_id6s(it: Item) -> List[str]:
    """Extract ordered unique dependency artifact ID strings for an item.

    Preserves ``<project>/<id6>`` qualification for cross-project edges so federated views
    display and look up qualified targets without colliding across projects (D2).
    """
    ids: List[str] = []
    seen: set = set()

    def _add(cand: str):
        if core.is_valid_artifact_id(cand) and cand not in seen:
            seen.add(cand)
            ids.append(cand)

    if it.item_dependencies:
        for dep in it.item_dependencies:
            edge, err = _schema._parse_item_dependency_edge(dep)
            if not err and edge is not None and not edge.is_set_target:
                tok = f"{edge.project}/{edge.id6}" if edge.project else edge.id6
                if tok not in seen:
                    seen.add(tok)
                    ids.append(tok)
                continue
            cand = dep.rsplit(":", 1)[-1].strip(" \t")
            _add(cand)
    if it.gate and isinstance(it.gate, dict):
        ref = str(it.gate.get("ref", "")).strip(" \t")
        if core.is_valid_artifact_id(ref):
            _add(ref)
        elif ref and "\n" not in ref and "\r" not in ref:
            base = ref.replace("\\", "/").rsplit("/", 1)[-1]
            parts = _naming.identity_parts(base)
            if parts is not None:
                _add(parts[3])
            else:
                m = _ID6_IN_NAME_RE.search(ref)
                if m:
                    _add(m.group(1))

    return ids


def _lookup_dep_item(
    dep: str,
    it: Item,
    id_map: Optional[Mapping[Any, Item]],
) -> Optional[Item]:
    """Resolve a dependency display token against single-project or federated ``id_map``."""
    if not id_map:
        return None
    if "/" in dep:
        proj, dep_id = dep.split("/", 1)
        found = id_map.get((proj, dep_id)) or id_map.get(QualifiedId(proj, dep_id))
        return found
    if it.project is not None:
        found = id_map.get((it.project, dep)) or id_map.get(
            QualifiedId(it.project, dep)
        )
        if found is not None:
            return found
    return id_map.get(dep)


def _resolve_runs_repo_root(repo_root: Path) -> Path:
    """Resolve the repository root that owns runs (handling git worktrees)."""
    from agent_workflows.runner_shared import state_root

    if state_root(repo_root).is_dir():
        return repo_root
    git_ref = repo_root / ".git"
    if git_ref.is_file():
        try:
            txt = git_ref.read_text(encoding="utf-8").strip()
            if txt.startswith("gitdir:"):
                gdir = Path(txt.split(":", 1)[1].strip()).resolve()
                candidate = gdir.parent.parent.parent
                if state_root(candidate).is_dir() or (candidate / ".git").is_dir():
                    return candidate
        except Exception:
            pass
    if ".aw/worktrees" in str(repo_root.resolve()):
        for parent in repo_root.resolve().parents:
            if state_root(parent).is_dir():
                return parent
    return repo_root


def canonical_run_status(status: Any) -> str:
    """Canonicalize a runner status token through legacy integration and terminal aliases."""
    from agent_workflows import runner_shared as rs

    return rs.canonical_run_status(status)


def _resolve_run_lifecycle(run_state: str | None) -> LS.Resolved:
    """Resolve a runner item status (spec Section 7.2) through the shared lifecycle resolver."""
    token = (run_state or "").strip().lower()
    activity = None
    if token == "merging":
        activity = "merging"
    return T.resolve_lifecycle(LS.FAMILY_RUNNER_ITEM, run_state, activity=activity)


_RUN_PRIORITY_ORDER: Dict[str, int] = {
    "running": 20,
    "awaiting-human": 19,
    "merge-retry": 18,
    "interrupted": 17,
    "merge-unchecked": 16,
    "queued": 15,
    "reviewed": 14,
    "approved": 13,
    "executed": 12,
    "already-landed": 11,
    "fail-gate": 10,
    "fail-depend": 9,
    "fail-lane": 8,
    "fail-begin": 7,
    "fail-merge": 6,
    "fail-verify": 5,
    "failed": 4,
    "not-run": 3,
    "retired": 2,
    "verified-split": 2,
}


def get_active_runs_map(
    repo_root: Path, *, exclude_run_id: Optional[str] = None
) -> Dict[str, str]:
    """Scan active runner sessions and return a mapping of id6/path to runner state.

    Only live runs (whose driver process currently holds driver.lock) are inspected.
    States are emitted in the runner's canonical item status vocabulary.
    Pass ``exclude_run_id`` to omit a caller's own run directory (for example a
    ``--poll-for-deps`` reservation re-checking dependencies on its next tick).
    """
    from agent_workflows import run_viewer

    run_map: Dict[str, str] = {}
    target_root = _resolve_runs_repo_root(repo_root)
    try:
        runs = run_viewer.discover_run_dirs(target_root)
    except Exception:
        return run_map

    live_runs = [
        r
        for r in runs
        if (exclude_run_id is None or r.name != exclude_run_id)
        and run_viewer.driver_holder_state(r) == run_viewer.HOLDER_LIVE
    ]
    if not live_runs:
        return run_map

    priority_order = _RUN_PRIORITY_ORDER

    for run_dir in live_runs:
        state_file = run_dir / "state.json"
        if not state_file.is_file():
            continue
        try:
            state_data = json.loads(state_file.read_text(encoding="utf-8"))
            queue = state_data.get("queue") or []
            for item in queue:
                id6 = item.get("id6")
                cfg_file = item.get("configured_file")
                raw_st = (item.get("status") or "").lower()

                if raw_st:
                    mapped = canonical_run_status(raw_st) or raw_st
                else:
                    mapped = "-"

                new_prio = priority_order.get(mapped, 0)

                keys_to_update = []
                if id6:
                    keys_to_update.append(id6)
                if cfg_file:
                    keys_to_update.append(cfg_file)
                    keys_to_update.append(Path(cfg_file).name)

                for k in keys_to_update:
                    curr = run_map.get(k)
                    curr_prio = priority_order.get(curr, 0) if curr else -1
                    if new_prio >= curr_prio:
                        run_map[k] = mapped
        except Exception:
            continue

    return run_map


def get_parked_question_counts(repo_root: Path) -> Dict[str, int]:
    """Scan active runner sessions and return a mapping of run id to parked question count.

    Only live runs (whose driver process currently holds driver.lock) are inspected (spec 21bis-mex58 R4a.6, qchan-06 90gug-dit65 E-05).
    Runs with zero parked questions are omitted.
    """
    from agent_workflows import run_viewer
    from agent_workflows import runner_shared

    counts: Dict[str, int] = {}
    target_root = _resolve_runs_repo_root(repo_root)
    try:
        runs = run_viewer.discover_run_dirs(target_root)
    except Exception:
        return counts

    live_runs = [
        r for r in runs if run_viewer.driver_holder_state(r) == run_viewer.HOLDER_LIVE
    ]
    if not live_runs:
        return counts

    for run_dir in live_runs:
        state_file = run_dir / "state.json"
        if not state_file.is_file():
            continue
        try:
            state_data = json.loads(state_file.read_text(encoding="utf-8"))
            cnt = runner_shared.parked_question_count(state_data)
            if cnt > 0:
                run_id = state_data.get("run_id") or run_dir.name
                counts[str(run_id)] = cnt
        except Exception:
            continue

    return counts


def _abbrev_status(native_status: str) -> str:
    """Return the canonical native status name for the Status column without truncation."""

    return native_status or ""


# The readiness word that collides at the column's 9-character width (attcor `83tuz-din21` E-11b).
# `go-pending-approval` sliced to `go-pendin`, indistinguishable from a cleared `go` to a reader and
# (before this fix) identically colored. The `?` marks the approval as still OUTSTANDING.
_READINESS_ABBREV = {"go-pending-approval": "go-pend?"}


def _abbrev_readiness(readiness: Optional[str]) -> str:
    """The <=9-character Readiness-column word, disambiguating the 9-char collision. `-` when absent."""

    rd = readiness or "-"
    return _READINESS_ABBREV.get(rd.lower(), rd[:9])


#: Canonical columnar table column keys in default display order (identity-first, state-immediate, metrics-right).
TABLE_COLUMNS: Tuple[str, ...] = (
    "type",
    "setid",
    "n",
    "id",
    "status",
    "run",
    "priority",
    "blocks",
    "readiness",
    "oqs",
    "exec",
    "valid",
    "date",
    "deps",
)

#: Default column order under `--long`: moves Path right before Deps so long paths do not push Status/Run off-screen.
TABLE_COLUMNS_LONG: Tuple[str, ...] = (
    "type",
    "n",
    "id",
    "status",
    "run",
    "priority",
    "blocks",
    "readiness",
    "oqs",
    "exec",
    "valid",
    "date",
    "path",
    "deps",
)

#: Case-insensitive column aliases accepted by `--cols` / `--columns`.
TABLE_COLUMN_ALIASES: Dict[str, str] = {
    "status": "status",
    "st": "status",
    "state": "status",
    "run": "run",
    "runs": "run",
    "runner": "run",
    "run-status": "run",
    "run_status": "run",
    "type": "type",
    "tree": "type",
    "kind": "type",
    "blocks": "blocks",
    "block": "blocks",
    "blocking": "blocks",
    "release": "blocks",
    "priority": "priority",
    "prio": "priority",
    "p": "priority",
    "readiness": "readiness",
    "ready": "readiness",
    "rd": "readiness",
    "oqs": "oqs",
    "oq": "oqs",
    "questions": "oqs",
    "exec": "exec",
    "executed": "exec",
    "valid": "valid",
    "validated": "valid",
    "validation": "valid",
    "date": "date",
    "setid": "setid",
    "set": "setid",
    "path": "path",
    "n": "n",
    "num": "n",
    "order": "n",
    "id": "id",
    "id6": "id",
    "deps": "deps",
    "dep": "deps",
    "dependencies": "deps",
    "project": "project",
    "proj": "project",
}


def parse_table_columns(
    raw: str | Sequence[str] | None,
    *,
    long: bool = False,
) -> Optional[Tuple[str, ...]]:
    """Parse `--cols` / `--columns` specifications into canonical column keys.

    Accepts comma-separated and/or repeated values (case-insensitive):
    - Explicit list: ``type,setid,id,status,run`` -> exact selected columns in order.
    - Relative adjustments from the default set: ``-oqs,-exec,-valid`` or ``+path``.
    - Keywords ``all`` / ``default`` expand to :data:`TABLE_COLUMNS` (or
      :data:`TABLE_COLUMNS_LONG` when ``long=True``).

    Raises ``ValueError`` on unknown column names or an empty resulting column set.
    """
    if raw is None:
        return None
    if isinstance(raw, str):
        raw_items: List[str] = [raw]
    else:
        raw_items = [str(v) for v in raw if v is not None]
    tokens: List[str] = []
    for chunk in raw_items:
        for part in chunk.split(","):
            tok = part.strip()
            if tok:
                tokens.append(tok)
    if not tokens:
        return None

    base_cols = TABLE_COLUMNS_LONG if long else TABLE_COLUMNS

    def _resolve_col(name: str) -> str:
        low = name.strip().lower()
        mapped = TABLE_COLUMN_ALIASES.get(low)
        if mapped is None:
            valid_list = ", ".join((*TABLE_COLUMNS, "path"))
            raise ValueError(f"unknown column {name!r}; valid columns: {valid_list}")
        return mapped

    all_relative = all(t.startswith(("-", "~", "+")) for t in tokens)
    selected: List[str] = list(base_cols) if all_relative else []

    for tok in tokens:
        if tok.startswith(("-", "~")):
            col = _resolve_col(tok[1:])
            selected = [c for c in selected if c != col]
        elif tok.startswith("+"):
            col = _resolve_col(tok[1:])
            if col not in selected:
                selected.append(col)
        else:
            low = tok.lower()
            if low in ("all", "default"):
                for col in base_cols:
                    if col not in selected:
                        selected.append(col)
            else:
                col = _resolve_col(tok)
                if col not in selected:
                    selected.append(col)

    if not selected:
        raise ValueError("at least one column must be selected for --cols/--columns")
    return tuple(selected)


def _render_table_row(
    it: Item,
    term: T.Term,
    colored: bool,
    long: bool,
    details: bool = False,
    repo_root: Optional[Path] = None,
    gate_in_header: bool = False,
    set_w: int = 5,
    path_w: int = 4,
    num_w: int = 2,
    id6_w: int = 6,
    oq_w: int = 3,
    exec_w: int = 4,
    valid_w: int = 5,
    run_w: int = 14,
    run_has_glyph: bool = True,
    id_map: Optional[Mapping[Any, Item]] = None,
    runs_mode: bool = False,
    run_state: Optional[str] = None,
    columns: Optional[Sequence[str]] = None,
    status_w: int = 8,
    review_context: Optional[Mapping[str, Any]] = None,
    *,
    proj_w: int = 7,
    public: bool = False,
    known_paths: Sequence[str] = (),
) -> str:
    st_raw = _abbrev_status(it.native_status)
    # ONE resolution per row, from the shared resolver (R10.3). Computed even when `colored` is
    # False so the uncolored path takes the SAME glyph, which keeps the plain table a
    # character-for-character strip of the colored one (a property `test_attention` asserts).
    resolved = _resolve_item_lifecycle(it.tree, it.native_status)
    if colored:
        st_styled = term.style_lifecycle_text(st_raw, resolved)
    else:
        st_styled = st_raw
    # THE GLYPH LIVES INSIDE THE STATUS COLUMN, immediately preceding the status word (Section 9.1:
    # "glyph MUST immediately precede either id6 or status so its referent is obvious"). Folded into
    # the existing column rather than added as a new one so Section 12's "existing column order MUST
    # be preserved" holds literally. `status_w` sizes dynamically to the widest visible native status
    # (minimum 8) so canonical status names render untruncated and copy cleanly into `-s`/`-S`.
    st_marker = term.format_lifecycle_marker(resolved, width=2, style=colored)
    st_col = st_marker + T.pad_visible(st_styled, max(status_w, len(st_raw)))

    base_cols = TABLE_COLUMNS_LONG if long else TABLE_COLUMNS
    active_cols = (
        tuple(columns)
        if columns is not None
        else (base_cols if runs_mode else tuple(c for c in base_cols if c != "run"))
    )
    include_run = "run" in active_cols

    run_col = ""
    if include_run:
        run_raw = run_state or "-"
        eff_run_w = max(run_w, len(run_raw))
        if not run_has_glyph and run_raw == "-":
            run_styled = term.color256("-", 244) if colored else "-"
            run_col = T.pad_visible(run_styled, eff_run_w)
        else:
            if run_raw == "-":
                run_marker = "  "
                run_styled = term.color256("-", 244) if colored else "-"
            else:
                run_resolved = _resolve_run_lifecycle(run_raw)
                run_marker = term.format_lifecycle_marker(
                    run_resolved, width=2, style=colored
                )
                run_styled = (
                    term.style_lifecycle_text(run_raw, run_resolved)
                    if colored
                    else run_raw
                )
            run_col = f"{run_marker}{T.pad_visible(run_styled, eff_run_w)}"

    type_word = _SINGULAR_TYPE.get(it.tree, it.tree)
    tp_raw = type_word[:8]
    # THE TYPE COLUMN CARRIES NO COLOR (criterion A10). See `_render_item_row` for the full reasoning:
    # Section 9.1 says the artifact type does not inherit lifecycle color, and Section 11 item 5's
    # "existing independent convention" exemption covers `_TREE_COLOR_256` on a PATH SEGMENT, not a
    # bare type word in a row.
    tp_styled = tp_raw
    tp_col = tp_styled + (" " * (8 - len(tp_raw)))

    blk_ver = _resolve_release_version(repo_root, it.blocks_release)
    blk_raw = blk_ver[:6]
    left_pad = " " * (6 - len(blk_raw))
    if colored:
        if blk_raw != "-":
            blk_styled = term.color256(blk_raw, 196, bold=True)
        else:
            blk_styled = term.color256(blk_raw, 244)
    else:
        blk_styled = blk_raw
    blk_col = f"{left_pad}{blk_styled}"

    prio_raw = (it.priority or "-")[:8]
    if colored:
        if prio_raw != "-":
            pcode = {"high": 196, "medium": 214, "low": 244}.get(
                (it.priority or "").lower(), 244
            )
            prio_styled = term.color256(prio_raw, pcode, bold=True)
        else:
            prio_styled = term.color256(prio_raw, 244)
    else:
        prio_styled = prio_raw
    prio_col = prio_styled + (" " * (8 - len(prio_raw)))

    # attcor `83tuz-din21` E-11b: the readiness cell, fixed in BOTH its text and its color.
    #
    # TEXT: `go-pending-approval` used to slice to `go-pendin`, which reads as a truncated `go`. It now
    # renders the distinct abbreviation `go-pend?`, whose trailing `?` says an approval is still
    # OUTSTANDING. The width stays 9 so no column moves.
    #
    # COLOR: the old code ran a SUBSTRING test over the 9-char slice (`"go" in lower and "no" not in
    # lower`), so `go-pendin` took 114 - the SAME green as a cleared `go`. An UNAPPROVED plan therefore
    # rendered as approved, which misreports an approval state and is the more serious half of this
    # fix. The colour now comes from the SHARED resolver (`lifecycle_style.resolve_readiness`), which
    # already maps the three readiness words to three DISTINCT stages (`go` -> ready,
    # `go-pending-approval` -> authority-queued, `no-go` -> blocked), so the distinction cannot be
    # re-lost by a heuristic and the readiness cell agrees with every other lifecycle colour in the row.
    rd_raw = _abbrev_readiness(it.readiness)
    if colored:
        if rd_raw != "-":
            rd_styled = term.style_lifecycle_text(
                rd_raw, LS.resolve_readiness(it.readiness)
            )
        else:
            rd_styled = term.color256(rd_raw, 244)
    else:
        rd_styled = rd_raw
    rd_col = T.pad_visible(rd_styled, 9)

    oq_cnt = getattr(it, "oqs", 0) or 0
    rq_cnt = getattr(it, "rqs", 0) or 0
    tot_q = oq_cnt + rq_cnt
    if tot_q > 0:
        oq_raw = f"{oq_cnt}/{tot_q}"
        if colored:
            if oq_cnt == 0:
                oq_styled = term.color256(oq_raw, 40, bold=True)
            else:
                oq_styled = term.color256(oq_raw, 214, bold=True)
        else:
            oq_styled = oq_raw
    else:
        oq_raw = "-"
        oq_styled = term.color256("-", 244) if colored else "-"
    oq_left_pad = " " * max(0, oq_w - len(oq_raw))
    oq_col = f"{oq_left_pad}{oq_styled}"

    exec_prog = getattr(it, "exec_progress", None)
    if exec_prog and exec_prog[1] > 0:
        exec_raw = f"{exec_prog[0]}/{exec_prog[1]}"
        if colored:
            if exec_prog[0] == exec_prog[1]:
                exec_styled = term.color256(exec_raw, 40, bold=True)
            elif exec_prog[0] > 0:
                exec_styled = term.color256(exec_raw, 214, bold=True)
            else:
                exec_styled = term.color256(exec_raw, 244)
        else:
            exec_styled = exec_raw
    else:
        exec_raw = "-"
        exec_styled = term.color256("-", 244) if colored else "-"
    exec_left_pad = " " * max(0, exec_w - len(exec_raw))
    exec_col = f"{exec_left_pad}{exec_styled}"

    valid_prog = getattr(it, "valid_progress", None)
    if valid_prog and valid_prog[1] > 0:
        valid_raw = f"{valid_prog[0]}/{valid_prog[1]}"
        if colored:
            if valid_prog[0] == valid_prog[1]:
                valid_styled = term.color256(valid_raw, 40, bold=True)
            elif valid_prog[0] > 0:
                valid_styled = term.color256(valid_raw, 214, bold=True)
            else:
                valid_styled = term.color256(valid_raw, 244)
        else:
            valid_styled = valid_raw
    else:
        valid_raw = "-"
        valid_styled = term.color256("-", 244) if colored else "-"
    valid_left_pad = " " * max(0, valid_w - len(valid_raw))
    valid_col = f"{valid_left_pad}{valid_styled}"

    date, set_id, num, id6 = _extract_identity_parts(it)

    # THE FOUR IDENTITY COLUMNS TAKE THE SAME `resolved` AS THE STATUS WORD AND THE GLYPH, which is
    # what makes criterion A10's "glyph, id6, and status use the same resolved color and bold flag"
    # true by construction here: all three route through the one `style_lifecycle_text` call shape
    # with the one `Resolved`, so they cannot diverge.
    #
    # DATE, SetID AND N ARE KEPT ON THAT TREATMENT rather than being neutralized with the type column,
    # and the distinction is the spec's own. Section 9.1 and criterion A10 name the artifact TYPE,
    # TITLE and PATH as the cells that must NOT be lifecycle-colored, and these three are none of
    # those: they are FACETS OF THE ARTIFACT'S IDENTITY parsed out of the same filename the id6 comes
    # from (`_extract_identity_parts`), displayed as separate columns only because this table splits
    # the identity. Coloring them with the id6 is the "existing independent convention" Section 11
    # item 5 permits, it is a shipped contract (`tests/test_attention.py` asserts Date, SetID and ID6
    # all carry the status color), and Section 12 requires an existing stable contract be preserved
    # absent a separately reviewed interface change. The `-` sentinel stays neutral gray because an
    # absent facet has no lifecycle to report.
    date_raw = date[:8]
    if colored and date_raw == "-":
        date_styled = term.color256("-", 244)
    elif colored:
        date_styled = term.style_lifecycle_text(date_raw, resolved)
    else:
        date_styled = date_raw
    date_pad = " " * (8 - len(date_raw))
    date_col = f"{date_styled}{date_pad}"

    set_val = it.path if long else set_id
    if colored and long:
        # Under `--long` this column holds the PATH, which A10 says is not lifecycle-colored; the
        # tree SEGMENT keeps its own independent convention (Section 11 item 5).
        set_styled = _colorize_tree_segment(term, it.path, it.tree)
    elif colored and set_val == "-":
        set_styled = term.color256("-", 244)
    elif colored:
        set_styled = term.style_lifecycle_text(set_val, resolved)
    else:
        set_styled = set_val
    set_pad = " " * max(0, set_w - len(set_val))
    set_col = f"{set_styled}{set_pad}"

    num_raw = num[:num_w]
    if colored and num_raw == "-":
        num_styled = term.color256("-", 244)
    elif colored:
        num_styled = term.style_lifecycle_text(num_raw, resolved)
    else:
        num_styled = num_raw
    num_pad = " " * max(0, num_w - len(num_raw))
    num_col = f"{num_styled}{num_pad}"

    id6_raw = id6
    if colored and id6_raw == "-":
        id6_styled = term.color256("-", 244)
    elif colored:
        id6_styled = term.style_lifecycle_text(id6_raw, resolved)
    else:
        id6_styled = id6_raw
    id6_pad = " " * max(0, id6_w - len(id6_raw))
    id6_col = f"{id6_styled}{id6_pad}"

    dep_ids = _extract_dependency_id6s(it)
    if dep_ids:
        deps_styled_parts = [
            _color_dep_id(dep, _lookup_dep_item(dep, it, id_map), term, colored)
            for dep in dep_ids
        ]
        deps_col = ", ".join(deps_styled_parts)
    else:
        deps_col = term.color256("-", 244) if colored else "-"

    inline_gate = ""
    if it.gate and not gate_in_header:
        ref_txt = _gate_ref_display(
            A.escape_detail(it.gate.get("ref", "")), long=bool(long)
        )
        inline_gate = f"  [gate {it.gate.get('kind')}: {ref_txt}]"

    discharged_marker = ""
    if it.gate_discharged:
        discharged_marker = "  " + _format_discharged_gate_badge(it, term, colored)

    stale_marker = ""
    if it.review_stale:
        stale_marker = (
            "  " + term.color256("[stale-review]", 214, bold=True)
            if colored
            else "  [stale-review]"
        )

    attended_marker = ""
    if it.attended == _schema.ATTENDED_REQUIRED:
        attended_marker = (
            "  " + term.color256("[attended]", 214, bold=True)
            if colored
            else "  [attended]"
        )
    elif it.attended_waiting_on:
        ids_str = ", ".join(it.attended_waiting_on)
        attended_marker = (
            "  " + term.color256(f"[waits-attended: {ids_str}]", 214, bold=True)
            if colored
            else f"  [waits-attended: {ids_str}]"
        )

    path_val = it.path
    path_styled = (
        _colorize_tree_segment(term, path_val, it.tree) if colored else path_val
    )
    path_pad = " " * max(0, path_w - len(path_val))
    path_col = f"{path_styled}{path_pad}"

    proj_raw = it.project or "-"
    proj_styled = term.color256("-", 244) if (colored and proj_raw == "-") else proj_raw
    proj_col = f"{proj_styled}{' ' * max(0, proj_w - len(proj_raw))}"

    col_cells = {
        "project": proj_col,
        "status": st_col,
        "run": run_col,
        "type": tp_col,
        "blocks": blk_col,
        "priority": prio_col,
        "readiness": rd_col,
        "oqs": oq_col,
        "exec": exec_col,
        "valid": valid_col,
        "date": date_col,
        "setid": set_col,
        "path": path_col,
        "n": num_col,
        "id": id6_col,
        "deps": deps_col,
    }
    row_line = (
        " ".join(col_cells[c] for c in active_cols if c in col_cells)
        + f"{inline_gate}{discharged_marker}{stale_marker}{attended_marker}"
    )
    if details and it.detail_text:
        tag = it.detail_kind or "summary"
        safe_text = _safe_detail(it.detail_text)
        tag_txt = term.color256(f"{tag}:", 244) if colored else f"{tag}:"
        detail_txt = term.color256(safe_text, 250) if colored else safe_text
        row_line += f"\n      {tag_txt} {detail_txt}"
    if details and review_context:
        rc_lines = _format_review_context_lines(
            review_context, term=term, colored=colored
        )
        if rc_lines:
            row_line += "\n" + "\n".join(rc_lines)

    return (_scrub_public_text(row_line, known_paths) or "") if public else row_line


def is_explicit_order(order_by: Optional[str]) -> bool:
    """Return True if ``order_by`` requests an explicit sort order (not None and not ORDER_CLASS)."""
    return bool(order_by and order_by != A.ORDER_CLASS)


def _is_item_visible(
    it: Item,
    *,
    show_all: bool,
    directly_named: Collection[str] = (),
) -> bool:
    """Return whether ``it`` is visible under default terminal-item hiding.

    Terminal (``done`` / ``parked``) items stay hidden unless ``show_all`` is True or the item
    was directly addressed by identity (its own ID or exact path/filename).
    """
    if show_all:
        return True
    if it.attention_class not in (A.DONE, A.PARKED):
        return True
    return it.path in directly_named


def _terminal_status_tokens() -> frozenset[str]:
    """Return all status/class tokens that map to terminal (``done`` / ``parked``) attention classes."""
    tokens = {A.DONE, A.PARKED, "abandoned", "synthesized"}
    for mapping in A.CLASS_MAPS.values():
        for status, cls in mapping.items():
            if cls in (A.DONE, A.PARKED):
                tokens.add(status.lower().replace("_", "-"))
    return frozenset(tokens)


_SELECTOR_RECORD_TYPES: Tuple[str, ...] = (
    "plans",
    "specs",
    "research",
    "backlog",
    "prompts",
    "walkthroughs",
    "roadmaps",
    "releases",
)


def _normalize_rel_posix(path_str: str) -> str:
    """Lexically normalize a repo-relative path string to POSIX form with zero filesystem calls.

    Converts backslashes to ``/`` and collapses ``./`` and ``..`` via ``posixpath.normpath``
    while preserving leading dot-directories such as ``.aw/`` and ``.agents/``.
    """
    if not path_str:
        return ""
    s = path_str if isinstance(path_str, str) else str(path_str)
    if (
        "\\" not in s
        and "//" not in s
        and "/." not in s
        and not s.startswith(("./", "../"))
        and s not in (".", "..")
        and not s.endswith("/")
    ):
        return s
    norm = posixpath.normpath(s.replace("\\", "/"))
    return "" if norm == "." else norm


def resolve_logical_record_path(
    repo_root: Path,
    raw_path: Path | str,
    *,
    records_root: Optional[Path] = None,
) -> Path:
    """Resolve a logical ``.aw/records/<rest>`` path, repo-relative path, or absolute path
    to its physical filesystem path.

    - Absolute paths are returned resolved.
    - Logical ``.aw/records`` / ``.aw/records/<rest>`` paths map onto ``records_root``
      (defaulting to ``project_context.project_records_dir(repo_root)``) with strict
      containment against ``records_root.resolve()``; traversal escapes raise ``ValueError``.
    - All other relative paths are joined onto ``repo_root``.
    """
    p = Path(raw_path)
    if p.is_absolute():
        return p.resolve()
    raw_posix = str(raw_path).replace("\\", "/")
    while raw_posix.startswith("./"):
        raw_posix = raw_posix[2:]
    if raw_posix == ".aw/records" or raw_posix.startswith(".aw/records/"):
        if records_root is None:
            from agent_workflows.project_context import project_records_dir

            records_root = project_records_dir(Path(repo_root))
        rec_res = Path(records_root).resolve()
        tail = (
            raw_posix[len(".aw/records/") :]
            if raw_posix.startswith(".aw/records/")
            else ""
        )
        candidate = (rec_res / tail).resolve() if tail else rec_res
        if not candidate.is_relative_to(rec_res):
            raise ValueError(
                f"logical record path {raw_path!r} escapes records root {rec_res}"
            )
        return candidate
    return (Path(repo_root) / p).resolve()


def _needs_root_resolution(norm_path: str) -> bool:
    """True when a lexically normalized path is absolute or escapes upward via ``..``."""
    if not norm_path:
        return False
    return (
        norm_path.startswith("/")
        or (len(norm_path) >= 2 and norm_path[1] == ":")
        or norm_path == ".."
        or norm_path.startswith("../")
    )


def _resolve_records_root_for_path_norm(repo_root: Path) -> Optional[Path]:
    """Resolve the project's ``records_root`` once when normalizing companion/external paths."""
    try:
        from agent_workflows.project_context import project_records_dir

        return project_records_dir(Path(repo_root)).resolve()
    except Exception:
        return None


def _canonical_rel_posix_for_path(
    path: Path | str,
    repo_root: Path,
    repo_root_res: Path,
    records_root_res: Optional[Path] = None,
    *,
    records_root_loader: Any = None,
) -> str:
    """Normalize a path against pre-resolved ``repo_root`` and optional ``records_root``.

    Maps paths inside an external/companion ``records_root_res`` to ``.aw/records/<rel>`` to
    match :func:`artifact_core.repo_relative_posix`, without issuing per-item ``Path.resolve()``.
    """
    raw = str(path)
    if not raw:
        return ""
    norm = _normalize_rel_posix(raw)
    if not _needs_root_resolution(norm):
        return norm

    if norm == ".." or norm.startswith("../"):
        p_lex = Path(os.path.normpath(os.path.join(str(repo_root_res), raw)))
    else:
        p_lex = Path(os.path.normpath(raw))

    repo_lex = Path(os.path.normpath(str(repo_root)))
    for root_cand in (repo_lex, repo_root_res):
        if root_cand.is_absolute():
            try:
                return _normalize_rel_posix(p_lex.relative_to(root_cand).as_posix())
            except ValueError:
                pass

    rec_res = records_root_res
    if rec_res is None and records_root_loader is not None:
        rec_res = records_root_loader()
    if rec_res is not None and rec_res.is_absolute():
        try:
            rel = p_lex.relative_to(rec_res).as_posix()
            return _normalize_rel_posix(f".aw/records/{rel}")
        except ValueError:
            with contextlib.suppress(OSError, ValueError):
                rel = Path(raw).resolve().relative_to(rec_res).as_posix()
                return _normalize_rel_posix(f".aw/records/{rel}")

    return norm


def _normalize_warning_rel_path(
    raw_path: str,
    repo_root: Path,
    repo_root_res: Optional[Path],
    records_root_res: Optional[Path] = None,
    *,
    records_root: Optional[Path] = None,
) -> str:
    """Normalize a warning or item path to a repo-relative POSIX string without per-item resolves.

    Uses ``posixpath.normpath`` and lexical prefix checks against ``repo_root``, once-resolved
    ``repo_root_res``, and optional external/companion ``records_root`` / ``records_root_res``
    (mapped to ``.aw/records/<rel>``).
    """
    raw = str(raw_path or "")
    if not raw:
        return ""
    norm = _normalize_rel_posix(raw)
    if not _needs_root_resolution(norm):
        return norm

    if norm == ".." or norm.startswith("../"):
        base_for_rel = repo_root_res if repo_root_res is not None else repo_root
        p_lex = Path(os.path.normpath(os.path.join(str(base_for_rel), raw)))
    else:
        p_lex = Path(os.path.normpath(raw))

    repo_lex = Path(os.path.normpath(str(repo_root)))
    repo_cands = (repo_lex, repo_root_res) if repo_root_res is not None else (repo_lex,)
    for root_cand in repo_cands:
        if root_cand.is_absolute():
            try:
                return _normalize_rel_posix(p_lex.relative_to(root_cand).as_posix())
            except ValueError:
                pass

    rec_cands: List[Path] = []
    if records_root is not None:
        rec_cands.append(Path(os.path.normpath(str(records_root))))
    if records_root_res is not None:
        rec_cands.append(records_root_res)
    for rec_cand in rec_cands:
        if rec_cand.is_absolute():
            try:
                rel = p_lex.relative_to(rec_cand).as_posix()
                return _normalize_rel_posix(f".aw/records/{rel}")
            except ValueError:
                with contextlib.suppress(OSError, ValueError):
                    rel = Path(raw).resolve().relative_to(rec_cand).as_posix()
                    return _normalize_rel_posix(f".aw/records/{rel}")

    return norm


_COMPOUND_ARTIFACT_SUFFIXES: Tuple[str, ...] = (
    ".ipd",
    ".spec",
    ".backlog",
    ".research",
    ".research-report",
    ".prompt",
    ".review",
    ".release",
    ".roadmap",
    ".walkthrough",
)


def _matches_direct_selector_token(
    id6: str,
    rel: str,
    tok_lowers: Collection[str],
    tok_norm_lowers: Collection[str],
) -> bool:
    """Fast lexical check matching ``directly_named_item_paths`` forms (id6, path, name, stem)."""
    if id6 and id6.lower() in tok_lowers:
        return True
    rel_low = _normalize_rel_posix(rel).lower()
    if rel_low in tok_norm_lowers:
        return True
    base_low = posixpath.basename(rel_low)
    if base_low in tok_norm_lowers:
        return True
    stem_low = posixpath.splitext(base_low)[0]
    if stem_low in tok_norm_lowers:
        return True
    if base_low.endswith(".md"):
        compound_stem = base_low[:-3]
        for suffix in _COMPOUND_ARTIFACT_SUFFIXES:
            if compound_stem.endswith(suffix):
                compound_stem = compound_stem[: -len(suffix)]
                break
        if compound_stem in tok_norm_lowers:
            return True
    return False


def directly_named_item_paths(
    items: Sequence[Item],
    selectors_list: Sequence[str],
    repo_root: Path,
) -> set[str]:
    """Return the ``it.path`` set of items directly addressed by a selector token's identity.

    An item is directly addressed when a selector token matches:
    - the item's own ``it.id`` (case-insensitive exact match), OR
    - the item's exact repo-relative path, resolved path, filename, or stem.

    Collection/group selectors (set IDs, trees, priorities, substrings, or a legacy spec ID
    shared as a ``Set:`` by child plans) do NOT mark other items as directly named.
    """
    tokens = [str(t).strip() for t in selectors_list if str(t).strip()]
    if not tokens:
        return set()

    token_lowers: set[str] = set()
    token_norm_paths: set[str] = set()
    token_canonical_paths: set[str] = set()

    repo_root_res: Optional[Path] = None
    records_root_res: Optional[Path] = None
    repo_resolved = False
    records_resolved = False

    def _ensure_repo_root() -> None:
        nonlocal repo_root_res, repo_resolved
        if repo_resolved:
            return
        repo_resolved = True
        with contextlib.suppress(OSError):
            repo_root_res = Path(repo_root).resolve()

    def _load_records_root() -> Optional[Path]:
        nonlocal records_root_res, records_resolved
        if not records_resolved:
            records_resolved = True
            records_root_res = _resolve_records_root_for_path_norm(repo_root)
        return records_root_res

    for tok in tokens:
        low = tok.lower()
        token_lowers.add(low)
        norm = _normalize_rel_posix(tok)
        token_norm_paths.add(norm.lower())
        if "/" in tok or "\\" in tok or _needs_root_resolution(norm):
            _ensure_repo_root()
            if repo_root_res is not None:
                cand_lex = _canonical_rel_posix_for_path(
                    tok,
                    repo_root,
                    repo_root_res,
                    records_root_res=records_root_res,
                    records_root_loader=_load_records_root,
                )
                if cand_lex:
                    token_canonical_paths.add(cand_lex)
            try:
                tok_is_abs = Path(tok).is_absolute()
                resolved = resolve_logical_record_path(
                    repo_root,
                    tok,
                    records_root=None if tok_is_abs else _load_records_root(),
                )
                if repo_root_res is not None and str(resolved) != tok:
                    cand_res = _canonical_rel_posix_for_path(
                        resolved,
                        repo_root,
                        repo_root_res,
                        records_root_res=records_root_res,
                        records_root_loader=_load_records_root,
                    )
                    if cand_res:
                        token_canonical_paths.add(cand_res)
            except (OSError, ValueError):
                pass

    direct: set[str] = set()
    for it in items:
        if it.id and it.id.lower() in token_lowers:
            direct.add(it.path)
            continue
        if it.project and it.id and f"{it.project}/{it.id}".lower() in token_lowers:
            direct.add(it.path)
            continue
        it_rel = _normalize_rel_posix(it.path)
        if _needs_root_resolution(it_rel):
            _ensure_repo_root()
            if repo_root_res is not None:
                it_rel = _canonical_rel_posix_for_path(
                    it.path,
                    repo_root,
                    repo_root_res,
                    records_root_res=records_root_res,
                    records_root_loader=_load_records_root,
                )
        it_path_low = it_rel.lower()
        if it_path_low in token_norm_paths:
            direct.add(it.path)
            continue
        if token_canonical_paths and it_rel in token_canonical_paths:
            direct.add(it.path)
            continue
        it_name = posixpath.basename(it_path_low)
        if it_name in token_norm_paths:
            direct.add(it.path)
            continue
        it_stem = posixpath.splitext(it_name)[0]
        if it_stem in token_norm_paths:
            direct.add(it.path)
            continue
        # Also match compound artifact stems (e.g. foo.ipd.md -> foo)
        if it_name.endswith(".md"):
            compound_stem = it_name[:-3]
            for suffix in _COMPOUND_ARTIFACT_SUFFIXES:
                if compound_stem.endswith(suffix):
                    compound_stem = compound_stem[: -len(suffix)]
                    break
            if compound_stem in token_norm_paths:
                direct.add(it.path)
                continue
    return direct


def render_table(
    items: List[Item],
    drift: List[core.Drift],
    show_all: bool = False,
    term: Optional[T.Term] = None,
    long: bool = False,
    details: bool = False,
    repo_root: Optional[Path] = None,
    order_by: Optional[str] = None,
    legend: bool = True,
    id_map: Optional[Mapping[Any, Item]] = None,
    runs_mode: bool = True,
    run_map: Optional[Dict[str, str]] = None,
    directly_named: Optional[Collection[str]] = None,
    columns: Optional[Sequence[str]] = None,
    review_contexts: Optional[Mapping[Any, Dict[str, Any]]] = None,
    *,
    peers: Optional[Sequence[A.PeerSummary]] = None,
    public: bool = False,
    known_paths: Sequence[str] = (),
) -> str:
    """Render items in a compact columnar table for interactive/TTY viewing.

    Default columns: Type, SetID, N, ID, Status, Run (dynamically sized to visible run states),
    Priority, Blocks, Readiness, OQs, Exec, Valid, Date, Deps (under ``long=True``, Path moves
    just before Deps). In federated mode, prepends a leading ``Project`` column unless explicit
    ``columns`` were supplied. Pass ``columns`` (from :func:`parse_table_columns`) to display a
    chosen subset/order.
    """
    if term is None:
        term = T.Term(color=True)
    colored = bool(getattr(term, "color", False))
    federated = (peers is not None) or any(it.project is not None for it in items)
    eff_known = _collect_public_known_paths(repo_root, known_paths) if public else ()

    base_cols = TABLE_COLUMNS_LONG if long else TABLE_COLUMNS
    active_cols: Tuple[str, ...] = (
        tuple(columns)
        if columns is not None
        else (base_cols if runs_mode else tuple(c for c in base_cols if c != "run"))
    )
    if federated and columns is None and "project" not in active_cols:
        active_cols = ("project",) + active_cols
    include_run = "run" in active_cols

    if repo_root is None:
        needs_runs = include_run and run_map is None
        needs_release = any(
            it.blocks_release and it.blocks_release != "-" for it in items
        )
        if needs_runs or needs_release:
            try:
                from agent_workflows.project_context import (
                    is_project_dir,
                    resolve_verb_repo_root,
                )

                cand = resolve_verb_repo_root(None)
                if is_project_dir(cand):
                    repo_root = cand
            except Exception:
                pass

    if include_run and run_map is None and repo_root is not None:
        run_map = get_active_runs_map(repo_root)
    elif run_map is None:
        run_map = {}

    lines: List[str] = []
    # Match `render_json`'s `valid` and `core.drift_exit_code`: advisory `info` drift (such as
    # `attention.lane-superseded`) must NOT mark the human board `VIEW INVALID`.
    blocking_drift = [d for d in drift if d.severity != "info"]
    if blocking_drift:
        lines.append(
            "VIEW INVALID: contract violations must be resolved before this board is authoritative."
        )
        for d in blocking_drift:
            loc = _scrub_public_text(d.location, eff_known) if public else d.location
            det = _scrub_public_text(d.detail, eff_known) if public else d.detail
            lines.append(f"  ! {loc}: {d.rule}: {det}")
        lines.append("")

    peer_hdr = _format_unavailable_peers_header(
        peers, term=term, colored=colored, public=public, known_paths=eff_known
    )
    if peer_hdr:
        lines.append(peer_hdr)

    direct_set = set(directly_named) if directly_named else set()
    visible = [
        it
        for it in items
        if _is_item_visible(it, show_all=show_all, directly_named=direct_set)
    ]

    if not visible:
        out_empty = "\n".join(lines).rstrip("\n") + "\n" if lines else ""
        return (_scrub_public_text(out_empty, eff_known) or "") if public else out_empty

    if id_map is None:
        if federated:
            id_map = {(it.project, it.id): it for it in items if it.id}
        else:
            id_map = {it.id: it for it in items if it.id}

    if not is_explicit_order(order_by):

        def _sort_key(it: Item) -> Tuple:
            type_word = _SINGULAR_TYPE.get(it.tree, it.tree)
            blk_ver = _resolve_release_version(repo_root, it.blocks_release)
            is_blocking = 0 if (blk_ver == "-" or not it.blocks_release) else 1
            date, set_id, num, id6 = _extract_identity_parts(it)
            prio_rank = PRIORITY_RANK.get((it.priority or "").lower(), 0)
            name = _identity_stem(it.path)
            if num.isdigit():
                return (
                    type_word,
                    is_blocking,
                    0,
                    date,
                    set_id,
                    int(num),
                    id6 if id6 != "-" else (it.id or ""),
                    prio_rank,
                    name,
                    it.project or "",
                    it.path,
                )
            return (
                type_word,
                is_blocking,
                1,
                prio_rank,
                name,
                it.project or "",
                it.path,
            )

        visible.sort(key=_sort_key)
    # The table is ONE flat list, not per-class sections, so there is no section header to hoist a
    # shared gate ref into. When every visible row is gated by the SAME ref, say it once above the
    # table and drop it from the rows; otherwise each row keeps its own (now `--long`-aware) ref.
    shared_gate = _shared_gate_ref(visible, long=long)
    if shared_gate:
        note = f"all {len(visible)} gated by {shared_gate}"
        if public:
            note = _scrub_public_text(note, eff_known) or note
        lines.append(term.color256(note, 244) if colored else note)

    proj_w = max(
        len("Project"), max((len(it.project or "-") for it in visible), default=1)
    )
    col_title = "Path" if long else "SetID"
    visible_set_vals = [
        it.path if long else _extract_identity_parts(it)[1] for it in visible
    ]
    set_w = max(len(col_title), max((len(s) for s in visible_set_vals), default=0))
    path_w = max(len("Path"), max((len(it.path) for it in visible), default=0))

    visible_num_lens = [len(_extract_identity_parts(it)[2]) for it in visible]
    num_w = max(len("N"), max(visible_num_lens, default=2), 2)

    visible_id_lens = [len(_extract_identity_parts(it)[3]) for it in visible]
    id6_w = max(6, max(visible_id_lens, default=6))

    visible_run_states = [
        (_item_run_status(it, run_map) if include_run else None) for it in visible
    ]
    visible_run_texts = [st or "-" for st in visible_run_states]
    run_has_glyph = any(txt != "-" for txt in visible_run_texts)
    run_w = max(len("Run"), max((len(txt) for txt in visible_run_texts), default=1))

    visible_oq_lens = []
    visible_exec_lens = []
    visible_valid_lens = []
    for it in visible:
        oq_cnt = getattr(it, "oqs", 0) or 0
        rq_cnt = getattr(it, "rqs", 0) or 0
        tot_q = oq_cnt + rq_cnt
        if tot_q > 0:
            visible_oq_lens.append(len(f"{oq_cnt}/{tot_q}"))
        exec_prog = getattr(it, "exec_progress", None)
        if exec_prog and exec_prog[1] > 0:
            visible_exec_lens.append(len(f"{exec_prog[0]}/{exec_prog[1]}"))
        valid_prog = getattr(it, "valid_progress", None)
        if valid_prog and valid_prog[1] > 0:
            visible_valid_lens.append(len(f"{valid_prog[0]}/{valid_prog[1]}"))

    oq_w = max(len("OQs"), max(visible_oq_lens, default=1))
    exec_w = max(len("Exec"), max(visible_exec_lens, default=1))
    valid_w = max(len("Valid"), max(visible_valid_lens, default=1))

    status_w = max(
        8, max((len(_abbrev_status(it.native_status)) for it in visible), default=8)
    )
    # Two leading spaces align the `Status` heading above the status word rather than above the
    # 2-column lifecycle glyph gutter; `status_w` sizes dynamically (minimum 8) so full canonical
    # status names render without truncation.
    proj_hdr = "Project".ljust(proj_w)
    st_hdr = "  " + "Status".ljust(status_w)
    run_hdr = ("  " if run_has_glyph else "") + "Run".ljust(run_w)
    tp_hdr = "Type".ljust(8)
    blk_hdr = "Blocks"
    prio_hdr = "Priority"
    rd_hdr = "Readiness"
    oq_hdr = "OQs".rjust(oq_w)
    exec_hdr = "Exec".rjust(exec_w)
    valid_hdr = "Valid".rjust(valid_w)
    date_hdr = "Date".ljust(8)
    set_hdr = col_title.ljust(set_w)
    path_hdr = "Path".ljust(path_w)
    num_hdr = "N".ljust(num_w)
    id6_hdr = "ID".ljust(id6_w)
    deps_hdr = "Deps"

    col_headers = {
        "project": proj_hdr,
        "status": st_hdr,
        "run": run_hdr,
        "type": tp_hdr,
        "blocks": blk_hdr,
        "priority": prio_hdr,
        "readiness": rd_hdr,
        "oqs": oq_hdr,
        "exec": exec_hdr,
        "valid": valid_hdr,
        "date": date_hdr,
        "setid": set_hdr,
        "path": path_hdr,
        "n": num_hdr,
        "id": id6_hdr,
        "deps": deps_hdr,
    }
    header = " ".join(col_headers[c] for c in active_cols if c in col_headers)
    lines.append(term.colorize(header, "bold") if colored else header)

    eff_review_contexts: Optional[Mapping[Any, Dict[str, Any]]] = None
    if details:
        eff_review_contexts = (
            review_contexts
            if review_contexts is not None
            else _collect_review_contexts(
                visible, repo_root=repo_root, federated=federated
            )
        )

    for it, run_st in zip(visible, visible_run_states):
        lines.append(
            _render_table_row(
                it,
                term=term,
                colored=colored,
                long=long,
                details=details,
                repo_root=repo_root,
                gate_in_header=bool(shared_gate),
                set_w=set_w,
                path_w=path_w,
                num_w=num_w,
                id6_w=id6_w,
                oq_w=oq_w,
                exec_w=exec_w,
                valid_w=valid_w,
                run_w=run_w,
                run_has_glyph=run_has_glyph,
                id_map=id_map,
                runs_mode=include_run,
                run_state=run_st,
                columns=active_cols,
                status_w=status_w,
                review_context=_lookup_review_context(eff_review_contexts, it),
                proj_w=proj_w,
                public=public,
                known_paths=eff_known,
            )
        )

    if legend:
        legend_parts: List[str] = []
        if include_run:
            run_lbl = term.colorize("Run", "bold") if colored else "Run"
            legend_parts.append(f"{run_lbl} = Active runner state")
        if "oqs" in active_cols:
            oqs_lbl = term.colorize("OQs", "bold") if colored else "OQs"
            legend_parts.append(f"{oqs_lbl} = Open Questions (open/total)")
        if "exec" in active_cols:
            exec_lbl = term.colorize("Exec", "bold") if colored else "Exec"
            legend_parts.append(f"{exec_lbl} = Executed items")
        if "valid" in active_cols:
            valid_lbl = term.colorize("Valid", "bold") if colored else "Valid"
            legend_parts.append(f"{valid_lbl} = Validated items")
        if "deps" in active_cols:
            deps_lbl = term.colorize("Deps", "bold") if colored else "Deps"
            legend_parts.append(f"{deps_lbl} = Dependencies")
        if legend_parts:
            lines.append(", ".join(legend_parts))
        if any(it.review_stale for it in visible):
            lines.append(
                "legend: [stale-review] review may be stale (aw show stale-reviews)"
            )
        if any(it.attended == _schema.ATTENDED_REQUIRED for it in visible):
            lines.append(
                "legend: [attended] requires human presence (held by unattended runners)"
            )
        if any(it.attended_waiting_on for it in visible):
            lines.append(
                "legend: [waits-attended: ...] orchestrator waiting on attended child plan(s)"
            )
        if any(it.gate_discharged for it in visible):
            lines.append(_DISCHARGED_GATE_LEGEND)

    rendered = "\n".join(lines).rstrip("\n") + "\n"
    return (_scrub_public_text(rendered, eff_known) or "") if public else rendered


def render_board(
    items: List[Item],
    drift: List[core.Drift],
    show_all: bool = False,
    term: T.Term | None = None,
    long: bool = False,
    details: bool = False,
    legend: bool | None = None,
    repo_root: Path | None = None,
    order_by: Optional[str] = None,
    id_map: Optional[Mapping[Any, Item]] = None,
    runs_mode: Optional[bool] = None,
    run_map: Optional[Dict[str, str]] = None,
    directly_named: Optional[Collection[str]] = None,
    columns: Optional[Sequence[str]] = None,
    review_contexts: Optional[Mapping[Any, Dict[str, Any]]] = None,
    *,
    peers: Optional[Sequence[A.PeerSummary]] = None,
    public: bool = False,
    known_paths: Sequence[str] = (),
) -> str:
    """Render the attention board.

    When ``term`` is colored (a real TTY / FORCE_COLOR) or ``columns`` is explicitly given,
    the human view renders the columnar table (Status, Run, Type, Blocks, Priority, Readiness,
    OQs, Exec, Valid, Date, SetID, N, ID, Deps; with a leading Project column in federated mode).
    When color is OFF and no ``columns`` are specified (piped / agent / NO_COLOR / no ``term``),
    it emits the stable machine-readable ``- [tree] path (status){gate}`` form (prefixed by
    ``[<project>]`` in federated mode) so agents and grep keep a fixed, parseable shape.
    """
    if term is None:
        term = T.Term(color=False)
    colored = bool(getattr(term, "color", False))
    if colored or columns is not None:
        eff_runs = True if runs_mode is None else bool(runs_mode)
        return render_table(
            items,
            drift,
            show_all=show_all,
            term=term,
            long=long,
            details=details,
            repo_root=repo_root,
            order_by=order_by,
            legend=True if legend is None else legend,
            id_map=id_map,
            runs_mode=eff_runs,
            run_map=run_map,
            directly_named=directly_named,
            columns=columns,
            review_contexts=review_contexts,
            peers=peers,
            public=public,
            known_paths=known_paths,
        )
    runs_mode = bool(runs_mode)
    if legend is None:
        legend = colored
    federated = (peers is not None) or any(it.project is not None for it in items)
    eff_known = _collect_public_known_paths(repo_root, known_paths) if public else ()

    direct_set = set(directly_named) if directly_named else set()
    eff_review_contexts: Optional[Mapping[Any, Dict[str, Any]]] = None
    if details:
        if review_contexts is not None:
            eff_review_contexts = review_contexts
        else:
            visible_for_ctx = [
                it
                for it in items
                if _is_item_visible(it, show_all=show_all, directly_named=direct_set)
            ]
            eff_review_contexts = _collect_review_contexts(
                visible_for_ctx, repo_root=repo_root, federated=federated
            )
    lines: List[str] = []
    # Match `render_json`'s `valid` and `core.drift_exit_code`: advisory `info` drift (such as
    # `attention.lane-superseded`) must NOT mark the human board `VIEW INVALID`.
    blocking_drift = [d for d in drift if d.severity != "info"]
    if blocking_drift:
        lines.append(
            "VIEW INVALID: contract violations must be resolved before this board is authoritative."
        )
        for d in blocking_drift:
            loc = _scrub_public_text(d.location, eff_known) if public else d.location
            det = _scrub_public_text(d.detail, eff_known) if public else d.detail
            lines.append(f"  ! {loc}: {d.rule}: {det}")
        lines.append("")

    peer_hdr = _format_unavailable_peers_header(
        peers, term=term, colored=colored, public=public, known_paths=eff_known
    )
    if peer_hdr:
        lines.append(peer_hdr)

    if is_explicit_order(order_by):
        # Under an explicit order, emit ONE globally-ordered list instead of class-partitioned sections.
        # Items were already sorted upstream by cmd_attention; do not re-sort here.
        # Preserve the done/parked suppression unless show_all is True or the item was directly named.
        visible = [
            it
            for it in items
            if _is_item_visible(it, show_all=show_all, directly_named=direct_set)
        ]

        for it in visible:
            run_st = _item_run_status(it, run_map) if runs_mode else None
            lines.append(
                _render_item_row(
                    it,
                    it.attention_class,
                    term,
                    colored,
                    long,
                    details=details,
                    gate_in_header=False,
                    runs_mode=runs_mode,
                    run_state=run_st,
                    review_context=_lookup_review_context(eff_review_contexts, it),
                    federated=federated,
                    public=public,
                    known_paths=eff_known,
                )
            )
        if legend and any(it.gate_discharged for it in visible):
            lines.append(_DISCHARGED_GATE_LEGEND)
        rendered_ord = "\n".join(lines).rstrip("\n") + "\n" if lines else ""
        return (
            (_scrub_public_text(rendered_ord, eff_known) or "")
            if public
            else rendered_ord
        )

    by_class: Dict[str, List[Item]] = {}
    for it in items:
        by_class.setdefault(it.attention_class, []).append(it)
    visible_board_items: List[Item] = []
    for cls in A.ATTENTION_CLASS_ORDER:
        group = by_class.get(cls, [])
        if not group:
            continue

        # Section header. In the colored human view, fold a shared gate artifact into the
        # header (e.g. "blocked (2) in TODO.md") instead of repeating it on every line.
        header_extra = ""
        shared_gate = ""
        if colored and cls == A.BLOCKED:
            shared_gate = _shared_gate_ref(group, long=long)
            if shared_gate:
                header_extra = f" in {shared_gate}"

        if cls in (A.DONE, A.PARKED) and not show_all:
            direct_group = [it for it in group if it.path in direct_set]
            hidden_in_cls = len(group) - len(direct_group)
            if direct_group:
                lines.append(f"## {cls} ({len(direct_group)})")
                for it in direct_group:
                    visible_board_items.append(it)
                    run_st = _item_run_status(it, run_map) if runs_mode else None
                    lines.append(
                        _render_item_row(
                            it,
                            cls,
                            term,
                            colored,
                            long,
                            details=details,
                            gate_in_header=False,
                            runs_mode=runs_mode,
                            run_state=run_st,
                            review_context=_lookup_review_context(
                                eff_review_contexts, it
                            ),
                            federated=federated,
                            public=public,
                            known_paths=eff_known,
                        )
                    )
            if hidden_in_cls > 0 and not colored:
                lines.append(f"## {cls} ({hidden_in_cls}) [hidden; use --all]")
            continue

        # awdoctorfix Order 02: the colored default view shows a compact identity stem per item
        # (tree-independent), so no directory prefix is folded into the header. `--long` restores
        # full paths (rendered per-item below); either way the header carries no path prefix.
        header_title = f"{cls} ({len(group)}){header_extra}"
        if colored:
            code = _CLASS_COLOR_256.get(cls, 244)
            lines.append(term.color256(header_title, code, bold=True))
        else:
            lines.append(f"## {header_title}")

        for it in group:
            visible_board_items.append(it)
            run_st = _item_run_status(it, run_map) if runs_mode else None
            lines.append(
                _render_item_row(
                    it,
                    cls,
                    term,
                    colored,
                    long,
                    details=details,
                    gate_in_header=bool(shared_gate),
                    runs_mode=runs_mode,
                    run_state=run_st,
                    review_context=_lookup_review_context(eff_review_contexts, it),
                    federated=federated,
                    public=public,
                    known_paths=eff_known,
                )
            )
    if colored and legend:
        lines.append(
            "legend: ! stale(>30d)  ? unknown-age  # blocked-by-gate  > release-blocker  [priority]  [stale-review] review may be stale (aw show stale-reviews)"
        )
    if legend and any(it.gate_discharged for it in visible_board_items):
        lines.append(_DISCHARGED_GATE_LEGEND)
    rendered_board = "\n".join(lines).rstrip("\n") + "\n" if lines else ""
    return (
        (_scrub_public_text(rendered_board, eff_known) or "")
        if public
        else rendered_board
    )


# --------------------------------------------------------------------------------------
# CLI entrypoint
# --------------------------------------------------------------------------------------


def prune_drift_to_selection(
    drift: List[core.Drift],
    items: Sequence[Item],
    repo_root: Path,
    selected_trees: Optional[set[str]] = None,
) -> List[core.Drift]:
    """Narrow ``drift`` alongside a narrowed ``items`` set WITHOUT dropping a contract violation.

    THE ONE PRUNE, called from every filter site (attcor `83tuz-din21` E-01). Three byte-identical copies
    of this five-line prune existed inline (the `--types` site, the selector site, and the combined
    status/priority/blocking/readiness/open-questions/run-status site); fixing one left two live, so
    the logic is defined once here.

    WHY A PLAIN `location in selected_item_paths` TEST IS WRONG, which is the bug this replaces. A
    file that FAILS TO PARSE yields drift and NO item: `_plans_record` returns ``(None, drift)`` and
    `scan` does ``if rec is None: continue`` AFTER extending drift. Its violation therefore matched
    no surviving item path and was silently DELETED by every narrowing, so `aw attention --check`
    exited 0 on a genuine violation under `-t plans`, under a selector, and under a status filter.
    That contradicts the spec's normative fail-closed rule (Section 8.6: `--check` "never silently
    skips a malformed included artifact").

    THE RETENTION RULE is by SELECTED TREE, not "retain everything". A drift record whose location
    lies under a tree the caller selected is retained even when it produced no item; drift from an
    unselected tree is still pruned, and a NON-PATH location (a stranded lane's git BRANCH) is still
    pruned under an explicit narrowing, preserving the deliberate suppression the lane join relies
    on. Retaining all drift unconditionally would resurrect stranded-lane rows under `--types`,
    contradicting spec F3a's normative exclusions.

    ``selected_trees`` is the ACTIVE `--types` filter, or ``None`` meaning EVERY TRACKED TREE. It is
    deliberately NOT derived from the surviving items' trees: a tree whose only offending file fails
    to parse contributes no item, so keying on the items would delete precisely the violation this
    function exists to keep. A selector or status narrowing states nothing about types, so under it
    every tracked tree stays selected and only the non-path (lane) locations are pruned.
    """

    if not drift:
        return drift

    repo_root_res: Optional[Path] = None
    records_root_res: Optional[Path] = None
    roots_resolved = False

    def _norm_path(raw: str) -> str:
        nonlocal repo_root_res, records_root_res, roots_resolved
        norm = _normalize_rel_posix(raw)
        if not _needs_root_resolution(norm):
            return norm
        if not roots_resolved:
            roots_resolved = True
            with contextlib.suppress(OSError):
                repo_root_res = Path(repo_root).resolve()
            records_root_res = _resolve_records_root_for_path_norm(repo_root)
        if repo_root_res is None:
            return norm
        return _canonical_rel_posix_for_path(
            raw, repo_root, repo_root_res, records_root_res=records_root_res
        )

    selected_paths = {_norm_path(it.path) for it in items}
    trees = (
        set(selected_trees)
        if selected_trees
        else {pol.name for pol in A.TREE_POLICY if pol.tracked}
    )
    tree_roots: List[str] = []
    for pol in A.TREE_POLICY:
        if pol.name in trees:
            root = pol.root.replace("\\", "/").rstrip("/")
            tree_roots.append(root + "/")
            # The `.aw/` layout root for the same policy key: TREE_POLICY still spells the legacy
            # `.agents/` roots, and `_classify_tree` maps `.aw/records/<type>` onto them (re-inserting
            # the `docs/` grouping for the doc family). Derive both spellings so a modern-layout
            # location is recognized by the same membership test.
            legacy_prefix = ".agents/docs/"
            if root.startswith(legacy_prefix):
                tail = root[len(legacy_prefix) :]
                # `prompts` is the legacy key for the renamed `prompt-library` tree.
                modern = "prompt-library" if tail == "prompts" else tail
                tree_roots.append(f".aw/records/{modern}/")
            elif root.startswith(".agents/"):
                tree_roots.append(".aw/records/" + root[len(".agents/") :] + "/")

    def _strip_peer_prefix(loc: str) -> str:
        if (
            ":" in loc
            and not loc.startswith(("/", "."))
            and not (len(loc) >= 2 and loc[1] == ":")
        ):
            _peer, rest = loc.split(":", 1)
            if rest.startswith((".aw/", ".agents/")):
                return rest
        return loc

    def _keep(d: core.Drift) -> bool:
        loc_norm = _norm_path(str(d.location))
        if loc_norm in selected_paths:
            return True
        stripped = _strip_peer_prefix(loc_norm)
        if stripped in selected_paths:
            return True
        # RETAINED: a violation from a SELECTED TREE whose file produced no item (unparseable,
        # missing status, unreadable). This is the fail-closed half.
        return any(stripped.startswith(r) for r in tree_roots)

    return [d for d in drift if _keep(d)]


def _ensure_selector_batch(
    repo_root: Path,
    tokens: Sequence[str],
    resolved: Optional[_sel.BatchSelectorResolution],
) -> _sel.BatchSelectorResolution:
    """Return ``resolved`` when it covers every token in ``tokens``, else resolve once."""
    if resolved is not None and all(tok in resolved.by_token for tok in tokens):
        return resolved
    return _sel.resolve_tokens_across_types(repo_root, _SELECTOR_RECORD_TYPES, tokens)


def _normalize_item_path_with_cache(
    raw_path: str,
    repo_root: Path,
    root_state: List[Any],
) -> str:
    """Normalize ``raw_path`` lexically, resolving ``repo_root`` at most once if needed."""
    norm = _normalize_rel_posix(raw_path)
    if not _needs_root_resolution(norm):
        return norm
    if not root_state[0]:
        root_state[0] = True
        with contextlib.suppress(OSError):
            root_state[1] = Path(repo_root).resolve()
        root_state[2] = _resolve_records_root_for_path_norm(repo_root)
    if root_state[1] is None:
        return norm
    return _canonical_rel_posix_for_path(
        raw_path, repo_root, root_state[1], records_root_res=root_state[2]
    )


def filter_items_by_selectors(
    items: List[Item],
    selectors_list: Sequence[str],
    repo_root: Path,
    *,
    resolved: Optional[_sel.BatchSelectorResolution] = None,
) -> List[Item]:
    """Filter scanned attention items by one or more selector tokens (id6, setid, path, tree, status, etc.).

    Accepts an optional keyword-only ``resolved`` batch from
    :func:`selectors.resolve_tokens_across_types` so callers can share one selector resolution pass
    across match-fact classification and item filtering without per-item ``Path.resolve()`` calls.
    """
    tokens = [str(t).strip() for t in selectors_list if str(t).strip()]
    if not tokens:
        return items

    batch = _ensure_selector_batch(repo_root, tokens, resolved)
    matched_rel_paths: set[str] = set()
    for tok in tokens:
        tok_res = batch.by_token.get(tok)
        if tok_res is not None:
            matched_rel_paths.update(tok_res.rel_paths)

    token_lowers = [tok.lower() for tok in tokens]
    root_state: List[Any] = [False, None, None]

    # Also resolve explicit path tokens (including external companion/home paths and
    # logical `.aw/records/...` paths) to their canonical logical form so selector
    # filtering matches items whose `it.path` is logical `.aw/records/...`.
    for tok in tokens:
        if "/" in tok or "\\" in tok:
            try:
                if not root_state[0]:
                    root_state[0] = True
                    with contextlib.suppress(OSError):
                        root_state[1] = Path(repo_root).resolve()
                    root_state[2] = _resolve_records_root_for_path_norm(repo_root)
                phys = resolve_logical_record_path(
                    repo_root, tok, records_root=root_state[2]
                )
                if phys.exists() and root_state[1] is not None:
                    canon_tok = _canonical_rel_posix_for_path(
                        phys,
                        repo_root,
                        root_state[1],
                        records_root_res=root_state[2],
                    )
                    if canon_tok:
                        matched_rel_paths.add(canon_tok)
            except (OSError, ValueError):
                pass

    filtered: List[Item] = []
    if len(token_lowers) == 1:
        tok_lower = token_lowers[0]
        for it in items:
            raw_p = it.path
            if raw_p in matched_rel_paths:
                filtered.append(it)
                continue
            if (
                "\\" in raw_p
                or "//" in raw_p
                or "/." in raw_p
                or raw_p.startswith(("/", "./", "../"))
                or (len(raw_p) >= 2 and raw_p[1] == ":")
            ):
                if (
                    _normalize_item_path_with_cache(raw_p, repo_root, root_state)
                    in matched_rel_paths
                ):
                    filtered.append(it)
                    continue
            if (
                (it.id and it.id.lower() == tok_lower)
                or (
                    it.project
                    and it.id
                    and f"{it.project}/{it.id}".lower() == tok_lower
                )
                or (it.tree and it.tree.lower() == tok_lower)
                or (it.attention_class and it.attention_class.lower() == tok_lower)
                or (it.native_status and it.native_status.lower() == tok_lower)
                or (it.priority and it.priority.lower() == tok_lower)
                or tok_lower in raw_p.lower()
            ):
                filtered.append(it)
        return filtered

    for it in items:
        it_norm = _normalize_item_path_with_cache(it.path, repo_root, root_state)
        matches = it_norm in matched_rel_paths
        if not matches:
            id_low = it.id.lower() if it.id else ""
            qual_low = f"{it.project}/{it.id}".lower() if (it.project and it.id) else ""
            tree_low = it.tree.lower() if it.tree else ""
            cls_low = it.attention_class.lower() if it.attention_class else ""
            status_low = it.native_status.lower() if it.native_status else ""
            prio_low = it.priority.lower() if it.priority else ""
            path_low = it.path.lower()
            for tok_lower in token_lowers:
                if (
                    id_low == tok_lower
                    or (qual_low and qual_low == tok_lower)
                    or tree_low == tok_lower
                    or cls_low == tok_lower
                    or status_low == tok_lower
                    or prio_low == tok_lower
                    or tok_lower in path_low
                ):
                    matches = True
                    break
        if matches:
            filtered.append(it)
    return filtered


@functools.lru_cache(maxsize=1)
def selector_vocabulary() -> frozenset:
    """The set of selector tokens that are a STANDING QUESTION about repository state.

    attsel `63pem-zir15` E-08. A token in this set legitimately matches nothing (a repository may simply
    contain no `reusable` plan and no `releases` record), so a zero-match on it is a SUCCESSFUL answer
    and is exempt from the `EXIT_UNRESOLVED_SELECTOR` refusal. A token OUTSIDE it that matches nothing
    is an assertion that a named artifact exists, which is a refusal.

    THE DISTINCTION IS NOT INVENTED HERE. Spec `76hik-sih74` Section 2.4a already draws it, for exactly this
    reason: an empty status-selector result "is a success, not an error ... because `reviews` is a
    standing question about repository state rather than an assertion that a named item exists. A
    misspelled id6 still exits 2; only the status selectors are exempt."

    DERIVED FROM THE CONTRACT SYMBOLS, NEVER A LITERAL LIST, which is the whole point: a tree, class,
    status or priority added to `attention_contract` (or to `backlog.PRIORITIES`) later joins this
    vocabulary automatically and so cannot silently become an "error" for an operator who asked a
    perfectly reasonable question about it.

    TWO SOURCES ARE INCLUDED THAT `TRACKED_TREES` AND `CLASS_MAPS` ALONE WOULD MISS, and each was
    found by MEASURING rather than by reading the enums, so neither is a guess:

    * TYPE NAMES THIS VERB ACCEPTS BUT DOES NOT SCAN. `TYPE_ALIASES` accepts `roadmaps`,
      `walkthroughs`, `prompts`, `comms` and `actions`, while `TRACKED_TREES` is five trees and the
      live scan yields four. So `aw att roadmaps` is a type question the CLI invites and the scanner
      can never answer with an item, and refusing it would call the operator wrong for using a name
      the verb's own `-t` flag documents. (The deeper gap - that `releases` records and every
      `roadmaps`/`walkthroughs` file are invisible to the view at all - is owned by approved plan
      `23nez-zab52`, which declares `attention_contract.py`; this function deliberately does NOT edit that
      file and only stops those tokens being reported as typos.)
    * RUN-STATUS WORDS. `abandoned` reaches this verb through `--active-state`/`-as`, whose alias
      table is `_RUN_STATUS_ALIASES` and whose canonical values `matches_run_status` consumes. Asking
      "what is abandoned?" and hearing "nothing" is a successful answer, exactly like asking about an
      empty tree, so these join the vocabulary too. Sourced from the alias table and the `lanes`
      `CLASS_MAPS` fragment, never typed out here.
    """
    from agent_workflows import backlog as backlog_mod

    vocab: set = set()
    # Tree names (`-t`-style tokens used positionally): `specs`, `plans`, `research`, ...
    vocab |= {str(t).lower() for t in A.TRACKED_TREES}
    # Every type name the CLI accepts, INCLUDING the ones the scanner does not (see the docstring).
    vocab |= {str(k).lower() for k in TYPE_ALIASES}
    vocab |= {str(v).lower() for v in TYPE_ALIASES.values()}
    # Cross-tree attention classes: `ready`, `active`, `blocked`, `done`, `parked`.
    vocab |= {str(c).lower() for c in A.ATTENTION_CLASSES}
    # Every per-tree NATIVE status enum, read from the mapping that defines them.
    for _tree, class_map in A.CLASS_MAPS.items():
        vocab |= {str(s).lower() for s in class_map.keys()}
    # Priorities, whose owner is the backlog module.
    vocab |= {str(p).lower() for p in backlog_mod.PRIORITIES}
    # Run-status words, from the alias table this module already owns.
    vocab |= {str(k).lower() for k in _RUN_STATUS_ALIASES}
    vocab |= {str(v).lower() for v in _RUN_STATUS_ALIASES.values()}
    # The run-status words the runner writes that are not aliases (`abandoned` is the measured case).
    try:
        from agent_workflows import run_viewer as _run_viewer

        vocab.add(str(_run_viewer.ABANDONED).lower().rstrip("?"))
    except Exception:
        # A missing optional symbol must never make a legitimate question into an error, so the only
        # failure mode here is that ONE token loses its exemption, never a crash.
        pass
    return frozenset(vocab)


class ExcludedTreeMatch(NamedTuple):
    """An artifact in a deliberately excluded records tree matched by a selector token (65nud-kon22 E-02)."""

    token: str
    path: str  # repo-relative POSIX path
    policy: A.TreePolicy

    @property
    def name(self) -> str:
        return self.policy.name

    @property
    def reason(self) -> str:
        return self.policy.reason


def resolve_excluded_tree_matches(
    token: str,
    repo_root: Path,
    *,
    resolved: Optional[_sel.BatchSelectorResolution] = None,
) -> List[ExcludedTreeMatch]:
    """Pure helper answering does this token resolve to an artifact under an EXCLUDED TreePolicy.

    treegap `65nud-kon22` E-02.

    DERIVES TYPES FROM TREE_POLICY, NOT A HARD-CODED TUPLE (F-15, PR-04).
    Reuses ``resolved`` from :func:`selectors.resolve_tokens_across_types` for covered trees and
    only invokes :func:`selectors.resolve_selectors` for non-indexed trees (such as ``comms``,
    ``docs-prompts``, and ``reviews``). If the token resolves to an artifact in a TRACKED tree,
    returns empty (the attention view already shows it).
    """
    tok = (token or "").strip()
    if not tok:
        return []

    batch = resolved
    if batch is None or tok not in batch.by_token:
        indexed_policy_types = tuple(
            dict.fromkeys(
                pol.name
                for pol in A.TREE_POLICY
                if pol.name in _sel._META_TYPE_FOR_RECORD
            )
        )
        batch = _sel.resolve_tokens_across_types(repo_root, indexed_policy_types, [tok])

    tok_res = batch.by_token.get(tok)
    covered_types = set(batch.record_types)

    # If the token resolves in any tracked tree, it is an artifact the view already shows;
    # do not treat it as an excluded-tree artifact.
    for pol in A.TREE_POLICY:
        if not pol.tracked:
            continue
        if pol.name in covered_types:
            if tok_res is not None and tok_res.rel_paths_by_type.get(pol.name):
                return []
        else:
            try:
                if _sel.resolve_selectors(repo_root, pol.name, [tok]):
                    return []
            except Exception:
                pass

    matches: List[ExcludedTreeMatch] = []
    seen: set = set()
    for pol in A.TREE_POLICY:
        if pol.tracked:
            continue
        if pol.name in covered_types:
            rel_paths = (
                list(tok_res.rel_paths_by_type.get(pol.name, ()))
                if tok_res is not None
                else []
            )
        else:
            try:
                paths = _sel.resolve_selectors(repo_root, pol.name, [tok])
            except Exception:
                continue
            rel_paths = [_rel_posix(repo_root, p) for p in paths]
        for rel in rel_paths:
            cpol = _classify_tree(rel)
            if cpol is not None and not cpol.tracked and (rel, cpol.name) not in seen:
                seen.add((rel, cpol.name))
                matches.append(ExcludedTreeMatch(token=tok, path=rel, policy=cpol))
    return matches


def resolve_excluded_tree_policy(token: str, repo_root: Path) -> List[A.TreePolicy]:
    """Pure helper answering does this token resolve to an artifact under an EXCLUDED TreePolicy.

    treegap `65nud-kon22` E-02. Returns the matching TreePolicy objects (name + reason) or empty.
    """
    return [m.policy for m in resolve_excluded_tree_matches(token, repo_root)]


class SelectorMatchFacts(NamedTuple):
    """Per-token answers to "did this selector match anything, and is it even a valid selector?".

    attsel `63pem-zir15` E-03 / treegap `65nud-kon22` E-03. Three facts are kept SEPARATE because they are
    different messages and conflating them would trade one ambiguity for another (F3):

    * ``unmatched`` - the token is a well-formed selector that matched NO artifact in the unfiltered
      scan. This is the typo case.
    * ``invalid``  - resolving the token RAISED for every record type. `filter_items_by_selectors`
      swallows that in a bare `except Exception: pass`, so today a malformed selector is as silent as
      a merely-absent one. A token here is also in ``unmatched`` when it matched nothing, because a
      malformed token that somehow matched by path substring is still a match.
    * ``excluded_tree`` - the token resolved to an artifact in an excluded records tree (E-03).
    """

    matched: Tuple[str, ...]
    unmatched: Tuple[str, ...]
    invalid: Tuple[str, ...]
    vocabulary: Tuple[str, ...]
    excluded_tree: Tuple[ExcludedTreeMatch, ...] = ()

    @property
    def refusable(self) -> Tuple[str, ...]:
        """The unmatched tokens that are NOT a standing vocabulary question or an excluded-tree artifact."""
        vocab = set(self.vocabulary)
        excluded_tokens = {m.token.lower() for m in self.excluded_tree}
        return tuple(
            t
            for t in self.unmatched
            if t.lower() not in vocab and t.lower() not in excluded_tokens
        )


def selector_match_facts(
    items: List[Item],
    selectors_list: Sequence[str],
    repo_root: Path,
    drift: Optional[Sequence[core.Drift]] = None,
    *,
    resolved: Optional[_sel.BatchSelectorResolution] = None,
) -> SelectorMatchFacts:
    """Answer, PER TOKEN, whether it matched at least one artifact in the ``items`` given.

    attsel `63pem-zir15` E-03.

    THE CALLER MUST PASS THE UNFILTERED SCAN, and this is the single most important property of this
    function. `run()` applies `--type` BEFORE the selector filter, so a token matching a backlog
    artifact under `-t plans` reaches the selector filter with its artifact already gone: a match fact
    computed from what the filter RECEIVED would report that token as a typo (measured at review: the
    same filter matches `13kew-diq64` over the full 1063-item scan and 0 items over the `-t plans` 661-item
    scan). Reporting a FALSE no-match is a worse defect than the silence this fix removes, so the fact
    is pinned to the scan before any filter narrowed it.

    IT KEYS ON "MATCHED", NOT ON "RESOLVED" (F4). `filter_items_by_selectors`' last rung is a SUBSTRING
    test on `it.path`, so a token can legitimately match an artifact without resolving as any
    identifier; a no-match report keyed on the resolver alone would fire on every substring query. This
    function therefore re-uses the SAME matcher the view itself uses, one token at a time, so the two
    can never disagree about what a match is.

    A MALFORMED ARTIFACT YIELDS DRIFT AND NO ITEM, so ``drift`` must be passed or a token naming a real
    but unparseable file is reported as a typo. FOUND BY THIS PLAN'S OWN E-06 TEST rather than
    predicted: a plan carrying no `Status:` produces one `attention.missing-status` violation and ZERO
    items, so `aw att <its-id6>` saw an empty match set and refused, telling the operator their id6 does
    not exist when the file is sitting in `pending/` and is precisely what they need to go fix. That is
    the F4 false-no-match class arriving by a third route, and it is the worst instance of it, because
    the one artifact you most need to find is the broken one. A token matching a drift LOCATION
    therefore counts as MATCHED.

    Accepts an optional keyword-only ``resolved`` batch from
    :func:`selectors.resolve_tokens_across_types` so callers can share a single selector resolution
    pass across match-fact classification, excluded-tree lookup, and item filtering.
    """
    tokens = [str(t).strip() for t in selectors_list if str(t).strip()]
    matched: List[str] = []
    unmatched: List[str] = []
    invalid: List[str] = []
    excluded_matches: List[ExcludedTreeMatch] = []

    if not tokens:
        return SelectorMatchFacts(
            matched=(),
            unmatched=(),
            invalid=(),
            vocabulary=tuple(sorted(selector_vocabulary())),
            excluded_tree=(),
        )

    batch = _ensure_selector_batch(repo_root, tokens, resolved)

    # Precompute normalized item matching fields once only for multi-token calls; single-token
    # calls stream and short-circuit on the first match with zero per-item Path.resolve() calls.
    root_state: List[Any] = [False, None, None]
    item_fields: Optional[List[Tuple[str, str, str, str, str, str, str, str]]] = None
    if len(tokens) > 1:
        item_fields = [
            (
                _normalize_item_path_with_cache(it.path, repo_root, root_state),
                it.id.lower() if it.id else "",
                f"{it.project}/{it.id}".lower() if (it.project and it.id) else "",
                it.tree.lower() if it.tree else "",
                it.attention_class.lower() if it.attention_class else "",
                it.native_status.lower() if it.native_status else "",
                it.priority.lower() if it.priority else "",
                it.path.lower(),
            )
            for it in items
        ]

    # The drift LOCATIONS, matched the same way the path-substring rung matches. An id6 embedded
    # in a filename is caught by the substring rung, which is what makes `aw att bad001` find a
    # plan too broken to have become an item.
    drift_locations_low = [str(d.location).lower() for d in (drift or [])]

    for tok in tokens:
        tok_res = batch.by_token.get(tok)
        tok_rel_paths = tok_res.rel_paths if tok_res is not None else frozenset()
        tok_lower = tok.lower()
        hit = False
        if item_fields is not None:
            for (
                it_norm,
                id_low,
                qual_low,
                tree_low,
                cls_low,
                status_low,
                prio_low,
                path_low,
            ) in item_fields:
                if (
                    it_norm in tok_rel_paths
                    or id_low == tok_lower
                    or (qual_low and qual_low == tok_lower)
                    or tree_low == tok_lower
                    or cls_low == tok_lower
                    or status_low == tok_lower
                    or prio_low == tok_lower
                    or tok_lower in path_low
                ):
                    hit = True
                    break
        else:
            for it in items:
                it_norm = _normalize_item_path_with_cache(
                    it.path, repo_root, root_state
                )
                if (
                    it_norm in tok_rel_paths
                    or (it.id and it.id.lower() == tok_lower)
                    or (
                        it.project
                        and it.id
                        and f"{it.project}/{it.id}".lower() == tok_lower
                    )
                    or (it.tree and it.tree.lower() == tok_lower)
                    or (it.attention_class and it.attention_class.lower() == tok_lower)
                    or (it.native_status and it.native_status.lower() == tok_lower)
                    or (it.priority and it.priority.lower() == tok_lower)
                    or tok_lower in it.path.lower()
                ):
                    hit = True
                    break
        if not hit and drift_locations_low:
            hit = any(tok_lower in loc for loc in drift_locations_low)
        if hit:
            matched.append(tok)
        else:
            unmatched.append(tok)
            # treegap `65nud-kon22` E-03: check if unmatched token resolves into an excluded records tree
            ex_matches = resolve_excluded_tree_matches(tok, repo_root, resolved=batch)
            if ex_matches:
                excluded_matches.extend(ex_matches)
        # Independently: did resolution raise for EVERY record type? Derived directly from the
        # single shared batch without repeating per-type resolve_selectors probes.
        if tok_res is not None and tok_res.all_raised:
            invalid.append(tok)

    return SelectorMatchFacts(
        matched=tuple(matched),
        unmatched=tuple(unmatched),
        invalid=tuple(invalid),
        vocabulary=tuple(sorted(selector_vocabulary())),
        excluded_tree=tuple(excluded_matches),
    )


def format_unresolved_selector_message(
    facts: SelectorMatchFacts, *, term: Optional[T.Term] = None
) -> str:
    """The human report for selector tokens that matched no artifact.

    attsel `63pem-zir15` E-04. REUSES `term.Term.format_empty_result`, the house empty-state primitive
    (`aw find` renders its own empty result with it), rather than inventing a second message shape the
    operator would have to learn. It renders the outcome line, an `Active filters:` block echoing the
    offending token(s), and a `Next` action.

    EACH UNMATCHED TOKEN IS NAMED INDIVIDUALLY, never collapsed into one message, because a
    multi-token invocation is exactly where a single typo hides.

    NO "DID YOU MEAN" GUESS. A wrong guess is worse than a clean negative and the operator knows what
    they typed; fuzzy matching is a separate feature with its own design question.
    """
    from agent_workflows import agent_schema as _agent_schema

    if term is None:
        term = T.Term(stream=sys.stderr, color=False)
    toks = [_agent_schema.redact_home_paths(t) for t in facts.refusable]
    noun = "selector" if len(toks) == 1 else "selectors"
    quoted = ", ".join(repr(t) for t in toks)
    summary = f"no artifact matched {noun} {quoted}"
    filters: List[Tuple[str, Any]] = [
        (f"unmatched {noun}", list(toks)),
        ("searched trees", ", ".join(sorted(str(t) for t in A.TRACKED_TREES))),
    ]
    if facts.matched:
        # Say which tokens DID match, so a mixed invocation reads as "these worked, that one did not".
        filters.append(
            (
                "matched selectors",
                [_agent_schema.redact_home_paths(t) for t in facts.matched],
            )
        )
    if facts.invalid:
        # F3: "this token is not a valid selector at all" is a DIFFERENT message from "this valid
        # token matched nothing", and reporting only the second would trade one ambiguity for another.
        filters.append(
            (
                "not a valid selector",
                [_agent_schema.redact_home_paths(t) for t in facts.invalid],
            )
        )
    return term.format_empty_result(
        summary,
        filters=filters,
        next_action=(
            "aw next",
            "show the whole board, then copy an id6 from it",
        ),
        status="fail",
    )


def unresolved_selector_agent_record(facts: SelectorMatchFacts) -> Dict[str, Any]:
    """The `aw.agent/v1` error record for selector tokens that matched no artifact.

    attsel `63pem-zir15` E-05/E-09.

    SHAPED ON THE SHIPPED PRECEDENT, not invented. `aw runs <bogus>` already refuses an unresolvable
    read-only target with `kind:error, outcome:cannot-run, exit:2, verified:false, complete:false,
    findings:N, unresolved_targets:[...]` (`run_viewer.emit_unresolvable_target_refusal`), and that
    shape validates today. Copying it means one convention across the two verbs rather than a third.

    WHY `verified:false` AND `complete:false` ARE THE HONEST VALUES, and this is the half that matters
    most for automation. The old record said `outcome:clean, verified:true, complete:true, findings:0`
    for a token that matched nothing, so a consumer recorded a typo as a CLEAN AUDIT. Both booleans
    were false in substance: nothing was verified, and the answer is not complete, it is ABSENT.

    BOTH FIELD NAMES ARE EMITTED (decision D2). `unresolved_selectors` is this verb's own noun (its
    CLI positional is `selectors`), and `unresolved_targets` carries the identical list so a consumer
    already written against the `aw runs` precedent reads it unchanged. One extra key removes the only
    way a consumer could be surprised.

    NO SCHEMA BUMP IS NEEDED OR MADE. `render_json`'s `SCHEMA_VERSION` payload is not involved at all,
    because this refusal is emitted BEFORE the surface branches and so a no-match invocation never
    reaches `render_json` (decision D6).
    """
    from agent_workflows import agent_schema as _agent_schema

    toks = [_agent_schema.redact_home_paths(t) for t in facts.refusable]
    noun = "selector" if len(toks) == 1 else "selectors"
    quoted = ", ".join(repr(t) for t in toks)
    error_msg = _agent_schema.redact_home_paths(
        f"no artifact matched {noun} {quoted}; searched the tracked record trees "
        + ", ".join(sorted(str(t) for t in A.TRACKED_TREES))
    )
    record: Dict[str, Any] = {
        "schema": _agent_schema.SCHEMA_VERSION,
        "kind": "error",
        "cmd": "attention",
        "outcome": "cannot-run",
        "exit": EXIT_UNRESOLVED_SELECTOR,
        "verified": False,
        "complete": False,
        "findings": len(toks),
        "unresolved_selectors": toks,
        # D2: the precedent's own field name, same list, for a consumer written against `aw runs`.
        "unresolved_targets": toks,
        "error": error_msg,
        "next": "aw next",
    }
    if facts.matched:
        record["matched_selectors"] = [
            _agent_schema.redact_home_paths(t) for t in facts.matched
        ]
    if facts.invalid:
        # F3: kept distinct from merely-unmatched, since they are different messages.
        record["invalid_selectors"] = [
            _agent_schema.redact_home_paths(t) for t in facts.invalid
        ]
    if facts.excluded_tree:
        record["excluded_selectors"] = [
            _agent_schema.redact_home_paths(m.token) for m in facts.excluded_tree
        ]
        record["excluded_tree_selectors"] = [
            _agent_schema.redact_home_paths(m.token) for m in facts.excluded_tree
        ]
    # Fail closed on our OWN record rather than trusting it by eye (the plan forbids asserting schema
    # validity without the validator).
    _agent_schema.assert_valid_agent_record(record)
    return record


def _emit_unresolved_selector_refusal(
    facts: SelectorMatchFacts, *, args, ctx, repo_root: Path
) -> int:
    """Emit the no-match refusal on whichever surface is active, and return its exit code.

    attsel `63pem-zir15` E-04/E-05/E-09/E-10. ONE function for all eight surfaces, because the defect it
    fixes was five surfaces having no report at all while two were thought to be the whole problem.

    THE CHANNEL IS PER SURFACE (decision D5), and the split is not cosmetic:

    * STDOUT for `--agent`, `--json`/`--format json` and `--check --agent`, because on those surfaces
      the record IS the payload and the consumer reads stdout.
    * STDERR for the human board, `--check`'s human path, and all three list modes. A list mode exists
      to be piped into another command, so a diagnostic on ITS stdout would corrupt the pipe; keeping
      stdout byte-identical there is a hard requirement, not a preference. This also matches the
      shipped `aw runs` refusal, which goes to stderr "so a refusal never lands in a report a caller
      is parsing on stdout".
    """
    public_mode = bool(getattr(args, "public", False))
    known_pub = _collect_public_known_paths(repo_root) if public_mode else ()
    if ctx.is_agent or ctx.is_json or getattr(args, "format", None) == "json":
        record = unresolved_selector_agent_record(facts)
        if public_mode:
            record = _scrub_public_value(record, known_pub)
        # `--json` (and `--format json`) pretty-print; `--agent` is one compact line. This mirrors how
        # `run_viewer.emit_unresolvable_target_refusal` chooses its indent.
        indent = 2 if (ctx.is_json or getattr(args, "format", None) == "json") else None
        sys.stdout.write(json.dumps(record, indent=indent, ensure_ascii=False) + "\n")
        return EXIT_UNRESOLVED_SELECTOR

    color = False if getattr(args, "no_color", False) else None
    term = T.Term(stream=sys.stderr, color=color)
    msg = format_unresolved_selector_message(facts, term=term)
    if public_mode:
        msg = _scrub_public_text(msg, known_pub) or msg
    sys.stderr.write(msg + "\n")
    return EXIT_UNRESOLVED_SELECTOR


def format_excluded_tree_message(
    facts: SelectorMatchFacts, *, term: Optional[T.Term] = None
) -> str:
    """The human report for selector tokens that resolved into an excluded records tree.

    treegap `65nud-kon22` E-04. Reuses `term.Term.format_empty_result`.
    """
    if term is None:
        term = T.Term(stream=sys.stderr, color=False)

    matches = facts.excluded_tree
    tokens = [m.token for m in matches]
    noun = "selector" if len(tokens) == 1 else "selectors"
    quoted = ", ".join(repr(t) for t in tokens)
    trees = ", ".join(sorted({m.policy.name for m in matches}))
    summary = f"artifact matched {noun} {quoted} in excluded tree {trees}"
    if len(matches) == 1:
        m = matches[0]
        filters: List[Tuple[str, Any]] = [
            ("excluded selector", m.token),
            ("resolved path", m.path),
            ("excluded tree", m.policy.name),
            ("exclusion reason", m.policy.reason),
        ]
    else:
        filters = []
        for m in matches:
            filters.append(("excluded selector", m.token))
            filters.append((f"resolved path ({m.token})", m.path))
            filters.append((f"excluded tree ({m.token})", m.policy.name))
            filters.append((f"exclusion reason ({m.token})", m.policy.reason))

    next_cmd = f"aw find {' '.join(tokens)}"
    return term.format_empty_result(
        summary,
        filters=filters,
        next_action=(
            next_cmd,
            "show the artifact directly",
        ),
        status="clean",
    )


def excluded_tree_agent_record(
    facts: SelectorMatchFacts, repo_root: Path
) -> Dict[str, Any]:
    """The `aw.agent/v1` result record for selector tokens that resolved into an excluded tree.

    treegap `65nud-kon22` E-04 (F-13, PR-02). Emits kind: "result" with outcome: "clean",
    verified: true, complete: true, exit: 0. Names excluded tokens in a dedicated field.
    """
    from agent_workflows import agent_schema as _agent_schema

    matches = facts.excluded_tree
    tokens = [m.token for m in matches]
    quoted = ", ".join(repr(t) for t in tokens)
    trees = ", ".join(sorted({m.policy.name for m in matches}))

    if len(matches) == 1:
        summary = f"artifact matched selector {quoted} in excluded tree {trees}"
    else:
        summary = f"artifacts matched selectors {quoted} in excluded trees: {trees}"

    record: Dict[str, Any] = {
        "schema": _agent_schema.SCHEMA_VERSION,
        "kind": "result",
        "cmd": "attention",
        "outcome": "clean",
        "exit": 0,
        "verified": True,
        "complete": True,
        "excluded_selectors": tokens,
        "excluded_tree_selectors": tokens,
        "excluded_artifacts": [
            {
                "selector": m.token,
                "path": m.path,
                "tree": m.policy.name,
                "reason": m.policy.reason,
            }
            for m in matches
        ],
        "summary": summary,
        "next": f"aw find {' '.join(tokens)}",
    }
    if facts.matched:
        record["matched_selectors"] = list(facts.matched)
    if facts.invalid:
        record["invalid_selectors"] = list(facts.invalid)

    _agent_schema.assert_valid_agent_record(record)
    return record


def _emit_excluded_tree_explanation(
    facts: SelectorMatchFacts, *, args, ctx, repo_root: Path
) -> None:
    """Emit the excluded-tree explanation on whichever surface is active.

    treegap `65nud-kon22` E-04. Channel split:
    - stdout for --agent, --json/--format json, and --check
    - stderr for human board and list modes
    """
    is_json = ctx.is_json or getattr(args, "format", None) == "json"
    is_agent = ctx.is_agent
    check = getattr(args, "check", False)

    if not facts.refusable and (is_agent or is_json):
        record = excluded_tree_agent_record(facts, repo_root=repo_root)
        indent = 2 if is_json else None
        sys.stdout.write(json.dumps(record, indent=indent, ensure_ascii=False) + "\n")
        return

    color = False if getattr(args, "no_color", False) else None
    stream = sys.stdout if (check and not facts.refusable) else sys.stderr
    term = T.Term(stream=stream, color=color)
    msg = format_excluded_tree_message(facts, term=term) + "\n"
    stream.write(msg)


def run(args) -> int:
    # Climb to the project root so `aw attention` works from any subdirectory; an explicit --dir is
    # honored verbatim (IPD awretrofit Order 06).
    from agent_workflows.project_context import (
        nonsurveyable_root_refusal,
        resolve_verb_repo_root,
    )
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Evidence,
        NextAction,
        select_output,
    )

    explicit_dir = getattr(args, "dir", None)
    repo_root = resolve_verb_repo_root(explicit_dir)
    check = getattr(args, "check", False)
    ctx = select_output(args)

    refusal = nonsurveyable_root_refusal(
        "attention", repo_root, explicit_dir=bool(explicit_dir)
    )
    if not refusal.may_proceed:
        # 65mih-bep41-01 (`29mos-rap94`) E-03: --check is valid only for a climb that found no project (nothing
        # to violate); an explicitly named non-project directory fails closed with cannot-run
        # (spec Section 8.1: could-not-run is exit 2 / fail closed; human 3).
        if check and not explicit_dir:
            # 70poz-fay53/80cuy-qiv10: one local carries the examined count to both surfaces.
            no_project_items = 0
            if ctx.is_agent or ctx.is_json:
                res = CommandResult(
                    command="attention",
                    status="clean",
                    exit_code=0,
                    summary="the view is valid",
                    evidence=[
                        Evidence(
                            key="attention",
                            value={"items": no_project_items, "drift": 0},
                            status="clean",
                        )
                    ],
                    data={"items": [], "drift": []},
                )
                return get_renderer(ctx).emit(res, ctx)
            sys.stdout.write(
                "aw attention --check: the view is valid. "
                f"{no_project_items} items checked, 0 violations.\n"
            )
            return 0
        public_early = bool(getattr(args, "public", False))
        refusal_known = (
            _collect_public_known_paths(
                repo_root, (str(explicit_dir),) if explicit_dir else ()
            )
            if public_early
            else ()
        )
        refusal_summary = refusal.summary
        refusal_human = refusal.human_message or ""
        refusal_next_cmd = (
            refusal.next_action_command if refusal.next_action is not None else None
        )
        if public_early:
            refusal_summary = (
                _scrub_public_text(refusal_summary, refusal_known) or refusal_summary
            )
            refusal_human = (
                _scrub_public_text(refusal_human, refusal_known) or refusal_human
            )
            if refusal_next_cmd is not None:
                refusal_next_cmd = (
                    _scrub_public_text(refusal_next_cmd, refusal_known)
                    or refusal_next_cmd
                )
        if ctx.is_agent or ctx.is_json:
            next_actions = (
                [
                    NextAction(
                        command=refusal_next_cmd or "",
                        description=refusal.next_action_description,
                    )
                ]
                if refusal.next_action is not None
                else []
            )
            res = CommandResult(
                command="attention",
                status="cannot-run",
                exit_code=2,
                summary=refusal_summary,
                next_actions=next_actions,
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write(refusal_human + "\n")
        return EXIT_CANNOT_RUN

    from agent_workflows import artifact_meta as _att_meta
    from agent_workflows import selectors as _att_sel

    try:
        selector_spec = _att_sel.parse_selector_namespace(args)
        raw_status = getattr(args, "status", None)
        raw_not_status = getattr(args, "not_status", None) or getattr(
            args, "status_not", None
        )
        validate_status_tokens(
            raw_status,
            flag="--status",
            trees=selector_spec.types,
            not_trees=selector_spec.not_types,
        )
        validate_status_tokens(
            raw_not_status,
            flag="--not-status",
            trees=selector_spec.types,
            not_trees=selector_spec.not_types,
        )
        parse_plan_kind_filters(getattr(args, "plan_kind", None), flag="--kind")
        parse_plan_kind_filters(getattr(args, "not_plan_kind", None), flag="--not-kind")
        _fed_projects = parse_federation_projects(getattr(args, "projects", None))
        _fed_mode = bool(getattr(args, "federation", False)) or (
            _fed_projects is not None
        )
        if bool(getattr(args, "check_peers", False)) and not _fed_mode:
            raise ValueError("--check-peers requires --federation or --projects")
    except ValueError as exc:
        msg = str(exc)
        if bool(getattr(args, "public", False)):
            msg = _scrub_public_text(msg, _collect_public_known_paths(repo_root)) or msg
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="attention",
                status="cannot-run",
                exit_code=2,
                summary=msg,
            )
            return get_renderer(ctx).emit(res, ctx)
        T.Term(stream=sys.stderr, color=False).status("fail", f"aw attention: {msg}")
        return EXIT_CANNOT_RUN

    type_filters = set(selector_spec.types)

    with (
        _att_meta.scan_once(),
        _att_meta.ephemeral_if_uninitialized(),
        _att_sel.scan_once(),
    ):
        return _run_with_scan_once(
            args, repo_root, check, ctx, type_filters, selector_spec=selector_spec
        )


def _resolve_dep_id_map(
    repo_root: Path,
    visible_items: Sequence[Item],
    base_map: Dict[str, Item],
    *,
    meta_ctx: Any,
    records_rel_prefix: str,
) -> Dict[str, Item]:
    """Resolve missing dependency ``id6`` targets via one lightweight SQLite lookup for colored Deps."""
    missing_ids: List[str] = []
    seen_missing: set = set()
    for it in visible_items:
        for dep in _extract_dependency_id6s(it):
            if dep not in base_map and dep not in seen_missing:
                seen_missing.add(dep)
                missing_ids.append(dep)
    if not missing_ids:
        return base_map

    from agent_workflows import artifact_meta as _meta

    out = dict(base_map)
    try:
        dep_qres = _meta.query(
            project_context=meta_ctx,
            id6s=missing_ids,
            include_fields=False,
        )
        for st in dep_qres:
            if not getattr(st, "id6", None) or not getattr(st, "path", None):
                continue
            rel = _stored_path_to_rel(st.path, records_rel_prefix)
            if not rel:
                continue
            pol = _classify_tree(rel)
            if pol is None or not pol.tracked:
                continue
            raw_st = (
                st.legacy_raw_status if st.legacy_raw_status is not None else st.status
            )
            if pol.name == "plans":
                ns = (
                    plans_mod.normalize_status(str(raw_st).strip().split()[0])
                    if (raw_st and str(raw_st).strip())
                    else "-"
                )
            elif pol.name == "prompts":
                disp = _prompt_disposition_from_rel(rel)
                ns = "executed" if disp == "done" else (disp or "-")
            elif pol.name == "research":
                if raw_st in (None, ""):
                    ns = ""
                else:
                    norm = research_contract.normalize_status(str(raw_st))
                    ns = (norm.value or str(raw_st)) if norm.ok else str(raw_st)
            else:
                ns = str(raw_st).strip() if raw_st else "-"
            try:
                ac = A.class_of(pol.name, ns) if ns and ns != "-" else A.BLOCKED
            except Exception:
                ac = A.BLOCKED
            out[st.id6] = Item(
                st.id6,
                rel,
                pol.name,
                ns,
                ac,
                None,
                None,
            )
    except Exception:
        pass
    return out


def _run_with_scan_once(
    args,
    repo_root,
    check,
    ctx,
    type_filters,
    *,
    selector_spec: Optional[_sel.SelectorSpec] = None,
) -> int:
    from agent_workflows import artifact_meta as _meta
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        Evidence,
        NextAction,
    )

    if selector_spec is None:
        try:
            selector_spec = _sel.parse_selector_namespace(args)
            raw_status = getattr(args, "status", None)
            raw_not_status = getattr(args, "not_status", None) or getattr(
                args, "status_not", None
            )
            validate_status_tokens(
                raw_status,
                flag="--status",
                trees=selector_spec.types,
                not_trees=selector_spec.not_types,
            )
            validate_status_tokens(
                raw_not_status,
                flag="--not-status",
                trees=selector_spec.types,
                not_trees=selector_spec.not_types,
            )
        except ValueError as exc:
            msg = str(exc)
            if bool(getattr(args, "public", False)):
                msg = (
                    _scrub_public_text(msg, _collect_public_known_paths(repo_root))
                    or msg
                )
            if ctx.is_agent or ctx.is_json:
                res = CommandResult(
                    command="attention",
                    status="cannot-run",
                    exit_code=2,
                    summary=msg,
                )
                return get_renderer(ctx).emit(res, ctx)
            T.Term(stream=sys.stderr, color=False).status(
                "fail", f"aw attention: {msg}"
            )
            return EXIT_CANNOT_RUN
    order_by = getattr(args, "order_by", None) or A.ORDER_CLASS
    order_notices: List[str] = []
    type_filters = set(selector_spec.types)
    selectors_arg = getattr(args, "selectors", None) or []

    try:
        kind_filters = parse_plan_kind_filters(
            getattr(args, "plan_kind", None), flag="--kind"
        )
        not_kind_filters = parse_plan_kind_filters(
            getattr(args, "not_plan_kind", None), flag="--not-kind"
        )
        projects_filter = parse_federation_projects(getattr(args, "projects", None))
        federation_flag = bool(getattr(args, "federation", False))
        check_peers = bool(getattr(args, "check_peers", False))
        public_mode = bool(getattr(args, "public", False))
        federated_mode = federation_flag or (projects_filter is not None)
        if check_peers and not federated_mode:
            raise ValueError("--check-peers requires --federation or --projects")
    except ValueError as exc:
        msg = str(exc)
        if bool(getattr(args, "public", False)):
            msg = _scrub_public_text(msg, _collect_public_known_paths(repo_root)) or msg
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="attention",
                status="cannot-run",
                exit_code=2,
                summary=msg,
            )
            return get_renderer(ctx).emit(res, ctx)
        T.Term(stream=sys.stderr, color=False).status("fail", f"aw attention: {msg}")
        return EXIT_CANNOT_RUN

    try:
        selected_columns = parse_table_columns(
            getattr(args, "columns", None),
            long=bool(getattr(args, "long", False)),
        )
    except ValueError as exc:
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="attention",
                status="cannot-run",
                exit_code=2,
                summary=str(exc),
                verified=False,
                complete=False,
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write(f"error: {exc}\n")
        return 2

    meta_ctx = _meta.legacy_context(repo_root)
    records_root = Path(meta_ctx.logical_roots["records"])
    fmt_early = getattr(args, "format", None)
    is_unfiltered_full_json_audit = bool(
        not selectors_arg
        and selector_spec.is_empty
        and not kind_filters
        and not not_kind_filters
        and getattr(args, "all", False)
        and (fmt_early == "json" or ctx.is_json)
    )
    use_db_first = (
        (not federated_mode)
        and (not check)
        and (not is_unfiltered_full_json_audit)
        and (scan is _ORIGINAL_SCAN)
        and _is_metadata_v2_repo(repo_root, records_root)
    )

    state_by_rel: Dict[str, Any] = {}
    resolved_selectors: Optional[_sel.BatchSelectorResolution] = None
    reclassified_research = False
    used_selector_pushdown = False
    rec_pfx_db = ""
    local_project: Optional[str] = None
    peers_list: Optional[List[A.PeerSummary]] = None
    known_paths: Tuple[str, ...] = (
        _collect_public_known_paths(repo_root) if public_mode else ()
    )

    try:
        if federated_mode:
            fed_res = scan_federation(
                repo_root,
                projects=projects_filter,
                type_filters=type_filters or None,
                check_peers=check_peers,
            )
            local_project = fed_res.local_project
            peers_list = list(fed_res.peers)
            known_paths = _collect_public_known_paths(repo_root, fed_res.known_paths)
            items = list(fed_res.items)
            drift = list(fed_res.drift)
            unnarrowed_items = list(items)
            unnarrowed_drift = list(drift)
            fact_items = unnarrowed_items
            fact_drift = unnarrowed_drift
        elif use_db_first:
            if selectors_arg:
                resolved_selectors = _sel.resolve_tokens_across_types(
                    repo_root, _SELECTOR_RECORD_TYPES, selectors_arg
                )
            vocab = selector_vocabulary() if selectors_arg else frozenset()
            tokens_clean = [str(t).strip() for t in selectors_arg if str(t).strip()]
            rec_pfx_db = _compute_records_rel_prefix(
                Path(repo_root).resolve(), records_root.resolve()
            )
            pfx_low = (rec_pfx_db + "/").lower() if rec_pfx_db else ""
            used_selector_pushdown = bool(
                tokens_clean
                and resolved_selectors is not None
                and resolved_selectors.used_sqlite
                and not any(
                    (t.lower() in vocab)
                    or (pfx_low and t.lower() in pfx_low)
                    or (t.lower() in ".agents/")
                    for t in tokens_clean
                )
            )
            has_non_vocab_selector = any(t.lower() not in vocab for t in tokens_clean)
            early_order_keys = [k.strip() for k in order_by.split(",") if k.strip()]
            early_terminal_tokens = _terminal_status_tokens()
            early_status_filters = set(selector_spec.statuses)
            early_active_flag = getattr(args, "active", False)
            early_not_active_flag = getattr(args, "not_active", False)
            if early_active_flag:
                early_run_status_filters = {"any"}
            elif early_not_active_flag:
                early_run_status_filters = {"-", "none", "no", "false"}
            else:
                early_raw_run_st = (
                    getattr(args, "run_status", None)
                    or getattr(args, "arcive_state", None)
                    or getattr(args, "active_state", None)
                )
                early_run_status_filters = parse_run_status_filters(early_raw_run_st)
            early_has_terminal_run_status = any(
                s in ("done", "failed", "completed", "executed", "any")
                for s in early_run_status_filters
            )
            early_need_terminal_fields = bool(
                getattr(args, "all", False)
                or ctx.is_agent
                or ctx.is_json
                or fmt_early == "json"
                or selector_spec.priorities
                or selector_spec.not_priorities
                or getattr(args, "blocking", None)
                or selector_spec.readiness
                or selector_spec.not_readiness
                or getattr(args, "open_questions", False)
                or bool(kind_filters or not_kind_filters)
                or any(s in early_terminal_tokens for s in early_status_filters)
                or early_has_terminal_run_status
                or any(
                    k in ("priority", "blocking", "readiness", "depth", "date")
                    for k in early_order_keys
                )
            )
            if type_filters and has_non_vocab_selector:
                fact_items, fact_drift, state_by_rel = _scan_db_first(
                    repo_root,
                    type_filters=None,
                    resolved_selectors=resolved_selectors,
                    selectors_arg=selectors_arg,
                    need_terminal_fields=early_need_terminal_fields,
                )
                items = [it for it in fact_items if it.tree in type_filters]
                drift = prune_drift_to_selection(
                    fact_drift, items, repo_root, selected_trees=type_filters
                )
            else:
                items, drift, state_by_rel = _scan_db_first(
                    repo_root,
                    type_filters=type_filters,
                    resolved_selectors=resolved_selectors,
                    selectors_arg=selectors_arg,
                    need_terminal_fields=early_need_terminal_fields,
                )
                fact_items = list(items)
                fact_drift = list(drift)
            unnarrowed_items = list(fact_items)
            unnarrowed_drift = list(fact_drift)
        else:
            items, drift = scan(repo_root, type_filters=type_filters)
            unnarrowed_items = list(items)
            unnarrowed_drift = list(drift)
            fact_items = unnarrowed_items
            fact_drift = unnarrowed_drift
    except ValueError as exc:
        err_msg = (
            _scrub_public_text(str(exc), known_paths) if public_mode else str(exc)
        ) or str(exc)
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="attention",
                status="cannot-run",
                exit_code=2,
                summary=err_msg,
            )
            return get_renderer(ctx).emit(res, ctx)
        T.Term(stream=sys.stderr, color=False).status(
            "fail", f"aw attention: {err_msg}"
        )
        return EXIT_CANNOT_RUN
    except (
        Exception
    ) as exc:  # a could-not-run condition (missing contract symbol, etc.)
        err_detail = (
            _scrub_public_text(str(exc), known_paths) if public_mode else str(exc)
        ) or str(exc)
        err_loc = (
            _scrub_public_text(str(repo_root), known_paths)
            if public_mode
            else str(repo_root)
        ) or "<redacted-path>"
        if ctx.is_agent or ctx.is_json:
            res = CommandResult(
                command="attention",
                status="cannot-run",
                exit_code=2,
                summary=f"could not run: {err_detail}",
                diagnostics=[
                    Diagnostic(
                        location=err_loc,
                        rule="attention.scan_error",
                        detail=err_detail,
                        severity="error",
                    )
                ],
            )
            return get_renderer(ctx).emit(res, ctx)
        sys.stderr.write(f"aw attention: could not run: {err_detail}\n")
        return 2

    all_items_by_id: Dict[Any, Item] = (
        {(it.project, it.id): it for it in unnarrowed_items if it.id}
        if federated_mode
        else {it.id: it for it in unnarrowed_items if it.id}
    )

    if not use_db_first and type_filters:
        items = [it for it in items if it.tree in type_filters]
        # attcor `83tuz-din21` E-01: prune through the ONE shared helper, which retains a violation from a
        # SELECTED TREE even when the offending file produced no item. `selected_trees` is the
        # REQUESTED filter, not the surviving items' trees: a tree whose every file fails to parse has
        # no surviving item, and keying on the items would delete exactly the violations that matter.
        drift = prune_drift_to_selection(
            drift, items, repo_root, selected_trees=type_filters
        )

    selector_facts: Optional[SelectorMatchFacts] = None
    if selectors_arg:
        if use_db_first:
            if any(
                str(tok).strip().lower() in A.ATTENTION_CLASSES for tok in selectors_arg
            ):
                items = _reclassify_stale_research(repo_root, items)
                fact_items = _reclassify_stale_research(repo_root, fact_items)
                reclassified_research = True
            selector_facts = selector_match_facts(
                fact_items,
                selectors_arg,
                repo_root,
                drift=fact_drift,
                resolved=resolved_selectors,
            )
            if selector_facts.refusable and used_selector_pushdown:
                all_tracked_types = tuple(_TREE_TO_META_TYPE.values())
                fb_qres = _meta.query(
                    project_context=meta_ctx,
                    types=all_tracked_types,
                    include_fields=False,
                    include_invalid=True,
                )
                refusable_lowers = [t.lower() for t in selector_facts.refusable]
                existing_ids = {it.id for it in fact_items if it.id}
                extra_ids: List[str] = []
                seen_extra: set = set()
                for st in fb_qres:
                    if (
                        getattr(st, "valid", 1) != 0
                        and st.type not in all_tracked_types
                    ):
                        continue
                    st_rel = (
                        _stored_path_to_rel(st.path, rec_pfx_db)
                        if getattr(st, "path", None)
                        else None
                    )
                    if st_rel and any(rl in st_rel.lower() for rl in refusable_lowers):
                        if (
                            st.id6
                            and st.id6 not in existing_ids
                            and st.id6 not in seen_extra
                        ):
                            seen_extra.add(st.id6)
                            extra_ids.append(st.id6)
                if extra_ids:
                    ex_items, ex_drift, ex_states = _scan_db_first(
                        repo_root,
                        type_filters=None,
                        extra_id6s=extra_ids,
                    )
                    state_by_rel.update(ex_states)
                    existing_paths_f = {it.path for it in fact_items}
                    fact_items.extend(
                        it for it in ex_items if it.path not in existing_paths_f
                    )
                    fact_drift.extend(ex_drift)
                    existing_paths_i = {it.path for it in items}
                    if type_filters:
                        items.extend(
                            it
                            for it in ex_items
                            if it.tree in type_filters
                            and it.path not in existing_paths_i
                        )
                        drift = prune_drift_to_selection(
                            drift + ex_drift,
                            items,
                            repo_root,
                            selected_trees=type_filters,
                        )
                    else:
                        items.extend(
                            it for it in ex_items if it.path not in existing_paths_i
                        )
                        drift.extend(ex_drift)
                    for it in ex_items:
                        if it.id and it.id not in all_items_by_id:
                            all_items_by_id[it.id] = it
                    selector_facts = selector_match_facts(
                        fact_items,
                        selectors_arg,
                        repo_root,
                        drift=fact_drift,
                        resolved=resolved_selectors,
                    )
        else:
            resolved_selectors = _sel.resolve_tokens_across_types(
                repo_root, _SELECTOR_RECORD_TYPES, selectors_arg
            )
            fact_items = unnarrowed_items
            fact_drift = unnarrowed_drift
            if type_filters:
                try:
                    if federated_mode:
                        _full_fed = scan_federation(
                            repo_root,
                            projects=projects_filter,
                            type_filters=None,
                            check_peers=check_peers,
                        )
                        fact_items, fact_drift = _full_fed.items, _full_fed.drift
                    else:
                        fact_items, fact_drift = scan(repo_root)
                except Exception:
                    # A scan that fails here must not break the view: fall back to the narrowed result,
                    # which can only ever UNDER-report a match. Under-reporting means the refusal does not
                    # fire, i.e. the pre-change behavior, never a false accusation.
                    fact_items, fact_drift = unnarrowed_items, unnarrowed_drift
            selector_facts = selector_match_facts(
                fact_items,
                selectors_arg,
                repo_root,
                drift=fact_drift,
                resolved=resolved_selectors,
            )
        items = filter_items_by_selectors(
            items, selectors_arg, repo_root, resolved=resolved_selectors
        )
        drift = prune_drift_to_selection(
            drift, items, repo_root, selected_trees=type_filters or None
        )

    # treegap `65nud-kon22` E-04: THE EXCLUDED-TREE EXPLANATION, EVALUATED BEFORE THE REFUSAL GUARD.
    if selector_facts is not None and selector_facts.excluded_tree:
        _emit_excluded_tree_explanation(
            selector_facts, args=args, ctx=ctx, repo_root=repo_root
        )
        if not selector_facts.refusable:
            return 0

    if selector_facts is not None and selector_facts.refusable:
        return _emit_unresolved_selector_refusal(
            selector_facts, args=args, ctx=ctx, repo_root=repo_root
        )

    blocking_filters = parse_blocking_filters(getattr(args, "blocking", None))
    if blocking_filters:
        items = [
            it for it in items if matches_blocking(it, blocking_filters, repo_root)
        ]

    if use_db_first and not reclassified_research:
        items = _reclassify_stale_research(repo_root, items)
        reclassified_research = True

    terminal_tokens = _terminal_status_tokens()
    has_terminal_status = any(s in terminal_tokens for s in selector_spec.statuses)
    if not selector_spec.is_empty:
        items = _sel.filter_records(items, selector_spec, repo_root=repo_root)

    active_flag = getattr(args, "active", False)
    not_active_flag = getattr(args, "not_active", False)

    if active_flag:
        run_status_filters = {"any"}
    elif not_active_flag:
        run_status_filters = {"-", "none", "no", "false"}
    else:
        raw_run_st = (
            getattr(args, "run_status", None)
            or getattr(args, "arcive_state", None)
            or getattr(args, "active_state", None)
        )
        run_status_filters = parse_run_status_filters(raw_run_st)

    has_terminal_run_status = any(
        s in ("done", "failed", "completed", "executed", "any")
        for s in run_status_filters
    )
    if has_terminal_run_status:
        has_terminal_status = True

    order_keys = [k.strip() for k in order_by.split(",") if k.strip()]
    runs_in_order = any(k in ("runs", "run") for k in order_keys)
    runs_arg = bool(getattr(args, "runs", False))
    no_runs_arg = bool(getattr(args, "no_runs", False))
    runs_needed = (
        runs_arg
        or bool(run_status_filters)
        or runs_in_order
        or active_flag
        or not_active_flag
    )

    run_map = get_active_runs_map(repo_root) if (runs_needed and repo_root) else {}

    if run_status_filters:
        items = [
            it for it in items if matches_run_status(it, run_status_filters, run_map)
        ]

    fmt = getattr(args, "format", None)
    id6_only = getattr(args, "id6_only", False)
    paths_only = getattr(args, "paths", False)
    filenames_only = getattr(args, "filenames", False)
    is_list_mode = bool(id6_only or paths_only or filenames_only)
    open_questions_filter = getattr(args, "open_questions", False)
    stale_review_filter = bool(getattr(args, "stale_review", False))
    needs_all_body_metrics = bool(
        open_questions_filter
        or ("oqs" in order_keys)
        or ("rqs" in order_keys)
        or ctx.is_agent
        or ctx.is_json
        or fmt == "json"
    )

    if use_db_first and needs_all_body_metrics:
        items = _enrich_body_metrics(repo_root, items, state_by_rel, meta_ctx)

    if open_questions_filter:
        items = [it for it in items if (getattr(it, "oqs", 0) or 0) > 0]

    if (
        not selector_spec.is_empty
        or blocking_filters
        or open_questions_filter
        or run_status_filters
    ) and drift:
        drift = prune_drift_to_selection(
            drift, items, repo_root, selected_trees=type_filters or None
        )

    if not type_filters and not selectors_arg:
        drift = drift + stranded_lane_drift(repo_root)
        drift.sort(key=lambda d: (d.location, d.rule))

    has_terminal_selector = any(
        str(tok).strip().lower().replace("_", "-") in terminal_tokens
        for tok in selectors_arg
    )
    directly_named = (
        directly_named_item_paths(items, selectors_arg, repo_root)
        if selectors_arg
        else set()
    )
    effective_show_all = (
        getattr(args, "all", False) or has_terminal_status or has_terminal_selector
    )

    if use_db_first:
        if not needs_all_body_metrics and not is_list_mode:
            visible_paths = {
                it.path
                for it in items
                if _is_item_visible(
                    it, show_all=effective_show_all, directly_named=directly_named
                )
            }
            if visible_paths:
                items = _enrich_body_metrics(
                    repo_root,
                    items,
                    state_by_rel,
                    meta_ctx,
                    only_paths=visible_paths,
                )

        if not is_list_mode or stale_review_filter:
            plan_items = [
                it
                for it in items
                if it.tree == "plans"
                and it.native_status in ("reviewed", "approved", "auto-approved")
            ]
            if plan_items:
                try:
                    from agent_workflows.plan_readiness import review_staleness_index

                    scan_repo = _meta._scan_repo_root(meta_ctx, records_root)
                    plan_abs_paths: List[Path] = []
                    for it in plan_items:
                        st = state_by_rel.get(it.path)
                        if st is not None and getattr(st, "path", None):
                            try:
                                plan_abs_paths.append(
                                    _meta.source_path(st.path, records_root, scan_repo)
                                )
                                continue
                            except Exception:
                                pass
                        plan_abs_paths.append(
                            resolve_logical_record_path(
                                repo_root, it.path, records_root=records_root
                            )
                        )
                    stale_map = review_staleness_index(repo_root, plan_abs_paths)
                    if stale_map:
                        items = [
                            (
                                it._replace(review_stale=stale_map[it.path].reasons)
                                if it.tree == "plans" and it.path in stale_map
                                else it
                            )
                            for it in items
                        ]
                except Exception:
                    pass

    if use_db_first:
        _rec_rel_pfx = ".aw/records"
        if records_root is not None:
            try:
                _rec_rel_pfx = (
                    records_root.resolve().relative_to(repo_root.resolve()).as_posix()
                )
            except Exception:
                _rec_rel_pfx = ".aw/records"
        items = _annotate_attended_orchestrators(
            items, meta_ctx=meta_ctx, records_rel_prefix=_rec_rel_pfx
        )

    if stale_review_filter:
        items = [it for it in items if it.review_stale]
        if drift:
            drift = prune_drift_to_selection(
                drift, items, repo_root, selected_trees=type_filters or None
            )

    attended_filter = getattr(args, "attended_filter", None)
    if attended_filter == "only":
        items = [
            it
            for it in items
            if it.attended == _schema.ATTENDED_REQUIRED or bool(it.attended_waiting_on)
        ]
        if drift:
            drift = prune_drift_to_selection(
                drift, items, repo_root, selected_trees=type_filters or None
            )
    elif attended_filter == "exclude":
        items = [
            it
            for it in items
            if it.attended != _schema.ATTENDED_REQUIRED and not it.attended_waiting_on
        ]
        if drift:
            drift = prune_drift_to_selection(
                drift, items, repo_root, selected_trees=type_filters or None
            )

    if kind_filters:
        items = [
            it for it in items if it.tree == "plans" and it.plan_role in kind_filters
        ]
    if not_kind_filters:
        items = [
            it
            for it in items
            if not (it.tree == "plans" and it.plan_role in not_kind_filters)
        ]
    if (kind_filters or not_kind_filters) and drift:
        drift = prune_drift_to_selection(
            drift, items, repo_root, selected_trees=type_filters or None
        )

    # Re-order the (possibly filtered) items.
    if order_by != A.ORDER_CLASS:
        items, order_notices = sort_items_with_notices(
            items, order_by, repo_root=repo_root, run_map=run_map
        )
    elif use_db_first:
        items = sort_items(items)

    if check:
        exit_code = core.drift_exit_code(drift)
        status = "clean" if exit_code == 0 else "findings"
        summary = (
            f"{len(items)} items checked, 0 violations"
            if exit_code == 0
            else f"{len(drift)} finding(s) detected across {len(items)} items"
        )
        if ctx.is_agent or ctx.is_json:
            # 78tem-cud62 E-03: Read each drift's real severity via check_engine.enrich_drift(d).severity or "error".
            # Note: all eleven attention.* rules are currently unregistered in RULE_REGISTRY (deferred to 70qam-wit85),
            # so artifact drift enriches to "error". The enriched read queries the central authority, preserving
            # stamped non-error severities (such as attention.lane-superseded -> "info") and making future rule
            # registrations a registry edit rather than a code change here.
            diagnostics = [
                Diagnostic(
                    location=(
                        (_scrub_public_text(d.location, known_paths) or d.location)
                        if public_mode
                        else d.location
                    ),
                    rule=d.rule,
                    detail=(
                        (_scrub_public_text(d.detail, known_paths) or d.detail)
                        if public_mode
                        else d.detail
                    ),
                    severity=_ce.enrich_drift(d).severity or "error",
                )
                for d in drift
            ]
            evidence = [
                Evidence(
                    key="attention",
                    value={"items": len(items), "drift": len(drift)},
                    status=status,
                )
            ]
            check_data: Dict[str, Any] = {
                "items": [
                    _item_dict(it, include_project=federated_mode) for it in items
                ],
                "drift": [d._asdict() for d in drift],
            }
            if federated_mode:
                check_data["peers"] = [p.to_dict() for p in (peers_list or ())]
            if public_mode:
                check_data = _scrub_public_value(check_data, known_paths)
                summary = _scrub_public_text(summary, known_paths) or summary
            res = CommandResult(
                command="attention",
                status=status,
                exit_code=exit_code,
                summary=summary,
                diagnostics=diagnostics,
                evidence=evidence,
                data=check_data,
            )
            return get_renderer(ctx).emit(res, ctx)

        if drift:
            for d in drift:
                loc = (
                    _scrub_public_text(d.location, known_paths)
                    if public_mode
                    else d.location
                )
                det = (
                    _scrub_public_text(d.detail, known_paths)
                    if public_mode
                    else d.detail
                )
                sys.stdout.write(f"{loc}: {d.rule}: {det}\n")
            sys.stdout.write(f"aw attention --check: {summary}.\n")
        else:
            sys.stdout.write(f"aw attention --check: the view is valid. {summary}.\n")
        return exit_code

    if id6_only or paths_only or filenames_only:
        visible = [
            it
            for it in items
            if _is_item_visible(
                it, show_all=effective_show_all, directly_named=directly_named
            )
        ]

        if id6_only:
            for it in visible:
                val = extract_id6(it)
                if val:
                    sys.stdout.write(f"{val}\n")
        elif paths_only:
            for it in visible:
                p_out = (
                    _scrub_public_text(it.path, known_paths) if public_mode else it.path
                )
                sys.stdout.write(f"{p_out}\n")
        elif filenames_only:
            for it in visible:
                name = Path(it.path).name
                sys.stdout.write(f"{name}\n")
        return core.drift_exit_code(drift)

    if ctx.is_agent:
        exit_code = core.drift_exit_code(drift)
        status = "clean" if exit_code == 0 else "findings"
        summary = f"{len(items)} attention item(s)"
        repo_loc = (
            (_scrub_public_text(str(repo_root), known_paths) or "<redacted-path>")
            if public_mode
            else str(repo_root)
        )
        # worksequence 80bup-tip78 E-08: an ordering notice must reach an AGENT too, not only the human
        # board, or `--agent -o depth` would silently absorb a cycle. Emitted as a WARNING diagnostic
        # so it is visible without affecting the exit code (which `core.drift_exit_code(drift)` above
        # has already decided from the drift set alone).
        notice_diagnostics = [
            Diagnostic(
                location=repo_loc,
                rule="attention.order-notice",
                detail=(
                    (_scrub_public_text(notice, known_paths) or notice)
                    if public_mode
                    else notice
                ),
                severity="warning",
            )
            for notice in order_notices
        ]
        # 78tem-cud62 E-03: Read each drift's real severity via check_engine.enrich_drift(d).severity or "error".
        diagnostics = notice_diagnostics + [
            Diagnostic(
                location=(
                    (_scrub_public_text(d.location, known_paths) or d.location)
                    if public_mode
                    else d.location
                ),
                rule=d.rule,
                detail=(
                    (_scrub_public_text(d.detail, known_paths) or d.detail)
                    if public_mode
                    else d.detail
                ),
                severity=_ce.enrich_drift(d).severity or "error",
            )
            for d in drift
        ]
        evidence = [
            Evidence(
                key="attention",
                value={"items": len(items), "drift": len(drift)},
                status=status,
            )
        ]
        waiting = inbox_waiting(repo_root)
        if waiting:
            # awinbox Order 04 (`50fes-jad28`): emit the waiting-drops count as a scalar Evidence key
            # so it survives compact agent sanitization (f"{key}:{val}") with zero finding inflation.
            # Default status="verified" indicates an observation, not a finding/verdict.
            evidence.append(
                Evidence(
                    key="inbox-waiting",
                    value=waiting,
                )
            )
        attended_count = sum(
            1 for it in items if it.attended == _schema.ATTENDED_REQUIRED
        )
        if attended_count:
            evidence.append(
                Evidence(
                    key="attended-plans",
                    value=attended_count,
                )
            )
        attended_waiting_count = sum(1 for it in items if it.attended_waiting_on)
        if attended_waiting_count:
            evidence.append(
                Evidence(
                    key="attended-waiting-on",
                    value=attended_waiting_count,
                )
            )
        discharged_count = sum(1 for it in items if it.gate_discharged)
        if discharged_count:
            evidence.append(
                Evidence(
                    key="discharged-gates",
                    value=discharged_count,
                )
            )
        try:
            from agent_workflows import checkup as _chk

            _rec = _chk.read_checkup_record(repo_root)
            if _rec is not None:
                _chk_line = _chk.format_checkup_line(_rec, repo_root=repo_root)
                if public_mode:
                    _chk_line = _scrub_public_text(_chk_line, known_paths) or _chk_line
                _is_warn = _chk.is_checkup_warning(_rec, repo_root)
                _chk_val = (
                    _scrub_public_value(
                        {"line": _chk_line, "record": _rec}, known_paths
                    )
                    if public_mode
                    else {"line": _chk_line, "record": _rec}
                )
                evidence.append(
                    Evidence(
                        key="checkup",
                        value=_chk_val,
                        status="warning" if _is_warn else "clean",
                    )
                )
                if _is_warn:
                    diagnostics.append(
                        Diagnostic(
                            location=repo_loc,
                            rule="attention.ci-checkup",
                            detail=_chk_line,
                            severity="warning",
                        )
                    )
        except Exception:
            pass

        details_flag = bool(getattr(args, "details", False))
        next_actions: List[NextAction] = []
        if details_flag:
            applicable_items = [it for it in items if _is_review_context_applicable(it)]
            applicable_count = len(applicable_items)
            evidence.append(
                Evidence(
                    key="review-context-plans",
                    value=applicable_count,
                )
            )
            if ctx.verbose:
                agent_review_contexts = _collect_review_contexts(
                    applicable_items,
                    repo_root=repo_root,
                    meta_ctx=meta_ctx,
                    records_root=records_root,
                    state_by_rel=state_by_rel,
                    local_project=local_project,
                    federated=federated_mode,
                )
                for it in applicable_items:
                    rc = _lookup_review_context(agent_review_contexts, it)
                    if rc is not None:
                        rc_out = (
                            _scrub_public_value(rc, known_paths) if public_mode else rc
                        )
                        evidence.append(
                            Evidence(
                                key="review-context",
                                value={"id": it.id, "review_context": rc_out},
                                status="verified",
                            )
                        )
            elif applicable_count > 0 and exit_code != 2 and not next_actions:
                next_actions.append(
                    NextAction(
                        command="aw attention --agent --verbose --details",
                        description="Inspect full per-plan review context",
                    )
                )

        agent_data: Dict[str, Any] = {
            "items": [_item_dict(it, include_project=federated_mode) for it in items],
            "drift": [d._asdict() for d in drift],
        }
        if federated_mode:
            agent_data["peers"] = [p.to_dict() for p in (peers_list or ())]
        if public_mode:
            agent_data = _scrub_public_value(agent_data, known_paths)
            summary = _scrub_public_text(summary, known_paths) or summary

        res = CommandResult(
            command="attention",
            status=status,
            exit_code=exit_code,
            summary=summary,
            diagnostics=diagnostics,
            evidence=evidence,
            next_actions=next_actions,
            data=agent_data,
        )
        return get_renderer(ctx).emit(res, ctx)

    if fmt == "json" or ctx.is_json:
        details_flag = bool(getattr(args, "details", False))
        json_review_contexts = (
            _collect_review_contexts(
                items,
                repo_root=repo_root,
                meta_ctx=meta_ctx,
                records_root=records_root,
                state_by_rel=state_by_rel,
                local_project=local_project,
                federated=federated_mode,
            )
            if details_flag
            else None
        )
        sys.stdout.write(
            render_json(
                items,
                drift,
                repo_root=repo_root,
                details=details_flag,
                review_contexts=json_review_contexts,
                peers=peers_list if federated_mode else None,
                public=public_mode,
                known_paths=known_paths,
            )
        )
    else:
        # Color only for a real TTY (should_color honors NO_COLOR/FORCE_COLOR/TERM/isatty);
        # --no-color forces plain, which also yields the machine-readable [tree] form.
        # --format markdown is a color-free surface per spec Section 8.1 / 8.8 (plan 72nay-vig93).
        color = (
            False if (getattr(args, "no_color", False) or fmt == "markdown") else None
        )
        term = T.Term(stream=sys.stdout, color=color)
        colored = bool(getattr(term, "color", False))
        long = getattr(args, "long", False)
        show_all = effective_show_all
        details = getattr(args, "details", False)
        human_review_contexts: Optional[Dict[Any, Dict[str, Any]]] = None
        if details:
            visible_for_ctx = [
                it
                for it in items
                if _is_item_visible(
                    it, show_all=show_all, directly_named=directly_named
                )
            ]
            human_review_contexts = _collect_review_contexts(
                visible_for_ctx,
                repo_root=repo_root,
                meta_ctx=meta_ctx,
                records_root=records_root,
                state_by_rel=state_by_rel,
                local_project=local_project,
                federated=federated_mode,
            )
        show_table = bool(colored or selected_columns is not None)
        if selected_columns is not None:
            runs_mode = "run" in selected_columns
        elif no_runs_arg:
            runs_mode = False
        elif runs_arg:
            runs_mode = True
        else:
            runs_mode = show_table or runs_needed
        if runs_mode and not runs_needed and repo_root is not None:
            run_map = get_active_runs_map(repo_root)

        if not show_table:
            if is_explicit_order(order_by):
                board = render_board(
                    items,
                    drift,
                    show_all=show_all,
                    term=term,
                    long=long,
                    details=details,
                    legend=False,
                    repo_root=repo_root,
                    order_by=order_by,
                    runs_mode=runs_mode,
                    run_map=run_map,
                    directly_named=directly_named,
                    review_contexts=human_review_contexts,
                    peers=peers_list if federated_mode else None,
                    public=public_mode,
                    known_paths=known_paths,
                )
            else:
                blockers = release_blockers(items, repo_root)
                blocker_keys = {(it.project, it.path) for it in blockers}
                main_items = [
                    it for it in items if (it.project, it.path) not in blocker_keys
                ]

                board = render_board(
                    main_items,
                    drift,
                    show_all=show_all,
                    term=term,
                    long=long,
                    details=details,
                    legend=False,
                    repo_root=repo_root,
                    order_by=order_by,
                    runs_mode=runs_mode,
                    run_map=run_map,
                    directly_named=directly_named,
                    review_contexts=human_review_contexts,
                    peers=peers_list if federated_mode else None,
                    public=public_mode,
                    known_paths=known_paths,
                )
                if blockers:
                    # Name the release the blockers gate (id6 + version), not just a count, so the
                    # planned release is visible during ordinary tool use - not only a hidden record.
                    try:
                        from agent_workflows import releases as _releases

                        _rel = _releases.describe_planned_release(repo_root)
                    except Exception:
                        _rel = None
                    _rel_label = f" for {_rel[1]} ({_rel[0]})" if _rel else ""
                    rel_header = f"release-blockers{_rel_label} ({len(blockers)})"
                    board += f"## {rel_header}\n"
                    # Render each blocker in the SAME compact columnar form as active/ready/blocked
                    # (not a raw absolute path), so the section reads consistently with the board.
                    for it in blockers:
                        run_st = _item_run_status(it, run_map) if runs_mode else None
                        board += (
                            _render_item_row(
                                it,
                                it.attention_class,
                                term,
                                colored,
                                long,
                                details=details,
                                runs_mode=runs_mode,
                                run_state=run_st,
                                review_context=_lookup_review_context(
                                    human_review_contexts, it
                                ),
                                federated=federated_mode,
                                public=public_mode,
                                known_paths=known_paths,
                            )
                            + "\n"
                        )
        else:
            board_id_map = all_items_by_id
            needs_deps = selected_columns is None or "deps" in selected_columns
            if use_db_first and needs_deps:
                visible_for_deps = [
                    it
                    for it in items
                    if _is_item_visible(
                        it, show_all=show_all, directly_named=directly_named
                    )
                ]
                board_id_map = _resolve_dep_id_map(
                    repo_root,
                    visible_for_deps,
                    all_items_by_id,
                    meta_ctx=meta_ctx,
                    records_rel_prefix=rec_pfx_db,
                )
            board = render_board(
                items,
                drift,
                show_all=show_all,
                term=term,
                long=long,
                details=details,
                legend=colored,
                repo_root=repo_root,
                order_by=order_by,
                id_map=board_id_map,
                runs_mode=runs_mode,
                run_map=run_map,
                directly_named=directly_named,
                columns=selected_columns,
                review_contexts=human_review_contexts,
                peers=peers_list if federated_mode else None,
                public=public_mode,
                known_paths=known_paths,
            )

        total_matching = len(items)
        visible_count = sum(
            1
            for it in items
            if _is_item_visible(it, show_all=show_all, directly_named=directly_named)
        )
        hidden_count = total_matching - visible_count

        # Lead with what is ON SCREEN. `737 matching artifacts (723 hidden)` above a 14-row table
        # read as a row count and was wrong at a glance (maintainer, 2026-09-24).
        shown_count = total_matching - hidden_count
        count_noun = "artifact" if shown_count == 1 else "artifacts"
        if hidden_count > 0:
            count_line = (
                f"{shown_count} {count_noun} shown ({hidden_count} done or parked hidden;"
                f" {total_matching} total matched; use --all)"
            )
        else:
            count_line = f"{shown_count} {count_noun} shown"

        if board.strip():
            board = board.rstrip("\n") + "\n" + count_line + "\n"
        else:
            board = count_line + "\n"

        # bklggrad 67tam-vom76 E-06: advisory release-gate warnings (human view only; NEVER affect the
        # exit code). Surfaces orphaned-live-blocker (an open blocking item already handed off to a
        # plan) with a de-gate/close hint.
        warning_repo_root_res: Optional[Path] = None
        warning_records_root: Optional[Path] = None
        warning_records_root_res: Optional[Path] = None
        warning_roots_loaded = False
        warning_selected_rel_paths: Optional[set[str]] = None

        def _get_warning_selected_rel_paths() -> set[str]:
            nonlocal \
                warning_repo_root_res, \
                warning_records_root, \
                warning_records_root_res
            nonlocal warning_roots_loaded, warning_selected_rel_paths
            if warning_selected_rel_paths is None:
                if not warning_roots_loaded:
                    warning_repo_root_res = repo_root.resolve()
                    try:
                        from agent_workflows.project_context import (
                            project_records_dir,
                        )

                        warning_records_root = project_records_dir(Path(repo_root))
                        warning_records_root_res = warning_records_root.resolve()
                    except Exception:
                        warning_records_root = None
                        warning_records_root_res = None
                    warning_roots_loaded = True
                warning_selected_rel_paths = {
                    _normalize_warning_rel_path(
                        it.path,
                        repo_root,
                        warning_repo_root_res,
                        warning_records_root_res,
                        records_root=warning_records_root,
                    )
                    for it in items
                }
            return warning_selected_rel_paths

        run_gate_warnings = not type_filters or "backlog" in type_filters
        gate_warnings = []
        if run_gate_warnings:
            try:
                if selectors_arg:
                    open_blocker_ids = frozenset(
                        it.id
                        for it in items
                        if it.tree == "backlog"
                        and (
                            it.native_status == "open"
                            or "open" in it.path.replace("\\", "/").split("/")[:-1]
                        )
                        and it.blocks_release
                        and it.blocks_release != "-"
                        and it.id
                        and core.is_valid_artifact_id(it.id)
                    )
                    if open_blocker_ids:
                        gate_warnings = _ce.release_gate_warnings(
                            repo_root, item_ids=open_blocker_ids
                        )
                else:
                    gate_warnings = _ce.release_gate_warnings(repo_root)
                if selectors_arg and gate_warnings:
                    selected_rel_paths = _get_warning_selected_rel_paths()
                    gate_warnings = [
                        w
                        for w in gate_warnings
                        if _normalize_warning_rel_path(
                            w.location,
                            repo_root,
                            warning_repo_root_res,
                            warning_records_root_res,
                            records_root=warning_records_root,
                        )
                        in selected_rel_paths
                    ]
            except Exception:
                gate_warnings = []
        if gate_warnings:
            gw_header = f"release-gate-warnings ({len(gate_warnings)})"
            if colored:
                board += term.color256(gw_header, 214, bold=True) + "\n"
            else:
                board += f"## {gw_header}\n"
            # Consistent identity-stem form + an indented, cut-and-paste Fix: line (the detail
            # carries a '\n    Fix: <cmd>' suffix). Uncolored/agent view keeps the full path.
            for w in gate_warnings:
                detail, _, fix = w.detail.partition("\n    Fix:")
                ident = (
                    _identity_stem(w.location)
                    if colored and not long
                    else core.repo_relative_posix(Path(w.location), repo_root)
                )
                board += f"- {ident}: {w.rule}: {detail}\n"
                if fix.strip():
                    board += f"    Fix: {fix.strip()}\n"

        # 72tew-sox53 E-04: advisory graduated-closable warnings (human view only; NEVER affect the exit
        # code). Surfaces graduated items whose carriers have all reached a terminal state.
        run_closable_warnings = not type_filters or "backlog" in type_filters
        closable_warnings = []
        if run_closable_warnings:
            try:
                if selectors_arg:
                    graduated_ids = frozenset(
                        it.id
                        for it in items
                        if it.tree == "backlog"
                        and it.native_status == "graduated"
                        and it.id
                        and core.is_valid_artifact_id(it.id)
                    )
                    if graduated_ids:
                        closable_warnings = _ce.graduated_closable_warnings(
                            repo_root, item_ids=graduated_ids
                        )
                else:
                    closable_warnings = _ce.graduated_closable_warnings(repo_root)
                if selectors_arg and closable_warnings:
                    selected_rel_paths = _get_warning_selected_rel_paths()
                    closable_warnings = [
                        w
                        for w in closable_warnings
                        if _normalize_warning_rel_path(
                            w.location,
                            repo_root,
                            warning_repo_root_res,
                            warning_records_root_res,
                            records_root=warning_records_root,
                        )
                        in selected_rel_paths
                    ]
            except Exception:
                closable_warnings = []
        if closable_warnings:
            cw_header = f"graduated-closable ({len(closable_warnings)})"
            if colored:
                board += term.color256(cw_header, 214, bold=True) + "\n"
            else:
                board += f"## {cw_header}\n"
            for w in closable_warnings:
                detail, _, fix = w.detail.partition("\n    Fix:")
                ident = (
                    _identity_stem(w.location)
                    if colored and not long
                    else core.repo_relative_posix(Path(w.location), repo_root)
                )
                board += f"- {ident}: {w.rule}: {detail}\n"
                if fix.strip():
                    board += f"    Fix: {fix.strip()}\n"

        # lanestrand-01 (`28har-haj56`) E-04: the LOUD stranded-lane section. It is deliberately DUPLICATED
        # information: the same lanes already appear in the board's `VIEW INVALID` violation block
        # (because they are `Drift` records, which is what makes `--check` fail), and this section
        # restates them under a heading naming the condition, with the remedy, so an operator reading a
        # long board cannot mistake unintegrated work for one more contract nit. NOT advisory, unlike
        # the two sections around it: these findings DO drive the exit code, through the drift set.
        lane_section = render_stranded_lane_section(drift)
        if lane_section:
            if colored:
                first, _, rest = lane_section.partition("\n")
                has_at_risk_lanes = any(
                    d.rule in (LANE_STRANDED_RULE, LANE_UNKNOWN_RULE) for d in drift
                )
                header_color = 203 if has_at_risk_lanes else 214
                board += (
                    term.color256(first.lstrip("# "), header_color, bold=True)
                    + "\n"
                    + rest
                )
            else:
                board += lane_section

        # worksequence 80bup-tip78 E-08: surface an ordering notice (currently a dependency cycle under
        # `-o depth`) VISIBLY rather than absorbing it. Advisory only: it never affects the exit code,
        # which stays owned by the drift set, because the fail-closed finding for a cyclic edge set
        # belongs to `aw check`, not to a display option.
        if order_notices:
            oc_header = f"order-notices ({len(order_notices)})"
            if colored:
                board += term.color256(oc_header, 214, bold=True) + "\n"
            else:
                board += f"## {oc_header}\n"
            for notice in order_notices:
                board += f"- {notice}\n"

        footer_lines: list[str] = []
        try:
            from agent_workflows import checkup as _chk

            _rec = _chk.read_checkup_record(repo_root)
            _chk_line = _chk.format_checkup_line(_rec, repo_root=repo_root)
            _is_warn = _chk.is_checkup_warning(_rec, repo_root)
            if _is_warn and colored:
                footer_lines.append(term.color256(_chk_line, 214, bold=True))
            else:
                footer_lines.append(_chk_line)
        except Exception:
            pass

        try:
            parked_counts = get_parked_question_counts(repo_root)
            for rid, cnt in sorted(parked_counts.items()):
                q_noun = "question" if cnt == 1 else "questions"
                footer_lines.append(
                    f"run {rid}: {cnt} {q_noun} waiting; answer with aw runs answer {rid}"
                )
        except Exception:
            pass

        # awinbox Order 03 (`34zac-dux11`, recovering `13not-xay60`): the waiting-inbox-drops nudge.
        waiting = inbox_waiting(repo_root)
        if waiting:
            from agent_workflows.artifact_adopt import resolve_inbox_dir

            _inbox_dir, inbox_label = resolve_inbox_dir(Path(repo_root))
            noun = "file" if waiting == 1 else "files"
            footer_lines.append(
                f"TODO: {waiting} {noun} waiting in `{inbox_label}/`. Run `aw adopt <path>` to file one."
            )

        needs_setup = setup_needed(repo_root)
        if needs_setup:
            # The --all hint lives on the count line now; do not repeat it here.
            footer_lines.append(
                'TODO: Run `/aw-setup-repo` (or ask your agent to "run setup-repo") to set up this repo.'
            )

        if footer_lines:
            board = board.rstrip("\n") + "\n" + "\n".join(footer_lines) + "\n"
        else:
            board = board.rstrip("\n") + "\n"
        if public_mode:
            board = _scrub_public_text(board, known_paths) or ""
        sys.stdout.write(board)
    # a plain view still fails closed if invalid, so consumers cannot treat an invalid view as authoritative
    return core.drift_exit_code(drift)
