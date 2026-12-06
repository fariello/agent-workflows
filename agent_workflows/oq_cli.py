"""CLI implementation for the ``aw oq`` structured open-question command group.

Implements specification ``95cah-bic45`` R-06 ("Standardized structured open questions and
runner prompt format") and plan ``15dat-bor18``. Each of the seven leaves (``add``,
``revise``, ``list``, ``show``, ``resolve``, ``defer``, ``check``) delegates storage to
``agent_workflows.open_questions``, indexed reads to ``agent_workflows.artifact_meta``,
and terminal box rendering to ``agent_workflows.question_render``.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from agent_workflows import agent_schema
from agent_workflows import artifact_core
from agent_workflows import artifact_meta
from agent_workflows import attention_contract
from agent_workflows import git_commit_helper
from agent_workflows import meta_cli
from agent_workflows import open_questions
from agent_workflows import project_context
from agent_workflows import question_render
from agent_workflows import question_schema
from agent_workflows import term as term_mod
from agent_workflows.result_types import OutputContext, select_output

__all__ = [
    "run_add",
    "run_revise",
    "run_list",
    "run_show",
    "run_resolve",
    "run_defer",
    "run_check",
]

_QID_IN_TEXT_RE = re.compile(
    r"qid\s+['\"]([^'\"]+)['\"]|\b(OQ-[0-9]{2,}|RQ-[0-9]{2,})\b"
)
_FIELD_TOKEN_RE = re.compile(r"\A([A-Za-z_][A-Za-z0-9_.\[\]]*)\b")


# --------------------------------------------------------------------------------------
# Output, sanitization, and context helpers
# --------------------------------------------------------------------------------------


def _resolve_output_context(
    args: argparse.Namespace, context: Optional[OutputContext]
) -> OutputContext:
    if context is not None:
        return context
    return select_output(args)


def _sanitize_text_for_machine(text: str, repo_root: Optional[Path] = None) -> str:
    """Strip ANSI escapes and redact absolute/home paths for machine output."""
    cleaned = term_mod.strip_ansi(str(text))
    if repo_root is not None:
        root_posix = str(repo_root.resolve()).replace("\\", "/")
        root_native = str(repo_root.resolve())
        for prefix in (root_native, root_posix):
            if prefix and prefix in cleaned:
                cleaned = cleaned.replace(prefix + "/", "").replace(prefix + "\\", "")
                cleaned = cleaned.replace(prefix, ".")
    return str(agent_schema.redact_home_paths(cleaned))


def _sanitize_machine_value(val: Any, repo_root: Optional[Path] = None) -> Any:
    """Recursively strip ANSI escapes and redact absolute/home paths."""
    if isinstance(val, str):
        return _sanitize_text_for_machine(val, repo_root)
    if isinstance(val, dict):
        return {
            (
                _sanitize_text_for_machine(k, repo_root) if isinstance(k, str) else k
            ): _sanitize_machine_value(v, repo_root)
            for k, v in val.items()
        }
    if isinstance(val, list):
        return [_sanitize_machine_value(v, repo_root) for v in val]
    if isinstance(val, tuple):
        return [_sanitize_machine_value(v, repo_root) for v in val]
    return val


def _write_agent_record(
    record: Dict[str, Any], out_ctx: OutputContext, repo_root: Optional[Path]
) -> None:
    sanitized = _sanitize_machine_value(record, repo_root)
    if out_ctx.fields:
        sanitized = agent_schema.filter_record_fields(sanitized, out_ctx.fields)
    line = agent_schema.render_guarded_jsonl_record(sanitized)
    out_ctx.stdout.write(line)
    out_ctx.stdout.flush()


def _write_json_envelope(
    payload: Dict[str, Any], out_ctx: OutputContext, repo_root: Optional[Path]
) -> None:
    sanitized = _sanitize_machine_value(payload, repo_root)
    out_ctx.stdout.write(json.dumps(sanitized, indent=2, ensure_ascii=False) + "\n")
    out_ctx.stdout.flush()


def _emit_cannot_run(
    cmd: str,
    message: str,
    out_ctx: OutputContext,
    *,
    repo_root: Optional[Path] = None,
    violations: Optional[Sequence[str]] = None,
    next_cmd: Optional[str] = None,
    human_message: Optional[str] = None,
) -> int:
    clean_msg = _sanitize_text_for_machine(message, repo_root)
    clean_violations = [
        _sanitize_text_for_machine(v, repo_root) for v in (violations or ())
    ]
    clean_next = (
        _sanitize_text_for_machine(next_cmd, repo_root)
        if next_cmd is not None
        else None
    )

    if out_ctx.is_agent:
        rec: Dict[str, Any] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "error",
            "cmd": cmd,
            "outcome": "cannot-run",
            "exit": 2,
            "verified": False,
            "complete": False,
            "error": clean_msg,
            "next": clean_next,
        }
        if clean_violations:
            rec["violations"] = clean_violations
        _write_agent_record(rec, out_ctx, repo_root)
        return 2

    if out_ctx.is_json:
        env: Dict[str, Any] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "command": cmd,
            "status": "cannot-run",
            "exit_code": 2,
            "error": clean_msg,
            "next_actions": [{"command": clean_next}] if clean_next else [],
        }
        if clean_violations:
            env["violations"] = clean_violations
        _write_json_envelope(env, out_ctx, repo_root)
        return 2

    text = human_message if human_message is not None else clean_msg
    out_ctx.stderr.write(f"error: {text}\n")
    for v in clean_violations:
        out_ctx.stderr.write(f"  - {v}\n")
    if clean_next:
        out_ctx.stderr.write(f"Next: {clean_next}\n")
    out_ctx.stderr.flush()
    return 2


def _ensure_project_context(
    cmd: str, args: argparse.Namespace, out_ctx: OutputContext
) -> Tuple[Optional[Path], Optional[meta_cli.MetaContext], Optional[int]]:
    explicit_dir = bool(getattr(args, "dir", None))
    repo_root = project_context.resolve_verb_repo_root(getattr(args, "dir", None))
    refusal = project_context.nonsurveyable_root_refusal(
        cmd, repo_root, explicit_dir=explicit_dir
    )
    if not refusal.may_proceed:
        next_cmd = (
            refusal.next_action_command if refusal.next_action is not None else None
        )
        if out_ctx.is_agent or out_ctx.is_json:
            return (
                None,
                None,
                _emit_cannot_run(
                    cmd,
                    refusal.summary,
                    out_ctx,
                    repo_root=repo_root,
                    next_cmd=next_cmd,
                ),
            )
        msg = (
            refusal.human_message or refusal.summary or "not an agent-workflows project"
        )
        out_ctx.stderr.write(msg + "\n")
        out_ctx.stderr.flush()
        return None, None, 2
    ctx = meta_cli.meta_context(repo_root)
    return repo_root, ctx, None


def _resolve_artifact_state(
    cmd: str,
    raw_artifact_id: str,
    ctx: meta_cli.MetaContext,
    repo_root: Path,
    out_ctx: OutputContext,
    *,
    allow_invalid: bool = False,
) -> Tuple[Optional[str], Optional[artifact_meta.State], Optional[int]]:
    norm_id = artifact_core.normalize_artifact_id_lookup(raw_artifact_id)
    if norm_id is None:
        return (
            None,
            None,
            _emit_cannot_run(
                cmd,
                f"invalid artifact ID {raw_artifact_id!r}",
                out_ctx,
                repo_root=repo_root,
                next_cmd="aw oq list",
            ),
        )
    rows = artifact_meta.query(id6=norm_id, include_invalid=True, project_context=ctx)
    if not rows:
        return (
            None,
            None,
            _emit_cannot_run(
                cmd,
                f"artifact {norm_id!r} not found",
                out_ctx,
                repo_root=repo_root,
                next_cmd="aw oq list",
            ),
        )
    state = rows[0]
    if not allow_invalid and (state.valid == 0 or state.defect):
        return (
            None,
            None,
            _emit_cannot_run(
                cmd,
                f"artifact {norm_id!r} has an invalid metadata log: {state.defect}",
                out_ctx,
                repo_root=repo_root,
                next_cmd=f"aw oq check {norm_id}",
            ),
        )
    return norm_id, state, None


def _check_mutable_artifact(
    cmd: str,
    artifact_id: str,
    state: artifact_meta.State,
    repo_root: Path,
    out_ctx: OutputContext,
) -> Optional[int]:
    if state.type not in artifact_meta.OQ_EVENT_TYPES:
        return _emit_cannot_run(
            cmd,
            f"open questions are not supported for artifact type {state.type!r} "
            f"(supported: {', '.join(sorted(artifact_meta.OQ_EVENT_TYPES))})",
            out_ctx,
            repo_root=repo_root,
        )
    terminal = artifact_meta.terminal_statuses_for(state.type)
    if state.status and state.status in terminal:
        return _emit_cannot_run(
            cmd,
            f"refused on terminal {state.type} artifact {artifact_id!r} "
            f"(status={state.status!r})",
            out_ctx,
            repo_root=repo_root,
        )
    return None


def _load_json_payload(
    cmd: str,
    from_json: str,
    repo_root: Path,
    out_ctx: OutputContext,
) -> Tuple[Optional[Dict[str, Any]], Optional[int]]:
    raw_text: str
    if from_json == "-":
        try:
            raw_text = sys.stdin.read()
        except (OSError, UnicodeDecodeError) as exc:
            return (
                None,
                _emit_cannot_run(
                    cmd,
                    f"failed to read JSON from stdin: {exc}",
                    out_ctx,
                    repo_root=repo_root,
                ),
            )
    else:
        src_path = Path(from_json)
        safe_label = agent_schema.normalize_repo_path(from_json, repo_root)
        try:
            raw_bytes = src_path.read_bytes()
        except OSError as exc:
            return (
                None,
                _emit_cannot_run(
                    cmd,
                    f"could not read JSON file {safe_label!r}: {exc.strerror or exc}",
                    out_ctx,
                    repo_root=repo_root,
                ),
            )
        try:
            raw_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            return (
                None,
                _emit_cannot_run(
                    cmd,
                    f"JSON file {safe_label!r} is not valid UTF-8: {exc.reason}",
                    out_ctx,
                    repo_root=repo_root,
                ),
            )

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        return (
            None,
            _emit_cannot_run(
                cmd,
                f"invalid JSON input: {exc.msg} (line {exc.lineno}, column {exc.colno})",
                out_ctx,
                repo_root=repo_root,
            ),
        )
    if not isinstance(parsed, dict):
        return (
            None,
            _emit_cannot_run(
                cmd,
                f"JSON input must be an object/mapping, got {type(parsed).__name__}",
                out_ctx,
                repo_root=repo_root,
            ),
        )
    return dict(parsed), None


def _confirm_mutation(
    cmd: str,
    prompt_text: str,
    *,
    assume_yes: bool,
    out_ctx: OutputContext,
    repo_root: Path,
    next_with_yes: str,
    preview_box: Optional[str] = None,
) -> Optional[int]:
    """Enforce confirmation before writing. Returns exit code 2 on refusal, or None to proceed."""
    if assume_yes:
        return None
    if out_ctx.is_agent or out_ctx.is_json:
        return _emit_cannot_run(
            cmd,
            "confirmation required; pass --yes to apply mutation non-interactively",
            out_ctx,
            repo_root=repo_root,
            next_cmd=next_with_yes,
        )
    if not term_mod.is_interactive():
        return _emit_cannot_run(
            cmd,
            "confirmation required in non-interactive mode; pass --yes to proceed",
            out_ctx,
            repo_root=repo_root,
            next_cmd=next_with_yes,
        )
    if preview_box:
        out_ctx.stdout.write(preview_box + "\n")
        out_ctx.stdout.flush()
    try:
        answer = input(f"{prompt_text} [y/N] ").strip().lower()
    except EOFError:
        answer = ""
    if answer not in ("y", "yes"):
        out_ctx.stderr.write("Cancelled; no changes were written.\n")
        out_ctx.stderr.flush()
        return 2
    return None


def _log_paths_for_artifact(
    artifact_id: str, ctx: meta_cli.MetaContext, repo_root: Path
) -> Tuple[Path, str, Path, str]:
    """Return ``(log_abs, log_rel_display, commit_root, commit_rel)`` for an artifact log."""
    log_abs = ctx.records_root / "meta" / f"{artifact_id}.jsonl"
    log_rel_display = agent_schema.normalize_repo_path(log_abs, repo_root)
    try:
        rel_in_repo = log_abs.resolve().relative_to(repo_root.resolve()).as_posix()
        return log_abs, log_rel_display, repo_root, rel_in_repo
    except ValueError:
        # Records live outside repo_root (for example a companion/home backend).
        rel_in_records = (
            log_abs.resolve().relative_to(ctx.records_root.resolve()).as_posix()
        )
        return log_abs, log_rel_display, ctx.records_root, rel_in_records


def _maybe_commit_log(
    *,
    artifact_id: str,
    qid: str,
    verb: str,
    args: argparse.Namespace,
    ctx: meta_cli.MetaContext,
    repo_root: Path,
    out_ctx: OutputContext,
) -> Tuple[str, git_commit_helper.CommitOutcome]:
    """Run path-scoped ``offer_commit`` on ONLY the artifact metadata log."""
    _log_abs, log_rel_display, commit_root, commit_rel = _log_paths_for_artifact(
        artifact_id, ctx, repo_root
    )
    want_commit = bool(getattr(args, "commit", False))
    want_no_commit = bool(getattr(args, "no_commit", False))

    if out_ctx.is_agent or out_ctx.is_json:
        no_commit = not want_commit
        assume_yes = want_commit
        interactive = False
    else:
        no_commit = want_no_commit
        assume_yes = want_commit
        interactive = term_mod.is_interactive()

    outcome = git_commit_helper.offer_commit(
        commit_root,
        [commit_rel],
        message=f"chore(oq): {verb} {qid} on {artifact_id}",
        assume_yes=assume_yes,
        no_commit=no_commit,
        interactive=interactive,
        on_unrelated_staged="scope",
    )
    return log_rel_display, outcome


def _emit_mutation_success(
    *,
    cmd: str,
    verb: str,
    op: str,
    artifact_id: str,
    qid: str,
    seq: Optional[int],
    log_rel: str,
    commit_outcome: git_commit_helper.CommitOutcome,
    out_ctx: OutputContext,
    repo_root: Path,
    extra: Optional[Dict[str, Any]] = None,
) -> int:
    committed = commit_outcome.status == git_commit_helper.STATUS_COMMITTED
    norm_log = agent_schema.normalize_repo_path(log_rel, repo_root)
    if out_ctx.is_agent:
        rec: Dict[str, Any] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": cmd,
            "outcome": "ok",
            "exit": 0,
            "verified": True,
            "complete": True,
            "applied": True,
            "artifact_id": artifact_id,
            "qid": qid,
            "op": op,
            "seq": seq,
            "path": norm_log,
            "committed": committed,
            "commit": commit_outcome.commit,
            "commit_status": commit_outcome.status,
            "next": f"aw oq show {artifact_id} {qid}",
        }
        if extra:
            rec.update(extra)
        _write_agent_record(rec, out_ctx, repo_root)
        return 0

    if out_ctx.is_json:
        env: Dict[str, Any] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "command": cmd,
            "status": "ok",
            "exit_code": 0,
            "applied": True,
            "artifact_id": artifact_id,
            "qid": qid,
            "op": op,
            "seq": seq,
            "path": norm_log,
            "committed": committed,
            "commit": commit_outcome.commit,
            "commit_status": commit_outcome.status,
        }
        if extra:
            env.update(extra)
        _write_json_envelope(env, out_ctx, repo_root)
        return 0

    seq_suffix = f" (seq {seq})" if seq is not None else ""
    out_ctx.stdout.write(
        f"Recorded {op} for {qid} on {artifact_id}{seq_suffix} in {norm_log}.\n"
    )
    if committed and commit_outcome.commit:
        out_ctx.stdout.write(f"Committed {norm_log} as {commit_outcome.commit}.\n")
    elif commit_outcome.status == git_commit_helper.STATUS_ERROR:
        out_ctx.stderr.write(f"warning: commit skipped: {commit_outcome.message}\n")
        out_ctx.stderr.flush()
    out_ctx.stdout.flush()
    return 0


def _split_error_violations(exc: Exception) -> Tuple[str, List[str]]:
    msg = str(exc)
    if ": " in msg and "; " in msg:
        prefix, _, rest = msg.partition(": ")
        parts = [p.strip() for p in rest.split("; ") if p.strip()]
        if len(parts) > 1:
            return prefix, parts
    return msg, []


def _extract_field_from_violation(violation: str) -> str:
    m = _FIELD_TOKEN_RE.match(violation.strip())
    if m:
        return m.group(1)
    return "payload"


def _extract_qid_from_text(text: str) -> str:
    m = _QID_IN_TEXT_RE.search(text)
    if m:
        return m.group(1) or m.group(2) or "<unknown>"
    return "<unknown>"


# --------------------------------------------------------------------------------------
# E-02: aw oq add & aw oq revise
# --------------------------------------------------------------------------------------


def run_add(
    args: argparse.Namespace,
    term: Optional[term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    """Execute ``aw oq add <artifact-id> --from-json <file|->``."""
    del term
    cmd = "oq add"
    out_ctx = _resolve_output_context(args, context)
    repo_root, ctx, err_rc = _ensure_project_context(cmd, args, out_ctx)
    if err_rc is not None or repo_root is None or ctx is None:
        return err_rc if err_rc is not None else 2

    artifact_id, state, art_rc = _resolve_artifact_state(
        cmd, str(args.artifact_id), ctx, repo_root, out_ctx
    )
    if art_rc is not None or artifact_id is None or state is None:
        return art_rc if art_rc is not None else 2

    mut_rc = _check_mutable_artifact(cmd, artifact_id, state, repo_root, out_ctx)
    if mut_rc is not None:
        return mut_rc

    payload, load_rc = _load_json_payload(cmd, str(args.from_json), repo_root, out_ctx)
    if load_rc is not None or payload is None:
        return load_rc if load_rc is not None else 2

    # Populate qid / artifact_id / set_id when absent (never fabricating schema).
    explicit_qid = getattr(args, "qid", None)
    if explicit_qid is not None:
        payload["qid"] = explicit_qid
    elif "qid" not in payload or payload["qid"] is None:
        payload["qid"] = open_questions.next_qid(
            repo_root, artifact_id, project_context=ctx
        )
    if "artifact_id" not in payload or payload["artifact_id"] is None:
        payload["artifact_id"] = artifact_id
    if "set_id" not in payload or payload["set_id"] is None:
        payload["set_id"] = state.set_id or ""

    verdict = question_schema.validate_question_v2(payload, scope="artifact")
    if not verdict.ok or verdict.clean is None:
        return _emit_cannot_run(
            cmd,
            "invalid aw.question/v2 payload",
            out_ctx,
            repo_root=repo_root,
            violations=verdict.violations,
        )

    clean = verdict.clean
    if clean["artifact_id"] != artifact_id:
        return _emit_cannot_run(
            cmd,
            f"question artifact_id {clean['artifact_id']!r} does not match "
            f"target artifact_id {artifact_id!r}",
            out_ctx,
            repo_root=repo_root,
        )

    qid = str(clean["qid"])
    existing = open_questions.load_question_record(
        repo_root, artifact_id, qid, project_context=ctx
    )
    if existing is not None:
        return _emit_cannot_run(
            cmd,
            f"duplicate qid {qid!r} on artifact {artifact_id!r} "
            f"(already {existing.state['status']!r})",
            out_ctx,
            repo_root=repo_root,
        )

    src_hint = (
        "-"
        if str(args.from_json) == "-"
        else agent_schema.normalize_repo_path(str(args.from_json), repo_root)
    )
    preview_box = (
        question_render.render_question_box(
            clean, position=1, total=1, stream=out_ctx.stdout
        )
        if out_ctx.is_human and not bool(getattr(args, "yes", False))
        else None
    )
    conf_rc = _confirm_mutation(
        cmd,
        f"Add open question {qid} to {artifact_id}?",
        assume_yes=bool(getattr(args, "yes", False)),
        out_ctx=out_ctx,
        repo_root=repo_root,
        next_with_yes=f"aw oq add {artifact_id} --from-json {src_hint} --yes",
        preview_box=preview_box,
    )
    if conf_rc is not None:
        return conf_rc

    try:
        append_res = open_questions.add_question(
            repo_root,
            artifact_id,
            clean,
            actor={"tool": "aw oq add"},
            project_context=ctx,
        )
    except (ValueError, RuntimeError, OSError) as exc:
        err_msg, err_viols = _split_error_violations(exc)
        return _emit_cannot_run(
            cmd,
            err_msg,
            out_ctx,
            repo_root=repo_root,
            violations=err_viols,
        )

    log_rel, commit_outcome = _maybe_commit_log(
        artifact_id=artifact_id,
        qid=qid,
        verb="add",
        args=args,
        ctx=ctx,
        repo_root=repo_root,
        out_ctx=out_ctx,
    )
    return _emit_mutation_success(
        cmd=cmd,
        verb="add",
        op="oq_open",
        artifact_id=artifact_id,
        qid=qid,
        seq=append_res.get("seq"),
        log_rel=log_rel,
        commit_outcome=commit_outcome,
        out_ctx=out_ctx,
        repo_root=repo_root,
    )


def run_revise(
    args: argparse.Namespace,
    term: Optional[term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    """Execute ``aw oq revise <artifact-id> <qid> --from-json <file|->``."""
    del term
    cmd = "oq revise"
    out_ctx = _resolve_output_context(args, context)
    repo_root, ctx, err_rc = _ensure_project_context(cmd, args, out_ctx)
    if err_rc is not None or repo_root is None or ctx is None:
        return err_rc if err_rc is not None else 2

    artifact_id, state, art_rc = _resolve_artifact_state(
        cmd, str(args.artifact_id), ctx, repo_root, out_ctx
    )
    if art_rc is not None or artifact_id is None or state is None:
        return art_rc if art_rc is not None else 2

    mut_rc = _check_mutable_artifact(cmd, artifact_id, state, repo_root, out_ctx)
    if mut_rc is not None:
        return mut_rc

    qid = str(args.qid)
    existing = open_questions.load_question_record(
        repo_root, artifact_id, qid, project_context=ctx
    )
    if existing is None:
        return _emit_cannot_run(
            cmd,
            f"unknown qid {qid!r} on artifact {artifact_id!r}",
            out_ctx,
            repo_root=repo_root,
            next_cmd=f"aw oq show {artifact_id} --all",
        )
    if existing.state.get("status") != "open":
        return _emit_cannot_run(
            cmd,
            f"cannot revise non-open qid {qid!r} (status={existing.state.get('status')!r})",
            out_ctx,
            repo_root=repo_root,
        )

    payload, load_rc = _load_json_payload(cmd, str(args.from_json), repo_root, out_ctx)
    if load_rc is not None or payload is None:
        return load_rc if load_rc is not None else 2

    if "qid" not in payload or payload["qid"] is None:
        payload["qid"] = qid
    if "artifact_id" not in payload or payload["artifact_id"] is None:
        payload["artifact_id"] = artifact_id
    if "set_id" not in payload or payload["set_id"] is None:
        payload["set_id"] = state.set_id or ""

    verdict = question_schema.validate_question_v2(payload, scope="artifact")
    if not verdict.ok or verdict.clean is None:
        return _emit_cannot_run(
            cmd,
            "invalid aw.question/v2 payload",
            out_ctx,
            repo_root=repo_root,
            violations=verdict.violations,
        )

    clean = verdict.clean
    if clean["qid"] != qid:
        return _emit_cannot_run(
            cmd,
            f"revised payload qid {clean['qid']!r} does not match target qid {qid!r}",
            out_ctx,
            repo_root=repo_root,
        )
    if clean["artifact_id"] != artifact_id:
        return _emit_cannot_run(
            cmd,
            f"revised payload artifact_id {clean['artifact_id']!r} does not match "
            f"target artifact_id {artifact_id!r}",
            out_ctx,
            repo_root=repo_root,
        )

    bcr = getattr(args, "blocking_change_reason", None)
    if bool(existing.state.get("blocking")) and not bool(clean.get("blocking")):
        if not isinstance(bcr, str) or not bcr.strip():
            return _emit_cannot_run(
                cmd,
                f"changing blocking from true to false for {qid!r} requires "
                "a non-empty --blocking-change-reason",
                out_ctx,
                repo_root=repo_root,
            )

    src_hint = (
        "-"
        if str(args.from_json) == "-"
        else agent_schema.normalize_repo_path(str(args.from_json), repo_root)
    )
    preview_box = (
        question_render.render_question_box(
            clean, position=1, total=1, stream=out_ctx.stdout
        )
        if out_ctx.is_human and not bool(getattr(args, "yes", False))
        else None
    )
    conf_rc = _confirm_mutation(
        cmd,
        f"Revise open question {qid} on {artifact_id}?",
        assume_yes=bool(getattr(args, "yes", False)),
        out_ctx=out_ctx,
        repo_root=repo_root,
        next_with_yes=f"aw oq revise {artifact_id} {qid} --from-json {src_hint} --yes",
        preview_box=preview_box,
    )
    if conf_rc is not None:
        return conf_rc

    try:
        append_res = open_questions.revise_question(
            repo_root,
            artifact_id,
            qid,
            clean,
            actor={"tool": "aw oq revise"},
            blocking_change_reason=bcr,
            project_context=ctx,
        )
    except (ValueError, RuntimeError, OSError) as exc:
        err_msg, err_viols = _split_error_violations(exc)
        return _emit_cannot_run(
            cmd,
            err_msg,
            out_ctx,
            repo_root=repo_root,
            violations=err_viols,
        )

    log_rel, commit_outcome = _maybe_commit_log(
        artifact_id=artifact_id,
        qid=qid,
        verb="revise",
        args=args,
        ctx=ctx,
        repo_root=repo_root,
        out_ctx=out_ctx,
    )
    return _emit_mutation_success(
        cmd=cmd,
        verb="revise",
        op="oq_revise",
        artifact_id=artifact_id,
        qid=qid,
        seq=append_res.get("seq"),
        log_rel=log_rel,
        commit_outcome=commit_outcome,
        out_ctx=out_ctx,
        repo_root=repo_root,
        extra={"previous_seq": int(existing.state["active_seq"])},
    )


# --------------------------------------------------------------------------------------
# E-03: aw oq resolve & aw oq defer
# --------------------------------------------------------------------------------------


def run_resolve(
    args: argparse.Namespace,
    term: Optional[term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    """Execute ``aw oq resolve <artifact-id> <qid> --answer <text>``."""
    del term
    cmd = "oq resolve"
    out_ctx = _resolve_output_context(args, context)
    repo_root, ctx, err_rc = _ensure_project_context(cmd, args, out_ctx)
    if err_rc is not None or repo_root is None or ctx is None:
        return err_rc if err_rc is not None else 2

    artifact_id, state, art_rc = _resolve_artifact_state(
        cmd, str(args.artifact_id), ctx, repo_root, out_ctx
    )
    if art_rc is not None or artifact_id is None or state is None:
        return art_rc if art_rc is not None else 2

    mut_rc = _check_mutable_artifact(cmd, artifact_id, state, repo_root, out_ctx)
    if mut_rc is not None:
        return mut_rc

    qid = str(args.qid)
    existing = open_questions.load_question_record(
        repo_root, artifact_id, qid, project_context=ctx
    )
    if existing is None:
        return _emit_cannot_run(
            cmd,
            f"unknown qid {qid!r} on artifact {artifact_id!r}",
            out_ctx,
            repo_root=repo_root,
            next_cmd=f"aw oq show {artifact_id} --all",
        )
    if existing.state.get("status") == "resolved":
        return _emit_cannot_run(
            cmd,
            f"qid {qid!r} on artifact {artifact_id!r} is already resolved",
            out_ctx,
            repo_root=repo_root,
        )

    resolved_by = str(getattr(args, "resolved_by", "user") or "user")
    resolution_source = str(getattr(args, "resolution_source", "cli") or "cli")
    raw_reason = getattr(args, "reason", None)
    eff_reason = raw_reason if raw_reason is not None else ""
    if resolved_by == "user" and not eff_reason.strip():
        eff_reason = question_schema.NO_REASON_GIVEN

    # Pre-validate before confirmation so bad inputs never prompt.
    preview_res: Dict[str, Any] = {
        "status": "resolved",
        "answer": args.answer,
        "reason": eff_reason,
        "resolved_by": resolved_by,
        "resolution_source": resolution_source,
        "resolved_at": datetime.now(timezone.utc).isoformat(),
    }
    res_verdict = question_schema.validate_resolution_v2(preview_res)
    if not res_verdict.ok or res_verdict.clean is None:
        return _emit_cannot_run(
            cmd,
            "invalid oq_resolve resolution payload",
            out_ctx,
            repo_root=repo_root,
            violations=res_verdict.violations,
        )

    conf_rc = _confirm_mutation(
        cmd,
        f"Resolve {qid} on {artifact_id} (by {resolved_by})?",
        assume_yes=bool(getattr(args, "yes", False)),
        out_ctx=out_ctx,
        repo_root=repo_root,
        next_with_yes=f"aw oq resolve {artifact_id} {qid} --answer ... --yes",
    )
    if conf_rc is not None:
        return conf_rc

    try:
        append_res = open_questions.resolve_question(
            repo_root,
            artifact_id,
            qid,
            answer=str(args.answer),
            reason=str(raw_reason or ""),
            resolved_by=resolved_by,
            resolution_source=resolution_source,
            actor={"tool": "aw oq resolve"},
            project_context=ctx,
        )
    except (ValueError, RuntimeError, OSError) as exc:
        err_msg, err_viols = _split_error_violations(exc)
        return _emit_cannot_run(
            cmd,
            err_msg,
            out_ctx,
            repo_root=repo_root,
            violations=err_viols,
        )

    log_rel, commit_outcome = _maybe_commit_log(
        artifact_id=artifact_id,
        qid=qid,
        verb="resolve",
        args=args,
        ctx=ctx,
        repo_root=repo_root,
        out_ctx=out_ctx,
    )
    return _emit_mutation_success(
        cmd=cmd,
        verb="resolve",
        op="oq_resolve",
        artifact_id=artifact_id,
        qid=qid,
        seq=append_res.get("seq"),
        log_rel=log_rel,
        commit_outcome=commit_outcome,
        out_ctx=out_ctx,
        repo_root=repo_root,
        extra={
            "resolved_by": resolved_by,
            "resolution_source": resolution_source,
            "reason": res_verdict.clean["reason"],
        },
    )


def _validate_defer_carriers(
    *,
    carrier: Optional[Sequence[str]],
    carrier_evidence: Optional[str],
    carrier_declined: Optional[str],
) -> List[str]:
    violations: List[str] = []
    if carrier is not None:
        for idx, cid in enumerate(carrier):
            if not isinstance(cid, str) or not artifact_core.is_valid_artifact_id(cid):
                violations.append(
                    f"carrier[{idx}] {cid!r} is not a valid canonical artifact ID"
                )
    if carrier_evidence is not None:
        question_schema._validate_carrier_evidence(carrier_evidence, violations)
    if carrier_declined is not None:
        question_schema._clean_text_field(
            carrier_declined,
            "carrier_declined",
            violations,
            max_length=question_schema.MAX_CARRIER_DECLINED_LENGTH,
        )
    return violations


def run_defer(
    args: argparse.Namespace,
    term: Optional[term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    """Execute ``aw oq defer <artifact-id> <qid> --trigger <text>``."""
    del term
    cmd = "oq defer"
    out_ctx = _resolve_output_context(args, context)
    repo_root, ctx, err_rc = _ensure_project_context(cmd, args, out_ctx)
    if err_rc is not None or repo_root is None or ctx is None:
        return err_rc if err_rc is not None else 2

    artifact_id, state, art_rc = _resolve_artifact_state(
        cmd, str(args.artifact_id), ctx, repo_root, out_ctx
    )
    if art_rc is not None or artifact_id is None or state is None:
        return art_rc if art_rc is not None else 2

    mut_rc = _check_mutable_artifact(cmd, artifact_id, state, repo_root, out_ctx)
    if mut_rc is not None:
        return mut_rc

    qid = str(args.qid)
    existing = open_questions.load_question_record(
        repo_root, artifact_id, qid, project_context=ctx
    )
    if existing is None:
        return _emit_cannot_run(
            cmd,
            f"unknown qid {qid!r} on artifact {artifact_id!r}",
            out_ctx,
            repo_root=repo_root,
            next_cmd=f"aw oq show {artifact_id} --all",
        )
    if existing.state.get("status") != "open":
        return _emit_cannot_run(
            cmd,
            f"cannot defer non-open qid {qid!r} (status={existing.state.get('status')!r})",
            out_ctx,
            repo_root=repo_root,
        )
    if bool(existing.state.get("blocking")):
        return _emit_cannot_run(
            cmd,
            f"cannot defer blocking question {qid!r} on artifact {artifact_id!r}",
            out_ctx,
            repo_root=repo_root,
            next_cmd=f"aw oq resolve {artifact_id} {qid} --answer ... --yes",
        )

    res_verdict = question_schema.validate_resolution_v2(
        {"status": "deferred", "defer_trigger": args.trigger}
    )
    carrier_viols = _validate_defer_carriers(
        carrier=args.carrier,
        carrier_evidence=args.carrier_evidence,
        carrier_declined=args.carrier_declined,
    )
    all_viols = list(res_verdict.violations) + carrier_viols
    if all_viols or not res_verdict.ok:
        return _emit_cannot_run(
            cmd,
            "invalid oq_defer payload",
            out_ctx,
            repo_root=repo_root,
            violations=all_viols,
        )

    conf_rc = _confirm_mutation(
        cmd,
        f"Defer non-blocking question {qid} on {artifact_id}?",
        assume_yes=bool(getattr(args, "yes", False)),
        out_ctx=out_ctx,
        repo_root=repo_root,
        next_with_yes=f"aw oq defer {artifact_id} {qid} --trigger ... --yes",
    )
    if conf_rc is not None:
        return conf_rc

    try:
        append_res = open_questions.defer_question(
            repo_root,
            artifact_id,
            qid,
            trigger=str(args.trigger),
            carrier=args.carrier,
            carrier_evidence=args.carrier_evidence,
            carrier_declined=args.carrier_declined,
            actor={"tool": "aw oq defer"},
            project_context=ctx,
        )
    except (ValueError, RuntimeError, OSError) as exc:
        err_msg, err_viols = _split_error_violations(exc)
        return _emit_cannot_run(
            cmd,
            err_msg,
            out_ctx,
            repo_root=repo_root,
            violations=err_viols,
        )

    log_rel, commit_outcome = _maybe_commit_log(
        artifact_id=artifact_id,
        qid=qid,
        verb="defer",
        args=args,
        ctx=ctx,
        repo_root=repo_root,
        out_ctx=out_ctx,
    )
    extra: Dict[str, Any] = {"defer_trigger": str(args.trigger).strip()}
    if args.carrier is not None:
        extra["carrier"] = list(args.carrier)
    if args.carrier_evidence is not None:
        extra["carrier_evidence"] = args.carrier_evidence
    if args.carrier_declined is not None:
        extra["carrier_declined"] = args.carrier_declined
    return _emit_mutation_success(
        cmd=cmd,
        verb="defer",
        op="oq_defer",
        artifact_id=artifact_id,
        qid=qid,
        seq=append_res.get("seq"),
        log_rel=log_rel,
        commit_outcome=commit_outcome,
        out_ctx=out_ctx,
        repo_root=repo_root,
        extra=extra,
    )


# --------------------------------------------------------------------------------------
# E-04: aw oq list, aw oq show, and aw oq check
# --------------------------------------------------------------------------------------


def _sanitize_summary(value: Any) -> str:
    stripped = term_mod.strip_ansi("" if value is None else str(value))
    return attention_contract.neutralize_control_characters(stripped)


def _format_list_table(rows: Sequence[Mapping[str, Any]]) -> str:
    headers = ("ID", "QID", "Status", "Blocking", "Format", "Summary")
    rendered_rows: List[Tuple[str, ...]] = []
    for row in rows:
        rendered_rows.append(
            (
                str(row.get("artifact_id") or ""),
                str(row.get("qid") or ""),
                str(row.get("status") or ""),
                "yes" if row.get("blocking") else "no",
                str(row.get("format") or ""),
                _sanitize_summary(row.get("summary")),
            )
        )
    widths = [term_mod.visible_width(h) for h in headers]
    for r in rendered_rows:
        for i, cell in enumerate(r):
            w = term_mod.visible_width(cell)
            if w > widths[i]:
                widths[i] = w

    def _fmt_row(cells: Sequence[str]) -> str:
        padded = [
            term_mod.pad_visible(c, widths[i]) if i < len(cells) - 1 else c
            for i, c in enumerate(cells)
        ]
        return "  ".join(padded).rstrip()

    lines = [
        _fmt_row(headers),
        "  ".join("-" * w for w in widths),
    ]
    for r in rendered_rows:
        lines.append(_fmt_row(r))
    return "\n".join(lines) + "\n"


def run_list(
    args: argparse.Namespace,
    term: Optional[term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    """Execute ``aw oq list`` from the SQLite ``open_questions`` table (no Markdown reads)."""
    del term
    cmd = "oq list"
    out_ctx = _resolve_output_context(args, context)
    repo_root, ctx, err_rc = _ensure_project_context(cmd, args, out_ctx)
    if err_rc is not None or repo_root is None or ctx is None:
        return err_rc if err_rc is not None else 2

    raw_id_filter = getattr(args, "artifact_id", None)
    id_filter: Optional[str] = None
    if raw_id_filter is not None:
        id_filter = artifact_core.normalize_artifact_id_lookup(
            str(raw_id_filter)
        ) or str(raw_id_filter)

    rows = artifact_meta.open_question_rows(
        status=str(getattr(args, "status", "open") or "open"),
        blocking=True if getattr(args, "blocking", False) else None,
        set_id=getattr(args, "set_id", None),
        artifact_id=id_filter,
        fmt=str(getattr(args, "oq_format", "all") or "all"),
        project_context=ctx,
    )

    clean_rows: List[Dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["source_path"] = agent_schema.normalize_repo_path(
            str(item.get("source_path") or ""), repo_root
        )
        item["summary"] = _sanitize_summary(item.get("summary"))
        clean_rows.append(item)

    if out_ctx.is_agent:
        for item in clean_rows:
            rec: Dict[str, Any] = {
                "schema": agent_schema.SCHEMA_VERSION,
                "kind": "item",
                "cmd": cmd,
                **item,
            }
            _write_agent_record(rec, out_ctx, repo_root)
        terminal: Dict[str, Any] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": cmd,
            "outcome": "clean",
            "exit": 0,
            "verified": True,
            "complete": True,
            "count": len(clean_rows),
            "findings": 0,
            "next": None,
        }
        _write_agent_record(terminal, out_ctx, repo_root)
        return 0

    if out_ctx.is_json:
        _write_json_envelope(
            {
                "schema": agent_schema.SCHEMA_VERSION,
                "command": cmd,
                "status": "clean",
                "exit_code": 0,
                "count": len(clean_rows),
                "questions": clean_rows,
            },
            out_ctx,
            repo_root,
        )
        return 0

    if not clean_rows:
        out_ctx.stdout.write("No matching open questions.\n")
        out_ctx.stdout.flush()
        return 0

    out_ctx.stdout.write(_format_list_table(clean_rows))
    out_ctx.stdout.flush()
    return 0


def _load_legacy_owners_for_artifact(
    source_path: str, repo_root: Path
) -> Dict[str, str]:
    """Read legacy Markdown open questions once to extract ``owner`` per ``qid``."""
    if not source_path:
        return {}
    candidate = Path(source_path)
    if not candidate.is_absolute():
        candidate = repo_root / source_path
    try:
        text = candidate.read_text(encoding="utf-8")
    except OSError:
        return {}
    owners: Dict[str, str] = {}
    for entry in open_questions.parse_legacy_open_questions(text):
        qid = str(entry.get("qid") or "")
        if qid:
            owners[qid] = str(entry.get("owner") or "")
    return owners


def run_show(
    args: argparse.Namespace,
    term: Optional[term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    """Execute ``aw oq show <artifact-id> [<qid>] [--all]``."""
    del term
    cmd = "oq show"
    out_ctx = _resolve_output_context(args, context)
    repo_root, ctx, err_rc = _ensure_project_context(cmd, args, out_ctx)
    if err_rc is not None or repo_root is None or ctx is None:
        return err_rc if err_rc is not None else 2

    artifact_id, _state, art_rc = _resolve_artifact_state(
        cmd, str(args.artifact_id), ctx, repo_root, out_ctx
    )
    if art_rc is not None or artifact_id is None:
        return art_rc if art_rc is not None else 2

    explicit_qid = getattr(args, "qid", None)
    show_all = bool(getattr(args, "show_all", False))
    status_filter = "all" if (explicit_qid or show_all) else "open"

    rows = artifact_meta.open_question_rows(
        artifact_id=artifact_id,
        status=status_filter,
        fmt="all",
        project_context=ctx,
    )
    if explicit_qid is not None:
        rows = [r for r in rows if r.get("qid") == explicit_qid]
        if not rows:
            return _emit_cannot_run(
                cmd,
                f"question {explicit_qid!r} not found on artifact {artifact_id!r}",
                out_ctx,
                repo_root=repo_root,
                next_cmd=f"aw oq show {artifact_id} --all",
            )

    legacy_owner_cache: Dict[str, Dict[str, str]] = {}
    items: List[Dict[str, Any]] = []
    for row in rows:
        fmt = str(row.get("format") or "")
        qid = str(row.get("qid") or "")
        norm_source = agent_schema.normalize_repo_path(
            str(row.get("source_path") or ""), repo_root
        )
        if fmt == "v2":
            rec = open_questions.load_question_record(
                repo_root, artifact_id, qid, project_context=ctx
            )
            payload = (
                rec.question
                if rec is not None
                else open_questions.load_question(
                    repo_root, artifact_id, qid, project_context=ctx
                )
            )
            items.append(
                {
                    "artifact_id": artifact_id,
                    "qid": qid,
                    "set_id": str(row.get("set_id") or ""),
                    "format": "v2",
                    "status": str(row.get("status") or ""),
                    "blocking": bool(row.get("blocking")),
                    "source_path": norm_source,
                    "source_seq": row.get("source_seq"),
                    "question": payload,
                    "resolution": rec.resolution if rec is not None else None,
                }
            )
        else:
            raw_source = str(row.get("source_path") or "")
            if raw_source not in legacy_owner_cache:
                legacy_owner_cache[raw_source] = _load_legacy_owners_for_artifact(
                    raw_source, repo_root
                )
            owner = legacy_owner_cache[raw_source].get(qid, "")
            items.append(
                {
                    "artifact_id": artifact_id,
                    "qid": qid,
                    "set_id": str(row.get("set_id") or ""),
                    "format": "legacy",
                    "status": str(row.get("status") or ""),
                    "blocking": bool(row.get("blocking")),
                    "owner": _sanitize_summary(owner),
                    "summary": _sanitize_summary(row.get("summary")),
                    "source_path": norm_source,
                }
            )

    if out_ctx.is_agent:
        for item in items:
            rec_item: Dict[str, Any] = {
                "schema": agent_schema.SCHEMA_VERSION,
                "kind": "item",
                "cmd": cmd,
                **item,
            }
            _write_agent_record(rec_item, out_ctx, repo_root)
        terminal: Dict[str, Any] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": cmd,
            "outcome": "clean",
            "exit": 0,
            "verified": True,
            "complete": True,
            "artifact_id": artifact_id,
            "count": len(items),
            "findings": 0,
            "next": None,
        }
        _write_agent_record(terminal, out_ctx, repo_root)
        return 0

    if out_ctx.is_json:
        _write_json_envelope(
            {
                "schema": agent_schema.SCHEMA_VERSION,
                "command": cmd,
                "status": "clean",
                "exit_code": 0,
                "artifact_id": artifact_id,
                "count": len(items),
                "questions": items,
            },
            out_ctx,
            repo_root,
        )
        return 0

    if not items:
        label = "questions" if show_all else "open questions"
        out_ctx.stdout.write(f"No {label} for {artifact_id}.\n")
        out_ctx.stdout.flush()
        return 0

    total = len(items)
    for idx, item in enumerate(items, 1):
        if idx > 1:
            out_ctx.stdout.write("\n")
        if item["format"] == "v2" and isinstance(item.get("question"), Mapping):
            box = question_render.render_question_box(
                item["question"],
                position=idx,
                total=total,
                stream=out_ctx.stdout,
            )
            out_ctx.stdout.write(box + "\n")
            res = item.get("resolution")
            if isinstance(res, Mapping):
                res_status = _sanitize_summary(res.get("status"))
                if res_status == "resolved":
                    out_ctx.stdout.write(
                        f"Status: {res_status} | By: {_sanitize_summary(res.get('resolved_by'))} "
                        f"({_sanitize_summary(res.get('resolution_source'))})\n"
                    )
                    out_ctx.stdout.write(
                        f"Answer: {_sanitize_summary(res.get('answer'))}\n"
                    )
                    out_ctx.stdout.write(
                        f"Reason: {_sanitize_summary(res.get('reason'))}\n"
                    )
                elif res_status == "deferred":
                    out_ctx.stdout.write(f"Status: {res_status}\n")
                    out_ctx.stdout.write(
                        f"Trigger: {_sanitize_summary(res.get('defer_trigger'))}\n"
                    )
        else:
            out_ctx.stdout.write(f"Question {idx} of {total} (legacy)\n")
            out_ctx.stdout.write(f"QID: {item['qid']}\n")
            out_ctx.stdout.write(f"Status: {item['status']}\n")
            out_ctx.stdout.write(f"Blocking: {'yes' if item['blocking'] else 'no'}\n")
            out_ctx.stdout.write(f"Owner: {item.get('owner') or '(none)'}\n")
            out_ctx.stdout.write(f"Summary: {item.get('summary') or ''}\n")
            out_ctx.stdout.write(f"Source: {item.get('source_path') or ''}\n")
    out_ctx.stdout.flush()
    return 0


def _inspect_invalid_log_violations(
    state: artifact_meta.State,
    ctx: meta_cli.MetaContext,
    repo_root: Path,
) -> List[Dict[str, str]]:
    """Extract granular ``(artifact_id, qid, field, detail, location)`` violations from an invalid log."""
    aid = state.id6
    log_abs = ctx.records_root / "meta" / f"{aid}.jsonl"
    log_rel = agent_schema.normalize_repo_path(log_abs, repo_root)
    violations: List[Dict[str, str]] = []

    if log_abs.is_file():
        try:
            raw_lines = log_abs.read_text(encoding="utf-8").splitlines()
        except OSError:
            raw_lines = []
        for lineno, raw_line in enumerate(raw_lines, 1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                ev = json.loads(stripped)
            except json.JSONDecodeError as exc:
                violations.append(
                    {
                        "artifact_id": aid,
                        "qid": "<unknown>",
                        "field": "json",
                        "rule": "oq.invalid-log",
                        "location": log_rel,
                        "detail": f"line {lineno}: invalid JSON ({exc.msg})",
                    }
                )
                continue
            if not isinstance(ev, dict):
                continue
            op = ev.get("op")
            if op not in artifact_meta.OQ_OPS:
                continue
            raw_q = ev.get("question")
            raw_res = ev.get("resolution")
            ev_qid = str(
                ev.get("qid")
                or (raw_q.get("qid") if isinstance(raw_q, dict) else None)
                or "<unknown>"
            )
            if op in ("oq_open", "oq_revise"):
                if not isinstance(raw_q, dict):
                    violations.append(
                        {
                            "artifact_id": aid,
                            "qid": ev_qid,
                            "field": "question",
                            "rule": "oq.invalid-payload",
                            "location": log_rel,
                            "detail": f"{op} requires a 'question' object",
                        }
                    )
                else:
                    q_verdict = question_schema.validate_question_v2(
                        raw_q, scope="artifact"
                    )
                    for v in q_verdict.violations:
                        violations.append(
                            {
                                "artifact_id": aid,
                                "qid": ev_qid,
                                "field": _extract_field_from_violation(v),
                                "rule": "oq.invalid-payload",
                                "location": log_rel,
                                "detail": v,
                            }
                        )
            elif op in ("oq_resolve", "oq_defer"):
                if not isinstance(raw_res, dict):
                    violations.append(
                        {
                            "artifact_id": aid,
                            "qid": ev_qid,
                            "field": "resolution",
                            "rule": "oq.invalid-resolution",
                            "location": log_rel,
                            "detail": f"{op} requires a 'resolution' object",
                        }
                    )
                else:
                    r_verdict = question_schema.validate_resolution_v2(raw_res)
                    for v in r_verdict.violations:
                        violations.append(
                            {
                                "artifact_id": aid,
                                "qid": ev_qid,
                                "field": _extract_field_from_violation(v),
                                "rule": "oq.invalid-resolution",
                                "location": log_rel,
                                "detail": v,
                            }
                        )

    if not violations:
        defect_text = _sanitize_text_for_machine(
            str(state.defect or "invalid metadata log"), repo_root
        )
        violations.append(
            {
                "artifact_id": aid,
                "qid": _extract_qid_from_text(defect_text),
                "field": _extract_field_from_violation(defect_text),
                "rule": "oq.invalid-log",
                "location": log_rel,
                "detail": defect_text,
            }
        )
    return violations


def run_check(
    args: argparse.Namespace,
    term: Optional[term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    """Execute ``aw oq check [<artifact-id>]`` fail-closed across valid and invalid logs."""
    del term
    cmd = "oq check"
    out_ctx = _resolve_output_context(args, context)
    repo_root, ctx, err_rc = _ensure_project_context(cmd, args, out_ctx)
    if err_rc is not None or repo_root is None or ctx is None:
        return err_rc if err_rc is not None else 2

    target_id: Optional[str] = None
    raw_target = getattr(args, "artifact_id", None)
    if raw_target is not None:
        target_id, _state, art_rc = _resolve_artifact_state(
            cmd,
            str(raw_target),
            ctx,
            repo_root,
            out_ctx,
            allow_invalid=True,
        )
        if art_rc is not None or target_id is None:
            return art_rc if art_rc is not None else 2

    if target_id is not None:
        states = artifact_meta.query(
            id6=target_id, include_invalid=True, project_context=ctx
        )
    else:
        states = artifact_meta.query(include_invalid=True, project_context=ctx)

    violations: List[Dict[str, str]] = []
    invalid_ids: set[str] = set()
    for st in states:
        if st.valid == 0 or st.defect:
            invalid_ids.add(st.id6)
            violations.extend(_inspect_invalid_log_violations(st, ctx, repo_root))

    v2_rows = artifact_meta.open_question_rows(
        status="all",
        fmt="v2",
        artifact_id=target_id,
        project_context=ctx,
    )
    checked_questions = 0
    for row in v2_rows:
        aid = str(row.get("artifact_id") or "")
        qid = str(row.get("qid") or "")
        if aid in invalid_ids:
            continue
        checked_questions += 1
        log_rel = agent_schema.normalize_repo_path(
            str(row.get("source_path") or f".aw/records/meta/{aid}.jsonl"),
            repo_root,
        )
        rec = open_questions.load_question_record(
            repo_root, aid, qid, project_context=ctx
        )
        if rec is None:
            violations.append(
                {
                    "artifact_id": aid,
                    "qid": qid,
                    "field": "log",
                    "rule": "oq.missing-event",
                    "location": log_rel,
                    "detail": f"indexed v2 question {qid!r} missing from metadata log",
                }
            )
            continue
        q_verdict = question_schema.validate_question_v2(rec.question, scope="artifact")
        if not q_verdict.ok:
            for v in q_verdict.violations:
                violations.append(
                    {
                        "artifact_id": aid,
                        "qid": qid,
                        "field": _extract_field_from_violation(v),
                        "rule": "oq.invalid-payload",
                        "location": log_rel,
                        "detail": v,
                    }
                )
        if rec.resolution is not None:
            r_verdict = question_schema.validate_resolution_v2(rec.resolution)
            if not r_verdict.ok:
                for v in r_verdict.violations:
                    violations.append(
                        {
                            "artifact_id": aid,
                            "qid": qid,
                            "field": _extract_field_from_violation(v),
                            "rule": "oq.invalid-resolution",
                            "location": log_rel,
                            "detail": v,
                        }
                    )

    has_findings = len(violations) > 0
    exit_code = 1 if has_findings else 0
    outcome = "findings" if has_findings else "clean"

    if out_ctx.is_agent:
        rec_out: Dict[str, Any] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": cmd,
            "outcome": outcome,
            "exit": exit_code,
            "verified": True,
            "complete": True,
            "checked": len(states),
            "checked_questions": checked_questions,
            "findings": len(violations),
            "next": None,
        }
        if target_id is not None:
            rec_out["target"] = target_id
        if has_findings:
            rec_out["diagnostics"] = violations
        _write_agent_record(rec_out, out_ctx, repo_root)
        return exit_code

    if out_ctx.is_json:
        env_out: Dict[str, Any] = {
            "schema": agent_schema.SCHEMA_VERSION,
            "command": cmd,
            "status": outcome,
            "exit_code": exit_code,
            "checked_artifacts": len(states),
            "checked_questions": checked_questions,
            "findings": len(violations),
            "violations": violations,
        }
        if target_id is not None:
            env_out["target"] = target_id
        _write_json_envelope(env_out, out_ctx, repo_root)
        return exit_code

    if not has_findings:
        scope_label = (
            f"artifact {target_id}" if target_id else f"{len(states)} artifacts"
        )
        out_ctx.stdout.write(
            f"OK: {checked_questions} structured open question(s) checked across {scope_label}; 0 findings.\n"
        )
        out_ctx.stdout.flush()
        return 0

    out_ctx.stdout.write(f"FAIL: {len(violations)} open-question violation(s) found:\n")
    for v in violations:
        out_ctx.stdout.write(
            f"  - {v['artifact_id']} {v['qid']} [{v['field']}]: {v['detail']} ({v['location']})\n"
        )
    out_ctx.stdout.flush()
    return 1
