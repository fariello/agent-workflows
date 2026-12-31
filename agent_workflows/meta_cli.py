"""Read, drift-check, and repair commands served through `artifact_meta` (spec `45xew-rij49` 4.3, 4.5-4.8).

Five operator surfaces live here, each answered through the public `artifact_meta` interface:

- `aw show <ref> --history`: the event history of every artifact the selector names.
- `aw show <ref> --format json`: the replayed state of every artifact the selector names.
- `aw index rebuild`: delete and rebuild the SQLite cache from the tracked sources.
- `aw check meta`: check every 4.6 metadata mirror and drift rule against cached state.
- `aw meta repair <id6>`: preview and apply mirror, move, journal, and diverged-tail repairs.

The sibling `aw meta log-review <id6>` subcommand, which appends one review event to a metadata log,
is implemented in `agent_workflows/reviews.py::run_record`, not here.

This module holds no metadata parser of its own. All record and mirror parsing goes through
`artifact_meta`, `artifact_naming`, `research_contract`, and `record_placement`.

Display safety: every string taken from an imported legacy history line, or from a log event's
`message`, passes through `attention_contract.neutralize_control_characters` before it is returned
(4.2, SR-903), so a terminal never receives raw control or bidi characters from record text.
"""

from __future__ import annotations

import contextlib
import dataclasses
import functools
import json
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from agent_workflows import artifact_meta as _meta
from agent_workflows import attention_contract as _att
from agent_workflows import review_findings
from agent_workflows.result_types import (
    Change,
    CommandResult,
    Diagnostic,
    Evidence,
    NextAction,
)

__all__ = [
    "MetaContext",
    "meta_context",
    "resolve_selector",
    "show_history",
    "show_json",
    "query_runs_for_ids",
    "render_artifact_runs_human",
    "index_rebuild",
    "index_alias",
    "render_history_human",
    "check_meta",
    "render_check_meta_human",
    "render_check_meta_agent",
    "meta_repair",
    "render_meta_repair_human",
]


@dataclasses.dataclass
class MetaContext:
    """The two roots `artifact_meta` reads: the records tree and the (gitignored) state root."""

    logical_roots: Dict[str, str]
    repo_root: Path

    @property
    def records_root(self) -> Path:
        return Path(self.logical_roots["records"])

    @property
    def state_root(self) -> Path:
        return Path(self.logical_roots["state"])


def meta_context(repo_root: Path) -> MetaContext:
    """Build the `artifact_meta` project context for ``repo_root``.

    Delegates to `artifact_meta.legacy_context` so `aw show`, `aw index rebuild`, and every
    metadata reader and writer share identical `records` and `state` roots across every
    records backend (`home`, `companion`, `repository`, `repository-untracked`,
    `clean-delta`, explicit `local.json` `state_root` overrides, and unconfigured repos).
    """
    ctx = _meta.legacy_context(repo_root)
    return MetaContext(logical_roots=dict(ctx.logical_roots), repo_root=ctx.repo_root)


# --------------------------------------------------------------------------------------------------
# Selector resolution
# --------------------------------------------------------------------------------------------------


def resolve_selector(ctx: MetaContext, ref: str) -> List[str]:
    """Return the id6 of every artifact ``ref`` names, in a stable order.

    ``ref`` may be an id6, a path (repo-relative, records-relative, or absolute), a filename or
    filename fragment, a Set id, or a status; a selector that matches several records returns
    every match. Resolution goes through `artifact_meta.resolve` for id6 and path forms and through
    `artifact_meta.query` for the multi-record forms. An id6 whose record is INVALID is still
    returned, so the caller can report its defect instead of pretending it does not exist.
    """
    from agent_workflows import artifact_core as _core

    raw_ref = str(ref)
    tok = raw_ref.strip(" \t")
    if not tok or "\n" in tok or "\r" in tok:
        return []
    norm = _core.normalize_artifact_id_lookup(raw_ref)
    if norm is not None and _meta.resolve(norm, project_context=ctx):
        return [norm]

    # Path forms: normalize to a records-root-relative path (or `@repo/...` for extra roots),
    # then ask `resolve`.
    candidates: List[str] = []
    p = Path(tok)
    with contextlib.suppress(Exception):
        if p.is_absolute():
            resolved_p = p.resolve()
            try:
                candidates.append(
                    resolved_p.relative_to(ctx.records_root.resolve()).as_posix()
                )
            except ValueError:
                candidates.append(
                    "@repo/"
                    + resolved_p.relative_to(ctx.repo_root.resolve()).as_posix()
                )
    clean = tok.replace("\\", "/")
    clean_rel = clean[2:] if clean.startswith("./") else clean
    candidates.append(clean)
    if clean_rel != clean:
        candidates.append(clean_rel)
    for prefix in (".aw/records/", "records/"):
        if clean_rel.startswith(prefix):
            candidates.append(clean_rel[len(prefix) :])
    if clean_rel and not clean_rel.startswith("@repo/"):
        candidates.append(f"@repo/{clean_rel}")
    for cand in candidates:
        hit = _meta.resolve(cand, project_context=ctx)
        if hit:
            return _ids_for_paths(ctx, [hit])

    rows = _meta.query(project_context=ctx)
    by_set = [s.id6 for s in rows if s.set_id == tok]
    if by_set:
        return by_set
    low = tok.lower()
    by_status = [s.id6 for s in rows if (s.status or "").lower() == low]
    if by_status:
        return by_status
    return [s.id6 for s in rows if s.path and tok in Path(s.path).name]


def _ids_for_paths(ctx: MetaContext, paths: Sequence[str]) -> List[str]:
    wanted = set(paths)
    return [
        s.id6 for s in _meta.query(project_context=ctx) if s.path in wanted
    ] or _invalid_ids_for_paths(ctx, wanted)


def _invalid_ids_for_paths(ctx: MetaContext, wanted: set) -> List[str]:
    # `query` lists valid records only; an invalid record is found through `resolve` by id6, so
    # recover its id6 from the filename grammar when the path names one.
    from agent_workflows import artifact_naming as _naming

    out: List[str] = []
    for pth in sorted(wanted):
        name = Path(pth).name
        m_attr = _naming.parse_attributed(name)
        if m_attr and m_attr.id6:
            out.append(m_attr.id6)
            continue
        m_cl = _naming.parse_clustered(name)
        if m_cl:
            out.append(m_cl.group("id6"))
    return out


# --------------------------------------------------------------------------------------------------
# Event normalization
# --------------------------------------------------------------------------------------------------


def _safe(value: Any) -> Any:
    if isinstance(value, str):
        return _att.neutralize_control_characters(value)
    return value


def normalize_event(raw: Dict[str, Any], position: int) -> Dict[str, Any]:
    """Map one `artifact_meta.history` row onto the displayed event shape.

    A log event keeps its `seq`, `at`, `op`, `from`/`to`, actor and message. A legacy history line
    (phase B) has no `seq` order and no inferred transition: it becomes `op: legacy` with its file
    position as `seq`, its `observed_day`, and the line itself as `message`. A legacy review round
    becomes `op: review` of its subject (4.1a).
    """
    ev: Dict[str, Any] = {}
    if "line" in raw and "op" not in raw:
        ev["seq"] = raw.get("seq", position)
        ev["observed_day"] = raw.get("observed_day")
        ev["op"] = "legacy"
        ev["source"] = "history"
        ev["message"] = _safe(raw.get("line", ""))
        return ev

    ev["seq"] = raw.get("seq", position)
    if raw.get("at"):
        ev["at"] = raw["at"]
    elif raw.get("observed_day"):
        ev["observed_day"] = raw["observed_day"]
    ev["op"] = raw.get("op")
    for key in (
        "from",
        "to",
        "path",
        "review_kind",
        "round",
        "verdict",
        "legacy_verdict",
        "readiness",
        "reviewer",
        "review_ref",
        "target_seq",
        "source",
        "verb",
    ):
        if raw.get(key) is not None:
            ev[key] = _safe(raw[key])
    actor = raw.get("actor")
    actor_out: Dict[str, Any] = {}
    if isinstance(actor, dict):
        for key in ("tool", "model"):
            if actor.get(key):
                actor_out[key] = _safe(actor[key])
    elif raw.get("actor_id"):
        actor_out["id"] = _safe(raw["actor_id"])
    if raw.get("by_human"):
        actor_out["by_human"] = True
    if actor_out:
        ev["actor"] = actor_out
    if raw.get("fields") and ev["op"] in ("create", "set", "checkpoint"):
        ev["fields"] = {k: _safe(v) for k, v in raw["fields"].items()}
    if raw.get("unset"):
        ev["unset"] = raw["unset"]
    if ev["op"] in ("oq_open", "oq_revise", "oq_resolve", "oq_defer"):
        raw_q = raw.get("question")
        raw_res = raw.get("resolution")
        qid_val = raw.get("qid") or (
            raw_q.get("qid") if isinstance(raw_q, dict) else None
        )
        if qid_val is not None:
            ev["qid"] = _safe(qid_val)
        if ev["op"] == "oq_open" and isinstance(raw_q, dict) and "blocking" in raw_q:
            ev["blocking"] = bool(raw_q["blocking"])
        elif ev["op"] == "oq_revise":
            if raw.get("previous_seq") is not None:
                ev["previous_seq"] = raw["previous_seq"]
            if isinstance(raw_q, dict) and "blocking" in raw_q:
                ev["blocking"] = bool(raw_q["blocking"])
        elif (
            ev["op"] == "oq_resolve"
            and isinstance(raw_res, dict)
            and raw_res.get("resolved_by") is not None
        ):
            ev["resolved_by"] = _safe(raw_res["resolved_by"])
        elif (
            ev["op"] == "oq_defer"
            and isinstance(raw_res, dict)
            and raw_res.get("defer_trigger") is not None
        ):
            ev["defer_trigger"] = _safe(raw_res["defer_trigger"])
    if raw.get("message"):
        ev["message"] = _safe(raw["message"])
    elif raw.get("line"):
        ev["message"] = _safe(raw["line"])
    return ev


def _state_dict(st: Any) -> Dict[str, Any]:
    return {
        "id6": st.id6,
        "type": st.type,
        "status": st.status,
        "path": st.path,
        "disposition": st.disposition,
        "title": _safe(st.title),
        "set": st.set_id,
        "order": st.order_nn,
        "short_description": _safe(st.short_description),
        "last_seq": st.last_seq,
        "valid": bool(st.valid),
        "defect": st.defect,
        "fields": {k: _safe(v) for k, v in (st.fields or {}).items()},
    }


# --------------------------------------------------------------------------------------------------
# aw show --history / --format json
# --------------------------------------------------------------------------------------------------


def query_runs_for_ids(
    repo_root: Path, id6s: Sequence[str]
) -> Tuple[Any, Dict[str, Dict[str, Any]]]:
    """Refresh local run tables once and return ``(coverage, {id6: runs_dict})``."""
    ctx = meta_context(repo_root)
    with _meta.ephemeral_if_uninitialized():
        conn, should_close = _meta._open_for_read(ctx.records_root, ctx.state_root)
        try:
            _meta._maybe_check_freshness(
                conn,
                ctx.records_root,
                ctx.state_root,
                project_context=ctx,
                repo_root=_meta._scan_repo_root(ctx, ctx.records_root),
            )
            refresh_res = _meta.refresh_run_index(conn, ctx.repo_root)
            coverage = _meta.read_run_coverage(
                conn,
                ctx.repo_root,
                incomplete_runs=refresh_res.incomplete_runs,
            )
            results: Dict[str, Dict[str, Any]] = {}
            for raw_id in id6s:
                if not raw_id:
                    continue
                run_res = _meta.query_artifact_runs(
                    conn,
                    raw_id,
                    ctx.repo_root,
                    refresh=False,
                    include_tracked=True,
                    incomplete_runs=refresh_res.incomplete_runs,
                )
                results[raw_id] = run_res.to_dict()
            return coverage, results
        finally:
            if should_close:
                conn.close()


def render_artifact_runs_human(runs_dict: Dict[str, Any]) -> str:
    """Render an artifact's ``runs`` section for human text output (never says 'never ran')."""
    runs_indexed = int(runs_dict.get("runs_indexed", 0))
    runs_root = _safe(str(runs_dict.get("runs_root", "")))
    coverage_status = _safe(str(runs_dict.get("coverage_status", "unknown")))
    lines: List[str] = []
    if runs_indexed == 0:
        lines.append(f"Run history: unknown (0 local runs indexed under {runs_root})")
    else:
        lines.append(
            f"Run history: {coverage_status} ({runs_indexed} local runs indexed under {runs_root})"
        )
    for inc in runs_dict.get("incomplete_runs") or ():
        lines.append(
            f"  Incomplete run: {_safe(str(inc.get('run_id', '')))}: "
            f"{_safe(str(inc.get('reason', '')))}"
        )
    local_runs = runs_dict.get("local_runs") or []
    if local_runs:
        for lr in local_runs:
            att_list = lr.get("attempts") or []
            q_list = lr.get("questions") or []
            src = _safe(str(lr.get("source") or "local-run-index"))
            lines.append(
                f"  - [source: {src}] run={_safe(str(lr.get('run_id') or '-'))} "
                f"pos={lr.get('item_position')} host={_safe(str(lr.get('host') or '-'))} "
                f"action={_safe(str(lr.get('action') or '-'))} "
                f"status={_safe(str(lr.get('item_status') or '-'))} "
                f"attempts={len(att_list)} questions={len(q_list)}"
            )
            for att in att_list:
                steps_n = len(att.get("turn_steps") or [])
                outcomes_n = len(att.get("outcomes") or [])
                att_src = _safe(str(att.get("source") or "local-run-index"))
                lines.append(
                    f"      attempt {att.get('attempt_no')}: "
                    f"disposition={_safe(str(att.get('disposition') or '-'))} "
                    f"exit={att.get('exit_code')} "
                    f"model={_safe(str(att.get('model') or '-'))} "
                    f"outcomes={outcomes_n} turn_steps={steps_n} "
                    f"[source: {att_src}]"
                )
    elif runs_indexed > 0:
        lines.append("  No local run rows matched this artifact in the indexed runs.")
    for aj in runs_dict.get("ambiguous_joins") or ():
        lines.append(
            f"  Ambiguous join: {_safe(str(aj.get('ambiguity_reason') or ''))}"
        )
    tracked = runs_dict.get("tracked_execution") or {}
    if tracked:
        lines.append("Tracked execution [source: tracked]:")
        for tbl, rows in tracked.items():
            row_list = list(rows or ())
            lines.append(
                f"  - {_safe(str(tbl))}: {len(row_list)} row(s) [source: tracked]"
            )
            if tbl == "changed_paths":
                for row in row_list:
                    if not isinstance(row, Mapping):
                        continue
                    cp_path = _safe(str(row.get("path") or "-"))
                    cp_change = _safe(str(row.get("change") or "-"))
                    parts = [cp_path, f"change={cp_change}"]
                    from_path = row.get("from_path")
                    if from_path:
                        parts.append(f"from={_safe(str(from_path))}")
                    in_scope_val = row.get("in_scope")
                    if in_scope_val is not None:
                        parts.append(
                            "in_scope" if bool(in_scope_val) else "out-of-scope"
                        )
                    scope_reason = row.get("scope_reason")
                    if scope_reason:
                        parts.append(f"scope_reason={_safe(str(scope_reason))}")
                    finalize_seq = row.get("finalize_seq")
                    if finalize_seq is not None:
                        parts.append(f"finalize_seq={_safe(str(finalize_seq))}")
                    lines.append("      " + " ".join(parts))
            elif tbl == "plan_items":
                for row in row_list:
                    if not isinstance(row, Mapping):
                        continue
                    item_id = _safe(str(row.get("item_id") or "-"))
                    item_kind = _safe(str(row.get("item_kind") or "-"))
                    parts = [item_id, f"kind={item_kind}"]
                    exec_state = row.get("execution_state")
                    res_val = row.get("result")
                    if exec_state is not None and str(exec_state):
                        parts.append(f"execution_state={_safe(str(exec_state))}")
                    if res_val is not None and str(res_val):
                        parts.append(f"result={_safe(str(res_val))}")
                    decision = row.get("decision")
                    if decision:
                        parts.append(f"decision={_safe(str(decision))}")
                    verdict = row.get("verifier_verdict")
                    if verdict:
                        parts.append(f"verifier_verdict={_safe(str(verdict))}")
                    decided_by = row.get("decided_by")
                    if decided_by:
                        parts.append(f"decided_by={_safe(str(decided_by))}")
                    rec_source = row.get("record_source") or row.get("source")
                    if rec_source:
                        parts.append(f"source={_safe(str(rec_source))}")
                    lines.append("      " + " ".join(parts))
            elif tbl == "turns":
                for row in row_list:
                    if not isinstance(row, Mapping):
                        continue
                    seq_val = row.get("seq")
                    seq_str = _safe(str(seq_val)) if seq_val is not None else "-"
                    role_str = _safe(str(row.get("turn_role") or "-"))
                    tidx_val = row.get("turn_index")
                    tidx_str = _safe(str(tidx_val)) if tidx_val is not None else "-"
                    outcome_str = _safe(str(row.get("outcome") or "-"))
                    parts = [
                        f"seq={seq_str}",
                        f"role={role_str}",
                        f"turn_index={tidx_str}",
                        f"outcome={outcome_str}",
                    ]
                    host_val = row.get("host")
                    if host_val is not None and str(host_val):
                        parts.append(f"host={_safe(str(host_val))}")
                    model_val = row.get("model")
                    if model_val is not None and str(model_val):
                        parts.append(f"model={_safe(str(model_val))}")
                    step_count_val = row.get("step_count")
                    if step_count_val is not None:
                        parts.append(f"steps={_safe(str(step_count_val))}")
                    tokens_total_val = row.get("tokens_total")
                    if tokens_total_val is not None:
                        parts.append(f"tokens={_safe(str(tokens_total_val))}")
                    cost_amt = row.get("cost_amount")
                    cost_cur = row.get("cost_currency")
                    if cost_amt is not None and str(cost_amt):
                        cost_part = f"cost={_safe(str(cost_amt))}"
                        if cost_cur is not None and str(cost_cur):
                            cost_part += f" {_safe(str(cost_cur))}"
                        cost_src = row.get("cost_source")
                        if cost_src is not None and str(cost_src):
                            cost_part += f" ({_safe(str(cost_src))})"
                        parts.append(cost_part)
                    wall_val = row.get("wall_seconds")
                    if wall_val is not None:
                        parts.append(f"wall_seconds={_safe(str(wall_val))}")
                    parts.append("[source: tracked]")
                    lines.append("      " + " ".join(parts))
            elif tbl == "turn_items":
                for row in row_list:
                    if not isinstance(row, Mapping):
                        continue
                    tseq_val = row.get("turn_seq")
                    tseq_str = _safe(str(tseq_val)) if tseq_val is not None else "-"
                    item_id_str = _safe(str(row.get("item_id") or "-"))
                    step_count_val = row.get("step_count")
                    step_count_str = (
                        _safe(str(step_count_val))
                        if step_count_val is not None
                        else "-"
                    )
                    parts = [
                        f"turn_seq={tseq_str}",
                        f"item={item_id_str}",
                        f"steps={step_count_str}",
                    ]
                    tokens_total_val = row.get("tokens_total")
                    if tokens_total_val is not None:
                        parts.append(f"tokens={_safe(str(tokens_total_val))}")
                    cost_amt = row.get("cost_amount")
                    cost_cur = row.get("cost_currency")
                    if cost_amt is not None and str(cost_amt):
                        cost_part = f"cost={_safe(str(cost_amt))}"
                        if cost_cur is not None and str(cost_cur):
                            cost_part += f" {_safe(str(cost_cur))}"
                        parts.append(cost_part)
                    wall_val = row.get("wall_seconds")
                    if wall_val is not None:
                        parts.append(f"wall_seconds={_safe(str(wall_val))}")
                    parts.append("[self-reported]")
                    lines.append("      " + " ".join(parts))
    return "\n".join(lines)


def _collect(
    repo_root: Path,
    ref: str,
    *,
    with_history: bool,
    with_state: bool,
    with_runs: bool = False,
) -> Tuple[List[Dict[str, Any]], List[Diagnostic]]:
    ctx = meta_context(repo_root)
    records: List[Dict[str, Any]] = []
    defects: List[Diagnostic] = []
    for id6 in resolve_selector(ctx, ref):
        entry: Dict[str, Any] = {"id6": id6}
        try:
            st = _meta.read(id6, project_context=ctx)
            if with_state:
                entry.update(_state_dict(st))
            else:
                entry["path"] = st.path
                entry["status"] = st.status
            if with_history:
                rows = _meta.history(id6, project_context=ctx)
                entry["history"] = [
                    normalize_event(r, i) for i, r in enumerate(rows, start=1)
                ]
        except ValueError as exc:
            detail = _safe(str(exc))
            path = _meta.resolve(id6, project_context=ctx) or id6
            defects.append(
                Diagnostic(
                    location=f"{path}",
                    rule="invalid-record",
                    detail=detail,
                    severity="error",
                )
            )
            entry["valid"] = False
            entry["defect"] = detail
            entry["path"] = path
        records.append(entry)
    if with_runs and records:
        _cov, runs_by_id = query_runs_for_ids(
            repo_root, [str(r["id6"]) for r in records]
        )
        for rec in records:
            rec["runs"] = runs_by_id.get(str(rec["id6"]))
    return records, defects


def _result(
    command: str,
    ref: str,
    records: List[Dict[str, Any]],
    defects: List[Diagnostic],
    *,
    what: str,
    repo_root: Optional[Path] = None,
) -> CommandResult:
    if defects:
        return CommandResult(
            command=command,
            status="error",
            exit_code=2,
            summary=(
                f"{len(defects)} invalid record(s) for '{ref}'; "
                "fix the metadata, then rerun (no stale state is shown)"
            ),
            diagnostics=defects,
            verified=False,
            complete=False,
            data={"selector": ref, "records": records},
            repo_root=repo_root,
            next_actions=[NextAction(command="aw index rebuild")],
        )
    evidence = [Evidence(key="show-match", value=len(records), status="verified")]
    coverage_emitted = False
    for rec in records:
        # A compact agent record carries no free-form data, so each record's id6, status and
        # event count travel as evidence items (`<id6>-status:<status>`, `<id6>-events:<n>`).
        if rec.get("status"):
            evidence.append(
                Evidence(
                    key=f"{rec['id6']}-status",
                    value=str(rec["status"]),
                    status="verified",
                )
            )
        if "history" in rec:
            evidence.append(
                Evidence(
                    key=f"{rec['id6']}-events",
                    value=len(rec["history"]),
                    status="verified",
                )
            )
        runs_info = rec.get("runs")
        if isinstance(runs_info, dict):
            if not coverage_emitted:
                evidence.append(
                    Evidence(
                        key="runs_indexed",
                        value=int(runs_info.get("runs_indexed", 0)),
                        status="verified",
                    )
                )
                evidence.append(
                    Evidence(
                        key="runs_root",
                        value=str(runs_info.get("runs_root", "")),
                        status="verified",
                    )
                )
                evidence.append(
                    Evidence(
                        key="run_coverage_status",
                        value=str(runs_info.get("coverage_status", "unknown")),
                        status="verified",
                    )
                )
                if runs_info.get("incomplete_runs"):
                    evidence.append(
                        Evidence(
                            key="incomplete_runs",
                            value=len(runs_info["incomplete_runs"]),
                            status="unverified",
                        )
                    )
                coverage_emitted = True
            evidence.append(
                Evidence(
                    key=f"{rec['id6']}-local-runs",
                    value=len(runs_info.get("local_runs") or []),
                    status="verified",
                )
            )
            if runs_info.get("ambiguous_joins"):
                evidence.append(
                    Evidence(
                        key=f"{rec['id6']}-ambiguous-joins",
                        value=len(runs_info["ambiguous_joins"]),
                        status="unverified",
                    )
                )
            tracked_exec = runs_info.get("tracked_execution")
            if isinstance(tracked_exec, dict) and tracked_exec:
                evidence.append(
                    Evidence(
                        key=f"{rec['id6']}-tracked-rows",
                        value=sum(len(rows) for rows in tracked_exec.values()),
                        status="verified",
                    )
                )
    return CommandResult(
        command=command,
        status="clean",
        exit_code=0,
        summary=f"{what} for {len(records)} artifact(s) matching '{ref}'",
        evidence=evidence,
        data={"selector": ref, "records": records},
        repo_root=repo_root,
    )


# The display-only rename map travels on the result under this attribute name, NOT in
# `CommandResult.data`, so `--json` / `--format json` / `--agent` output stays byte-for-byte
# unchanged (spec `45xew-rij49` AC-10, AC-41 case 4).
_RENAME_MAP_ATTR = "_historical_rename_map"


def _historical_filename_map(ctx: MetaContext) -> Dict[str, str]:
    """Map each historical filename that a migration (or later rename) retired to its current name.

    Spec `45xew-rij49` AC-41 case 4 (OQ-27, OQ-28): an imported history line that cites an old
    legacy-timestamp filename is stored byte for byte, but `aw show --history` displays the
    artifact's current clustered filename. This builds that display map from the cache's
    `artifact_paths` (every path an artifact has carried) joined with `artifacts.path` (its
    current path). It is read-only and display-only.

    Only GENUINE renames are mapped: a row whose basename equals the current basename (a pure
    disposition move such as `plans/pending/<same>` to `plans/executed/<same>`) is skipped. Keys:

    - each historical records-relative path, plus its `.aw/records/`-prefixed spelling (and the
      configured records-root spelling when it differs), mapped to the matching current spelling;
    - each historical basename, mapped to the current basename.

    A key is omitted when it would be ambiguous: it maps to more than one current target, or it is
    still the CURRENT path or basename of some artifact (a citation of it may mean that artifact).

    The cache is opened through `_open_for_read` under `ephemeral_if_uninitialized()`, so an
    uninitialized repository gets an in-memory cache and no `.aw/state/index.db` is created. Any
    cache failure yields `{}`: a display nicety must never break `aw show`.
    """
    rows: List[Tuple[str, str]] = []
    current_paths: Set[str] = set()
    try:
        with _meta.ephemeral_if_uninitialized():
            records_root, state_root = ctx.records_root, ctx.state_root
            conn, should_close = _meta._open_for_read(records_root, state_root)
            try:
                _meta._maybe_check_freshness(
                    conn,
                    records_root,
                    state_root,
                    project_context=ctx,
                    repo_root=_meta._scan_repo_root(ctx, records_root),
                )
                for (cur,) in conn.execute(
                    "SELECT path FROM artifacts WHERE path IS NOT NULL"
                ):
                    current_paths.add(str(cur))
                for hist, cur in conn.execute(
                    "SELECT ap.path, a.path FROM artifact_paths ap "
                    "JOIN artifacts a ON a.id6 = ap.id6 "
                    "WHERE ap.path IS NOT NULL AND a.path IS NOT NULL"
                ):
                    rows.append((str(hist), str(cur)))
            finally:
                if should_close:
                    conn.close()
    except Exception:  # noqa: BLE001 - display-only helper; never break `aw show`
        return {}

    prefixes = {".aw/records/"}
    with contextlib.suppress(ValueError, OSError):
        rel = ctx.records_root.resolve().relative_to(ctx.repo_root.resolve()).as_posix()
        if rel and rel != ".":
            prefixes.add(rel.rstrip("/") + "/")

    def _spellings(path: str) -> List[str]:
        # `@repo/<p>` names a file outside the records root by its repo-relative path.
        if path.startswith("@repo/"):
            return [path, path[len("@repo/") :]]
        return [path] + [pfx + path for pfx in sorted(prefixes)]

    current_names = {Path(p).name for p in current_paths}
    current_spellings: Set[str] = set()
    for cur in current_paths:
        current_spellings.update(_spellings(cur))

    path_targets: Dict[str, Set[str]] = {}
    name_targets: Dict[str, Set[str]] = {}
    for hist, cur in rows:
        hist_name, cur_name = Path(hist).name, Path(cur).name
        if not hist_name or hist_name == cur_name:
            continue  # pure disposition move (or degenerate path): nothing was renamed
        for old_sp, new_sp in zip(_spellings(hist), _spellings(cur)):
            path_targets.setdefault(old_sp, set()).add(new_sp)
        name_targets.setdefault(hist_name, set()).add(cur_name)

    out: Dict[str, str] = {}
    for key, targets in path_targets.items():
        if len(targets) == 1 and key not in current_spellings:
            out[key] = next(iter(targets))
    for key, targets in name_targets.items():
        if len(targets) == 1 and key not in current_names:
            out.setdefault(key, next(iter(targets)))
    return out


# Characters that continue a filename or path token. A key matches only when neither side of it
# continues the token, so `x<old>` and `<old>.bak` are lookalikes, not citations. A `/` may
# precede a key (a basename cited under some directory), but none may follow it.
_TOKEN_CHAR = r"A-Za-z0-9_\-"


@functools.lru_cache(maxsize=8)
def _rename_pattern(keys: Tuple[str, ...]) -> "re.Pattern[str]":
    # Compiled once per distinct key set, not once per rendered history row.
    return re.compile(
        rf"(?<![{_TOKEN_CHAR}.])(?:{'|'.join(re.escape(k) for k in keys)})"
        rf"(?![{_TOKEN_CHAR}/])(?!\.[A-Za-z0-9])"
    )


def _apply_rename_map(text: str, rename_map: Optional[Dict[str, str]]) -> str:
    """Replace each cited historical filename in ``text`` with its current name (longest first)."""
    if not text or not rename_map:
        return text
    keys = tuple(sorted((k for k in rename_map if k), key=lambda k: (-len(k), k)))
    if not keys:
        return text
    return _rename_pattern(keys).sub(lambda m: rename_map[m.group(0)], text)


def show_history(
    repo_root: Path, ref: str, *, with_runs: bool = False
) -> CommandResult:
    """The event history of every artifact ``ref`` names, in `seq` order (4.8).

    The returned result also carries, outside its serialized `data`, the display-only map of
    renamed historical filenames that `render_history_human` uses (spec `45xew-rij49` AC-41 case 4).
    """
    with _meta.scan_once():
        records, defects = _collect(
            repo_root,
            ref,
            with_history=True,
            with_state=False,
            with_runs=with_runs,
        )
        rename_map = _historical_filename_map(meta_context(repo_root))
    res = _result("show", ref, records, defects, what="history", repo_root=repo_root)
    setattr(res, _RENAME_MAP_ATTR, rename_map)
    return res


def show_json(
    repo_root: Path,
    ref: str,
    *,
    history: bool = False,
    with_runs: bool = False,
) -> CommandResult:
    """The replayed state of every artifact ``ref`` names, plus history and runs when asked (4.8)."""
    records, defects = _collect(
        repo_root,
        ref,
        with_history=history,
        with_state=True,
        with_runs=with_runs,
    )
    return _result("show", ref, records, defects, what="state", repo_root=repo_root)


def _fmt_event_row(
    ev: Dict[str, Any], rename_map: Optional[Dict[str, str]] = None
) -> str:
    when = ev.get("at") or ev.get("observed_day") or "-"
    op = str(ev.get("op") or "-")
    change = ""
    if ev.get("from") or ev.get("to"):
        change = f"{ev.get('from') or '-'} -> {ev.get('to') or '-'}"
    elif op == "review":
        change = " ".join(
            str(x)
            for x in (
                ev.get("review_kind"),
                f"round {ev['round']}" if ev.get("round") is not None else None,
                ev.get("verdict") or ev.get("legacy_verdict"),
            )
            if x
        )
    elif op == "review_rebind":
        tseq = ev.get("target_seq")
        rref = ev.get("review_ref") or "default"
        change = f"review_rebind seq {tseq if tseq is not None else '-'} -> {rref}"
    elif op == "oq_open":
        raw_q = ev.get("question") if isinstance(ev.get("question"), dict) else {}
        qid = _safe(ev.get("qid") or raw_q.get("qid") or "-")
        is_blocking = ev["blocking"] if "blocking" in ev else raw_q.get("blocking")
        change = f"oq_open {qid} {'blocking' if is_blocking else 'non-blocking'}"
    elif op == "oq_revise":
        raw_q = ev.get("question") if isinstance(ev.get("question"), dict) else {}
        qid = _safe(ev.get("qid") or raw_q.get("qid") or "-")
        prev = ev.get("previous_seq")
        change = f"oq_revise {qid} (prev {prev if prev is not None else '-'})"
    elif op == "oq_resolve":
        raw_res = ev.get("resolution") if isinstance(ev.get("resolution"), dict) else {}
        qid = _safe(ev.get("qid") or "-")
        rby = _safe(ev.get("resolved_by") or raw_res.get("resolved_by") or "-")
        change = f"oq_resolve {qid} by {rby}"
    elif op == "oq_defer":
        raw_res = ev.get("resolution") if isinstance(ev.get("resolution"), dict) else {}
        qid = _safe(ev.get("qid") or "-")
        raw_trig = (
            ev.get("defer_trigger")
            if ev.get("defer_trigger") is not None
            else raw_res.get("defer_trigger") or ""
        )
        trig_excerpt = " ".join(str(_safe(str(raw_trig))).split())[:60]
        change = f"oq_defer {qid} trigger: {trig_excerpt}"
    elif ev.get("fields"):
        change = ", ".join(f"{k}={v}" for k, v in sorted(ev["fields"].items()))
    actor = ev.get("actor") or {}
    who = " ".join(
        str(x)
        for x in (
            actor.get("tool"),
            actor.get("model"),
            "by-human" if actor.get("by_human") else None,
        )
        if x
    )
    raw_msg = ev.get("message")
    if isinstance(raw_msg, dict):
        msg = _safe(json.dumps(raw_msg, sort_keys=True, ensure_ascii=False))
    elif raw_msg is None:
        msg = ""
    else:
        msg = str(raw_msg)
    if rename_map and msg:
        # Display only: the stored message keeps the historical filename (AC-10, AC-41 case 4).
        msg = _safe(_apply_rename_map(msg, rename_map))
    if op == "review":
        raw_fs = ev.get("findings_summary")
        if isinstance(raw_fs, str) and raw_fs.strip():
            fs_clean = " ".join(str(_safe(raw_fs)).split())
            if fs_clean not in msg:
                msg = f"{msg} | summary: {fs_clean}" if msg else f"summary: {fs_clean}"
    parts = [f"{ev.get('seq', '-'):>4}", f"{when:<25}", f"{op:<10}"]
    tail = "  ".join(x for x in (change, who, msg) if x)
    return "  ".join(parts) + ("  " + tail if tail else "")


def render_history_human(
    result: CommandResult, *, rename_map: Optional[Dict[str, str]] = None
) -> str:
    """Render a `show_history` result as one table per artifact, one row per event.

    A history message citing a renamed historical filename is displayed with the artifact's
    current filename (spec `45xew-rij49` AC-41 case 4). ``rename_map`` defaults to the map
    `show_history` attached to ``result``.
    """
    if rename_map is None:
        rename_map = getattr(result, _RENAME_MAP_ATTR, None)
    lines: List[str] = []
    for rec in result.data.get("records", []):
        lines.append(
            f"== {rec.get('path') or rec['id6']} ({rec['id6']}, status {rec.get('status') or '-'})"
        )
        if rec.get("defect"):
            lines.append(f"   invalid record: {rec['defect']}")
            continue
        events = rec.get("history", [])
        if not events:
            lines.append("   (no history recorded)")
        else:
            lines.append(f"{'seq':>4}  {'at':<25}  {'op':<10}  detail")
            lines.extend(_fmt_event_row(ev, rename_map) for ev in events)
        runs_info = rec.get("runs")
        if isinstance(runs_info, dict):
            lines.append(render_artifact_runs_human(runs_info))
    if not result.data.get("records"):
        lines.append(f"no artifact history for '{result.data.get('selector')}'")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------------------------------
# aw index rebuild and the typed-spelling refresh
# --------------------------------------------------------------------------------------------------


def _cache_paths(state_root: Path) -> List[Path]:
    db = state_root / "index.db"
    return [
        db,
        Path(str(db) + "-wal"),
        Path(str(db) + "-shm"),
        Path(str(db) + "-journal"),
    ]


def _has_any_record_root(ctx: MetaContext) -> bool:
    """Return True when the records root or any extra `selectors.record_dirs` root exists."""
    if ctx.records_root.is_dir():
        return True
    from agent_workflows import selectors as _sel

    rec_resolved = ctx.records_root.resolve()
    for rtype in (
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
        for d in _sel.record_dirs(ctx.repo_root, rtype):
            try:
                d_res = d.resolve()
            except OSError:
                continue
            if (
                d_res != rec_resolved
                and not d_res.is_relative_to(rec_resolved)
                and d.is_dir()
            ):
                return True
    return False


def index_rebuild(repo_root: Path, *, explicit_dir: bool = False) -> CommandResult:
    """Delete the cache and rebuild it from empty through `artifact_meta` (4.5).

    Writes no tracked file: the cache lives under the gitignored state root. Reports the counts of
    artifacts, walkthroughs, review files, events, and valid and invalid records. An invalid record
    is a FINDING (exit 1) naming the record, because the rebuild itself succeeded.

    With no records directory it refuses. The recovery advice comes from
    `project_context.nonsurveyable_root_refusal`, so an explicit `--dir` inside a project is never
    told to run `aw install .`, which would nest a new project there (plan 16dod-nop82).
    """
    ctx = meta_context(repo_root)
    if not _has_any_record_root(ctx):
        from agent_workflows.project_context import nonsurveyable_root_refusal

        summary = "no records directory to index; this is not an aw project (run `aw install .`)"
        next_actions = [NextAction(command="aw install .")]
        refusal = nonsurveyable_root_refusal(
            "index rebuild", ctx.repo_root, explicit_dir=explicit_dir
        )
        if explicit_dir and not refusal.may_proceed:
            summary = f"no records directory to index; {refusal.summary}"
            next_actions = [
                NextAction(command=n.command, description=n.description)
                for n in refusal.next_actions
            ]
        return CommandResult(
            command="index rebuild",
            status="cannot-run",
            exit_code=2,
            summary=summary,
            diagnostics=[
                Diagnostic(
                    location=".aw/records",
                    rule="records-dir-missing",
                    detail="the records directory does not exist",
                    severity="error",
                )
            ],
            verified=False,
            complete=False,
            next_actions=next_actions,
        )
    for p in _cache_paths(ctx.state_root):
        with contextlib.suppress(FileNotFoundError):
            if p.is_dir():
                import shutil

                shutil.rmtree(p)
            else:
                p.unlink()
    try:
        conn = _meta.open_cache(ctx.records_root, ctx.state_root)
    except Exception as exc:  # cannot-run: the cache could not be created at all
        return CommandResult(
            command="index rebuild",
            status="cannot-run",
            exit_code=2,
            summary=f"cannot rebuild the metadata cache: {exc}",
            verified=False,
            complete=False,
        )
    try:
        _meta.check_freshness(
            conn, ctx.records_root, force=True, repo_root=ctx.repo_root
        )
        run_res = _meta.refresh_run_index(conn, ctx.repo_root, force=True)

        def one(sql: str) -> int:
            row = conn.execute(sql).fetchone()
            return int(row[0] or 0) if row else 0

        counts = {
            "artifacts": one(
                "SELECT COUNT(*) FROM artifacts WHERE type != 'walkthrough'"
            ),
            "walkthroughs": one(
                "SELECT COUNT(*) FROM artifacts WHERE type = 'walkthrough'"
            ),
            "review_files": one("SELECT COUNT(*) FROM review_files"),
            "events": one("SELECT COUNT(*) FROM events"),
            "valid": one(
                "SELECT COUNT(*) FROM artifacts WHERE valid = 1 AND defect IS NULL"
            ),
            "invalid": one(
                "SELECT COUNT(*) FROM artifacts WHERE valid = 0 OR defect IS NOT NULL"
            ),
        }
        invalid_rows = conn.execute(
            "SELECT id6, path, defect FROM artifacts WHERE valid = 0 OR defect IS NOT NULL "
            "ORDER BY path"
        ).fetchall()
        in_memory = not (ctx.state_root / "index.db").is_file()
    finally:
        conn.close()

    try:
        cache_rel = (ctx.state_root / "index.db").relative_to(ctx.repo_root).as_posix()
    except ValueError:
        cache_rel = (ctx.state_root / "index.db").as_posix()
    runs_indexed = int(run_res.runs_indexed)
    runs_root_display = str(run_res.runs_root)
    run_coverage_status = str(run_res.coverage_status)
    incomplete_runs_list = [r.to_dict() for r in run_res.incomplete_runs]

    diags = [
        Diagnostic(
            location=str(r[1] or r[0]),
            rule="invalid-record",
            detail=_safe(f"{r[0]}: {r[2]}"),
            severity="error",
        )
        for r in invalid_rows
    ]
    for inc in run_res.incomplete_runs:
        inc_loc = (
            f"{runs_root_display}/{inc.run_id}" if runs_root_display else inc.run_id
        )
        diags.append(
            Diagnostic(
                location=inc_loc,
                rule="run-index.incomplete-run",
                detail=_safe(f"{inc.run_id}: {inc.reason}"),
                severity="warning",
            )
        )

    data: Dict[str, Any] = {
        **counts,
        "cache": cache_rel,
        "in_memory_fallback": in_memory,
        "runs_indexed": runs_indexed,
        "runs_root": runs_root_display,
        "run_coverage_status": run_coverage_status,
    }
    if incomplete_runs_list:
        data["incomplete_runs"] = incomplete_runs_list

    evidence = [Evidence(key=k, value=v, status="verified") for k, v in counts.items()]
    evidence.append(Evidence(key="runs_indexed", value=runs_indexed, status="verified"))
    evidence.append(
        Evidence(key="runs_root", value=runs_root_display, status="verified")
    )
    evidence.append(
        Evidence(
            key="run_coverage_status", value=run_coverage_status, status="verified"
        )
    )
    if incomplete_runs_list:
        evidence.append(
            Evidence(
                key="incomplete_runs",
                value=len(incomplete_runs_list),
                status="unverified",
                detail=", ".join(str(r["run_id"]) for r in incomplete_runs_list),
            )
        )

    run_part = (
        f"runs: {runs_indexed} ({run_coverage_status}, runs_root: {runs_root_display})"
    )
    if incomplete_runs_list:
        run_part += f", incomplete_runs: {len(incomplete_runs_list)}"
    summary = (
        f"rebuilt {cache_rel}: {counts['artifacts']} artifacts, {counts['walkthroughs']} "
        f"walkthroughs, {counts['review_files']} review files, {counts['events']} events; "
        f"valid: {counts['valid']}, invalid: {counts['invalid']}; {run_part}"
    )
    if any(d.severity == "error" for d in diags):
        return CommandResult(
            command="index rebuild",
            status="findings",
            exit_code=1,
            summary=summary,
            diagnostics=diags,
            evidence=evidence,
            data=data,
            repo_root=ctx.repo_root,
            next_actions=[NextAction(command="aw show <id6> --history")],
        )
    return CommandResult(
        command="index rebuild",
        status="ok",
        exit_code=0,
        summary=summary,
        diagnostics=diags,
        evidence=evidence,
        data=data,
        repo_root=ctx.repo_root,
    )


# --------------------------------------------------------------------------------------------------
# aw index plans|research|prompts|all and aw research index (spec 45xew-rij49 4.5, IPD 37koj-qic33)
# --------------------------------------------------------------------------------------------------

# The clean lines the per-type `run_index --check` printed, kept byte-identical for scripts.
_INDEX_ALIAS_CLEAN: Dict[str, str] = {
    "plans": "plans index --check: clean",
    "research": "index --check: clean",
    "prompts": "prompts index --check: clean",
    "all": "all index --check: clean",
}


def _index_alias_drift(args: Any, artifact_type: str) -> List[Any]:
    """The surviving (non-INDEX) drift classes the typed `--check` gated before (`64bot-hey12` OQ-01).

    Each type's directory is resolved by the same resolver its `run_index` used, so `--check` reads
    the tree it always read and reports what `aw check <type> --all` reports from `check_drift`.
    The INDEX drift classes are gone from every `check_drift` (Orders 224 and 229): no command
    writes an INDEX file any more, so a missing or stale one is not drift `aw index <type>` can
    repair (OQ-01: "the non-INDEX drift classes").
    """
    from agent_workflows import check_engine as _ce
    from agent_workflows import plans_index as _pidx
    from agent_workflows import prompts_index as _pridx
    from agent_workflows import research_index as _ridx

    if artifact_type == "plans":
        repo_root, root = _pidx._dirs(args)
        found = _pidx.check_drift(repo_root, root)
    elif artifact_type == "research":
        repo_root, root = _ridx._roots(args)
        found = _ridx.check_drift(repo_root, root)
    elif artifact_type == "prompts":
        repo_root, root = _pridx._dirs(args)
        found = _pridx.check_drift(repo_root, root)
    else:
        return []
    return [_ce.enrich_drift(d) for d in found]


def _index_alias_check(
    args: Any, repo_root: Path, artifact_type: str, spelling: str
) -> CommandResult:
    from agent_workflows import agent_schema as _schema
    from agent_workflows import artifact_core as _core

    # `aw index all --check` reports in the order and shape the per-type loop it replaced used:
    # plans, prompts, research, one human block each, and a `by_type` summary.
    types = (
        ("plans", "prompts", "research") if artifact_type == "all" else (artifact_type,)
    )
    drift: List[Any] = []
    human = ""
    by_type: Dict[str, Dict[str, Any]] = {}
    for t in types:
        found = _index_alias_drift(args, t)
        rc_t = _core.drift_exit_code(found)
        by_type[t] = {
            "status": "conforms" if rc_t == 0 else "findings",
            "exit_code": rc_t,
            "findings": len(found),
        }
        if found:
            human += "".join(f"{d.location}: {d.rule}: {d.detail}\n" for d in found)
        else:
            human += _INDEX_ALIAS_CLEAN.get(t, f"{spelling} --check: clean") + "\n"
        drift.extend(found)
    exit_code = _core.drift_exit_code(drift)
    clean = _INDEX_ALIAS_CLEAN.get(artifact_type, f"{spelling} --check: clean")
    summary = (
        clean
        if not drift
        else f"{len(drift)} finding(s) detected across {artifact_type}"
    )
    data: Dict[str, Any] = {"target": artifact_type, "human_rendered": human}
    if artifact_type == "all":
        data["by_type"] = by_type
    return CommandResult(
        command="index",
        target=artifact_type,
        status="conforms" if exit_code == 0 else "findings",
        exit_code=exit_code,
        summary=summary,
        diagnostics=[
            Diagnostic(
                location=_schema.normalize_repo_path(d.location, repo_root),
                rule=d.rule,
                detail=d.detail,
                severity=d.severity or "error",
                fix=d.recovery or None,
            )
            for d in drift
        ],
        data=data,
        repo_root=repo_root,
        verified=True,
        complete=True,
    )


def index_alias(
    args: Any,
    *,
    artifact_type: Optional[str] = None,
    spelling: Optional[str] = None,
) -> int:
    """Serve `aw index plans|research|prompts|all` and `aw research index` as aliases (4.5).

    Without `--check` this runs `aw index rebuild` and exits as it does. `--limit` is accepted and
    ignored. With `--check` it runs the surviving content drift rules of the type and exits as
    `aw check <type> --all` would on them (`64bot-hey12` OQ-01); it does not touch the cache. Either way
    one information line names the alias: an `info` diagnostic under `--agent`/`--json`, a stderr
    line for a human. Writes no tracked file and no INDEX file.
    """
    from agent_workflows import selectors as _idx_sel
    from agent_workflows.project_context import resolve_verb_repo_root
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import select_output

    t = artifact_type or getattr(args, "resolved_type", None) or "all"
    said = spelling or f"aw index {t}"
    notice = f"`{said}` is an alias of `aw index rebuild`; INDEX files are no longer generated"
    ctx = select_output(args)
    try:
        idx_spec = _idx_sel.parse_selector_namespace(args)
    except ValueError as exc:
        err_msg = str(exc)
        if ctx.is_agent or ctx.is_json:
            err_res = CommandResult(
                command=said,
                status="cannot-run",
                exit_code=2,
                summary=err_msg,
            )
            return get_renderer(ctx).emit(err_res, ctx)
        from agent_workflows.term import Term

        Term(stream=ctx.stderr).status("fail", f"{said}: {err_msg}")
        return 2

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    if getattr(args, "check", False):
        result = _index_alias_check(args, repo_root, t, said)
    else:
        result = index_rebuild(repo_root, explicit_dir=bool(getattr(args, "dir", None)))
    sel_notice = (
        "selector flags are accepted and ignored by `aw index`; "
        "use `aw find` to list and filter records"
    )
    if ctx.is_human:
        with contextlib.suppress(BrokenPipeError, OSError):
            ctx.stderr.write(notice + "\n")
            if not idx_spec.is_empty:
                ctx.stderr.write(sel_notice + "\n")
            ctx.stderr.flush()
    else:
        result.data.pop("human_rendered", None)
        if not idx_spec.is_empty:
            result.diagnostics.insert(
                0,
                Diagnostic(
                    location=said,
                    rule="index-selector-ignored",
                    detail=sel_notice,
                    severity="info",
                ),
            )
        result.diagnostics.insert(
            0,
            Diagnostic(
                location=said,
                rule="index-alias",
                detail=notice,
                severity="info",
            ),
        )
    return get_renderer(ctx).emit(result, ctx)


# --------------------------------------------------------------------------------------------------
# aw check meta (spec 45xew-rij49 4.6)
# --------------------------------------------------------------------------------------------------

_ISO_DAY_RE = re.compile(r"\A(\d{4})-(\d{2})-(\d{2})\Z")
_COMPACT_DAY_RE = re.compile(r"\A(\d{4})(\d{2})(\d{2})\Z")

_TRACKED_RECORD_TOP_DIRS = frozenset(
    (
        "plans",
        "specs",
        "prompts",
        "backlog",
        "research",
        "releases",
        "walkthroughs",
        "roadmaps",
    )
)

_TYPE_TO_PLURAL: Dict[str, str] = {
    "ipd": "plans",
    "prompt": "prompts",
    "spec": "specs",
    "backlog": "backlog",
}


def _display_location(path: Path, ctx: MetaContext, fallback: str) -> str:
    """Return a repo-relative POSIX path when ``path`` sits under ``ctx.repo_root``."""
    try:
        return path.resolve().relative_to(ctx.repo_root.resolve()).as_posix()
    except (ValueError, OSError):
        return fallback


def _extract_record_parts(rel_path: str) -> Tuple[str, Tuple[str, ...]]:
    """Return ``(top_dir, parts_from_top_dir)`` for a records-relative or ``@repo/`` path."""
    norm = str(rel_path).replace("\\", "/")
    if norm.startswith("@repo/"):
        norm = norm[len("@repo/") :]
    for prefix in (".aw/records/", ".agents/docs/", ".agents/"):
        if norm.startswith(prefix):
            norm = norm[len(prefix) :]
            break
    parts = tuple(p for p in norm.split("/") if p)
    return (parts[0] if parts else ""), parts


def _normalize_iso_day(value: Any) -> Optional[str]:
    """Normalize ``YYYYMMDD`` or ``YYYY-MM-DD`` to ``YYYY-MM-DD``; return None otherwise."""
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    m_iso = _ISO_DAY_RE.match(s)
    if m_iso:
        return s
    m_cmp = _COMPACT_DAY_RE.match(s)
    if m_cmp:
        return f"{m_cmp.group(1)}-{m_cmp.group(2)}-{m_cmp.group(3)}"
    return None


def _norm_opt_str(value: Any) -> Optional[str]:
    """Normalize an optional metadata scalar string, treating blank/null/none as None."""
    if value is None:
        return None
    s = str(value).strip()
    if not s or s.lower() in ("none", "null", "n/a"):
        return None
    return s


def _is_log_format_repo(repo_root: Path) -> bool:
    """True when ``repo_root`` declares metadata_schema >= 2 (post-cutover log format)."""
    from agent_workflows.migrations import chain as _chain

    with contextlib.suppress(Exception):
        ver = _chain.read_metadata_schema(repo_root)
        return ver is not None and ver >= 2
    return False


def _parse_log_backed_mirror(
    text: str, art_type: str
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Parse a log-backed record's in-file mirror through `artifact_meta`.

    Returns ``(in_file_id, in_file_status, parse_error)``. If the strict mirror parser fails,
    `artifact_meta.read_text` supplies whatever key is still readable so a broken status line
    does not falsely report id drift (and vice versa).
    """
    try:
        if art_type == "prompt":
            m = _meta.parse_staged_prompt_mirror(text)
        elif art_type in ("walkthrough", "roadmap"):
            m = _meta.parse_walkthrough_mirror(text)
        else:
            m = _meta.parse_artifact_mirror(
                text, allow_statusless=(art_type == "research")
            )
        return m.get("id"), m.get("status"), None
    except ValueError as exc:
        fb = _meta.read_text(text, record_type=art_type)
        return (fb.id6 or None), fb.status, str(exc)


def _check_disposition_drift(
    st: Any, top_dir: str, rel_parts: Tuple[str, ...]
) -> Optional[str]:
    """Compare a record's directory disposition against its status; return detail or None."""
    from agent_workflows import plans as _plans
    from agent_workflows import record_placement as _rp
    from agent_workflows import research_contract as _rc

    if st.type in _TYPE_TO_PLURAL:
        plural = _TYPE_TO_PLURAL[st.type]
        eff_status = st.status
        if eff_status is None and st.type == "ipd" and st.legacy_raw_status:
            first_tok = st.legacy_raw_status.strip().split()[0]
            eff_status = _plans.normalize_status(first_tok)
        if not eff_status:
            return None
        expected = _rp.target_subdir(plural, eff_status)
        if not expected:
            return None
        actual = rel_parts[1] if len(rel_parts) >= 3 else ""
        if st.type == "spec" and actual == "candidates" and eff_status == "draft":
            return None
        if actual != expected:
            return (
                f"disposition directory {actual or '<root>'!r} disagrees with "
                f"status {eff_status!r} (expected {expected!r})"
            )
        return None

    if st.type == "research" and st.status:
        eff_status = _rc.STATUS_NORMALIZATIONS.get(st.status, st.status)
        subdir = rel_parts[1] if len(rel_parts) >= 3 else ""
        if eff_status in _rc.HOT_STATUSES and subdir in ("reference", "archive"):
            return (
                f"research status {eff_status!r} expects hot root under research/, "
                f"found under research/{subdir}/"
            )
        if eff_status in _rc.SHARDED_STATUSES and subdir != eff_status:
            return (
                f"research status {eff_status!r} expects research/{eff_status}/, "
                f"found {subdir or '<root>'!r}"
            )
    return None


def _check_research_facets(st: Any, fname: str, repo_root: Path) -> Optional[str]:
    """Compare research filename facets (order, model, kind) against cached metadata."""
    from agent_workflows import artifact_naming as _naming
    from agent_workflows import research_contract as _rc

    if _naming.parse_legacy_timestamp(fname):
        return None

    rname, rerr = _rc.parse_name(fname, repo_root=repo_root)
    if rname is None:
        if _naming.parse_attributed(fname) is not None:
            return (
                f"research filename facets invalid: {rerr.message if rerr else fname}"
            )
        return None

    mismatches: List[str] = []

    # order
    fname_ord = int(rname.order)
    f_ord = st.fields.get("order")
    exp_ord: Optional[int] = None
    if f_ord is not None and str(f_ord).strip() != "":
        with contextlib.suppress(ValueError, TypeError):
            exp_ord = int(f_ord)
    elif st.order_nn is not None:
        exp_ord = st.order_nn
    if exp_ord is not None and fname_ord != exp_ord:
        mismatches.append(f"order filename={fname_ord:02d} cached={exp_ord:02d}")

    # model
    raw_mod = _norm_opt_str(st.fields.get("model"))
    exp_mod: Optional[str] = None
    if raw_mod is not None:
        mres = _rc.normalize_model(raw_mod, repo_root=repo_root)
        exp_mod = mres.value if mres.ok else raw_mod.lower()
    if rname.model != exp_mod:
        mismatches.append(f"model filename={rname.model!r} cached={exp_mod!r}")

    # kind
    raw_kind = _norm_opt_str(st.fields.get("research_kind"))
    exp_kind: Optional[str] = None
    if raw_kind is not None:
        kres = _rc.normalize_kind(raw_kind)
        exp_kind = kres.value if kres.ok else raw_kind.lower()
    if exp_kind is not None and rname.kind != exp_kind:
        mismatches.append(f"kind filename={rname.kind!r} cached={exp_kind!r}")

    if mismatches:
        return "research filename facet drift: " + "; ".join(mismatches)
    return None


def _check_finalized_evidence_integrity(
    text: str,
    finalized_rows: Sequence[Mapping[str, Any]],
    *,
    state: Any = None,
    path: Optional[Path] = None,
) -> List[str]:
    """Compare on-disk plan E-*/V-* items and normalized evidence digests against finalized rows.

    Returns one human-readable discrepancy detail per post-finalize addition, deletion,
    duplicate item ID, item_kind mismatch, evidence_present mismatch, or SHA-256 digest
    mismatch (spec `34yef-mak44` R-08). Never mutates disk state.
    """
    body_items = _meta.extract_plan_items_from_text(text, state=state, path=path)
    body_by_id: Dict[str, List[Dict[str, Any]]] = {}
    for item in body_items:
        iid = str(item["item_id"])
        body_by_id.setdefault(iid, []).append(item)

    details: List[str] = []
    for iid, entries in body_by_id.items():
        if len(entries) > 1:
            details.append(
                f"duplicate item {iid}: appears {len(entries)} times in plan body after finalize"
            )

    finalized_by_id: Dict[str, Mapping[str, Any]] = {}
    for row in finalized_rows:
        iid = str(row["item_id"])
        finalized_by_id[iid] = row
        entries = body_by_id.get(iid)
        if not entries:
            details.append(
                f"deleted item {iid}: present in finalize record but missing from plan body"
            )
            continue
        cur = entries[0]
        fin_kind = str(row["item_kind"])
        cur_kind = str(cur["item_kind"])
        if cur_kind != fin_kind:
            details.append(
                f"item {iid}: item_kind changed after finalize "
                f"(finalize={fin_kind!r}, body={cur_kind!r})"
            )
            continue
        if fin_kind == "validation":
            fin_present = bool(row.get("evidence_present"))
            cur_present = bool(cur.get("evidence_present"))
            if cur_present != fin_present:
                details.append(
                    f"item {iid}: evidence_present changed after finalize "
                    f"(finalize={fin_present}, body={cur_present})"
                )
            else:
                fin_digest = row.get("evidence_digest")
                cur_digest = cur.get("evidence_digest")
                if cur_digest != fin_digest:
                    details.append(
                        f"item {iid}: Observed evidence digest changed after finalize "
                        f"(finalize={fin_digest!r}, body={cur_digest!r})"
                    )

    for iid in body_by_id:
        if iid not in finalized_by_id:
            details.append(
                f"added item {iid}: present in plan body but absent from finalize record"
            )

    return details


def check_meta(repo_root: Path) -> CommandResult:
    """Run all spec `45xew-rij49` 4.6 metadata mirror and drift checks over `artifact_meta.query`.

    In phase B (legacy format), rows that require event logs (`logged-path` and `orphan-record`)
    are reported explicitly as `not-applicable (legacy format)` instead of being skipped silently.
    Exit codes: 0 clean, 1 findings, 2 cannot-run.
    """
    from agent_workflows import artifact_naming as _naming
    from agent_workflows import layout as _layout

    ctx = meta_context(repo_root)
    if not _has_any_record_root(ctx):
        return CommandResult(
            command="check meta",
            status="cannot-run",
            exit_code=2,
            summary="no records directory to check; this is not an aw project (run `aw install .`)",
            diagnostics=[
                Diagnostic(
                    location=".aw/records",
                    rule="records-dir-missing",
                    detail="the records directory does not exist",
                    severity="error",
                )
            ],
            verified=False,
            complete=False,
            next_actions=[NextAction(command="aw install .")],
            repo_root=ctx.repo_root,
        )

    try:
        rows = _meta.query(project_context=ctx, include_fields=True)
    except Exception as exc:
        return CommandResult(
            command="check meta",
            status="cannot-run",
            exit_code=2,
            summary=f"cannot query metadata cache: {_safe(str(exc))}",
            verified=False,
            complete=False,
            next_actions=[NextAction(command="aw index rebuild")],
            repo_root=ctx.repo_root,
        )

    log_format_repo = _is_log_format_repo(ctx.repo_root)
    not_applicable: List[Dict[str, str]] = []
    if not log_format_repo:
        not_applicable = [
            {"row": "logged-path", "status": "not-applicable (legacy format)"},
            {"row": "orphan-record", "status": "not-applicable (legacy format)"},
        ]

    skip_names = set(_layout.RECORD_SCAN_SKIP_NAMES)
    kept: List[Any] = []
    for st in rows:
        if not st.path:
            continue
        fname = Path(st.path).name
        if fname in skip_names:
            continue
        top_dir, _ = _extract_record_parts(st.path)
        if top_dir not in _TRACKED_RECORD_TOP_DIRS:
            continue
        kept.append(st)

    assessment_ids: Set[str] = {
        st.id6
        for st in kept
        if st.type == "research" and st.fields.get("research_kind") == "assessment"
    }

    # Read cached review_files, reviews, files, artifact_paths, and finalized plan_items
    # from the already-fresh SQLite cache in one pass.
    review_files_rows: List[Tuple[str, str, Optional[str], int, int]] = []
    legacy_review_rounds: Dict[str, List[int]] = {}
    logged_review_rounds: Dict[Tuple[str, Optional[str]], List[int]] = {}
    md_file_ids: Set[str] = set()
    load_error_files: List[Tuple[str, str, Optional[str], str]] = []
    latest_logged_path: Dict[str, str] = {}
    finalized_items_by_id6: Dict[str, List[Dict[str, Any]]] = {}

    conn = _meta.open_cache(ctx.records_root, ctx.state_root)
    try:
        review_files_rows = conn.execute(
            "SELECT path, subject_id6, review_ref, round_count, parse_ok "
            "FROM review_files ORDER BY path"
        ).fetchall()
        for src_path, rnd in conn.execute(
            "SELECT source_path, round FROM reviews WHERE source_path != '' ORDER BY source_path, seq"
        ).fetchall():
            if rnd is not None:
                legacy_review_rounds.setdefault(str(src_path), []).append(int(rnd))
        for sid, rref, rnd, rkind in conn.execute(
            "SELECT subject_id6, review_ref, round, review_kind "
            "FROM reviews WHERE source_path = '' ORDER BY subject_id6, seq"
        ).fetchall():
            if rnd is not None:
                if rkind == "refinement" and rref in assessment_ids:
                    continue
                logged_review_rounds.setdefault((str(sid), rref), []).append(int(rnd))
        for fpath, frole, fid6, ferr in conn.execute(
            "SELECT path, file_role, id6, load_error FROM files"
        ).fetchall():
            if frole in ("artifact", "walkthrough") and fid6:
                abs_f = _meta.source_path(fpath, ctx.records_root, ctx.repo_root)
                if abs_f.is_file():
                    md_file_ids.add(fid6)
            if ferr:
                load_error_files.append((fpath, frole or "", fid6, ferr))
        if log_format_repo:
            for aid6, apath in conn.execute(
                "SELECT id6, path FROM artifact_paths ORDER BY id6, seq"
            ).fetchall():
                if apath:
                    latest_logged_path[aid6] = apath
        for pid6, item_id, item_kind, ev_present, ev_digest in conn.execute(
            "SELECT id6, item_id, item_kind, evidence_present, evidence_digest "
            "FROM plan_items WHERE source = 'finalize' ORDER BY id6, ordinal"
        ).fetchall():
            finalized_items_by_id6.setdefault(str(pid6), []).append(
                {
                    "item_id": str(item_id),
                    "item_kind": str(item_kind),
                    "evidence_present": (
                        bool(ev_present) if ev_present is not None else None
                    ),
                    "evidence_digest": (
                        str(ev_digest) if ev_digest is not None else None
                    ),
                }
            )
    finally:
        conn.close()

    diagnostics: List[Diagnostic] = []
    meta_dir = ctx.records_root / "meta"

    def _add(loc: str, rule: str, detail: str) -> None:
        diagnostics.append(
            Diagnostic(
                location=loc,
                rule=rule,
                detail=_safe(detail),
                severity="error",
            )
        )

    for st in kept:
        abs_p = _meta.source_path(st.path, ctx.records_root, ctx.repo_root)
        loc = _display_location(abs_p, ctx, st.path)
        top_dir, rel_parts = _extract_record_parts(st.path)
        fname = abs_p.name
        has_log = (meta_dir / f"{st.id6}.jsonl").is_file()

        if abs_p.is_file():
            md_file_ids.add(st.id6)
            text = abs_p.read_text(encoding="utf-8", errors="replace")
        else:
            text = None

        in_file: Optional[Any] = None

        # 1 & 2. In-file id mirror and status mirror
        if text is not None:
            if has_log:
                file_id, file_status, mirror_err = _parse_log_backed_mirror(
                    text, st.type
                )
                if not file_id or file_id != st.id6:
                    _add(
                        loc,
                        "meta.id-mirror-drift",
                        f"in-file id mirror {file_id!r} disagrees with log id {st.id6!r}"
                        + (f" ({mirror_err})" if mirror_err else ""),
                    )
                if st.type not in ("walkthrough", "roadmap"):
                    if file_status != st.status:
                        _add(
                            loc,
                            "meta.status-mirror-drift",
                            f"in-file status mirror {file_status!r} disagrees with log status {st.status!r}"
                            + (f" ({mirror_err})" if mirror_err else ""),
                        )
            else:
                in_file = _meta.read_text(text, record_type=st.type)
                file_id = in_file.id6 or None
                if not file_id or file_id != st.id6:
                    _add(
                        loc,
                        "meta.id-mirror-drift",
                        f"in-file id mirror {file_id!r} disagrees with cached id {st.id6!r}",
                    )
                if st.type not in ("walkthrough", "roadmap"):
                    if st.status is not None:
                        if in_file.status != st.status:
                            _add(
                                loc,
                                "meta.status-mirror-drift",
                                f"in-file status mirror {in_file.status!r} disagrees with cached status {st.status!r}",
                            )
                    else:
                        _add(
                            loc,
                            "meta.status-mirror-drift",
                            f"in-file status mirror is missing or non-canonical ({st.legacy_raw_status!r})",
                        )

        # 3-7. Filename Set, NN, id6, date, and D177 facets (through artifact_naming)
        if not _naming.parse_legacy_timestamp(fname):
            parsed = _naming.parse_attributed(fname)
            if parsed is not None:
                # 3. Filename Set
                if st.set_id and parsed.set != st.set_id:
                    _add(
                        loc,
                        "meta.filename-set-drift",
                        f"filename Set {parsed.set!r} disagrees with cached set {st.set_id!r}",
                    )
                elif (
                    not has_log
                    and st.legacy_raw_set
                    and not st.legacy_raw_set.startswith(("`", "'", '"'))
                    and parsed.set != st.legacy_raw_set
                ):
                    _add(
                        loc,
                        "meta.filename-set-drift",
                        f"filename Set {parsed.set!r} disagrees with declared Set {st.legacy_raw_set!r}",
                    )

                # 4. Filename NN (non-research; research order belongs to research facet row)
                if st.type != "research":
                    fname_nn = int(parsed.nn)
                    f_ord = st.fields.get("order")
                    exp_ord: Optional[int] = None
                    if f_ord is not None and str(f_ord).strip() != "":
                        with contextlib.suppress(ValueError, TypeError):
                            exp_ord = int(f_ord)
                    elif st.order_nn is not None:
                        exp_ord = st.order_nn
                    if exp_ord is not None and fname_nn != exp_ord:
                        _add(
                            loc,
                            "meta.filename-order-drift",
                            f"filename order {fname_nn:02d} disagrees with cached order {exp_ord:02d}",
                        )

                # 5. Filename id6
                if parsed.id6 != st.id6:
                    _add(
                        loc,
                        "meta.filename-id-drift",
                        f"filename id6 {parsed.id6!r} disagrees with cached id {st.id6!r}",
                    )

                # 6. Filename date (never compared against created_day or UTC at)
                parsed_iso = f"{parsed.date[:4]}-{parsed.date[4:6]}-{parsed.date[6:8]}"
                exp_date = _normalize_iso_day(st.filename_date)
                if exp_date and parsed_iso != exp_date:
                    _add(
                        loc,
                        "meta.filename-date-drift",
                        f"filename date {parsed_iso!r} disagrees with filename_date {exp_date!r}",
                    )
                elif not has_log and st.type != "research" and in_file is not None:
                    file_date = _normalize_iso_day(in_file.fields.get("date"))
                    if file_date and parsed_iso != file_date:
                        _add(
                            loc,
                            "meta.filename-date-drift",
                            f"filename date {parsed_iso!r} disagrees with declared Date {file_date!r}",
                        )

                # 7. D177 attribution facets (ace, model) on non-research artifacts
                if st.type != "research":
                    exp_ace = _norm_opt_str(st.fields.get("ace"))
                    exp_model = _norm_opt_str(st.fields.get("model"))
                    d177_diffs: List[str] = []
                    if (parsed.ace or None) != exp_ace:
                        d177_diffs.append(
                            f"ace filename={parsed.ace!r} cached={exp_ace!r}"
                        )
                    if (parsed.model or None) != exp_model:
                        d177_diffs.append(
                            f"model filename={parsed.model!r} cached={exp_model!r}"
                        )
                    if d177_diffs:
                        _add(
                            loc,
                            "meta.filename-d177-drift",
                            "D177 filename facet drift: " + "; ".join(d177_diffs),
                        )

        # 8. Research filename facets (order, model, kind)
        if st.type == "research":
            res_err = _check_research_facets(st, fname, ctx.repo_root)
            if res_err:
                _add(loc, "meta.research-facet-drift", res_err)

        # 9. Disposition directory against status
        disp_err = _check_disposition_drift(st, top_dir, rel_parts)
        if disp_err:
            _add(loc, "meta.disposition-drift", disp_err)

        # 12 & 13. Log-format-only checks (logged path and orphan record)
        if log_format_repo:
            if has_log:
                logged_p = latest_logged_path.get(st.id6)
                if logged_p and not abs_p.is_file():
                    _add(
                        loc,
                        "meta.path-drift",
                        f"logged path {logged_p!r} does not exist on disk",
                    )
                elif logged_p and logged_p != st.path:
                    _add(
                        loc,
                        "meta.path-drift",
                        f"logged path {logged_p!r} disagrees with discovered path {st.path!r}",
                    )
            else:
                _add(
                    loc,
                    "meta.orphan-record",
                    f"record {st.id6} has no metadata log at meta/{st.id6}.jsonl",
                )

        # 14. Post-finalize evidence integrity check (spec 34yef-mak44 R-08)
        if (
            st.type == "ipd"
            and st.status == "executed"
            and text is not None
            and st.id6 in finalized_items_by_id6
        ):
            for detail in _check_finalized_evidence_integrity(
                text,
                finalized_items_by_id6[st.id6],
                state=st,
                path=abs_p,
            ):
                _add(loc, "evidence-changed-after-finalize", detail)

    # 10. Review rounds against cached review rows (4.1a K4, 4.6)
    seen_review_bindings: Set[Tuple[str, Optional[str]]] = set()
    for rf_path, sid, rref, _rcnt, _pok in review_files_rows:
        binding = (sid, rref)
        seen_review_bindings.add(binding)
        abs_rf = _meta.source_path(rf_path, ctx.records_root, ctx.repo_root)
        rf_loc = _display_location(abs_rf, ctx, rf_path)
        if not abs_rf.is_file():
            continue
        rf_text = abs_rf.read_text(encoding="utf-8", errors="replace")
        file_rounds = [
            r.number for r in review_findings.parse_review_text(rf_text).rounds
        ]
        subject_has_log = (meta_dir / f"{sid}.jsonl").is_file()
        if subject_has_log:
            expected_rounds = logged_review_rounds.get(binding, [])
            # Legacy single-round review files with no explicit `## Round N` heading
            # represent an implicit round [1], matching artifact_meta and m0001_convert.
            effective_file_rounds = (
                file_rounds if file_rounds else ([1] if expected_rounds == [1] else [])
            )
            if (
                len(file_rounds) != len(set(file_rounds))
                or len(expected_rounds) != len(set(expected_rounds))
                or sorted(effective_file_rounds) != sorted(expected_rounds)
            ):
                _add(
                    rf_loc,
                    "meta.review-rounds-drift",
                    f"review rounds {file_rounds} disagree with logged review events {expected_rounds} for {sid}",
                )
        else:
            expected_rounds = legacy_review_rounds.get(rf_path, [])
            if len(file_rounds) != len(set(file_rounds)):
                _add(
                    rf_loc,
                    "meta.review-rounds-drift",
                    f"duplicate review round heading(s) in {rf_loc}: {file_rounds}",
                )
            elif file_rounds and sorted(file_rounds) != sorted(expected_rounds):
                _add(
                    rf_loc,
                    "meta.review-rounds-drift",
                    f"review rounds {file_rounds} disagree with cached review rows {expected_rounds} for {sid}",
                )

    for binding, expected_rounds in sorted(
        logged_review_rounds.items(), key=lambda kv: (kv[0][0], kv[0][1] or "")
    ):
        if binding not in seen_review_bindings and expected_rounds:
            sid, rref = binding
            log_p = meta_dir / f"{sid}.jsonl"
            log_loc = _display_location(log_p, ctx, f"meta/{sid}.jsonl")
            _add(
                log_loc,
                "meta.review-rounds-drift",
                f"logged review rounds {expected_rounds} for {sid} (ref={rref!r}) have no bound review file",
            )

    # 11. Orphans: a meta/*.jsonl file with no tracked artifact or walkthrough record
    incomplete_set = set(rows.incomplete)
    if meta_dir.is_dir():
        for log_p in sorted(meta_dir.glob("*.jsonl")):
            log_id6 = log_p.stem
            log_loc = _display_location(log_p, ctx, f"meta/{log_p.name}")
            if log_id6 not in md_file_ids:
                _add(
                    log_loc,
                    "meta.orphan-log",
                    f"orphan metadata log {log_p.name} has no corresponding record",
                )
            elif log_id6 in incomplete_set:
                err_detail = next(
                    (
                        ferr
                        for fpath, _frole, fid6, ferr in load_error_files
                        if fid6 == log_id6 and fpath == f"meta/{log_p.name}"
                    ),
                    "invalid metadata log",
                )
                _add(log_loc, "meta.invalid-log", err_detail)

    for fpath, frole, _fid6, ferr in load_error_files:
        if frole != "log":
            abs_f = _meta.source_path(fpath, ctx.records_root, ctx.repo_root)
            _add(_display_location(abs_f, ctx, fpath), "meta.invalid-record", ferr)

    diagnostics.sort(key=lambda d: (d.location, d.rule, d.detail))

    counts_by_rule: Dict[str, int] = {}
    for d in diagnostics:
        counts_by_rule[d.rule] = counts_by_rule.get(d.rule, 0) + 1
    counts_by_rule = dict(sorted(counts_by_rule.items()))

    exit_code = 0 if not diagnostics else 1
    status = "clean" if exit_code == 0 else "findings"
    summary = (
        f"0 metadata drift findings across {len(kept)} record(s)"
        if exit_code == 0
        else f"{len(diagnostics)} metadata drift finding(s) across {len(kept)} record(s)"
    )

    evidence = [
        Evidence(key="checked", value=len(kept), status="verified"),
        Evidence(key="findings", value=len(diagnostics), status=status),
    ]
    for rule_id, cnt in counts_by_rule.items():
        evidence.append(Evidence(key=rule_id, value=cnt, status="findings"))

    return CommandResult(
        command="check meta",
        status=status,
        exit_code=exit_code,
        summary=summary,
        diagnostics=diagnostics,
        evidence=evidence,
        data={
            "target": "meta",
            "checked": len(kept),
            "findings": len(diagnostics),
            "counts_by_rule": counts_by_rule,
            "not_applicable": not_applicable,
            "repo_root": str(ctx.repo_root),
        },
        next_actions=(
            [NextAction(command="aw meta repair <id6>")]
            if any(d.rule != "evidence-changed-after-finalize" for d in diagnostics)
            else []
        ),
        verified=True,
        complete=True,
        repo_root=ctx.repo_root,
    )


def render_check_meta_human(result: CommandResult) -> str:
    """Render an `aw check meta` result for human operators."""
    lines: List[str] = []
    for d in result.diagnostics:
        lines.append(f"{d.location}: {d.rule}: {d.detail}")
    na_rows = result.data.get("not_applicable") or []
    for row in na_rows:
        lines.append(f"  [{row['row']}] {row['status']}")
    counts = result.data.get("counts_by_rule") or {}
    if counts:
        lines.append("Counts by rule:")
        for rule_id, cnt in counts.items():
            lines.append(f"  {rule_id}: {cnt}")
    lines.append(result.summary)
    return "\n".join(lines) + "\n"


def render_check_meta_agent(result: CommandResult, ctx: Any) -> str:
    """Render an `aw check meta` result as streaming `aw.agent/v1` JSONL ending with `summary`."""
    from agent_workflows import agent_schema as _schema
    from agent_workflows.renderers import AgentRenderer

    renderer = AgentRenderer()
    if result.exit_code == 2 or result.status in ("cannot-run", "error"):
        return renderer.render(result, ctx)

    repo_root = result.repo_root or result.data.get("repo_root")
    all_items: List[Dict[str, Any]] = [
        {
            "location": _schema.normalize_repo_path(d.location, repo_root),
            "rule": d.rule,
            "detail": _schema.redact_home_paths(d.detail),
            "severity": d.severity,
        }
        for d in result.diagnostics
    ]

    tot = len(all_items)
    limit = getattr(ctx, "limit", None)
    if limit is not None and limit < tot:
        emitted_items = all_items[:limit]
        omitted = tot - limit
        complete = False
        next_cmd: Optional[str] = f"aw check meta --agent --limit {tot}"
    else:
        emitted_items = all_items
        omitted = 0
        complete = True
        next_cmd = None

    lines: List[str] = []
    for item in emitted_items:
        lines.append(renderer.render_item(item, cmd="check meta", context=ctx))

    summary_rec: Dict[str, Any] = {
        "schema": _schema.SCHEMA_VERSION,
        "kind": "summary",
        "cmd": "check meta",
        "outcome": result.status,
        "exit": result.exit_code,
        "total": tot,
        "emitted": len(emitted_items),
        "omitted": omitted,
        "complete": complete,
        "checked": int(result.data.get("checked", 0)),
        "counts_by_rule": dict(result.data.get("counts_by_rule") or {}),
        "not_applicable": list(result.data.get("not_applicable") or []),
    }
    if next_cmd is not None:
        summary_rec["next"] = next_cmd
    fields = getattr(ctx, "fields", None)
    if fields:
        summary_rec = _schema.filter_record_fields(summary_rec, fields)
        if next_cmd is not None and "next" not in summary_rec:
            summary_rec["next"] = next_cmd
    lines.append(_schema.render_guarded_jsonl_record(summary_rec))
    return "".join(lines)


# --------------------------------------------------------------------------------------------------
# aw meta repair (spec 45xew-rij49 4.3, 4.7, 4.8)
# --------------------------------------------------------------------------------------------------


def _compute_diverged_tail(
    events: Sequence[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Split a duplicate-seq log into ``(winning_prefix, resequenced_tail)`` matching `artifact_meta.repair`."""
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

    last_k = winning_prefix[-1]["seq"] if winning_prefix else 0
    resequenced: List[Dict[str, Any]] = []
    for i, ev in enumerate(tail_events, start=1):
        ev_copy = dict(ev)
        ev_copy["seq"] = last_k + i
        ev_copy["append"] = last_k + i
        resequenced.append(ev_copy)
    return winning_prefix, resequenced


def _state_field_diffs(before: Any, after: Any) -> List[Dict[str, Any]]:
    """Compute every resulting field change between two `artifact_meta.State` snapshots."""
    diffs: List[Dict[str, Any]] = []
    for attr, label in (
        ("status", "status"),
        ("path", "path"),
        ("set_id", "set"),
        ("order_nn", "order"),
        ("title", "title"),
        ("short_description", "short_description"),
    ):
        old_v = getattr(before, attr, None)
        new_v = getattr(after, attr, None)
        if old_v != new_v:
            diffs.append({"field": label, "before": old_v, "after": new_v})

    seen_keys = {"status", "path", "set", "order", "title", "short_description"}
    all_field_keys = sorted(
        (set((before.fields or {}).keys()) | set((after.fields or {}).keys()))
        - seen_keys
    )
    for k in all_field_keys:
        old_v = (before.fields or {}).get(k)
        new_v = (after.fields or {}).get(k)
        if old_v != new_v:
            diffs.append({"field": k, "before": old_v, "after": new_v})
    return diffs


def _find_pending_move_source(
    ctx: MetaContext,
    id6: str,
    target_rel: str,
    artifact_paths: Sequence[Dict[str, Any]],
) -> Optional[Tuple[str, Path]]:
    """Find an existing file on disk that belongs to ``id6`` when ``target_rel`` does not exist."""
    for ap in reversed(artifact_paths):
        cand_rel = ap.get("path")
        if not cand_rel or cand_rel == target_rel:
            continue
        cand_p = _meta.source_path(cand_rel, ctx.records_root, ctx.repo_root)
        if cand_p.is_file():
            return cand_rel, cand_p
    return None


def _describe_mirror_diff(
    current_txt: str,
    expected_txt: str,
    id6: str,
    art_type: str,
    target_status: Optional[str],
) -> str:
    """Summarize the mirror change between ``current_txt`` and ``expected_txt``."""
    old_id, old_status, _ = _parse_log_backed_mirror(current_txt, art_type)
    parts: List[str] = []
    if old_id != id6:
        parts.append(f"id: {old_id!r} -> {id6!r}")
    if art_type not in ("walkthrough", "roadmap") and old_status != target_status:
        parts.append(f"status: {old_status!r} -> {target_status!r}")
    if not parts:
        parts.append("normalize in-file front-matter mirror and managed banner")
    return "; ".join(parts)


def _meta_repair_schema_refusal(
    ctx: MetaContext, tok: str, exc: Exception
) -> CommandResult:
    """Return a structured exit-2 CommandResult naming ``aw migrate metadata`` on schema lag."""
    detail = _safe(str(exc))
    summary = (
        detail
        if "aw migrate metadata" in detail
        else f"cannot repair {tok} before metadata migration: {detail}; run `aw migrate metadata`"
    )
    return CommandResult(
        command="meta repair",
        status="cannot-run",
        exit_code=2,
        summary=summary,
        diagnostics=[
            Diagnostic(
                location=tok,
                rule="metadata-schema-mismatch",
                detail=detail,
                severity="error",
                fix="aw migrate metadata",
            )
        ],
        next_actions=[NextAction(command="aw migrate metadata")],
        data={
            "id6": tok,
            "diverged": False,
            "field_changes": [],
            "planned_actions": [],
            "repaired": False,
        },
        verified=False,
        complete=False,
        applied=False,
        repo_root=ctx.repo_root,
    )


def _plan_review_rebind_actions(
    ctx: MetaContext,
    tok: str,
    art_type: str,
    replayed_reviews: Sequence[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Change], List[Diagnostic]]:
    """Plan append-only ``review_rebind`` events for unambiguous orphaned logged review bindings.

    Returns ``(rebind_events, planned_actions, change_objs, unrepairable_diags)``.
    """
    if art_type not in ("ipd", "spec") or not replayed_reviews:
        return [], [], [], []

    from agent_workflows import artifact_core as _core

    log_path = ctx.records_root / "meta" / f"{tok}.jsonl"
    log_loc = _display_location(log_path, ctx, f"meta/{tok}.jsonl")
    reviews_dir = ctx.records_root / "reviews"

    subject_files: List[Dict[str, Any]] = []
    if reviews_dir.is_dir():
        for rf_path in sorted(reviews_dir.rglob("*.review.md")):
            if rf_path.name == "README.md":
                continue
            rel_parts = rf_path.relative_to(reviews_dir).parts
            if any(part.startswith(".") for part in rel_parts):
                continue
            try:
                rf_row, _ = _meta.load_legacy_review(
                    rf_path, ctx.records_root, repo_root=ctx.repo_root
                )
            except (OSError, ValueError):
                continue
            if rf_row.get("subject_id6") != tok:
                continue
            try:
                rf_text = rf_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            file_rounds = [
                r.number for r in review_findings.parse_review_text(rf_text).rounds
            ]
            eligible = rf_row.get("parse_ok") == 1 and len(file_rounds) == len(
                set(file_rounds)
            )
            rf_loc = _display_location(
                rf_path, ctx, str(rf_row.get("path") or rf_path.name)
            )
            subject_files.append(
                {
                    "review_ref": rf_row.get("review_ref"),
                    "review_path": rf_loc,
                    "file_rounds": file_rounds,
                    "eligible": eligible,
                }
            )

    existing_file_refs: Set[Optional[str]] = {sf["review_ref"] for sf in subject_files}
    claimed_rounds_by_ref: Dict[Optional[str], Set[int]] = {}
    for r in replayed_reviews:
        rref = r.get("review_ref")
        rnd = r.get("round")
        if rref in existing_file_refs and rnd is not None:
            claimed_rounds_by_ref.setdefault(rref, set()).add(int(rnd))

    rebind_events: List[Dict[str, Any]] = []
    planned_actions: List[Dict[str, Any]] = []
    change_objs: List[Change] = []
    unrepairable_diags: List[Diagnostic] = []

    for r in sorted(replayed_reviews, key=lambda row: int(row["seq"])):
        old_ref = r.get("review_ref")
        if old_ref in existing_file_refs:
            continue
        if (
            r.get("review_kind") == "refinement"
            and isinstance(old_ref, str)
            and _core.is_valid_artifact_id(old_ref)
        ):
            try:
                ref_state = _meta.read(old_ref, project_context=ctx)
            except Exception:
                ref_state = None
            if (
                ref_state is not None
                and ref_state.type == "research"
                and ref_state.fields.get("research_kind") == "assessment"
            ):
                continue
        raw_rnd = r.get("round")
        if raw_rnd is None:
            continue
        seq = int(r["seq"])
        rnd = int(raw_rnd)
        candidates = [
            sf
            for sf in subject_files
            if sf["eligible"]
            and rnd in sf["file_rounds"]
            and rnd not in claimed_rounds_by_ref.get(sf["review_ref"], set())
        ]
        if len(candidates) == 1:
            cand = candidates[0]
            target_ref = cand["review_ref"]
            old_disp = old_ref if old_ref is not None else "default"
            new_disp = target_ref if target_ref is not None else "default"
            msg = f"rebind review seq {seq} (round {rnd}) from {old_disp} to {new_disp}"
            if len(msg) > _att.MAX_DESCRIPTIVE_LEN:
                msg = f"rebind review seq {seq} (round {rnd}) to {new_disp}"
                if len(msg) > _att.MAX_DESCRIPTIVE_LEN:
                    msg = f"rebind review seq {seq} (round {rnd})"
            ev: Dict[str, Any] = {
                "op": "review_rebind",
                "target_seq": seq,
                "message": msg,
            }
            if target_ref is not None:
                ev["review_ref"] = target_ref
            rebind_events.append(ev)
            claimed_rounds_by_ref.setdefault(target_ref, set()).add(rnd)
            planned_actions.append(
                {
                    "kind": "review_rebind",
                    "path": log_loc,
                    "detail": (
                        f"rebind review seq {seq} (round {rnd}) from {old_disp} to "
                        f"{new_disp} ({cand['review_path']})"
                    ),
                    "target_seq": seq,
                    "round": rnd,
                    "from_ref": old_ref,
                    "to_ref": target_ref,
                    "review_path": cand["review_path"],
                }
            )
            change_objs.append(Change(kind="modify", path=log_loc, applied=False))
        else:
            rule = (
                "review-rebind-no-target"
                if len(candidates) == 0
                else "review-rebind-ambiguous"
            )
            unrepairable_diags.append(
                Diagnostic(
                    location=log_loc,
                    rule=rule,
                    detail=_safe(
                        f"cannot rebind orphaned review seq {seq} (round {rnd}, "
                        f"review_ref={old_ref!r}): {len(candidates)} candidate review file(s)"
                    ),
                    severity="error",
                )
            )

    return rebind_events, planned_actions, change_objs, unrepairable_diags


def meta_repair(
    repo_root: Path,
    id6: str,
    *,
    apply: bool = False,
    confirm: bool = False,
) -> CommandResult:
    """Preview or apply metadata repair for ``id6`` over `artifact_meta.repair` (4.3, 4.7).

    Preview by default (writes nothing). `--apply` performs deterministic mirror, journal, and
    pending-move repair with no new event (log stays byte-identical, idempotent). A diverged tail
    prints every resulting field change and requires `--apply --confirm`. On a phase-B legacy
    record with no log, reports `nothing to repair (legacy format)`.
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows.migrations.chain import MetadataSchemaError

    ctx = meta_context(repo_root)
    raw = str(id6 or "")
    norm = _core.normalize_artifact_id_lookup(raw)
    if norm is None:
        disp = raw.strip(" \t")
        return CommandResult(
            command="meta repair",
            status="cannot-run",
            exit_code=2,
            summary=(
                f"invalid id6 {disp!r}: expected a canonical artifact ID "
                "(for example 43bim-tox82) or a legacy 6-character lowercase base36 id6"
            ),
            diagnostics=[
                Diagnostic(
                    location=_safe(disp) or "<id6>",
                    rule="invalid-id6",
                    detail=f"invalid id6 {disp!r}",
                    severity="error",
                )
            ],
            next_actions=[NextAction(command="aw meta repair --help")],
            verified=False,
            complete=False,
            applied=False,
            repo_root=ctx.repo_root,
        )
    tok = norm

    if not _has_any_record_root(ctx):
        return CommandResult(
            command="meta repair",
            status="cannot-run",
            exit_code=2,
            summary="no records directory found; this is not an aw project (run `aw install .`)",
            next_actions=[NextAction(command="aw install .")],
            verified=False,
            complete=False,
            applied=False,
            repo_root=ctx.repo_root,
        )

    log_path = ctx.records_root / "meta" / f"{tok}.jsonl"
    j_file = _meta._journal_dir(ctx.state_root) / f"{tok}.json"

    if not log_path.is_file() and not j_file.is_file():
        try:
            legacy_hit = _meta.resolve(tok, project_context=ctx)
        except MetadataSchemaError as exc:
            return _meta_repair_schema_refusal(ctx, tok, exc)
        if legacy_hit:
            return CommandResult(
                command="meta repair",
                status="clean",
                exit_code=0,
                summary="nothing to repair (legacy format)",
                data={
                    "id6": tok,
                    "format": "legacy",
                    "path": legacy_hit,
                    "diverged": False,
                    "field_changes": [],
                    "planned_actions": [],
                    "repaired": False,
                },
                verified=True,
                complete=True,
                applied=False,
                repo_root=ctx.repo_root,
            )
        return CommandResult(
            command="meta repair",
            status="cannot-run",
            exit_code=2,
            summary=f"artifact not found: {tok}",
            diagnostics=[
                Diagnostic(
                    location=tok,
                    rule="artifact-not-found",
                    detail=f"no metadata log or tracked record found for {tok}",
                    severity="error",
                )
            ],
            next_actions=[NextAction(command=f"aw find {tok}")],
            verified=False,
            complete=False,
            applied=False,
            repo_root=ctx.repo_root,
        )

    # Check journal-only pending create before reading log
    journal_data: Optional[Dict[str, Any]] = None
    if j_file.is_file():
        try:
            journal_data = json.loads(j_file.read_text(encoding="utf-8"))
        except Exception as exc:
            return CommandResult(
                command="meta repair",
                status="cannot-run",
                exit_code=2,
                summary=f"corrupt operation journal for {tok}: {_safe(str(exc))}",
                next_actions=[NextAction(command="aw check meta")],
                verified=False,
                complete=False,
                applied=False,
                repo_root=ctx.repo_root,
            )
        if journal_data.get("op") == "create" and not journal_data.get("body"):
            return CommandResult(
                command="meta repair",
                status="cannot-run",
                exit_code=2,
                summary="refused repair: missing recovery source (empty body)",
                diagnostics=[
                    Diagnostic(
                        location=f"meta/{tok}.jsonl",
                        rule="missing-recovery-source",
                        detail="pending create journal has no body payload",
                        severity="error",
                    )
                ],
                next_actions=[NextAction(command="aw check meta")],
                verified=False,
                complete=False,
                applied=False,
                repo_root=ctx.repo_root,
            )

    if not log_path.is_file():
        # Journal exists without log: delegate on apply, preview on dry-run
        dest_rel = str((journal_data or {}).get("destination") or "")
        planned = [
            {
                "kind": "restore",
                "path": dest_rel,
                "detail": "restore body from operation journal",
            }
        ]
        if not apply:
            return CommandResult(
                command="meta repair",
                status="preview",
                exit_code=0,
                summary=f"preview: 1 journal recovery action for {tok}",
                changes=[Change(kind="create", path=dest_rel, applied=False)],
                next_actions=[NextAction(command=f"aw meta repair {tok} --apply")],
                data={
                    "id6": tok,
                    "diverged": False,
                    "field_changes": [],
                    "planned_actions": planned,
                    "repaired": False,
                },
                verified=True,
                complete=True,
                applied=False,
                repo_root=ctx.repo_root,
            )
        try:
            _meta.repair(tok, confirm=confirm, project_context=ctx)
        except MetadataSchemaError as exc:
            return _meta_repair_schema_refusal(ctx, tok, exc)
        return CommandResult(
            command="meta repair",
            status="ok",
            exit_code=0,
            summary=f"repaired {tok}: restored from operation journal",
            changes=[Change(kind="create", path=dest_rel, applied=True)],
            data={
                "id6": tok,
                "diverged": False,
                "field_changes": [],
                "planned_actions": planned,
                "repaired": True,
            },
            verified=True,
            complete=True,
            applied=True,
            repo_root=ctx.repo_root,
        )

    # Log exists: decode and inspect without mutating any file
    try:
        raw_lines = (
            log_path.read_text(encoding="utf-8")
            .replace("\r\n", "\n")
            .splitlines(keepends=True)
        )
        events = [_meta.decode_line(ln) for ln in raw_lines]
        if not events:
            raise ValueError("empty event log")
    except Exception as exc:
        return CommandResult(
            command="meta repair",
            status="cannot-run",
            exit_code=2,
            summary=f"cannot decode log for {tok}: {_safe(str(exc))}",
            diagnostics=[
                Diagnostic(
                    location=_display_location(log_path, ctx, f"meta/{tok}.jsonl"),
                    rule="invalid-log",
                    detail=_safe(str(exc)),
                    severity="error",
                )
            ],
            next_actions=[NextAction(command="aw check meta")],
            verified=False,
            complete=False,
            applied=False,
            repo_root=ctx.repo_root,
        )

    art_type = events[0].get("fields", {}).get("type", "ipd")
    seqs = [e["seq"] for e in events]
    has_duplicate_seq = len(seqs) != len(set(seqs))

    field_diffs: List[Dict[str, Any]] = []
    tail_notes: List[str] = []
    resequenced_count = 0

    if has_duplicate_seq:
        winning_prefix, resequenced = _compute_diverged_tail(events)
        resequenced_count = len(resequenced)
        try:
            prefix_state, _, _, _ = _meta.replay(
                tok, art_type, winning_prefix, records_root=ctx.records_root
            )
            target_state, _, artifact_paths, target_proj = _meta.replay(
                tok,
                art_type,
                winning_prefix + resequenced,
                records_root=ctx.records_root,
            )
        except Exception as exc:
            return CommandResult(
                command="meta repair",
                status="cannot-run",
                exit_code=2,
                summary=f"refused divergent-tail repair for {tok}: {_safe(str(exc))} (both histories preserved)",
                diagnostics=[
                    Diagnostic(
                        location=_display_location(log_path, ctx, f"meta/{tok}.jsonl"),
                        rule="diverged-tail-unreconcilable",
                        detail=_safe(str(exc)),
                        severity="error",
                    )
                ],
                next_actions=[NextAction(command=f"aw show {tok} --history")],
                data={
                    "id6": tok,
                    "diverged": True,
                    "field_changes": [],
                    "repaired": False,
                },
                verified=False,
                complete=False,
                applied=False,
                repo_root=ctx.repo_root,
            )
        field_diffs = _state_field_diffs(prefix_state, target_state)
        for ev in resequenced:
            if ev.get("op") == "note" and ev.get("message"):
                tail_notes.append(_safe(str(ev["message"])))
    else:
        try:
            target_state, _, artifact_paths, target_proj = _meta.replay(
                tok, art_type, raw_lines, records_root=ctx.records_root
            )
        except Exception as exc:
            return CommandResult(
                command="meta repair",
                status="cannot-run",
                exit_code=2,
                summary=f"cannot replay log for {tok}: {_safe(str(exc))}",
                diagnostics=[
                    Diagnostic(
                        location=_display_location(log_path, ctx, f"meta/{tok}.jsonl"),
                        rule="invalid-log",
                        detail=_safe(str(exc)),
                        severity="error",
                    )
                ],
                next_actions=[NextAction(command="aw check meta")],
                verified=False,
                complete=False,
                applied=False,
                repo_root=ctx.repo_root,
            )

    planned_actions: List[Dict[str, Any]] = []
    change_objs: List[Change] = []

    if has_duplicate_seq:
        log_loc = _display_location(log_path, ctx, f"meta/{tok}.jsonl")
        planned_actions.append(
            {
                "kind": "resequence",
                "path": log_loc,
                "detail": f"resequence {resequenced_count} diverged tail event(s) after seq {winning_prefix[-1]['seq']}",
            }
        )
        change_objs.append(Change(kind="modify", path=log_loc, applied=False))

    if journal_data is not None and journal_data.get("op") == "create":
        dest_rel = str(journal_data.get("destination") or target_state.path or "")
        dest_p = _meta.source_path(dest_rel, ctx.records_root, ctx.repo_root)
        dest_loc = _display_location(dest_p, ctx, dest_rel)
        planned_actions.append(
            {
                "kind": "restore",
                "path": dest_loc,
                "detail": "restore body from pending create journal",
            }
        )
        change_objs.append(Change(kind="create", path=dest_loc, applied=False))

    move_pair: Optional[Tuple[Path, Path, str, str]] = None
    target_path_rel = target_state.path
    if target_path_rel:
        dest_p = _meta.source_path(target_path_rel, ctx.records_root, ctx.repo_root)
        dest_loc = _display_location(dest_p, ctx, target_path_rel)
        if not dest_p.is_file() and not (
            journal_data is not None and journal_data.get("op") == "create"
        ):
            found = _find_pending_move_source(ctx, tok, target_path_rel, artifact_paths)
            if found is not None:
                src_rel, src_p = found
                src_loc = _display_location(src_p, ctx, src_rel)
                move_pair = (src_p, dest_p, src_loc, dest_loc)
                planned_actions.append(
                    {
                        "kind": "move",
                        "from": src_loc,
                        "path": dest_loc,
                        "detail": f"move {src_loc} -> {dest_loc}",
                    }
                )
                change_objs.append(Change(kind="rename", path=dest_loc, applied=False))
            else:
                return CommandResult(
                    command="meta repair",
                    status="cannot-run",
                    exit_code=2,
                    summary=(
                        f"refused repair for {tok}: missing recovery source "
                        f"(artifact file absent at {dest_loc})"
                    ),
                    diagnostics=[
                        Diagnostic(
                            location=dest_loc,
                            rule="missing-recovery-source",
                            detail=(
                                f"artifact file absent at {dest_loc} and no pending "
                                "move source or create journal exists"
                            ),
                            severity="error",
                        )
                    ],
                    next_actions=[NextAction(command="aw check meta")],
                    data={
                        "id6": tok,
                        "diverged": has_duplicate_seq,
                        "field_changes": field_diffs,
                        "planned_actions": planned_actions,
                        "repaired": False,
                    },
                    verified=False,
                    complete=False,
                    applied=False,
                    repo_root=ctx.repo_root,
                )

        # Check in-file mirror diff against the file that exists (at dest_p or move source)
        inspect_p = (
            dest_p if dest_p.is_file() else (move_pair[0] if move_pair else None)
        )
        if inspect_p is not None and inspect_p.is_file():
            cur_txt = inspect_p.read_text(encoding="utf-8")
            exp_txt = _meta.apply_in_file_mirror(
                cur_txt, tok, target_state.type, target_state.status
            )
            if cur_txt != exp_txt:
                diff_desc = _describe_mirror_diff(
                    cur_txt, exp_txt, tok, target_state.type, target_state.status
                )
                planned_actions.append(
                    {
                        "kind": "mirror",
                        "path": dest_loc,
                        "detail": diff_desc,
                    }
                )
                change_objs.append(Change(kind="modify", path=dest_loc, applied=False))

    non_rebind_actions = list(planned_actions)
    rebind_events, rebind_actions, rebind_changes, unrepairable_diags = (
        _plan_review_rebind_actions(
            ctx, tok, art_type, target_proj.get("reviews") or []
        )
    )
    if unrepairable_diags:
        if not non_rebind_actions:
            return CommandResult(
                command="meta repair",
                status="cannot-run",
                exit_code=2,
                summary=(
                    f"refused review rebind repair for {tok}: "
                    f"{len(unrepairable_diags)} unrepairable orphaned review binding(s)"
                ),
                diagnostics=unrepairable_diags,
                next_actions=[NextAction(command="aw check meta")],
                data={
                    "id6": tok,
                    "diverged": has_duplicate_seq,
                    "field_changes": field_diffs,
                    "tail_notes": tail_notes,
                    "planned_actions": [],
                    "repaired": False,
                },
                verified=False,
                complete=False,
                applied=False,
                repo_root=ctx.repo_root,
            )
        # Do not partially rebind one orphan while another orphan is unrepairable.
        rebind_events = []
        rebind_actions = []
        rebind_changes = []
    elif rebind_events:
        planned_actions.extend(rebind_actions)
        change_objs.extend(rebind_changes)

    # Nothing to repair (idempotent clean state)
    if not planned_actions:
        return CommandResult(
            command="meta repair",
            status="clean",
            exit_code=0,
            summary=f"nothing to repair: {tok} mirrors and location match the log",
            data={
                "id6": tok,
                "diverged": False,
                "field_changes": [],
                "planned_actions": [],
                "repaired": False,
            },
            verified=True,
            complete=True,
            applied=False,
            repo_root=ctx.repo_root,
        )

    needs_confirm = has_duplicate_seq or bool(rebind_events)

    # Preview mode (default)
    if not apply:
        next_cmd = (
            f"aw meta repair {tok} --apply --confirm"
            if needs_confirm
            else f"aw meta repair {tok} --apply"
        )
        if has_duplicate_seq and rebind_events:
            confirm_note = " (diverged tail and review rebind require --confirm)"
        elif has_duplicate_seq:
            confirm_note = " (diverged tail requires --confirm)"
        elif rebind_events:
            confirm_note = " (review rebind requires --confirm)"
        else:
            confirm_note = ""
        summary = (
            f"preview: {len(planned_actions)} repair action(s) for {tok}{confirm_note}"
        )
        return CommandResult(
            command="meta repair",
            status="preview",
            exit_code=0,
            summary=summary,
            diagnostics=list(unrepairable_diags),
            changes=change_objs,
            next_actions=[NextAction(command=next_cmd)],
            data={
                "id6": tok,
                "diverged": has_duplicate_seq,
                "field_changes": field_diffs,
                "tail_notes": tail_notes,
                "planned_actions": planned_actions,
                "repaired": False,
            },
            verified=True,
            complete=True,
            applied=False,
            repo_root=ctx.repo_root,
        )

    # Diverged tail and review rebind require --confirm on --apply (spec 4.7)
    if needs_confirm and not confirm:
        if has_duplicate_seq:
            rule = "diverged-tail-confirm-required"
            detail = "pass --confirm to resequence diverged tail events"
            summary = (
                f"diverged tail detected for {tok}; review the resulting field changes "
                f"and re-run with --apply --confirm"
            )
        else:
            rule = "review-rebind-confirm-required"
            detail = "pass --confirm to append review_rebind event(s)"
            summary = (
                f"orphaned review binding(s) detected for {tok}; review the planned "
                f"review_rebind action(s) and re-run with --apply --confirm"
            )
        return CommandResult(
            command="meta repair",
            status="cannot-run",
            exit_code=2,
            summary=summary,
            diagnostics=[
                Diagnostic(
                    location=_display_location(log_path, ctx, f"meta/{tok}.jsonl"),
                    rule=rule,
                    detail=detail,
                    severity="error",
                ),
                *unrepairable_diags,
            ],
            next_actions=[
                NextAction(command=f"aw meta repair {tok} --apply --confirm")
            ],
            data={
                "id6": tok,
                "diverged": has_duplicate_seq,
                "field_changes": field_diffs,
                "tail_notes": tail_notes,
                "planned_actions": planned_actions,
                "repaired": False,
            },
            verified=False,
            complete=False,
            applied=False,
            repo_root=ctx.repo_root,
        )

    # Apply mode
    rep: Optional[Dict[str, Any]] = None
    if non_rebind_actions:
        if move_pair is not None:
            src_p, dest_p, _src_loc, _dest_loc = move_pair
            dest_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src_p), str(dest_p))

        try:
            rep = _meta.repair(tok, confirm=confirm, project_context=ctx)
        except MetadataSchemaError as exc:
            return _meta_repair_schema_refusal(ctx, tok, exc)

    append_res: Optional[Dict[str, Any]] = None
    if rebind_events:
        try:
            append_res = _meta.append(
                tok,
                rebind_events,
                project_context=ctx,
                actor={"tool": "aw meta repair"},
            )
        except MetadataSchemaError as exc:
            return _meta_repair_schema_refusal(ctx, tok, exc)
        except (ValueError, RuntimeError) as exc:
            return CommandResult(
                command="meta repair",
                status="cannot-run",
                exit_code=2,
                summary=f"refused review rebind repair for {tok}: {_safe(str(exc))}",
                diagnostics=[
                    Diagnostic(
                        location=_display_location(log_path, ctx, f"meta/{tok}.jsonl"),
                        rule="review-rebind-refused",
                        detail=_safe(str(exc)),
                        severity="error",
                    ),
                    *unrepairable_diags,
                ],
                next_actions=[NextAction(command="aw check meta")],
                data={
                    "id6": tok,
                    "diverged": has_duplicate_seq,
                    "field_changes": field_diffs,
                    "tail_notes": tail_notes,
                    "planned_actions": planned_actions,
                    "repaired": False,
                },
                verified=False,
                complete=False,
                applied=False,
                repo_root=ctx.repo_root,
            )
        if not isinstance(append_res, dict) or not append_res.get("committed"):
            err = (
                append_res.get("error") if isinstance(append_res, dict) else append_res
            )
            return CommandResult(
                command="meta repair",
                status="cannot-run",
                exit_code=2,
                summary=f"refused review rebind repair for {tok}: {_safe(str(err))}",
                diagnostics=[
                    Diagnostic(
                        location=_display_location(log_path, ctx, f"meta/{tok}.jsonl"),
                        rule="review-rebind-refused",
                        detail=_safe(str(err)),
                        severity="error",
                    ),
                    *unrepairable_diags,
                ],
                next_actions=[NextAction(command="aw check meta")],
                data={
                    "id6": tok,
                    "diverged": has_duplicate_seq,
                    "field_changes": field_diffs,
                    "tail_notes": tail_notes,
                    "planned_actions": planned_actions,
                    "repaired": False,
                },
                verified=False,
                complete=False,
                applied=False,
                repo_root=ctx.repo_root,
            )

    final_seq = (
        int(append_res.get("seq", target_state.last_seq or 0))
        if append_res is not None
        else int((rep or {}).get("seq", 0))
    )
    final_status = (
        rep.get("status")
        if rep is not None and rep.get("status") is not None
        else target_state.status
    )
    repaired_flag = (
        True if append_res is not None else bool((rep or {}).get("repaired"))
    )
    applied_changes = [
        Change(kind=c.kind, path=c.path, applied=True) for c in change_objs
    ]
    return CommandResult(
        command="meta repair",
        status="ok",
        exit_code=0,
        summary=f"repaired {tok}: {len(planned_actions)} action(s) applied",
        diagnostics=list(unrepairable_diags),
        changes=applied_changes,
        evidence=[
            Evidence(key="id6", value=tok, status="verified"),
            Evidence(key="actions", value=len(planned_actions), status="verified"),
            Evidence(key="seq", value=final_seq, status="verified"),
        ],
        data={
            "id6": tok,
            "diverged": has_duplicate_seq,
            "field_changes": field_diffs,
            "tail_notes": tail_notes,
            "planned_actions": planned_actions,
            "repaired": repaired_flag,
            "status": final_status,
            "seq": final_seq,
        },
        verified=True,
        complete=True,
        applied=True,
        repo_root=ctx.repo_root,
    )


def render_meta_repair_human(result: CommandResult) -> str:
    """Render an `aw meta repair` result for human operators."""
    lines: List[str] = []
    field_changes = result.data.get("field_changes") or []
    tail_notes = result.data.get("tail_notes") or []
    planned_actions = result.data.get("planned_actions") or []

    if field_changes or tail_notes:
        lines.append("Resulting field changes from tail reconciliation:")
        for fc in field_changes:
            lines.append(f"  {fc['field']}: {fc['before']!r} -> {fc['after']!r}")
        for note in tail_notes:
            lines.append(f"  note: {note}")

    if planned_actions:
        header = (
            "Applied:"
            if result.applied
            else "Planned changes (preview, no files modified):"
        )
        lines.append(header)
        for act in planned_actions:
            lines.append(f"  [{act['kind']}] {act['path']}: {act['detail']}")

    lines.append(result.summary)
    if result.next_actions and not result.applied:
        lines.append(f"Next: {result.next_actions[0].command}")
    return "\n".join(lines) + "\n"
