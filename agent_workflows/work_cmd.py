"""Atomic workflow primitives: `aw work begin` / `aw test` / `aw commit` / `aw finish`
(agentadhere Phase 2, IPD 36kuv-gah99).

Findings 12res-cap84 (sections 4.3, 7.4) concluded that reliable process adherence comes from replacing
a chain of remembered duties with a small number of ATOMIC actions that (a) validate BEFORE they
mutate, (b) make the compliant path the EASY path, and (c) produce evidence AT the action boundary.
This module supplies the four primitives, each calling the phase-1 shared policy engine
(``check_engine``) and REUSING the existing machinery rather than forking a second path:

  * ``aw work begin <ipd>``  - validate the plan via the phase-1 engine (fail closed on error-severity
    findings; warnings are printed as advisories) and allocate/associate an ISOLATED git worktree
    via ``worktree_lease.allocate_worktree`` + a recorded lease. No second worktree path.
  * ``aw test <ipd> -- <cmd>`` - run ``<cmd>``, capture stdout/stderr/exit + env metadata (command
    line, cwd, timestamp, git HEAD/tree), and bind that evidence to the current tree/commit under the
    plan's LOCAL run-record area. HONEST label: the evidence is locally produced and forgeable by a
    privileged local agent (findings 6.6); non-forgeable / CI-reproduced evidence is deferred to
    phases 5/7.
  * ``aw commit <ipd> -- <paths>`` - compute the plan's allowed scope from its ``Scope-Paths``, refuse
    when the staged index holds ANY out-of-scope change, run the phase-1 engine, and commit ONLY the
    declared in-scope paths by REUSING ``git_commit_helper.offer_commit`` (path-scoped ``git add --
    <paths>``, never ``add -A``/``-a``, never ``--no-verify``, never push). No second commit path.
    Optionally carries run-ownership trailers (``AW-Run``/``AW-Item``) so a checker can identify which
    run and work item produced a commit; absent them the message is composed exactly as before.
  * ``aw finish <ipd>`` - verify the plan's required evidence (from ``aw test``) is present and bound
    to the current tree, then perform ONLY a VALID NON-AUTHORITATIVE status transition through the
    tooled ``aw set`` path. It MUST NOT perform the authoritative terminal ``executed`` transition
    (that stays with ``aw ipd finalize``), MUST NOT push, and MUST NOT tag.

The isolation, commit, and lifecycle machinery is REUSED (``worktree_lease``, ``git_commit_helper``,
``status_set``); this module only orchestrates validate-then-act + evidence capture. The local
evidence + lease state live under the gitignored ``.aw/state/`` tree so they never pollute the
tracked worktree. Stdlib-only, Python 3.9 compatible.
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

from agent_workflows import artifact_core as _core
from agent_workflows import check_engine as _ce
from agent_workflows import git_commit_helper as _gch
from agent_workflows import selectors as _selectors
from agent_workflows import worktree_lease as _wl

# The gitignored local in-repo state root for work-primitive artifacts (evidence + lease records).
# Under `.aw/state/` (already gitignored) so it is never committed and is honestly local/forgeable.
# For clean-delta repositories, routed via ipd_lifecycle.control_state_dir under AW_HOME.
_WORK_STATE_SUBDIR = ".aw/state/work"

# Terminal/authoritative statuses `aw finish` must NEVER set (that authority stays with
# `aw ipd finalize`). Everything else in the plan status sequence is a valid non-authoritative step.
_AUTHORITATIVE_STATUSES = frozenset({"executed", "done"})

# The run-id shape minted by `runner_shared.new_run_id` (`run-<YYYYmmddTHHMMSSZ>-<pid>`), plus the
# `-N` collision suffix `oc_runipd._fresh_audit_run_dir` appends. Defined here as a module-level
# pattern rather than importing `runner_shared`, which would pull the whole runner into every
# `aw commit`.
_RUN_ID_RE = re.compile(r"^run-\d{8}T\d{6}Z-\d+(-\d+)?$")


# --------------------------------------------------------------------------------------
# Shared helpers
# --------------------------------------------------------------------------------------


def _git(repo_root: Path, args: List[str]) -> Tuple[int, str, str]:
    proc = subprocess.run(
        _gch.lockfree_git_argv(args),
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _split_remainder(raw: List[str]) -> Tuple[Optional[str], List[str]]:
    """Split an ``argparse.REMAINDER`` capture into (--dir value, tokens-after--).

    ``argparse.REMAINDER`` greedily captures EVERYTHING after the last positional, including any
    options (e.g. ``--dir .``) the user placed after the plan selector and before the ``--`` command
    marker. This helper recovers a ``--dir <value>`` that landed inside the remainder and returns the
    command tokens that follow the ``--`` marker (or the whole remainder if there is no marker).
    """
    if not raw:
        return None, []
    dir_val: Optional[str] = None
    # Everything after the FIRST `--` marker is the verbatim command/paths.
    if "--" in raw:
        idx = raw.index("--")
        pre, post = raw[:idx], raw[idx + 1 :]
    else:
        pre, post = [], list(raw)
    # Recover a `--dir <val>` (or `--dir=<val>`) that argparse swallowed into the remainder's pre part.
    i = 0
    while i < len(pre):
        tok = pre[i]
        if tok == "--dir" and i + 1 < len(pre):
            dir_val = pre[i + 1]
            i += 2
            continue
        if tok.startswith("--dir="):
            dir_val = tok[len("--dir=") :]
            i += 1
            continue
        i += 1
    # If there was no `--` marker, `pre` is empty and `post` is the whole remainder; strip a swallowed
    # leading `--dir <val>` from post in that case too.
    if not raw or "--" not in raw:
        cleaned: List[str] = []
        j = 0
        while j < len(post):
            if post[j] == "--dir" and j + 1 < len(post):
                dir_val = post[j + 1]
                j += 2
                continue
            if post[j].startswith("--dir="):
                dir_val = post[j][len("--dir=") :]
                j += 1
                continue
            cleaned.append(post[j])
            j += 1
        post = cleaned
    return dir_val, post


def _resolve_repo_root(args: argparse.Namespace) -> Path:
    from agent_workflows.project_context import resolve_verb_repo_root

    return resolve_verb_repo_root(getattr(args, "dir", None))


def _recover_commit_flags(raw: List[str]) -> Tuple[Optional[str], bool, List[str]]:
    """Split ``aw commit``'s REMAINDER tail into (plan selector, saw --no-plan, pre-`--` tokens).

    WHY THIS EXISTS AT ALL. ``aw commit``'s paths arrive through ``argparse.REMAINDER``, and
    REMAINDER does not begin capturing until every POSITIONAL is filled. A declared ``plan``
    positional therefore consumes the FIRST PATH: measured, ``aw commit --no-plan -m msg --
    a.py b.py`` parsed ``plan='a.py'`` with ``path_argv=['b.py']``, so the commit either failed on
    a nonsense selector or silently committed only the remaining paths. The selector positional is
    consequently NOT declared on the parser, and is recovered HERE from the tokens before the
    ``--`` marker - the same recovery the verb already performs for ``-m``/``--message``/
    ``--no-commit`` and that :func:`_split_remainder` performs for ``--dir``.

    ``--no-plan`` is recovered in the same scan because argparse cannot see it either once it lands
    after the selector: ``aw commit 52qoz-biz65 --no-plan -- a.py`` leaves the flag INSIDE the
    remainder, so a parser-level ``store_true`` would read False and the flag would be IGNORED
    rather than refused. Recovering it is what lets :func:`run_commit` refuse the contradiction.

    The selector is the first pre-``--`` token that is not an option and is not an option's value.
    """

    pre = raw[: raw.index("--")] if "--" in raw else list(raw)
    selector: Optional[str] = None
    saw_no_plan = False
    # Options that TAKE a value, so the token after them is never the selector.
    valued = ("-m", "--message", "--dir", "--scope-reason")
    i = 0
    while i < len(pre):
        tok = pre[i]
        if tok == "--no-plan":
            saw_no_plan = True
            i += 1
            continue
        if tok in valued:
            i += 2
            continue
        if tok.startswith("--message=") or tok.startswith("--dir="):
            i += 1
            continue
        if tok.startswith("-"):
            # Any other option (e.g. `--no-commit`, `--agent`) is handled by argparse or by
            # run_commit's own scan; it is never the selector.
            i += 1
            continue
        if selector is None:
            selector = tok
        i += 1
    return selector, saw_no_plan, pre


def _resolve_plan(
    repo_root: Path, selector: Optional[str]
) -> Tuple[Optional[Path], Optional[str]]:
    """Resolve a plan selector to exactly one plan path, or (None, message)."""
    if not selector:
        return None, "a <plan> selector is required (or pass --no-plan with -m)"
    res = _selectors.resolve(repo_root, "plans", selector)
    if not res.paths:
        return None, f"no plan matched selector {selector!r}"
    if len(res.paths) > 1:
        cand = ", ".join(p.name for p in res.paths)
        return None, f"selector {selector!r} is ambiguous ({res.kind}); matched: {cand}"
    return res.paths[0], None


def _plan_id6_from_state(st) -> Optional[str]:
    if st is None:
        return None
    if (
        not getattr(st, "id_derived", False)
        and getattr(st, "id6", None)
        and _core.is_valid_artifact_id(st.id6)
    ):
        return str(st.id6)
    loose_id = getattr(st, "loose_id", None)
    if loose_id and _core.is_valid_artifact_id(str(loose_id)):
        return str(loose_id)
    return None


def _plan_status_from_state(st) -> Optional[str]:
    status = _ce._plan_status_from_state(st)
    if status:
        return status
    loose = getattr(st, "loose_status", None)
    if loose:
        return str(loose).strip() or None
    return None


def _read_plan_state(repo_root: Path, plan_path: Path, text: Optional[str] = None):
    """Read plan metadata via ``artifact_meta.resolve``/``read``, falling back to ``read_text``."""
    from agent_workflows import artifact_meta as _am
    from agent_workflows import artifact_naming as _an

    if repo_root.is_dir() and plan_path.is_file():
        try:
            resolved = plan_path.resolve()
            ctx = _am.legacy_context(repo_root)
            records_root = Path(ctx.logical_roots["records"])
            scan_repo = _am._scan_repo_root(ctx, records_root) or repo_root.resolve()
            stored = _am.stored_path(resolved, records_root, scan_repo)
        except Exception:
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

    raw_text = text if text is not None else plan_path.read_text(encoding="utf-8")
    return _am.read_text(raw_text, record_type="ipd")


def _plan_id6(text: str) -> Optional[str]:
    from agent_workflows import artifact_meta as _am

    return _plan_id6_from_state(_am.read_text(text, record_type="ipd"))


def _plan_status(text: str) -> Optional[str]:
    from agent_workflows import artifact_meta as _am

    return _plan_status_from_state(_am.read_text(text, record_type="ipd"))


def _warn_if_begin_skipped(
    verb: str, repo_root: Path, plan_path: Path, text: str, *, state=None
) -> None:
    """legacyfin `60vux-heg35` E-06: warn, at the moment it can still be fixed, that `begin` was skipped.

    Fires only for an APPROVED plan that has an Id, has no begin receipt, and is NOT legacy for the
    `ipd_begin_receipt` cutover (a legacy plan finalizes on a git-derived baseline, so nagging there
    would teach nothing). Advisory: stderr only, never changes the exit code, never raises.
    """

    try:
        st = (
            state if state is not None else _read_plan_state(repo_root, plan_path, text)
        )
        if (_plan_status_from_state(st) or "").lower() not in (
            "approved",
            "auto-approved",
        ):
            return
        plan_id = _plan_id6_from_state(st)
        if not plan_id:
            return
        from agent_workflows import artifact_meta as _am
        from agent_workflows import config as _config
        from agent_workflows import ipd_lifecycle as _life

        if _life.read_receipt(repo_root, plan_id) is not None:
            return
        baseline = _life.derive_baseline(repo_root, plan_path)
        date = baseline.date if baseline else None
        if date is None:
            raw_date = (
                (getattr(st, "fields", None) or {}).get("date")
                or getattr(st, "created_day", None)
                or getattr(st, "filename_date", None)
            )
            if not raw_date and text:
                raw_date = (_am.read_text(text, record_type="ipd").fields or {}).get(
                    "date"
                )
            if raw_date:
                toks = str(raw_date).strip().split()
                date = toks[0] if toks else None
        if _config.plan_predates_cutover(repo_root, "ipd_begin_receipt", date):
            return
        sys.stderr.write(
            f"{verb}: warning - no begin receipt for {plan_id}. Run "
            f"`aw ipd begin {plan_id} --actor <you>` before executing; otherwise "
            '`aw ipd finalize` will require --without-receipt "<why>".\n'
        )
    except Exception:
        return


def _plan_scope_paths(text: str, *, state=None) -> Tuple[List[str], bool]:
    """The plan's declared Scope-Paths (entries, is_grandfathered). Empty list when absent."""
    from agent_workflows import artifact_meta as _am
    from agent_workflows import ipd_schema as _schema

    st = state if state is not None else _am.read_text(text, record_type="ipd")
    raw_sp = (getattr(st, "fields", None) or {}).get("scope_paths")
    if not raw_sp:
        return [], False
    if isinstance(raw_sp, list):
        sp_value = ", ".join(str(x).strip() for x in raw_sp if str(x).strip())
    else:
        sp_value = str(raw_sp)
    if not sp_value.strip():
        return [], False
    paths, is_grandfathered, _errs = _schema.parse_scope_paths(sp_value)
    return paths, is_grandfathered


def _work_dir(repo_root: Path, plan_id: str) -> Path:
    """Return the work directory for plan_id, routed via control_state_dir (IPD 62ses-suh21 E-06)."""
    from agent_workflows import ipd_lifecycle as _life

    return _life.control_state_dir(repo_root, "work", plan_id)


def _evidence_path(repo_root: Path, plan_id: str) -> Path:
    return _work_dir(repo_root, plan_id) / "test-evidence.json"


def _lease_path(repo_root: Path, plan_id: str) -> Path:
    return _work_dir(repo_root, plan_id) / "work-lease.json"


def _atomic_write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".aw-work-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _validate_plan_via_engine(
    repo_root: Path, plan_path: Path
) -> Tuple[List[_core.Drift], List[_core.Drift]]:
    """Run the phase-1 shared policy engine over plans and return findings for this plan
    partitioned into ``(blocking, advisory)``.

    Findings are partitioned by severity:
      * ``warning`` findings are returned in ``advisory`` (printed as visible notices, not blocking).
      * ``info`` findings are dropped (silent advisory nudges).
      * Everything else is returned in ``blocking`` (refuses the action: ``error``, unregistered
        rules stamped ``error`` by ``_DEFAULT_RULESPEC``, empty or unrecognized severity strings;
        fails closed on error-severity findings).

    NOTE ON STAGED SEVERITY AND THE TWO-CONTRACTS DISTINCTION (IPD 73qiz-wuy53):
    `warning` here means "not blocking at THIS lifecycle gate" (`aw commit` / `aw work begin`). It
    is NOT a claim about the `aw check` exit code: `artifact_core.drift_exit_code` exempts only
    `info`, so a `warning` still fails CI and pre-commit checks. Furthermore, two `warning` rules
    reaching this gate (`check.ipd-priority-required` and `check.ipd-work-kind-required`) are
    deliberately staged toward `error` (precedent: `17mox-xoc89` E-04 records that their end state is
    `error` once the pending corpus is free of sentinels). Once promoted to `error`, those rules
    will block here again by design; `warning` is not a permanent exemption.
    """
    drift = _ce.check_type(repo_root, "plans")
    target = str(plan_path.resolve())
    blocking: List[_core.Drift] = []
    advisory: List[_core.Drift] = []
    for d in drift:
        try:
            same = str(Path(d.location).resolve()) == target
        except OSError:
            same = d.location == str(plan_path)
        if not same:
            continue
        enriched = _ce.enrich_drift(d)
        if enriched.severity == "info":
            continue  # advisory nudge, dropped silently
        # Routed by rule ID and NOT by severity: check.scope-drift is registered error
        # so aw check and CI still see error and fail closed, and the opt-in pre-commit
        # hook still refuses. Lowering registered severity would affect all consumers.
        # The commit-time refusal which REMAINS is run_commit's own staged/named
        # comparison (_in_scope), so nothing about a staged out-of-scope path became
        # permissible. The execution-wide comparison belongs to finalize where
        # --scope-reason answers it, per the catalog's I-01/I-05 split. The drift finding
        # is still printed at commit time so the agent is warned early.
        # One thing this does not fix: 76zec-hek51 carries finalize's silent excuse for an
        # untrailered solo out-of-scope commit.
        if enriched.rule == _ce._SCOPE_DRIFT_RULE:
            advisory.append(enriched)
        elif enriched.severity == "warning":
            advisory.append(enriched)
        else:
            blocking.append(enriched)
    return blocking, advisory


# --------------------------------------------------------------------------------------
# aw work begin
# --------------------------------------------------------------------------------------


def run_work_begin(args: argparse.Namespace) -> int:
    """`aw work begin <ipd>`: validate the plan (fail closed on error-severity findings; warnings are printed as advisories) then allocate an isolated worktree."""
    repo_root = _resolve_repo_root(args)
    selector = getattr(args, "plan", None) or getattr(args, "selector", None)
    plan_path, err = _resolve_plan(repo_root, selector)
    if err:
        print(f"error: {err}")
        return 2
    try:
        text = plan_path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot read plan: {exc}")
        return 2
    plan_state = _read_plan_state(repo_root, plan_path, text)
    plan_id = _plan_id6_from_state(plan_state) or plan_path.stem

    # Validate BEFORE mutating (findings 7.4): fail closed on error-severity findings; warnings are printed as advisories.
    blocking, advisory = _validate_plan_via_engine(repo_root, plan_path)
    if advisory:
        print(
            f"aw work begin: note - {len(advisory)} advisory finding(s) on {plan_path.name} (not blocking):"
        )
        for d in advisory:
            sev = getattr(d, "severity", "") or "unclassified"
            print(f"  [{sev}] {d.rule}: {d.detail}")
    if blocking:
        print(
            f"aw work begin: refusing to start - {len(blocking)} finding(s) on {plan_path.name}:"
        )
        for d in blocking:
            print(f"  {d.rule}: {d.detail}")
        return 1

    from agent_workflows import ipd_schema as _schema

    plan_fields = getattr(plan_state, "fields", None) or {}
    attended_val = str(plan_fields.get("attended") or "").strip().lower()
    attended_required = attended_val == _schema.ATTENDED_REQUIRED or (
        _schema.plan_requires_attended(text)
    )
    main_checkout_val = str(plan_fields.get("main_checkout") or "").strip().lower()
    main_checkout_required = main_checkout_val == _schema.MAIN_CHECKOUT_REQUIRED or (
        _schema.plan_requires_main_checkout(text)
    )
    raw_local_inputs = plan_fields.get("local_inputs")
    local_inputs: List[str] = []
    if isinstance(raw_local_inputs, list):
        local_inputs = [str(x) for x in raw_local_inputs if str(x).strip()]
    elif isinstance(raw_local_inputs, str) and raw_local_inputs.strip():
        parsed_li, li_err = _schema.parse_local_inputs(raw_local_inputs)
        if li_err is None and parsed_li:
            local_inputs = list(parsed_li)
        else:
            local_inputs = [
                tok.strip() for tok in raw_local_inputs.split(",") if tok.strip()
            ]

    if main_checkout_required and attended_required:
        from agent_workflows import runner_shared as _rs

        base = _rs.evaluate_clean_base_for_launch(repo_root, shared_tree=True)
        if not base.clean:
            print(
                f"aw work begin: refusing main-checkout execution for {plan_id}: {base.reason}"
            )
            return 1
        peers = _rs.peer_drivers(repo_root)
        if peers:
            peer_desc = ", ".join(
                f"{p.run_id} (pid={p.pid}, state={p.state})"
                if p.pid is not None
                else f"{p.run_id} (state={p.state})"
                for p in peers
            )
            print(
                f"aw work begin: refusing main-checkout execution for {plan_id}: "
                f"active or unprobeable peer driver(s) detected: {peer_desc}"
            )
            return 1
        rc_br, out_br, _err_br = _git(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"])
        branch_name = out_br.strip() if rc_br == 0 else ""
        if not branch_name or branch_name == "HEAD":
            branch_name = "main"
        print(
            f"aw work begin: validated {plan_path.name}; running directly in main checkout "
            f"{repo_root} (branch {branch_name}, non-isolated; main_checkout: required)"
        )
        return _open_work_session(
            args, repo_root, plan_id, repo_root, branch_name, main_checkout=True
        )

    if local_inputs:
        from agent_workflows import lane_containment as _lc

        valid_rels, missing_rels, invalid_rels = _lc.validate_local_inputs_sources(
            repo_root, local_inputs
        )
        if valid_rels:
            rc_tr, out_tr, _err_tr = _git(
                repo_root, ["ls-files", "-z", "--", *valid_rels]
            )
            if rc_tr == 0 and out_tr:
                for tok in out_tr.split("\x00"):
                    norm_tok = tok.replace("\\", "/")
                    if norm_tok and norm_tok not in invalid_rels:
                        invalid_rels.append(norm_tok)
        if missing_rels or invalid_rels:
            parts: List[str] = []
            if missing_rels:
                parts.append("missing: " + ", ".join(missing_rels))
            if invalid_rels:
                parts.append("invalid: " + ", ".join(invalid_rels))
            print(
                f"aw work begin: cannot stage declared local_inputs for {plan_id}: "
                + "; ".join(parts)
            )
            return 2

    # Allocate an isolated worktree via the SHARED lease machinery (no second worktree path).
    try:
        handle = _wl.allocate_worktree(repo_root, plan_id)
    except _wl.WorktreeError as exc:
        print(f"aw work begin: worktree allocation failed: {exc}")
        return 2

    staged_inputs: Tuple[str, ...] = ()
    if local_inputs:
        from agent_workflows import lane_containment as _lc

        stage_res = _lc.stage_local_inputs(Path(handle.path), repo_root, local_inputs)
        if stage_res.missing or stage_res.invalid:
            parts = []
            if stage_res.missing:
                parts.append("missing: " + ", ".join(stage_res.missing))
            if stage_res.invalid:
                parts.append("invalid: " + ", ".join(stage_res.invalid))
            print(
                f"aw work begin: cannot stage declared local_inputs for {plan_id}: "
                + "; ".join(parts)
            )
            return 2
        staged_inputs = stage_res.staged

    staged_set_baselines: Tuple[str, ...] = ()
    from agent_workflows import lane_containment as _lc

    raw_set_id = getattr(plan_state, "set_id", None) or plan_fields.get("set")
    set_id = _lc.validate_set_baseline_id(
        raw_set_id if isinstance(raw_set_id, str) else None
    )
    if set_id:
        sb_res = _lc.stage_set_baselines(Path(handle.path), repo_root, set_id)
        if sb_res.invalid:
            if getattr(handle, "disposition", "created") == "created":
                _lc.teardown_lane_if_classified(
                    repo=repo_root,
                    handle=handle,
                    allow_no_run_if_no_submissions=True,
                )
            print(
                f"aw work begin: cannot stage shared Set baselines for {plan_id} "
                f"(set {set_id}): invalid: " + ", ".join(sb_res.invalid)
            )
            return 2
        staged_set_baselines = sb_res.staged

    try:
        plan_rel = str(plan_path.relative_to(repo_root)).replace("\\", "/")
    except ValueError:
        plan_rel = plan_path.resolve().as_posix()

    lease = {
        "plan_id": plan_id,
        "plan_path": plan_rel,
        "lane_id": handle.lane_id,
        "worktree_path": str(handle.path),
        "branch": handle.branch,
        "base_commit": handle.base_commit,
        "allocated_at": _now_iso(),
    }
    _atomic_write_json(_lease_path(repo_root, plan_id), lease)
    staged_note = (
        f"; staged {len(staged_inputs)} local_inputs file(s)" if staged_inputs else ""
    )
    sb_note = (
        f"; staged {len(staged_set_baselines)} set-baselines file(s)"
        if staged_set_baselines
        else ""
    )
    print(
        f"aw work begin: validated {plan_path.name}; allocated worktree {handle.path} "
        f"(branch {handle.branch}, base {handle.base_commit[:12]}){staged_note}{sb_note}"
    )
    return _open_work_session(
        args, repo_root, plan_id, Path(handle.path), handle.branch
    )


def _default_session_host(repo_root: Path) -> list[str]:
    """Hosts to try, preferred first: the runner profiles' default runner, if one is set."""

    try:
        from agent_workflows import runner_profiles

        runner = runner_profiles.load().default_runner
        return [runner] if runner else []
    except Exception:
        return []


def _open_work_session(
    args: argparse.Namespace,
    repo_root: Path,
    plan_id: str,
    worktree: Path,
    branch: str,
    *,
    main_checkout: bool = False,
) -> int:
    """Open an interactive agent session in ``worktree``, told to execute ``plan_id``.

    Only at a terminal (``term.is_interactive``, which honors ``--no-interactive``,
    ``AW_NONINTERACTIVE`` and ``CI``) and only without ``--no-session``. Otherwise print the exact
    command, so nothing is left to work out by hand. Backlog ``70xod-wod58``; DECISIONS D176.
    """

    from agent_workflows import attended_session as att
    from agent_workflows import term

    host = getattr(args, "host", None)
    binary = getattr(args, "host_bin", None)
    if host is None:
        host = (
            att.pick_host(_default_session_host(repo_root))
            if binary is None
            else "opencode"
        )
    prompt = att.execute_prompt(plan_id)
    if host is None:
        print(
            "aw work begin: no agent found on PATH (looked for opencode, claude, agy); start one in "
            f"{worktree} and ask it to execute plan {plan_id}"
        )
        return 0
    argv = att.build_interactive_argv(
        host, workdir=worktree, prompt=prompt, binary=binary
    )
    if getattr(args, "no_session", False) or not term.is_interactive():
        import shlex

        print(
            "aw work begin: to execute it, run: cd "
            + shlex.quote(str(worktree))
            + " && "
            + " ".join(shlex.quote(a) for a in argv)
        )
        return 0
    print(
        f"aw work begin: opening {host} in {worktree} to execute plan {plan_id} ...",
        flush=True,
    )
    rc = att.run_interactive_session(argv, cwd=worktree, env=att.child_env())
    if rc == 127:
        print(f"aw work begin: could not start {argv[0]} (not found)")
        return 2
    if main_checkout:
        print(
            f"aw work begin: the {host} session ended (exit {rc}) in main checkout "
            f"{worktree} (branch {branch}); to continue there: cd {worktree} && {argv[0]}"
        )
    else:
        print(
            f"aw work begin: the {host} session ended (exit {rc}). The worktree {worktree} "
            f"(branch {branch}) is kept; to continue there: cd {worktree} && {argv[0]}"
        )
    return 0


# --------------------------------------------------------------------------------------
# aw test
# --------------------------------------------------------------------------------------


def run_test(args: argparse.Namespace) -> int:
    """`aw test <ipd> -- <cmd>`: run the command, capture evidence bound to the current tree/commit."""
    selector = getattr(args, "plan", None)
    dir_val, cmd = _split_remainder(list(getattr(args, "cmd_argv", None) or []))
    if dir_val and not getattr(args, "dir", None):
        args.dir = dir_val
    repo_root = _resolve_repo_root(args)
    plan_path, err = _resolve_plan(repo_root, selector)
    if err:
        print(f"error: {err}")
        return 2
    if not cmd:
        print(
            "error: aw test requires a command after `--` (e.g. `aw test <ipd> -- pytest`)"
        )
        return 2
    try:
        text = plan_path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot read plan: {exc}")
        return 2
    plan_state = _read_plan_state(repo_root, plan_path, text)
    plan_id = _plan_id6_from_state(plan_state) or plan_path.stem
    _warn_if_begin_skipped("aw test", repo_root, plan_path, text, state=plan_state)

    # Capture the git HEAD + tree the evidence is bound to (BEFORE running, the state under test).
    _rc, head_out, _e = _git(repo_root, ["rev-parse", "HEAD"])
    git_head = head_out.strip() or None
    _rc, tree_out, _e = _git(repo_root, ["rev-parse", "HEAD^{tree}"])
    git_tree = tree_out.strip() or None

    started = _now_iso()
    proc = subprocess.run(
        cmd, cwd=str(repo_root), capture_output=True, text=True, check=False
    )
    ended = _now_iso()

    evidence = {
        "schema_version": "aw.work-evidence/v1",
        "plan_id": plan_id,
        # HONEST label (findings 6.6): local evidence is forgeable by a privileged local agent;
        # non-forgeable / CI-reproduced evidence is a later phase (5/7).
        "assurance": "local-forgeable",
        "command": cmd,
        "cwd": str(repo_root),
        "exit_code": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "git_head": git_head,
        "git_tree": git_tree,
        "started_at": started,
        "ended_at": ended,
    }
    _atomic_write_json(_evidence_path(repo_root, plan_id), evidence)
    passed = proc.returncode == 0
    print(
        f"aw test: recorded evidence for {plan_id} (exit {proc.returncode}, "
        f"{'PASS' if passed else 'FAIL'}) bound to tree {(git_tree or '?')[:12]}; "
        f"local-forgeable, not a CI-reproduced authority boundary"
    )
    # `aw test` reports the command's own exit faithfully (evidence is never silently 'passed').
    return 0 if passed else 1


# --------------------------------------------------------------------------------------
# aw commit
# --------------------------------------------------------------------------------------


def _staged_paths(repo_root: Path) -> List[str]:
    rc, out, _e = _git(repo_root, ["diff", "--name-only", "--cached"])
    if rc != 0:
        return []
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def _is_aw_records_rel(rel_posix: str) -> bool:
    """Return True when a repo-relative POSIX path targets `.aw/records` or any descendant."""
    norm = posixpath.normpath(rel_posix.replace("\\", "/"))
    return norm == ".aw/records" or norm.startswith(".aw/records/")


def _to_repo_rel_lexical(repo_root: Path, raw_posix: str) -> Optional[str]:
    """Normalize a requested path lexically relative to ``repo_root`` (without following symlinks)."""
    p = Path(raw_posix)
    if p.is_absolute():
        abs_norm = posixpath.normpath(raw_posix)
        candidates = {
            posixpath.normpath(str(repo_root).replace("\\", "/")),
            posixpath.normpath(str(repo_root.resolve()).replace("\\", "/")),
        }
        for base in candidates:
            base_clean = base.rstrip("/")
            if abs_norm == base_clean or (base == "/" and abs_norm == "/"):
                return "."
            prefix = "/" if base_clean == "" else base_clean + "/"
            if abs_norm.startswith(prefix):
                return abs_norm[len(prefix) :]
        return None
    norm = posixpath.normpath(raw_posix)
    if norm == ".." or norm.startswith("../"):
        return None
    return norm


def _to_repo_rel_resolved(
    repo_resolved: Path, repo_root: Path, raw_posix: str
) -> Optional[str]:
    """Resolve symlinks on a requested path and express it relative to ``repo_resolved``."""
    p = Path(raw_posix)
    cand = p if p.is_absolute() else (repo_root / raw_posix)
    try:
        resolved = cand.resolve()
        rel = resolved.relative_to(repo_resolved).as_posix()
        return "." if not rel else rel
    except (OSError, ValueError):
        return None


def _target_aw_records_has_tracked_or_unignored(repo_root: Path) -> bool:
    """Return True when target-local `.aw/records` holds any tracked or unignored files."""
    rc_tracked, out_tracked, _ = _git(repo_root, ["ls-files", "--", ".aw/records"])
    if rc_tracked == 0 and out_tracked.strip():
        return True
    rc_unignored, out_unignored, _ = _git(
        repo_root,
        ["ls-files", "--others", "--exclude-standard", "--", ".aw/records"],
    )
    return rc_unignored == 0 and bool(out_unignored.strip())


def _path_targets_aw_records(
    repo_root: Path,
    repo_resolved: Path,
    raw_path: str,
    *,
    dir_has_active_records: Optional[bool],
) -> Tuple[bool, Optional[bool]]:
    """Return ``(matches, cached_dir_has_active_records)`` for one requested or staged path."""
    raw_posix = raw_path.replace("\\", "/")
    rels = []
    lex = _to_repo_rel_lexical(repo_root, raw_posix)
    if lex is not None:
        rels.append(lex)
    res = _to_repo_rel_resolved(repo_resolved, repo_root, raw_posix)
    if res is not None and res not in rels:
        rels.append(res)

    for rel in rels:
        if _is_aw_records_rel(rel):
            return True, dir_has_active_records
        if rel in (".", ".aw"):
            if dir_has_active_records is None:
                dir_has_active_records = _target_aw_records_has_tracked_or_unignored(
                    repo_root
                )
            if dir_has_active_records:
                return True, dir_has_active_records
    return False, dir_has_active_records


def _enforce_companion_records_containment(
    repo_root: Path, paths: List[str]
) -> Optional[int]:
    """Fail-closed guard refusing `.aw/records/**` commits in companion-mode target repositories."""
    from agent_workflows import storage as _storage
    from agent_workflows.project_context import resolve_project_context
    from agent_workflows.project_schema import GitPolicy, LogicalRoot, RecordsBackend

    try:
        ctx = resolve_project_context(target_repo=str(repo_root))
    except Exception:
        return None

    is_companion = (
        ctx.records_backend == RecordsBackend.COMPANION.value
        or (ctx.git_policies or {}).get("records") == GitPolicy.COMPANION_GIT.value
    )
    if not is_companion:
        return None

    repo_resolved = repo_root.resolve()
    dir_has_active_records: Optional[bool] = None
    offending_requested: List[str] = []
    for raw_p in paths:
        matches, dir_has_active_records = _path_targets_aw_records(
            repo_root,
            repo_resolved,
            raw_p,
            dir_has_active_records=dir_has_active_records,
        )
        if matches:
            offending_requested.append(raw_p)

    offending_staged: List[str] = []
    for staged_p in _staged_paths(repo_root):
        if _is_aw_records_rel(staged_p):
            offending_staged.append(staged_p)
            continue
        res = _to_repo_rel_resolved(repo_resolved, repo_root, staged_p)
        if res is not None and _is_aw_records_rel(res):
            offending_staged.append(staged_p)

    if not offending_requested and not offending_staged:
        return None

    comp_records = Path(ctx.logical_roots[LogicalRoot.RECORDS.value])
    companion_dir = (
        comp_records.parent if comp_records.name == "records" else comp_records
    )
    boundaries = _storage.get_git_commit_boundaries(
        repo_root, companion_dir=companion_dir
    )
    comp_info = boundaries.get("companion") or {}
    comp_dir_str = comp_info.get("companion_dir") or str(companion_dir)
    comp_commit_cmd = comp_info.get("commit_command")

    print(
        "aw commit: refusing - target repository uses companion records storage "
        "(public-target-private-companion); target-local '.aw/records/' paths must not be "
        "staged or committed into the target repository:"
    )
    for p in sorted(set(offending_requested)):
        print(f"  requested: {p}")
    for p in sorted(set(offending_staged)):
        print(f"  staged: {p}")
    print(
        "  records location: run `aw path records` to locate the companion records root "
        f"(companion repository boundary: {comp_dir_str})."
    )
    if comp_commit_cmd:
        print(f"  companion commit boundary: {comp_commit_cmd}")
    else:
        print(
            f"  companion commit boundary: {comp_dir_str} (initialize Git in the companion "
            "repository with `aw storage init` before committing records there)"
        )
    if offending_staged:
        restore_cmds = ", ".join(
            f"git restore --staged {p}" for p in sorted(set(offending_staged))
        )
        print(f"  unstage first: {restore_cmds}")
    return 1


def _in_scope(path: str, scope_paths: List[str], plan_rel: str) -> bool:
    from agent_workflows import ipd_lifecycle as _life

    if _life._is_implicitly_allowed(path, plan_rel):
        return True
    return any(_life._scope_match(path, pat) for pat in scope_paths)


def _trailers_from_args(args: argparse.Namespace) -> List[str]:
    """Resolve optional run-ownership trailers from ``args``, defaulting to env or NONE.

    Threading only (IPD 38huh-fuv41 E-03): NO new CLI flag is added, because the values come from a live
    run and never from a human - a public flag for a value no human can correctly supply is a contract
    taken on for nothing. That reasoning is unchanged and still holds.

    AGENT COMMITS INSIDE A RUN (IPD 15goj-neb82). For agent commits made inside an ``aw oc run`` or
    ``aw agy run`` turn, the runner exports the live run id and item id6 into the agent turn's
    environment (``AW_RUN_ID`` and ``AW_ITEM_ID6``). When the caller namespace supplies neither
    explicit trailers nor explicit ids, this function falls back to reading and validating those
    environment variables. A malformed value is ignored with a warning on stderr (unknown ownership);
    valid values are formatted into canonical ``AW-Run`` and ``AW-Item`` trailers.

    A programmatic caller supplies them on the namespace instead:

      * ``trailers`` - preformatted ``"Key: value"`` strings, used as-is; or
      * ``run_id`` / ``item_id6`` - the raw ids, formatted into the canonical ``AW-Run``/``AW-Item``
        keys by ``git_commit_helper.run_item_trailers`` so the key spelling is single-sourced.

    Absent explicit namespace values and valid environment variables, this returns ``[]`` and
    ``aw commit`` composes its message exactly as before. In particular the plan's own id6 is NEVER
    auto-derived into an ``AW-Item`` trailer: that would change the default behavior of an existing
    caller, which this plan's scope excludes (the item id comes only from the run's env).
    """
    explicit = list(getattr(args, "trailers", None) or [])
    if explicit:
        return explicit

    ns_run_id = getattr(args, "run_id", None)
    ns_item_id6 = getattr(args, "item_id6", None)
    if ns_run_id is not None or ns_item_id6 is not None:
        return _gch.run_item_trailers(ns_run_id, ns_item_id6)

    valid_run_id: Optional[str] = None
    raw_run_id = os.environ.get(_gch.RUN_ID_ENV)
    if raw_run_id is not None and raw_run_id.strip():
        if _RUN_ID_RE.match(raw_run_id):
            valid_run_id = raw_run_id
        else:
            sys.stderr.write(
                f"aw commit: warning - ignoring malformed {_gch.RUN_ID_ENV} value {raw_run_id!r}; "
                "that trailer is omitted (unknown ownership)\n"
            )

    valid_item_id6: Optional[str] = None
    raw_item_id6 = os.environ.get(_gch.ITEM_ID6_ENV)
    if raw_item_id6 is not None and raw_item_id6.strip():
        if _core.is_valid_artifact_id(raw_item_id6):
            valid_item_id6 = raw_item_id6
        else:
            sys.stderr.write(
                f"aw commit: warning - ignoring malformed {_gch.ITEM_ID6_ENV} value {raw_item_id6!r}; "
                "that trailer is omitted (unknown ownership)\n"
            )

    return _gch.run_item_trailers(valid_run_id, valid_item_id6)


def _runner_from_args(args: argparse.Namespace) -> str:
    """Resolve the ``AW-Runner`` label for ``aw commit`` (IPD 64var-nep99 E-03, E-04).

    Reads ``args.runner`` when supplied programmatically, else ``AW_RUNNER`` from the environment
    (exported into agent turns by ``aw oc run`` and ``aw agy run``), validated against
    ``git_commit_helper.KNOWN_RUNNERS``. A malformed environment value warns on stderr and falls
    back to ``"aw commit"``.
    """
    ns_runner = getattr(args, "runner", None)
    if ns_runner is not None and str(ns_runner).strip() in _gch.KNOWN_RUNNERS:
        return str(ns_runner).strip()

    raw_runner = os.environ.get(_gch.AGENT_RUNNER_ENV)
    if raw_runner is not None and raw_runner.strip():
        cleaned = raw_runner.strip()
        if cleaned in _gch.KNOWN_RUNNERS:
            return cleaned
        sys.stderr.write(
            f"aw commit: warning - ignoring malformed {_gch.AGENT_RUNNER_ENV} value {raw_runner!r}; "
            'falling back to "aw commit"\n'
        )

    return _gch.RUNNER_AW_COMMIT


def _default_commit_message(plan_text: str, plan_rel: str, *, state=None) -> str:
    """Derive the default commit message for ``aw commit <plan>`` (backlog 28bem-zah18, IPD 78hab-pox30).

    Derives:
      1. ``work({id6}): {title}`` when both id6 and title exist.
      2. ``work({id6}): {slug}`` when only id6 exists (title missing/empty), where slug is
         the clustered filename's slug group or the filename stem.
      3. ``work: {plan_rel}`` when no valid id6 is found.

    Pure (no I/O); never raises (any parse failure falls through to the next rung).
    """
    st = state
    if st is None:
        try:
            from agent_workflows import artifact_meta as _am

            st = _am.read_text(plan_text, record_type="ipd")
        except Exception:
            st = None

    id6 = _plan_id6_from_state(st)
    if not (id6 and _core.is_valid_artifact_id(id6)):
        id6 = None
        try:
            from agent_workflows import artifact_naming as _an

            m_prefix = _an.parse_clustered_prefix(Path(plan_rel).name)
            if m_prefix:
                cand = m_prefix.group("id6")
                if cand and _core.is_valid_artifact_id(cand):
                    id6 = cand
        except Exception:
            id6 = None

    if not id6:
        return f"work: {plan_rel}"

    title = ""
    try:
        raw_title = (getattr(st, "title", None) or "").strip() if st is not None else ""
        if raw_title.startswith("IPD:"):
            raw_title = raw_title[4:].strip()
        title = raw_title
    except Exception:
        title = ""

    if title:
        return f"work({id6}): {title}"

    try:
        from agent_workflows import artifact_naming as _an

        m_clustered = _an.parse_clustered(Path(plan_rel).name)
        slug = m_clustered.group("slug") if m_clustered else Path(plan_rel).stem
    except Exception:
        slug = Path(plan_rel).stem

    return f"work({id6}): {slug}"


def run_commit(args: argparse.Namespace) -> int:
    """`aw commit <ipd> -- <paths>`: scope-refuse out-of-scope staged, run the engine, commit in-scope
    paths via the SHARED git_commit_helper (no forked commit path, no add -A, no push).

    PLAN-LESS MODE (``aw commit --no-plan -m <msg> -- <paths>``) exists so the contract's MUST is
    COMPLIABLE. Not every legitimate commit is governed by a plan (a backlog item, a spec edit, a
    typo fix), and a rule that fires on correct behavior trains agents to ignore it, so refusing
    those commits would have made non-compliance the COMMON case. Plan-less mode skips EXACTLY the
    two checks that are derived from a plan and are therefore meaningless without one - the
    ``Scope-Paths`` refusal and the plan's own engine validation - and it NAMES them in its output,
    because a reduction in safety must be visible rather than silent. Everything else is unchanged:
    it still routes through the shared :func:`git_commit_helper.offer_commit`, whose
    snapshot-then-intersect is the only mechanism that STRUCTURALLY prevents sweeping a concurrent
    agent's staged edits into your commit, so no mode may bypass it.

    Optionally carries run-ownership trailers (``AW-Run``/``AW-Item``); see :func:`_trailers_from_args`.
    """
    raw = list(getattr(args, "path_argv", None) or [])
    has_marker = "--" in raw
    dir_val, remainder_post = _split_remainder(raw)
    paths = remainder_post if has_marker else []
    if dir_val and not getattr(args, "dir", None):
        args.dir = dir_val
    # Recover the SELECTOR and `--no-plan` from the pre-`--` segment. Neither can be read off the
    # namespace reliably: no `plan` positional is declared (it would eat the first path, see
    # `_recover_commit_flags`), and a `--no-plan` placed AFTER the selector lands inside the
    # REMAINDER where argparse never sees it.
    selector, saw_no_plan, pre = _recover_commit_flags(raw)
    no_plan = bool(getattr(args, "no_plan", False) or saw_no_plan)
    # Recover -m/--message, --no-commit, and --scope-reason that argparse.REMAINDER swallowed from the pre-`--` part.
    raw_scope_reasons: List[str] = list(getattr(args, "scope_reason", None) or [])
    i = 0
    while i < len(pre):
        if pre[i] in ("-m", "--message") and i + 1 < len(pre):
            if not getattr(args, "message", None):
                args.message = pre[i + 1]
            i += 2
            continue
        if pre[i].startswith("--message="):
            if not getattr(args, "message", None):
                args.message = pre[i][len("--message=") :]
            i += 1
            continue
        if pre[i] == "--no-commit":
            args.no_commit = True
            i += 1
            continue
        if pre[i] == "--scope-reason" and i + 1 < len(pre):
            raw_scope_reasons.append(pre[i + 1])
            i += 2
            continue
        if pre[i].startswith("--scope-reason="):
            raw_scope_reasons.append(pre[i][len("--scope-reason=") :])
            i += 1
            continue
        if pre[i] == "--scope-reason" and i + 1 >= len(pre):
            raw_scope_reasons.append("")
            i += 1
            continue
        i += 1
    repo_root = _resolve_repo_root(args)

    from agent_workflows import ipd_lifecycle as _life

    parsed_scope_reasons = _life._parse_scope_reason_flags(raw_scope_reasons)
    if len(parsed_scope_reasons) < len(raw_scope_reasons):
        for raw_tok in raw_scope_reasons:
            if not _life._parse_scope_reason_flags([raw_tok]):
                print(
                    f"error: aw commit: malformed --scope-reason {raw_tok!r}; expected PATH=WHY"
                )
                return 2

    # AMBIGUITY IS A USAGE ERROR, NOT A PRECEDENCE RULE. A selector says "this plan governs the
    # commit" and `--no-plan` says "no plan governs it"; honoring either silently would make the
    # result depend on an undocumented winner. argparse's own mutual exclusion cannot express this,
    # because one side is a positional recovered from the remainder, so it is refused here.
    if no_plan and selector:
        print(
            f"error: aw commit: --no-plan contradicts the plan selector {selector!r}; pass "
            f"exactly one (a plan to commit under its Scope-Paths, or --no-plan for a commit no "
            f"plan governs)"
        )
        return 2
    # `aw commit <plan>` derives its message from the plan; a plan-less commit has NO message
    # source, so -m is required rather than filled with a placeholder.
    if no_plan and not getattr(args, "message", None):
        print(
            "error: aw commit --no-plan requires -m/--message (there is no plan to derive the "
            "commit message from)"
        )
        return 2

    plan_path: Optional[Path] = None
    if not no_plan:
        plan_path, err = _resolve_plan(repo_root, selector)
        if err:
            print(f"error: {err}")
            return 2
    if not paths:
        if no_plan or not selector:
            print(
                "error: aw commit requires paths after `--` (e.g. `aw commit <ipd> -- file.py`)"
            )
            return 2
        if not parsed_scope_reasons:
            print(
                "error: aw commit requires paths after '--' (or --scope-reason <path>=<why> to record justifications)"
            )
            return 2
        assert plan_path is not None
        try:
            plan_text = plan_path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot read plan: {exc}")
            return 2
        plan_state_sr = _read_plan_state(repo_root, plan_path, plan_text)
        plan_id = _plan_id6_from_state(plan_state_sr) or plan_path.stem

        _rc, _msg, evidence, _findings = _life.finalize_precheck(repo_root, plan_path)
        scope_audit = evidence.get("scope_audit", {}) or {}
        out_of_scope_paths = set(scope_audit.get("out_of_scope_paths", []) or [])
        invalid = [
            p
            for p in sorted(parsed_scope_reasons.keys())
            if p not in out_of_scope_paths
        ]
        if invalid:
            bad_path = invalid[0]
            print(
                f"error: aw commit: path {bad_path!r} is not an out-of-scope changed path for plan {plan_id!r}"
            )
            return 2
        ok, detail = _life.record_scope_reasons(
            repo_root, plan_id, parsed_scope_reasons
        )
        if not ok:
            print(
                f"error: aw commit: cannot record scope reasons for {plan_id}: {detail}"
            )
            return 2
        summary = ", ".join(
            f"{p} ({r})" for p, r in sorted(parsed_scope_reasons.items())
        )
        print(
            f"aw commit: recorded {len(parsed_scope_reasons)} scope justification(s) for {plan_id}: {summary}"
        )
        return 0

    containment_rc = _enforce_companion_records_containment(repo_root, paths)
    if containment_rc is not None:
        return containment_rc

    scope_paths: List[str] = []
    is_grandfathered = False
    plan_rel = ""
    plan_id = ""
    plan_state = None
    if plan_path is not None:
        try:
            text = plan_path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot read plan: {exc}")
            return 2
        plan_state = _read_plan_state(repo_root, plan_path, text)
        scope_paths, is_grandfathered = _plan_scope_paths(text, state=plan_state)
        plan_id = _plan_id6_from_state(plan_state) or plan_path.stem
        _warn_if_begin_skipped(
            "aw commit", repo_root, plan_path, text, state=plan_state
        )
        try:
            plan_rel = str(plan_path.relative_to(repo_root)).replace("\\", "/")
        except ValueError:
            plan_rel = plan_path.name

    # Compute the plan's allowed scope and refuse if ANY currently-staged path is out of scope.
    # (A grandfathered/absent Scope-Paths carries no allowlist, so scope enforcement is skipped with
    # a clear notice - the deterministic refusal only applies to a plan that DECLARED its territory.)
    if no_plan:
        # NAME THE SKIPPED PROTECTIONS. Deliberately phrased around the PROTECTIONS rather than
        # around the raw command, both because that is what the operator needs to know and because
        # `tests/test_work_commit_routes_through_shared_helper.py` proves this
        # verb carries no forked commit path of its own.
        print(
            "aw commit: no plan governs this commit (--no-plan), so two plan-derived protections "
            "are SKIPPED: Scope-Paths enforcement and plan validation. Every other protection is "
            "unchanged: only the paths you named are staged, and the shared helper still snapshots "
            "the index first and commits only the intersection, so a co-worker's staged change "
            "cannot be swept in."
        )
    elif scope_paths and not is_grandfathered:
        staged = _staged_paths(repo_root)
        out_of_scope = [p for p in staged if not _in_scope(p, scope_paths, plan_rel)]
        # also refuse if a requested path is itself out of scope
        req_out = [
            p
            for p in paths
            if not _in_scope(str(Path(p)).replace("\\", "/"), scope_paths, plan_rel)
        ]
        unjustified_out = [p for p in out_of_scope if not parsed_scope_reasons.get(p)]
        unjustified_req = [
            p
            for p in req_out
            if not parsed_scope_reasons.get(str(Path(p)).replace("\\", "/"))
            and not parsed_scope_reasons.get(p)
        ]
        if unjustified_out or unjustified_req:
            print("aw commit: refusing - out-of-scope change(s) present:")
            for p in sorted(set(unjustified_out + unjustified_req)):
                print(f"  {p}")
            print("  declared Scope-Paths: " + ", ".join(scope_paths))
            print(
                "  remedy: commit the path in a separate 'aw commit --no-plan -m <msg> -- <paths>', "
                "or declare it in the plan's - Scope-Paths: if the approved work genuinely requires it, "
                "or supply --scope-reason <path>=<why>."
            )
            return 1
    elif not scope_paths:
        print(
            "aw commit: note - plan declares no Scope-Paths allowlist; committing the requested "
            "paths without scope enforcement"
        )

    # Run the phase-1 engine before mutating (validate-then-act). Blocking (error-severity)
    # findings refuse the commit; warning-severity findings are printed as non-blocking advisories.
    # SKIPPED under --no-plan: this validates the PLAN, so it has no subject without one.
    if plan_path is not None:
        blocking, advisory = _validate_plan_via_engine(repo_root, plan_path)
        if advisory:
            print(
                f"aw commit: note - {len(advisory)} advisory finding(s) on {plan_path.name} (not blocking):"
            )
            for d in advisory:
                sev = getattr(d, "severity", "") or "unclassified"
                print(f"  [{sev}] {d.rule}: {d.detail}")
        if blocking:
            print(
                f"aw commit: refusing - {len(blocking)} finding(s) on {plan_path.name}:"
            )
            for d in blocking:
                print(f"  {d.rule}: {d.detail}")
            return 1

    # Commit ONLY the requested paths by REUSING the shared path-scoped helper.
    message = getattr(args, "message", None) or _default_commit_message(
        text, plan_rel, state=plan_state
    )
    outcome = _gch.offer_commit(
        repo_root,
        paths,
        message=message,
        assume_yes=bool(
            getattr(args, "commit", True)
        ),  # aw commit is an explicit commit intent
        no_commit=bool(getattr(args, "no_commit", False)),
        on_unrelated_staged="scope",
        trailers=_trailers_from_args(args),
        runner=_runner_from_args(args),
    )
    if outcome.status == _gch.STATUS_COMMITTED:
        if plan_id and parsed_scope_reasons:
            ok, persist_msg = _life.record_scope_reasons(
                repo_root, plan_id, parsed_scope_reasons
            )
            if not ok:
                print(
                    f"aw commit: warning - could not persist scope reason(s) to begin receipt: {persist_msg}; "
                    "reason(s) will have to be supplied again at finalize"
                )
        print(f"aw commit: committed {len(outcome.staged)} path(s): {outcome.commit}")
        return 0
    if outcome.status == _gch.STATUS_NOTHING_TO_COMMIT:
        print(f"aw commit: nothing to commit ({outcome.message})")
        return 1
    print(f"aw commit: {outcome.status}: {outcome.message}")
    return 1


# --------------------------------------------------------------------------------------
# aw finish
# --------------------------------------------------------------------------------------


def run_finish(args: argparse.Namespace) -> int:
    """`aw finish <ipd>`: require bound evidence, then perform ONLY a valid NON-AUTHORITATIVE status
    transition via the tooled `aw set` path. Never sets `executed`/`done`, never pushes, never tags."""
    repo_root = _resolve_repo_root(args)
    selector = getattr(args, "plan", None)
    plan_path, err = _resolve_plan(repo_root, selector)
    if err:
        print(f"error: {err}")
        return 2
    try:
        text = plan_path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot read plan: {exc}")
        return 2
    plan_state = _read_plan_state(repo_root, plan_path, text)
    plan_id = _plan_id6_from_state(plan_state) or plan_path.stem
    target = getattr(args, "to", None)

    # Authority honesty (hard MUST): aw finish must NEVER perform the authoritative terminal
    # transition; that stays with `aw ipd finalize`.
    if target and target.strip().lower() in _AUTHORITATIVE_STATUSES:
        print(
            f"aw finish: refusing to set '{target}' - the authoritative terminal transition is "
            f"performed only by `aw ipd finalize`, never by `aw finish`."
        )
        return 2

    # Require the bound evidence from `aw test` (E-02), and that it is bound to the CURRENT tree.
    ev_path = _evidence_path(repo_root, plan_id)
    if not ev_path.is_file():
        print(
            f"aw finish: refusing - no test evidence bound for {plan_id}. Run "
            f"`aw test {plan_id} -- <command>` first."
        )
        return 1
    try:
        evidence = json.loads(ev_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"aw finish: refusing - cannot read evidence record: {exc}")
        return 1
    _rc, tree_out, _e = _git(repo_root, ["rev-parse", "HEAD^{tree}"])
    cur_tree = tree_out.strip() or None
    if evidence.get("git_tree") and cur_tree and evidence["git_tree"] != cur_tree:
        print(
            "aw finish: refusing - the recorded test evidence is bound to a STALE tree "
            f"({str(evidence['git_tree'])[:12]}), not the current tree ({cur_tree[:12]}). "
            f"Re-run `aw test {plan_id} -- <command>` on the current tree."
        )
        return 1
    if evidence.get("exit_code") not in (0, None):
        print(
            f"aw finish: refusing - the bound test evidence records a FAILING run "
            f"(exit {evidence.get('exit_code')}). Fix and re-run `aw test`."
        )
        return 1

    if not target:
        print(
            f"aw finish: evidence for {plan_id} is present and bound to the current tree. "
            f"Specify the next non-authoritative status with `--to <status>` "
            f"(e.g. reviewed/approved); `aw finish` never sets executed (use `aw ipd finalize`)."
        )
        return 0

    # Delegate the transition to the TOOLED `aw set` path so it writes an attributed history line
    # (never a hand-edit). This reuses status_set; it does not push or tag.
    from agent_workflows import status_set as _status_set
    from agent_workflows.term import Term

    # setterguard `59maw-rop82` E-03: `yes=True` IS REQUIRED HERE AND IS CORRECT ON THE MERITS.
    # `run_set_command` now refuses an unconfirmed mutation from EVERY caller, not only from one that
    # passed `--agent`/`--json`, so a hand-built Namespace carrying no `yes` attribute makes
    # `getattr(args, "yes", False)` False and this delegation return exit 2 having written nothing.
    # MEASURED before the fix: `aw finish --to reviewed` returned 2 with `confirmation required`.
    # THE CONFIRMATION HAS ALREADY HAPPENED, which is why this is not a gate being weakened: every
    # check above runs BEFORE this point and fails closed (evidence present, bound to the CURRENT
    # tree, recording a PASSING run, and the target refused outright if it is authoritative). `aw
    # finish` also has no `--yes` flag of its own to forward (its surface is `[--to TO] [--dir DIR]`),
    # so forwarding is not an option; asserting the confirmation the command already earned is.
    ns = argparse.Namespace(
        dir=str(repo_root),
        message="aw finish: evidence-bound transition",
        yes=True,
    )
    rc = _status_set.run_set_command(
        [target, plan_id],
        scoped_type="plans",
        repo_root=repo_root,
        args=ns,
        term=Term(),
    )
    if rc == 0:
        print(
            f"aw finish: transitioned {plan_id} -> {target} (evidence-bound, non-authoritative)"
        )
    return rc
