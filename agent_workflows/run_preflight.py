"""Shared deterministic preflight checks for guaranteed runner fail-gates.

Evaluates pre-existing repository-wide (Category A, ``SCOPE_REPO``) and
item-level (Category B, ``SCOPE_ITEM``) conditions guaranteed to cause a
post-transition, finalize, or integration ``fail-gate`` before any runner
creates a lane worktree or spends an agent turn. Category C checks that an
agent turn itself is expected to satisfy (plan authoring, review records,
``E-*``/``V-*`` completion) and ``info``-severity advisories are excluded.

All first-party imports are function-local to avoid circular dependencies and
keep this module import-light and host-driver independent.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

SCOPE_REPO = "repo"
SCOPE_ITEM = "item"
RUN_PREFLIGHT_GATE_TAG = "[RUN-PREFLIGHT-GATE]"
RUN_PREFLIGHT_REPO_REFUSAL_CODE = "preflight-repo-gate-failed"
RUN_PREFLIGHT_ITEM_REFUSAL_CODE = "preflight-item-gate-failed"

_ACTIONABLE_ACTIONS = frozenset({"plan", "review", "execute", "orchestrate"})
_MERGE_SENSITIVE_ACTIONS = frozenset({"execute", "review", "plan"})
_TERMINAL_DISPOSITIONS = frozenset({"executed", "superseded", "not-executed"})
_RELEASE_SENTINEL_RULES = frozenset(
    {"check.release-sentinel-absent", "check.release-sentinel-ambiguous"}
)
_LIVE_BUG_UNGATED_RULE = "check.live-bug-ungated"
_BLOCKS_RELEASE_DANGLING_RULE = "check.blocks-release-dangling"
_ORPHANED_LIVE_BLOCKER_RULE = "check.orphaned-live-blocker"


class PreflightFinding(NamedTuple):
    """One deterministic guaranteed-fail-gate preflight violation."""

    scope: str
    rule: str
    item_id: str
    location: str
    detail: str
    remedy: str


class PreflightReport(NamedTuple):
    """Aggregate result of a queue or pre-dispatch preflight evaluation."""

    findings: tuple[PreflightFinding, ...]

    @property
    def ok(self) -> bool:
        return not self.findings

    @property
    def repo_findings(self) -> tuple[PreflightFinding, ...]:
        return tuple(f for f in self.findings if f.scope == SCOPE_REPO)

    @property
    def item_findings(self) -> tuple[PreflightFinding, ...]:
        return tuple(f for f in self.findings if f.scope == SCOPE_ITEM)


def _entry_status(entry: Mapping[str, Any]) -> str:
    return str(entry.get("status") or "queued").strip().lower() or "queued"


def _entry_action(entry: Mapping[str, Any]) -> str:
    return str(entry.get("action") or "").strip().lower()


def _entry_type(entry: Mapping[str, Any]) -> str:
    return str(entry.get("artifact_type") or "ipd").strip().lower() or "ipd"


def _entry_id6(entry: Mapping[str, Any]) -> str:
    return str(entry.get("id6") or "").strip()


def _is_info_severity(drift: Any) -> bool:
    return str(getattr(drift, "severity", "") or "").strip().lower() == "info"


def _dedupe_findings(
    findings: Sequence[PreflightFinding],
) -> tuple[PreflightFinding, ...]:
    seen: set[tuple[str, str, str, str, str]] = set()
    out: list[PreflightFinding] = []
    for f in findings:
        key = (f.scope, f.rule, f.item_id, f.location, f.detail)
        if key not in seen:
            seen.add(key)
            out.append(f)
    return tuple(out)


def _resolve_entry_path(repo: Path, entry: Mapping[str, Any]) -> Path | None:
    """Resolve an entry's artifact file across standard and companion-records repos."""
    from agent_workflows import project_context as _proj_ctx
    from agent_workflows import runner_shared as _rs

    conf_file = str(entry.get("configured_file") or "").strip()
    if conf_file:
        p = Path(conf_file)
        if p.is_absolute():
            if p.is_file():
                return p.resolve()
        else:
            cand = (repo / p).resolve()
            if cand.is_file():
                return cand
            rel_norm = conf_file.replace("\\", "/")
            if rel_norm.startswith(".aw/records/"):
                try:
                    rec_cand = (
                        _proj_ctx.project_records_dir(repo)
                        / rel_norm[len(".aw/records/") :]
                    ).resolve()
                    if rec_cand.is_file():
                        return rec_cand
                except Exception:
                    pass
    try:
        resolved = _rs.queue_artifact_path(repo, entry).resolve()
        if resolved.is_file():
            return resolved
    except Exception:
        pass
    return None


def _entry_rel_path(
    repo: Path, entry: Mapping[str, Any], abs_path: Path | None = None
) -> str:
    from agent_workflows import production_checks as _pc

    if abs_path is not None:
        return _pc.drift_location_rel_to_repo(str(abs_path), repo)
    conf_file = str(entry.get("configured_file") or "").strip()
    if conf_file:
        return _pc.drift_location_rel_to_repo(conf_file, repo)
    return ""


def _read_entry_state(
    repo: Path,
    entry: Mapping[str, Any],
    *,
    record_type: str,
    abs_path: Path | None = None,
) -> Any | None:
    """Read current on-disk ``artifact_meta.State`` for an entry (metadata log first)."""
    from agent_workflows import artifact_meta as _am

    id6 = _entry_id6(entry)
    ctx = _am.legacy_context(repo)
    with _am.scan_once(), _am.ephemeral_if_uninitialized():
        if id6:
            try:
                return _am.read(id6, project_context=ctx)
            except Exception:
                pass
        path = abs_path if abs_path is not None else _resolve_entry_path(repo, entry)
        if path is not None and path.is_file():
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
                return _am.read_text(text, record_type=record_type)
            except Exception:
                pass
    return None


def _drift_matches_entry(
    drift_rel_loc: str,
    drift_raw_loc: str,
    repo: Path,
    entry_id6: str,
    entry_rel: str,
    entry_abs: Path | None,
) -> bool:
    if entry_id6 and entry_id6 in drift_rel_loc:
        return True
    if entry_rel and drift_rel_loc == entry_rel:
        return True
    if entry_abs is not None and drift_raw_loc:
        try:
            loc_p = Path(drift_raw_loc)
            if not loc_p.is_absolute():
                loc_p = repo / loc_p
            if loc_p.resolve() == entry_abs.resolve():
                return True
        except OSError:
            pass
    return False


def _remedy_for_release_drift(
    drift: Any,
    *,
    rel_loc: str,
    item_id: str = "",
    artifact_type: str | None = None,
) -> str:
    recovery = str(getattr(drift, "recovery", "") or "").strip()
    if recovery:
        return recovery
    rule = str(getattr(drift, "rule", "") or "").strip()
    target = item_id or rel_loc or "<item-id6>"
    inferred_type = artifact_type
    if inferred_type is None:
        if "/specs/" in rel_loc or rel_loc.endswith(".spec.md"):
            inferred_type = "spec"
        elif "/plans/" in rel_loc or rel_loc.endswith(".ipd.md"):
            inferred_type = "ipd"
        else:
            inferred_type = "backlog"
    if rule == "check.release-sentinel-absent":
        return (
            "Create a planned release with `aw releases new --version <ver> --apply` "
            "(or point `- Blocks-Release:` to an existing release id6), then verify "
            "with `aw check release-gates`."
        )
    if rule == "check.release-sentinel-ambiguous":
        return (
            "Ensure exactly one release record is in status `planned` (mark extra "
            "releases `shipped` or `blocked` with `aw releases set <status> <release-id6>`), "
            "then verify with `aw check release-gates`."
        )
    if rule == _LIVE_BUG_UNGATED_RULE:
        return (
            f"Set a release gate with `aw backlog set open {target} --blocks-release next` "
            "(or record `- Release-Exempt-Kind:` and `- Release-Exempt-Ref:`), then "
            "verify with `aw check release-gates`."
        )
    if rule == _BLOCKS_RELEASE_DANGLING_RULE:
        if inferred_type == "spec":
            setter = f"aw specs set approved {target} --blocks-release next"
        elif inferred_type == "ipd":
            setter = f"aw ipd set <status> {target} --blocks-release next"
        else:
            setter = f"aw backlog set open {target} --blocks-release next"
        return (
            f"Point `- Blocks-Release:` to a valid release id6 or `next` (for example "
            f"`{setter}`, or clear it with `--blocks-release -`), then verify with "
            "`aw check release-gates`."
        )
    return (
        "Resolve the release-gate or cross-tree error reported above, then verify "
        "with `aw check release-gates`."
    )


def _detail_with_gate_reason(detail: str, gate_reason: str) -> str:
    cleaned = detail.strip()
    if not cleaned:
        return gate_reason
    if cleaned.endswith((".", "!", "?")):
        return f"{cleaned} {gate_reason}"
    return f"{cleaned}. {gate_reason}"


def _collect_shared_release_drifts(
    repo: Path,
    entries: Sequence[Mapping[str, Any]],
) -> tuple[Sequence[Any] | None, Sequence[Any] | None]:
    """Compute release-gate and from-spec drifts at most once for a queue or dispatch."""
    from agent_workflows import check_engine as _ce
    from agent_workflows import releases as _releases

    has_backlog_plan = any(
        _entry_status(e) == "queued"
        and _entry_type(e) == "backlog"
        and _entry_action(e) == "plan"
        for e in entries
    )
    if has_backlog_plan:
        return (
            tuple(_ce.check_release_gates(repo)),
            tuple(_ce.check_from_spec_dangling(repo)),
        )

    has_spec_plan = any(
        _entry_status(e) == "queued"
        and _entry_type(e) == "spec"
        and _entry_action(e) == "plan"
        for e in entries
    )
    if has_spec_plan:
        return (tuple(_releases.check_blocks_release(repo)), ())

    return (None, None)


def evaluate_repo_preflight(
    repo: Path,
    queue: Sequence[Mapping[str, Any]],
    *,
    host: str = "oc",
    release_drifts: Sequence[Any] | None = None,
    from_spec_drifts: Sequence[Any] | None = None,
) -> tuple[PreflightFinding, ...]:
    """Evaluate Category A (repo-wide, ``SCOPE_REPO``) guaranteed fail-gates."""
    from agent_workflows import artifact_meta as _am
    from agent_workflows import check_engine as _ce
    from agent_workflows import production_checks as _pc
    from agent_workflows import releases as _releases
    from agent_workflows import runner_shared as _rs

    repo_path = Path(repo)
    actionable = [e for e in queue if _entry_status(e) == "queued"]
    if not actionable:
        return ()

    findings: list[PreflightFinding] = []

    # 1. Foreign merge in progress (preflight.foreign-merge).
    if any(
        _entry_action(e) in _MERGE_SENSITIVE_ACTIONS for e in actionable
    ) and _rs.merge_in_progress(repo_path):
        reason = _rs.format_foreign_merge_refusal_reason(repo_path)
        findings.append(
            PreflightFinding(
                scope=SCOPE_REPO,
                rule="preflight.foreign-merge",
                item_id="",
                location="",
                detail=_detail_with_gate_reason(
                    reason,
                    "Dispatching an isolated lane while MERGE_HEAD is active guarantees integration refusal after the turn.",
                ),
                remedy=(
                    "Finish the active merge (`git commit`) or abort it (`git merge --abort`) "
                    f"on main, then re-run `aw {host} run ...`."
                ),
            )
        )

    backlog_plan_entries = [
        e
        for e in actionable
        if _entry_type(e) == "backlog" and _entry_action(e) == "plan"
    ]
    spec_plan_entries = [
        e for e in actionable if _entry_type(e) == "spec" and _entry_action(e) == "plan"
    ]

    with _am.scan_once(), _am.ephemeral_if_uninitialized():
        # 2. Release-gate and cross-tree errors for backlog plan queues.
        if backlog_plan_entries:
            rg_drifts = (
                list(release_drifts)
                if release_drifts is not None
                else list(_ce.check_release_gates(repo_path))
            )
            fs_drifts = (
                list(from_spec_drifts)
                if from_spec_drifts is not None
                else list(_ce.check_from_spec_dangling(repo_path))
            )

            backlog_targets: list[tuple[str, str, Path | None]] = []
            seen_backlog_keys: set[tuple[str, str]] = set()
            for e in backlog_plan_entries:
                eid = _entry_id6(e)
                eabs = _resolve_entry_path(repo_path, e)
                erel = _entry_rel_path(repo_path, e, eabs)
                key = (eid, erel)
                if key not in seen_backlog_keys:
                    seen_backlog_keys.add(key)
                    backlog_targets.append((eid, erel, eabs))

            spec_targets: list[tuple[str, str, Path | None]] = []
            seen_spec_keys: set[tuple[str, str]] = set()
            for e in spec_plan_entries:
                eid = _entry_id6(e)
                eabs = _resolve_entry_path(repo_path, e)
                erel = _entry_rel_path(repo_path, e, eabs)
                key = (eid, erel)
                if key not in seen_spec_keys:
                    seen_spec_keys.add(key)
                    spec_targets.append((eid, erel, eabs))

            for drift in (*rg_drifts, *fs_drifts):
                if _is_info_severity(drift):
                    continue
                rule = str(getattr(drift, "rule", "") or "").strip()
                if not rule or rule == _ORPHANED_LIVE_BLOCKER_RULE:
                    continue
                raw_loc = str(getattr(drift, "location", "") or "")
                rel_loc = _pc.drift_location_rel_to_repo(raw_loc, repo_path)
                detail = str(getattr(drift, "detail", "") or "").strip()

                if rule in _RELEASE_SENTINEL_RULES:
                    findings.append(
                        PreflightFinding(
                            scope=SCOPE_REPO,
                            rule=rule,
                            item_id="",
                            location=rel_loc,
                            detail=_detail_with_gate_reason(
                                detail,
                                "Dispatching backlog production while the 'next' release sentinel is broken guarantees a BACKLOG-CROSS-TREE fail-gate.",
                            ),
                            remedy=_remedy_for_release_drift(drift, rel_loc=rel_loc),
                        )
                    )
                    continue

                if rule == _LIVE_BUG_UNGATED_RULE:
                    findings.append(
                        PreflightFinding(
                            scope=SCOPE_REPO,
                            rule=rule,
                            item_id="",
                            location=rel_loc,
                            detail=_detail_with_gate_reason(
                                detail,
                                "Dispatching backlog production while live bugs are ungated guarantees a BACKLOG-CROSS-TREE fail-gate.",
                            ),
                            remedy=_remedy_for_release_drift(drift, rel_loc=rel_loc),
                        )
                    )
                    continue

                # Category (c): check.blocks-release-dangling matching a single actionable
                # queued backlog or spec item stays item-scoped in evaluate_item_preflight;
                # every other non-info release-gate or from-spec drift stays repo-wide so
                # guaranteed BACKLOG-CROSS-TREE failures (such as check.from-backlog-gate-mismatch,
                # check.from-backlog-dangling, or check.from-spec-dangling on a plan named
                # after a queued backlog id6) are never dropped.
                if rule == _BLOCKS_RELEASE_DANGLING_RULE:
                    matched_backlog = sum(
                        1
                        for eid, erel, eabs in backlog_targets
                        if _drift_matches_entry(
                            rel_loc, raw_loc, repo_path, eid, erel, eabs
                        )
                    )
                    if matched_backlog == 1:
                        continue
                    matched_spec = sum(
                        1
                        for eid, erel, eabs in spec_targets
                        if _drift_matches_entry(
                            rel_loc, raw_loc, repo_path, eid, erel, eabs
                        )
                    )
                    if matched_spec == 1:
                        continue

                findings.append(
                    PreflightFinding(
                        scope=SCOPE_REPO,
                        rule=rule,
                        item_id="",
                        location=rel_loc,
                        detail=_detail_with_gate_reason(
                            detail,
                            "Dispatching backlog production while cross-tree release-gate errors exist guarantees a BACKLOG-CROSS-TREE fail-gate.",
                        ),
                        remedy=_remedy_for_release_drift(drift, rel_loc=rel_loc),
                    )
                )

        # 3. Spec release-sentinel errors when no backlog plan triggered the full scan.
        elif spec_plan_entries:
            any_spec_uses_next = False
            for e in spec_plan_entries:
                st = _read_entry_state(repo_path, e, record_type="spec")
                if _pc._blocks_release_from_state(st) == "next":
                    any_spec_uses_next = True
                    break
            if any_spec_uses_next:
                br_drifts = (
                    list(release_drifts)
                    if release_drifts is not None
                    else list(_releases.check_blocks_release(repo_path))
                )
                for drift in br_drifts:
                    if _is_info_severity(drift):
                        continue
                    rule = str(getattr(drift, "rule", "") or "").strip()
                    if rule not in _RELEASE_SENTINEL_RULES:
                        continue
                    rel_loc = _pc.drift_location_rel_to_repo(
                        str(getattr(drift, "location", "") or ""), repo_path
                    )
                    detail = str(getattr(drift, "detail", "") or "").strip()
                    findings.append(
                        PreflightFinding(
                            scope=SCOPE_REPO,
                            rule=rule,
                            item_id="",
                            location=rel_loc,
                            detail=_detail_with_gate_reason(
                                detail,
                                "Dispatching spec production for a spec carrying '- Blocks-Release: next' while the 'next' sentinel is broken propagates an unresolvable release gate to generated IPDs and violates aw check release-gates.",
                            ),
                            remedy=_remedy_for_release_drift(
                                drift, rel_loc=rel_loc, artifact_type="spec"
                            ),
                        )
                    )

    return _dedupe_findings(findings)


def evaluate_item_preflight(
    repo: Path,
    entry: Mapping[str, Any],
    *,
    host: str = "oc",
    release_drifts: Sequence[Any] | None = None,
    check_live_status: bool = False,
) -> tuple[PreflightFinding, ...]:
    """Evaluate Category B (item-level, ``SCOPE_ITEM``) guaranteed fail-gates."""
    from agent_workflows import artifact_meta as _am
    from agent_workflows import check_engine as _ce
    from agent_workflows import ipd_lifecycle as _il
    from agent_workflows import production_checks as _pc
    from agent_workflows import releases as _releases
    from agent_workflows import selectors as _sel

    repo_path = Path(repo)
    atype = _entry_type(entry)
    action = _entry_action(entry)
    id6 = _entry_id6(entry)

    if action not in _ACTIONABLE_ACTIONS:
        return ()

    findings: list[PreflightFinding] = []
    abs_path = _resolve_entry_path(repo_path, entry)
    rel_path = _entry_rel_path(repo_path, entry, abs_path)

    # 1. Duplicate id6 identity collision (backlog, spec, ipd).
    if id6 and atype in ("backlog", "spec", "ipd"):
        mapped_type = _sel._RECORD_TYPE_FOR_META.get(atype)
        if mapped_type:
            try:
                res = _sel.resolve(
                    repo_path,
                    mapped_type,
                    id6,
                    allow=frozenset({_sel.MATCH_ID6}),
                )
                unique_paths = sorted({p.resolve() for p in res.paths})
            except Exception:
                unique_paths = []
            if len(unique_paths) > 1:
                rel_paths = [
                    _pc.drift_location_rel_to_repo(str(p), repo_path)
                    for p in unique_paths
                ]
                findings.append(
                    PreflightFinding(
                        scope=SCOPE_ITEM,
                        rule="preflight.duplicate-id",
                        item_id=id6,
                        location=rel_paths[0],
                        detail=(
                            f"Duplicate id6 '{id6}' resolves to {len(unique_paths)} {atype} files "
                            f"({', '.join(rel_paths)}). Status transitions require a unique id6 and "
                            "would fail with exit 2 after spending a turn."
                        ),
                        remedy=(
                            f"Remove or re-mint the duplicate {atype} file so '{id6}' resolves uniquely, "
                            f"verify with `aw find {mapped_type} {id6}`, then re-run `aw {host} run {id6}`."
                        ),
                    )
                )

    with _am.scan_once(), _am.ephemeral_if_uninitialized():
        # 2. Backlog plan target preconditions.
        if atype == "backlog" and action == "plan":
            if check_live_status:
                st = _read_entry_state(
                    repo_path, entry, record_type="backlog", abs_path=abs_path
                )
                if st is not None:
                    live_status = str(getattr(st, "status", "") or "").strip().lower()
                    if live_status != "open":
                        findings.append(
                            PreflightFinding(
                                scope=SCOPE_ITEM,
                                rule="preflight.backlog-status-drifted",
                                item_id=id6,
                                location=rel_path,
                                detail=(
                                    f"Backlog item '{id6}' is currently in status {live_status!r} on disk "
                                    "(expected 'open'). Dispatching backlog production guarantees a "
                                    "BACKLOG-GRADUATE-LEGITIMACY fail-gate after spending a turn."
                                ),
                                remedy=(
                                    f"Inspect `aw show {id6}` (or restore with "
                                    f'`aw backlog set open {id6} --message "re-open for planning"` if unintended), '
                                    f"then re-run `aw {host} run {id6}`."
                                ),
                            )
                        )

            standalone_mode = release_drifts is None
            drifts = (
                list(_ce.check_release_gates(repo_path))
                if standalone_mode
                else list(release_drifts)
            )
            allowed_rules = (
                {_BLOCKS_RELEASE_DANGLING_RULE, _LIVE_BUG_UNGATED_RULE}
                if standalone_mode
                else {_BLOCKS_RELEASE_DANGLING_RULE}
            )
            for drift in drifts:
                if _is_info_severity(drift):
                    continue
                rule = str(getattr(drift, "rule", "") or "").strip()
                if rule not in allowed_rules:
                    continue
                raw_loc = str(getattr(drift, "location", "") or "")
                drift_rel = _pc.drift_location_rel_to_repo(raw_loc, repo_path)
                if not _drift_matches_entry(
                    drift_rel, raw_loc, repo_path, id6, rel_path, abs_path
                ):
                    continue
                detail = str(getattr(drift, "detail", "") or "").strip()
                findings.append(
                    PreflightFinding(
                        scope=SCOPE_ITEM,
                        rule=rule,
                        item_id=id6,
                        location=drift_rel,
                        detail=_detail_with_gate_reason(
                            detail,
                            "Dispatching backlog production guarantees a BACKLOG-CROSS-TREE / BACKLOG-GATE-HANDOFF fail-gate after spending a turn.",
                        ),
                        remedy=_remedy_for_release_drift(
                            drift,
                            rel_loc=drift_rel,
                            item_id=id6,
                            artifact_type="backlog",
                        ),
                    )
                )

        # 3. Spec plan target preconditions.
        elif atype == "spec" and action == "plan":
            if check_live_status:
                st = _read_entry_state(
                    repo_path, entry, record_type="spec", abs_path=abs_path
                )
                if st is not None:
                    live_status = str(getattr(st, "status", "") or "").strip().lower()
                    if live_status not in ("approved", "implementing"):
                        findings.append(
                            PreflightFinding(
                                scope=SCOPE_ITEM,
                                rule="preflight.spec-status-drifted",
                                item_id=id6,
                                location=rel_path,
                                detail=(
                                    f"Spec '{id6}' is currently in status {live_status!r} on disk "
                                    "(expected 'approved' or 'implementing'). Dispatching spec production "
                                    "guarantees a SPEC-TRANSITION-FAILED fail-gate after spending a turn."
                                ),
                                remedy=(
                                    f"Inspect `aw show {id6}` (or set status with "
                                    f'`aw specs set approved {id6} --by-human --message "..."`), '
                                    f"then re-run `aw {host} run {id6}`."
                                ),
                            )
                        )

            spec_drifts = (
                list(_releases.check_blocks_release(repo_path))
                if release_drifts is None
                else list(release_drifts)
            )
            for drift in spec_drifts:
                if _is_info_severity(drift):
                    continue
                rule = str(getattr(drift, "rule", "") or "").strip()
                if rule != _BLOCKS_RELEASE_DANGLING_RULE:
                    continue
                raw_loc = str(getattr(drift, "location", "") or "")
                drift_rel = _pc.drift_location_rel_to_repo(raw_loc, repo_path)
                if not _drift_matches_entry(
                    drift_rel, raw_loc, repo_path, id6, rel_path, abs_path
                ):
                    continue
                detail = str(getattr(drift, "detail", "") or "").strip()
                findings.append(
                    PreflightFinding(
                        scope=SCOPE_ITEM,
                        rule=rule,
                        item_id=id6,
                        location=drift_rel,
                        detail=_detail_with_gate_reason(
                            detail,
                            "Dispatching spec production for a spec carrying a dangling concrete Blocks-Release propagates an unresolvable release gate to generated IPDs and violates aw check release-gates.",
                        ),
                        remedy=_remedy_for_release_drift(
                            drift,
                            rel_loc=drift_rel,
                            item_id=id6,
                            artifact_type="spec",
                        ),
                    )
                )

        # 4. IPD execute / orchestrate target preconditions.
        elif atype == "ipd" and action in ("execute", "orchestrate"):
            # 4a. Durable carrier obligation (execute ONLY; never review or orchestrate).
            if action == "execute" and abs_path is not None and abs_path.is_file():
                disp = _ce._plan_disposition(repo_path, abs_path)
                if disp not in _TERMINAL_DISPOSITIONS:
                    try:
                        plan_text = abs_path.read_text(
                            encoding="utf-8", errors="replace"
                        )
                    except OSError:
                        plan_text = ""
                    if plan_text:
                        carrier_drifts = _ce.evaluate_durable_carrier(
                            repo_path,
                            plan_path=abs_path,
                            plan_text=plan_text,
                        )
                        for drift in carrier_drifts:
                            if _is_info_severity(drift):
                                continue
                            rule = str(getattr(drift, "rule", "") or "").strip()
                            if not rule:
                                continue
                            drift_rel = _pc.drift_location_rel_to_repo(
                                str(getattr(drift, "location", "") or abs_path),
                                repo_path,
                            )
                            detail = str(getattr(drift, "detail", "") or "").strip()
                            remedy = str(getattr(drift, "recovery", "") or "").strip()
                            if not remedy:
                                remedy = (
                                    "Record `- Carrier: <id6>`, `- Carrier-Evidence: <path>`, "
                                    "or `- Carrier-Declined: <reason>` on each uncarried deferred "
                                    f"item or open question in {drift_rel}."
                                )
                            findings.append(
                                PreflightFinding(
                                    scope=SCOPE_ITEM,
                                    rule=rule,
                                    item_id=id6,
                                    location=drift_rel,
                                    detail=_detail_with_gate_reason(
                                        detail,
                                        "Dispatching execute guarantees a pre-transition finalize fail-gate after spending a turn.",
                                    ),
                                    remedy=remedy,
                                )
                            )

            # 4b. Wedged finalize journal (execute and orchestrate).
            if id6:
                journal = _il.read_finalize_journal(repo_path, id6)
                if (
                    isinstance(journal, Mapping)
                    and str(journal.get("phase") or "").strip()
                    == _il.PHASE_UNKNOWN_OUTCOME
                ):
                    jpath = _il.finalize_journal_path(repo_path, id6)
                    jrel = _pc.drift_location_rel_to_repo(str(jpath), repo_path)
                    findings.append(
                        PreflightFinding(
                            scope=SCOPE_ITEM,
                            rule="preflight.finalize-journal-wedged",
                            item_id=id6,
                            location=jrel,
                            detail=(
                                f"Finalize journal for IPD '{id6}' is wedged in phase "
                                f"'{_il.PHASE_UNKNOWN_OUTCOME}' ({_il.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME}) "
                                f"at {jrel}. Dispatching guarantees finalize precheck refusal after spending a turn."
                            ),
                            remedy=(
                                f"Inspect git history and working-tree state for '{id6}' to confirm "
                                f"whether the prior finalize commit landed, resolve or remove the wedged "
                                f"journal at {jrel} before retrying, then re-run `aw {host} run {id6}`."
                            ),
                        )
                    )

            # 4c. Orchestrator dirty unowned edit (orchestrate only).
            if action == "orchestrate" and abs_path is not None and abs_path.is_file():
                storage_ctx = _il._plan_storage_context(repo_path, abs_path)
                if storage_ctx.git_root is not None:
                    meta_rel = _il._companion_meta_log_rel(
                        storage_ctx.git_root,
                        _il._plans_dir_of(repo_path, abs_path),
                        id6,
                    )
                    unowned = _il._assert_rollup_touched_only_owned_paths(
                        storage_ctx.git_root,
                        storage_ctx.plan_git_rel,
                        meta_rel=meta_rel,
                    )
                    if unowned is not None:
                        findings.append(
                            PreflightFinding(
                                scope=SCOPE_ITEM,
                                rule="preflight.orchestrator-dirty-file",
                                item_id=id6,
                                location=rel_path,
                                detail=_detail_with_gate_reason(
                                    unowned,
                                    "Retiring this orchestrator guarantees ROLLUP_REFUSED_UNOWNED_EDIT.",
                                ),
                                remedy=(
                                    f"Commit or revert the uncommitted edits on orchestrator '{id6}' "
                                    f"(and its companion metadata log if modified), then re-run `aw {host} run {id6}`."
                                ),
                            )
                        )

    return _dedupe_findings(findings)


def evaluate_queue_preflight(
    repo: Path,
    queue: Sequence[Mapping[str, Any]],
    *,
    host: str = "oc",
) -> PreflightReport:
    """Evaluate Category A and Category B preflight checks across a whole queue in one scan scope."""
    from agent_workflows import artifact_meta as _am
    from agent_workflows import selectors as _sel

    repo_path = Path(repo)
    actionable = [
        e
        for e in queue
        if _entry_status(e) == "queued" and _entry_action(e) in _ACTIONABLE_ACTIONS
    ]
    if not actionable:
        return PreflightReport(findings=())

    with _sel.scan_once(), _am.scan_once(), _am.ephemeral_if_uninitialized():
        release_drifts, from_spec_drifts = _collect_shared_release_drifts(
            repo_path, actionable
        )
        findings: list[PreflightFinding] = list(
            evaluate_repo_preflight(
                repo_path,
                actionable,
                host=host,
                release_drifts=release_drifts,
                from_spec_drifts=from_spec_drifts,
            )
        )
        for entry in actionable:
            findings.extend(
                evaluate_item_preflight(
                    repo_path,
                    entry,
                    host=host,
                    release_drifts=release_drifts,
                    check_live_status=False,
                )
            )

    return PreflightReport(findings=_dedupe_findings(findings))


def evaluate_dispatch_preflight(
    repo: Path,
    entry: Mapping[str, Any],
    *,
    queue: Sequence[Mapping[str, Any]] = (),
    host: str = "oc",
) -> PreflightReport:
    """Evaluate Category A and Category B pre-dispatch checks for one runnable queue entry."""
    from agent_workflows import artifact_meta as _am
    from agent_workflows import selectors as _sel

    repo_path = Path(repo)
    effective_queue: tuple[Mapping[str, Any], ...] = tuple(queue) if queue else (entry,)
    drift_scope: tuple[Mapping[str, Any], ...] = (
        effective_queue if entry in effective_queue else (*effective_queue, entry)
    )

    with _sel.scan_once(), _am.scan_once(), _am.ephemeral_if_uninitialized():
        release_drifts, from_spec_drifts = _collect_shared_release_drifts(
            repo_path, drift_scope
        )
        repo_findings = evaluate_repo_preflight(
            repo_path,
            drift_scope,
            host=host,
            release_drifts=release_drifts,
            from_spec_drifts=from_spec_drifts,
        )
        item_findings = evaluate_item_preflight(
            repo_path,
            entry,
            host=host,
            release_drifts=release_drifts,
            check_live_status=True,
        )

    return PreflightReport(findings=_dedupe_findings((*repo_findings, *item_findings)))


def format_preflight_findings(
    report: PreflightReport,
    *,
    host: str = "oc",
    color: bool | None = None,
) -> list[str]:
    """Render operator-facing ``[RUN-PREFLIGHT-GATE]`` blocks grouped by scope.

    Repo-wide (Category A) findings are grouped separately from item-level
    (Category B) findings. Styling matches ``runner_shared.enforce_freeze_time_refusal``.
    """
    if report.ok:
        return []

    from agent_workflows import runner_shared as _rs

    enabled_color = _rs.should_color(sys.stderr) if color is None else bool(color)
    pal = _rs.Palette(enabled_color)
    blocks: list[str] = []

    repo_findings = report.repo_findings
    if repo_findings:
        if len(repo_findings) == 1:
            f = repo_findings[0]
            lines = [
                f"{RUN_PREFLIGHT_GATE_TAG} Repository preflight failed ({f.rule}):"
            ]
            if f.location:
                lines.append(f"  Target:  {f.location}")
            lines.append(f"  Problem: {f.detail}")
            lines.append(f"  Next:    {f.remedy}")
            blocks.append("\n".join(lines))
        else:
            lines = [
                f"{RUN_PREFLIGHT_GATE_TAG} Repository preflight failed ({len(repo_findings)} blocking condition(s)):"
            ]
            for f in repo_findings:
                loc_part = f" {f.location}:" if f.location else ""
                lines.append(f"  - [{f.rule}]{loc_part} {f.detail}")
                lines.append(f"    Next: {f.remedy}")
            blocks.append("\n".join(lines))

    item_findings = report.item_findings
    if item_findings:
        grouped_items: dict[str, list[PreflightFinding]] = {}
        for f in item_findings:
            grouped_items.setdefault(f.item_id, []).append(f)

        for item_id, group in grouped_items.items():
            styled_id = pal(item_id, "bold", "yellow") if item_id else "<unknown>"
            if len(group) == 1:
                f = group[0]
                loc_part = f" ({f.location})" if f.location else ""
                lines = [
                    f"{RUN_PREFLIGHT_GATE_TAG} Item {styled_id}{loc_part} fails {f.rule}:",
                    f"  Problem: {f.detail}",
                    f"  Next:    {f.remedy}",
                ]
                blocks.append("\n".join(lines))
            else:
                lines = [
                    f"{RUN_PREFLIGHT_GATE_TAG} Item {styled_id} fails {len(group)} preflight check(s):"
                ]
                for f in group:
                    loc_part = f" ({f.location})" if f.location else ""
                    lines.append(f"  - [{f.rule}]{loc_part}: {f.detail}")
                    lines.append(f"    Next: {f.remedy}")
                blocks.append("\n".join(lines))

    return blocks
