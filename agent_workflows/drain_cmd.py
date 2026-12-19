"""Autonomous repository queue drainer CLI (`aw drain`).

Loads the canonical `drain` workflow body (preferring the target repository's
installed `.aw/system/workflows/drain/drain.md` and falling back to the
packaged workflow tree), prepends explicit session invocation parameters, and
dispatches through `agent_workflows.prompt_run.run_prompt_command` onto any
configured `aw` runner (`oc`, `agy`, `kiro`, etc.).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Callable, Optional, Sequence, Tuple

from agent_workflows import agent_schema as _agent_schema
from agent_workflows import attention as _attention
from agent_workflows import prompt_run as _prompt_run
from agent_workflows import run_dispatch as _run_dispatch
from agent_workflows import runner_profiles as _runner_profiles
from agent_workflows._compat import packaged_source_root
from agent_workflows.project_context import (
    project_system_dir,
    resolve_verb_repo_root,
)
from agent_workflows.term import Term

DRAIN_WORKFLOW_REL = Path("workflows") / "drain" / "drain.md"


def load_drain_workflow_text(repo_root: Path) -> Tuple[str, Path]:
    """Return `(body_text, source_path)` for the canonical `drain` workflow.

    Prefers the target repository's installed `.aw/system/workflows/drain/drain.md`
    (or legacy `.agents/workflows/drain/drain.md`) and falls back to the packaged
    source tree so `aw drain` works even in repositories that have not yet re-run
    `aw install`.
    """
    root = Path(repo_root).resolve()
    candidates = [
        project_system_dir(root) / DRAIN_WORKFLOW_REL,
        root / ".aw" / "system" / DRAIN_WORKFLOW_REL,
        root / ".agents" / DRAIN_WORKFLOW_REL,
    ]
    pkg_root = packaged_source_root()
    if pkg_root is not None:
        candidates.append(pkg_root / DRAIN_WORKFLOW_REL)
    candidates.append(
        Path(__file__).resolve().parent.parent / ".aw" / "system" / DRAIN_WORKFLOW_REL
    )
    for cand in candidates:
        if cand.is_file():
            return cand.read_text(encoding="utf-8"), cand
    raise FileNotFoundError(
        "Canonical drain workflow body not found in repository or packaged data "
        f"(checked: {', '.join(str(c) for c in candidates)})."
    )


def _split_csv_list(values: Optional[Sequence[str]]) -> list[str]:
    out: list[str] = []
    for item in values or ():
        for part in str(item).split(","):
            tok = part.strip()
            if tok:
                out.append(tok)
    return out


def _parse_fields_arg(args: argparse.Namespace) -> Optional[list[str]]:
    raw = getattr(args, "fields", None)
    if not raw:
        return None
    parts = [p.strip() for p in str(raw).split(",") if p.strip()]
    return parts or None


def _emit_structured(args: argparse.Namespace, record: dict[str, Any]) -> None:
    if getattr(args, "agent", False):
        projected = _agent_schema.filter_record_fields(record, _parse_fields_arg(args))
        line = _agent_schema.render_guarded_jsonl_record(projected)
        print(line, end="")
    else:
        print(json.dumps(record))


def render_drain_prompt(
    body_text: str,
    *,
    agent_tag: str,
    slice_filter: Optional[str] = None,
    include_prompts: bool = True,
    include_research: bool = False,
    research_roster: Optional[str] = None,
    research_with: Sequence[str] = (),
    research_synthesizer: Optional[str] = None,
    allow_approve: bool = False,
    allow_push: bool = False,
    resume_log: Optional[str] = None,
) -> str:
    """Wrap the canonical drain workflow body with explicit session parameters."""
    with_specs = _split_csv_list(research_with)
    research_enabled = bool(include_research or research_roster or with_specs)

    lines = [
        "## Session invocation parameters",
        "",
        "Honor these explicit operator parameters for this drain pass:",
        "",
        f"- `agent_tag`: `{agent_tag}`",
        f"- `slice_filter`: `{slice_filter}`"
        if slice_filter
        else "- `slice_filter`: `none` (all unclaimed actionable units)",
        f"- `include_prompts`: `{'true' if include_prompts else 'false'}` "
        "(pending operational prompts under `.aw/records/prompts/pending/`)",
        f"- `include_research`: `{'true' if research_enabled else 'false'}` "
        "(pending research prompts via `aw research run`)",
    ]
    if research_roster:
        lines.append(f"- `research_roster`: `{research_roster}`")
    if with_specs:
        lines.append(f"- `research_with`: `{', '.join(with_specs)}`")
    if research_synthesizer:
        lines.append(f"- `research_synthesizer`: `{research_synthesizer}`")
    lines.extend(
        [
            f"- `allow_approve`: `{'true' if allow_approve else 'false'}` "
            "(clean reviewed IPDs that passed every lifecycle gate without skipping approve and execute automatically; reviewed specs and gated approvals require `true`)",
            f"- `allow_push`: `{'true' if allow_push else 'false'}` "
            "(never run `git push` unless `true`)",
        ]
    )
    if resume_log:
        lines.append(f"- `resume_log`: `{resume_log}`")
    lines.extend(["", "---", "", body_text.lstrip("\r\n")])
    return "\n".join(lines)


def _summarize_pending_queue(repo_root: Path) -> dict[str, Any]:
    """Collect a lightweight read-only snapshot of actionable work and pending prompts."""
    prompts = _prompt_run.discover_tracked_prompts(repo_root)
    pending_prompts = [p for p in prompts if p.status == "pending"]
    research_prompts = [
        p for p in pending_prompts if "research" in (p.prompt_kind or "").lower()
    ]
    operational_prompts = [p for p in pending_prompts if p not in research_prompts]

    attention_counts: dict[str, int] = {}
    try:
        view = _attention.build_attention_view(repo_root)
        items = view.get("items", []) if isinstance(view, dict) else []
        for it in items:
            if not isinstance(it, dict):
                continue
            cls = str(it.get("class") or "unknown")
            attention_counts[cls] = attention_counts.get(cls, 0) + 1
    except Exception:
        attention_counts = {}

    return {
        "attention_counts": attention_counts,
        "pending_operational_prompts": len(operational_prompts),
        "pending_research_prompts": len(research_prompts),
    }


def _resolve_preview_runner(
    args: argparse.Namespace,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Best-effort resolution of `(runner, profile_name, error)` for `--dry-run` / default tag."""
    try:
        cfg = _run_dispatch._load_config()
        res = _runner_profiles.resolve_for_state(
            cfg,
            "execute",
            profile=getattr(args, "profile", None),
            host=getattr(args, "host", None),
            model=getattr(args, "model", None),
            variant=getattr(args, "variant", None),
            effort=getattr(args, "effort", None),
        )
        return res.runner, res.requested_profile, None
    except (_runner_profiles.RunnerProfileError, _run_dispatch.RunDispatchError) as exc:
        return None, None, str(exc)


def run_drain_command(
    args: argparse.Namespace,
    repo_root: Optional[Path] = None,
    term: Optional[Term] = None,
    *,
    adapter_resolver: Optional[Callable[[str], Callable[[list[str]], int]]] = None,
) -> int:
    """Execute or preview the canonical `drain` workflow on the configured runner."""
    if term is None:
        term = Term()
    if repo_root is None:
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    repo_root = Path(repo_root).resolve()

    structured = bool(getattr(args, "agent", False) or getattr(args, "json", False))

    try:
        body_text, source_path = load_drain_workflow_text(repo_root)
    except FileNotFoundError as exc:
        if structured:
            _emit_structured(
                args,
                {
                    "schema": _agent_schema.SCHEMA_VERSION,
                    "kind": "result",
                    "cmd": "drain",
                    "outcome": "error",
                    "exit": 2,
                    "verified": False,
                    "complete": False,
                    "evidence": ["drain-workflow-missing"],
                    "next": "aw install .",
                    "error": str(exc),
                },
            )
        else:
            term.status("error", str(exc))
        return 2

    slice_filter = getattr(args, "slice_filter", None) or getattr(args, "scope", None)
    include_prompts = bool(getattr(args, "include_prompts", True))
    include_research = bool(getattr(args, "include_research", False))
    research_roster = getattr(args, "research_roster", None)
    research_with = _split_csv_list(getattr(args, "research_with", None))
    research_synthesizer = getattr(args, "research_synthesizer", None)
    allow_approve = bool(getattr(args, "allow_approve", False))
    allow_push = bool(getattr(args, "allow_push", False))
    resume_log = getattr(args, "resume_log", None)
    print_prompt = bool(getattr(args, "print_prompt", False))
    dry_run = bool(getattr(args, "dry_run", False))

    resolved_runner, resolved_profile, resolve_err = _resolve_preview_runner(args)
    raw_tag = getattr(args, "agent_tag", None)
    if raw_tag and str(raw_tag).strip():
        agent_tag = str(raw_tag).strip()
    else:
        prefix = resolved_runner or "aw"
        agent_tag = f"{prefix}-{os.getpid()}"

    prompt_text = render_drain_prompt(
        body_text,
        agent_tag=agent_tag,
        slice_filter=slice_filter,
        include_prompts=include_prompts,
        include_research=include_research,
        research_roster=research_roster,
        research_with=research_with,
        research_synthesizer=research_synthesizer,
        allow_approve=allow_approve,
        allow_push=allow_push,
        resume_log=resume_log,
    )

    if print_prompt:
        if structured:
            _emit_structured(
                args,
                {
                    "schema": _agent_schema.SCHEMA_VERSION,
                    "kind": "result",
                    "cmd": "drain",
                    "outcome": "clean",
                    "exit": 0,
                    "verified": True,
                    "complete": True,
                    "evidence": ["drain-prompt"],
                    "next": None,
                    "agent_tag": agent_tag,
                    "prompt": prompt_text,
                },
            )
        else:
            print(prompt_text)
        return 0

    if dry_run:
        queue_summary = _summarize_pending_queue(repo_root)
        research_enabled = bool(include_research or research_roster or research_with)
        if structured:
            _emit_structured(
                args,
                {
                    "schema": _agent_schema.SCHEMA_VERSION,
                    "kind": "result",
                    "cmd": "drain",
                    "outcome": "clean" if resolve_err is None else "cannot-run",
                    "exit": 0 if resolve_err is None else 2,
                    "verified": resolve_err is None,
                    "complete": resolve_err is None,
                    "evidence": ["drain-dry-run"],
                    "next": None
                    if resolve_err is None
                    else "aw drain --host <oc|agy|kiro>",
                    "dry_run": True,
                    "agent_tag": agent_tag,
                    "runner": resolved_runner,
                    "profile": resolved_profile,
                    "resolution_error": resolve_err,
                    "slice_filter": slice_filter,
                    "include_prompts": include_prompts,
                    "include_research": research_enabled,
                    "research_roster": research_roster,
                    "research_with": research_with,
                    "research_synthesizer": research_synthesizer,
                    "allow_approve": allow_approve,
                    "allow_push": allow_push,
                    "queue": queue_summary,
                },
            )
            return 0 if resolve_err is None else 2

        term.heading("aw drain (dry-run)")
        term.kv("Repository", str(repo_root))
        term.kv("Workflow body", str(source_path))
        term.kv("Agent tag", agent_tag)
        term.kv(
            "Runner",
            f"{resolved_runner}"
            + (f" (profile: {resolved_profile})" if resolved_profile else "")
            if resolved_runner
            else f"unresolved ({resolve_err})",
        )
        term.kv("Slice filter", slice_filter or "(all)")
        term.kv("Pending prompts", "enabled" if include_prompts else "disabled")
        term.kv(
            "Research prompts",
            f"enabled (roster={research_roster or '-'}, with={','.join(research_with) or '-'})"
            if research_enabled
            else "triage only (pass --research-roster or --research-with to execute)",
        )
        term.kv("Allow approve", "yes" if allow_approve else "no")
        term.kv("Allow push", "yes" if allow_push else "no")
        term.kv(
            "Queue snapshot",
            f"attention={queue_summary['attention_counts']}, "
            f"pending_operational_prompts={queue_summary['pending_operational_prompts']}, "
            f"pending_research_prompts={queue_summary['pending_research_prompts']}",
        )
        return 0 if resolve_err is None else 2

    if resolve_err is not None and structured:
        _emit_structured(
            args,
            {
                "schema": _agent_schema.SCHEMA_VERSION,
                "kind": "result",
                "cmd": "drain",
                "outcome": "cannot-run",
                "exit": 2,
                "verified": False,
                "complete": False,
                "evidence": ["drain-runner-unresolved"],
                "next": "aw drain --host <oc|agy|kiro>",
                "error": resolve_err,
            },
        )
        return 2

    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            prefix="aw-drain-prompt-",
            suffix=".md",
            delete=False,
        ) as tf:
            tf.write(prompt_text)
            tmp_path = Path(tf.name)

        prompt_ns = argparse.Namespace(
            target=None,
            file=str(tmp_path),
            text=None,
            dir=str(repo_root),
            host=getattr(args, "host", None),
            profile=getattr(args, "profile", None),
            model=getattr(args, "model", None),
            variant=getattr(args, "variant", None),
            effort=getattr(args, "effort", None),
            isolate_worktree=bool(getattr(args, "isolate_worktree", False)),
            add_dir=getattr(args, "add_dir", None),
            sandbox=bool(getattr(args, "sandbox", False)),
            audit=False,
            verify_only=False,
            session=getattr(args, "session", None),
            continue_session=bool(getattr(args, "continue_session", False)),
            timeout=getattr(args, "timeout", None),
            stall_timeout=getattr(args, "stall_timeout", None),
            quiet=bool(getattr(args, "quiet", False)),
            raw=bool(getattr(args, "raw", False)),
            verbose=int(getattr(args, "verbose", 0) or 0),
            title_style=getattr(args, "title_style", None),
            mark_executed=False,
            allow_terminal=False,
            message=None,
            dry_run=False,
            json=bool(getattr(args, "json", False)),
            agent=bool(getattr(args, "agent", False)),
        )
        rc = _prompt_run.run_prompt_command(
            prompt_ns,
            repo_root=repo_root,
            term=term,
            adapter_resolver=adapter_resolver,
        )
        if structured:
            _emit_structured(
                args,
                {
                    "schema": _agent_schema.SCHEMA_VERSION,
                    "kind": "result",
                    "cmd": "drain",
                    "outcome": "clean" if rc == 0 else "error",
                    "exit": rc,
                    "verified": rc == 0,
                    "complete": rc == 0,
                    "evidence": [f"drain-runner:{resolved_runner or 'unknown'}"],
                    "next": None,
                    "agent_tag": agent_tag,
                    "runner": resolved_runner,
                },
            )
        return rc
    finally:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
