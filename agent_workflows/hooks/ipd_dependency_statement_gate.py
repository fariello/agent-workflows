"""OPT-IN local pre-commit gate: refuse a staged IPD with an invalid/cyclic cross-IPD dependency
statement (ipddeps Order 50neb-bam59; spec 76hik-sih74 2.10).

The child-02 `aw check`/`aw ipd lint` enforcement of `Item-Dependencies` can be bypassed by
hand-editing an IPD's statement (or staging a malformed/cyclic one) and committing directly. This
LOCAL, opt-in, COMMIT-SCOPED pre-commit hook catches that at commit time, delegating to the SAME
shared evaluator (`check_engine.evaluate_ipd_dependencies`) that `aw check`/`aw ipd lint` call, so the
hook and the check never diverge (the bklggrad `backlog-blocking-close-gate` / `ipd-status-untooled-
gate` one-predicate model).

Commit-scoping: only STAGED `.ipd.md` files are examined, over a STAGED-OVERLAY snapshot (staged blob
content over the on-disk tree) so a staged edge that introduces/participates in a cycle is caught; a
finding on a file this commit did NOT touch is dropped, so an unrelated commit is never blocked on a
pre-existing finding. Refuses (exit 1) only on a staged MALFORMED / DANGLING / AMBIGUOUS / CYCLIC
statement - and on `unresolved` ONLY where the staged plan is simultaneously advancing to a blocking
phase (its staged `- Status:` is `to-review`/`reviewed`/`approved`/`auto-approved`); a plain draft
carrying `unresolved` is a legitimate honest stub and remains committable (OQ-01, consistent with the
child-02 phase matrix). Prints the SAME `check.ipd-dependency-*` rule IDs + recovery commands as
`aw check`.

Honest limits (never oversold): git hooks are LOCAL, not cloned by default, and skippable with
`--no-verify`. There is deliberately NO CI enforcement here; the portable authority is child-02's
`aw check` rule (+ CI). This is a best-effort local bypass-catcher, not the primary control.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

# Staged `- Status:` values at/after which an `unresolved` statement should block (advancing to a
# blocking phase). A plain `draft` staying draft is left committable.
_ADVANCING_STATUSES = frozenset(("to-review", "reviewed", "approved", "auto-approved"))

# Only these rules refuse a commit (unresolved is conditionally added per the staged Status).
_HARD_REFUSE_RULES = (
    None  # resolved lazily from ipd_schema to avoid an import at module load
)


def _staged_meta_log_ipd_info(
    repo_root: Path, rel_path: str, ctx: object
) -> Tuple[bool, Optional[str]]:
    """Return ``(is_ipd_or_unknown, resolved_plan_path_or_None)`` for a staged meta log.

    Returns ``(False, None)`` only when the staged log's first non-empty event parses cleanly
    as a known non-IPD artifact type. Any IPD log or unparseable log returns ``(True, ...)``
    so the pre-commit gate fails closed when it cannot rule out an IPD.
    """
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import check_engine as _ce

    norm = rel_path.replace("\\", "/").removeprefix("./")
    rc, raw_blob, _err = _ce._git_capture(repo_root, ["show", f":0:{norm}"])
    if rc != 0 or not raw_blob.strip():
        return True, None
    first_line = next(
        (ln for ln in raw_blob.splitlines(keepends=True) if ln.strip()), ""
    )
    if not first_line:
        return True, None
    if not first_line.endswith("\n"):
        first_line += "\n"
    try:
        ev = _meta.decode_line(first_line)
    except Exception:
        return True, None
    fields = ev.get("fields") if isinstance(ev, dict) else None
    art_type = fields.get("type") if isinstance(fields, dict) else None
    if isinstance(art_type, str) and art_type in _meta.SUPPORTED_TYPES:
        if art_type != "ipd":
            return False, None
        raw_path = ev.get("path")
        if isinstance(raw_path, str) and raw_path.strip():
            try:
                return True, str(
                    _meta.source_path(
                        raw_path,
                        Path(ctx.logical_roots["records"]),
                        repo_root,
                    ).resolve()
                )
            except (ValueError, OSError):
                pass
        return True, None
    return True, None


def _staged_ipd_overlay(
    repo_root: Path,
) -> Tuple[Dict[str, object], Dict[str, str], List[str]]:
    """Return ``(overlay_states, staged_status, corrupt_messages)`` for staged `.ipd.md` and
    `meta/<id6>.jsonl` files via ``artifact_meta.read_at``.

    overlay_states: abs_path_str -> staged ``artifact_meta.State``;
    staged_status: abs_path_str -> staged lowercased status;
    corrupt_messages: deduplicated fail-closed ``check.ipd-dependency-malformed`` refusals for
    staged IPD or unparseable meta logs where ``read_at`` returned ``kind='corrupt'``.
    Fast-empty when nothing is staged under a plans or meta tree. Additions/modifications/renames
    are included; pure deletions are skipped (nothing to check).
    """
    from agent_workflows import artifact_core as _core
    from agent_workflows import artifact_meta as _meta
    from agent_workflows import check_engine as _ce
    from agent_workflows import ipd_schema as _S

    overlay_states: Dict[str, object] = {}
    statuses: Dict[str, str] = {}
    corrupt_ids: Set[str] = set()
    corrupt_by_key: Dict[str, str] = {}
    rc, out, _err = _ce._git_capture(
        repo_root, ["diff", "--cached", "--name-status", "-M"]
    )
    if rc != 0 or not out.strip():
        return overlay_states, statuses, []

    extra_meta_dirs: List[str] = []
    plans_prefixes = (".aw/records/plans/", ".agents/plans/")
    try:
        rec_ctx = _ce._git_read_at_context(repo_root)
        layout_repo, rec_rel = _ce._staged_meta_layout(repo_root, rec_ctx)
        if layout_repo.resolve() == repo_root.resolve():
            meta_dir = f"{rec_rel}/meta" if rec_rel else "meta"
            if meta_dir not in extra_meta_dirs:
                extra_meta_dirs.append(meta_dir)
            rec_plans = f"{rec_rel}/plans/" if rec_rel else "plans/"
            if rec_plans not in plans_prefixes:
                plans_prefixes = (*plans_prefixes, rec_plans)
    except Exception:
        pass

    staged_ipd_paths: List[str] = []
    staged_meta_paths: List[Tuple[str, str]] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if not parts:
            continue
        code = parts[0].strip()
        if code.startswith("D"):
            continue  # a pure deletion carries no statement to check
        new_path = parts[-1].strip()
        norm_new = new_path.replace("\\", "/").removeprefix("./")
        if norm_new.endswith(".ipd.md"):
            if any(norm_new.startswith(pref) for pref in plans_prefixes):
                staged_ipd_paths.append(new_path)
            continue
        meta_id = _meta.meta_log_id6_from_path(
            norm_new, extra_meta_dirs=extra_meta_dirs
        )
        if meta_id and _core.is_valid_artifact_id(meta_id):
            staged_meta_paths.append((new_path, meta_id))

    if not staged_ipd_paths and not staged_meta_paths:
        return overlay_states, statuses, []

    def _stage_ctx(rel_path: str) -> object:
        norm = rel_path.replace("\\", "/").removeprefix("./")
        ctx = _ce._git_read_at_context(repo_root, rel_path=norm)
        if norm.startswith(".aw/records/") and (repo_root / ".git").exists():
            rec = Path(ctx.logical_roots["records"]).resolve()
            in_tree = (repo_root / ".aw" / "records").resolve()
            if rec != in_tree and (in_tree.is_dir() or not rec.is_dir()):
                return type(
                    "_StagedReadAtCtx",
                    (),
                    {
                        "logical_roots": {
                            "records": in_tree,
                            "state": (repo_root / ".aw" / "state").resolve(),
                        },
                        "repo_root": repo_root.resolve(),
                        "target_repo": str(repo_root.resolve()),
                    },
                )()
        return ctx

    with _meta.ephemeral_if_uninitialized():
        for new_path in staged_ipd_paths:
            ctx = _stage_ctx(new_path)
            plan_id = _meta.resolve_id_at(new_path, ":0:", project_context=ctx)
            if plan_id:
                res = _meta.read_at(
                    plan_id, ":0:", project_context=ctx, path_hint=new_path
                )
            else:
                res = _meta.read_path_at(new_path, ":0:", project_context=ctx)
            if res.kind == "corrupt":
                abs_ps = str((repo_root / new_path).resolve())
                detail = (res.error or "corrupt staged IPD metadata log").strip()
                msg = f"{abs_ps}: {_S.RULE_IPD_DEP_MALFORMED}: {detail}"
                if plan_id:
                    corrupt_ids.add(plan_id)
                corrupt_by_key.setdefault(plan_id or abs_ps, msg)
                continue
            if res.kind != "ok" or res.state is None:
                continue
            abs_ps = str((repo_root / new_path).resolve())
            overlay_states[abs_ps] = res.state
            st_val = _ce._plan_status_from_state(res.state)
            if st_val is not None:
                statuses[abs_ps] = st_val

        for new_path, stem in staged_meta_paths:
            if stem in corrupt_ids:
                continue
            ctx = _stage_ctx(new_path)
            res = _meta.read_at(stem, ":0:", project_context=ctx)
            if res.kind == "corrupt":
                is_ipd_or_unknown, plan_abs = _staged_meta_log_ipd_info(
                    repo_root, new_path, ctx
                )
                if not is_ipd_or_unknown:
                    continue
                detail = (res.error or "corrupt staged metadata log").strip()
                if plan_abs:
                    msg = f"{plan_abs}: {_S.RULE_IPD_DEP_MALFORMED}: {detail} (staged log: {new_path})"
                else:
                    log_abs = str((repo_root / new_path).resolve())
                    msg = f"{log_abs}: {_S.RULE_IPD_DEP_MALFORMED}: {detail}"
                corrupt_ids.add(stem)
                corrupt_by_key.setdefault(stem, msg)
                continue
            if (
                res.kind != "ok"
                or res.state is None
                or res.state.type != "ipd"
                or not res.state.path
            ):
                continue
            try:
                abs_ps = str(
                    _meta.source_path(
                        res.state.path, Path(ctx.logical_roots["records"]), repo_root
                    ).resolve()
                )
            except (ValueError, OSError):
                continue
            if abs_ps in overlay_states:
                continue  # preserve any already-staged .ipd.md entry for the same path
            overlay_states[abs_ps] = res.state
            st_val = _ce._plan_status_from_state(res.state)
            if st_val is not None:
                statuses[abs_ps] = st_val

    return overlay_states, statuses, list(corrupt_by_key.values())


def check(repo_root: Optional[Path] = None) -> Tuple[int, List[str]]:
    """Run the gate. Returns (exit_code, messages). exit 0 = ok/no-op, 1 = refused.

    Delegates to the ONE shared ``check_engine.evaluate_ipd_dependencies`` over a staged-state
    overlay + the staged IPD path set, keeping only findings on staged files. Same rule IDs/messages
    as ``aw check`` (no divergence). Fast no-op when no `.ipd.md` is staged.
    """
    from agent_workflows import check_engine as _ce
    from agent_workflows import ipd_schema as _S
    from agent_workflows import project_context as _pc

    start = Path(repo_root).resolve() if repo_root is not None else Path(".").resolve()
    root = start
    if start.is_dir():
        rc_top, top_out, _top_err = _ce._git_capture(
            start, ["rev-parse", "--show-toplevel"]
        )
        if rc_top == 0 and top_out.strip():
            root = Path(top_out.strip()).resolve()
    overlay_states, statuses, corrupt_messages = _staged_ipd_overlay(root)
    if not overlay_states and not corrupt_messages:
        return 0, []  # fast no-op: no staged IPD

    messages: List[str] = list(corrupt_messages)
    if overlay_states:
        staged_plans = [(Path(ps), "") for ps in overlay_states]
        owner_root: Optional[Path] = None
        for ps in overlay_states:
            owner_root = _pc.record_owner_root(Path(ps))
            if owner_root is not None:
                break
        if owner_root is None and (root / "records").is_dir():
            owner_root = _pc.record_owner_root(root / "records")
        if owner_root is None and root.name == "records":
            owner_root = _pc.record_owner_root(root)
        eval_root = owner_root or root
        # Evaluate at a blocking phase so dangling/ambiguous/cycle/malformed are all errors; the overlay
        # makes the whole-repo graph reflect the staged content.
        drift = _ce.evaluate_ipd_dependencies(
            eval_root,
            phase="pre-execution",
            plans=staged_plans,
            overlay_states=overlay_states,
        )

        staged_locations = {str(Path(ps).resolve()) for ps in overlay_states}

        def _on_staged_file(location: str) -> bool:
            try:
                return str(Path(location).resolve()) in staged_locations
            except OSError:
                return location in staged_locations

        hard_rules = {
            _S.RULE_IPD_DEP_MALFORMED,
            _S.RULE_IPD_DEP_DANGLING,
            _S.RULE_IPD_DEP_AMBIGUOUS,
            _S.RULE_IPD_DEP_CYCLE,
            _S.RULE_IPD_DEP_RETIRED_TARGET,
            _S.RULE_IPD_DEP_UNDECLARED_PEER,
            _S.RULE_IPD_DEP_AMBIGUOUS_PEER,
        }
        for d in drift:
            # Commit-scoping: never block on a finding located in a file this commit did not touch.
            if not _on_staged_file(d.location):
                continue
            if d.rule in hard_rules:
                messages.append(f"{d.location}: {d.rule}: {d.detail}")
            elif d.rule == _S.RULE_IPD_DEP_UNRESOLVED:
                # OQ-01: `unresolved` blocks ONLY when the staged plan is advancing to a blocking phase.
                st = statuses.get(str(Path(d.location).resolve()))
                if st in _ADVANCING_STATUSES:
                    messages.append(f"{d.location}: {d.rule}: {d.detail}")
            # MISSING is intentionally NOT hard-refused by the hook (it is cutover-gated policy enforced
            # by `aw check`/lint; a missing statement is not a hand-edited-invalid-statement bypass).
    if messages:
        return 1, messages
    return 0, []


def main(argv: Optional[List[str]] = None, args: Optional[object] = None) -> int:
    """CLI entry for the pre-commit hook. Emits envelope on --agent
    or JSON on --json; prints refusals to stderr and returns int exit code in human mode."""
    import sys
    from agent_workflows.renderers import get_renderer
    from agent_workflows.result_types import (
        CommandResult,
        Diagnostic,
        select_output,
    )

    if args is None and argv:
        import types

        args = types.SimpleNamespace(
            agent="--agent" in argv,
            json="--json" in argv,
        )

    ctx = select_output(args)
    exit_code, messages = check()

    if ctx.is_agent or ctx.is_json:
        diagnostics: List[Diagnostic] = []
        for m in messages:
            loc = "ipd-dependency-statement-gate"
            rule = "ipd-dependency-statement-gate"
            det = m
            parts = m.split(": ", 2)
            if len(parts) >= 3:
                loc = parts[0]
                rule = parts[1]
                det = parts[2]
            elif len(parts) == 2:
                loc = parts[0]
                det = parts[1]
            diagnostics.append(Diagnostic(location=loc, rule=rule, detail=det))
        if exit_code != 0 and not diagnostics:
            diagnostics.append(
                Diagnostic(
                    location="ipd-dependency-statement-gate",
                    rule="ipd-dependency-statement-gate",
                    detail="gate refused",
                )
            )
        res = CommandResult(
            command="ipd-dependency-statement-gate",
            status="clean" if exit_code == 0 else "findings",
            exit_code=exit_code,
            summary=(
                "ipd-dependency-statement-gate: gate passed"
                if exit_code == 0
                else f"ipd-dependency-statement-gate: refused ({len(messages)} finding(s))"
            ),
            diagnostics=diagnostics,
        )
        return get_renderer(ctx).emit(res, ctx)

    if messages:
        sys.stderr.write(
            "aw ipd-dependency-statement gate REFUSED this commit (local prevention; a staged IPD's "
            "`- Item-Dependencies` is invalid/cyclic - fix it with `aw ipd dependencies set <id6> "
            "none|<edge...>`):\n"
        )
        for m in messages:
            sys.stderr.write(f"  - {m}\n")
        sys.stderr.write(
            "(This is a LOCAL best-effort OPT-IN hook; `--no-verify` bypasses it, it is not cloned by "
            "default, and `aw check`/CI is the portable authority.)\n"
        )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
