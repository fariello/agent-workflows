"""Orchestrator review readiness and coverage verification.

Spec 76hik-sih74 Section 2.5d and ipd-structure-and-linting Section 10 rule 19.

Evaluates whether an orchestrator plan (- Kind: orchestrator) is ready for review:
1. Every row of ## Child IPDs names a child that exists on disk.
2. Every child is to-review, reviewed, approved, auto-approved, or executed;
   a child not in a terminal directory also passes author-checkpoint lint.
3. Checklist rows conform to spec 94van-duw76 R1a (IPD-S407).
4. Coverage record is pass and matches the current text fingerprint;
   when ask=True, probes the model if absent or stale.

All first-party imports are function-local.
"""

from __future__ import annotations

import argparse
import contextlib
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, NamedTuple

# Finding codes (stable strings)
CODE_TABLE_UNUSABLE = "child-table-unusable"
CODE_CHILD_UNAUTHORED = "child-unauthored"
CODE_CHILD_OPEN_ENDED = "child-open-ended"
CODE_CHILD_STATUS = "child-status-not-ready"
CODE_CHILD_TERMINAL = "child-terminal-status"
CODE_CHILD_LINT = "child-lint-failing"
CODE_PEER_UNDECLARED = "undeclared-peer"
CODE_PEER_AMBIGUOUS = "ambiguous-peer"
CODE_ROW_NONCONFORMING = "orchestrator-row-nonconforming"
CODE_COVERAGE_ABSENT = "coverage-record-absent"
CODE_COVERAGE_STALE = "coverage-record-stale"
CODE_COVERAGE_FAIL = "coverage-fail"
CODE_COVERAGE_COULD_NOT_ASK = "coverage-could-not-ask"
CODE_COVERAGE_UNKNOWN = "coverage-unknown"
CODE_COVERAGE_NOT_WRITTEN = "coverage-record-not-written"

_ALL_FINDING_CODES: frozenset[str] = frozenset(
    {
        CODE_TABLE_UNUSABLE,
        CODE_CHILD_UNAUTHORED,
        CODE_CHILD_OPEN_ENDED,
        CODE_CHILD_STATUS,
        CODE_CHILD_TERMINAL,
        CODE_CHILD_LINT,
        CODE_PEER_UNDECLARED,
        CODE_PEER_AMBIGUOUS,
        CODE_ROW_NONCONFORMING,
        CODE_COVERAGE_ABSENT,
        CODE_COVERAGE_STALE,
        CODE_COVERAGE_FAIL,
        CODE_COVERAGE_COULD_NOT_ASK,
        CODE_COVERAGE_UNKNOWN,
        CODE_COVERAGE_NOT_WRITTEN,
    }
)

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

# Condition 4 code set exported for runner consumers (spec 76hik-sih74 2.5d / Order 04 58qop-muj91)
CONDITION_4_CODES: frozenset[str] = frozenset(
    {
        CODE_COVERAGE_ABSENT,
        CODE_COVERAGE_STALE,
        CODE_COVERAGE_FAIL,
        CODE_COVERAGE_COULD_NOT_ASK,
        CODE_COVERAGE_UNKNOWN,
        CODE_COVERAGE_NOT_WRITTEN,
    }
)

# Remedy text constants satisfying spec 94van-duw76 R7:
# states invariant, forbids deleting checklist, names legitimate remedies.
REMEDY_CHILD_UNAUTHORED = (
    "author the missing child and its row; do not delete the checklist"
)
REMEDY_CHILD_OPEN_ENDED = (
    "author the missing child and its row; do not delete the checklist"
)
REMEDY_TABLE_UNUSABLE = (
    "author the missing child and its row; do not delete the checklist"
)
REMEDY_CHILD_STATUS = (
    "bring the child to `to-review` with `aw ipd set to-review <child-id6>`"
)
REMEDY_CHILD_TERMINAL = (
    "remove or reassign the retired child's row in the orchestrator's "
    "## Child IPDs table, assign any work it owned to another child by id6 or "
    "add a child for it, then run `aw ipd coverage <id6>`; for a terminal status "
    "in the wrong directory, re-run `aw ipd set <status> <child-id6>` so the file "
    "lands in its terminal directory; do not delete the checklist"
)
REMEDY_CHILD_LINT = "fix the child's named lint finding"
REMEDY_PEER_UNDECLARED = (
    "declare the peer in tracked `.aw/config/project.json` under `federation.peers` "
    "or correct the project qualifier in the orchestrator's `## Child IPDs` table; "
    "do not delete the checklist"
)
REMEDY_PEER_AMBIGUOUS = (
    "pin one checkout in machine-local `.aw/config/local.json` under "
    "`federation.paths.<peer>`; do not delete the checklist"
)
REMEDY_ROW_NONCONFORMING = (
    "move the step to a child with dependencies that put it in the right order, "
    "or remove it because it is redundant; do not delete the checklist"
)
REMEDY_COVERAGE_RECORD = "run `aw ipd coverage <id6>`"
REMEDY_COVERAGE_FAIL = (
    "assign the quoted obligation by id6 to a child in the table or add a child for it; "
    "do not delete the checklist"
)
REMEDY_COVERAGE_COULD_NOT_ASK = "retry with `aw ipd coverage <id6>`"
REMEDY_COVERAGE_NOT_WRITTEN = (
    "resolve the write error reported above (for dirty-worktree refusals, commit or stash "
    "the plan's changes or re-run with `--no-commit`), then re-run `aw ipd coverage <id6>`"
)

REMEDIES: dict[str, str] = {
    CODE_TABLE_UNUSABLE: REMEDY_TABLE_UNUSABLE,
    CODE_CHILD_UNAUTHORED: REMEDY_CHILD_UNAUTHORED,
    CODE_CHILD_OPEN_ENDED: REMEDY_CHILD_OPEN_ENDED,
    CODE_CHILD_STATUS: REMEDY_CHILD_STATUS,
    CODE_CHILD_TERMINAL: REMEDY_CHILD_TERMINAL,
    CODE_CHILD_LINT: REMEDY_CHILD_LINT,
    CODE_PEER_UNDECLARED: REMEDY_PEER_UNDECLARED,
    CODE_PEER_AMBIGUOUS: REMEDY_PEER_AMBIGUOUS,
    CODE_ROW_NONCONFORMING: REMEDY_ROW_NONCONFORMING,
    CODE_COVERAGE_ABSENT: REMEDY_COVERAGE_RECORD,
    CODE_COVERAGE_STALE: REMEDY_COVERAGE_RECORD,
    CODE_COVERAGE_FAIL: REMEDY_COVERAGE_FAIL,
    CODE_COVERAGE_COULD_NOT_ASK: REMEDY_COVERAGE_COULD_NOT_ASK,
    CODE_COVERAGE_UNKNOWN: REMEDY_COVERAGE_RECORD,
    CODE_COVERAGE_NOT_WRITTEN: REMEDY_COVERAGE_NOT_WRITTEN,
}

_ORDER_TOKEN_RE = re.compile(r"^(?:order\s*)?(?P<order>\d+)$", re.IGNORECASE)
_READY_CHILD_STATUSES = frozenset(
    {"to-review", "reviewed", "approved", "auto-approved", "executed"}
)


class Finding(NamedTuple):
    """One reason an orchestrator plan is not ready for review."""

    code: str
    subject: str
    detail: str
    remedy: str
    questions: tuple[tuple[str, str], ...] = ()


class ReviewReadiness(NamedTuple):
    """The aggregate review-readiness evaluation for an IPD."""

    applies: bool
    ready: bool
    findings: tuple[Finding, ...] = ()
    id6: str = ""
    setid: str = ""
    cached: bool = False
    calls: int = 0
    written: bool = False
    committed: bool = False
    write_detail: str = ""
    notes: tuple[str, ...] = ()


def _first_set_token(raw: Any) -> str:
    """Return the terse set-id before any parenthetical description."""
    s = str(raw or "").strip()
    if not s:
        return ""
    head = s.split("(", 1)[0].strip()
    parts = head.split()
    return parts[0] if parts else ""


def _state_plan_status(st: Any) -> str:
    """Return canonical plan status from an artifact_meta.State (D-1)."""
    from agent_workflows import plans as _plans

    raw = getattr(st, "legacy_raw_status", None) or getattr(st, "status", None)
    if not raw:
        raw = getattr(st, "loose_status", None)
    if not raw:
        return ""
    toks = str(raw).strip().split()
    if not toks:
        return ""
    if len(toks) > 1:
        return _plans.normalize_status(toks[0]) or ""
    low = toks[0].lower()
    if low in _plans.RECOGNIZED:
        return low
    return toks[0]


def _read_plan_state(repo_path: Path, path: Path, text: str | None = None) -> Any:
    """Read plan metadata via artifact_meta.resolve/read, falling back to read_text (D-3)."""
    from agent_workflows import artifact_meta as _am
    from agent_workflows import artifact_naming as _an
    from agent_workflows import lane_containment as _lc

    resolved = path.resolve()
    ctx = _am.legacy_context(repo_path)
    records_root = Path(ctx.logical_roots["records"])
    staged_root = _lc.companion_staged_records_root(repo_path)
    is_staged = False
    if staged_root is not None:
        staged_res = staged_root.resolve()
        if staged_res != records_root.resolve() and resolved.is_relative_to(staged_res):
            ctx = type(
                "_StagedOrchReadinessCtx",
                (),
                {
                    "logical_roots": {
                        **ctx.logical_roots,
                        "records": str(staged_res),
                    },
                    "physical_classes": getattr(ctx, "physical_classes", {}),
                    "repo_root": getattr(ctx, "repo_root", Path(repo_path).resolve()),
                    "target_repo": getattr(ctx, "target_repo", None),
                },
            )()
            records_root = staged_res
            is_staged = True
    scan_repo = _am._scan_repo_root(ctx, records_root) or Path(repo_path).resolve()

    try:
        stored = _am.stored_path(resolved, records_root, scan_repo)
    except ValueError:
        stored = None

    if stored is not None:
        cache_cm: Any = (
            _am.force_in_memory_cache() if is_staged else contextlib.nullcontext()
        )
        with _am.scan_once(), _am.ephemeral_if_uninitialized(), cache_cm:
            try:
                canonical_stored = _am.resolve(stored, project_context=ctx)
            except Exception:
                canonical_stored = None
            if canonical_stored:
                cand_id6: str | None = None
                parts = _an.identity_parts(resolved.name)
                if parts and parts[3]:
                    cand_id6 = parts[3]
                if cand_id6:
                    try:
                        if (
                            _am.resolve(cand_id6, project_context=ctx)
                            == canonical_stored
                        ):
                            return _am.read(cand_id6, project_context=ctx)
                    except Exception:
                        pass
                try:
                    rows = _am.query(
                        type="ipd", path=canonical_stored, project_context=ctx
                    )
                    for row in rows.rows:
                        if row.id6 and row.path == canonical_stored:
                            return _am.read(row.id6, project_context=ctx)
                except Exception:
                    pass

    raw_text = (
        text
        if text is not None
        else resolved.read_text(encoding="utf-8", errors="replace")
    )
    return _am.read_text(raw_text, record_type="ipd")


def resolve_all_set_memberships(repo: Path | str) -> dict[str, Any]:
    """Query the plans metadata cache once and return {setid: SetMembership} for batch lookups."""
    from agent_workflows import artifact_meta as _am
    from agent_workflows import lane_containment as _lc
    from agent_workflows import layout as _layout
    from agent_workflows import runner_shared as _rs
    from agent_workflows import selectors as _selectors

    root = Path(repo)
    ctx = _am.legacy_context(root)
    records_root = Path(ctx.logical_roots["records"])
    scan_repo = _am._scan_repo_root(ctx, records_root) or root.resolve()

    with _am.scan_once(), _am.ephemeral_if_uninitialized():
        rows = _am.query(type="ipd", project_context=ctx, include_fields=True)

    resolved_entries: list[tuple[Path, Any]] = []
    for st in rows.rows:
        if getattr(st, "id_derived", False):
            continue
        id6 = (st.id6 or "").strip()
        if not id6 or not st.path:
            continue
        try:
            path = _am.source_path(st.path, records_root, scan_repo)
        except ValueError:
            continue
        if path.name == "README.md":
            continue
        resolved_entries.append((path, st))

    staged_root = _lc.companion_staged_records_root(root)
    if staged_root is not None:
        staged_root_res = staged_root.resolve()
        records_root_res = records_root.resolve()
        baseline = _lc.read_companion_staged_baseline(root)
        staged_rels: set[str] = set()
        staged_ids: set[str] = set()
        staged_entries: list[tuple[Path, Any]] = []
        staged_plans = staged_root / "plans"
        if staged_plans.is_dir():
            with _am.scan_once(), _am.force_in_memory_cache():
                for sp in sorted(staged_plans.rglob("*.md")):
                    if sp.name in _selectors._SKIP_NAMES:
                        continue
                    try:
                        rel_parts = sp.relative_to(staged_plans).parts[:-1]
                    except ValueError:
                        continue
                    if any(
                        part in _layout.RECORD_SCAN_EXCLUDED_DIRS for part in rel_parts
                    ):
                        continue
                    if not sp.is_file():
                        continue
                    try:
                        rel_rec = (
                            sp.resolve(strict=True)
                            .relative_to(staged_root_res)
                            .as_posix()
                        )
                    except (OSError, ValueError):
                        continue
                    staged_rels.add(rel_rec)
                    try:
                        st = _read_plan_state(root, sp)
                    except OSError:
                        continue
                    if getattr(st, "id_derived", False):
                        continue
                    st_id6 = (getattr(st, "id6", None) or "").strip()
                    if not st_id6:
                        continue
                    staged_ids.add(st_id6.lower())
                    staged_entries.append((sp, st))

        filtered_base: list[tuple[Path, Any]] = []
        for base_path, base_st in resolved_entries:
            rel_rec_base: str | None
            try:
                rel_rec_base = (
                    base_path.resolve().relative_to(records_root_res).as_posix()
                )
            except (OSError, ValueError):
                rel_rec_base = None
            if rel_rec_base is not None:
                if rel_rec_base in staged_rels:
                    continue
                if (
                    rel_rec_base in baseline
                    and not (staged_root / rel_rec_base).exists()
                ):
                    continue
            if (getattr(base_st, "id6", None) or "").strip().lower() in staged_ids:
                continue
            filtered_base.append((base_path, base_st))

        resolved_entries = filtered_base + staged_entries

    resolved_entries.sort(key=lambda item: item[0])

    grouped: dict[str, list[_rs.SetMember]] = {}
    for path, st in resolved_entries:
        st_fields = st.fields or {}
        setid = (
            (st.set_id or "").strip()
            or _first_set_token(getattr(st, "legacy_raw_set", None))
            or _first_set_token(st_fields.get("set"))
        )
        if not setid:
            continue
        raw_order = st_fields.get("order")
        if raw_order is None:
            raw_order = getattr(st, "order_nn", None)
        try:
            order: int | None = (
                int(str(raw_order).strip()) if raw_order is not None else None
            )
        except (ValueError, TypeError):
            order = None
        raw_kind = st_fields.get("plan_role")
        member = _rs.SetMember(
            id6=(st.id6 or "").strip(),
            order=order,
            kind=(str(raw_kind) if raw_kind is not None else "").strip(),
            status=_state_plan_status(st),
            path=path,
        )
        grouped.setdefault(setid, []).append(member)

    res: dict[str, _rs.SetMembership] = {}
    for setid, members in grouped.items():
        orch: _rs.SetMember | None = None
        children: list[_rs.SetMember] = []
        for m in members:
            if m.is_orchestrator:
                if orch is None:
                    orch = m
                else:
                    children.append(m)
            else:
                children.append(m)
        children.sort(key=lambda m: (m.order is None, m.order or 0, m.id6))
        res[setid] = _rs.SetMembership(
            setid=setid, orchestrator=orch, children=tuple(children)
        )
    return res


def diagnostic_finding_code(message: str) -> str | None:
    """Return the canonical CODE_* token at the start of an IPD-S408 diagnostic message."""
    cleaned = _ANSI_RE.sub("", str(message or "")).strip()
    if not cleaned:
        return None
    cut_positions = [pos for sep in (" (", ":") if (pos := cleaned.find(sep)) >= 0]
    if cut_positions:
        token = cleaned[: min(cut_positions)].strip()
    else:
        token = cleaned.split(None, 1)[0]
    return token if token in _ALL_FINDING_CODES else None


def is_coverage_stale_diagnostic(message: str) -> bool:
    """Return True only when an IPD-S408 diagnostic message has finding code CODE_COVERAGE_STALE."""
    return diagnostic_finding_code(message) == CODE_COVERAGE_STALE


def find_stale_orchestrators_in_sets(
    repo: Path | str,
    setids: Iterable[str],
) -> list[tuple[str, str, Path, ReviewReadiness]]:
    """Return non-terminal orchestrators in `setids` whose coverage record is stale."""
    from agent_workflows import coverage_record as _cr
    from agent_workflows import run_selection_policy as _rsp
    from agent_workflows import selectors as _sel

    normalized = sorted({str(s).strip() for s in setids if str(s or "").strip()})
    if not normalized:
        return []

    repo_path = Path(repo)
    stale: list[tuple[str, str, Path, ReviewReadiness]] = []
    with _sel.scan_once():
        memberships = resolve_all_set_memberships(repo_path)
        for setid in normalized:
            membership = memberships.get(setid)
            if membership is None or membership.orchestrator is None:
                continue
            orch = membership.orchestrator
            if not orch.path.is_file() or _rsp.is_in_terminal_directory(str(orch.path)):
                continue
            try:
                text = orch.path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            plan_state = _read_plan_state(repo_path, orch.path, text=text)
            rec = _cr.read(text, state=plan_state, plan_path=orch.path, repo=repo_path)
            is_curr = _cr.is_current(
                text, state=plan_state, plan_path=orch.path, repo=repo_path
            )
            if not (
                rec.verdict in (_cr.COVERAGE_PASS, _cr.COVERAGE_FAIL)
                and bool(rec.fingerprint)
                and not is_curr
            ):
                continue
            res = review_readiness(
                repo_path, orch.path, ask=False, membership=membership
            )
            if any(f.code == CODE_COVERAGE_STALE for f in res.findings):
                stale.append((orch.id6, setid, orch.path, res))
    return stale


def review_readiness(
    repo: Path | str,
    plan_path: Path | str,
    *,
    ask: bool = False,
    model: str | None = None,
    host: str | None = None,
    state: Mapping[str, Any] | None = None,
    asker: Any = None,
    runner: Any = None,
    membership: Any = None,
    retry_budget: int | None = None,
    status_overrides: Mapping[str, str] | None = None,
    suppress_commit: bool = False,
) -> ReviewReadiness:
    """Evaluate whether the orchestrator at `plan_path` is ready for review (spec 76hik-sih74 2.5d).

    Returns a :class:`ReviewReadiness` tuple.
    Non-orchestrator plans return applies=False, ready=True.
    """
    from agent_workflows import coverage_record as _cr
    from agent_workflows import ipd_lint as _ipd_lint
    from agent_workflows import run_selection_policy as _rsp
    from agent_workflows import runner_shared as _rs
    from agent_workflows import selectors as _sel

    repo_path = Path(repo)
    path = Path(plan_path)
    if not path.is_absolute():
        path = (repo_path / path).resolve()

    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return ReviewReadiness(
            applies=False,
            ready=False,
            findings=(
                Finding(
                    code=CODE_TABLE_UNUSABLE,
                    subject=str(plan_path),
                    detail=f"cannot read plan file: {exc}",
                    remedy=REMEDY_TABLE_UNUSABLE,
                ),
            ),
        )

    with _sel.scan_once():
        plan_state = _read_plan_state(repo_path, path, text=text)
        plan_fields = getattr(plan_state, "fields", None) or {}
        kind = str(plan_fields.get("plan_role") or "").strip()
        id6 = (
            ""
            if getattr(plan_state, "id_derived", False)
            else (getattr(plan_state, "id6", None) or "").strip()
        )
        setid = (
            (getattr(plan_state, "set_id", None) or "").strip()
            or _first_set_token(getattr(plan_state, "legacy_raw_set", None))
            or _first_set_token(plan_fields.get("set"))
        )

        if kind != "orchestrator":
            return ReviewReadiness(
                applies=False, ready=True, findings=(), id6=id6, setid=setid
            )

        doc = _ipd_lint.parse(text, state=plan_state)

        findings: list[Finding] = []
        notes: list[str] = []

        # Condition 1: child table rows
        active_membership = membership
        if active_membership is None:
            active_membership = _rs.read_set_membership(repo_path, setid)

        unauthored_tokens, parsed = _rs.find_unauthored_child_rows(
            text, active_membership, repo=repo_path, ignore_qualified=True
        )
        if not parsed:
            findings.append(
                Finding(
                    code=CODE_TABLE_UNUSABLE,
                    subject=id6,
                    detail="child table is absent or could not be parsed",
                    remedy=REMEDY_TABLE_UNUSABLE,
                )
            )
        else:
            for token in unauthored_tokens:
                if _ORDER_TOKEN_RE.match(token) is None:
                    findings.append(
                        Finding(
                            code=CODE_CHILD_OPEN_ENDED,
                            subject=token,
                            detail=f"row {token!r} in '## Child IPDs' is open-ended or unresolvable",
                            remedy=REMEDY_CHILD_OPEN_ENDED,
                        )
                    )
                else:
                    findings.append(
                        Finding(
                            code=CODE_CHILD_UNAUTHORED,
                            subject=token,
                            detail=f"row {token!r} in '## Child IPDs' resolves to no plan on disk",
                            remedy=REMEDY_CHILD_UNAUTHORED,
                        )
                    )

        # Condition 2: children status and lint
        if parsed:
            from agent_workflows import ipd_schema as _ipd_schema

            declared_rows, _ = _rs.parse_declared_child_rows(text)
            children_by_order: dict[int, list[_rs.SetMember]] = {}
            for c in active_membership.children:
                if c.order is not None:
                    children_by_order.setdefault(c.order, []).append(c)
            children_by_id6 = {c.id6.lower(): c for c in active_membership.children}
            parent_id6_lower = id6.lower()

            def _is_retired_member(member: _rs.SetMember) -> bool:
                eff_status = (
                    status_overrides.get(member.id6)
                    if (status_overrides and member.id6 in status_overrides)
                    else member.status
                )
                in_term = _rsp.is_in_terminal_directory(member.path)
                is_exec_dir = (
                    member.path.parent.name == "executed"
                    or "/executed/" in member.path.as_posix()
                )
                if eff_status == "executed" and in_term and is_exec_dir:
                    return False
                return bool(eff_status in _ipd_schema.TERMINAL or in_term)

            checked_child_ids: set[str] = set()
            checked_peer_children: set[tuple[str, str]] = set()
            fed_policy_loaded = False
            declared_peers: frozenset[str] = frozenset()
            peer_cache: dict[str, tuple[Any, Any, str | None]] = {}

            for row in declared_rows:
                if row.project is not None and row.id6 is not None:
                    peer_key = (row.project, row.id6)
                    if peer_key in checked_peer_children:
                        continue
                    checked_peer_children.add(peer_key)
                    qual_label = f"{row.project}/{row.id6}"

                    from agent_workflows import check_engine as _ce
                    from agent_workflows import federation as _fed
                    from agent_workflows import project_schema as _ps

                    if not fed_policy_loaded:
                        _local_proj, declared_peers = _ce._read_local_federation_policy(
                            repo_path
                        )
                        fed_policy_loaded = True

                    # (a) Check declared membership in tracked project.json federation.peers FIRST (D1).
                    if (
                        not _ps.validate_federation_name(row.project)
                        or row.project not in declared_peers
                    ):
                        findings.append(
                            Finding(
                                code=CODE_PEER_UNDECLARED,
                                subject=qual_label,
                                detail=(
                                    f"qualified child {qual_label!r} references peer "
                                    f"{row.project!r}, which is not declared in tracked "
                                    "federation.peers in .aw/config/project.json"
                                ),
                                remedy=REMEDY_PEER_UNDECLARED,
                            )
                        )
                        continue

                    # (b) Resolve the peer read-only via federation.resolve_peer + inventory_peer_at_ref (D6, R4.6).
                    if row.project not in peer_cache:
                        peer_res = _fed.resolve_peer(repo_path, row.project)
                        peer_inv: Any = None
                        inv_err: str | None = None
                        if (
                            peer_res.status == _fed.PEER_STATUS_RESOLVED
                            and peer_res.peer_root is not None
                            and peer_res.ref_name
                            and peer_res.commit_hash
                        ):
                            try:
                                peer_inv = _fed.inventory_peer_at_ref(
                                    peer_res.peer_root,
                                    peer_res.ref_name,
                                    records_rel=peer_res.records_rel or ".aw/records",
                                )
                            except (ValueError, OSError) as exc:
                                inv_err = f"peer-ref-error: {exc}"
                        peer_cache[row.project] = (peer_res, peer_inv, inv_err)

                    peer_res, peer_inv, inv_err = peer_cache[row.project]

                    # (c) Ambiguous peer emits CODE_PEER_AMBIGUOUS naming candidates and local.json pin remedy (D5).
                    if peer_res.status == _fed.PEER_STATUS_AMBIGUOUS:
                        cands = (
                            ", ".join(peer_res.candidates)
                            if peer_res.candidates
                            else "multiple checkouts"
                        )
                        findings.append(
                            Finding(
                                code=CODE_PEER_AMBIGUOUS,
                                subject=qual_label,
                                detail=(
                                    f"qualified child {qual_label!r}: peer {row.project!r} "
                                    f"matches multiple repositories ({cands}); pin one "
                                    "checkout in .aw/config/local.json under "
                                    f"federation.paths.{row.project}"
                                ),
                                remedy=REMEDY_PEER_AMBIGUOUS.replace(
                                    "<peer>", row.project
                                ),
                            )
                        )
                        continue

                    # (d) Unavailable peer emits informational note only (NEVER child-unauthored, R5.1).
                    if peer_res.status != _fed.PEER_STATUS_RESOLVED or peer_inv is None:
                        reason = inv_err or peer_res.reason or "peer-not-found"
                        notes.append(
                            f"peer-unavailable: {qual_label} "
                            f"(declared peer {row.project!r} is unavailable: {reason})"
                        )
                        continue

                    # (e) Resolved peer: inspect ref inventory strictly read-only (never local lint_file on peer working tree).
                    ref_desc = (
                        f"{peer_res.ref_name} ({peer_res.commit_hash[:12]})"
                        if peer_res.ref_name and peer_res.commit_hash
                        else (peer_res.ref_name or "integration ref")
                    )
                    peer_plans = [
                        a for a in peer_inv.get(row.id6) if a.artifact_type == "plans"
                    ]
                    if not peer_plans:
                        findings.append(
                            Finding(
                                code=CODE_CHILD_UNAUTHORED,
                                subject=qual_label,
                                detail=(
                                    f"qualified child {qual_label!r} in '## Child IPDs' "
                                    f"resolves to no plan in peer {row.project!r} at {ref_desc}"
                                ),
                                remedy=REMEDY_CHILD_UNAUTHORED,
                            )
                        )
                        continue

                    peer_art = peer_plans[0]
                    peer_status = (peer_art.status or "").strip().lower()
                    peer_bucket = (peer_art.bucket or "").strip().lower()
                    eff_peer_status = peer_status or (
                        peer_bucket if peer_bucket == "executed" else ""
                    )
                    if peer_status in ("superseded", "not-executed") or peer_bucket in (
                        "superseded",
                        "not-executed",
                    ):
                        eff_st = peer_status or peer_bucket
                        findings.append(
                            Finding(
                                code=CODE_CHILD_TERMINAL,
                                subject=qual_label,
                                detail=(
                                    f"qualified child {qual_label!r} has status {eff_st!r} "
                                    f"in peer {row.project!r} at {ref_desc} "
                                    "(terminal or retired child may not remain in '## Child IPDs' table)"
                                ),
                                remedy=REMEDY_CHILD_TERMINAL,
                            )
                        )
                    elif eff_peer_status not in _READY_CHILD_STATUSES:
                        findings.append(
                            Finding(
                                code=CODE_CHILD_STATUS,
                                subject=qual_label,
                                detail=(
                                    f"qualified child {qual_label!r} has status "
                                    f"{eff_peer_status!r} in peer {row.project!r} at {ref_desc} "
                                    "(must be to-review, reviewed, approved, auto-approved, or executed)"
                                ),
                                remedy=REMEDY_CHILD_STATUS,
                            )
                        )
                    continue

                matched_children: list[_rs.SetMember] = []
                if row.id6 is not None:
                    # Resolve by the row's explicitly declared id6 rather than by order number,
                    # so a split row reassigned to a replacement Set orchestrator does not pull in
                    # the retired same-order child from the original Set. If the declared id6 does
                    # not exist on disk at all, fall back ONLY to non-retired same-order children
                    # (never to a retired sibling).
                    if row.id6 in children_by_id6:
                        matched_children.append(children_by_id6[row.id6])
                    elif row.id6 != parent_id6_lower:
                        ext_member = _rs.resolve_plan_member_by_id6(repo_path, row.id6)
                        if ext_member is not None:
                            matched_children.append(ext_member)
                        else:
                            m_ord = _ORDER_TOKEN_RE.match(row.order_token)
                            if m_ord is not None:
                                ord_val = int(m_ord.group("order"))
                                order_members = children_by_order.get(ord_val, [])
                                matched_children.extend(
                                    c
                                    for c in order_members
                                    if not _is_retired_member(c)
                                )
                else:
                    m_ord = _ORDER_TOKEN_RE.match(row.order_token)
                    if m_ord is not None:
                        ord_val = int(m_ord.group("order"))
                        order_members = children_by_order.get(ord_val, [])
                        active_members = [
                            c for c in order_members if not _is_retired_member(c)
                        ]
                        matched_children.extend(
                            active_members if active_members else order_members
                        )

                for child in matched_children:
                    if child.id6 in checked_child_ids:
                        continue
                    checked_child_ids.add(child.id6)

                    child_status = (
                        status_overrides.get(child.id6)
                        if (status_overrides and child.id6 in status_overrides)
                        else child.status
                    )
                    in_terminal = _rsp.is_in_terminal_directory(child.path)
                    is_executed_dir = (
                        child.path.parent.name == "executed"
                        or "/executed/" in child.path.as_posix()
                    )
                    if child_status == "executed" and in_terminal and is_executed_dir:
                        # A child under executed/ with Status: executed is ready without being linted
                        continue

                    if child_status in _ipd_schema.TERMINAL or in_terminal:
                        findings.append(
                            Finding(
                                code=CODE_CHILD_TERMINAL,
                                subject=child.id6,
                                detail=f"child {child.id6} has status {child_status!r} (terminal or retired child may not remain in '## Child IPDs' table)",
                                remedy=REMEDY_CHILD_TERMINAL,
                            )
                        )
                    elif child_status not in _READY_CHILD_STATUSES:
                        findings.append(
                            Finding(
                                code=CODE_CHILD_STATUS,
                                subject=child.id6,
                                detail=f"child {child.id6} has status {child_status!r} (must be to-review, reviewed, approved, auto-approved, or executed)",
                                remedy=REMEDY_CHILD_STATUS,
                            )
                        )
                    else:
                        # Child status is in ready set; lint it if not in terminal directory
                        if not in_terminal:
                            child_lint = _ipd_lint.lint_file(
                                child.path, checkpoint="author", suppress_s408=True
                            )
                            if not child_lint.passing:
                                diag_summary = "; ".join(
                                    f"{d.code} {d.message}"
                                    for d in child_lint.diagnostics
                                )
                                questions_list: list[tuple[str, str]] = []
                                has_c_oq = any(
                                    d.code == _ipd_lint.C_OQ
                                    for d in child_lint.diagnostics
                                )
                                if has_c_oq:
                                    oq_headings: dict[str, str] = {}
                                    try:
                                        child_text = child.path.read_text(
                                            encoding="utf-8", errors="replace"
                                        )
                                        from agent_workflows import (
                                            ipd_schema as _ipd_schema,
                                        )

                                        for c_line in child_text.splitlines():
                                            m_oq = _ipd_schema.OQ_HEADING_RE.match(
                                                c_line.rstrip()
                                            )
                                            if m_oq:
                                                oq_headings[m_oq.group(1)] = m_oq.group(
                                                    2
                                                ).strip()
                                    except OSError:
                                        pass
                                    for d in child_lint.diagnostics:
                                        if d.code == _ipd_lint.C_OQ:
                                            oq_id = d.message.split(":", 1)[0].strip()
                                            if oq_id in oq_headings:
                                                pair = (oq_id, oq_headings[oq_id])
                                                if pair not in questions_list:
                                                    questions_list.append(pair)
                                findings.append(
                                    Finding(
                                        code=CODE_CHILD_LINT,
                                        subject=child.id6,
                                        detail=f"child {child.id6} fails author lint: {diag_summary}",
                                        remedy=REMEDY_CHILD_LINT,
                                        questions=tuple(questions_list),
                                    )
                                )

        # Condition 2b: orchestrator itself must not leave Item-Dependencies at `unresolved`
        from agent_workflows import ipd_schema as _orch_ipd_schema

        orch_raw_deps = None
        if plan_state is not None and isinstance(
            getattr(plan_state, "fields", None), Mapping
        ):
            orch_raw_deps = plan_state.fields.get("item_dependencies")
        if (
            isinstance(orch_raw_deps, str)
            and orch_raw_deps.strip() == _orch_ipd_schema.ITEM_DEPENDENCIES_UNRESOLVED
        ):
            orch_id_label = id6 or path.name
            findings.append(
                Finding(
                    code=_orch_ipd_schema.RULE_IPD_DEP_UNRESOLVED,
                    subject=orch_id_label,
                    detail=(
                        f"orchestrator {orch_id_label} still has Item-Dependencies set to "
                        "the `unresolved` scaffold sentinel"
                    ),
                    remedy=(
                        f"Resolve with `aw ipd dependencies set {orch_id_label} none|<edge...>` "
                        "(for an orchestrator, typically `executed:<child-id>` edges or `none`)."
                    ),
                )
            )

        # Condition 3: checklist row conformance
        row_result = _ipd_lint.orchestrator_row_conformance(text, doc=doc)
        if not row_result.conforming:
            for r in row_result.findings:
                findings.append(
                    Finding(
                        code=CODE_ROW_NONCONFORMING,
                        subject=r.ident or f"line {r.line}",
                        detail=r.message,
                        remedy=REMEDY_ROW_NONCONFORMING,
                    )
                )

        # Condition 4: coverage record (read-only lookup inside scan_once; any ask=True write runs below)
        rec = _cr.read(text, state=plan_state, plan_path=path, repo=repo_path)
        is_curr = _cr.is_current(text, state=plan_state, plan_path=path, repo=repo_path)
    cached = False
    calls = 0
    written = False
    committed = False
    write_detail = ""

    if is_curr:
        cached = True
        calls = 0
        if rec.verdict == _cr.COVERAGE_FAIL:
            if rec.quotes:
                for q in rec.quotes:
                    findings.append(
                        Finding(
                            code=CODE_COVERAGE_FAIL,
                            subject=id6,
                            detail=f"uncovered obligation: {q}",
                            remedy=REMEDY_COVERAGE_FAIL,
                        )
                    )
            else:
                findings.append(
                    Finding(
                        code=CODE_COVERAGE_FAIL,
                        subject=id6,
                        detail="coverage verdict is fail",
                        remedy=REMEDY_COVERAGE_FAIL,
                    )
                )
    else:
        # Not current (absent or stale)
        if not ask:
            cached = False
            calls = 0
            if rec.verdict == _cr.COVERAGE_ABSENT or not rec.fingerprint:
                findings.append(
                    Finding(
                        code=CODE_COVERAGE_ABSENT,
                        subject=id6,
                        detail=f"plan has no coverage record (never checked); run `aw ipd coverage {id6}`",
                        remedy=REMEDY_COVERAGE_RECORD,
                    )
                )
            else:
                findings.append(
                    Finding(
                        code=CODE_COVERAGE_STALE,
                        subject=id6,
                        detail=f"plan changed since the check on {rec.date} (fingerprint mismatch); run `aw ipd coverage {id6}`",
                        remedy=REMEDY_COVERAGE_RECORD,
                    )
                )
        else:
            # ask=True: probe the model
            resolved_host = host or "oc"
            resolved_budget = (
                retry_budget
                if retry_budget is not None
                else _rs.resolve_retry_budget(None, repo=repo_path)
            )
            probe_state: dict[str, Any] = dict(state) if state is not None else {}
            opts = dict(probe_state.get("options") or {})
            if model:
                opts["model"] = model
            if suppress_commit:
                opts["commit"] = False
            probe_state["options"] = opts

            target = _rs.ProbeTarget(
                id6=id6,
                position=0,
                setid=setid,
                path=path,
                text=text,
            )
            outcome = _rs.probe_orchestrator(
                probe_state,
                target,
                repo=repo_path,
                host=resolved_host,
                retry_budget=resolved_budget,
                asker=asker,
                runner=runner,
                commit=(not suppress_commit),
            )
            cached = outcome.cached
            calls = outcome.calls
            written = getattr(outcome, "written", False)
            committed = getattr(outcome, "committed", False)
            write_attempted = getattr(outcome, "write_attempted", False)
            write_detail = getattr(outcome, "write_detail", "")

            if not cached and write_attempted and not written:
                findings.append(
                    Finding(
                        code=CODE_COVERAGE_NOT_WRITTEN,
                        subject=id6,
                        detail=write_detail or "coverage record could not be written",
                        remedy=REMEDY_COVERAGE_NOT_WRITTEN,
                    )
                )

            if outcome.answer == _rs.PROBE_ANSWER_EXECUTIONS:
                if outcome.quotes:
                    for q in outcome.quotes:
                        findings.append(
                            Finding(
                                code=CODE_COVERAGE_FAIL,
                                subject=id6,
                                detail=f"uncovered obligation: {q}",
                                remedy=REMEDY_COVERAGE_FAIL,
                            )
                        )
                else:
                    findings.append(
                        Finding(
                            code=CODE_COVERAGE_FAIL,
                            subject=id6,
                            detail="coverage verdict is fail",
                            remedy=REMEDY_COVERAGE_FAIL,
                        )
                    )
            elif outcome.answer == _rs.PROBE_ANSWER_COULD_NOT_ASK:
                findings.append(
                    Finding(
                        code=CODE_COVERAGE_COULD_NOT_ASK,
                        subject=id6,
                        detail=f"could not reach coverage probe: {outcome.detail}; retry with `aw ipd coverage {id6}`",
                        remedy=REMEDY_COVERAGE_COULD_NOT_ASK,
                    )
                )
            elif outcome.answer != _rs.PROBE_ANSWER_NO_EXECUTIONS:
                findings.append(
                    Finding(
                        code=CODE_COVERAGE_UNKNOWN,
                        subject=id6,
                        detail=f"unknown probe answer: {outcome.answer} ({outcome.detail})",
                        remedy=REMEDY_COVERAGE_RECORD,
                    )
                )

    ready = len(findings) == 0
    return ReviewReadiness(
        applies=True,
        ready=ready,
        findings=tuple(findings),
        id6=id6,
        setid=setid,
        cached=cached,
        calls=calls,
        written=written,
        committed=committed,
        write_detail=write_detail,
        notes=tuple(notes),
    )


def render_human(
    result: ReviewReadiness,
    *,
    target_status: str | None = None,
    term: Any = None,
) -> str:
    """Render a human-readable summary of review readiness."""
    if not result.applies:
        return (
            f"Plan {result.id6 or '<unknown>'} is not an orchestrator (not applicable)."
        )
    if result.ready:
        if not result.notes:
            return f"Orchestrator {result.id6} is ready for review."
        use_color = bool(term is not None and getattr(term, "color", False))
        ready_lines = [f"Orchestrator {result.id6} is ready for review."]
        for n in result.notes:
            note_hdr = term.colorize("Note:", "bold") if use_color else "Note:"
            ready_lines.append(f"  - {note_hdr} {n}")
        return "\n".join(ready_lines)

    use_color = bool(term is not None and getattr(term, "color", False))
    from agent_workflows import term as _term_mod

    child_status_map: dict[str, str] = {}
    for f in result.findings:
        if f.code in (CODE_CHILD_STATUS, CODE_CHILD_TERMINAL):
            m = re.search(r"has status '([^']+)'", f.detail)
            if m:
                child_status_map[f.subject] = m.group(1)

    norm_target = (target_status or "").strip().lower()
    if norm_target in ("reviewed", "approved", "auto-approved"):
        target_disp = norm_target
        if use_color:
            target_resolved = _term_mod.resolve_lifecycle("plans", norm_target)
            target_disp = term.style_lifecycle_text(norm_target, target_resolved)

        setid_disp = term.colorize(result.setid, "bold") if use_color else result.setid
        lines = [
            f"Refusing to set {target_disp} for orchestrator {result.id6} (set {setid_disp}):"
        ]

        child_subjects = list(
            dict.fromkeys(
                f.subject
                for f in result.findings
                if f.code
                in (
                    CODE_CHILD_STATUS,
                    CODE_CHILD_TERMINAL,
                    CODE_CHILD_LINT,
                    CODE_CHILD_UNAUTHORED,
                    CODE_CHILD_OPEN_ENDED,
                    CODE_PEER_UNDECLARED,
                    CODE_PEER_AMBIGUOUS,
                )
            )
        )
        if child_subjects:
            formatted_children: list[str] = []
            for cs in child_subjects:
                if use_color and cs in child_status_map:
                    st = child_status_map[cs]
                    res = _term_mod.resolve_lifecycle("plans", st)
                    formatted_children.append(
                        term.format_lifecycle_compact(cs, res, word=True)
                    )
                else:
                    formatted_children.append(cs)
            lines.append(
                f"  An orchestrator may not advance while a child in its Set is not ready ({', '.join(formatted_children)})."
            )
        else:
            lines.append(
                "  An orchestrator may not advance while its requirements are not ready."
            )
    else:
        lines = [f"Orchestrator {result.id6} is not ready for review:"]

    for f in result.findings:
        subj = f.subject
        if (
            use_color
            and f.code in (CODE_CHILD_STATUS, CODE_CHILD_TERMINAL)
            and subj in child_status_map
        ):
            st = child_status_map[subj]
            res = _term_mod.resolve_lifecycle("plans", st)
            subj = term.format_lifecycle_compact(subj, res, word=True)

        remedy_hdr = term.colorize("Remedy:", "bold") if use_color else "Remedy:"

        if f.questions:
            lines.append(f"  - [{f.code}] {subj}: child {f.subject} fails author lint:")
            for q_id, q_title in f.questions:
                lines.append(f"    - {q_id}: {q_title}")
        else:
            lines.append(f"  - [{f.code}] {subj}: {f.detail}")
        lines.append(f"    {remedy_hdr} {f.remedy}")

    if result.notes:
        for n in result.notes:
            note_hdr = term.colorize("Note:", "bold") if use_color else "Note:"
            lines.append(f"  - {note_hdr} {n}")
    return "\n".join(lines)


def render_agent(
    result: ReviewReadiness, *, cmd: str = "ipd coverage"
) -> dict[str, Any]:
    """Produce a schema-valid aw.agent/v1 result record."""
    outcome = "clean" if result.ready else "findings"
    exit_code = 0 if result.ready else 1
    summary = (
        f"orchestrator {result.id6} is ready for review"
        if result.ready
        else f"orchestrator {result.id6} is not ready for review ({len(result.findings)} finding(s))"
    )
    return {
        "schema": "aw.agent/v1",
        "kind": "result",
        "cmd": cmd,
        "exit": exit_code,
        "outcome": outcome,
        "verified": True,
        "complete": True,
        "summary": summary,
        "data": {
            "id6": result.id6,
            "setid": result.setid,
            "ready": result.ready,
            "cached": result.cached,
            "calls": result.calls,
            "written": result.written,
            "committed": result.committed,
            "write_detail": result.write_detail,
            "notes": list(result.notes),
            "finding_codes": [f.code for f in result.findings],
            "findings": [
                {
                    "code": f.code,
                    "subject": f.subject,
                    "detail": f.detail,
                    "remedy": f.remedy,
                }
                for f in result.findings
            ],
        },
    }


def run_coverage(
    args: argparse.Namespace, term: Any = None, context: Any = None
) -> int:
    """CLI implementation of `aw ipd coverage <id6|setid|path>...`."""
    from agent_workflows import agent_schema as _as
    from agent_workflows import artifact_meta as _am
    from agent_workflows import runner_profiles as _rp
    from agent_workflows import selectors as _sel
    from agent_workflows.result_types import select_output

    ctx = context or select_output(args)

    def _emit_machine(rec: dict[str, Any]) -> None:
        if ctx.is_agent and ctx.fields:
            rec = _as.filter_record_fields(rec, ctx.fields)
        print(_as.render_jsonl_record(rec), end="")

    cwd = Path.cwd()
    repo_root: Path | None = None
    raw_targets = getattr(args, "targets", None) or []

    from agent_workflows import project_context

    explicit_dir = getattr(args, "dir", None)
    if explicit_dir:
        repo_root = Path(explicit_dir).resolve()

    if repo_root is None:
        for t in raw_targets:
            try:
                cand_p = Path(t)
                if cand_p.exists():
                    owner = project_context.record_owner_root(cand_p)
                    if owner is not None:
                        repo_root = owner
                        break
                    resolved_cand = cand_p.resolve()
                    for anc in resolved_cand.parents:
                        if (anc / ".aw" / "records").is_dir():
                            repo_root = anc
                            break
                    if repo_root is not None:
                        break
            except Exception:
                pass

    if repo_root is None:
        repo_root = project_context.find_project_root(cwd)

    if repo_root is None:
        for anc in [cwd] + list(cwd.parents):
            if (anc / ".aw").is_dir() or (anc / ".agents").is_dir():
                repo_root = anc
                break
    if not repo_root:
        err_msg = "no agent-workflows project root located"
        if ctx.is_agent or ctx.is_json:
            rec = {
                "schema": _as.SCHEMA_VERSION,
                "kind": "result",
                "cmd": "ipd coverage",
                "exit": 2,
                "outcome": "cannot-run",
                "verified": False,
                "complete": False,
                "summary": err_msg,
                "detail": err_msg,
            }
            _emit_machine(rec)
            return 2
        print(f"error: {err_msg}")
        return 2

    if not raw_targets:
        err_msg = "no orchestrator selected; specify one or more id6, setid, or path arguments"
        if ctx.is_agent or ctx.is_json:
            rec = {
                "schema": _as.SCHEMA_VERSION,
                "kind": "result",
                "cmd": "ipd coverage",
                "exit": 2,
                "outcome": "cannot-run",
                "verified": False,
                "complete": False,
                "summary": err_msg,
                "detail": err_msg,
            }
            _emit_machine(rec)
            return 2
        print(f"error: {err_msg}")
        return 2

    # Resolve launch profile for host/model defaults
    host_arg = getattr(args, "host", None)
    model_arg = getattr(args, "model", None)
    no_commit = bool(getattr(args, "no_commit", False))

    resolved_host = host_arg or "oc"
    resolved_model = model_arg
    try:
        cfg = _rp.load()
        resolved = _rp.resolve(
            cfg, runner=resolved_host, model=resolved_model, generic=True
        )
        if resolved.runner:
            resolved_host = resolved.runner
        if not model_arg and resolved.model:
            resolved_model = resolved.model
    except _rp.RunnerProfileError as exc:
        err_msg = str(exc)
        if ctx.is_agent or ctx.is_json:
            rec = {
                "schema": _as.SCHEMA_VERSION,
                "kind": "result",
                "cmd": "ipd coverage",
                "exit": 2,
                "outcome": "cannot-run",
                "verified": False,
                "complete": False,
                "summary": err_msg,
                "detail": err_msg,
            }
            _emit_machine(rec)
            return 2
        print(f"error: {err_msg}")
        return 2
    except (KeyError, ValueError, AttributeError, OSError):
        resolved_host = host_arg or "oc"

    state: dict[str, Any] = {
        "options": {
            "model": resolved_model or "",
            "runner": resolved_host,
            "commit": not no_commit,
        }
    }

    # Resolve targets to plans
    plan_paths: list[Path] = []
    for token in raw_targets:
        p = Path(token)
        if not p.is_absolute():
            p = (repo_root / p).resolve()
        if p.is_file():
            if p not in plan_paths:
                plan_paths.append(p)
            continue
        resolution = _sel.resolve(repo_root, "plans", token)
        for rp in sorted(resolution.paths):
            if rp not in plan_paths:
                plan_paths.append(rp)

    if not plan_paths:
        err_msg = f"no matching plans found for targets: {raw_targets}"
        if ctx.is_agent or ctx.is_json:
            rec = {
                "schema": _as.SCHEMA_VERSION,
                "kind": "result",
                "cmd": "ipd coverage",
                "exit": 2,
                "outcome": "cannot-run",
                "verified": False,
                "complete": False,
                "summary": err_msg,
                "detail": err_msg,
            }
            _emit_machine(rec)
            return 2
        print(f"error: {err_msg}")
        return 2

    # Filter to orchestrator plans
    orchestrator_plans: list[Path] = []
    non_orchestrator_plans: list[Path] = []
    orch_setids: dict[Path, str] = {}
    with _am.scan_once(), _am.ephemeral_if_uninitialized():
        for p in plan_paths:
            try:
                st = _read_plan_state(repo_root, p)
            except OSError:
                continue
            st_fields = getattr(st, "fields", None) or {}
            if str(st_fields.get("plan_role") or "").strip() == "orchestrator":
                orchestrator_plans.append(p)
                orch_setids[p] = (
                    (getattr(st, "set_id", None) or "").strip()
                    or _first_set_token(getattr(st, "legacy_raw_set", None))
                    or _first_set_token(st_fields.get("set"))
                )
            else:
                non_orchestrator_plans.append(p)

    if not orchestrator_plans:
        err_msg = "no orchestrator plans selected among targets"
        if ctx.is_agent or ctx.is_json:
            rec = {
                "schema": _as.SCHEMA_VERSION,
                "kind": "result",
                "cmd": "ipd coverage",
                "exit": 2,
                "outcome": "cannot-run",
                "verified": False,
                "complete": False,
                "summary": err_msg,
                "detail": err_msg,
            }
            _emit_machine(rec)
            return 2
        print(f"error: {err_msg}")
        return 2

    # Run review_readiness(..., ask=True)
    memberships = resolve_all_set_memberships(repo_root)
    results: list[ReviewReadiness] = []
    for orch_path in orchestrator_plans:
        res = review_readiness(
            repo_root,
            orch_path,
            ask=True,
            model=resolved_model,
            host=resolved_host,
            state=state,
            membership=memberships.get(orch_setids.get(orch_path, "")),
            suppress_commit=no_commit,
        )
        results.append(res)

    all_ready = all(r.ready for r in results)
    all_written = all(r.written or r.cached for r in results)
    exit_code = 0 if (all_ready and all_written) else 1

    if ctx.is_agent or ctx.is_json:
        outcome = "clean" if (all_ready and all_written) else "findings"
        summary = (
            f"all {len(results)} selected orchestrator(s) ready for review"
            if (all_ready and all_written)
            else f"{sum(1 for r in results if not r.ready or not (r.written or r.cached))} of {len(results)} orchestrator(s) not ready for review"
        )
        orch_data = [
            {
                "id6": r.id6,
                "setid": r.setid,
                "ready": r.ready,
                "cached": r.cached,
                "calls": r.calls,
                "written": r.written,
                "committed": r.committed,
                "write_detail": r.write_detail,
                "notes": list(r.notes),
                "finding_codes": [f.code for f in r.findings],
                "findings": [
                    {
                        "code": f.code,
                        "subject": f.subject,
                        "detail": f.detail,
                        "remedy": f.remedy,
                    }
                    for f in r.findings
                ],
            }
            for r in results
        ]
        first = orch_data[0] if orch_data else {}
        data_block: dict[str, Any] = {
            "orchestrators": orch_data,
            "id6": first.get("id6", ""),
            "ready": first.get("ready", False),
            "cached": first.get("cached", False),
            "calls": first.get("calls", 0),
            "written": first.get("written", False),
            "committed": first.get("committed", False),
            "write_detail": first.get("write_detail", ""),
            "notes": first.get("notes", []),
            "finding_codes": first.get("finding_codes", []),
        }
        if non_orchestrator_plans:
            resolved_root = repo_root.resolve()
            not_app: list[str] = []
            for p in non_orchestrator_plans:
                try:
                    not_app.append(p.resolve().relative_to(resolved_root).as_posix())
                except ValueError:
                    not_app.append(p.name)
            data_block["not_applicable"] = not_app

        rec = {
            "schema": _as.SCHEMA_VERSION,
            "kind": "result",
            "cmd": "ipd coverage",
            "exit": exit_code,
            "outcome": outcome,
            "verified": True,
            "complete": True,
            "summary": summary,
            "data": data_block,
        }
        _emit_machine(rec)
        return exit_code

    # Human rendering
    for r in results:
        print(render_human(r))
        if r.cached:
            pass
        elif r.written and r.committed:
            print("  (record written and committed)")
        elif r.written and not r.committed:
            reason = r.write_detail or (
                "commit suppressed by --no-commit" if no_commit else "not committed"
            )
            print(f"  (record written, not committed: {reason})")
        else:
            reason = r.write_detail or "record not written"
            print(f"  (record NOT written: {reason})")
    for non_p in non_orchestrator_plans:
        print(f"Plan {non_p.name} is not an orchestrator (not applicable).")
    return exit_code
