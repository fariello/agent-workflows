"""Run-family CLI handlers, split by DIRECTION across two nouns (runnamecollapse `74koy-sar61`).

awoptimize Order 04 (`28sux-wog38`) E-04, Order 07 (`85dir-qop38`) E-03.

`aw runs` READS (this module's inspection handlers):
  * `aw runs show <target>`          - inspect run status, steps, verifier decisions, and completion.
  * `aw runs status <target>`        - reconstructed run + step state from the ledger.
  * `aw runs next <target>`          - steps whose dependencies and gates are satisfied.
  * `aw runs resume <target>`        - resumable steps; refuses on interrupted side effects.
  * `aw runs evidence <target>`      - list and validate captured evidence envelopes and tool events.
  * `aw runs verify-ledger <target>` - verify SHA-256 hash chaining and evidence validity.
  * `aw runs decisions|questions <run-id>` - a Set run's durable projections.
  * `aw runs answer [<run-id>] [<qid>]`   - answer open questions for a live or finished run.
  * `aw runs [<target> ...]` / `aw runs list` - the driver-run viewer table (in `run_viewer`).

`aw run` WRITES (the ledger transaction handlers, also here):
  * `aw run start|record|cancel|finalize <target>`.

`next` and `resume` sound like actions but only reconstruct state and report, which is why they are
readers. `aw run` is NOT retired: it stays the writing/dispatch noun.

Contract:
  * Exit vocabulary: declared by the `EXIT_OK` through `EXIT_NOT_A_LEDGER` constants below,
    whose inline comments state each meaning; they are authoritative over any prose.
  * WRONG-FORMAT IS NOT CORRUPTION. A file that carries none of the ledger envelope fields gets a
    'not a run ledger file' verdict (`EXIT_NOT_A_LEDGER`), never a corruption verdict: reporting healthy driver
    event logs as corrupt accused good data of damage it did not have (`60wix-gik63`).
  * `--agent` and `--json` emit machine-readable output with NO ANSI; human mode is the default.
  * Under `--agent`, exit-0 and exit-1 answers are `aw.agent/v1` result records that keep the legacy
    payload keys and honor `--fields`, while `--json`, exit-3 answers, and non-2 refusals stay bare.
  * Read-only: the `aw runs` read leaves make no filesystem writes; the `aw run` writers append to
    the ledger, and `write_index` writes a rebuildable projection when called.
  * Redacts sensitive values in both human and machine outputs; `_print_human` serves as the human choke point.
"""

from __future__ import annotations

import argparse
import getpass
import json
from pathlib import Path
import re
import secrets
import shutil
import sys
import unicodedata
from typing import Any, Dict, List, Mapping, Optional, Union

from agent_workflows import (
    agent_schema,
    artifact_core,
    run_engine,
    run_freeze,
    run_ledger_schema,
    run_recovery,
    run_state,
)
from agent_workflows import run_evidence as evidence
from agent_workflows import run_ledger_store as store
from agent_workflows.project_context import resolve_verb_repo_root
from agent_workflows.runner_shared import path_is_within_analytics, state_root

# ---- exit-code table (awoptimize Order 07 E-03) --------------------------------------------------
# Single authority for this module's exit vocabulary. The module docstring deliberately points here
# rather than restating the table (P8; defect 86yux-woz79 showed re-transcription drifted and misassigned
# codes). When adding a code, add its inline comment here; do NOT re-transcribe the table into prose.
# Distinct nonzero codes let a caller/CI distinguish outcome classes. Kept small and consistent:
EXIT_OK: int = 0  # complete / success
EXIT_INCOMPLETE: int = 1  # run incomplete / unsatisfied predicates
EXIT_BLOCKED: int = (
    3  # blocked: unknown-outcome / retry budget exhausted / not runnable
)
EXIT_INVALID_EVIDENCE: int = 4  # captured evidence invalid / false-completion class
EXIT_CORRUPTED_LEDGER: int = 5  # hash chain / schema / torn-line corruption
EXIT_OPERATIONAL: int = (
    6  # operational failure (lock contention, illegal transition, unauthorized)
)
EXIT_INVALID_INVOCATION: int = 2  # bad invocation / missing ledger
EXIT_NOT_A_LEDGER: int = (
    7  # the target is healthy JSONL but is NOT a ledger (wrong format, NOT corruption)
)

# Workflow filename persisted beside ledger.jsonl on aw run init (38dog-moc70 E-02)
WORKFLOW_FILENAME: str = "workflow.json"


def _workflow_digest(workflow: Mapping[str, Any]) -> str:
    """Canonical SHA-256 digest of a workflow definition mapping."""
    return store.compute_record_hash(workflow)


def run_cli(args: argparse.Namespace) -> int:
    """Dispatch a run-family leaf from either noun. Returns the process exit code.

    runnamecollapse 74koy-sar61: the surface is split by DIRECTION, so this one dispatcher serves both
    parser groups and reads whichever dest was populated - `runs_command` for the nine read-only
    leaves under `aw runs`, `run_command` for the four writers under `aw run`.

    The `("list", "runs", "summary", "viewer")` viewer aliases that used to be handled here are GONE
    (E-04). Only `list` was ever a registered parser leaf; `summary` and `viewer` were unreachable
    dead branches. The viewer is now reached as bare `aw runs` or `aw runs list`, routed in `cli.py`,
    so exactly one code path renders that table.
    """
    sub = getattr(args, "runs_command", None) or getattr(args, "run_command", None)
    if sub == "init":
        return _run_init(args)
    if sub == "show":
        return _run_show(args)
    if sub == "evidence":
        return _run_evidence(args)
    if sub == "verify-ledger":
        return _run_verify_ledger(args)
    if sub == "start":
        return _run_start(args)
    if sub == "next":
        return _run_next(args)
    if sub == "record":
        return _run_record(args)
    if sub == "resume":
        return _run_resume(args)
    if sub == "cancel":
        return _run_cancel(args)
    if sub == "status":
        return _run_status(args)
    if sub == "finalize":
        return _run_finalize(args)
    if sub == "verify":
        return _run_verify(args)
    if sub == "decisions":
        return _run_decisions(args)
    if sub == "questions":
        return _run_questions(args)
    if sub == "answer":
        return _run_answer(args)
    _print_human(
        "usage: aw run {init|start|record|verify|cancel|finalize} <run-id-or-path> "
        "[--agent|--json] [--dir <dir>]\n"
        "       aw runs {show|status|next|resume|evidence|verify-ledger|decisions|questions|answer|list} "
        "<run-id-or-path> [--agent|--json] [--dir <dir>]"
    )
    return EXIT_INVALID_INVOCATION


def _projection_dir(args: argparse.Namespace):
    """Resolve the run-artifacts dir for a Set run's durable projections (read-only)."""
    from pathlib import Path

    from agent_workflows import set_records
    from agent_workflows.project_context import resolve_verb_repo_root

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    run_id = getattr(args, "target", None) or ""
    workflow = getattr(args, "workflow", None) or "exec-set"
    return set_records.run_artifacts_dir(Path(repo_root), workflow, run_id)


_PROJECTION_ID_SUFFIXES = (" (SUPERSEDED)", " [consultation_preferred]")


def _projection_entry_ids(text: str) -> List[str]:
    """Entry ids from a rendered projection's `## <id>` headings, render-time suffixes stripped."""
    ids: List[str] = []
    for line in text.splitlines():
        if not line.startswith("## "):
            continue
        entry = line[3:].strip()
        stripped = True
        while stripped:
            stripped = False
            for suffix in _PROJECTION_ID_SUFFIXES:
                if entry.endswith(suffix):
                    entry = entry[: -len(suffix)].rstrip()
                    stripped = True
        if entry:
            ids.append(entry)
    return ids


def _emit_projection(
    args: argparse.Namespace,
    kind: str,
    filename: str,
    label: str,
    empty_marker: str,
) -> int:
    """Shared body of `aw runs decisions|questions` (read-only). Exit 0 found / 1 empty / 2 missing.

    Human mode prints the projection markdown verbatim. Under `--agent`, emits an `aw.agent/v1`
    result record via `_emit_result`; `--json` emits the bare JSON object. Every path printed is
    repo-relative (`agent_schema.normalize_repo_path`).
    """
    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    path = _projection_dir(args) / filename
    rel_path = agent_schema.normalize_repo_path(path, repo_root)
    if not path.is_file():
        message = "no {0} projection found for this run ({1})".format(label, rel_path)
        if _machine(args):
            return _emit_error(
                args, message, 2, extra={"projection": kind, "path": rel_path}
            )
        _print_human(message)
        return 2
    text = path.read_text(encoding="utf-8")
    empty = empty_marker in text
    exit_code = 1 if empty else 0
    if _machine(args):
        _emit_result(
            args,
            {
                "ok": True,
                "projection": kind,
                "run_id": getattr(args, "target", None) or "",
                "path": rel_path,
                "empty": empty,
                "entry_ids": _projection_entry_ids(text),
                "content": text,
                "exit_code": exit_code,
            },
            exit_code,
        )
    else:
        _print_human(text, end="" if text.endswith("\n") else "\n")
    return exit_code


def _run_decisions(args: argparse.Namespace) -> int:
    """Print a Set run's recorded autonomous decisions (read-only). Exit 0 found / 1 none / 2 missing."""
    from agent_workflows import set_records

    return _emit_projection(
        args,
        "decisions",
        set_records.DECISIONS_FILE,
        "decisions",
        "_No autonomous decisions recorded._",
    )


def _resolve_runner_run_dir(run_id_or_path: str, repo_root: Path) -> Optional[Path]:
    """Resolve a run identifier or directory path to a runner run directory holding state.json."""
    from agent_workflows import runner_shared

    if not run_id_or_path:
        return None
    root = runner_shared.state_root(repo_root)
    cand = Path(run_id_or_path)
    if cand.is_dir() and (cand / "state.json").is_file():
        return cand.resolve()
    cand_under_repo = (repo_root / cand).resolve()
    if cand_under_repo.is_dir() and (cand_under_repo / "state.json").is_file():
        return cand_under_repo
    cand_under_root = (root / cand).resolve()
    if cand_under_root.is_dir() and (cand_under_root / "state.json").is_file():
        return cand_under_root
    cand_named = (root / run_id_or_path).resolve()
    if cand_named.is_dir() and (cand_named / "state.json").is_file():
        return cand_named
    return None


def _run_questions(args: argparse.Namespace) -> int:
    """Print a Set run or runner run's unresolved questions (read-only). Exit 0 open / 1 none / 2 missing."""
    from agent_workflows import set_records

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    target = getattr(args, "target", None)
    if target:
        runner_dir = _resolve_runner_run_dir(str(target), repo_root)
        if runner_dir is not None:
            proj_path = runner_dir / set_records.OPEN_QUESTIONS_FILE
            rel_path = agent_schema.normalize_repo_path(proj_path, repo_root)
            if not proj_path.is_file():
                empty_text = "_No unresolved questions._\n"
                if _machine(args):
                    _emit_machine(
                        args,
                        {
                            "ok": True,
                            "projection": "questions",
                            "run_id": str(target),
                            "path": rel_path,
                            "empty": True,
                            "entry_ids": [],
                            "content": empty_text,
                            "exit_code": 1,
                        },
                    )
                else:
                    _print_human(empty_text, end="")
                return 1

            text = proj_path.read_text(encoding="utf-8")
            empty = "_No unresolved questions._" in text
            exit_code = 1 if empty else 0
            if _machine(args):
                _emit_machine(
                    args,
                    {
                        "ok": True,
                        "projection": "questions",
                        "run_id": str(target),
                        "path": rel_path,
                        "empty": empty,
                        "entry_ids": _projection_entry_ids(text),
                        "content": text,
                        "exit_code": exit_code,
                    },
                )
            else:
                _print_human(text, end="" if text.endswith("\n") else "\n")
            return exit_code

    return _emit_projection(
        args,
        "questions",
        set_records.OPEN_QUESTIONS_FILE,
        "open-questions",
        "_No unresolved questions._",
    )


def _clean_worker_text(text: Any) -> str:
    """Sanitize worker-authored text for display: pass through term.strip_ansi and strip non-newline/tab control characters."""
    if not isinstance(text, str):
        text = str(text) if text is not None else ""
    from agent_workflows import term

    cleaned = term.strip_ansi(text)
    cleaned = agent_schema._ANSI_ESCAPE_RE.sub("", cleaned)
    chars: list[str] = []
    for ch in cleaned:
        if ch in ("\n", "\t"):
            chars.append(ch)
            continue
        code = ord(ch)
        if code < 32 or code == 127 or unicodedata.category(ch) == "Cc":
            continue
        chars.append(ch)
    return "".join(chars)


def _emit_answer_record(
    args: argparse.Namespace,
    exit_code: int,
    answer: Optional[Dict[str, Any]] = None,
    questions: Optional[List[Dict[str, Any]]] = None,
    error: Optional[str] = None,
) -> int:
    """Emit an aw.agent/v1 result record under --agent or pretty-printed JSON under --json."""
    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    outcome = "ok" if exit_code == 0 else ("fail" if exit_code == 1 else "error")
    rec: Dict[str, Any] = {
        "schema": agent_schema.SCHEMA_VERSION,
        "kind": "result",
        "cmd": "runs answer",
        "exit": exit_code,
        "outcome": outcome,
        "verified": exit_code == 0,
        "complete": exit_code == 0,
    }
    if answer is not None:
        clean_ans = dict(answer)
        for k, v in clean_ans.items():
            if isinstance(v, Path) or (
                isinstance(v, str) and (k == "path" or k.endswith("_path"))
            ):
                clean_ans[k] = agent_schema.normalize_repo_path(v, repo_root)
            elif isinstance(v, str):
                clean_ans[k] = agent_schema.redact_home_paths(v)
        rec["answer"] = clean_ans
    if questions is not None:
        clean_qs: List[Dict[str, Any]] = []
        for q in questions:
            clean_q = dict(q)
            for k, v in clean_q.items():
                if isinstance(v, Path) or (
                    isinstance(v, str) and (k == "path" or k.endswith("_path"))
                ):
                    clean_q[k] = agent_schema.normalize_repo_path(v, repo_root)
                elif isinstance(v, str):
                    clean_q[k] = agent_schema.redact_home_paths(v)
            clean_qs.append(clean_q)
        rec["questions"] = clean_qs
    if error is not None:
        rec["error"] = agent_schema.redact_home_paths(error)

    if getattr(args, "agent", False) or getattr(args, "as_agent", False):
        _emit_agent_record(args, rec)
    elif getattr(args, "json", False) or getattr(args, "as_json", False):
        rec = _redact_output(rec)
        rec = _sanitize_agent_value(rec)
        print(json.dumps(rec, indent=2, sort_keys=True, ensure_ascii=False))
    return exit_code


_OUTSIDE_OPTIONS_RE = re.compile(
    r"^choice index -?\d+ outside options \(count: (\d+)\)$"
)


def _format_cli_choice_reason(reason: str, choice_flag: Optional[int]) -> str:
    """Translate write_answer's 0-based out-of-range choice reason to 1-based CLI terms."""
    if choice_flag is None or not reason:
        return reason
    match = _OUTSIDE_OPTIONS_RE.match(reason)
    if match is None:
        return reason
    count = int(match.group(1))
    if count == 0:
        return (
            f"--choice {choice_flag} is outside options "
            "(question has no options; count: 0)"
        )
    return (
        f"--choice {choice_flag} is outside options "
        f"(valid range: 1..{count}; options are 1-based)"
    )


def _run_answer(args: argparse.Namespace) -> int:
    """Answer open questions for a live or finished run. Spec 21bis-mex58 R9.5, R4a.2, R4."""
    from agent_workflows import question_inbox, run_viewer, runner_shared, term

    repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    run_id_arg = getattr(args, "run_id", None)
    qid_arg = getattr(args, "question_id", None)
    group_arg = getattr(args, "group", None)
    ans_flag = getattr(args, "answer", None)
    choice_flag = getattr(args, "choice", None)
    choice_idx: Optional[int] = (choice_flag - 1) if choice_flag is not None else None
    replace_flag = bool(getattr(args, "replace", False))
    is_machine = _machine(args)

    # Validate flag dependencies: --answer or --choice requires run_id and either question_id or --group
    if ans_flag is not None or choice_flag is not None:
        if not run_id_arg or (not qid_arg and not group_arg):
            msg = "--answer/--choice requires both <run-id> and either <question_id> or --group <group_id>"
            if is_machine:
                return _emit_answer_record(args, exit_code=2, error=msg)
            _print_human(f"error: {msg}")
            return 2

    # Resolve run directory if run_id_arg was provided
    run_dir: Optional[Path] = None
    if run_id_arg:
        run_dir = _resolve_runner_run_dir(run_id_arg, repo_root)
        if run_dir is None:
            msg = f"unknown run: {run_id_arg}"
            if is_machine:
                return _emit_answer_record(args, exit_code=2, error=msg)
            _print_human(f"error: {msg}")
            return 2

    # Enumerate live runs when run_id is omitted
    root = runner_shared.state_root(repo_root)
    live_runs: list[tuple[Path, str]] = []
    if run_dir is None and root.is_dir():
        for child in sorted(root.iterdir()):
            if child.is_dir() and (child / "state.json").is_file():
                holder = run_viewer.driver_holder_state(child)
                if holder in (run_viewer.HOLDER_LIVE, run_viewer.HOLDER_UNKNOWN):
                    if question_inbox.read_open_questions(child):
                        live_runs.append((child, holder))

    # If --answer or --choice is given with --group: write group answer
    if (ans_flag is not None or choice_flag is not None) and group_arg:
        assert run_dir is not None
        state = (
            runner_shared.load_state(run_dir)
            if (run_dir / "state.json").is_file()
            else None
        )
        res = question_inbox.write_group_answer(
            run_dir,
            state,
            group_arg,
            answer=ans_flag,
            choice=choice_idx,
            channel="cli",
            sender=getpass.getuser(),
            actor="human",
            replace=replace_flag,
        )
        display_reason = _format_cli_choice_reason(res.reason, choice_flag)
        refusal_reasons = list(
            dict.fromkeys(
                _format_cli_choice_reason(r, choice_flag) for r in res.refused_reasons
            )
        )
        if not refusal_reasons and res.rejected and display_reason:
            refusal_reasons.append(display_reason)

        if res.recorded:
            exit_code = 0
        elif res.already:
            exit_code = 1
        else:
            if any("unknown group" in r for r in refusal_reasons) or (
                "unknown group" in (display_reason or "")
            ):
                exit_code = 2
            else:
                exit_code = 1

        if is_machine:
            return _emit_answer_record(
                args,
                exit_code=exit_code,
                answer={
                    "run_id": run_dir.name,
                    "group_id": group_arg,
                    "status": res.status,
                    "reason": display_reason,
                    "recorded_count": res.recorded_count,
                    "already_count": res.already_count,
                    "refused_count": res.refused_count,
                },
            )
        if res.recorded:
            _print_human(f"recorded ({res.recorded_count} answer(s) written)")
        elif res.already:
            _print_human("already answered")
        else:
            _print_human("; ".join(refusal_reasons) or display_reason or "rejected")
        return exit_code

    # If --answer or --choice is given with qid_arg: write single answer
    if ans_flag is not None or choice_flag is not None:
        assert run_dir is not None
        assert qid_arg is not None
        res_single = question_inbox.write_answer(
            run_dir,
            qid_arg,
            answer=ans_flag,
            choice=choice_idx,
            channel="cli",
            sender=getpass.getuser(),
            actor="human",
            replace=replace_flag,
        )
        display_reason = _format_cli_choice_reason(res_single.reason, choice_flag)
        if res_single.status == "recorded":
            exit_code = 0
        elif res_single.status == "already":
            exit_code = 1
        else:  # rejected
            if (
                "malformed question_id" in res_single.reason
                or "unknown question_id" in res_single.reason
            ):
                exit_code = 2
            else:
                exit_code = 1

        if is_machine:
            return _emit_answer_record(
                args,
                exit_code=exit_code,
                answer={
                    "run_id": run_dir.name,
                    "question_id": qid_arg,
                    "status": res_single.status,
                    "reason": display_reason,
                },
            )
        if res_single.status == "recorded":
            _print_human("recorded")
        elif res_single.status == "already":
            _print_human("already answered")
        else:
            _print_human(display_reason)
        return exit_code

    # Non-interactive listing: when stdin is not interactive (or --no-interactive) or in machine mode
    interactive_mode = term.is_interactive() and not is_machine

    if not interactive_mode:
        from agent_workflows import question_render

        groups_to_list: list[tuple[Path, question_inbox.QuestionGroup]] = []
        state_by_run_dir: dict[Path, Any] = {}
        if run_dir is not None:
            st = (
                runner_shared.load_state(run_dir)
                if (run_dir / "state.json").is_file()
                else None
            )
            state_by_run_dir[run_dir] = st
            g_list = question_inbox.group_open_questions(run_dir, st)
            if group_arg:
                g_list = [g for g in g_list if g.group_id == group_arg]
            if qid_arg:
                g_list = [
                    g
                    for g in g_list
                    if any(m.question_id == qid_arg for m in g.members)
                ]
            for g in g_list:
                groups_to_list.append((run_dir, g))
        else:
            for r_dir, holder in live_runs:
                st = (
                    runner_shared.load_state(r_dir)
                    if (r_dir / "state.json").is_file()
                    else None
                )
                state_by_run_dir[r_dir] = st
                g_list = question_inbox.group_open_questions(r_dir, st)
                if group_arg:
                    g_list = [g for g in g_list if g.group_id == group_arg]
                if qid_arg:
                    g_list = [
                        g
                        for g in g_list
                        if any(m.question_id == qid_arg for m in g.members)
                    ]
                for g in g_list:
                    groups_to_list.append((r_dir, g))

        exit_code = 0 if groups_to_list else 1
        if is_machine:
            qs_payload = []
            for r_dir, g in groups_to_list:
                is_blocking = any(m.blocking for m in g.members)
                primary_qid = g.members[0].question_id if g.members else ""
                primary_raw = g.members[0].raw if g.members else {}
                raw_cid = (
                    primary_raw.get("clarifies_question_id")
                    if isinstance(primary_raw, Mapping)
                    else None
                )
                clarifies_qid = (
                    str(raw_cid).strip()
                    if isinstance(raw_cid, str) and raw_cid.strip()
                    else None
                )
                prior_exchanges = (
                    question_inbox.resolve_question_thread(r_dir, primary_qid)
                    if primary_qid
                    else []
                )
                qs_payload.append(
                    {
                        "run_id": r_dir.name,
                        "group_id": g.group_id,
                        "raisers": g.raisers,
                        "unblock_count": g.unblock_count,
                        "question_id": primary_qid,
                        "question_ids": [m.question_id for m in g.members],
                        "text": g.text,
                        "subject_and_purpose": g.subject_and_purpose,
                        "options": g.options,
                        "allow_free_text": g.allow_free_text,
                        "gates_verdict": is_blocking,
                        "blocking": is_blocking,
                        "schema": g.schema,
                        "clarifies_question_id": clarifies_qid,
                        "prior_exchanges": prior_exchanges,
                    }
                )
            return _emit_answer_record(args, exit_code=exit_code, questions=qs_payload)

        if not groups_to_list:
            _print_human("no open questions found")
            return 1

        total_list = len(groups_to_list)
        last_run_dir: Optional[Path] = None
        for idx, (r_dir, g) in enumerate(groups_to_list, 1):
            if r_dir != last_run_dir:
                _print_human(f"Run: {r_dir.name}")
                last_run_dir = r_dir
            st_for_run = state_by_run_dir.get(r_dir)
            repo_for_run = (
                st_for_run.get("repo") if isinstance(st_for_run, Mapping) else None
            )
            q_v2 = question_inbox.group_to_question_v2(
                g, state=st_for_run, repo=repo_for_run
            )
            artifact_contexts = question_inbox.resolve_group_artifact_context(
                g, state=st_for_run, repo=repo_for_run
            )
            affects = (
                question_inbox.format_group_affects(
                    g, state=st_for_run, repo=repo_for_run
                )
                if not artifact_contexts and len(g.members) > 1
                else None
            )
            primary_qid = g.members[0].question_id if g.members else ""
            prior_exchanges = (
                question_inbox.resolve_question_thread(r_dir, primary_qid)
                if primary_qid
                else []
            )
            _print_human(
                question_render.render_question_box(
                    q_v2,
                    position=idx,
                    total=total_list,
                    stream=sys.stdout,
                    affects=affects,
                    artifact_contexts=artifact_contexts or None,
                    prior_exchanges=prior_exchanges or None,
                )
            )
        return 0

    # Interactive form: term.is_interactive() is True and no answer flag was given
    from agent_workflows import question_render

    runs_to_process: list[tuple[Path, str | None]] = []
    if run_dir is not None:
        runs_to_process = [(run_dir, None)]
    else:
        runs_to_process = [(r, h) for r, h in live_runs]

    if not runs_to_process:
        _print_human("no open questions found across live runs")
        return 1

    recorded_count = 0
    interrupted = False

    for r_dir, holder in runs_to_process:
        if run_dir is None:
            label = f"Run: {r_dir.name}"
            if holder == run_viewer.HOLDER_UNKNOWN:
                label += " (liveness unknown)"
            _print_human(label)

        st = (
            runner_shared.load_state(r_dir)
            if (r_dir / "state.json").is_file()
            else None
        )
        groups = question_inbox.group_open_questions(r_dir, st)
        if group_arg:
            groups = [g for g in groups if g.group_id == group_arg]
        if qid_arg:
            groups = [
                g for g in groups if any(m.question_id == qid_arg for m in g.members)
            ]

        total_groups = len(groups)
        repo_for_run = st.get("repo") if isinstance(st, Mapping) else None
        for idx, g in enumerate(groups, 1):
            options = g.options
            allow_free_text = g.allow_free_text
            q_v2 = question_inbox.group_to_question_v2(g, state=st, repo=repo_for_run)
            artifact_contexts = question_inbox.resolve_group_artifact_context(
                g, state=st, repo=repo_for_run
            )
            affects = (
                question_inbox.format_group_affects(g, state=st, repo=repo_for_run)
                if not artifact_contexts and len(g.members) > 1
                else None
            )
            has_opts = (
                bool(q_v2.get("options")) and q_v2.get("question_kind") != "free_text"
            )

            primary_qid = g.members[0].question_id if g.members else ""
            prior_exchanges = (
                question_inbox.resolve_question_thread(r_dir, primary_qid)
                if primary_qid
                else []
            )
            _print_human(
                "\n"
                + question_render.render_question_box(
                    q_v2,
                    position=idx,
                    total=total_groups,
                    stream=sys.stdout,
                    affects=affects,
                    artifact_contexts=artifact_contexts or None,
                    prior_exchanges=prior_exchanges or None,
                )
            )

            existing_answers: list[tuple[str, dict[str, Any]]] = []
            for m in g.members:
                existing = question_inbox.read_answer(r_dir, m.question_id)
                if existing is not None:
                    existing_answers.append((m.question_id, existing))

            confirmed_replace = False
            if existing_answers:
                rendered_entries: list[tuple[str, str]] = []
                for eq_qid, eq_ans in existing_answers:
                    clean_ans = _clean_worker_text(eq_ans.get("answer", ""))
                    clean_ch = _clean_worker_text(eq_ans.get("channel", ""))
                    clean_at = _clean_worker_text(eq_ans.get("answered_at", ""))
                    meta_parts = [p for p in (clean_ch, clean_at) if p]
                    meta_str = f" ({', '.join(meta_parts)})" if meta_parts else ""
                    rendered_entries.append(
                        (_clean_worker_text(eq_qid), f"{clean_ans}{meta_str}")
                    )
                distinct_bodies = list(
                    dict.fromkeys(body for _, body in rendered_entries)
                )
                _print_human("Existing unconsumed answer (already answered):")
                if len(distinct_bodies) == 1:
                    _print_human(f"  {distinct_bodies[0]}")
                else:
                    for eq_qid, body in rendered_entries:
                        _print_human(f"  {eq_qid}: {body}")

                if not replace_flag:
                    try:
                        confirm_line = input(
                            "Already answered (unconsumed). Type 'r' to replace or press Enter to skip: "
                        ).strip()
                    except (EOFError, KeyboardInterrupt):
                        interrupted = True
                        break
                    if confirm_line.lower() != "r":
                        continue
                    confirmed_replace = True

            _print_human(
                question_render.render_answer_hint(
                    allow_free_text=bool(q_v2.get("allow_free_text", True)),
                    timeout=None,
                    has_options=has_opts,
                )
            )
            prompt_label = (
                "Replacement answer (Enter to skip): "
                if (existing_answers and (replace_flag or confirmed_replace))
                else "Answer: "
            )

            from agent_workflows import question_schema

            while True:
                try:
                    user_line = input(prompt_label).strip()
                except (EOFError, KeyboardInterrupt):
                    interrupted = True
                    break

                if not user_line:
                    break

                selected_choice: Optional[int] = None
                selected_answer: Optional[str] = None
                if options and re.fullmatch(r"[+-]?[0-9]+", user_line):
                    val_int = int(user_line)
                    if 1 <= val_int <= len(options):
                        selected_choice = val_int - 1
                        selected_answer = options[selected_choice]
                    else:
                        if allow_free_text:
                            _print_human(
                                f"Invalid option number {val_int}. Enter a number in 1..{len(options)}, "
                                "or type a non-numeric free-text answer (a decision, a question, or a request for more context)."
                            )
                        else:
                            _print_human(
                                f"Invalid option number {val_int}. Enter a number in 1..{len(options)} (or press Enter to skip)."
                            )
                        continue

                if selected_choice is not None:
                    pass
                else:
                    if not allow_free_text:
                        if options:
                            _print_human(
                                f"Free-text answer not allowed. Enter a number in 1..{len(options)} (or press Enter to skip)."
                            )
                        else:
                            _print_human(
                                "Free-text answer not allowed (or press Enter to skip)."
                            )
                        continue
                    cleaned_free = question_schema.strip_disallowed_control_chars(
                        user_line
                    )[: question_inbox.MAX_ANSWER_LENGTH].strip()
                    if not cleaned_free:
                        if options:
                            _print_human(
                                f"Answer was empty after removing control characters. Enter a number in 1..{len(options)}, "
                                "or type a free-text answer (a decision, a question, or a request for more context)."
                            )
                        else:
                            _print_human(
                                "Answer was empty after removing control characters. Type a free-text answer (or press Enter to skip)."
                            )
                        continue
                    selected_answer = cleaned_free

                ans_res = question_inbox.write_group_answer(
                    r_dir,
                    st,
                    g.group_id,
                    answer=selected_answer,
                    choice=selected_choice,
                    channel="cli",
                    sender=getpass.getuser(),
                    actor="human",
                    replace=replace_flag or confirmed_replace,
                )
                if ans_res.recorded:
                    _print_human("recorded")
                    recorded_count += ans_res.recorded_count
                elif ans_res.already:
                    _print_human("already answered")
                else:
                    _print_human(
                        "; ".join(ans_res.refused_reasons)
                        or ans_res.reason
                        or "rejected"
                    )
                break

            if interrupted:
                break
        if interrupted:
            break

    return 0 if recorded_count > 0 else 1


def _machine(args: argparse.Namespace) -> bool:
    return bool(
        getattr(args, "agent", False)
        or getattr(args, "as_agent", False)
        or getattr(args, "json", False)
        or getattr(args, "as_json", False)
    )


def _redact_output(data: Any) -> Any:
    """Recursively scrub any sensitive substrings or token patterns in output data."""
    if isinstance(data, str):
        # Redact common token patterns
        redacted = re.sub(
            r"(ghp_[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._~+/-]+)", "[REDACTED]", data
        )
        return redacted
    if isinstance(data, list):
        return [_redact_output(item) for item in data]
    if isinstance(data, dict):
        res: Dict[str, Any] = {}
        for k, v in data.items():
            k_upper = str(k).upper()
            if any(
                sub in k_upper
                for sub in ("KEY", "TOKEN", "SECRET", "PASSWORD", "AUTH", "CRED")
            ):
                res[k] = "[REDACTED]"
            else:
                res[k] = _redact_output(v)
        return res
    return data


def _print_human(*values: Any, sep: str = " ", end: str = "\n") -> None:
    """Print human-mode output to stdout with sensitive values scrubbed via _redact_output."""
    text = sep.join(str(v) for v in values)
    print(_redact_output(text), end=end)


def _emit_machine(args: argparse.Namespace, payload: Any) -> None:
    """Emit ANSI-free machine output. `--agent` emits compact JSON/JSONL; `--json` emits pretty JSON."""
    sanitized = _redact_output(payload)
    if getattr(args, "agent", False) or getattr(args, "as_agent", False):
        if isinstance(sanitized, list):
            for item in sanitized:
                print(
                    json.dumps(
                        item, sort_keys=True, separators=(",", ":"), ensure_ascii=False
                    )
                )
        else:
            print(
                json.dumps(
                    sanitized, sort_keys=True, separators=(",", ":"), ensure_ascii=False
                )
            )
    else:  # --json
        print(json.dumps(sanitized, sort_keys=True, indent=2, ensure_ascii=False))


def _agent_cmd(args: argparse.Namespace) -> str:
    """Return the command string for an agent record ('runs <leaf>', 'run <leaf>', or 'run')."""
    runs_cmd = getattr(args, "runs_command", None)
    if runs_cmd:
        return f"runs {runs_cmd}"
    run_cmd = getattr(args, "run_command", None)
    if run_cmd:
        return f"run {run_cmd}"
    return "run"


def _sanitize_agent_value(val: Any) -> Any:
    """Recursively redact home paths and strip ANSI escapes in string values."""
    if isinstance(val, str):
        cleaned = agent_schema.redact_home_paths(val)
        return agent_schema._ANSI_ESCAPE_RE.sub("", cleaned)
    if isinstance(val, list):
        return [_sanitize_agent_value(item) for item in val]
    if isinstance(val, tuple):
        return tuple(_sanitize_agent_value(item) for item in val)
    if isinstance(val, dict):
        return {k: _sanitize_agent_value(v) for k, v in val.items()}
    return val


def _emit_agent_record(args: argparse.Namespace, rec: Dict[str, Any]) -> None:
    """Emit a validated aw.agent/v1 record to stdout with redaction, ANSI stripping, and --fields."""
    rec = _redact_output(rec)
    rec = _sanitize_agent_value(rec)
    fields = getattr(args, "fields", None)
    if fields:
        if isinstance(fields, str):
            fields = [f.strip() for f in fields.split(",") if f.strip()]
        rec = agent_schema.filter_record_fields(rec, fields)
    sys.stdout.write(agent_schema.render_guarded_jsonl_record(rec))


def _emit_result(args: argparse.Namespace, payload: Any, exit_code: int) -> None:
    """Emit an aw.agent/v1 result record under --agent for exit 0/1, or bare machine output."""
    if (
        (getattr(args, "agent", False) or getattr(args, "as_agent", False))
        and exit_code in (EXIT_OK, EXIT_INCOMPLETE)
        and isinstance(payload, dict)
    ):
        rec = {
            **payload,
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": _agent_cmd(args),
            "exit": exit_code,
            "outcome": "ok" if exit_code == EXIT_OK else "findings",
            "verified": True,
            "complete": True,
        }
        _emit_agent_record(args, rec)
    else:
        _emit_machine(args, payload)


def _emit_not_a_ledger(args: argparse.Namespace, exc: "store.NotALedgerError") -> int:
    """Report a WRONG-FORMAT target and return `EXIT_NOT_A_LEDGER`.

    Kept separate from every corruption path on purpose: the message must not contain the word
    corrupt, and machine consumers get `corrupted: false` plus an explicit `not_a_ledger: true` so a
    healthy foreign file is never mistaken for a damaged ledger (`60wix-gik63`).

    The message is rendered from the repo-relative path because the store-level message carries
    the absolute path (backlog `40des-heq61`).
    """
    rel = agent_schema.normalize_repo_path(
        exc.path, resolve_verb_repo_root(getattr(args, "dir", None))
    )
    detail_suffix = f": {exc.detail}" if exc.detail else ""
    err_msg = f"error: not a run ledger: {rel} is not a run ledger file{detail_suffix}"
    if _machine(args):
        _emit_machine(
            args,
            {
                "ok": False,
                "error": err_msg,
                "corrupted": False,
                "not_a_ledger": True,
                "path": rel,
                "exit_code": EXIT_NOT_A_LEDGER,
            },
        )
    else:
        _print_human(err_msg)
    return EXIT_NOT_A_LEDGER


def resolve_ledger_path(
    target: str, repo_root: Optional[Union[str, Path]] = None
) -> Optional[Path]:
    """Resolve a target argument (run id or path) to a concrete ledger JSONL path.

    A run ledger owns exactly ONE filename, `store.LEDGER_FILENAME` (`ledger.jsonl`). It must NEVER
    resolve a bare run id to `<...>/runs/<target>/events.jsonl`: that file exists for every real
    driver run but is the RUNNER's own event log in a different format, so claiming it made
    `aw run show <any-real-run>` parse healthy data as a ledger and report it corrupt (`60wix-gik63`).

    An EXPLICIT path argument is still honoured verbatim, whatever it is named, so an operator can
    point the reader at a ledger stored anywhere; the shape check downstream decides what it is.

    The NOT-FOUND MESSAGE carries the same two-substrate distinction this docstring records: see
    `_ledger_not_found_message` below, which is the one place the refusal is worded, so a future
    reader editing either place finds the other (`95ney-jux46`).
    """
    if not target:
        return None

    path_obj = Path(target)
    root = Path(repo_root).resolve() if repo_root else Path.cwd().resolve()
    if path_is_within_analytics(path_obj, root):
        return None

    if path_obj.is_file():
        return path_obj.resolve()

    candidates = [
        path_obj,
        root / target,
        root / f"{target}.jsonl",
        root / ".aw" / "state" / "runs" / target / store.LEDGER_FILENAME,
        state_root(root) / target / store.LEDGER_FILENAME,
        root / ".aw" / "state" / "runs" / target,
        root / ".aw" / "runs" / target / store.LEDGER_FILENAME,
    ]
    for c in candidates:
        if c.is_file() and not path_is_within_analytics(c, root):
            return c.resolve()

    return None


def _target_names_a_path(target: str) -> bool:
    """True when the target was spelled as a PATH rather than as a bare run id.

    This exists only to keep `_ledger_not_found_message` from printing a clause that is irrelevant.
    `resolve_ledger_path` honours an explicit path VERBATIM, so when an operator names a file that
    is not there, "file not found" is the whole truth and "no driver run writes one" is noise about
    a file they never asked the resolver to find for them.

    The test is deliberately CONSERVATIVE and syntactic: a path separator, or a `.jsonl` suffix.
    A run id carries neither (`run_ledger_schema.is_run_id` pins the shape as `run-<hex>`), so an
    ambiguous target falls to the run-id side and gets the fuller message, which is the safe
    direction: an extra true clause costs an operator one sentence, while omitting it returns them
    to the bare message this function exists to replace.
    """
    if not target:
        return False
    if "/" in target or "\\" in target:
        return True
    return target.endswith(".jsonl")


#: The three-valued answer `_classify_absent_target` returns (`72jeg-zot19` E-07). A BOOL would force the
#: UNKNOWN case into one of the other two arms and produce a confidently wrong message, which is the
#: failure mode this plan exists to remove: telling an operator to run `aw runs repair totalgibberish`
#: is worse than telling them nothing, because `repair` then refuses and the suggestion has burned
#: their trust in every other suggestion this surface makes.
TARGET_LEDGER_RUN: str = "ledger-run"
TARGET_DRIVER_RUN: str = "driver-run"
TARGET_UNKNOWN: str = "unknown"


def _classify_absent_target(target: str, repo_dir: Optional[str]) -> str:
    """Classify a target that resolved to NO ledger: a driver run, or genuinely unknown (`72jeg-zot19`).

    THE QUESTION THIS ASKS IS NOT "does a driver-shaped directory exist somewhere". It is "would
    `aw runs repair <target>` actually find this run", because the whole value of the improved
    refusal is that the command it names WORKS. Those two questions have measurably different
    answers, so this asks the VIEWER'S OWN RESOLVER (`resolve_target_runs_detailed`, which is what
    the `repair` branch calls) rather than probing `resolve_ledger_path`'s candidate roots. Probing
    the reader's own roots would suggest `repair` for a run under `.aw/state/runs/`, where
    `discover_run_dirs` cannot see it and `repair` answers `no run matched target` at exit 2.

    It additionally requires the `state.json` that `repair_run` itself requires, so a directory
    `repair` would reject with `not a run directory` is never suggested to. Measured: an
    `events.jsonl`-only directory IS resolved by `resolve_target_runs_detailed` (it matches on
    directory NAME) but IS refused by `repair_run`, so the resolver alone is not a sufficient test
    and this second condition is load-bearing rather than defensive.

    THE IMPORT IS FUNCTION-LOCAL ON PURPOSE, the pattern `_projection_dir` above already uses.
    `run_cli` -> `run_viewer` introduces no cycle (measured: importing `run_viewer` leaves
    `agent_workflows.run_cli` absent from `sys.modules`), but the viewer's import graph costs about
    168 ms, and the ledger readers must not pay that on every invocation to serve one refusal.

    NEVER HANDS `events.jsonl` TO A LEDGER PARSER. This only CLASSIFIES; the `60wix-gik63` guarantee that
    `resolve_ledger_path` never resolves a run id to the drivers' event log is untouched.

    Returns `TARGET_DRIVER_RUN` or `TARGET_UNKNOWN`. (`TARGET_LEDGER_RUN` is the caller's own answer:
    it is what `resolve_ledger_path` returning a path MEANS, so this function is never asked.)
    """
    if not target:
        return TARGET_UNKNOWN
    try:
        from agent_workflows.run_viewer import resolve_target_runs_detailed

        repo_root = resolve_verb_repo_root(repo_dir)
        resolved, _unresolved = resolve_target_runs_detailed([target], repo_root)
    except Exception:
        # A classification failure must never turn a working refusal into a traceback: the operator
        # still gets today's honest message, which is exactly the UNKNOWN arm.
        return TARGET_UNKNOWN
    for run_dir in resolved:
        if (run_dir / "state.json").is_file():
            return TARGET_DRIVER_RUN
    return TARGET_UNKNOWN


def _driver_run_suggestions(target: str) -> tuple[str, ...]:
    """The commands to name when the target IS a driver run, in the order an operator wants them.

    THE READ COMES FIRST, deliberately (OQ-01, resolved at review). An operator who has just been
    refused usually wants to SEE the run, and `repair` MUTATES, so offering only the mutating verb
    pushes them toward a write when a read would do. Two verbs is a signpost; a longer list would be
    the menu OQ-01 worried about.

    EVERY SUGGESTION CARRIES THE TARGET AS THE OPERATOR SPELLED IT, never the resolved directory
    (D92). `_classify_absent_target` legitimately KNOWS an absolute path, and printing it is the
    obvious way to make the suggestion unambiguous, which is exactly the trap: this is the
    most-copied output on this surface and an absolute path here leaks a home directory into every
    pasted transcript (`agent_schema._HOME_PATH_RE` flags precisely that).
    """
    return (f"aw runs {target}", f"aw runs repair {target}")


def _ledger_not_found_message(target: str, classification: str = TARGET_UNKNOWN) -> str:
    """Word the absent-ledger refusal ONCE, truthfully, for every leaf that resolves a target.

    THE DEFECT THIS EXISTS TO FIX (`95ney-jux46`, from backlog `18dac-kad32`). The refusal used to read only
    `ledger file not found for target '<id>'`. That is an accurate statement about a FILE and a
    misleading one about the WORLD: no driver run writes a `ledger.jsonl` at all today, so an
    operator asking whether a run's record is intact was told something that reads like one unusual
    missing artifact rather than "this command cannot answer that question for any driver run".
    Measured at authoring time: zero `ledger.jsonl` files anywhere in the repository, zero
    `run_ledger_store` references in either driver, and spec `76hik-sih74` names the trailers' substrate
    as still to be built.

    THREE CLAUSES, because an operator conflates three things here:
      1. WHICH FILE this family reads, the hash-chained `ledger.jsonl` owned by `run_ledger_store`;
      2. that NO DRIVER RUN WRITES ONE TODAY, so absence is a known limitation and not a symptom;
      3. that the drivers' own `events.jsonl` is a DIFFERENT file in a different format that does
         exist, which is the naming trap `resolve_ledger_path` already refuses to fall into.

    IT SAYS NOTHING IT CANNOT KNOW. It does not claim the run is healthy, does not claim it is
    broken, does not promise a ledger will exist later, and does not ask the operator to file a bug
    (the gap is known and tracked). It also does not say "cannot verify": SEVEN of the ten leaves
    that print this are ACTION verbs (`start`, `next`, `record`, `resume`, `cancel`, `finalize`)
    rather than readers, so verb-specific phrasing belongs to the caller and never to this text.

    THE EXPLICIT-PATH CASE keeps the bare sentence, because clauses 2 and 3 would be noise: an
    operator who named a file verbatim asked about THAT file, and the resolver honours the name
    rather than searching for a run (see `_target_names_a_path`).

    The EXIT CODE is unchanged at `EXIT_INVALID_INVOCATION` (2) everywhere, which executed plan
    `73zub-veb62` cites as the precedent its own refusals align with.

    A FOURTH CLAUSE WHEN THE TARGET IS A DRIVER RUN (`72jeg-zot19`, from backlog `84xon-kev93`). The three
    clauses above explain the WORLD correctly and still leave the operator with nothing to DO, which
    is the surviving half of `84xon-kev93`: `aw runs resume <driver-run-id>` is the first verb anyone
    reaches for after a crash (its own `--help` promises exactly that situation) and it was the one
    that could not help, mentioning `repair` zero times while the run sat plainly on disk. So when
    the target IS a driver run this names the two verbs that DO work on it.

    THE WORDING IS TRUE OF A WRITER AS WELL AS A READER (F-14), which is why it names the RUN MODEL
    rather than the leaf's direction. Four of the ten leaves that print this (`aw run
    start|record|cancel|finalize`) MUTATE a ledger, so a sentence beginning "these readers serve a
    different run model" would be false about the leaf that just printed it, and a refusal an
    operator cannot trust is worse than a vague one. "This command works on ... rather than on ..."
    is true in both directions and needs no per-caller parameter.

    IT STILL SAYS NOTHING IT CANNOT KNOW. It does not claim the driver run is healthy or broken, and
    it does not promise `repair` will find something to do: `repair` on a healthy run answers
    `nothing to repair` at exit 0, which is a fine outcome for a signpost to lead to.
    """
    bare = f"ledger file not found for target '{target}'"
    if _target_names_a_path(target):
        return bare
    body = (
        f"{bare}: this reads the hash-chained {store.LEDGER_FILENAME}, and no driver run writes one "
        "today, so there is nothing here to read rather than something missing from this run. The "
        "drivers' own events.jsonl is a different file in a different format and is not a ledger."
    )
    if classification != TARGET_DRIVER_RUN:
        return body
    read_cmd, repair_cmd = _driver_run_suggestions(target)
    return (
        f"{body} That target IS a driver run (it has a state.json and an events.jsonl), and this "
        f"command works on the ledger run model rather than on that one. To see it, run "
        f"`{read_cmd}`; to reconcile a run a driver abandoned without a terminal status, run "
        f"`{repair_cmd}`."
    )


def _emit_ledger_not_found(args: argparse.Namespace, target: str) -> int:
    """Emit the absent-ledger refusal for EVERY leaf, in all three renderers (`72jeg-zot19` E-01/E-04).

    ONE DEFINITION OF ONE REFUSAL. Before this, `run_show`, `run_evidence` and `run_verify_ledger`
    each built and emitted the refusal INLINE while the other seven leaves reached it through
    `_resolve_or_error`. `95ney-jux46` had already centralized the TEXT, and left a comment at each of the
    three inline sites recording that the EMIT SHAPE was still split and that reconciling it was this
    plan's declared work. This is that reconciliation: the emit shape now lives here too, so the fix
    cannot be applied to one leaf and missed on nine.

    THE `error: ` PREFIX CONVENTION IS RESOLVED IN FAVOUR OF THE HUMAN PATH OWNING IT (F-17). The
    three inline copies baked `error: ` INTO the machine payload's `error` value while `_emit_error`
    added it only when printing, so `runs show --agent` emitted `"error: ledger file not found..."`
    and `runs resume --agent` emitted `"ledger file not found..."` for the identical condition. The
    prefix is a HUMAN-STREAM presentation detail: a machine consumer already knows it is reading an
    error because the key is named `error` and `ok` is `false`, so repeating it inside the value is
    redundant, and the key it is stored under is the same key seven leaves already fill WITHOUT it.
    Routing everything through `_emit_error` therefore keeps the majority convention, and the
    minority three change. Any consumer that matched on the prefix was already broken on seven of
    ten leaves.

    Returns `EXIT_INVALID_INVOCATION` (2), unchanged on every leaf and in every renderer: this plan
    changes guidance, not the invocation contract.
    """
    classification = _classify_absent_target(target, getattr(args, "dir", None))
    message = _ledger_not_found_message(target, classification)
    suggestions = (
        _driver_run_suggestions(target) if classification == TARGET_DRIVER_RUN else ()
    )
    return _emit_error(
        args,
        message,
        EXIT_INVALID_INVOCATION,
        extra={"target_kind": classification, "suggested_commands": list(suggestions)}
        if suggestions
        else None,
    )


def _emit_no_target(args: argparse.Namespace) -> int:
    """Emit the MISSING-target refusal for every leaf (`72jeg-zot19` E-01).

    Carried along in the same consolidation as its sibling above, and for the same reason: the string
    `no run id or ledger path given` was duplicated at the SAME four sites, so leaving it split would
    recreate the exact hazard this work exists to remove. It is deliberately NOT given a driver-run
    suggestion: there is no target to suggest anything about.
    """
    return _emit_error(args, "no run id or ledger path given", EXIT_INVALID_INVOCATION)


# --------------------------------------------------------------------------------------------------
# show (read-only run inspection and completion evaluation)
# --------------------------------------------------------------------------------------------------


def _run_show(args: argparse.Namespace) -> int:
    target = getattr(args, "target", None)
    if not target:
        return _emit_no_target(args)

    repo_dir = resolve_verb_repo_root(getattr(args, "dir", None))
    ledger_file = resolve_ledger_path(target, repo_dir)
    machine = _machine(args)

    if not ledger_file:
        # Text AND emit shape from the ONE refusal emitter (`95ney-jux46` centralized the text; `72jeg-zot19`
        # E-01 finished the job by centralizing the emit, which is what reconciled the `error: `
        # prefix split this site used to carry).
        return _emit_ledger_not_found(args, target)

    ledger_store = store.RunLedgerStore(ledger_file)
    try:
        records = ledger_store.read_records(verify=True)
    except store.NotALedgerError as exc:
        return _emit_not_a_ledger(args, exc)
    except store.LedgerCorruption as exc:
        err_msg = f"error: ledger corruption detected: {exc}"
        if machine:
            _emit_machine(
                args,
                {
                    "ok": False,
                    "error": err_msg,
                    "corrupted": True,
                    "exit_code": EXIT_CORRUPTED_LEDGER,
                },
            )
        else:
            _print_human(err_msg)
        return EXIT_CORRUPTED_LEDGER
    except Exception as exc:
        return _emit_error(
            args, f"failed to read ledger: {exc}", EXIT_INVALID_INVOCATION
        )

    evaluation = evidence.evaluate_completion(records)

    # Extract metadata from records
    run_rec = records[0] if records and records[0].get("kind") == "run" else {}
    run_id = run_rec.get("run_id", target)
    repo = run_rec.get("repo", "")
    head = run_rec.get("head", "")
    workflow_digest = run_rec.get("workflow_digest", "")

    step_attempts = [r for r in records if r.get("kind") == "step_attempt"]
    verifier_decisions = [r for r in records if r.get("kind") == "verifier_decision"]
    evidence_envelopes = [r for r in records if r.get("kind") == "evidence_envelope"]

    predicates_dict = {
        name: {"satisfied": p.satisfied, "details": p.details}
        for name, p in evaluation.predicates.items()
    }

    from agent_workflows import artifact_core as _core
    from agent_workflows import reusable_ipd as _reusable_ipd

    reusable_summaries: List[Dict[str, Any]] = []
    for rec in _reusable_ipd.list_reusable_instance_records(ledger_file.parent):
        plan_id = str(rec.get("plan_id") or "").strip()
        if not plan_id or not _core.is_valid_artifact_id(plan_id):
            continue
        rec_run_id = str(rec.get("run_id") or run_id).strip()
        raw_source = str(rec.get("source_path") or "").strip()
        try:
            source_path = _reusable_ipd.validate_repo_relative_path(
                raw_source, label="source_path"
            )
        except ValueError:
            source_path = (
                agent_schema.normalize_repo_path(raw_source, repo_dir)
                if raw_source
                else ""
            )
        source_sha = str(rec.get("source_bytes_sha256") or "").strip()
        raw_v = rec.get("v_items")
        v_total = len(raw_v) if isinstance(raw_v, Mapping) else 0
        v_passed = (
            sum(
                1
                for v in raw_v.values()
                if isinstance(v, Mapping)
                and str(v.get("result") or "").strip().lower() == "pass"
            )
            if isinstance(raw_v, Mapping)
            else 0
        )
        raw_scope = rec.get("scope_delta")
        scope_result = (
            str(raw_scope.get("scope_result") or "").strip()
            if isinstance(raw_scope, Mapping)
            else ""
        )
        raw_commits = rec.get("commits")
        commits = (
            [str(c).strip() for c in raw_commits if isinstance(c, str) and c.strip()]
            if isinstance(raw_commits, list)
            else []
        )
        reusable_summaries.append(
            {
                "plan_id": plan_id,
                "run_id": rec_run_id,
                "source_path": source_path,
                "source_bytes_sha256": source_sha,
                "v_passed": v_passed,
                "v_total": v_total,
                "scope_result": scope_result,
                "commits": commits,
                "instance_path": f"instances/{plan_id}.json",
            }
        )

    rc = 0 if evaluation.is_complete else 1
    if machine:
        payload: Dict[str, Any] = {
            "run_id": run_id,
            "repo": repo,
            "head": head,
            "workflow_digest": workflow_digest,
            "records_count": len(records),
            "step_attempts_count": len(step_attempts),
            "verifier_decisions_count": len(verifier_decisions),
            "evidence_envelopes_count": len(evidence_envelopes),
            "is_complete": evaluation.is_complete,
            "predicates": predicates_dict,
            "missing_evidence": list(evaluation.missing_evidence),
            "unresolved_blockers": list(evaluation.unresolved_blockers),
            "reasons": list(evaluation.reasons),
        }
        if reusable_summaries:
            payload["reusable_instances"] = reusable_summaries
        _emit_result(args, payload, rc)
    else:
        _print_human(f"Run: {run_id}")
        if repo:
            _print_human(f"Repository: {repo}")
        if head:
            _print_human(f"HEAD: {head}")
        rel_ledger = agent_schema.normalize_repo_path(ledger_file, repo_dir)
        _print_human(f"Ledger: {rel_ledger} ({len(records)} records)")
        _print_human(f"Steps Attempted: {len(step_attempts)}")
        _print_human(f"Verifier Decisions: {len(verifier_decisions)}")
        _print_human(f"Evidence Envelopes: {len(evidence_envelopes)}")
        if reusable_summaries:
            _print_human(f"\nReusable IPD instances ({len(reusable_summaries)}):")
            for inst in reusable_summaries:
                sha_short = (
                    inst["source_bytes_sha256"][:12]
                    if inst["source_bytes_sha256"]
                    else "-"
                )
                _print_human(
                    f"  - {inst['plan_id']}: V {inst['v_passed']}/{inst['v_total']} pass, "
                    f"scope={inst['scope_result'] or '-'}, commits={len(inst['commits'])}, "
                    f"sha256={sha_short}, source={inst['source_path'] or '-'}, "
                    f"record={inst['instance_path']}"
                )
        _print_human("\nCompletion Predicates:")
        for name, p in evaluation.predicates.items():
            status_tag = "PASS" if p.satisfied else "FAIL"
            _print_human(f"  [{status_tag}] {name}: {p.details}")

        if evaluation.is_complete:
            _print_human("\nOutcome: COMPLETE (all predicates satisfied)")
        else:
            _print_human("\nOutcome: INCOMPLETE")
            for r in evaluation.reasons:
                _print_human(f"  - {r}")

    return rc


# --------------------------------------------------------------------------------------------------
# evidence (read-only evidence inspection and per-envelope validation)
# --------------------------------------------------------------------------------------------------


def _run_evidence(args: argparse.Namespace) -> int:
    target = getattr(args, "target", None)
    if not target:
        return _emit_no_target(args)

    repo_dir = resolve_verb_repo_root(getattr(args, "dir", None))
    ledger_file = resolve_ledger_path(target, repo_dir)
    machine = _machine(args)

    if not ledger_file:
        # Text AND emit shape from the ONE refusal emitter (`95ney-jux46` centralized the text; `72jeg-zot19`
        # E-01 finished the job by centralizing the emit, which is what reconciled the `error: `
        # prefix split this site used to carry).
        return _emit_ledger_not_found(args, target)

    ledger_store = store.RunLedgerStore(ledger_file)
    try:
        records = ledger_store.read_records(verify=True)
    except store.NotALedgerError as exc:
        return _emit_not_a_ledger(args, exc)
    except store.LedgerCorruption as exc:
        err_msg = f"error: ledger corruption detected: {exc}"
        if machine:
            _emit_machine(
                args,
                {
                    "ok": False,
                    "error": err_msg,
                    "corrupted": True,
                    "exit_code": EXIT_CORRUPTED_LEDGER,
                },
            )
        else:
            _print_human(err_msg)
        return EXIT_CORRUPTED_LEDGER
    except Exception as exc:
        return _emit_error(
            args, f"failed to read ledger: {exc}", EXIT_INVALID_INVOCATION
        )

    evidence_records: List[Dict[str, Any]] = []
    any_invalid = False

    for idx, rec in enumerate(records):
        kind = rec.get("kind")
        if kind in ("evidence_envelope", "tool_event", "artifact_ref"):
            val_res = evidence.validate_evidence(rec, check_filesystem=True)
            if not val_res.ok:
                any_invalid = True
            rec_summary: Dict[str, Any] = {
                "seq": rec.get("seq", idx),
                "kind": kind,
                "valid": val_res.ok,
                "actor": rec.get("actor", ""),
                "timestamp": rec.get("timestamp", ""),
                "findings": [
                    {
                        "code": f.code,
                        "where": f.where,
                        "message": f.message,
                        "reason": f.reason,
                    }
                    for f in val_res.findings
                ],
            }
            if kind == "tool_event":
                rec_summary["argv"] = rec.get("argv")
                rec_summary["exit_code"] = rec.get("exit_code")
                rec_summary["stdout_sha256"] = rec.get("stdout_sha256")
                rec_summary["cwd"] = rec.get("cwd")
            elif kind == "evidence_envelope":
                rec_summary["evidence_kind"] = rec.get("evidence_kind")
                rec_summary["binds"] = rec.get("binds")
                rec_summary["head"] = rec.get("head")
                rec_summary["worktree"] = rec.get("worktree")
            elif kind == "artifact_ref":
                rec_summary["path"] = rec.get("path")
                rec_summary["sha256"] = rec.get("sha256")

            evidence_records.append(rec_summary)

    rel_ledger = agent_schema.normalize_repo_path(ledger_file, repo_dir)
    rc = 1 if any_invalid else 0
    if machine:
        payload = {
            "ledger": rel_ledger,
            "evidence_count": len(evidence_records),
            "all_valid": not any_invalid,
            "evidence": evidence_records,
        }
        _emit_result(args, payload, rc)
    else:
        _print_human(f"Evidence for {rel_ledger} ({len(evidence_records)} items):")
        if not evidence_records:
            _print_human("  No captured evidence envelopes or tool events found.")
        for item in evidence_records:
            status = "VALID" if item["valid"] else "INVALID"
            seq = item["seq"]
            kind = item["kind"]
            _print_human(f"\n[{status}] Seq {seq} ({kind})")
            if kind == "tool_event":
                _print_human(f"  Command: {item.get('argv')}")
                _print_human(f"  Exit Code: {item.get('exit_code')}")
                _print_human(f"  Stdout Hash: {item.get('stdout_sha256')}")
            elif kind == "evidence_envelope":
                _print_human(f"  Kind: {item.get('evidence_kind')}")
                _print_human(f"  Binds: {item.get('binds')}")
                _print_human(f"  HEAD: {item.get('head')}")
            elif kind == "artifact_ref":
                _print_human(f"  Path: {item.get('path')}")
                _print_human(f"  Hash: {item.get('sha256')}")

            if not item["valid"]:
                for f in item["findings"]:
                    _print_human(
                        f"  Finding: {f['code']} ({f['where']}): {f['message']}"
                    )

    return rc


# --------------------------------------------------------------------------------------------------
# verify-ledger (read-only hash chain and evidence validity verification)
# --------------------------------------------------------------------------------------------------


def _run_verify_ledger(args: argparse.Namespace) -> int:
    target = getattr(args, "target", None)
    if not target:
        return _emit_no_target(args)

    repo_dir = resolve_verb_repo_root(getattr(args, "dir", None))
    ledger_file = resolve_ledger_path(target, repo_dir)
    machine = _machine(args)

    if not ledger_file:
        # Text AND emit shape from the ONE refusal emitter (`95ney-jux46` centralized the text; `72jeg-zot19`
        # E-01 finished the job by centralizing the emit, which is what reconciled the `error: `
        # prefix split this site used to carry).
        return _emit_ledger_not_found(args, target)

    ledger_store = store.RunLedgerStore(ledger_file)
    try:
        chain_ver = ledger_store.verify_chain(raise_on_error=False)
    except store.NotALedgerError as exc:
        return _emit_not_a_ledger(args, exc)

    if not chain_ver.clean:
        break_info = chain_ver.break_info
        err_details = (
            f"Broken chain at seq {break_info.seq}: {break_info.reason} (expected {break_info.expected!r}, got {break_info.actual!r})"
            if break_info
            else "Broken chain"
        )
        if machine:
            _emit_machine(
                args,
                {
                    "ok": False,
                    "chain_clean": False,
                    "error": err_details,
                    "records_checked": chain_ver.count,
                    "exit_code": EXIT_CORRUPTED_LEDGER,
                },
            )
        else:
            _print_human(
                "FAIL: Ledger verification failed for "
                f"{agent_schema.normalize_repo_path(ledger_file, repo_dir)}"
            )
            _print_human(f"  {err_details}")
        return EXIT_CORRUPTED_LEDGER

    # Chain is clean, now verify evidence and completion predicates
    records = ledger_store.read_records(verify=False)
    evidence_val = evidence.validate_ledger_evidence(records, check_filesystem=True)
    evaluation = evidence.evaluate_completion(records)

    is_valid = evidence_val.ok and evaluation.is_complete
    rc = 0 if is_valid else 1

    if machine:
        payload = {
            "ok": is_valid,
            "chain_clean": True,
            "records_count": chain_ver.count,
            "evidence_valid": evidence_val.ok,
            "is_complete": evaluation.is_complete,
            "findings": [
                {
                    "code": f.code,
                    "where": f.where,
                    "message": f.message,
                    "reason": f.reason,
                }
                for f in evidence_val.findings
            ],
            "reasons": list(evaluation.reasons),
        }
        _emit_result(args, payload, rc)
    else:
        _print_human(
            f"Ledger: {agent_schema.normalize_repo_path(ledger_file, repo_dir)}"
        )
        _print_human(f"Hash Chain: CLEAN ({chain_ver.count} records verified)")
        _print_human(f"Evidence Validity: {'CLEAN' if evidence_val.ok else 'INVALID'}")
        _print_human(
            f"Completion Predicates: {'SATISFIED' if evaluation.is_complete else 'UNSATISFIED'}"
        )

        if not evidence_val.ok:
            _print_human("\nEvidence Findings:")
            for f in evidence_val.findings:
                _print_human(f"  - {f.code} ({f.where}): {f.message}")

        if not evaluation.is_complete:
            _print_human("\nUnsatisfied Completion Criteria:")
            for r in evaluation.reasons:
                _print_human(f"  - {r}")

        if is_valid:
            _print_human(
                "\nOverall Status: PASS (chain clean, evidence valid, run complete)"
            )
        else:
            _print_human("\nOverall Status: FAIL")

    return rc


# ==================================================================================================
# awoptimize Order 07 E-03: mutating subcommands (start | next | record | resume | cancel | status
# | finalize). Human + JSON/agent machine modes; ANSI-free machine output; the exit-code table above.
# ==================================================================================================


def _emit_error(
    args: argparse.Namespace,
    message: str,
    exit_code: int,
    extra: Optional[Dict[str, Any]] = None,
) -> int:
    """Emit an error in human or machine mode and return the exit code.

    `extra` ADDS KEYS TO THE EXISTING PAYLOAD SHAPE; it does not replace it (`72jeg-zot19` E-04). The
    human stream is unaffected, because the prose already carries whatever `extra` states
    structurally. It exists so a machine consumer reads a SUGGESTED COMMAND from a field rather than
    having to parse it out of an English sentence, which is the half of this surface where a
    human-only signpost does the most damage: an automated consumer cannot read prose at all.

    For the refusal classes under `--agent`, exit 2 (`EXIT_INVALID_INVOCATION`) emits a validated
    `aw.agent/v1` `kind: "error"` record (`outcome: "cannot-run"`, `exit: 2`, `verified: false`,
    `complete: false`, `cmd` naming the leaf, and a `next` recovery command) and exit 1
    (`EXIT_INCOMPLETE`) emits a validated `kind: "result"` record (`outcome: "fail"`, `exit: 1`,
    `verified: true`, `complete: true`, `cmd` naming the leaf, and `next` pointing to `aw runs status`);
    both retain legacy `ok`/`error`/`exit_code` keys and honor `--fields`. Refusals exiting 3 to 7
    stay bare JSON because `aw.agent/v1` cannot carry them without renumbering (spec `76hik-sih74` 5.6 row 4)
    or breaking exit parity and the {0, 1, 2} bound (`docs/cli-output-contract.md` Sections 3 and 4,
    a `v2` change per Section 8). `--json` refusals keep the bare JSON shape. Success answers under
    `--agent` (exit 0 and 1) are emitted as `kind: "result"` records via `_emit_result`.
    `tests/test_run_cli_error_payload_keys.py` and `tests/test_run_cli_wide_exit_refusal_shape.py`
    guard this split across leaves and renderers.
    """
    if (
        getattr(args, "agent", False) or getattr(args, "as_agent", False)
    ) and exit_code == EXIT_INVALID_INVOCATION:
        suggested = (extra or {}).get("suggested_commands") if extra else None
        next_cmd = (
            suggested[0]
            if suggested and isinstance(suggested, (list, tuple)) and len(suggested) > 0
            else f"aw {_agent_cmd(args)} --help"
        )
        rec: Dict[str, Any] = {
            **(extra or {}),
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "error",
            "cmd": _agent_cmd(args),
            "exit": 2,
            "outcome": "cannot-run",
            "verified": False,
            "complete": False,
            "error": message,
            "ok": False,
            "exit_code": 2,
            "next": next_cmd,
        }
        _emit_agent_record(args, rec)
        return exit_code
    if (
        getattr(args, "agent", False) or getattr(args, "as_agent", False)
    ) and exit_code == EXIT_INCOMPLETE:
        target = getattr(args, "target", None)
        next_cmd = (
            f"aw runs status {target}"
            if isinstance(target, str) and target
            else "aw runs status --help"
        )
        rec = {
            **(extra or {}),
            "error": message,
            "ok": False,
            "exit_code": 1,
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": _agent_cmd(args),
            "exit": 1,
            "outcome": "fail",
            "verified": True,
            "complete": True,
            "next": next_cmd,
        }
        _emit_agent_record(args, rec)
        return exit_code
    if _machine(args):
        payload: Dict[str, Any] = {
            "ok": False,
            "error": message,
            "exit_code": exit_code,
        }
        if extra:
            payload.update(extra)
        _emit_machine(args, payload)
    else:
        _print_human(f"error: {message}")
    return exit_code


def _resolve_or_error(args: argparse.Namespace) -> tuple[Optional[Path], int]:
    """Resolve the ledger path or return an invalid-invocation error tuple."""
    target = getattr(args, "target", None)
    if not target:
        return None, _emit_no_target(args)
    repo_dir = resolve_verb_repo_root(getattr(args, "dir", None))
    ledger_file = resolve_ledger_path(target, repo_dir)
    if not ledger_file:
        # Both the wording and the EMIT live in the shared emitters, so this helper's SEVEN callers
        # and the three formerly-inline emitters cannot drift apart (`95ney-jux46` + `72jeg-zot19` E-01). The
        # message deliberately states no verb of its own, because four of this helper's callers WRITE
        # (`aw run start|record|cancel|finalize`) and a reader-specific sentence would be false there.
        return None, _emit_ledger_not_found(args, target)
    return ledger_file, EXIT_OK


def _load_workflow_arg(
    args: argparse.Namespace, ledger_file: Optional[Path] = None
) -> Optional[Dict[str, Any]]:
    """Load a workflow definition from --workflow JSON path, or sibling workflow.json, or None."""
    wf_path = getattr(args, "workflow", None)
    if wf_path:
        p = Path(wf_path)
        if not p.is_file():
            raise FileNotFoundError(f"workflow file not found: {wf_path}")
        data = json.loads(p.read_text(encoding="utf-8"))
        if (
            isinstance(data, dict)
            and "workflow" in data
            and isinstance(data["workflow"], dict)
        ):
            return data
        if not isinstance(data, dict):
            raise ValueError(f"workflow file must contain a JSON object: {wf_path}")
        return data

    if ledger_file is not None:
        sibling = ledger_file.parent / WORKFLOW_FILENAME
        if sibling.is_file():
            data = json.loads(sibling.read_text(encoding="utf-8"))
            if (
                isinstance(data, dict)
                and "workflow" in data
                and isinstance(data["workflow"], dict)
            ):
                return data
            if not isinstance(data, dict):
                raise ValueError(
                    f"workflow file must contain a JSON object: {sibling.name}"
                )
            return data

    return None


def _reconstruct_workflow_from_ledger(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Build a minimal workflow skeleton (id/steps/requirements) from ledger records.

    Used when no --workflow file is supplied: the ledger is authoritative, and step ids + requirement
    ids can be recovered from step_started, step_attempt, and requirement_set records. Dependency edges are unknown
    from the ledger alone, so the skeleton has no depends_on/gates (ledger-driven commands like status
    /resume/cancel/finalize do not need the DAG).
    """
    wf_id = "reconstructed"
    step_ids: List[str] = []
    seen_steps: set[str] = set()
    requirements: List[Dict[str, Any]] = []
    seen_reqs: set[str] = set()
    for rec in records:
        kind = rec.get("kind")
        if kind == "run":
            wf_id = (
                str(rec.get("workflow_digest", "reconstructed"))[:16] or "reconstructed"
            )
        elif kind in ("step_started", "step_attempt"):
            sid = str(rec.get("step", ""))
            if sid and sid not in seen_steps:
                seen_steps.add(sid)
                step_ids.append(sid)
        elif kind == "requirement_set":
            for req in rec.get("requirements", []):
                if isinstance(req, dict):
                    rid = req.get("id")
                    if rid and rid not in seen_reqs:
                        seen_reqs.add(rid)
                        requirements.append({"id": rid})
    steps = [
        {"id": sid, "action": "", "depends_on": [], "satisfies": []} for sid in step_ids
    ]
    return {"id": wf_id, "steps": steps, "requirements": requirements}


def _build_engine(
    args: argparse.Namespace, ledger_file: Path
) -> tuple[Optional[run_engine.RunEngine], List[Dict[str, Any]], int]:
    """Construct a RunEngine over a ledger. Returns (engine, records, exit_code)."""
    ledger_store = store.RunLedgerStore(ledger_file)
    try:
        records = ledger_store.read_records(verify=True)
    except store.NotALedgerError as exc:
        return None, [], _emit_not_a_ledger(args, exc)
    except store.LedgerCorruption as exc:
        return (
            None,
            [],
            _emit_error(
                args, f"ledger corruption detected: {exc}", EXIT_CORRUPTED_LEDGER
            ),
        )
    except Exception as exc:  # noqa: BLE001 - fail closed on any read failure
        return (
            None,
            [],
            _emit_error(args, f"failed to read ledger: {exc}", EXIT_INVALID_INVOCATION),
        )

    if not records:
        return None, [], _emit_error(args, "ledger is empty", EXIT_INVALID_INVOCATION)

    try:
        workflow = _load_workflow_arg(args, ledger_file=ledger_file)
    except (OSError, ValueError) as exc:
        return (
            None,
            records,
            _emit_error(
                args, f"failed to load workflow: {exc}", EXIT_INVALID_INVOCATION
            ),
        )

    run_rec = records[0] if records[0].get("kind") == "run" else {}
    if workflow is not None:
        expected_digest = str(run_rec.get("workflow_digest") or "")
        actual_digest = _workflow_digest(workflow)
        if expected_digest and actual_digest != expected_digest:
            raw_wf = getattr(args, "workflow", None)
            if raw_wf:
                wf_source = f"--workflow {Path(raw_wf).name if Path(raw_wf).is_absolute() else raw_wf}"
            else:
                wf_source = WORKFLOW_FILENAME
            return (
                None,
                records,
                _emit_error(
                    args,
                    f"workflow digest mismatch: ledger expects {expected_digest}, got {actual_digest} ({wf_source})",
                    EXIT_INVALID_INVOCATION,
                ),
            )

    if workflow is None:
        workflow = _reconstruct_workflow_from_ledger(records)

    run_id = str(run_rec.get("run_id") or "run-00000001")
    engine = run_engine.RunEngine(workflow, ledger_store, run_id=run_id)
    return engine, records, EXIT_OK


def rebuild_index(ledger_file: Union[str, Path]) -> List[Dict[str, Any]]:
    """Rebuild a per-run runtime INDEX (append-only JSONL) purely from the authoritative ledger.

    The ledger stays the source of truth; the index is a rebuildable projection (never SQLite). Each
    index row summarizes one ledger record so a caller can page state without replaying the chain.
    """
    ledger_store = store.RunLedgerStore(ledger_file)
    records = ledger_store.read_records(verify=True)
    index_rows: List[Dict[str, Any]] = []
    for rec in records:
        row: Dict[str, Any] = {
            "seq": rec.get("seq"),
            "kind": rec.get("kind"),
            "actor": rec.get("actor"),
        }
        kind = rec.get("kind")
        if kind == "step_attempt":
            row["step"] = rec.get("step")
            row["state"] = rec.get("state")
            row["attempt"] = rec.get("attempt")
        elif kind == "retry":
            row["retries_step"] = rec.get("retries_step")
            row["failure_class"] = rec.get("failure_class")
            row["idempotency_key"] = rec.get("idempotency_key")
        elif kind == "verifier_decision":
            row["requirement"] = rec.get("requirement")
            row["result"] = rec.get("result")
        elif kind == "terminal_transaction":
            row["terminal_status"] = rec.get("terminal_status")
        index_rows.append(row)
    return index_rows


def write_index(ledger_file: Union[str, Path], index_path: Union[str, Path]) -> Path:
    """Materialize the rebuilt index to an append-only JSONL file and return its path."""
    rows = rebuild_index(ledger_file)
    out = Path(index_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        for r in rows
    ]
    out.write_text(("\n".join(lines) + ("\n" if lines else "")), encoding="utf-8")
    return out


def _snapshot_payload(snapshot: run_engine.RunStateSnapshot) -> Dict[str, Any]:
    """Build an ANSI-free machine payload from a run state snapshot."""
    return {
        "run_id": snapshot.run_id,
        "run_state": snapshot.state,
        "workflow_id": snapshot.workflow_id,
        "record_count": snapshot.record_count,
        "steps": {
            sid: {
                "state": st.state,
                "attempts": st.attempts,
                "last_attempt_state": st.last_attempt_state,
            }
            for sid, st in sorted(snapshot.steps.items())
        },
        "approvals": dict(snapshot.approvals),
        "verifier_decisions": dict(snapshot.verifier_decisions),
        "cancellation_reason": snapshot.cancellation_reason,
    }


# ---- init ----------------------------------------------------------------------------------------


def _run_init(args: argparse.Namespace) -> int:
    """Initialize a new run ledger and write its header record.

    Writes exactly one conformant kind: "run" record at state_root(repo) / <run-id> / ledger.jsonl.
    """
    repo = resolve_verb_repo_root(getattr(args, "dir", None))

    # Validate --run-id before writing
    raw_run_id = getattr(args, "run_id", None)
    if raw_run_id is not None:
        if not run_ledger_schema.is_run_id(raw_run_id):
            return _emit_error(
                args,
                f"invalid run id '{raw_run_id}': must match {run_ledger_schema._RUN_ID_RE.pattern}",
                EXIT_INVALID_INVOCATION,
            )
        run_id = raw_run_id
    else:
        run_id = "run-" + secrets.token_hex(8)

    # Validate workflow before writing
    try:
        workflow = _load_workflow_arg(args)
    except (OSError, ValueError) as exc:
        return _emit_error(
            args, f"failed to load workflow: {exc}", EXIT_INVALID_INVOCATION
        )
    if workflow is None:
        return _emit_error(
            args,
            "workflow file must contain a JSON object",
            EXIT_INVALID_INVOCATION,
        )

    # Freeze workflow requirements before reserving directory
    try:
        frozen = run_freeze.freeze_workflow_requirements(workflow)
    except ValueError as exc:
        return _emit_error(
            args, f"failed to freeze requirements: {exc}", EXIT_INVALID_INVOCATION
        )

    # Reserve the directory race-safely
    run_dir = state_root(repo) / run_id
    run_dir_created = False
    try:
        run_dir.mkdir(parents=True, exist_ok=False)
        run_dir_created = True
    except FileExistsError:
        return _emit_error(
            args, f"run directory already exists: {run_dir}", EXIT_OPERATIONAL
        )
    except OSError as exc:
        return _emit_error(
            args, f"failed to create run directory: {exc}", EXIT_OPERATIONAL
        )

    ledger_path = run_dir / store.LEDGER_FILENAME
    workflow_path = run_dir / WORKFLOW_FILENAME
    try:
        workflow_digest = _workflow_digest(workflow)
        requirement_digest = frozen.requirement_digest
        head = evidence.get_git_head(repo)
        repo_name = repo.name

        header = {
            "schema_version": run_ledger_schema.LEDGER_SCHEMA_VERSION,
            "kind": "run",
            "run_id": run_id,
            "actor": "runtime",
            "parent": "",
            "workflow_digest": workflow_digest,
            "requirement_digest": requirement_digest,
            "repo": repo_name,
            "head": head,
        }

        req_set_rec = run_freeze.requirement_set_record(
            run_id=run_id,
            seq=1,
            actor="runtime",
            timestamp="",
            parent="",
            frozen=frozen,
        )

        # Persist canonical workflow JSON beside ledger.jsonl before appending header
        wf_content = (
            json.dumps(workflow, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
        )
        artifact_core.atomic_write(workflow_path, wf_content)

        ledger_store = store.RunLedgerStore(ledger_path)
        with ledger_store.writer_lock():
            ledger_store.append_held(header)
            ledger_store.append_held(req_set_rec)
    except Exception as exc:
        if run_dir_created:
            shutil.rmtree(run_dir, ignore_errors=True)
        return _emit_error(
            args, f"failed to initialize run ledger: {exc}", EXIT_OPERATIONAL
        )

    # Emit output
    if getattr(args, "agent", False) or getattr(args, "as_agent", False):
        rel_ledger = agent_schema.normalize_repo_path(ledger_path, repo)
        rec = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": "run init",
            "exit": EXIT_OK,
            "outcome": "ok",
            "verified": True,
            "complete": True,
            "run_id": run_id,
            "ledger": rel_ledger,
        }
        # Honor the shared --fields projection (22nac-bux76 / 44hah-her20 E-01), normalizing a
        # comma-separated string the same way cli._emit_config_agent_record does.
        fields = getattr(args, "fields", None)
        if fields:
            if isinstance(fields, str):
                fields = [f.strip() for f in fields.split(",") if f.strip()]
            rec = agent_schema.filter_record_fields(rec, fields)
        sys.stdout.write(agent_schema.render_guarded_jsonl_record(rec))
        return EXIT_OK
    elif getattr(args, "json", False) or getattr(args, "as_json", False):
        rel_ledger = agent_schema.normalize_repo_path(ledger_path, repo)
        rec = {
            "schema": agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": "run init",
            "exit": EXIT_OK,
            "outcome": "ok",
            "verified": True,
            "complete": True,
            "run_id": run_id,
            "ledger": rel_ledger,
        }
        print(json.dumps(rec, sort_keys=True, indent=2, ensure_ascii=False))
        return EXIT_OK
    else:
        _print_human(f"Initialized run {run_id}")
        _print_human(f"Ledger: {ledger_path}")
        return EXIT_OK


# ---- start ---------------------------------------------------------------------------------------


def _run_start(args: argparse.Namespace) -> int:
    """Release + start a runnable step (pending -> runnable -> running) through the engine."""
    ledger_file, code = _resolve_or_error(args)
    if ledger_file is None:
        return code
    engine, _records, code = _build_engine(args, ledger_file)
    if engine is None:
        return code

    step_id = getattr(args, "step", None)
    if not step_id:
        return _emit_error(
            args, "start requires --step <step-id>", EXIT_INVALID_INVOCATION
        )
    actor = getattr(args, "actor", None) or "runtime"

    try:
        runnable_ids = {s.step_id for s in engine.get_runnable_steps()}
        step = engine.reconstruct_state().steps.get(step_id)
        if step is None:
            return _emit_error(
                args, f"unknown step '{step_id}'", EXIT_INVALID_INVOCATION
            )
        if step.state == run_state.STATE_PENDING and step_id not in runnable_ids:
            return _emit_error(
                args,
                f"step '{step_id}' is not runnable (unsatisfied dependencies or gates)",
                EXIT_BLOCKED,
            )
        if step.state == run_state.STATE_PENDING:
            engine.release_step(step_id, actor=actor)
        engine.start_step(step_id, actor=actor)
    except store.LedgerLockError as exc:
        return _emit_error(args, f"lock contention: {exc}", EXIT_OPERATIONAL)
    except run_state.RunStateError as exc:
        return _emit_error(
            args, f"illegal/unauthorized transition: {exc}", EXIT_OPERATIONAL
        )
    except store.LedgerCorruption as exc:
        return _emit_error(args, f"ledger corruption: {exc}", EXIT_CORRUPTED_LEDGER)

    snapshot = engine.reconstruct_state()
    if _machine(args):
        payload = _snapshot_payload(snapshot)
        payload["started_step"] = step_id
        _emit_result(args, payload, EXIT_OK)
    else:
        _print_human(f"Started step {step_id} (state: {snapshot.steps[step_id].state})")
    return EXIT_OK


# ---- next ----------------------------------------------------------------------------------------


def _run_next(args: argparse.Namespace) -> int:
    """List the currently runnable steps according to the DAG and gate approvals."""
    ledger_file, code = _resolve_or_error(args)
    if ledger_file is None:
        return code
    engine, _records, code = _build_engine(args, ledger_file)
    if engine is None:
        return code

    try:
        snapshot = engine.reconstruct_state()
        runnable = engine.get_runnable_steps()
    except store.LedgerCorruption as exc:
        return _emit_error(args, f"ledger corruption: {exc}", EXIT_CORRUPTED_LEDGER)

    runnable_ids = [s.step_id for s in runnable]
    terminal = snapshot.state in run_state.TERMINAL_STATES
    rc = EXIT_OK if (terminal or runnable_ids) else EXIT_BLOCKED

    if _machine(args):
        _emit_result(
            args,
            {
                "run_id": snapshot.run_id,
                "run_state": snapshot.state,
                "runnable_steps": runnable_ids,
                "terminal": terminal,
            },
            rc,
        )
    else:
        if terminal:
            _print_human(
                f"Run {snapshot.run_id} is terminal ({snapshot.state}); no runnable steps."
            )
        elif runnable_ids:
            _print_human("Runnable steps:")
            for sid in runnable_ids:
                _print_human(f"  - {sid}")
        else:
            _print_human(
                "No runnable steps (waiting on dependencies, gates, or verification)."
            )
    return rc


# ---- record --------------------------------------------------------------------------------------


def _run_record(args: argparse.Namespace) -> int:
    """Record a step attempt outcome (performed | blocked | failed) in the append-only ledger."""
    ledger_file, code = _resolve_or_error(args)
    if ledger_file is None:
        return code
    engine, _records, code = _build_engine(args, ledger_file)
    if engine is None:
        return code

    step_id = getattr(args, "step", None)
    outcome = getattr(args, "state", None)
    if not step_id or not outcome:
        return _emit_error(
            args,
            "record requires --step <step-id> --state <performed|blocked|failed>",
            EXIT_INVALID_INVOCATION,
        )
    from agent_workflows import run_ledger_schema as _schema

    if outcome not in _schema.ATTEMPT_STATES:
        return _emit_error(
            args,
            f"invalid --state '{outcome}'; must be one of {sorted(_schema.ATTEMPT_STATES)}",
            EXIT_INVALID_INVOCATION,
        )
    actor = getattr(args, "actor", None) or "executor"

    try:
        # Advance a runnable step through pending -> runnable -> running before recording the
        # outcome, so a single CLI invocation records both a durable step_started and step_attempt.
        step = engine.reconstruct_state().steps.get(step_id)
        if step is None:
            return _emit_error(
                args, f"unknown step '{step_id}'", EXIT_INVALID_INVOCATION
            )
        if step.state == run_state.STATE_PENDING:
            runnable_ids = {s.step_id for s in engine.get_runnable_steps()}
            if step_id not in runnable_ids:
                return _emit_error(
                    args,
                    f"step '{step_id}' is not runnable (unsatisfied dependencies or gates)",
                    EXIT_BLOCKED,
                )
            engine.release_step(step_id, actor="runtime")
            engine.start_step(step_id, actor="runtime")
        # The engine's record_step_attempt takes the store's single-writer lock internally.
        engine.record_step_attempt(step_id, state=outcome, actor=actor)
    except KeyError:
        return _emit_error(args, f"unknown step '{step_id}'", EXIT_INVALID_INVOCATION)
    except store.LedgerLockError as exc:
        return _emit_error(args, f"lock contention: {exc}", EXIT_OPERATIONAL)
    except run_state.RunStateError as exc:
        return _emit_error(
            args, f"illegal/unauthorized transition: {exc}", EXIT_OPERATIONAL
        )
    except store.LedgerCorruption as exc:
        return _emit_error(args, f"ledger corruption: {exc}", EXIT_CORRUPTED_LEDGER)

    rc = (
        EXIT_BLOCKED
        if outcome in (run_state.STATE_FAILED, run_state.STATE_BLOCKED)
        else EXIT_OK
    )
    snapshot = engine.reconstruct_state()
    if _machine(args):
        payload = _snapshot_payload(snapshot)
        payload["recorded"] = {"step": step_id, "state": outcome}
        _emit_result(args, payload, rc)
    else:
        _print_human(f"Recorded attempt: {step_id} -> {outcome}")
    return rc


# ---- resume --------------------------------------------------------------------------------------


def _run_resume(args: argparse.Namespace) -> int:
    """Reconstruct run state from the ledger and report what may safely proceed.

    Refuses to advance when a side effect was interrupted mid-flight (unknown_outcome).
    """
    ledger_file, code = _resolve_or_error(args)
    if ledger_file is None:
        return code
    engine, _records, code = _build_engine(args, ledger_file)
    if engine is None:
        return code

    try:
        report = run_recovery.resume(engine)
    except run_recovery.UnknownOutcomeError as exc:
        unknown = run_recovery.detect_unknown_outcomes(engine)
        if _machine(args):
            _emit_machine(
                args,
                {
                    "ok": False,
                    "error": str(exc),
                    "condition": run_recovery.UNKNOWN_OUTCOME,
                    "unknown_outcome_steps": list(unknown),
                    "exit_code": EXIT_BLOCKED,
                },
            )
        else:
            _print_human(f"error: {exc}")
            _print_human(f"  reconcile these steps before resuming: {list(unknown)}")
        return EXIT_BLOCKED
    except store.LedgerCorruption as exc:
        return _emit_error(args, f"ledger corruption: {exc}", EXIT_CORRUPTED_LEDGER)

    if _machine(args):
        _emit_result(
            args,
            {
                "run_id": report.run_id,
                "run_state": report.run_state,
                "resumable_steps": list(report.resumable_steps),
                "unknown_outcome_steps": list(report.unknown_outcome_steps),
                "terminal": report.terminal,
            },
            EXIT_OK,
        )
    else:
        _print_human(f"Run {report.run_id} state: {report.run_state}")
        if report.terminal:
            _print_human("Run is terminal; nothing to resume.")
        elif report.resumable_steps:
            _print_human("Resumable steps:")
            for sid in report.resumable_steps:
                _print_human(f"  - {sid}")
        else:
            _print_human(
                "No resumable steps (waiting on dependencies, gates, or verification)."
            )
    return EXIT_OK


# ---- cancel --------------------------------------------------------------------------------------


def _run_cancel(args: argparse.Namespace) -> int:
    """Cancel an active run (records a terminal cancellation transaction)."""
    ledger_file, code = _resolve_or_error(args)
    if ledger_file is None:
        return code
    engine, _records, code = _build_engine(args, ledger_file)
    if engine is None:
        return code

    actor = getattr(args, "actor", None) or "coordinator"
    reason = getattr(args, "reason", None) or "cancelled"

    try:
        # cancel_run takes the store's single-writer lock internally.
        snapshot = run_recovery.cancel(engine, reason=reason, actor=actor)
    except store.LedgerLockError as exc:
        return _emit_error(args, f"lock contention: {exc}", EXIT_OPERATIONAL)
    except run_state.RunStateError as exc:
        return _emit_error(
            args, f"illegal/unauthorized cancellation: {exc}", EXIT_OPERATIONAL
        )
    except store.LedgerCorruption as exc:
        return _emit_error(args, f"ledger corruption: {exc}", EXIT_CORRUPTED_LEDGER)

    if _machine(args):
        payload = _snapshot_payload(snapshot)
        payload["cancelled"] = True
        _emit_result(args, payload, EXIT_OK)
    else:
        _print_human(f"Cancelled run {snapshot.run_id} (reason: {reason})")
    return EXIT_OK


# ---- status --------------------------------------------------------------------------------------


def _run_status(args: argparse.Namespace) -> int:
    """Report reconstructed run + step state from the ledger (mutating-family status view)."""
    ledger_file, code = _resolve_or_error(args)
    if ledger_file is None:
        return code
    engine, _records, code = _build_engine(args, ledger_file)
    if engine is None:
        return code

    try:
        snapshot = engine.reconstruct_state()
    except store.LedgerCorruption as exc:
        return _emit_error(args, f"ledger corruption: {exc}", EXIT_CORRUPTED_LEDGER)

    if snapshot.state == run_state.STATE_COMPLETE:
        rc = EXIT_OK
    elif snapshot.state == run_state.STATE_CANCELLED:
        rc = EXIT_BLOCKED
    else:
        rc = EXIT_INCOMPLETE

    if _machine(args):
        _emit_result(args, _snapshot_payload(snapshot), rc)
    else:
        _print_human(f"Run: {snapshot.run_id}")
        _print_human(f"State: {snapshot.state}")
        _print_human(f"Records: {snapshot.record_count}")
        _print_human("Steps:")
        for sid, st in sorted(snapshot.steps.items()):
            _print_human(f"  {sid}: {st.state} (attempts={st.attempts})")
        if snapshot.cancellation_reason:
            _print_human(f"Cancellation: {snapshot.cancellation_reason}")

    return rc


# ---- finalize ------------------------------------------------------------------------------------


def _run_finalize(args: argparse.Namespace) -> int:
    """Compute the Order-04 completion predicate and, if satisfied, record terminal completion.

    Requires COORDINATOR authority. Refuses an incomplete/invalid/unauthorized run. Succeeds (exit 0)
    only after the predicates pass and the terminal transaction is recorded.
    """
    ledger_file, code = _resolve_or_error(args)
    if ledger_file is None:
        return code
    engine, records, code = _build_engine(args, ledger_file)
    if engine is None:
        return code

    actor = getattr(args, "actor", None) or "coordinator"
    if actor != "coordinator":
        return _emit_error(
            args,
            f"finalize requires coordinator authority, got actor '{actor}'",
            EXIT_OPERATIONAL,
        )

    # 1. Evidence validity gate (distinct invalid-evidence class).
    evidence_val = evidence.validate_ledger_evidence(records)
    if not evidence_val.ok:
        if _machine(args):
            _emit_machine(
                args,
                {
                    "ok": False,
                    "error": "captured evidence is invalid",
                    "findings": [
                        {"code": f.code, "where": f.where, "message": f.message}
                        for f in evidence_val.findings
                    ],
                    "exit_code": EXIT_INVALID_EVIDENCE,
                },
            )
        else:
            _print_human("error: captured evidence is invalid; refusing to finalize")
            for f in evidence_val.findings:
                _print_human(f"  - {f.code} ({f.where}): {f.message}")
        return EXIT_INVALID_EVIDENCE

    # 2. Completion predicate gate (Order-04 predicate over the ledger).
    evaluation = evidence.evaluate_completion(records, coordinator_authority=True)
    if not evaluation.is_complete:
        if _machine(args):
            _emit_error(
                args,
                "run is incomplete; completion predicates not satisfied",
                EXIT_INCOMPLETE,
                extra={
                    "reasons": list(evaluation.reasons),
                    "predicates": {
                        name: {"satisfied": p.satisfied, "details": p.details}
                        for name, p in evaluation.predicates.items()
                    },
                },
            )
        else:
            _print_human("error: run is incomplete; refusing to finalize")
            for r in evaluation.reasons:
                _print_human(f"  - {r}")
        return EXIT_INCOMPLETE

    # 3. Record the terminal transaction through the engine (enforces verified -> complete + authority).
    #    complete_run takes the store's single-writer lock internally.
    try:
        snapshot = engine.complete_run(actor=actor)
    except run_state.UnauthorizedActorError as exc:
        return _emit_error(args, f"unauthorized completion: {exc}", EXIT_OPERATIONAL)
    except run_state.PredicateUnsatisfiedError as exc:
        return _emit_error(
            args, f"completion predicates failed: {exc}", EXIT_INCOMPLETE
        )
    except run_state.RunStateError as exc:
        return _emit_error(
            args, f"illegal completion transition: {exc}", EXIT_OPERATIONAL
        )
    except store.LedgerLockError as exc:
        return _emit_error(args, f"lock contention: {exc}", EXIT_OPERATIONAL)
    except store.LedgerCorruption as exc:
        return _emit_error(args, f"ledger corruption: {exc}", EXIT_CORRUPTED_LEDGER)

    if _machine(args):
        payload = _snapshot_payload(snapshot)
        payload["finalized"] = True
        payload["is_complete"] = True
        _emit_result(args, payload, EXIT_OK)
    else:
        _print_human(f"Finalized run {snapshot.run_id}: COMPLETE")
    return EXIT_OK


# ---- verify --------------------------------------------------------------------------------------


def _run_verify(args: argparse.Namespace) -> int:
    """Record an independent verifier decision for a requirement in the append-only ledger."""
    ledger_file, code = _resolve_or_error(args)
    if ledger_file is None:
        return code
    engine, records, code = _build_engine(args, ledger_file)
    if engine is None:
        return code

    req_id = getattr(args, "requirement", None)
    result = getattr(args, "result", None)
    if not req_id or not result:
        return _emit_error(
            args,
            "verify requires --requirement <req-id> --result <satisfied|partial|failed|not_verifiable>",
            EXIT_INVALID_INVOCATION,
        )

    if result not in run_ledger_schema.VERIFIER_RESULTS:
        return _emit_error(
            args,
            f"invalid --result '{result}'; must be one of {sorted(run_ledger_schema.VERIFIER_RESULTS)}",
            EXIT_INVALID_INVOCATION,
        )

    snapshot = engine.reconstruct_state()
    if snapshot.state in run_state.TERMINAL_STATES:
        return _emit_error(
            args,
            f"cannot record verifier decision on terminal run '{snapshot.run_id}' (state: {snapshot.state})",
            EXIT_OPERATIONAL,
        )

    frozen_req_ids = set()
    has_requirement_set = False
    for rec in records:
        if rec.get("kind") == "requirement_set":
            has_requirement_set = True
            for req in rec.get("requirements", []):
                if isinstance(req, dict) and "id" in req:
                    frozen_req_ids.add(req["id"])

    if not has_requirement_set:
        return _emit_error(
            args,
            "no frozen requirements defined in ledger",
            EXIT_INVALID_INVOCATION,
        )

    if req_id not in frozen_req_ids:
        return _emit_error(
            args,
            f"unknown requirement '{req_id}'",
            EXIT_INVALID_INVOCATION,
        )

    actor = getattr(args, "actor", None) or "verifier"

    try:
        engine.record_verifier_decision(req_id, result=result, actor=actor)
    except (run_state.RunStateError, store.LedgerLockError) as exc:
        return _emit_error(args, f"operational error: {exc}", EXIT_OPERATIONAL)
    except store.LedgerCorruption as exc:
        return _emit_error(args, f"ledger corruption: {exc}", EXIT_CORRUPTED_LEDGER)

    rc = EXIT_BLOCKED if result in ("partial", "failed", "not_verifiable") else EXIT_OK
    snapshot = engine.reconstruct_state()
    if _machine(args):
        payload = _snapshot_payload(snapshot)
        payload["recorded_decision"] = {
            "requirement": req_id,
            "result": result,
            "actor": actor,
        }
        _emit_result(args, payload, rc)
    else:
        _print_human(f"Recorded verifier decision: {req_id} -> {result}")

    return rc
