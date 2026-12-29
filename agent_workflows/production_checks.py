"""Deterministic verifiers for production actions (artdispatch 85niz-xez46).

Pure-ish module implementing the verification codes from spec 76hik-sih74 4.8 / 52zoy-zeg35 4.4 / 72wad-nit19:
  - SPEC-PLAN-COUNT
  - SPEC-PLAN-CONFORMANCE
  - SPEC-PLAN-GATE-CARRY
  - SPEC-PLAN-TRACE

Each verifier returns a list of findings `[(code, plan_or_source_id6, message)]` rendered from the
76hik-sih74 4.8 message templates.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Container, Mapping, NamedTuple, Sequence

from agent_workflows import artifact_core as _core
from agent_workflows import artifact_meta as _am
from agent_workflows import artifact_naming as _an
from agent_workflows import check_engine as _ce
from agent_workflows import ipd_lint as _lint

_CARRIER_RULE = "check.ipd-uncarried-obligation"
_TERMINAL_DISPOSITIONS = frozenset(("executed", "superseded", "not-executed"))

# Spec requirement IDs cutover (spec 72wad-nit19 Section 5.1 / IPD 49cod-cab33 E-06): specs adopt
# requirement and acceptance IDs GOING FORWARD, so a spec whose FILENAME date is at or after
# the cutover is bound by SPEC-PLAN-TRACE, while a pre-cutover spec is grandfathered.
# THIS CONSTANT IS THE FALLBACK, NOT THE BOUNDARY: `spec_requires_requirement_ids` resolves
# `config.resolve_cutover_date(repo, "spec_requirement_ids")` FIRST, so a repository moves its
# own boundary in `.aw/config/project.json` and never by editing Python. The fallback is non-None
# DELIBERATELY, avoiding BOTH documented failure modes: a config-only resolver fails open to
# None in a fresh clone or CI checkout lacking install history and grandfathers every spec
# forever (the decoration mode), while a constant-only rule ships an immovable date in a
# repo that already moved that capability into config.
SPEC_REQUIREMENT_IDS_CUTOVER_DATE = (
    "20261001"  # compact YYYYMMDD; bound iff filename date >= this
)

_SPEC_DATE_RE = re.compile(r"\A(\d{8})-")
_GRADUATE_REF_RE = re.compile(
    rf"{_core.ARTIFACT_ID_PATTERN}|run-[0-9a-zA-Z]+", re.ASCII
)


def spec_requires_requirement_ids(filename: str, repo_root: Path | None = None) -> bool:
    """True iff a spec filename's leading YYYYMMDD date is at/after the spec_requirement_ids cutover.

    When repo_root is provided, resolves dynamically via resolve_cutover_date(repo_root, 'spec_requirement_ids').
    Falls back to SPEC_REQUIREMENT_IDS_CUTOVER_DATE when unconfigured or repo_root is omitted.
    A filename with no parseable leading date is treated as pre-cutover (returns False) so a legacy
    or unusually-named spec is grandfathered. Front-matter `- Date:` is not consulted.
    """
    m = _SPEC_DATE_RE.match(Path(filename).name)
    if m is None:
        return False
    cutover: str | None = None
    if repo_root is not None:
        from agent_workflows import config as _config

        cutover = _config.resolve_cutover_date(
            repo_root, "spec_requirement_ids", compact=True
        )
    if cutover is None:
        cutover = SPEC_REQUIREMENT_IDS_CUTOVER_DATE
    return m.group(1) >= cutover


class HandoffPlan(NamedTuple):
    """An active plan linking a backlog item or spec in a production handoff."""

    path: Path
    id6: str
    status: str
    kind: str
    set: str | None

    @property
    def set_id(self) -> str | None:
        return self.set


def _meta_context(repo: Path) -> tuple[Any, Path, Path]:
    """Return ``(project_context, records_root, scan_repo)`` for ``artifact_meta`` reads."""
    ctx = _am.legacy_context(repo)
    records_root = Path(ctx.logical_roots["records"])
    scan_repo = _am._scan_repo_root(ctx, records_root) or Path(repo).resolve()
    return ctx, records_root, scan_repo


def _plan_id_from_state(st: Any, path: Path) -> str:
    """Extract canonical artifact id from an ``artifact_meta.State``, falling back to filename."""
    if st is not None:
        if (
            not getattr(st, "id_derived", False)
            and getattr(st, "id6", None)
            and _core.is_valid_artifact_id(st.id6)
        ):
            return str(st.id6)
        loose_id = getattr(st, "loose_id", None)
        if loose_id and _core.is_valid_artifact_id(str(loose_id)):
            return str(loose_id)
    parts = _an.identity_parts(path.name)
    if parts and parts[3] and _core.is_valid_artifact_id(parts[3]):
        return parts[3]
    return path.stem


def _from_backlog_ids_from_state(st: Any) -> tuple[str, ...]:
    """Return canonical ``From-Backlog`` artifact IDs from an ``artifact_meta.State``."""
    if st is None:
        return ()
    raw = (getattr(st, "fields", None) or {}).get("from_backlog")
    return _lint.S.parse_from_backlog_ids(raw)


def _from_backlog_from_state(st: Any) -> str | None:
    """Return canonical ``From-Backlog`` value (single or comma-joined IDs) from an ``artifact_meta.State``."""
    ids = _from_backlog_ids_from_state(st)
    return ", ".join(ids) if ids else None


def _from_spec_from_state(st: Any) -> str | None:
    """Return stripped ``From-Spec`` value from an ``artifact_meta.State``, or None."""
    if st is None:
        return None
    raw = (getattr(st, "fields", None) or {}).get("from_spec")
    if raw is None:
        return None
    val = str(raw).strip()
    return val or None


def _blocks_release_from_state(st: Any) -> str | None:
    """Return stripped ``Blocks-Release`` value from an ``artifact_meta.State``, or None."""
    if st is None:
        return None
    raw = (getattr(st, "fields", None) or {}).get("blocks_release")
    if not raw:
        raw = getattr(st, "loose_blocks_release", None)
    if raw is None:
        return None
    val = str(raw).strip()
    return val or None


def _set_from_state(st: Any) -> str | None:
    """Return declared terse Set token from an ``artifact_meta.State``, or None."""
    if st is None:
        return None
    raw = getattr(st, "legacy_raw_set", None)
    if raw:
        val = str(raw).strip()
        return val or None
    if getattr(st, "created_at", None) is not None and getattr(st, "set_id", None):
        val = str(st.set_id).strip()
        return val or None
    return None


def _read_staged_state(
    repo: Path,
    staged_root: Path,
    path: Path,
    *,
    record_type: str,
    raw_text: str | None = None,
) -> Any:
    """Read metadata for a companion-staged lane artifact from ``<staged_root>/meta/<id6>.jsonl``."""
    text = raw_text if raw_text is not None else path.read_text(encoding="utf-8")
    cand_id6 = _am.read_mirror_id6(text)
    if not cand_id6:
        parts = _an.identity_parts(path.name)
        cand_id6 = parts[3] if (parts and parts[3]) else None
    if cand_id6 and _core.is_valid_artifact_id(cand_id6):
        staged_res = staged_root.resolve()
        if (staged_res / "meta" / f"{cand_id6}.jsonl").is_file():
            base_ctx = _am.legacy_context(repo)
            staged_ctx = type(
                "_StagedProdMetaCtx",
                (),
                {
                    "logical_roots": {
                        **base_ctx.logical_roots,
                        "records": str(staged_res),
                    },
                    "physical_classes": getattr(base_ctx, "physical_classes", {}),
                    "repo_root": getattr(base_ctx, "repo_root", Path(repo).resolve()),
                    "target_repo": getattr(base_ctx, "target_repo", None),
                },
            )()
            with _am.scan_once(), _am.ephemeral_if_uninitialized():
                try:
                    return _am.read(cand_id6, project_context=staged_ctx)
                except Exception:
                    pass
    return _am.read_text(text, record_type=record_type)


def _read_plan_state(repo: Path, path: Path, text: str | None = None) -> Any:
    """Read plan metadata via ``artifact_meta.resolve``/``read``, falling back to ``read_text``."""
    from agent_workflows import lane_containment as _lc

    resolved = path.resolve()
    staged_root = _lc.companion_staged_records_root(repo)
    if staged_root is not None:
        try:
            resolved.relative_to(staged_root.resolve())
            return _read_staged_state(
                repo, staged_root, resolved, record_type="ipd", raw_text=text
            )
        except ValueError:
            pass
    ctx, records_root, scan_repo = _meta_context(repo)
    try:
        stored = _am.stored_path(resolved, records_root, scan_repo)
    except ValueError:
        stored = None

    if stored is not None:
        with _am.scan_once(), _am.ephemeral_if_uninitialized():
            try:
                canonical_stored = _am.resolve(stored, project_context=ctx)
            except Exception:
                canonical_stored = None
            if canonical_stored:
                parts = _an.identity_parts(resolved.name)
                cand_id6 = parts[3] if (parts and parts[3]) else None
                if cand_id6 and _core.is_valid_artifact_id(cand_id6):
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

    raw_text = text if text is not None else resolved.read_text(encoding="utf-8")
    return _am.read_text(raw_text, record_type="ipd")


def _iter_cached_plans(repo: Path) -> list[tuple[Path, Any]]:
    """Query cached plan IPDs under either layout's plans tree, skipping excluded/ignored dirs."""
    from agent_workflows import lane_containment as _lc
    from agent_workflows.project_context import project_records_dir

    repo = Path(repo)
    ctx, records_root, scan_repo = _meta_context(repo)
    ignored_dirs = _core.get_ignored_dirs(repo)
    plan_bases = [
        b.resolve()
        for b in (
            project_records_dir(repo) / "plans",
            repo / ".agents" / "plans",
        )
        if b.is_dir() and not _core.is_ignored_path(b, repo, ignored_dirs)
    ]
    staged_root = _lc.companion_staged_records_root(repo)
    if not plan_bases and staged_root is None:
        return []

    out: list[tuple[Path, Any]] = []
    seen: set[Path] = set()
    if plan_bases:
        with _am.scan_once(), _am.ephemeral_if_uninitialized():
            res = _am.query(type="ipd", project_context=ctx, include_fields=True)

        for st in res.rows:
            if not st.path:
                continue
            try:
                p = _am.source_path(st.path, records_root, scan_repo)
            except ValueError:
                continue
            if not p.name.endswith(".ipd.md") or p.name in _ce._SKIP_NAMES:
                continue
            p_res = p.resolve()
            if p_res in seen:
                continue
            matched_base: Path | None = None
            for base in plan_bases:
                try:
                    p_res.relative_to(base)
                    matched_base = base
                    break
                except ValueError:
                    continue
            if matched_base is None:
                continue
            if _ce._is_record_excluded_dir(
                p_res, matched_base
            ) or _core.is_ignored_path(p, repo, ignored_dirs):
                continue
            seen.add(p_res)
            out.append((p, st))

    if staged_root is not None:
        staged_root_res = staged_root.resolve()
        records_root_res = records_root.resolve()
        baseline = _lc.read_companion_staged_baseline(repo)
        staged_plans = staged_root / "plans"
        staged_entries: list[tuple[Path, Any]] = []
        staged_rels: set[str] = set()
        staged_ids: set[str] = set()
        if staged_plans.is_dir():
            for sp in sorted(staged_plans.rglob("*.ipd.md")):
                if sp.name in _ce._SKIP_NAMES or _ce._is_record_excluded_dir(
                    sp, staged_plans
                ):
                    continue
                try:
                    raw_text = sp.read_text(encoding="utf-8")
                    rel_rec = sp.resolve().relative_to(staged_root_res).as_posix()
                except (OSError, ValueError):
                    continue
                st = _read_staged_state(
                    repo, staged_root, sp, record_type="ipd", raw_text=raw_text
                )
                staged_rels.add(rel_rec)
                staged_ids.add(_plan_id_from_state(st, sp).lower())
                staged_entries.append((sp, st))
        if staged_entries or baseline:
            filtered: list[tuple[Path, Any]] = []
            for p, st in out:
                try:
                    rel_rec = p.resolve().relative_to(records_root_res).as_posix()
                except (OSError, ValueError):
                    rel_rec = None
                if rel_rec and (
                    rel_rec in staged_rels
                    or (rel_rec in baseline and not (staged_root / rel_rec).exists())
                ):
                    continue
                if _plan_id_from_state(st, p).lower() in staged_ids:
                    continue
                filtered.append((p, st))
            out = filtered + staged_entries
    return sorted(out, key=lambda item: str(item[0]))


def existing_handoff_plans(
    repo: Path,
    source_type: str,
    source_id6: str,
    *,
    exclude_ids: Container[str] | None = None,
) -> list[HandoffPlan]:
    """Return active (non-terminal-disposition) plans linking the source in path order."""
    repo = Path(repo)
    source_id6 = str(source_id6).strip().lower()
    results: list[HandoffPlan] = []
    for p, st in _iter_cached_plans(repo):
        disp = _ce._plan_disposition(repo, p)
        if disp in _TERMINAL_DISPOSITIONS:
            continue
        p_id = _plan_id_from_state(st, p)
        if exclude_ids is not None and p_id in exclude_ids:
            continue

        if source_type in ("backlog", "From-Backlog"):
            from_bkl_ids = _from_backlog_ids_from_state(st)
            if source_id6 not in {x.lower() for x in from_bkl_ids}:
                continue
        elif source_type in ("spec", "From-Spec"):
            from_spec = _from_spec_from_state(st)
            if not from_spec or from_spec.lower() != source_id6:
                continue
        else:
            continue

        status = _ce._plan_status_from_state(st) or ""
        kind = str((st.fields or {}).get("plan_role") or "").strip()
        set_val = _set_from_state(st)

        results.append(
            HandoffPlan(
                path=p,
                id6=p_id,
                status=status,
                kind=kind,
                set=set_val,
            )
        )
    return sorted(results, key=lambda x: str(x.path))


def _read_from_backlog(text: str) -> str | None:
    """The plan's canonical `- From-Backlog:` ID(s), or None when absent, sentinel, or malformed."""
    return _from_backlog_from_state(_am.read_text(text, record_type="ipd"))


def _extract_plan_id(path: Path, text: str) -> str:
    """Extract 6-char plan id from frontmatter or filename."""
    return _plan_id_from_state(_am.read_text(text, record_type="ipd"), path)


def _find_spec_state_and_path(
    repo: Path, spec_id6: str
) -> tuple[Any | None, Path | None]:
    """Find cached ``artifact_meta.State`` and path for a given spec id6."""
    from agent_workflows import lane_containment as _lc

    repo = Path(repo)
    target_id6 = str(spec_id6).strip().lower()
    if not target_id6:
        return None, None
    staged_root = _lc.companion_staged_records_root(repo)
    if staged_root is not None:
        staged_specs = staged_root / "specs"
        if staged_specs.is_dir():
            for sp in sorted(staged_specs.rglob("*.spec.md")):
                if sp.name in _ce._SKIP_NAMES or _ce._is_record_excluded_dir(
                    sp, staged_specs
                ):
                    continue
                try:
                    st = _read_staged_state(repo, staged_root, sp, record_type="spec")
                except OSError:
                    continue
                if (
                    not getattr(st, "id_derived", False)
                    and st.id6
                    and st.id6.lower() == target_id6
                ) or target_id6 in sp.name.lower():
                    return st, sp
    ctx, records_root, scan_repo = _meta_context(repo)
    with _am.scan_once(), _am.ephemeral_if_uninitialized():
        if _core.is_valid_artifact_id(target_id6):
            try:
                st = _am.read(target_id6, project_context=ctx)
                if st.type == "spec" and st.path:
                    p = _am.source_path(st.path, records_root, scan_repo)
                    if p.is_file():
                        return st, p
            except Exception:
                pass
        res = _am.query(type="spec", project_context=ctx, include_fields=True)
        for st in res.rows:
            if not st.path:
                continue
            try:
                p = _am.source_path(st.path, records_root, scan_repo)
            except ValueError:
                continue
            if not p.is_file():
                continue
            if not st.id_derived and st.id6.lower() == target_id6:
                return st, p
            if target_id6 in p.name.lower():
                return st, p
    return None, None


def _find_spec_text_and_path(
    repo: Path, spec_id6: str
) -> tuple[Path | None, str | None]:
    """Find the spec file path and content for a given spec id6."""
    _st, p = _find_spec_state_and_path(repo, spec_id6)
    if p is None:
        return None, None
    try:
        return p, p.read_text(encoding="utf-8")
    except OSError:
        return None, None


def spec_plan_count(
    repo: Path,
    spec_id6: str,
    baseline_plan_ids: Sequence[str] | Mapping[str, Any] | set[str] | None = None,
    *,
    host: str = "<host>",
) -> list[tuple[str, str, str]]:
    """Verify SPEC-PLAN-COUNT: accepts existing active plans carrying From-Spec as continued output,
    refusing only when (a) no active linked plan remains, (b) an unlinked new plan was created,
    or (c) this action introduced a second Set.
    """
    repo = Path(repo)
    baseline_ids: set[str] = set()
    if baseline_plan_ids is not None:
        if isinstance(baseline_plan_ids, Mapping):
            baseline_ids = set(baseline_plan_ids.keys())
        else:
            baseline_ids = set(baseline_plan_ids)

    all_linked = existing_handoff_plans(repo, "spec", spec_id6)
    pre_existing_linked = [p for p in all_linked if p.id6 in baseline_ids]
    new_linked = [p for p in all_linked if p.id6 not in baseline_ids]

    # Find new plans linking a different spec (or none)
    unlinked_new_plans: list[str] = []
    for p, st in _iter_cached_plans(repo):
        p_id = _plan_id_from_state(st, p)
        if p_id not in baseline_ids:
            from_spec = _from_spec_from_state(st)
            if from_spec != spec_id6:
                unlinked_new_plans.append(p_id)

    # Condition (a): after the turn there is no active plan linking the spec at all
    if not all_linked:
        msg = (
            f"[SPEC-PLAN-COUNT] Spec {spec_id6} produced 0 new linked IPDs; "
            "expected at least one, each carrying From-Spec. Quarantine the authoring action, "
            f"reconcile duplicates, run aw check all, then: aw {host} run {spec_id6}"
        )
        return [("SPEC-PLAN-COUNT", spec_id6, msg)]

    # Condition (b): a new plan links a different spec (or none)
    if unlinked_new_plans:
        unlinked_str = ", ".join(sorted(unlinked_new_plans))
        msg = (
            f"[SPEC-PLAN-COUNT] Spec {spec_id6} produced new plan(s) ({unlinked_str}) "
            f"linking a different spec or none; expected each carrying From-Spec. Quarantine the authoring action, "
            f"reconcile duplicates, run aw check all, then: aw {host} run {spec_id6}"
        )
        return [("SPEC-PLAN-COUNT", spec_id6, msg)]

    # Condition (c): THIS ACTION INTRODUCED A SECOND SET
    pre_existing_sets = {
        p.set if p.set is not None else p.id6 for p in pre_existing_linked
    }
    if pre_existing_linked:
        conflicting_new = [
            np
            for np in new_linked
            if (np.set if np.set is not None else np.id6) not in pre_existing_sets
        ]
        if conflicting_new:
            pre_ids_str = ", ".join(sorted(p.id6 for p in pre_existing_linked))
            pre_sets_str = ", ".join(sorted(pre_existing_sets))
            new_ids_str = ", ".join(sorted(np.id6 for np in conflicting_new))
            new_sets_str = ", ".join(
                sorted(
                    {np.set if np.set is not None else np.id6 for np in conflicting_new}
                )
            )
            msg = (
                f"[SPEC-PLAN-COUNT] Spec {spec_id6} introduced a second Set: "
                f"pre-existing active plan(s) ({pre_ids_str}) carry Set(s) {pre_sets_str}, "
                f"but new plan(s) ({new_ids_str}) carry Set(s) {new_sets_str}. "
                f"Quarantine the authoring action, reconcile duplicates, run aw check all, then: aw {host} run {spec_id6}"
            )
            return [("SPEC-PLAN-COUNT", spec_id6, msg)]
    else:
        new_sets = {np.set if np.set is not None else np.id6 for np in new_linked}
        if len(new_sets) > 1:
            all_new_ids = ", ".join(sorted(np.id6 for np in new_linked))
            new_sets_str = ", ".join(sorted(new_sets))
            msg = (
                f"[SPEC-PLAN-COUNT] Spec {spec_id6} introduced multiple Sets: "
                f"new plan(s) ({all_new_ids}) span Sets {new_sets_str}. "
                f"Quarantine the authoring action, reconcile duplicates, run aw check all, then: aw {host} run {spec_id6}"
            )
            return [("SPEC-PLAN-COUNT", spec_id6, msg)]

    return []


def _has_todo_scope_placeholder(scope_val: str) -> bool:
    """Return True when any comma-separated Scope-Paths entry is an unfilled TODO placeholder."""
    return any(_lint.S.is_todo_scope_placeholder(tok) for tok in scope_val.split(","))


def _check_ipd_conformance(
    repo: Path,
    p_raw: Path | str,
    expected_origin_field: str,
    expected_origin_id6: str,
    *,
    continued_ids: Container[str] | None = None,
) -> tuple[str, list[tuple[str, str]]]:
    """Validate common IPD conformance requirements (used by spec and backlog production).

    Returns (plan_id, [(diagnostic_code, diagnostic_message)]).
    """
    repo = Path(repo)
    p = Path(p_raw)
    if not p.is_absolute():
        p = repo / p
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        return "<unknown>", [("check.readable", f"cannot read {p}: {exc}")]

    st = _read_plan_state(repo, p, text)
    plan_id = _plan_id_from_state(st, p)
    diags: list[tuple[str, str]] = []

    # 1. Bucket: sits under pending/
    disp = _ce._plan_disposition(repo, p)
    if disp != "pending":
        diags.append(("check.plan-bucket", f"plan is in {disp!r}, expected 'pending'"))

    # 2. Status: to-review (or legitimate status for continued plans)
    status_val = _ce._plan_status_from_state(st) or ""
    is_continued = continued_ids is not None and plan_id in continued_ids
    if is_continued:
        if status_val not in ("to-review", "reviewed", "approved", "auto-approved"):
            diags.append(
                (
                    "check.plan-status",
                    f"plan status is {status_val!r}, expected 'to-review', 'reviewed', 'approved', or 'auto-approved'",
                )
            )
    else:
        if status_val != "to-review":
            diags.append(
                (
                    "check.plan-status",
                    f"plan status is {status_val!r}, expected 'to-review'",
                )
            )

    # 3. Origin link: carries expected_origin_id6
    if expected_origin_field == "From-Spec":
        from_val = _from_spec_from_state(st) or ""
        if from_val != expected_origin_id6:
            diags.append(("check.from-spec", "missing or invalid From-Spec field"))
    elif expected_origin_field == "From-Backlog":
        if expected_origin_id6 not in _from_backlog_ids_from_state(st):
            diags.append(
                ("check.from-backlog", "missing or invalid From-Backlog field")
            )

    # 4. Scope-Paths: concrete (not empty, not TODO, not grandfathered)
    raw_scope = (st.fields or {}).get("scope_paths")
    if isinstance(raw_scope, list):
        scope_val = ", ".join(str(x).strip() for x in raw_scope if str(x).strip())
    else:
        scope_val = str(raw_scope or "").strip()
    if (
        not scope_val
        or _has_todo_scope_placeholder(scope_val)
        or scope_val == _lint.S.SCOPE_PATHS_GRANDFATHERED
    ):
        diags.append(
            (
                "check.scope-paths",
                "Scope-Paths must be concrete (not empty, not TODO, not grandfathered)",
            )
        )
    else:
        paths, is_gf, errs = _lint.S.parse_scope_paths(scope_val)
        if is_gf or errs or not paths:
            detail = "; ".join(errs) if errs else "invalid scope paths"
            diags.append(("check.scope-paths", detail))

    # 5. Item-Dependencies: resolved (not unresolved)
    dep_decl = (
        str((st.fields or {}).get("dependency_declaration") or "").strip().lower()
    )
    raw_deps = (st.fields or {}).get("item_dependencies")
    if isinstance(raw_deps, list):
        deps_val = ", ".join(
            str(d.get("raw", d) if isinstance(d, dict) else d) for d in raw_deps
        )
    else:
        deps_val = str(raw_deps or "").strip()
    if dep_decl == "unresolved" or "unresolved" in deps_val.lower():
        diags.append(
            ("check.item-dependencies", "Item-Dependencies contains 'unresolved'")
        )

    # 6. Lints conforming at review-finalize (IPD-S408 de-duplicated: owned by Set verifier)
    lint_res = _lint.lint_file(p, checkpoint="review-finalize", suppress_s408=True)
    if lint_res.disposition != _lint.S.DISPOSITION_CONFORMING:
        for diag in lint_res.diagnostics:
            if diag.code == _lint.C_ORCH_NOT_READY:
                continue
            # A freshly produced plan is still a draft for review; carrying its open and deferred
            # rows is the reviewer's job, checked by the reviewer's own review-finalize lint and the
            # review merge gate (backlog `39xuq-xoh99`). Production must not refuse on it.
            if diag.code == _CARRIER_RULE:
                continue
            diags.append((diag.code, diag.message))

    return plan_id, diags


def _format_orchestrator_findings(
    findings: Sequence[Any],
    plan_id: str,
) -> str:
    parts: list[str] = []
    for f in findings:
        remedy = (
            str(f.remedy)
            .replace("<id6>", plan_id)
            .replace("<child-id6>", str(f.subject))
        )
        if remedy in str(f.detail):
            parts.append(f"{f.subject}: {f.detail}")
        else:
            parts.append(f"{f.subject}: {f.detail}; {remedy}")
    return "; ".join(parts)


def spec_plan_set(
    repo: Path,
    spec_id6: str,
    produced_paths: Sequence[Path | str],
    *,
    host: str,
    run_id: str,
    state: Mapping[str, Any],
    asker: Any = None,
    runner: Any = None,
) -> list[tuple[str, str, str]]:
    """Verify SPEC-PLAN-SET: every produced orchestrator plan is ready for review.

    Pass criterion (76hik-sih74 4.8):
      Every produced orchestrator plan, evaluated by Section 2.5d (the probe may be asked).
      Every produced orchestrator is ready for review; a passing verdict is recorded for its current text.
    """
    repo = Path(repo)
    findings: list[tuple[str, str, str]] = []

    from agent_workflows import orchestrator_readiness as _orch_readiness
    from agent_workflows import runner_shared as _rs

    retry_budget = _rs.frozen_retry_budget(state)

    for p_raw in produced_paths:
        p = Path(p_raw)
        if not p.is_absolute():
            p = repo / p
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        st = _read_plan_state(repo, p, text)
        if str((st.fields or {}).get("plan_role") or "").strip() != "orchestrator":
            continue

        plan_id = _plan_id_from_state(st, p)
        readiness = _orch_readiness.review_readiness(
            repo,
            p,
            ask=True,
            host=host,
            state=state,
            asker=asker,
            runner=runner,
            retry_budget=retry_budget,
        )
        if not readiness.ready:
            findings_str = _format_orchestrator_findings(readiness.findings, plan_id)
            msg = (
                f"[SPEC-PLAN-SET] Orchestrator {plan_id} produced from spec {spec_id6} "
                f"is not ready for review: {findings_str}. "
                f"Fix it with the IPD authoring tools, then: aw {host} run resume {run_id}"
            )
            findings.append(("SPEC-PLAN-SET", plan_id, msg))

    return findings


def spec_plan_conformance(
    repo: Path,
    spec_id6: str,
    produced_paths: Sequence[Path | str],
    *,
    host: str = "<host>",
    run_id: str = "<run-id>",
    continued_ids: Container[str] | None = None,
) -> list[tuple[str, str, str]]:
    """Verify SPEC-PLAN-CONFORMANCE: each produced plan is canonical, to-review, in pending/,
    carries From-Spec, concrete Scope-Paths, resolved Item-Dependencies, and conformant E/V checklists.

    Pass criterion (76hik-sih74 4.8):
      New IPD is canonical, `to-review`, in `pending/`, has `From-Spec: <id6>`, concrete Scope-Paths,
      a resolved `Item-Dependencies` statement, and conformant E/V checklists.
    """
    repo = Path(repo)
    findings: list[tuple[str, str, str]] = []

    for p_raw in produced_paths:
        plan_id, diags = _check_ipd_conformance(
            repo, p_raw, "From-Spec", spec_id6, continued_ids=continued_ids
        )
        for code, detail in diags:
            msg = (
                f"[SPEC-PLAN-CONFORMANCE] Generated IPD {plan_id} for spec {spec_id6} "
                f"fails {code}: {detail}. "
                f"Fix it with the IPD authoring tools, then: aw {host} run resume {run_id}"
            )
            findings.append(("SPEC-PLAN-CONFORMANCE", plan_id, msg))

    return findings


def spec_plan_gate_carry(
    repo: Path,
    spec_id6: str,
    produced_paths: Sequence[Path | str],
    *,
    host: str = "<host>",
) -> list[tuple[str, str, str]]:
    """Verify SPEC-PLAN-GATE-CARRY: a spec release gate is copied exactly to the IPD;
    an absent spec gate is not invented.

    Pass criterion (76hik-sih74 4.8):
      A spec release gate is copied exactly to the IPD; an absent spec gate is not invented.
    """
    repo = Path(repo)
    findings: list[tuple[str, str, str]] = []

    spec_st, _spec_path = _find_spec_state_and_path(repo, spec_id6)
    spec_gate = _blocks_release_from_state(spec_st)

    for p_raw in produced_paths:
        p = Path(p_raw)
        if not p.is_absolute():
            p = repo / p
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue

        st = _read_plan_state(repo, p, text)
        plan_id = _plan_id_from_state(st, p)
        plan_gate = _blocks_release_from_state(st)

        if not _ce._same_release(repo, spec_gate, plan_gate):
            msg = (
                f"[SPEC-PLAN-GATE-CARRY] Spec {spec_id6} and IPD {plan_id} disagree on Blocks-Release. "
                "Quarantine the handoff, correct it, run aw check all, then: "
                f"aw {host} run {spec_id6}"
            )
            findings.append(("SPEC-PLAN-GATE-CARRY", plan_id, msg))

    return findings


_REQ_ID_RE = re.compile(r"^([RFGICPTBH](?:[-_]?\d+(?:\.\d+)*(?:[a-zA-Z](?:-\d+)?)?))")
_AC_ID_RE = re.compile(r"^(A[C]?[-_]?\d+(?:\.\d+)*(?:[a-zA-Z](?:-\d+)?)?)")
_DELIM_RE = re.compile(r"^([:.\s|]|$)")
_MARKER_RE = re.compile(r"^(?:[:.\-\s|]|\*\*|`)*`?\[(Should|Optional|Deferred)\]`?")


def parse_spec_requirement_ids(spec_text: str) -> tuple[set[str], set[str]]:
    """Parse declared requirement and acceptance IDs from spec text (IPD 49cod-cab33 E-03 / spec 72wad-nit19).

    Honors the declaration-site rule (spec 72wad-nit19 Section 4.1):
      1. Appears at the beginning of a line outside of fenced code blocks, preceded by at most
         one structural marker (markdown bullet `- `, `* `, `+ `; table pipe `|`; heading `## `;
         or bare text at start of paragraph preceded by blank line).
      2. Initial token matches admitted requirement ID or acceptance criterion ID grammar,
         optionally wrapped in bold (**...**) or backticks (`...`).
      3. Followed by delimiter (colon, period, hyphen, whitespace, closing formatting markers,
         or table delimiter).
    Mentions mid-sentence, parenthetical notes, other-spec citations, or in paragraph prose
    are NOT extracted.
    FORM B dotted paragraphs, FORM C numbered headings, and the N family are excluded from TRACE.

    Returns:
      (declared_requirement_ids, declared_acceptance_ids) as two disjoint sets.
    """
    req_ids, ac_ids, _ = _parse_spec_ids_and_markers(spec_text)
    return req_ids, ac_ids


def parse_spec_id_markers(spec_text: str) -> dict[str, str]:
    """Parse marker tokens (`[Should]`, `[Optional]`, `[Deferred]`) attached to declared IDs.

    Returns mapping of id -> marker name ('Should', 'Optional', 'Deferred').
    For acceptance IDs, only 'Deferred' is recognized ('Should'/'Optional' has no effect).
    """
    _, _, markers = _parse_spec_ids_and_markers(spec_text)
    return markers


def _parse_spec_ids_and_markers(
    spec_text: str,
) -> tuple[set[str], set[str], dict[str, str]]:
    req_ids: set[str] = set()
    ac_ids: set[str] = set()
    markers: dict[str, str] = {}

    in_code_block = False
    can_start_para = True

    for line in spec_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            can_start_para = False
            continue
        if in_code_block:
            continue

        if not stripped:
            can_start_para = True
            continue

        # Check structural marker
        m_bullet = re.match(r"^[ \t]*[-*+][ \t]+(.*)$", line)
        m_pipe = re.match(r"^[ \t]*\|[ \t]*(.*)$", line)
        m_heading = re.match(r"^[ \t]*#{1,6}[ \t]+(.*)$", line)

        rest: str | None = None
        if m_bullet:
            rest = m_bullet.group(1).strip()
            can_start_para = False
        elif m_pipe:
            rest = m_pipe.group(1).strip()
            can_start_para = False
        elif m_heading:
            rest = m_heading.group(1).strip()
            can_start_para = True  # Start of section (spec 72wad-nit19 Section 4.1)
        elif can_start_para:
            rest = stripped
            can_start_para = False

        if rest is None:
            can_start_para = False
            continue

        token: str | None = None
        after: str = ""
        m_bold = re.match(r"^\*\*([^*]+)\*\*(.*)$", rest)
        m_tick = re.match(r"^`([^`]+)`(.*)$", rest)
        if m_bold:
            token = m_bold.group(1).strip()
            after = m_bold.group(2).strip()
        elif m_tick:
            token = m_tick.group(1).strip()
            after = m_tick.group(2).strip()
        else:
            m_r = _REQ_ID_RE.match(rest)
            m_a = _AC_ID_RE.match(rest)
            if m_r:
                tok = m_r.group(1)
                rem = rest[len(tok) :]
                if _DELIM_RE.match(rem):
                    token = tok
                    after = rem.strip()
            elif m_a:
                tok = m_a.group(1)
                rem = rest[len(tok) :]
                if _DELIM_RE.match(rem):
                    token = tok
                    after = rem.strip()

        if not token:
            continue

        if m_bold or m_tick:
            m_r = _REQ_ID_RE.match(token)
            m_a = _AC_ID_RE.match(token)
            if m_r and m_r.group(1) == token:
                is_req = True
            elif m_a and m_a.group(1) == token:
                is_req = False
            else:
                continue
        else:
            is_req = bool(_REQ_ID_RE.match(token))

        # A declaration line allows the next line to be another declaration
        can_start_para = True

        m_marker = _MARKER_RE.search(after)
        marker_val = m_marker.group(1) if m_marker else None

        if is_req:
            req_ids.add(token)
            if marker_val:
                markers[token] = marker_val
        else:
            ac_ids.add(token)
            if marker_val == "Deferred":
                markers[token] = marker_val

    return req_ids, ac_ids, markers


def _find_executed_linked_plans(repo: Path, spec_id6: str) -> list[Path]:
    """Find plans in executed/ linking spec_id6 by From-Spec (spec 72wad-nit19 Section 6.1)."""
    repo = Path(repo)
    target_id6 = str(spec_id6).strip().lower()
    from agent_workflows.project_context import project_records_dir

    executed_dir = project_records_dir(repo) / "plans" / "executed"
    if not executed_dir.is_dir():
        return []
    executed_resolved = executed_dir.resolve()
    plans: list[Path] = []
    for p, st in _iter_cached_plans(repo):
        if p.parent.resolve() != executed_resolved or not p.name.endswith(".ipd.md"):
            continue
        from_spec = _from_spec_from_state(st)
        if from_spec and from_spec.lower() == target_id6:
            plans.append(p)
    return sorted(plans)


class _SpecTraceCoverage(NamedTuple):
    uncovered_reqs: set[str]
    uncovered_acs: set[str]
    unknown_refs: set[str]
    is_traceable: bool


def _compute_spec_trace_coverage(
    repo: Path | str,
    spec_id6: str,
    produced_paths: Sequence[Path | str] | None = None,
) -> _SpecTraceCoverage:
    repo = Path(repo)
    spec_path, spec_text = _find_spec_text_and_path(repo, spec_id6)
    if not spec_path or not spec_text:
        return _SpecTraceCoverage(set(), set(), set(), False)

    # Check grandfathering per spec filename date
    if not spec_requires_requirement_ids(spec_path.name, repo_root=repo):
        return _SpecTraceCoverage(set(), set(), set(), False)

    req_ids, ac_ids = parse_spec_requirement_ids(spec_text)
    markers = parse_spec_id_markers(spec_text)

    # A spec declaring no traceable IDs passes vacuously
    if not req_ids and not ac_ids:
        return _SpecTraceCoverage(set(), set(), set(), False)

    mandatory_reqs = {
        r for r in req_ids if markers.get(r) not in ("Should", "Optional", "Deferred")
    }
    mandatory_acs = {a for a in ac_ids if markers.get(a) != "Deferred"}
    declared_all = req_ids | ac_ids

    # Assemble pooled plan set: passed produced_paths (or active linked plans) plus executed linked plans
    pooled_paths: list[Path] = []
    seen_paths: set[Path] = set()

    active_paths: Sequence[Path | str]
    if produced_paths is not None:
        active_paths = produced_paths
    else:
        active_paths = [
            hp.path for hp in existing_handoff_plans(repo, "spec", spec_id6)
        ]

    for p_raw in active_paths:
        p = Path(p_raw)
        if not p.is_absolute():
            p = repo / p
        if p not in seen_paths:
            seen_paths.add(p)
            pooled_paths.append(p)

    for p in _find_executed_linked_plans(repo, spec_id6):
        if p not in seen_paths:
            seen_paths.add(p)
            pooled_paths.append(p)

    # Qualified citation regex for producing spec
    cite_pattern = re.compile(
        rf"(?i)`?{re.escape(spec_id6)}`?[ \t]+`?([a-zA-Z0-9]+(?:[-_.][a-zA-Z0-9]+)*)`?"
    )

    cited_reqs: set[str] = set()
    cited_acs: set[str] = set()
    unknown_refs: set[str] = set()

    for p in pooled_paths:
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        doc = _lint.parse(text)
        st = _read_plan_state(repo, p, text)
        is_orch = (
            str((st.fields or {}).get("plan_role") or "").strip() == "orchestrator"
        )

        # Search E leaves
        for leaf in doc.exec_leaves:
            if is_orch and _lint._ORCH_ROW_RE.match(leaf.text):
                continue
            leaf_content = f"{leaf.text}\n" + "\n".join(
                str(v) for v in leaf.fields.values()
            )
            for cited_id in cite_pattern.findall(leaf_content):
                if cited_id in declared_all:
                    if cited_id in req_ids:
                        cited_reqs.add(cited_id)
                else:
                    unknown_refs.add(cited_id)

        # Search V leaves
        for leaf in doc.valid_leaves:
            leaf_content = f"{leaf.text}\n" + "\n".join(
                str(v) for v in leaf.fields.values()
            )
            for cited_id in cite_pattern.findall(leaf_content):
                if cited_id in declared_all:
                    if cited_id in ac_ids:
                        cited_acs.add(cited_id)
                else:
                    unknown_refs.add(cited_id)

    uncovered_reqs = mandatory_reqs - cited_reqs
    uncovered_acs = mandatory_acs - cited_acs

    return _SpecTraceCoverage(
        uncovered_reqs=uncovered_reqs,
        uncovered_acs=uncovered_acs,
        unknown_refs=unknown_refs,
        is_traceable=True,
    )


def spec_uncited_trace_ids(repo: Path | str, spec_id6: str) -> list[str]:
    """Return sorted mandatory non-[Deferred] declared TRACE ids not cited by any pooled plan."""
    repo = Path(repo)
    cov = _compute_spec_trace_coverage(repo, spec_id6, produced_paths=None)
    if not cov.is_traceable:
        return []
    return sorted(cov.uncovered_reqs | cov.uncovered_acs)


def spec_plan_trace(
    repo: Path,
    spec_id6: str,
    produced_paths: Sequence[Path | str],
    *,
    host: str = "<host>",
    run_id: str = "<run-id>",
    continued_ids: Container[str] | None = None,
) -> list[tuple[str, str, str]]:
    """Verify SPEC-PLAN-TRACE: every mandatory spec requirement maps to at least one E item
    and every acceptance criterion maps to at least one V item; there are no unknown references.

    Pass criterion (76hik-sih74 4.8):
      Every mandatory spec requirement maps to at least one E item and every acceptance criterion
      maps to at least one V item; there are no unknown references

    Citation-not-implementation limit (spec 72wad-nit19 Section 6.4):
      A trace check proves only that a plan step CITES a requirement or acceptance identifier;
      it does NOT prove that the plan correctly, completely, or safely implements the requirement.
      SPEC-PLAN-TRACE is a structural citation gate, never a semantic proof of implementation.
      A produced plan verified by this check may be described as trace-verified against declared
      identifiers, but MUST NOT be described as having verified the semantic correctness of the
      implementation. A PASS produced by the grandfathered or zero-id path of Section 6.3 is
      VACUOUS and MUST NOT be described as trace-verified at all.
    """
    repo = Path(repo)
    cov = _compute_spec_trace_coverage(repo, spec_id6, produced_paths=produced_paths)
    if not cov.is_traceable:
        return []

    missing_or_unknown = sorted(
        cov.uncovered_reqs | cov.uncovered_acs | cov.unknown_refs
    )
    if not missing_or_unknown:
        return []

    # Identify plan_id for finding message (a newly produced plan preferred)
    target_plan_id = spec_id6
    if produced_paths:
        new_plans: list[str] = []
        for p_raw in produced_paths:
            p = Path(p_raw)
            if not p.is_absolute():
                p = repo / p
            try:
                p_text = p.read_text(encoding="utf-8")
                pid = _plan_id_from_state(_read_plan_state(repo, p, p_text), p)
            except OSError:
                pid = p.stem
            if continued_ids is None or pid not in continued_ids:
                new_plans.append(pid)
        target_plan_id = (
            new_plans[0]
            if new_plans
            else (_extract_plan_id(Path(produced_paths[0]), "") or spec_id6)
        )

    ids_str = ", ".join(missing_or_unknown)
    msg = (
        f"[SPEC-PLAN-TRACE] Generated IPD {target_plan_id} does not cover spec items: {ids_str}. "
        f"Correct and sync the IPD, then: aw {host} run resume {run_id}"
    )
    return [("SPEC-PLAN-TRACE", target_plan_id, msg)]


def spec_plan_trace_vacuity(repo: Path, spec_id6: str) -> str | None:
    """Return the vacuity reason ('grandfathered' or 'no-ids') if TRACE passes vacuously, else None."""
    repo = Path(repo)
    spec_path, spec_text = _find_spec_text_and_path(repo, spec_id6)
    if not spec_path or not spec_text:
        return "grandfathered"
    if not spec_requires_requirement_ids(spec_path.name, repo_root=repo):
        return "grandfathered"
    req_ids, ac_ids = parse_spec_requirement_ids(spec_text)
    if not req_ids and not ac_ids:
        return "no-ids"
    return None


def spec_plan_trace_deferred(repo: Path, spec_id6: str) -> list[str]:
    """Return the list of declared requirement and acceptance IDs carrying the [Deferred] marker."""
    repo = Path(repo)
    _, spec_text = _find_spec_text_and_path(repo, spec_id6)
    if not spec_text:
        return []
    markers = parse_spec_id_markers(spec_text)
    return sorted(id_name for id_name, m in markers.items() if m == "Deferred")


def _find_backlog_state_and_path(
    repo: Path, item_id6: str
) -> tuple[Any | None, Path | None]:
    """Find cached ``artifact_meta.State`` and path for a given backlog id6."""
    from agent_workflows import lane_containment as _lc

    repo = Path(repo)
    target_id6 = str(item_id6).strip().lower()
    if not target_id6:
        return None, None
    staged_root = _lc.companion_staged_records_root(repo)
    if staged_root is not None:
        staged_bkl = staged_root / "backlog"
        if staged_bkl.is_dir():
            for sp in sorted(staged_bkl.rglob("*.md")):
                if sp.name in _ce._SKIP_NAMES or _ce._is_record_excluded_dir(
                    sp, staged_bkl
                ):
                    continue
                try:
                    st = _read_staged_state(
                        repo, staged_root, sp, record_type="backlog"
                    )
                except OSError:
                    continue
                if (
                    not getattr(st, "id_derived", False)
                    and st.id6
                    and st.id6.lower() == target_id6
                ) or target_id6 in sp.name.lower():
                    return st, sp
    ctx, records_root, scan_repo = _meta_context(repo)
    with _am.scan_once(), _am.ephemeral_if_uninitialized():
        if _core.is_valid_artifact_id(target_id6):
            try:
                st = _am.read(target_id6, project_context=ctx)
                if st.type == "backlog" and st.path:
                    p = _am.source_path(st.path, records_root, scan_repo)
                    if p.is_file():
                        return st, p
            except Exception:
                pass
        res = _am.query(type="backlog", project_context=ctx, include_fields=True)
        for st in res.rows:
            if not st.path:
                continue
            try:
                p = _am.source_path(st.path, records_root, scan_repo)
            except ValueError:
                continue
            if not p.is_file():
                continue
            if not st.id_derived and st.id6.lower() == target_id6:
                return st, p
            if target_id6 in p.name.lower():
                return st, p
    return None, None


def _find_backlog_text_and_path(
    repo: Path, item_id6: str
) -> tuple[Path | None, str | None]:
    """Find the backlog item file path and content for a given backlog id6."""
    _st, p = _find_backlog_state_and_path(repo, item_id6)
    if p is None:
        return None, None
    try:
        return p, p.read_text(encoding="utf-8")
    except OSError:
        return None, None


def backlog_graduate_count(
    repo: Path,
    item_id6: str,
    baseline_plan_ids: Sequence[str] | Mapping[str, Any] | set[str] | None = None,
    *,
    host: str = "<host>",
) -> list[tuple[str, str, str]]:
    """Verify BACKLOG-GRADUATE-COUNT: accepts existing active plans carrying From-Backlog as continued output,
    refusing only when (a) no active linked plan remains, (b) an unlinked new plan was created,
    or (c) this action introduced a second Set.
    """
    repo = Path(repo)
    baseline_ids: set[str] = set()
    if baseline_plan_ids is not None:
        if isinstance(baseline_plan_ids, Mapping):
            baseline_ids = set(baseline_plan_ids.keys())
        else:
            baseline_ids = set(baseline_plan_ids)

    all_linked = existing_handoff_plans(repo, "backlog", item_id6)
    pre_existing_linked = [p for p in all_linked if p.id6 in baseline_ids]
    new_linked = [p for p in all_linked if p.id6 not in baseline_ids]

    # Find new plans linking a different item (or none)
    unlinked_new_plans: list[str] = []
    for p, st in _iter_cached_plans(repo):
        p_id = _plan_id_from_state(st, p)
        if p_id not in baseline_ids:
            if item_id6 not in _from_backlog_ids_from_state(st):
                unlinked_new_plans.append(p_id)

    # Condition (a): after the turn there is no active plan linking the item at all
    if not all_linked:
        if not unlinked_new_plans:
            from agent_workflows import runner_shared as _rs

            comp = _rs.backlog_item_already_complete(repo, item_id6)
            if comp.status == _rs.BACKLOG_COMPLETE:
                return []
            msg = (
                f"[BACKLOG-GRADUATE-COUNT] Backlog {item_id6} produced 0 linked IPDs; "
                "expected at least one IPD carrying From-Backlog. No plan was authored; "
                f"inspect the turn log for why no plan was written, then re-run with: aw {host} run {item_id6}"
            )
            return [("BACKLOG-GRADUATE-COUNT", item_id6, msg)]
        unlinked_str = ", ".join(sorted(unlinked_new_plans))
        msg = (
            f"[BACKLOG-GRADUATE-COUNT] Backlog {item_id6} produced 0 linked IPDs "
            f"(new plan(s) {unlinked_str} link a different item or none); "
            "expected at least one, each carrying From-Backlog. Quarantine the action, "
            f"reconcile them, run aw check all, then: aw {host} run {item_id6}"
        )
        return [("BACKLOG-GRADUATE-COUNT", item_id6, msg)]

    # Condition (b): a new plan links a different item (or none)
    if unlinked_new_plans:
        unlinked_str = ", ".join(sorted(unlinked_new_plans))
        msg = (
            f"[BACKLOG-GRADUATE-COUNT] Backlog {item_id6} produced new plan(s) ({unlinked_str}) "
            f"linking a different item or none; expected each carrying From-Backlog. Quarantine the action, "
            f"reconcile them, run aw check all, then: aw {host} run {item_id6}"
        )
        return [("BACKLOG-GRADUATE-COUNT", item_id6, msg)]

    # Condition (c): THIS ACTION INTRODUCED A SECOND SET
    pre_existing_sets = {
        p.set if p.set is not None else p.id6 for p in pre_existing_linked
    }
    if pre_existing_linked:
        conflicting_new = [
            np
            for np in new_linked
            if (np.set if np.set is not None else np.id6) not in pre_existing_sets
        ]
        if conflicting_new:
            pre_ids_str = ", ".join(sorted(p.id6 for p in pre_existing_linked))
            pre_sets_str = ", ".join(sorted(pre_existing_sets))
            new_ids_str = ", ".join(sorted(np.id6 for np in conflicting_new))
            new_sets_str = ", ".join(
                sorted(
                    {np.set if np.set is not None else np.id6 for np in conflicting_new}
                )
            )
            msg = (
                f"[BACKLOG-GRADUATE-COUNT] Backlog {item_id6} introduced a second Set: "
                f"pre-existing active plan(s) ({pre_ids_str}) carry Set(s) {pre_sets_str}, "
                f"but new plan(s) ({new_ids_str}) carry Set(s) {new_sets_str}. "
                f"Quarantine the action, reconcile them, run aw check all, then: aw {host} run {item_id6}"
            )
            return [("BACKLOG-GRADUATE-COUNT", item_id6, msg)]
    else:
        new_sets = {np.set if np.set is not None else np.id6 for np in new_linked}
        if len(new_sets) > 1:
            all_new_ids = ", ".join(sorted(np.id6 for np in new_linked))
            new_sets_str = ", ".join(sorted(new_sets))
            msg = (
                f"[BACKLOG-GRADUATE-COUNT] Backlog {item_id6} introduced multiple Sets: "
                f"new plan(s) ({all_new_ids}) span Sets {new_sets_str}. "
                f"Quarantine the action, reconcile them, run aw check all, then: aw {host} run {item_id6}"
            )
            return [("BACKLOG-GRADUATE-COUNT", item_id6, msg)]

    return []


def backlog_graduate_set(
    repo: Path,
    item_id6: str,
    produced_paths: Sequence[Path | str],
    *,
    host: str,
    run_id: str,
    state: Mapping[str, Any],
    asker: Any = None,
    runner: Any = None,
) -> list[tuple[str, str, str]]:
    """Verify BACKLOG-GRADUATE-SET: every produced orchestrator plan is ready for review.

    Pass criterion (76hik-sih74 4.9):
      Every produced orchestrator plan, evaluated by Section 2.5d (the probe may be asked).
      Every produced orchestrator is ready for review; a passing verdict is recorded for its current text;
      only then may the item be set graduated.
    """
    repo = Path(repo)
    findings: list[tuple[str, str, str]] = []

    from agent_workflows import orchestrator_readiness as _orch_readiness
    from agent_workflows import runner_shared as _rs

    retry_budget = _rs.frozen_retry_budget(state)

    for p_raw in produced_paths:
        p = Path(p_raw)
        if not p.is_absolute():
            p = repo / p
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        st = _read_plan_state(repo, p, text)
        if str((st.fields or {}).get("plan_role") or "").strip() != "orchestrator":
            continue

        plan_id = _plan_id_from_state(st, p)
        readiness = _orch_readiness.review_readiness(
            repo,
            p,
            ask=True,
            host=host,
            state=state,
            asker=asker,
            runner=runner,
            retry_budget=retry_budget,
        )
        if not readiness.ready:
            findings_str = _format_orchestrator_findings(readiness.findings, plan_id)
            msg = (
                f"[BACKLOG-GRADUATE-SET] Orchestrator {plan_id} produced from backlog {item_id6} "
                f"is not ready for review: {findings_str}. "
                f"Fix it with the IPD authoring tools, then: aw {host} run resume {run_id}"
            )
            findings.append(("BACKLOG-GRADUATE-SET", plan_id, msg))

    return findings


def _normalize_lane_worktree_display(
    repo: Path, lane_worktree: Path | str | None
) -> str | None:
    """Return a repository-relative forward-slash display path for ``lane_worktree``, never ``'.'``."""
    if lane_worktree is None:
        return None
    raw = str(lane_worktree).strip()
    if not raw:
        return None
    lane_path = Path(raw)
    if not lane_path.is_absolute():
        rel = raw.replace("\\", "/")
        while rel.startswith("./"):
            rel = rel[2:]
        rel = rel.rstrip("/")
        if not rel or rel == ".":
            return None
        return rel
    try:
        lane_res = lane_path.resolve()
    except OSError:
        lane_res = lane_path
    try:
        repo_res = Path(repo).resolve()
    except OSError:
        repo_res = Path(repo)
    try:
        rel = lane_res.relative_to(repo_res).as_posix()
        if rel and rel != ".":
            return rel
    except ValueError:
        pass
    return raw.replace("\\", "/")


def format_backlog_graduate_ipd_remedy(
    repo: Path,
    item_id6: str,
    *,
    host: str = "<host>",
    host_command: str | None = None,
    run_id: str = "<run-id>",
    lane_worktree: Path | str | None = None,
) -> str:
    """Format the operator recovery instruction for a ``BACKLOG-GRADUATE-IPD`` failure."""
    cmd = (host_command or f"aw {host} run").strip()
    lane_rel = _normalize_lane_worktree_display(repo, lane_worktree)
    fix_loc = f"Fix it in preserved lane worktree {lane_rel}" if lane_rel else "Fix it"
    run_id_clean = str(run_id or "").strip()
    if run_id_clean:
        return (
            f"{fix_loc}, then: {cmd} resume {run_id_clean} --retry-incomplete "
            f"(or re-run single item: {cmd} {item_id6})"
        )
    return f"{fix_loc}, then: {cmd} {item_id6}"


def backlog_graduate_ipd(
    repo: Path,
    item_id6: str,
    produced_paths: Sequence[Path | str],
    *,
    host: str = "<host>",
    run_id: str = "<run-id>",
    continued_ids: Container[str] | None = None,
    lane_worktree: Path | str | None = None,
    base_repo: Path | None = None,
    host_command: str | None = None,
) -> list[tuple[str, str, str]]:
    """Verify BACKLOG-GRADUATE-IPD: each produced plan is canonical, to-review, in pending/,
    carries From-Backlog, concrete Scope-Paths, resolved Item-Dependencies, and conformant E/V checklists.

    Pass criterion (76hik-sih74 4.9):
      EVERY generated IPD is canonical, `to-review`, in `pending/`, has resolved `Item-Dependencies`,
      and is conformant.
    """
    repo = Path(repo)
    remedy = format_backlog_graduate_ipd_remedy(
        base_repo if base_repo is not None else repo,
        item_id6,
        host=host,
        host_command=host_command,
        run_id=run_id,
        lane_worktree=lane_worktree,
    )
    findings: list[tuple[str, str, str]] = []

    from agent_workflows import artifact_meta as _meta
    from agent_workflows import selectors as _selectors

    with _selectors.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized():
        for p_raw in produced_paths:
            plan_id, diags = _check_ipd_conformance(
                repo, p_raw, "From-Backlog", item_id6, continued_ids=continued_ids
            )
            for code, detail in diags:
                msg = (
                    f"[BACKLOG-GRADUATE-IPD] IPD {plan_id} generated from backlog {item_id6} "
                    f"fails {code}: {detail}. {remedy}"
                )
                findings.append(("BACKLOG-GRADUATE-IPD", plan_id, msg))

    return findings


def backlog_gate_handoff(
    repo: Path,
    item_id6: str,
    produced_paths: Sequence[Path | str],
    *,
    host: str = "<host>",
) -> list[tuple[str, str, str]]:
    """Verify BACKLOG-GATE-HANDOFF: if backlog blocks release R, every generated IPD
    also blocks R before the item is set graduated; all references resolve.

    Pass criterion (76hik-sih74 4.9):
      If backlog blocks release R, every generated IPD (or the generated spec) also blocks R
      before the item is set graduated; all references resolve.
    """
    repo = Path(repo)
    findings: list[tuple[str, str, str]] = []

    bkl_st, _bkl_path = _find_backlog_state_and_path(repo, item_id6)
    bkl_gate = _blocks_release_from_state(bkl_st)

    # If backlog does not block a release, no gate handoff requirement on IPD
    if not bkl_gate:
        return []

    for p_raw in produced_paths:
        p = Path(p_raw)
        if not p.is_absolute():
            p = repo / p
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue

        st = _read_plan_state(repo, p, text)
        plan_id = _plan_id_from_state(st, p)
        plan_gate = _blocks_release_from_state(st)

        if not _ce._same_release(repo, bkl_gate, plan_gate):
            release_val = bkl_gate
            msg = (
                f"[BACKLOG-GATE-HANDOFF] Backlog {item_id6} did not preserve release gate {release_val} on IPD {plan_id}. "
                "Quarantine the handoff, correct the fields, run aw check all, then: "
                f"aw {host} run {item_id6}"
            )
            findings.append(("BACKLOG-GATE-HANDOFF", plan_id, msg))

    return findings


_RELEASE_SENTINEL_RULES = frozenset(
    {"check.release-sentinel-absent", "check.release-sentinel-ambiguous"}
)


def drift_location_rel_to_repo(location: str, repo: Path) -> str:
    """Normalize a drift location to POSIX slashes relative to ``repo``.

    When ``location`` is absolute, strips the first matching resolved root
    prefix in strict order:

    1. ``repo.resolve()`` (preserves ``.aw/records/`` on standard repositories
       and strips isolated lane worktree prefixes such as
       ``.aw/worktrees/<item_id6>/``),
    2. ``lane_containment.companion_staged_records_root(repo).resolve()`` when
       present (prefixed with ``.aw/records/``),
    3. ``project_context.project_records_dir(repo).resolve()`` when outside
       ``repo.resolve()`` (prefixed with ``.aw/records/``).
    """
    raw = str(location or "").replace("\\", "/")
    if not raw:
        return ""
    loc_path = Path(location)
    if not loc_path.is_absolute():
        return raw

    repo_path = Path(repo)
    try:
        loc_res = loc_path.resolve()
    except OSError:
        loc_res = loc_path
    try:
        repo_res = repo_path.resolve()
    except OSError:
        repo_res = repo_path

    # (a) Repo root (including isolated worktree root).
    try:
        rel = loc_res.relative_to(repo_res).as_posix()
        return rel
    except ValueError:
        pass

    # (b) Companion staged records root, when present.
    try:
        from agent_workflows import lane_containment as _lc

        staged_root = _lc.companion_staged_records_root(repo_path)
    except Exception:
        staged_root = None
    if staged_root is not None:
        try:
            rel = loc_res.relative_to(staged_root.resolve()).as_posix()
            return ".aw/records" if rel == "." else f".aw/records/{rel}"
        except (OSError, ValueError):
            pass

    # (c) External companion/home project records dir outside repo.resolve().
    try:
        from agent_workflows import project_context as _proj_ctx

        records_dir = _proj_ctx.project_records_dir(repo_path)
    except Exception:
        records_dir = None
    if records_dir is not None:
        try:
            records_res = records_dir.resolve()
            try:
                records_res.relative_to(repo_res)
                outside_repo = False
            except ValueError:
                outside_repo = True
            if outside_repo:
                rel = loc_res.relative_to(records_res).as_posix()
                return ".aw/records" if rel == "." else f".aw/records/{rel}"
        except (OSError, ValueError):
            pass

    return raw


def backlog_cross_tree(
    repo: Path,
    item_id6: str,
    produced_paths: Sequence[Path | str],
    *,
    host: str = "<host>",
) -> list[tuple[str, str, str]]:
    """Verify BACKLOG-CROSS-TREE: no dangling gate, mismatched gate, orphaned live blocker,
    or dangling source link exists across the repository for this handoff.

    Pass criterion (76hik-sih74 4.9):
      No dangling gate, mismatched gate, orphaned live blocker, or dangling source link exists.
    """
    repo = Path(repo)
    findings: list[tuple[str, str, str]] = []

    # Consult all three cross-tree entry points (F-5)
    all_drifts = []
    try:
        all_drifts.extend(_ce.check_release_gates(repo))
    except Exception:
        pass
    try:
        all_drifts.extend(_ce.release_gate_warnings(repo))
    except Exception:
        pass
    try:
        all_drifts.extend(_ce.check_from_spec_dangling(repo))
    except Exception:
        pass

    target_paths: set[str] = set()
    uses_next_sentinel = False
    bkl_st, bkl_p = _find_backlog_state_and_path(repo, item_id6)
    if _blocks_release_from_state(bkl_st) == "next":
        uses_next_sentinel = True
    if bkl_p:
        try:
            target_paths.add(str(bkl_p.resolve()))
        except Exception:
            pass
        target_paths.add(drift_location_rel_to_repo(str(bkl_p), repo))

    produced_ids: set[str] = set()
    for p_raw in produced_paths:
        p = Path(p_raw)
        if not p.is_absolute():
            p = repo / p
        try:
            target_paths.add(str(p.resolve()))
        except Exception:
            pass
        target_paths.add(drift_location_rel_to_repo(str(p), repo))
        try:
            p_text = p.read_text(encoding="utf-8")
            p_st = _read_plan_state(repo, p, p_text)
            produced_ids.add(_plan_id_from_state(p_st, p))
            if _blocks_release_from_state(p_st) == "next":
                uses_next_sentinel = True
        except OSError:
            pass

    # Filter findings to those located at the item or a produced path
    for drift in all_drifts:
        rel_loc = drift_location_rel_to_repo(str(drift.location), repo)
        loc_resolved = ""
        try:
            loc_p = Path(drift.location)
            if not loc_p.is_absolute():
                loc_p = repo / loc_p
            loc_resolved = str(loc_p.resolve())
        except Exception:
            pass

        is_sentinel_match = uses_next_sentinel and drift.rule in _RELEASE_SENTINEL_RULES
        matches = (
            is_sentinel_match
            or item_id6 in rel_loc
            or any(pid in rel_loc for pid in produced_ids)
            or rel_loc in target_paths
            or (bool(loc_resolved) and loc_resolved in target_paths)
        )
        if matches:
            if drift.rule == "check.orphaned-live-blocker":
                # Warn-class disposition (E-02): emit as advisory warning on stderr, does not fail the item
                print(
                    f"[BACKLOG-CROSS-TREE] Warning: {drift.rule}: {drift.detail}",
                    file=sys.stderr,
                )
                continue
            msg = (
                f"[BACKLOG-CROSS-TREE] Backlog handoff violates {drift.rule}: {drift.detail}. "
                "Quarantine the item, repair it, run aw check all, then: "
                f"aw {host} run {item_id6}"
            )
            findings.append(("BACKLOG-CROSS-TREE", item_id6, msg))

    return findings


def backlog_graduate_legitimacy(
    repo: Path,
    item_id6: str,
    handoff_commit: str | None = None,
    *,
    status_before: str | None = None,
    host: str = "<host>",
) -> list[tuple[str, str, str]]:
    """Verify BACKLOG-GRADUATE-LEGITIMACY: backlog changed open -> graduated through the setter
    only after the handoff commit; history cites the generated artifacts; the item was NOT set done.

    Pass criterion (76hik-sih74 4.9):
      Backlog changed `open -> graduated` through the setter only after the handoff commit;
      history cites the generated artifacts; the item was NOT set `done`.
    """
    repo = Path(repo)
    msg = (
        f"[BACKLOG-GRADUATE-LEGITIMACY] Backlog {item_id6} was transitioned without a valid handoff, "
        "or was closed `done` instead of `graduated`. Contain the item, restore it with "
        f'aw backlog set open {item_id6} --message "handoff incomplete", then: '
        f"aw {host} run {item_id6}"
    )

    # Clause 1: was NOT set done, and prior status must be 'open' (F-6)
    if status_before != "open":
        return [("BACKLOG-GRADUATE-LEGITIMACY", item_id6, msg)]

    bkl_state, bkl_path = _find_backlog_state_and_path(repo, item_id6)
    if not bkl_state or not bkl_path:
        return [("BACKLOG-GRADUATE-LEGITIMACY", item_id6, msg)]

    bkl_status = str(bkl_state.status or "").strip()
    if bkl_status != "graduated" or "/graduated/" not in str(bkl_path).replace(
        "\\", "/"
    ):
        return [("BACKLOG-GRADUATE-LEGITIMACY", item_id6, msg)]

    # Clause 2 & 4: through setter (cached artifact_meta history carries setter record citing artifacts)
    from agent_workflows import lane_containment as _lc

    staged_root = _lc.companion_staged_records_root(repo)
    in_staged_lane = False
    if staged_root is not None:
        try:
            bkl_path.resolve().relative_to(staged_root.resolve())
            in_staged_lane = True
        except (OSError, ValueError):
            in_staged_lane = False

    ctx, _records_root, _scan_repo = _meta_context(repo)
    if in_staged_lane and staged_root is not None:
        # A staged-lane record's log lives under the staged records root (spec 4.2).
        ctx = type(
            "LegacyContext",
            (),
            {
                "logical_roots": {
                    "records": str(staged_root.resolve()),
                    "state": ctx.logical_roots["state"],
                },
                "repo_root": Path(repo).resolve(),
            },
        )()
    with _am.scan_once(), _am.ephemeral_if_uninitialized():
        try:
            raw_history = _am.history(bkl_state.id6, project_context=ctx)
        except Exception:
            raw_history = []
    history_rows = [row for row in raw_history if row.get("op") != "review"]
    if not history_rows:
        return [("BACKLOG-GRADUATE-LEGITIMACY", item_id6, msg)]

    if "line" in history_rows[0]:
        newest = str(history_rows[0]["line"])
        if "graduated" not in newest:
            return [("BACKLOG-GRADUATE-LEGITIMACY", item_id6, msg)]
        if not _GRADUATE_REF_RE.search(newest):
            return [("BACKLOG-GRADUATE-LEGITIMACY", item_id6, msg)]
    else:
        latest_append = history_rows[-1].get("append")
        if latest_append is not None:
            latest_tx = [
                row for row in history_rows if row.get("append") == latest_append
            ]
        else:
            latest_tx = [history_rows[-1]]
        grad_transitions = [
            row
            for row in latest_tx
            if row.get("op") == "transition"
            and str(row.get("to") or "").strip().lower() == "graduated"
        ]
        if not grad_transitions:
            return [("BACKLOG-GRADUATE-LEGITIMACY", item_id6, msg)]
        newest_ev = grad_transitions[-1]
        ev_msg = str(newest_ev.get("message") or "")
        tx_grad_targets = [
            str((row.get("fields") or {}).get("graduated_to") or "")
            for row in latest_tx
            if isinstance(row.get("fields"), dict)
        ]
        if not _GRADUATE_REF_RE.search(ev_msg) and not any(
            _GRADUATE_REF_RE.search(tgt) for tgt in tx_grad_targets
        ):
            return [("BACKLOG-GRADUATE-LEGITIMACY", item_id6, msg)]

    # Clause 3: only after the handoff commit (commit ancestry check)
    if handoff_commit and not in_staged_lane:
        import subprocess
        from agent_workflows import project_context as _proj_ctx

        git_cwd = _proj_ctx.record_git_root(bkl_path) or repo
        try:
            rel_p = str(bkl_path.resolve().relative_to(git_cwd.resolve())).replace(
                "\\", "/"
            )
        except (OSError, ValueError):
            rel_p = str(bkl_path).replace("\\", "/")
        res = subprocess.run(
            ["git", "log", "-n", "1", "--format=%H", "--", rel_p],
            cwd=git_cwd,
            capture_output=True,
            text=True,
        )
        item_commit = res.stdout.strip()
        if not item_commit:
            return [("BACKLOG-GRADUATE-LEGITIMACY", item_id6, msg)]
        if item_commit != handoff_commit:
            res_ancestor = subprocess.run(
                ["git", "merge-base", "--is-ancestor", handoff_commit, item_commit],
                cwd=git_cwd,
                capture_output=True,
                text=True,
            )
            if res_ancestor.returncode != 0:
                return [("BACKLOG-GRADUATE-LEGITIMACY", item_id6, msg)]

    return []


_EXECUTED_IPD_PATH_RE = re.compile(
    r"(?:\.aw/records|\.agents)/plans/executed/[^\s,;)'\"`]+\.ipd\.md"
)


def _resolve_plan_rel_path(repo: Path, plan_id6: str) -> str | None:
    """Resolve repo-relative POSIX path for a plan id6, or None if not found."""
    target = str(plan_id6 or "").strip().lower()
    if not target or not _core.is_valid_artifact_id(target):
        return None
    repo = Path(repo)
    ctx, records_root, scan_repo = _meta_context(repo)
    with _am.scan_once(), _am.ephemeral_if_uninitialized():
        try:
            st = _am.read(target, project_context=ctx)
            if st.type == "ipd" and st.path:
                p = _am.source_path(st.path, records_root, scan_repo)
                if p.is_file():
                    try:
                        return str(p.resolve().relative_to(repo.resolve())).replace(
                            "\\", "/"
                        )
                    except (OSError, ValueError):
                        return str(p).replace("\\", "/")
        except Exception:
            pass
    return None


def _read_spec_history(
    repo: Path, spec_state: Any, spec_path: Path
) -> tuple[list[dict[str, Any]], bool]:
    """Read metadata history for a spec, handling staged companion-lane copies."""
    from agent_workflows import lane_containment as _lc

    staged_root = _lc.companion_staged_records_root(repo)
    in_staged_lane = False
    if staged_root is not None:
        try:
            spec_path.resolve().relative_to(staged_root.resolve())
            in_staged_lane = True
        except (OSError, ValueError):
            in_staged_lane = False

    ctx, _records_root, _scan_repo = _meta_context(repo)
    if in_staged_lane and staged_root is not None:
        ctx = type(
            "LegacyContext",
            (),
            {
                "logical_roots": {
                    "records": str(staged_root.resolve()),
                    "state": ctx.logical_roots["state"],
                },
                "repo_root": Path(repo).resolve(),
            },
        )()
    with _am.scan_once(), _am.ephemeral_if_uninitialized():
        try:
            raw_history = _am.history(spec_state.id6, project_context=ctx)
        except Exception:
            raw_history = []
    return raw_history, in_staged_lane


def spec_implementing_transition(
    repo: Path,
    spec_id6: str,
    produced_plan_ids: Sequence[str] | Container[str] | None = None,
    *,
    handoff_commit: str | None = None,
    status_before: str | None = None,
    host: str = "<host>",
    run_id: str = "<run-id>",
) -> list[tuple[str, str, str]]:
    """Verify SPEC-IMPLEMENTING-TRANSITION (spec 76hik-sih74 Section 4.8).

    Pass criterion:
      Spec moved ``approved -> implementing`` through the setter only after the conformant
      IPD commit; history cites the IPD path or ID.
    """
    repo = Path(repo)
    if isinstance(produced_plan_ids, (str, bytes)):
        plan_ids = (
            [str(produced_plan_ids).strip()] if str(produced_plan_ids).strip() else []
        )
    elif produced_plan_ids is not None:
        plan_ids = sorted(
            {str(pid).strip() for pid in produced_plan_ids if str(pid).strip()}  # type: ignore[union-attr]
        )
    else:
        plan_ids = []

    plan_id_label = plan_ids[0] if plan_ids else "<plan-id>"
    plan_path_label = (
        _resolve_plan_rel_path(repo, plan_id_label) if plan_ids else None
    ) or "<plan-path>"
    msg = (
        f"[SPEC-IMPLEMENTING-TRANSITION] Spec {spec_id6} lacks a valid implementing "
        f"transition tied to {plan_id_label}. Repair with aw spec set implementing "
        f"{spec_id6} --evidence {plan_path_label}, then: aw {host} run resume {run_id}"
    )

    if status_before is not None and str(status_before).strip().lower() != "approved":
        return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]

    spec_state, spec_path = _find_spec_state_and_path(repo, spec_id6)
    if not spec_state or not spec_path:
        return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]

    spec_status = str(spec_state.status or "").strip().lower()
    path_norm = str(spec_path).replace("\\", "/")
    if spec_status != "implementing" or "/specs/implementing/" not in path_norm:
        return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]

    raw_history, in_staged_lane = _read_spec_history(repo, spec_state, spec_path)
    history_rows = [row for row in raw_history if row.get("op") != "review"]
    if not history_rows:
        return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]

    if "line" in history_rows[0]:
        newest = str(history_rows[0]["line"])
        if "implementing" not in newest.lower():
            return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]
        if plan_ids:
            if not any(pid.lower() in newest.lower() for pid in plan_ids):
                return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]
        elif not _GRADUATE_REF_RE.search(newest):
            return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]
    else:
        latest_append = history_rows[-1].get("append")
        if latest_append is not None:
            latest_tx = [
                row for row in history_rows if row.get("append") == latest_append
            ]
        else:
            latest_tx = [history_rows[-1]]
        impl_transitions = [
            row
            for row in latest_tx
            if row.get("op") == "transition"
            and str(row.get("to") or "").strip().lower() == "implementing"
        ]
        if not impl_transitions:
            return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]
        newest_ev = impl_transitions[-1]
        ev_from = newest_ev.get("from")
        if ev_from is not None and str(ev_from).strip().lower() != "approved":
            return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]

        cite_parts: list[str] = [
            str(newest_ev.get("message") or ""),
            str(newest_ev.get("evidence") or ""),
        ]
        for row in latest_tx:
            flds = row.get("fields")
            if isinstance(flds, dict):
                for key in ("evidence", "graduated_to"):
                    val = flds.get(key)
                    if val:
                        cite_parts.append(str(val))
        cite_blob = " ".join(p for p in cite_parts if p)
        if plan_ids:
            if not any(pid.lower() in cite_blob.lower() for pid in plan_ids):
                return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]
        elif not _GRADUATE_REF_RE.search(cite_blob):
            return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]

    if handoff_commit and not in_staged_lane:
        import subprocess
        from agent_workflows import project_context as _proj_ctx

        git_cwd = _proj_ctx.record_git_root(spec_path) or repo
        try:
            rel_p = str(spec_path.resolve().relative_to(git_cwd.resolve())).replace(
                "\\", "/"
            )
        except (OSError, ValueError):
            rel_p = str(spec_path).replace("\\", "/")
        res = subprocess.run(
            ["git", "log", "-n", "1", "--format=%H", "--", rel_p],
            cwd=git_cwd,
            capture_output=True,
            text=True,
        )
        item_commit = res.stdout.strip()
        if not item_commit:
            return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]
        if item_commit != handoff_commit:
            res_ancestor = subprocess.run(
                ["git", "merge-base", "--is-ancestor", handoff_commit, item_commit],
                cwd=git_cwd,
                capture_output=True,
                text=True,
            )
            if res_ancestor.returncode != 0:
                return [("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]

    return []


def spec_linked_plans(
    repo: Path,
    spec_id6: str,
    *,
    host: str = "<host>",
) -> list[tuple[str, str, str]]:
    """Verify SPEC-LINKED-PLANS (spec 76hik-sih74 Section 4.8).

    Pass criterion:
      At least one linked plan exists for the implementing specification and plan IDs are unique.
    """
    from agent_workflows import autoclose as _ac

    repo = Path(repo)
    decision = _ac.evaluate_spec_autoclose(repo, spec_id6)
    if decision.finding_code == "SPEC-LINKED-PLANS":
        msg = (
            f"[SPEC-LINKED-PLANS] Implementing spec {spec_id6} has no complete linked plan set: "
            f"{decision.reason}. Author or repair the plan, then: aw {host} run {spec_id6}"
        )
        return [("SPEC-LINKED-PLANS", spec_id6, msg)]

    carriers = list(decision.carriers)
    if not carriers and decision.current_status == "implemented":
        norm_id = _ac._normalize_id(spec_id6)
        linked = list(_ac._find_from_spec_plans_all(repo, norm_id))
        grad_sets = _ce.read_source_graduated_to(repo, norm_id, source_kind="spec")
        linked.extend(_ac._plans_in_sets(repo, grad_sets))
        if not linked:
            detail = f"spec {spec_id6} has no linked implementing plans"
            msg = (
                f"[SPEC-LINKED-PLANS] Implementing spec {spec_id6} has no complete linked plan set: "
                f"{detail}. Author or repair the plan, then: aw {host} run {spec_id6}"
            )
            return [("SPEC-LINKED-PLANS", spec_id6, msg)]
        carriers = [str(p) for p in linked]

    seen_ids: set[str] = set()
    dup_ids: list[str] = []
    for rel in carriers:
        parts = _an.identity_parts(Path(rel).name)
        pid = parts[3].lower() if (parts and parts[3]) else None
        if pid:
            if pid in seen_ids and pid not in dup_ids:
                dup_ids.append(pid)
            seen_ids.add(pid)
    if dup_ids:
        detail = f"duplicate linked plan ID(s): {', '.join(sorted(dup_ids))}"
        msg = (
            f"[SPEC-LINKED-PLANS] Implementing spec {spec_id6} has no complete linked plan set: "
            f"{detail}. Author or repair the plan, then: aw {host} run {spec_id6}"
        )
        return [("SPEC-LINKED-PLANS", spec_id6, msg)]

    return []


def spec_child_outcomes(
    repo: Path,
    spec_id6: str,
    *,
    host: str = "<host>",
) -> list[tuple[str, str, str]]:
    """Verify SPEC-CHILD-OUTCOMES (spec 76hik-sih74 Section 4.8).

    Pass criterion:
      Every required linked plan is independently verified ``executed``; superseded or
      not-executed plans have an approved replacement or executed orchestrator coverage.
    """
    from agent_workflows import autoclose as _ac

    repo = Path(repo)
    decision = _ac.evaluate_spec_autoclose(repo, spec_id6)
    if decision.finding_code == "SPEC-CHILD-OUTCOMES":
        incomplete_ids: list[str] = []
        for rel in decision.carriers:
            if "/executed/" not in rel.replace("\\", "/"):
                parts = _an.identity_parts(Path(rel).name)
                pid = parts[3].lower() if (parts and parts[3]) else None
                if not pid:
                    cand = repo / rel
                    if cand.is_file():
                        try:
                            pid = _extract_plan_id(
                                cand, cand.read_text(encoding="utf-8")
                            ).lower()
                        except OSError:
                            pid = None
                if pid and pid not in incomplete_ids:
                    incomplete_ids.append(pid)
        plan_ids_str = ", ".join(incomplete_ids) if incomplete_ids else decision.reason
        next_plan = incomplete_ids[0] if incomplete_ids else "<plan-id>"
        msg = (
            f"[SPEC-CHILD-OUTCOMES] Spec {spec_id6} still has incomplete linked plans: "
            f"{plan_ids_str}. Run the next plan with: aw {host} run {next_plan}"
        )
        return [("SPEC-CHILD-OUTCOMES", spec_id6, msg)]

    return []


def spec_implemented_evidence(
    repo: Path,
    spec_id6: str,
    *,
    host: str = "<host>",
    run_id: str = "<run-id>",
) -> list[tuple[str, str, str]]:
    """Verify SPEC-IMPLEMENTED-EVIDENCE (spec 76hik-sih74 Section 4.8).

    Pass criterion:
      Every citation resolves to current in-tree executed IPD evidence and proves all
      mandatory specification requirements without unresolved deferred IDs.
    """
    from agent_workflows import autoclose as _ac

    repo = Path(repo)
    decision = _ac.evaluate_spec_autoclose(repo, spec_id6)
    if decision.finding_code == "SPEC-IMPLEMENTED-EVIDENCE":
        citation = decision.evidence or decision.reason
        msg = (
            f"[SPEC-IMPLEMENTED-EVIDENCE] Spec {spec_id6} cannot be marked implemented; "
            f"evidence {citation} is missing or incomplete. Repair evidence, then: "
            f"aw {host} run resume {run_id}"
        )
        return [("SPEC-IMPLEMENTED-EVIDENCE", spec_id6, msg)]

    return []


def spec_implemented_transition(
    repo: Path,
    spec_id6: str,
    *,
    host: str = "<host>",
    run_id: str = "<run-id>",
) -> list[tuple[str, str, str]]:
    """Verify SPEC-IMPLEMENTED-TRANSITION (spec 76hik-sih74 Section 4.8).

    Pass criterion:
      Legal ``implementing -> implemented`` transition was tool-authored after all evidence
      checks; history contains resolvable citations. When invoked before transition, verifies
      spec readability, eligible status, and lifecycle policy permission via
      ``autoclose.evaluate_spec_autoclose``.
    """
    from agent_workflows import autoclose as _ac
    from agent_workflows import specs as _specs

    repo = Path(repo)
    msg = (
        f"[SPEC-IMPLEMENTED-TRANSITION] Spec {spec_id6} has an unauthorized or unsupported "
        f"implemented status. Contain the item, restore implementing with "
        f'aw spec set implementing {spec_id6} --message "implementation evidence incomplete", '
        f"then: aw {host} run {spec_id6}"
    )

    spec_state, spec_path = _find_spec_state_and_path(repo, spec_id6)
    spec_status = (
        str(getattr(spec_state, "status", None) or "").strip().lower()
        if spec_state is not None
        else ""
    )
    path_norm = str(spec_path).replace("\\", "/") if spec_path is not None else ""
    in_implemented_dir = (
        "/specs/implemented/" in path_norm or "/implemented/" in path_norm
    )

    if (
        spec_state is not None
        and spec_path is not None
        and (spec_status == "implemented" or in_implemented_dir)
    ):
        if spec_status != "implemented" or not in_implemented_dir:
            return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]

        raw_history, _in_staged_lane = _read_spec_history(repo, spec_state, spec_path)
        history_rows = [row for row in raw_history if row.get("op") != "review"]
        if not history_rows:
            return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]

        if "line" in history_rows[0]:
            impl_lines = [
                str(row.get("line") or "")
                for row in history_rows
                if "implemented" in str(row.get("line") or "").lower()
            ]
            if not impl_lines:
                return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]
            newest_line = impl_lines[0]
            cited_paths = _EXECUTED_IPD_PATH_RE.findall(newest_line)
            if cited_paths:
                if not any(
                    _specs._evidence_resolvable(spec_path, cp, repo_root=repo)
                    for cp in cited_paths
                ):
                    return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]
            elif not _GRADUATE_REF_RE.search(newest_line):
                return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]
            return []

        transitions = [row for row in history_rows if row.get("op") == "transition"]
        if not transitions:
            return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]
        last_trans = transitions[-1]
        if str(last_trans.get("to") or "").strip().lower() != "implemented":
            return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]
        if not last_trans.get("actor"):
            return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]
        ev_from = last_trans.get("from")
        if ev_from is not None and str(ev_from).strip().lower() != "implementing":
            return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]

        trans_append = last_trans.get("append")
        tx_rows = (
            [row for row in history_rows if row.get("append") == trans_append]
            if trans_append is not None
            else [last_trans]
        )
        cite_parts: list[str] = [
            str(last_trans.get("message") or ""),
            str(last_trans.get("evidence") or ""),
        ]
        for row in tx_rows:
            flds = row.get("fields")
            if isinstance(flds, dict):
                for key in ("evidence", "graduated_to"):
                    val = flds.get(key)
                    if val:
                        cite_parts.append(str(val))
        cite_blob = " ".join(p for p in cite_parts if p)

        cited_paths = _EXECUTED_IPD_PATH_RE.findall(cite_blob)
        if cited_paths:
            if not any(
                _specs._evidence_resolvable(spec_path, cp, repo_root=repo)
                for cp in cited_paths
            ):
                return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]
        elif not _GRADUATE_REF_RE.search(cite_blob):
            return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]

        return []

    decision = _ac.evaluate_spec_autoclose(repo, spec_id6)
    if decision.finding_code == "SPEC-IMPLEMENTED-TRANSITION":
        return [("SPEC-IMPLEMENTED-TRANSITION", spec_id6, msg)]

    return []
