"""Host-neutral tracked and ad-hoc prompt execution (`aw prompt run` / `aw prompts run`)."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Callable, Optional

from agent_workflows import artifact_core as _core
from agent_workflows import prompts_index as _prompts_index
from agent_workflows import run_dispatch as _run_dispatch
from agent_workflows import runner_profiles as _runner_profiles
from agent_workflows.project_context import (
    project_records_dir,
    resolve_verb_repo_root,
)
from agent_workflows.term import Term

TERMINAL_PROMPT_STATUSES = frozenset({"executed", "superseded", "not-executed"})

_YAML_FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---(?:\r?\n|\Z)", re.DOTALL)
_LEADING_AW_COMMENT_RE = re.compile(
    r"\A(?:[ \t]*\r?\n)*<!--\s*aw-(?:managed-prompt|managed|prompt):.*?-->[ \t]*(?:\r?\n|\Z)",
    re.DOTALL,
)


@dataclass(frozen=True)
class TrackedPrompt:
    """Resolved metadata for a tracked prompt file under `.aw/records/prompts/`."""

    id6: str
    path: Path
    rel_path: str
    status: str
    prompt_kind: str
    set_id: str
    summary: str


def strip_prompt_record_headers(text: str) -> str:
    """Strip BOM, YAML front-matter mirror, and leading `aw-managed`/`aw-prompt` comments."""
    cleaned = text or ""
    if cleaned.startswith("\ufeff"):
        cleaned = cleaned[1:]
    m_fm = _YAML_FRONTMATTER_RE.match(cleaned)
    if m_fm:
        cleaned = cleaned[m_fm.end() :]
    while True:
        m_cmt = _LEADING_AW_COMMENT_RE.match(cleaned)
        if not m_cmt:
            break
        cleaned = cleaned[m_cmt.end() :]
    return cleaned.lstrip("\r\n")


def _prompts_dirs(repo_root: Path) -> list[Path]:
    root = Path(repo_root).resolve()
    candidates = [
        project_records_dir(root) / "prompts",
        root / ".aw" / "records" / "prompts",
        root / ".agents" / "prompts",
    ]
    out: list[Path] = []
    seen: set[Path] = set()
    for cand in candidates:
        try:
            res = cand.resolve()
        except OSError:
            continue
        if res.is_dir() and res not in seen:
            seen.add(res)
            out.append(res)
    return out


def discover_tracked_prompts(repo_root: Path) -> list[TrackedPrompt]:
    """Return every tracked prompt record under `.aw/records/prompts/`."""
    root = Path(repo_root).resolve()
    found: list[TrackedPrompt] = []
    seen_paths: set[Path] = set()
    for pdir in _prompts_dirs(root):
        entries, _drift, states = _prompts_index._scan_prompts_with_states(pdir)
        for entry in entries:
            if not entry.id6:
                continue
            abs_p = (pdir / entry.path).resolve()
            if abs_p in seen_paths or not abs_p.is_file():
                continue
            seen_paths.add(abs_p)
            st = states.get(abs_p)
            fields = getattr(st, "fields", None) if st is not None else None
            field_map = fields if isinstance(fields, dict) else {}
            status = (
                (getattr(st, "status", None) if st is not None else None)
                or entry.status
                or entry.disposition
                or abs_p.parent.name
            )
            prompt_kind = str(
                field_map.get("prompt_kind") or entry.kind or "run-once"
            ).strip()
            set_id = str(
                (getattr(st, "set_id", None) if st is not None else None)
                or field_map.get("set")
                or entry.set_id
                or ""
            ).strip()
            summary = str(
                (getattr(st, "short_description", None) if st is not None else None)
                or field_map.get("short_description")
                or entry.slug
                or ""
            ).strip()
            try:
                rel_repo = abs_p.relative_to(root).as_posix()
            except ValueError:
                rel_repo = abs_p.as_posix()
            found.append(
                TrackedPrompt(
                    id6=entry.id6,
                    path=abs_p,
                    rel_path=rel_repo,
                    status=str(status).strip().lower(),
                    prompt_kind=prompt_kind,
                    set_id=set_id,
                    summary=summary,
                )
            )
    return found


def resolve_tracked_prompt(repo_root: Path, selector: str) -> Optional[TrackedPrompt]:
    """Resolve `selector` (id6, filename, or path) to a unique TrackedPrompt, or None.

    Raises ``ValueError`` if the selector ambiguously matches multiple tracked prompts.
    """
    sel = str(selector or "").strip()
    if not sel:
        return None
    root = Path(repo_root).resolve()
    prompts = discover_tracked_prompts(root)
    if not prompts:
        return None

    # 1. Exact path match
    cand_paths = [Path(sel)]
    if not Path(sel).is_absolute():
        cand_paths.append(root / sel)
    for cp in cand_paths:
        try:
            cp_res = cp.resolve()
        except OSError:
            continue
        if cp_res.is_file():
            for tp in prompts:
                if tp.path == cp_res:
                    return tp

    # 2. Exact / normalized id6 match
    norm_id = _core.normalize_artifact_id_lookup(sel)
    if norm_id is not None:
        id_hits = [tp for tp in prompts if tp.id6 == norm_id]
        if len(id_hits) == 1:
            return id_hits[0]
        if len(id_hits) > 1:
            raise ValueError(
                f"Ambiguous prompt id '{sel}' matched: {', '.join(tp.rel_path for tp in id_hits)}"
            )

    # 3. Exact filename match
    fname_hits = [tp for tp in prompts if tp.path.name == sel or tp.rel_path == sel]
    if len(fname_hits) == 1:
        return fname_hits[0]
    if len(fname_hits) > 1:
        raise ValueError(
            f"Ambiguous prompt selector '{sel}' matched: {', '.join(tp.rel_path for tp in fname_hits)}"
        )

    # 4. Unique substring match on filename/rel_path (when non-trivial)
    if len(sel) >= 4:
        sub_hits = [tp for tp in prompts if sel in tp.path.name or sel in tp.rel_path]
        if len(sub_hits) == 1:
            return sub_hits[0]
        if len(sub_hits) > 1:
            raise ValueError(
                f"Ambiguous prompt selector '{sel}' matched multiple prompts: "
                f"{', '.join(tp.id6 for tp in sub_hits)}"
            )

    return None


def _prompt_adapter_for(runner: str) -> Callable[[list[str]], int]:
    canonical = _runner_profiles.canonical_runner(runner)
    if canonical == "oc":
        from agent_workflows.runners import oc

        return oc.main_prompt
    if canonical == "agy":
        from agent_workflows.runners import agy

        return agy.main_prompt
    if canonical == "kiro":
        from agent_workflows.runners import kiro

        return kiro.main_prompt
    if canonical == "codex":
        from agent_workflows.runners import codex

        return codex.main_prompt
    raise _run_dispatch.RunDispatchError(
        f"runner {canonical!r} does not have a prompt driver in this build "
        "(supported: oc, agy, kiro, codex)."
    )


def _build_host_prompt_argv(
    *,
    runner: str,
    repo_root: Path,
    prompt_file: Optional[Path],
    args: argparse.Namespace,
    profile_name: Optional[str],
    profile_cfg: _runner_profiles.ProfileConfig,
) -> list[str]:
    canonical = _runner_profiles.canonical_runner(runner)
    argv: list[str] = ["--repo", str(repo_root)]

    model_arg = getattr(args, "model", None)
    variant_arg = getattr(args, "variant", None)
    effort_arg = getattr(args, "effort", None)

    if canonical == "oc":
        if profile_name:
            argv += ["--as", profile_name]
        if model_arg:
            argv += ["--model", str(model_arg)]
        if variant_arg or effort_arg:
            argv += ["--variant", str(variant_arg or effort_arg)]
    elif canonical == "agy":
        if profile_name:
            argv += ["--as", profile_name]
        if model_arg:
            argv += ["--model", str(model_arg)]
        if effort_arg or variant_arg:
            argv += ["--effort", str(effort_arg or variant_arg)]
    elif canonical == "kiro":
        prof_model: Optional[str] = None
        prof_effort: Optional[str] = None
        if profile_name:
            prof = profile_cfg.get(profile_name)
            prof_model = prof.model
            prof_effort = prof.effort or prof.variant
        eff_model = model_arg or prof_model
        eff_effort = effort_arg or variant_arg or prof_effort
        if eff_model:
            argv += ["--model", str(eff_model)]
        if eff_effort:
            argv += ["--effort", str(eff_effort)]
        if getattr(args, "sandbox", False):
            argv.append("--sandbox")
    elif canonical == "codex":
        prof_model = None
        prof_effort = None
        if profile_name:
            prof = profile_cfg.get(profile_name)
            prof_model = prof.model
            prof_effort = prof.effort or prof.variant
        eff_model = model_arg or prof_model
        eff_effort = effort_arg or variant_arg or prof_effort
        if eff_model:
            argv += ["--model", str(eff_model)]
        if eff_effort:
            argv += ["--effort", str(eff_effort)]

    if getattr(args, "isolate_worktree", False):
        argv.append("--isolate-worktree")
    for extra_dir in getattr(args, "add_dir", None) or []:
        argv += ["--add-dir", str(extra_dir)]
    if getattr(args, "audit", False):
        argv.append("--audit")
    if getattr(args, "verify_only", False):
        argv.append("--verify-only")
    if getattr(args, "session", None):
        argv += ["--session", str(args.session)]
    if getattr(args, "continue_session", False):
        argv.append("--continue")
    if getattr(args, "timeout", None):
        argv += ["--timeout", str(args.timeout)]
    if getattr(args, "stall_timeout", None) is not None:
        argv += ["--stall-timeout", str(args.stall_timeout)]
    if getattr(args, "quiet", False):
        argv.append("--quiet")
    elif getattr(args, "raw", False):
        argv.append("--raw")
    verbose_n = int(getattr(args, "verbose", 0) or 0)
    if verbose_n > 0:
        argv.append("-" + ("v" * verbose_n))
    if getattr(args, "title_style", None):
        argv += ["--title-style", str(args.title_style)]

    if prompt_file is not None:
        argv += ["--file", str(prompt_file)]
    return argv


def run_prompt_command(
    args: argparse.Namespace,
    repo_root: Optional[Path] = None,
    term: Optional[Term] = None,
    *,
    adapter_resolver: Optional[Callable[[str], Callable[[list[str]], int]]] = None,
) -> int:
    """Execute a tracked `.prompt.md` record or ad-hoc prompt on the configured runner."""
    if term is None:
        term = Term()
    if repo_root is None:
        repo_root = resolve_verb_repo_root(getattr(args, "dir", None))
    repo_root = Path(repo_root).resolve()

    target = getattr(args, "target", None)
    file_arg = getattr(args, "file", None)
    text_arg = getattr(args, "text", None)
    verify_only = bool(getattr(args, "verify_only", False))

    provided_sources = sum(
        1 for v in (target, file_arg, text_arg) if v is not None and str(v) != ""
    )
    if verify_only:
        if provided_sources > 0:
            term.status(
                "fail",
                "aw prompt run: --verify-only cannot be combined with a prompt target, --file, or --text.",
            )
            return 2
    elif provided_sources == 0:
        term.status(
            "fail",
            "aw prompt run: specify a prompt id6/path, --file <path>, --text <text>, or '-' (stdin).",
        )
        return 2
    elif provided_sources > 1:
        term.status(
            "fail",
            "aw prompt run: pass only one prompt source (positional selector, --file, or --text).",
        )
        return 2

    tracked: Optional[TrackedPrompt] = None
    source_label = ""
    clean_text: Optional[str] = None

    if not verify_only:
        if text_arg is not None:
            clean_text = strip_prompt_record_headers(str(text_arg))
            source_label = "inline (--text)"
        elif file_arg is not None:
            fpath = Path(str(file_arg))
            if not fpath.is_absolute():
                fpath = (repo_root / fpath).resolve()
            else:
                fpath = fpath.resolve()
            if not fpath.is_file():
                term.status("fail", f"aw prompt run: file not found: {file_arg}")
                return 2
            try:
                tracked = resolve_tracked_prompt(repo_root, str(fpath))
            except ValueError as exc:
                term.status("fail", f"aw prompt run: {exc}")
                return 2
            clean_text = strip_prompt_record_headers(fpath.read_text(encoding="utf-8"))
            source_label = tracked.rel_path if tracked is not None else str(file_arg)
        elif str(target) == "-":
            clean_text = strip_prompt_record_headers(sys.stdin.read())
            source_label = "stdin (-)"
        else:
            sel = str(target)
            try:
                tracked = resolve_tracked_prompt(repo_root, sel)
            except ValueError as exc:
                term.status("fail", f"aw prompt run: {exc}")
                return 2
            if tracked is not None:
                if tracked.status in TERMINAL_PROMPT_STATUSES and not getattr(
                    args, "allow_terminal", False
                ):
                    term.status(
                        "fail",
                        f"aw prompt run: prompt {tracked.id6} is in terminal status "
                        f"'{tracked.status}' ({tracked.rel_path}); pass --allow-terminal to re-run.",
                    )
                    return 2
                if tracked.prompt_kind == "research":
                    term.status(
                        "info",
                        f"Prompt {tracked.id6} has kind 'research'; running as a single-model prompt turn.",
                    )
                clean_text = strip_prompt_record_headers(
                    tracked.path.read_text(encoding="utf-8")
                )
                source_label = f"{tracked.id6} ({tracked.rel_path})"
            else:
                fpath = Path(sel)
                if not fpath.is_absolute():
                    fpath = (repo_root / fpath).resolve()
                else:
                    fpath = fpath.resolve()
                if fpath.is_file():
                    clean_text = strip_prompt_record_headers(
                        fpath.read_text(encoding="utf-8")
                    )
                    source_label = sel
                else:
                    term.status(
                        "fail",
                        f"aw prompt run: no tracked prompt or file matched '{sel}'. "
                        "Pass a prompt id6/path, --file <path>, --text \"...\", or '-'.",
                    )
                    return 2

        if not (clean_text or "").strip():
            term.status(
                "fail",
                f"aw prompt run: prompt source '{source_label}' is empty after stripping headers.",
            )
            return 2

    # Resolve runner + profile through the shared runner_profiles / run_dispatch contract.
    host_arg = getattr(args, "host", None)
    profile_arg = getattr(args, "profile", None)
    try:
        cfg = _run_dispatch._load_config()
        resolved = _runner_profiles.resolve_for_state(
            cfg,
            "execute",
            host=host_arg,
            profile=profile_arg,
        )
        canonical_runner = _runner_profiles.canonical_runner(resolved.runner)
        adapter_fn = (
            adapter_resolver(canonical_runner)
            if adapter_resolver is not None
            else _prompt_adapter_for(canonical_runner)
        )
    except (_runner_profiles.RunnerProfileError, _run_dispatch.RunDispatchError) as exc:
        term.status("fail", f"aw prompt run: {exc}")
        return 2

    if getattr(args, "dry_run", False):
        term.status(
            "info",
            f"DRY-RUN: would run prompt {source_label or '--verify-only'} "
            f"via runner '{canonical_runner}'"
            + (
                f" (profile '{resolved.requested_profile}')"
                if resolved.requested_profile
                else ""
            )
            + (
                " [isolated worktree]"
                if getattr(args, "isolate_worktree", False)
                else ""
            )
            + (
                " [mark-executed]"
                if (tracked is not None and getattr(args, "mark_executed", False))
                else ""
            ),
        )
        return 0

    tmp_prompt_path: Optional[Path] = None
    try:
        if clean_text is not None:
            fd, tmp_name = tempfile.mkstemp(prefix="aw-prompt-", suffix=".md")
            tmp_prompt_path = Path(tmp_name)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(clean_text)

        forwarded = _build_host_prompt_argv(
            runner=canonical_runner,
            repo_root=repo_root,
            prompt_file=tmp_prompt_path,
            args=args,
            profile_name=resolved.requested_profile,
            profile_cfg=cfg,
        )
        rc = adapter_fn(forwarded)
    finally:
        if tmp_prompt_path is not None:
            try:
                tmp_prompt_path.unlink(missing_ok=True)
            except OSError:
                pass

    from agent_workflows import runner_shared as _runner_shared

    transport_ok = rc in (0, _runner_shared.EXIT_PROMPT_TRANSPORT_OK)
    if transport_ok and tracked is not None and tracked.status == "pending":
        if getattr(args, "mark_executed", False):
            from agent_workflows import config as _config
            from agent_workflows import lifecycle_policy as _lifecycle_policy
            from agent_workflows import status_set

            _lifecycle_policy.assert_registered_site("prompt_run.mark_executed")
            prompt_actor = f"aw prompt run runner={canonical_runner}"
            policy_override = _lifecycle_policy.PolicyOverride(
                allow=tuple(
                    str(t)
                    for t in (getattr(args, "policy_allow", None) or ())
                    if str(t).strip()
                ),
                deny=tuple(
                    str(t)
                    for t in (getattr(args, "policy_deny", None) or ())
                    if str(t).strip()
                ),
            )
            policy_verdict = _lifecycle_policy.evaluate_transition(
                "prompt",
                tracked.status,
                "executed",
                _lifecycle_policy.ConditionState(is_automated=True),
                lambda: _config.read_lifecycle_automation_policy(repo_root),
                policy_override,
                actor=prompt_actor,
            )
            if not policy_verdict.permitted:
                term.status(
                    "fail",
                    f"aw prompt run: {status_set.format_policy_refusal(policy_verdict)}",
                )
                return 1

            set_args = argparse.Namespace(
                args=["executed", str(tracked.path)],
                dir=str(repo_root),
                actor=prompt_actor,
                message=getattr(args, "message", None)
                or f"executed via aw prompt run ({canonical_runner})",
                dry_run=False,
                yes=True,
                no_commit=True,
                policy_allow=list(policy_verdict.effective_overrides) or None,
                policy_deny=list(policy_override.deny) or None,
            )
            set_rc = status_set.run_set_command(
                ["executed", str(tracked.path)],
                scoped_type="prompts",
                repo_root=repo_root,
                args=set_args,
                term=term,
            )
            if set_rc != 0:
                return set_rc
        else:
            term.status(
                "info",
                f"Prompt {tracked.id6} finished (status remains '{tracked.status}'). "
                f"Next: aw prompt set executed {tracked.id6}",
            )

    return 0 if rc == _runner_shared.EXIT_PROMPT_TRANSPORT_OK else rc
