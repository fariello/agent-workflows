"""CLI adapter and aw.agent/v1 machine protocol renderer for ``aw synth``.

Implements specification ``37jip-mej96`` Sections 3.2, 3.6, 4.12, and 8.3
(requirements R-09, R-19a, R-88, R-100, R-101, R-102, R-103) and plan ``12boz-zix68``.

Responsibilities:
- Dispatch all nineteen leaves of the ``aw synth`` command family (`spec`, `research`,
  `import`, `status`, `list`, `findings`, `resume`, `accept`, `reject`, `decide`,
  `cancel`, `finalize`, `config show|init|set|unset|roster set|roster rm`, `prune`).
- Enforce exit codes ``0``, ``1``, and ``2`` only (R-100), carrying finer run states in
  ``state`` and preserving ``data.engine_exit`` when mapping reused run-family errors.
- Emit exactly one redacted, schema-validated ``aw.agent/v1`` ``result`` or ``error``
  JSON line on stdout under ``--agent`` (R-101), supporting ``--fields`` and ``--json``.
- Route stage-transition progress exclusively to stderr (`human` lines or validated
  ``aw.agent/v1`` ``item`` JSONL records under ``--progress jsonl``).
- Enforce the interactive TTY confirmation guard when ``--apply`` starts a run with
  worst-case dispatches ``W > 40`` (Section 8.3).
- Render accessible human output following the house render order without color-only
  signals (honoring ``--no-color``, ``NO_COLOR``, and non-TTY streams).
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, TextIO, Tuple

from agent_workflows import agent_schema as _agent_schema
from agent_workflows import config as _config
from agent_workflows import project_context as _project_context
from agent_workflows import term as _term_mod
from agent_workflows.result_types import OutputContext, select_output

__all__ = [
    "TTY_DISPATCH_CONFIRM_THRESHOLD",
    "build_error_record",
    "dispatch_synth",
    "make_progress_emitter",
    "normalize_engine_result",
    "parse_duration_seconds",
    "render_human_record",
    "run_accept_cmd",
    "run_cancel_cmd",
    "run_config_init_cmd",
    "run_config_roster_rm_cmd",
    "run_config_roster_set_cmd",
    "run_config_set_cmd",
    "run_config_show_cmd",
    "run_config_unset_cmd",
    "run_decide_cmd",
    "run_findings_cmd",
    "run_finalize_cmd",
    "run_import_cmd",
    "run_list_cmd",
    "run_prune_cmd",
    "run_reject_cmd",
    "run_research_cmd",
    "run_resume_cmd",
    "run_spec_cmd",
    "run_status_cmd",
    "sanitize_machine_payload",
]

# Interactive TTY guard threshold from spec 37jip-mej96 Section 8.3.
TTY_DISPATCH_CONFIRM_THRESHOLD: int = 40

# Maximum allowed dispatch timeout (8 hours, matching lane_containment.MAX_TURN_TIMEOUT).
_MAX_DISPATCH_TIMEOUT_SECONDS: float = 8.0 * 3600.0

_DURATION_PART_RE = re.compile(r"(\d+(?:\.\d+)?)\s*([hms]?)", re.IGNORECASE)
_DURATION_FULL_RE = re.compile(r"^\s*(?:\d+(?:\.\d+)?\s*[hms]\s*)+$", re.IGNORECASE)

_PARTIAL_RUN_STATES: frozenset[str] = frozenset(
    {
        "waiting-for-human",
        "capped",
        "interrupted",
        "prepared",
        "cancelled",
        "superseded",
    }
)

_INTERNAL_ERROR_CODES: frozenset[str] = frozenset(
    {
        "internal-error",
        "corrupt-event-log",
        "corrupt-run-state",
        "receipt-missing",
        "unknown-journal-op",
    }
)


# --------------------------------------------------------------------------------------
# Context, duration, and path/redaction helpers
# --------------------------------------------------------------------------------------


def _resolve_repo_root(args: argparse.Namespace) -> Path:
    raw_dir = getattr(args, "dir", None)
    if raw_dir:
        return Path(raw_dir).resolve()
    return Path.cwd().resolve()


def _resolve_output_context(
    args: argparse.Namespace, context: Optional[OutputContext]
) -> OutputContext:
    if context is not None:
        return context
    return select_output(args)


def _resolve_term(
    args: argparse.Namespace,
    term: Optional[_term_mod.Term],
    out_ctx: OutputContext,
) -> _term_mod.Term:
    if term is not None:
        return term
    return _term_mod.Term(color=out_ctx.color, stream=out_ctx.stdout)


def parse_duration_seconds(raw: Any) -> float:
    """Parse ``--dispatch-timeout <dur>`` (e.g. ``90m``, ``45m``, ``2h``, ``1800``, ``1h30m``)."""
    from agent_workflows.synth_config import SynthConfigError

    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        val = float(raw)
    elif isinstance(raw, str):
        text = raw.strip()
        if not text:
            raise SynthConfigError(
                "invalid-timeout",
                "--dispatch-timeout must be a positive duration (for example 90m, 45m, 3600s)",
                exit_code=2,
            )
        try:
            val = float(text)
        except ValueError:
            if not _DURATION_FULL_RE.match(text):
                raise SynthConfigError(
                    "invalid-timeout",
                    f"invalid --dispatch-timeout {raw!r}; use seconds or suffixes s/m/h (for example 90m, 2h)",
                    exit_code=2,
                )
            total = 0.0
            for num_s, unit in _DURATION_PART_RE.findall(text):
                if not num_s:
                    continue
                mult = {"": 1.0, "s": 1.0, "m": 60.0, "h": 3600.0}[unit.lower()]
                total += float(num_s) * mult
            val = total
    else:
        raise SynthConfigError(
            "invalid-timeout",
            f"invalid --dispatch-timeout {raw!r}",
            exit_code=2,
        )

    if val <= 0:
        raise SynthConfigError(
            "invalid-timeout",
            f"--dispatch-timeout must be positive (got {raw!r})",
            exit_code=2,
        )
    if val > _MAX_DISPATCH_TIMEOUT_SECONDS:
        raise SynthConfigError(
            "invalid-timeout",
            f"--dispatch-timeout {raw!r} exceeds maximum 8h ({int(_MAX_DISPATCH_TIMEOUT_SECONDS)}s)",
            exit_code=2,
        )
    return val


def _validate_start_timeouts(
    args: argparse.Namespace,
) -> Tuple[Optional[float], Optional[int]]:
    """Validate optional ``--dispatch-timeout`` and ``--stall-timeout`` flags."""
    from agent_workflows.synth_config import SynthConfigError

    raw_dt = getattr(args, "dispatch_timeout", None)
    parsed_dt: Optional[float] = None
    if raw_dt is not None:
        parsed_dt = parse_duration_seconds(raw_dt)

    raw_st = getattr(args, "stall_timeout", None)
    parsed_st: Optional[int] = None
    if raw_st is not None:
        if isinstance(raw_st, bool) or not isinstance(raw_st, int) or raw_st < 0:
            raise SynthConfigError(
                "invalid-timeout",
                f"--stall-timeout must be a non-negative integer in seconds (got {raw_st!r})",
                exit_code=2,
            )
        parsed_st = int(raw_st)
    return parsed_dt, parsed_st


def _collect_sensitive_prefixes(repo_root: Optional[Path]) -> List[Tuple[str, str]]:
    """Collect absolute local prefixes to replace in machine-facing strings (R-88)."""
    pairs: List[Tuple[str, str]] = []
    seen: set[str] = set()

    def _add(path_val: Optional[Path | str], replacement: str) -> None:
        if not path_val:
            return
        candidates: List[str] = []
        raw_s = str(path_val)
        if raw_s:
            candidates.append(raw_s)
            candidates.append(raw_s.replace("\\", "/"))
        try:
            res_s = str(Path(path_val).resolve())
            candidates.append(res_s)
            candidates.append(res_s.replace("\\", "/"))
        except OSError:
            pass
        for cand in candidates:
            cleaned = cand.rstrip("/\\")
            if cleaned and cleaned != "/" and cleaned not in seen:
                seen.add(cleaned)
                pairs.append((cleaned, replacement))

    if repo_root is not None:
        _add(repo_root, ".")
    try:
        _add(_config.config_dir(), "<config_dir>")
    except Exception:
        pass
    for env_key, repl in (
        ("XDG_CONFIG_HOME", "<xdg_config>"),
        ("AW_HOME", "<aw_home>"),
        ("HOME", "~"),
    ):
        val = os.environ.get(env_key)
        if val:
            _add(val, repl)
    try:
        _add(Path.home(), "~")
    except Exception:
        pass

    # Longest prefix first so nested directories (e.g. config_dir under XDG_CONFIG_HOME)
    # replace before their parent directory.
    pairs.sort(key=lambda item: len(item[0]), reverse=True)
    return pairs


def _sanitize_string(text: str, prefixes: Sequence[Tuple[str, str]]) -> str:
    cleaned = _term_mod.strip_ansi(str(text))
    for prefix, repl in prefixes:
        if prefix in cleaned:
            if repl == ".":
                cleaned = cleaned.replace(prefix + "/", "").replace(prefix + "\\", "")
                cleaned = cleaned.replace(prefix, ".")
            else:
                cleaned = cleaned.replace(prefix, repl)
    return str(_agent_schema.redact_home_paths(cleaned))


def sanitize_machine_payload(
    value: Any,
    *,
    repo_root: Optional[Path] = None,
) -> Any:
    """Redact local paths, public-context keys, home paths, and ANSI escapes recursively (R-88, R-101)."""
    prefixes = _collect_sensitive_prefixes(repo_root)

    def _walk(obj: Any) -> Any:
        if isinstance(obj, str):
            return _sanitize_string(obj, prefixes)
        if isinstance(obj, Path):
            return _sanitize_string(str(obj), prefixes)
        if isinstance(obj, dict):
            redacted_ctx = _project_context.redact_public_context(obj)
            return {
                (_sanitize_string(k, prefixes) if isinstance(k, str) else k): _walk(v)
                for k, v in redacted_ctx.items()
            }
        if isinstance(obj, list):
            return [_walk(v) for v in obj]
        if isinstance(obj, tuple):
            return [_walk(v) for v in obj]
        return obj

    return _walk(value)


# --------------------------------------------------------------------------------------
# Protocol normalization (R-100, R-101, R-102, R-103)
# --------------------------------------------------------------------------------------


def _ensure_next_fields(
    cmd: str,
    next_cmd: Optional[str],
    next_actions: Optional[Sequence[str]],
    *,
    fallback: Optional[str] = None,
) -> Tuple[str, List[str]]:
    """Ensure every synth record carries non-empty ``next`` and ``next_actions`` (R-103)."""
    actions: List[str] = []
    if next_actions:
        for item in next_actions:
            s = str(item or "").strip()
            if s and s not in actions:
                actions.append(s)
    primary = str(next_cmd or "").strip()
    if primary and primary not in actions:
        actions.insert(0, primary)
    if not primary:
        if actions:
            primary = actions[0]
        else:
            primary = fallback or f"aw {cmd} --help"
            actions = [primary]
    return primary, actions


def _clamp_exit_and_preserve_engine_exit(
    raw_exit: int,
    data: Dict[str, Any],
    *,
    default_on_oob: int = 2,
) -> int:
    """Enforce exit codes in {0, 1, 2} only and preserve ``data.engine_exit`` on mapped codes (R-100, R-102)."""
    if raw_exit in (0, 1, 2):
        return int(raw_exit)
    data.setdefault("engine_exit", int(raw_exit))
    return default_on_oob


_RUN_LIFECYCLE_STATE_CMDS: frozenset[str] = frozenset(
    {
        "synth spec",
        "synth research",
        "synth resume",
        "synth status",
        "synth finalize",
    }
)


def normalize_engine_result(
    result: Any,
    *,
    cmd_override: Optional[str] = None,
    apply_state_mapping: Optional[bool] = None,
) -> Dict[str, Any]:
    """Convert a ``synth_engine.EngineResult`` into a normative ``aw.agent/v1`` record dict."""
    cmd = str(cmd_override or getattr(result, "cmd", "synth") or "synth")
    state = getattr(result, "state", None)
    raw_outcome = str(getattr(result, "outcome", "ok") or "ok")
    raw_exit = int(getattr(result, "exit_code", 0))
    applied = bool(getattr(result, "applied", False))
    warnings = list(getattr(result, "warnings", ()) or ())
    message = str(getattr(result, "message", "") or "")
    run_id = getattr(result, "run_id", None)
    set_id = getattr(result, "set_id", None)
    reason = getattr(result, "reason", None)
    data: Dict[str, Any] = copy.deepcopy(dict(getattr(result, "data", {}) or {}))
    plan = getattr(result, "plan", None)
    if plan is not None and "plan" not in data:
        data["plan"] = copy.deepcopy(plan)

    clamped_exit = _clamp_exit_and_preserve_engine_exit(raw_exit, data)
    primary_next, actions = _ensure_next_fields(
        cmd,
        getattr(result, "next", None),
        getattr(result, "next_actions", None),
    )

    kind = "result"
    outcome = raw_outcome
    exit_code = clamped_exit
    verified = bool(getattr(result, "verified", True))
    complete = bool(getattr(result, "complete", True))
    use_state_mapping = (
        apply_state_mapping
        if apply_state_mapping is not None
        else (cmd in _RUN_LIFECYCLE_STATE_CMDS)
    )

    if raw_outcome == "preview":
        kind = "result"
        outcome = "preview"
        exit_code = 0
        applied = False
        verified = True
        complete = False
    elif (use_state_mapping and state == "failed") or raw_outcome == "error":
        kind = "error"
        outcome = "error"
        exit_code = 2
        verified = False
        complete = False
    elif raw_outcome == "cannot-run" or clamped_exit == 2:
        kind = "error"
        outcome = "cannot-run"
        exit_code = 2
        verified = False
        complete = False
    elif use_state_mapping and state in _PARTIAL_RUN_STATES:
        kind = "result"
        outcome = "partial"
        exit_code = 1
        verified = True
        complete = False
    elif use_state_mapping and state == "finalized-with-limitations":
        kind = "result"
        outcome = "findings"
        exit_code = 1
        verified = True
        complete = True
    elif use_state_mapping and state == "ready-to-finalize":
        soft_lims = data.get("soft_limitations") or []
        open_mat = int(data.get("open_material_total") or 0)
        if (
            clamped_exit == 0
            and raw_outcome == "ok"
            and not warnings
            and not soft_lims
            and open_mat == 0
        ):
            kind = "result"
            outcome = "ok"
            exit_code = 0
            verified = True
            complete = True
        else:
            kind = "result"
            outcome = "findings"
            exit_code = 1
            verified = True
            complete = True
    elif use_state_mapping and state == "finalized-clean":
        kind = "result"
        outcome = "ok"
        exit_code = 0
        verified = True
        complete = True
    else:
        if clamped_exit == 0:
            kind = "result"
            outcome = "ok"
            exit_code = 0
            verified = True
            complete = True
        else:
            kind = "result"
            outcome = "partial" if raw_outcome == "partial" else "findings"
            exit_code = 1
            verified = True
            complete = False if outcome == "partial" else True

    rec: Dict[str, Any] = {
        "schema": _agent_schema.SCHEMA_VERSION,
        "kind": kind,
        "cmd": cmd,
        "outcome": outcome,
        "exit": exit_code,
        "verified": verified,
        "complete": complete,
        "applied": applied,
        "warnings": warnings,
        "next": primary_next,
        "next_actions": actions,
        "data": data,
    }
    if run_id is not None:
        rec["run"] = run_id
    if set_id is not None:
        rec["set_id"] = set_id
    if state is not None:
        rec["state"] = state
    if reason is not None:
        rec["reason"] = reason
    if "dispatches" in data and isinstance(data["dispatches"], Mapping):
        rec["dispatches"] = copy.deepcopy(dict(data["dispatches"]))
    if "loops" in data and isinstance(data["loops"], list):
        rec["loops"] = copy.deepcopy(data["loops"])
    if kind == "error":
        rec["error"] = message or f"{cmd} failed"
        if reason:
            rec["code"] = str(reason)
        elif data.get("code"):
            rec["code"] = str(data["code"])
        rec.pop("applied", None)
    else:
        if message:
            rec["message"] = message
    return rec


def build_error_record(
    cmd: str,
    code: str,
    message: str,
    *,
    outcome: str = "cannot-run",
    next_cmd: Optional[str] = None,
    next_actions: Optional[Sequence[str]] = None,
    data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build a conforming ``aw.agent/v1`` ``error`` record (exit 2, complete=False)."""
    eff_outcome = outcome if outcome in ("cannot-run", "error") else "cannot-run"
    primary_next, actions = _ensure_next_fields(cmd, next_cmd, next_actions)
    payload_data = copy.deepcopy(data) if data else {}
    if code and "code" not in payload_data:
        payload_data["code"] = code
    return {
        "schema": _agent_schema.SCHEMA_VERSION,
        "kind": "error",
        "cmd": cmd,
        "outcome": eff_outcome,
        "exit": 2,
        "verified": False,
        "complete": False,
        "code": code,
        "error": message,
        "warnings": [],
        "next": primary_next,
        "next_actions": actions,
        "data": payload_data,
    }


def _next_for_error_code(cmd: str, code: str) -> Tuple[str, List[str]]:
    if code == "no-roster-configured":
        return (
            "aw synth config init --apply",
            [
                "aw synth config init --apply",
                f"aw {cmd} <brief.md> --with <label>=<profile>:<token>",
            ],
        )
    if code in ("no-runs", "run-not-found"):
        return (
            "aw synth list",
            ["aw synth list", "aw synth spec <brief.md>"],
        )
    if code == "deferred-feature":
        return (
            f"aw {cmd} --help",
            [f"aw {cmd} --help"],
        )
    if code == "import-mode-missing":
        return (
            "aw synth import --help",
            [
                "aw synth import --kind spec --brief <brief.md> --candidate a=<file>",
                "aw synth import <run> --returns <manifest.json> --apply",
            ],
        )
    if code == "invalid-decide-mode":
        return (
            "aw synth decide --help",
            [
                "aw synth decide <run> <conflict-id> --choose <option> --message <text> --by-human",
                "aw synth decide <run> selection --choose <alt-id6|label|S-A|recommendation> --message <text> --by-human",
                "aw synth decide <run> <did> --recover-result <file> --apply",
                "aw synth decide <run> <did> --abandon-attempt --reason <text> --by-human --apply",
            ],
        )
    if code == "selection-pending":
        return (
            "aw synth decide <run> selection --choose <alt-id6|label|S-A|recommendation> --message <text> --by-human",
            [
                "aw synth decide <run> selection --choose <alt-id6|label|S-A|recommendation> --message <text> --by-human",
                "aw synth status <run>",
            ],
        )
    if code == "invalid-synthesizers":
        return (
            f"aw {cmd} --help",
            [
                f"aw {cmd} <brief.md> --synthesizers <label1>,<label2>",
                "aw synth config show",
            ],
        )
    if code == "conflicting-synthesizer-flags":
        return (
            f"aw {cmd} --help",
            [
                f"aw {cmd} <brief.md> --synthesizers <label1>,<label2>",
                f"aw {cmd} <brief.md> --role synthesize=<label>",
            ],
        )
    if code == "conflicting-selection-flags":
        return (
            f"aw {cmd} --help",
            [
                f"aw {cmd} <brief.md> --synthesizers <label1>,<label2> --selection-mode human",
                f"aw {cmd} <brief.md> --synthesizers <label1>,<label2> --role select=<label>",
            ],
        )
    if code == "invalid-selection-mode":
        return (
            f"aw {cmd} --help",
            [
                f"aw {cmd} <brief.md> --synthesizers <label1>,<label2> --selection-mode auto",
                f"aw {cmd} <brief.md> --synthesizers <label1>,<label2> --selection-mode human",
            ],
        )
    if code == "synthesizers-requires-multiple-sources":
        return (
            f"aw {cmd} --help",
            [
                f"aw {cmd} <brief.md> --with a=<profile>:<token> --with b=<profile>:<token> --synthesizers a,b",
                "aw synth config show",
            ],
        )
    if code == "selection-not-pending":
        return (
            "aw synth status <run>",
            [
                "aw synth status <run>",
                "aw synth list --active",
            ],
        )
    if code == "selection-already-decided":
        return (
            "aw synth resume <run> --apply",
            [
                "aw synth resume <run> --apply",
                "aw synth status <run>",
            ],
        )
    return (f"aw {cmd} --help", [f"aw {cmd} --help"])


def _record_from_exception(cmd: str, exc: Exception) -> Dict[str, Any]:
    from agent_workflows.project_context import ProjectContextError
    from agent_workflows.runner_profiles import RunnerProfileError
    from agent_workflows.synth_config import SynthConfigError

    if isinstance(exc, SynthConfigError):
        code = str(exc.code or "synth-error")
        detail = copy.deepcopy(dict(exc.detail or {}))
        raw_exit = getattr(exc, "exit_code", 2)
        if isinstance(raw_exit, int) and raw_exit not in (0, 1, 2):
            detail.setdefault("engine_exit", int(raw_exit))
        outcome = "error" if code in _INTERNAL_ERROR_CODES else "cannot-run"
        nxt, acts = _next_for_error_code(cmd, code)
        return build_error_record(
            cmd,
            code,
            str(exc.message or exc),
            outcome=outcome,
            next_cmd=nxt,
            next_actions=acts,
            data=detail,
        )

    if isinstance(exc, RunnerProfileError):
        nxt, acts = _next_for_error_code(cmd, "profile-unresolved")
        return build_error_record(
            cmd,
            "profile-unresolved",
            str(exc),
            outcome="cannot-run",
            next_cmd=nxt,
            next_actions=acts,
        )

    if isinstance(exc, ProjectContextError):
        nxt, acts = _next_for_error_code(cmd, "project-context-error")
        return build_error_record(
            cmd,
            "project-context-error",
            str(exc),
            outcome="cannot-run",
            next_cmd=nxt,
            next_actions=acts,
        )

    if isinstance(exc, subprocess.CalledProcessError):
        data: Dict[str, Any] = {}
        rc = getattr(exc, "returncode", None)
        if isinstance(rc, int):
            data["engine_exit"] = rc
        return build_error_record(
            cmd,
            "engine-subprocess-error",
            str(exc),
            outcome="error",
            next_cmd=f"aw {cmd} --help",
            data=data,
        )

    # Map reused run-family or custom exceptions carrying non-0/1/2 exit codes
    data_extra: Dict[str, Any] = {}
    for attr in ("engine_exit", "exit_code", "returncode"):
        val = getattr(exc, attr, None)
        if isinstance(val, int) and val not in (0, 1, 2):
            data_extra["engine_exit"] = val
            break
    err_code = str(getattr(exc, "code", "") or "internal-error")
    err_outcome = (
        "cannot-run" if data_extra and err_code != "internal-error" else "error"
    )
    return build_error_record(
        cmd,
        err_code,
        str(exc) or exc.__class__.__name__,
        outcome=err_outcome,
        next_cmd=f"aw {cmd} --help",
        data=data_extra,
    )


# --------------------------------------------------------------------------------------
# Progress emission on stderr (R-101)
# --------------------------------------------------------------------------------------


def make_progress_emitter(
    *,
    cmd: str,
    mode: str,
    stderr: TextIO,
    term: _term_mod.Term,
    repo_root: Optional[Path],
) -> Callable[[Dict[str, Any]], None]:
    """Build a stderr-only progress callback supporting ``human`` and ``jsonl`` (R-101)."""

    def _emit(payload: Dict[str, Any]) -> None:
        if mode == "jsonl":
            item: Dict[str, Any] = {
                "schema": _agent_schema.SCHEMA_VERSION,
                "kind": "item",
                "cmd": cmd,
                "run": payload.get("run"),
                "stage": payload.get("stage"),
                "doc": payload.get("doc"),
                "participant": payload.get("participant"),
                "event": payload.get("event"),
            }
            if payload.get("detail"):
                item["detail"] = payload["detail"]
            sanitized = sanitize_machine_payload(item, repo_root=repo_root)
            line = _agent_schema.render_guarded_jsonl_record(sanitized)
            try:
                stderr.write(line)
                stderr.flush()
            except (BrokenPipeError, OSError):
                pass
            return

        stage = str(payload.get("stage") or "synth")
        event = str(payload.get("event") or "")
        part = payload.get("participant")
        doc = payload.get("doc")
        bits: List[str] = [stage]
        if part:
            bits.append(str(part))
        if doc:
            bits.append(str(doc))
        if event:
            bits.append(event)
        detail = payload.get("detail")
        if isinstance(detail, Mapping) and detail:
            summary_pairs = [
                f"{k}={v}"
                for k, v in detail.items()
                if not isinstance(v, (dict, list)) and v is not None
            ]
            if summary_pairs:
                bits.append("(" + ", ".join(summary_pairs[:4]) + ")")
        tag = term.badge("INFO", "info") if term.color else "[INFO ]"
        line_text = f"{tag} {' '.join(bits)}\n"
        try:
            stderr.write(line_text)
            stderr.flush()
        except (BrokenPipeError, OSError):
            pass

    return _emit


# --------------------------------------------------------------------------------------
# Accessible human rendering (Section 8.3, E-01.4)
# --------------------------------------------------------------------------------------


def _human_banner_label(record: Mapping[str, Any]) -> Tuple[str, str]:
    """Return ``(status_key, word_label)`` so every state is named as an explicit word."""
    outcome = str(record.get("outcome") or "ok")
    state = str(record.get("state") or "")
    if outcome == "preview":
        return "preview", "PREVIEW"
    if outcome == "ok":
        return "ok", state.upper() if state else "OK"
    if outcome == "findings":
        return "findings", state.upper() if state else "FINDINGS"
    if outcome == "partial":
        if state == "capped":
            return "findings", "CAPPED"
        if state == "waiting-for-human":
            return "findings", "WAITING"
        return "findings", state.upper() if state else "PARTIAL"
    if outcome == "cannot-run":
        return "cannot-run", "CANNOT-RUN"
    return "error", "ERROR"


def render_human_record(
    record: Mapping[str, Any],
    *,
    term: _term_mod.Term,
) -> str:
    """Render any ``aw synth`` record in house human render order (Section 8.3).

    Order:
    1. Title
    2. Outcome banner (explicit state word; never color-only)
    3. Findings / warnings (with ``Fix:`` guidance)
    4. Changes / details (preview plan, status table, list, findings, config, finalize)
    5. Evidence
    6. Next actions
    """
    lines: List[str] = []
    cmd = str(record.get("cmd") or "synth")
    run_id = record.get("run")
    set_id = record.get("set_id")
    target = str(run_id or set_id or "")

    # 1. Title
    lines.append(term.format_title(cmd, target=target, width=80))

    # 2. Outcome banner
    status_key, label_word = _human_banner_label(record)
    summary = str(record.get("message") or record.get("error") or label_word)
    code = record.get("code")
    if record.get("kind") == "error" and code:
        summary = f"[{code}] {summary}"
    banner_detail = (
        f"{label_word}: {summary}" if label_word not in summary.upper() else summary
    )
    lines.append(term.format_outcome(status_key, banner_detail))

    raw_data = record.get("data")
    data: Mapping[str, Any] = raw_data if isinstance(raw_data, Mapping) else {}
    warnings = list(record.get("warnings") or [])
    state = str(record.get("state") or "")
    reason = record.get("reason")

    # 3. Findings & warnings
    finding_lines: List[str] = []
    if state == "capped":
        finding_lines.append(
            f"! CAPPED  run {run_id or ''} stopped ({reason or 'cap reached'})"
        )
        for lp in data.get("loops") or []:
            if isinstance(lp, Mapping) and int(lp.get("open_material") or 0) > 0:
                finding_lines.append(
                    f"  - {lp.get('doc')}: outcome={lp.get('outcome')} "
                    f"open_material={lp.get('open_material')}"
                )
        finding_lines.append(
            f"  Fix: {record.get('next') or 'aw synth findings last --open'}"
        )
    elif state == "waiting-for-human":
        wait_reason = str(
            reason or data.get("waiting_reason") or "human input required"
        )
        if wait_reason == "synthesis-selection-needed":
            finding_lines.append(
                "! WAITING  synthesis-selection-needed (choose one alternative synthesis)"
            )
            sel_info = (
                data.get("synthesis_selection")
                if isinstance(data.get("synthesis_selection"), Mapping)
                else {}
            )
            pending_alts = data.get("pending_alternatives")
            if not isinstance(pending_alts, list) and isinstance(sel_info, Mapping):
                pending_alts = sel_info.get("pending_alternatives")
            if isinstance(pending_alts, list):
                for alt in pending_alts:
                    if isinstance(alt, Mapping):
                        aid = alt.get("id6") or "?"
                        apart = alt.get("participant") or "?"
                        finding_lines.append(f"  - alternative {aid} ({apart})")
            sel_rec = data.get("selector_recommendation")
            if not sel_rec and isinstance(sel_info, Mapping):
                sel_rec = sel_info.get("recommendation") or sel_info.get(
                    "recommendation_blind_label"
                )
            if sel_rec:
                finding_lines.append(f"  - selector recommendation: {sel_rec}")
            sel_rat = (
                str(sel_info.get("rationale") or "").strip()
                if isinstance(sel_info, Mapping)
                else ""
            )
            if sel_rat:
                finding_lines.append(f"  - selector rationale: {sel_rat}")
            default_fix = (
                f"aw synth decide {run_id or '<run>'} selection "
                '--choose <alt-id6|label|S-A|recommendation> --message "<text>" --by-human'
            )
            finding_lines.append(f"  Fix: {record.get('next') or default_fix}")
        else:
            finding_lines.append(f"! WAITING  {wait_reason}")
            finding_lines.append(
                f"  Fix: {record.get('next') or 'aw synth status last'}"
            )

    for w in warnings:
        finding_lines.append(f"! WARNING  {w}")
        if w == "fixes-unverified" and run_id:
            finding_lines.append(
                f'  Fix: aw synth accept {run_id} <doc-id6> --by-human --message "<reason>"'
            )

    if isinstance(data.get("findings"), list) and data["findings"]:
        for f in data["findings"]:
            if not isinstance(f, Mapping):
                continue
            fid = f.get("id", "?")
            sev = str(f.get("severity") or "low").upper()
            disp = str(f.get("disposition") or "open")
            fmsg = str(f.get("summary") or f.get("detail") or f.get("message") or "")
            finding_lines.append(f"  - [{sev}] {fid} ({disp}): {fmsg}")
            rem = f.get("remedy") or f.get("fix")
            if rem:
                finding_lines.append(f"    Fix: {rem}")

    if isinstance(data.get("refused"), list) and data["refused"]:
        for rf in data["refused"]:
            if isinstance(rf, Mapping):
                finding_lines.append(
                    f"  - refused {rf.get('dispatch', '?')}: {rf.get('reason', 'invalid')}"
                )
                finding_lines.append(
                    "    Fix: verify outbox envelope, input_digest, and sha256"
                )

    if finding_lines:
        lines.append("")
        lines.append(term.format_section("Findings"))
        lines.extend(finding_lines)

    # 4. Changes / details
    detail_lines: List[str] = []
    preview_text = data.get("preview_text")
    if isinstance(preview_text, str) and preview_text.strip():
        detail_lines.extend(preview_text.rstrip().splitlines())
    elif isinstance(data.get("runs"), list):
        runs_list = data["runs"]
        if not runs_list:
            detail_lines.append("  (no synth runs)")
        else:
            for r in runs_list:
                if not isinstance(r, Mapping):
                    continue
                lock_tag = " [locked]" if r.get("locked") else ""
                detail_lines.append(
                    f"  - {r.get('run_id', '?')}  state={r.get('state', '?')}  "
                    f"kind={r.get('kind', '?')}  set={r.get('set_id', '?')}{lock_tag}"
                )
    elif isinstance(data.get("eligible"), list) or isinstance(
        data.get("deleted"), list
    ):
        if data.get("deleted"):
            for d in data["deleted"]:
                if isinstance(d, Mapping):
                    detail_lines.append(
                        f"  - deleted {d.get('run_id')} ({d.get('state')})"
                    )
        elif data.get("eligible"):
            for e in data["eligible"]:
                if isinstance(e, Mapping):
                    detail_lines.append(
                        f"  - would delete {e.get('run_id')} ({e.get('state')}, age={e.get('age_days')}d)"
                    )
    elif "preferences" in data and "preferences_present" in data:
        detail_lines.append(
            f"  Preferences  {data.get('preferences_path', '<config_dir>/synth-preferences.json')} "
            f"({'present' if data.get('preferences_present') else 'not created'})"
        )
        prefs = data.get("preferences") or {}
        if isinstance(prefs, Mapping):
            rosters = prefs.get("rosters") or {}
            defaults = prefs.get("defaults") or {}
            detail_lines.append(
                f"  Default roster  {defaults.get('roster') or '(none)'}"
            )
            detail_lines.append(
                f"  Rosters  {', '.join(sorted(rosters.keys())) if isinstance(rosters, Mapping) and rosters else '(none)'}"
            )
        detail_lines.append(
            f"  Project policy  {'present' if data.get('policy_present') else 'default'}"
        )
        if isinstance(data.get("proposals"), list) and data["proposals"]:
            for prop in data["proposals"]:
                if isinstance(prop, Mapping):
                    detail_lines.append(
                        f"  Proposal  {prop.get('note') or prop.get('profile_name')}"
                    )
    else:
        if data.get("final_path"):
            detail_lines.append(f"  Output  {data['final_path']}")
        if data.get("auto_advance"):
            detail_lines.append(f"  Auto-advance  {data['auto_advance']}")
        if data.get("explicit_command"):
            detail_lines.append(f"  Explicit  {data['explicit_command']}")
        if isinstance(data.get("loops"), list) and data["loops"]:
            for lp in data["loops"]:
                if isinstance(lp, Mapping):
                    detail_lines.append(
                        f"  Loop {lp.get('doc', '?')}  outcome={lp.get('outcome', '?')}  "
                        f"open_material={lp.get('open_material', 0)}"
                    )
        raw_alts = data.get("alternative_syntheses")
        raw_sel = data.get("synthesis_selection")
        sel_map: Mapping[str, Any] = raw_sel if isinstance(raw_sel, Mapping) else {}
        selected_alt_id6 = (
            str(sel_map.get("selected_id6") or "").strip() if sel_map else ""
        )
        if isinstance(raw_alts, Mapping) and raw_alts:
            for alt_lbl in sorted(raw_alts.keys()):
                ainfo = raw_alts[alt_lbl]
                if not isinstance(ainfo, Mapping):
                    continue
                aid = str(ainfo.get("id6") or "-")
                if ainfo.get("failed"):
                    alt_st = "failed"
                elif ainfo.get("rejected"):
                    alt_st = "rejected"
                elif selected_alt_id6 and aid == selected_alt_id6:
                    alt_st = "selected"
                elif selected_alt_id6:
                    alt_st = "unselected"
                else:
                    alt_st = "pending"
                model_tok = ainfo.get("model_token")
                model_bit = f"  model={model_tok}" if model_tok else ""
                detail_lines.append(
                    f"  Alternative {alt_lbl}  id={aid}  status={alt_st}{model_bit}"
                )
        if sel_map:
            sel_mode = str(sel_map.get("mode") or "unknown")
            sel_part = sel_map.get("selected_participant")
            sel_blind = sel_map.get("selected_blind_label")
            if selected_alt_id6:
                chosen_bits = [selected_alt_id6]
                if sel_part:
                    chosen_bits.append(f"participant={sel_part}")
                if sel_blind:
                    chosen_bits.append(f"blind={sel_blind}")
                detail_lines.append(
                    f"  Selection  mode={sel_mode}  selected={' '.join(chosen_bits)}"
                )
            else:
                needs_str = str(sel_map.get("needs") or "maintainer")
                detail_lines.append(
                    f"  Selection  mode={sel_mode}  status=pending  needs={needs_str}"
                )
            rec_lbl = sel_map.get("recommendation") or sel_map.get(
                "recommendation_blind_label"
            )
            rec_id6 = sel_map.get("recommendation_id6")
            if rec_lbl or rec_id6:
                rec_bits = [str(x) for x in (rec_lbl, rec_id6) if x]
                detail_lines.append(
                    f"  Selector recommendation  {' / '.join(rec_bits)}"
                )
            sel_actor = sel_map.get("selector_label")
            sel_ass = sel_map.get("assessment_id6")
            if sel_actor or sel_ass:
                actor_bits: List[str] = []
                if sel_actor:
                    actor_bits.append(f"participant={sel_actor}")
                if sel_ass:
                    actor_bits.append(f"assessment={sel_ass}")
                detail_lines.append(f"  Selector  {' '.join(actor_bits)}")
            sel_rationale = str(sel_map.get("rationale") or "").strip()
            if sel_rationale:
                detail_lines.append(f"  Selection rationale  {sel_rationale}")

    if detail_lines:
        lines.append("")
        hdr = (
            "Would change"
            if record.get("outcome") == "preview"
            else ("Changes" if record.get("applied") else "Details")
        )
        lines.append(term.format_section(hdr))
        lines.extend(detail_lines)

    # 5. Evidence
    ev_lines: List[str] = []
    if data.get("participation"):
        ev_lines.append(f"  Participation  {data['participation']}")
    if data.get("model_diversity"):
        ev_lines.append(f"  Model diversity  {data['model_diversity']}")
    if isinstance(data.get("isolation"), Mapping) and data["isolation"]:
        iso_pairs = ", ".join(f"{k} {v}" for k, v in sorted(data["isolation"].items()))
        ev_lines.append(f"  Isolation  {iso_pairs}")
    disp = data.get("dispatches")
    if isinstance(disp, Mapping):
        if "used" in disp and "limit" in disp:
            ev_lines.append(
                f"  Dispatches  used {disp['used']} of {disp['limit']}"
                + (f" (remaining {disp['remaining']})" if "remaining" in disp else "")
            )
        elif "W" in disp or "worst_case" in disp:
            ev_lines.append(
                f"  Dispatches  Q={disp.get('Q', disp.get('quality'))} "
                f"W={disp.get('W', disp.get('worst_case'))} "
                f"ceiling={disp.get('effective_ceiling')} "
                f"M={disp.get('M', disp.get('minimum'))}"
            )
    if data.get("request_digest"):
        ev_lines.append(f"  Request digest  {data['request_digest']}")

    if ev_lines:
        lines.append("")
        lines.append(term.format_section("Evidence"))
        lines.extend(ev_lines)

    # 6. Next
    next_actions = list(record.get("next_actions") or [])
    if not next_actions and record.get("next"):
        next_actions = [str(record["next"])]
    if next_actions:
        lines.append("")
        seen: set[str] = set()
        for act in next_actions:
            if act in seen:
                continue
            seen.add(act)
            lines.append(term.format_next_action(act))

    return "\n".join(lines) + "\n"


def _emit_record(
    record: Dict[str, Any],
    *,
    out_ctx: OutputContext,
    term: _term_mod.Term,
    repo_root: Optional[Path],
    raw_stdout_override: Optional[str] = None,
) -> int:
    """Emit a sanitized record according to OutputMode (AGENT / JSON / HUMAN)."""
    sanitized = sanitize_machine_payload(record, repo_root=repo_root)
    exit_code = int(sanitized.get("exit", 2))
    if exit_code not in (0, 1, 2):
        sanitized.setdefault("data", {})["engine_exit"] = exit_code
        exit_code = 2
        sanitized["exit"] = 2

    if out_ctx.is_agent:
        projected = (
            _agent_schema.filter_record_fields(sanitized, out_ctx.fields)
            if out_ctx.fields
            else sanitized
        )
        line = _agent_schema.render_guarded_jsonl_record(projected)
        out_ctx.stdout.write(line)
        out_ctx.stdout.flush()
        return exit_code

    if out_ctx.is_json:
        if raw_stdout_override is not None:
            out_ctx.stdout.write(raw_stdout_override)
        else:
            out_ctx.stdout.write(
                json.dumps(sanitized, indent=2, ensure_ascii=False) + "\n"
            )
        out_ctx.stdout.flush()
        return exit_code

    # Human mode
    if raw_stdout_override is not None:
        out_ctx.stdout.write(raw_stdout_override)
        out_ctx.stdout.flush()
        return exit_code

    rendered = render_human_record(sanitized, term=term)
    target_stream = (
        out_ctx.stderr if sanitized.get("kind") == "error" else out_ctx.stdout
    )
    target_stream.write(rendered)
    target_stream.flush()
    return exit_code


# --------------------------------------------------------------------------------------
# Interactive TTY W > 40 guard (Section 8.3, E-01.4)
# --------------------------------------------------------------------------------------


def _should_prompt_high_dispatch_tty(
    args: argparse.Namespace,
    out_ctx: OutputContext,
    term: _term_mod.Term,
) -> bool:
    if not bool(getattr(args, "apply", False)):
        return False
    if bool(getattr(args, "prepare_only", False)):
        return False
    if bool(getattr(args, "yes", False)):
        return False
    if bool(getattr(args, "no_interactive", False)):
        return False
    if out_ctx.is_agent or out_ctx.is_json:
        return False
    return bool(term.is_interactive())


def _confirm_high_dispatch_count(
    worst_case_w: int,
    *,
    stderr: TextIO,
    stdin: Optional[TextIO] = None,
) -> bool:
    prompt = f"Start run with up to {worst_case_w} dispatches? [y/N] "
    stream_in = stdin if stdin is not None else sys.stdin
    try:
        stderr.write(prompt)
        stderr.flush()
        reply = stream_in.readline()
    except (EOFError, KeyboardInterrupt, OSError):
        return False
    if not reply:
        return False
    return reply.strip().lower() in ("y", "yes")


# --------------------------------------------------------------------------------------
# Leaf handlers
# --------------------------------------------------------------------------------------


def _extract_common_start_kwargs(args: argparse.Namespace) -> Dict[str, Any]:
    """Extract shared run options for ``spec``, ``research``, and ``import`` (candidates)."""
    only_raw = getattr(args, "only", None)
    only_val: Optional[Sequence[str]] = None
    if only_raw:
        if isinstance(only_raw, str):
            only_val = [x.strip() for x in only_raw.split(",") if x.strip()]
        else:
            flat: List[str] = []
            for item in only_raw:
                flat.extend(x.strip() for x in str(item).split(",") if x.strip())
            only_val = flat or None

    synth_raw = getattr(args, "synthesizers", None)
    synthesizers_val: Optional[List[str]] = None
    if synth_raw is not None:
        if isinstance(synth_raw, str):
            synthesizers_val = [x.strip() for x in synth_raw.split(",") if x.strip()]
        else:
            flat_s: List[str] = []
            for item in synth_raw:
                flat_s.extend(x.strip() for x in str(item).split(",") if x.strip())
            synthesizers_val = flat_s

    return {
        "slug": getattr(args, "slug", None),
        "set_id": getattr(args, "set_id", None),
        "mode": getattr(args, "mode", None),
        "roster": getattr(args, "roster", None),
        "with_participants": getattr(args, "with_participants", None) or None,
        "only": only_val,
        "roles": getattr(args, "roles", None) or None,
        "budget_flags": getattr(args, "budget_flags", None) or None,
        "gates": getattr(args, "gates", None),
        "commit": getattr(args, "commit", None),
        "concurrency": getattr(args, "concurrency", None),
        "allow_reduced": getattr(args, "allow_reduced", None),
        "refine_cap": getattr(args, "refine_cap", None),
        "synth_refine_cap": getattr(args, "synth_refine_cap", None),
        "max_dispatches": getattr(args, "max_dispatches", None),
        "max_seconds": getattr(args, "max_seconds", None),
        "retry_budget": getattr(args, "retry_budget", None),
        "review": getattr(args, "review", None),
        "allow_uncataloged": getattr(args, "allow_uncataloged", None) or None,
        "synthesizers": synthesizers_val,
        "selection_mode": getattr(args, "selection_mode", None),
        "config_file": getattr(args, "config_file", None),
        "source_commit": getattr(args, "source_commit", None),
        "freeze_worktree": bool(getattr(args, "freeze_worktree", False)),
        "source_scopes": tuple(getattr(args, "source_scopes", None) or ()),
        "request_id": getattr(args, "request_id", None),
        "finalize": bool(getattr(args, "finalize", False)),
        "apply": bool(getattr(args, "apply", False)),
    }


def _run_start_kind(
    kind: str,
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine, synth_finalize

    cmd = f"synth {kind}"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        _validate_start_timeouts(args)
        common_kw = _extract_common_start_kwargs(args)
        brief_path = getattr(args, "brief", None)
        brief_text = getattr(args, "brief_text", None)
        stdin_stream = sys.stdin if brief_path == "-" else None

        extra_kw: Dict[str, Any] = {
            "kind": kind,
            "brief_path": brief_path,
            "brief_text": brief_text,
            "stdin_stream": stdin_stream,
            "from_run": getattr(args, "from_run", None),
            "reuse": getattr(args, "reuse", "none") or "none",
        }
        if kind == "research":
            extra_kw["as_of"] = getattr(args, "as_of", None)
            extra_kw["partition"] = getattr(args, "partition", "same") or "same"
        else:
            extra_kw["from_spec"] = getattr(args, "from_spec", None)
            extra_kw["incumbent"] = getattr(args, "incumbent", "hidden") or "hidden"
            extra_kw["research_from"] = getattr(args, "research_from", None)

        # Interactive TTY confirmation guard when W > 40 (Section 8.3)
        if _should_prompt_high_dispatch_tty(args, out_ctx, resolved_term):
            preview_kw = {
                k: v
                for k, v in {**common_kw, **extra_kw}.items()
                if k not in ("apply", "finalize")
            }
            preview_res = synth_engine.run_preview(repo, **preview_kw)
            disp_map = (
                (preview_res.plan or {}).get("dispatches")
                or (preview_res.data or {}).get("dispatches")
                or {}
            )
            w_val = int(disp_map.get("W") or disp_map.get("worst_case") or 0)
            if w_val > TTY_DISPATCH_CONFIRM_THRESHOLD:
                if not _confirm_high_dispatch_count(w_val, stderr=out_ctx.stderr):
                    abort_rec: Dict[str, Any] = {
                        "schema": _agent_schema.SCHEMA_VERSION,
                        "kind": "result",
                        "cmd": cmd,
                        "outcome": "partial",
                        "exit": 1,
                        "verified": True,
                        "complete": False,
                        "applied": False,
                        "state": "cancelled",
                        "reason": "user-declined",
                        "warnings": [],
                        "message": f"Aborted before creating a run (worst-case dispatches W={w_val}).",
                        "next": preview_res.next or f"aw {cmd} --help",
                        "next_actions": [
                            preview_res.next or f"aw {cmd} --help",
                            f"aw {cmd} --yes --apply",
                        ],
                        "data": {"worst_case": w_val, "declined": True},
                    }
                    return _emit_record(
                        abort_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
                    )

        progress_mode = str(getattr(args, "progress", "human") or "human")
        progress_fn = make_progress_emitter(
            cmd=cmd,
            mode=progress_mode,
            stderr=out_ctx.stderr,
            term=resolved_term,
            repo_root=repo,
        )

        res = synth_engine.run_start(
            repo,
            **common_kw,
            **extra_kw,
            prepare_only=bool(getattr(args, "prepare_only", False)),
            finalize_fn=synth_finalize.run_finalize if common_kw["finalize"] else None,
            progress_fn=progress_fn,
        )
        rec = normalize_engine_result(res, cmd_override=cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_spec_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    return _run_start_kind("spec", args, term=term, context=context)


def run_research_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    return _run_start_kind("research", args, term=term, context=context)


def run_import_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine, synth_finalize
    from agent_workflows.synth_config import SynthConfigError

    cmd = "synth import"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        run_arg = getattr(args, "run", None)
        returns_arg = getattr(args, "returns", None)
        kind_arg = getattr(args, "kind", None)
        brief_arg = getattr(args, "brief", None)
        brief_text_arg = getattr(args, "brief_text", None)
        candidates_arg = getattr(args, "candidate", None) or []
        from_stage_arg = getattr(args, "from_stage", None)
        allow_leaks_arg = bool(getattr(args, "allow_leaks", False))
        by_human_arg = bool(getattr(args, "by_human", False))

        has_returns_mode = run_arg is not None or returns_arg is not None
        has_candidates_mode = (
            kind_arg is not None
            or brief_arg is not None
            or brief_text_arg is not None
            or bool(candidates_arg)
            or from_stage_arg is not None
            or allow_leaks_arg
        )

        if has_returns_mode and has_candidates_mode:
            raise SynthConfigError(
                "import-mode-ambiguous",
                "aw synth import accepts either '<run> --returns <manifest.json>' or "
                "'--kind <spec|research> --brief <brief> --candidate <label>=<file>', not both",
                exit_code=2,
            )
        if not has_returns_mode and not has_candidates_mode:
            raise SynthConfigError(
                "import-mode-missing",
                "aw synth import requires either '<run> --returns <manifest.json>' or "
                "'--kind <spec|research> --brief <brief> --candidate <label>=<file>'",
                exit_code=2,
            )

        if has_returns_mode:
            if not run_arg or not returns_arg:
                raise SynthConfigError(
                    "import-mode-invalid",
                    "returns import mode requires both <run> and --returns <manifest.json>",
                    exit_code=2,
                )
            res = synth_engine.run_import_returns(
                repo,
                str(run_arg),
                str(returns_arg),
                apply=bool(getattr(args, "apply", False)),
            )
            rec = normalize_engine_result(res, cmd_override=cmd)
            return _emit_record(
                rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
            )

        # Candidates mode
        if not kind_arg:
            raise SynthConfigError(
                "import-mode-invalid",
                "candidate import mode requires --kind spec|research",
                exit_code=2,
            )
        _validate_start_timeouts(args)
        common_kw = _extract_common_start_kwargs(args)
        stdin_stream = sys.stdin if brief_arg == "-" else None

        progress_mode = str(getattr(args, "progress", "human") or "human")
        progress_fn = make_progress_emitter(
            cmd=cmd,
            mode=progress_mode,
            stderr=out_ctx.stderr,
            term=resolved_term,
            repo_root=repo,
        )

        # Interactive TTY W > 40 guard when applying candidates import
        if _should_prompt_high_dispatch_tty(args, out_ctx, resolved_term):
            prev_kw = dict(common_kw)
            prev_kw["apply"] = False
            prev_res = synth_engine.run_import_candidates(
                repo,
                kind=str(kind_arg),
                candidates=list(candidates_arg),
                brief_path=brief_arg,
                brief_text=brief_text_arg,
                stdin_stream=stdin_stream,
                from_stage=str(from_stage_arg or "synthesize"),
                allow_leaks=allow_leaks_arg,
                by_human=by_human_arg,
                as_of=getattr(args, "as_of", None),
                **prev_kw,
            )
            disp_map = (
                (prev_res.plan or {}).get("dispatches")
                or (prev_res.data or {}).get("dispatches")
                or {}
            )
            w_val = int(disp_map.get("W") or disp_map.get("worst_case") or 0)
            if w_val > TTY_DISPATCH_CONFIRM_THRESHOLD:
                if not _confirm_high_dispatch_count(w_val, stderr=out_ctx.stderr):
                    abort_rec: Dict[str, Any] = {
                        "schema": _agent_schema.SCHEMA_VERSION,
                        "kind": "result",
                        "cmd": cmd,
                        "outcome": "partial",
                        "exit": 1,
                        "verified": True,
                        "complete": False,
                        "applied": False,
                        "state": "cancelled",
                        "reason": "user-declined",
                        "warnings": [],
                        "message": f"Aborted before creating an import run (worst-case dispatches W={w_val}).",
                        "next": prev_res.next or "aw synth import --help",
                        "next_actions": [prev_res.next or "aw synth import --help"],
                        "data": {"worst_case": w_val, "declined": True},
                    }
                    return _emit_record(
                        abort_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
                    )

        res = synth_engine.run_import_candidates(
            repo,
            kind=str(kind_arg),
            candidates=list(candidates_arg),
            brief_path=brief_arg,
            brief_text=brief_text_arg,
            stdin_stream=stdin_stream,
            from_stage=str(from_stage_arg or "synthesize"),
            allow_leaks=allow_leaks_arg,
            by_human=by_human_arg,
            as_of=getattr(args, "as_of", None),
            finalize_fn=synth_finalize.run_finalize if common_kw["finalize"] else None,
            progress_fn=progress_fn,
            **common_kw,
        )
        rec = normalize_engine_result(res, cmd_override=cmd, apply_state_mapping=True)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_status_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine

    cmd = "synth status"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        run_selector = str(getattr(args, "run", None) or "last")
        want_plan = bool(getattr(args, "plan", False))
        want_explicit = bool(getattr(args, "explicit", False))
        want_export = bool(getattr(args, "export_config", False))
        verbose = bool(getattr(args, "verbose", False))

        res = synth_engine.run_status(
            repo,
            run_selector,
            plan=want_plan,
            explicit=want_explicit,
            export_config=want_export,
            verbose=verbose,
        )
        rec = normalize_engine_result(res, cmd_override=cmd)

        raw_override: Optional[str] = None
        if not out_ctx.is_agent:
            if want_export and isinstance(
                rec.get("data", {}).get("exported_config"), Mapping
            ):
                exported = sanitize_machine_payload(
                    rec["data"]["exported_config"], repo_root=repo
                )
                raw_override = json.dumps(exported, indent=2, ensure_ascii=False) + "\n"
            elif (
                want_explicit
                and not out_ctx.is_json
                and not want_plan
                and isinstance(rec.get("data", {}).get("explicit_command"), str)
            ):
                raw_override = str(rec["data"]["explicit_command"]) + "\n"

        return _emit_record(
            rec,
            out_ctx=out_ctx,
            term=resolved_term,
            repo_root=repo,
            raw_stdout_override=raw_override,
        )
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_list_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine

    cmd = "synth list"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        res = synth_engine.run_list(
            repo,
            active=bool(getattr(args, "active", False)),
            set_id=getattr(args, "set_id", None),
        )
        rec = normalize_engine_result(res, cmd_override=cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_findings_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine

    cmd = "synth findings"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        res = synth_engine.run_findings(
            repo,
            str(getattr(args, "run", "")),
            open_only=bool(getattr(args, "open_only", False)),
            doc=getattr(args, "doc", None),
            severity=getattr(args, "severity", None),
        )
        rec = normalize_engine_result(res, cmd_override=cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_resume_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine, synth_finalize

    cmd = "synth resume"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        progress_mode = str(getattr(args, "progress", "human") or "human")
        progress_fn = make_progress_emitter(
            cmd=cmd,
            mode=progress_mode,
            stderr=out_ctx.stderr,
            term=resolved_term,
            repo_root=repo,
        )
        do_finalize = bool(getattr(args, "finalize", False))
        res = synth_engine.run_resume(
            repo,
            str(getattr(args, "run", "")),
            continue_reduced=bool(getattr(args, "continue_reduced", False)),
            defer_decisions=bool(getattr(args, "defer_decisions", False)),
            retry_stage=bool(getattr(args, "retry_stage", False)),
            finalize=do_finalize,
            finalize_fn=synth_finalize.run_finalize if do_finalize else None,
            apply=bool(getattr(args, "apply", False)),
            progress_fn=progress_fn,
        )
        rec = normalize_engine_result(res, cmd_override=cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_accept_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine

    cmd = "synth accept"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        res = synth_engine.run_accept(
            repo,
            str(getattr(args, "run", "")),
            str(getattr(args, "doc_id6", "")),
            edit=bool(getattr(args, "edit", False)),
            message=getattr(args, "message", None),
            by_human=bool(getattr(args, "by_human", False)),
        )
        rec = normalize_engine_result(res, cmd_override=cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_reject_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine

    cmd = "synth reject"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        res = synth_engine.run_reject(
            repo,
            str(getattr(args, "run", "")),
            str(getattr(args, "doc_id6", "")),
            reason=str(getattr(args, "reason", "") or ""),
            apply=bool(getattr(args, "apply", False)),
        )
        rec = normalize_engine_result(res, cmd_override=cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_decide_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine
    from agent_workflows.synth_config import SynthConfigError

    cmd = "synth decide"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        choose_val = getattr(args, "choose", None)
        recover_val = getattr(args, "recover_result", None)
        abandon_val = bool(getattr(args, "abandon_attempt", False))
        mode_count = sum([choose_val is not None, recover_val is not None, abandon_val])
        if mode_count != 1:
            raise SynthConfigError(
                "invalid-decide-mode",
                "aw synth decide requires exactly one of --choose, --recover-result, or --abandon-attempt",
                exit_code=2,
            )

        res = synth_engine.run_decide(
            repo,
            str(getattr(args, "run", "")),
            str(getattr(args, "target", "")),
            choose=choose_val,
            message=getattr(args, "message", None),
            recover_result=recover_val,
            abandon_attempt=abandon_val,
            reason=getattr(args, "reason", None),
            by_human=bool(getattr(args, "by_human", False)),
            apply=bool(getattr(args, "apply", False)),
        )
        rec = normalize_engine_result(res, cmd_override=cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_cancel_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine

    cmd = "synth cancel"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        res = synth_engine.run_cancel(
            repo,
            str(getattr(args, "run", "")),
            reason=getattr(args, "reason", None),
            apply=bool(getattr(args, "apply", False)),
        )
        rec = normalize_engine_result(res, cmd_override=cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_finalize_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_finalize

    cmd = "synth finalize"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        progress_mode = str(getattr(args, "progress", "human") or "human")
        progress_fn = make_progress_emitter(
            cmd=cmd,
            mode=progress_mode,
            stderr=out_ctx.stderr,
            term=resolved_term,
            repo_root=repo,
        )
        res = synth_finalize.run_finalize(
            repo,
            str(getattr(args, "run", "")),
            apply=bool(getattr(args, "apply", False)),
            keep_draft=bool(getattr(args, "keep_draft", False)),
            accept_limitations=getattr(args, "accept_limitations", None),
            by_human=bool(getattr(args, "by_human", False)),
            commit=bool(getattr(args, "commit", False)),
            progress_fn=progress_fn,
        )
        rec = normalize_engine_result(res, cmd_override=cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_prune_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_engine

    cmd = "synth prune"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        older_than = getattr(
            args, "older_than", synth_engine.DEFAULT_PRUNE_OLDER_THAN_DAYS
        )
        if older_than is None:
            older_than = synth_engine.DEFAULT_PRUNE_OLDER_THAN_DAYS
        res = synth_engine.run_prune(
            repo,
            older_than=older_than,
            apply=bool(getattr(args, "apply", False)),
        )
        rec = normalize_engine_result(res, cmd_override=cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


# --------------------------------------------------------------------------------------
# Config family handlers (show, init, set, unset, roster set, roster rm)
# --------------------------------------------------------------------------------------


def _config_action_to_record(
    cmd: str,
    res: Any,
    *,
    apply_cmd: str,
    after_apply_next: str = "aw synth config show",
) -> Dict[str, Any]:
    warnings = list(getattr(res, "warnings", ()) or ())
    applied = bool(getattr(res, "applied", False))
    payload = res.to_dict() if hasattr(res, "to_dict") else {}
    if not applied:
        return {
            "schema": _agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": cmd,
            "outcome": "preview",
            "exit": 0,
            "verified": True,
            "complete": False,
            "applied": False,
            "warnings": warnings,
            "message": str(getattr(res, "message", "") or f"Preview for {cmd}"),
            "next": apply_cmd,
            "next_actions": [apply_cmd, "aw synth config show"],
            "data": payload,
        }
    outcome = "findings" if warnings else "ok"
    exit_code = 1 if warnings else 0
    return {
        "schema": _agent_schema.SCHEMA_VERSION,
        "kind": "result",
        "cmd": cmd,
        "outcome": outcome,
        "exit": exit_code,
        "verified": True,
        "complete": True,
        "applied": True,
        "warnings": warnings,
        "message": str(getattr(res, "message", "") or f"Applied {cmd}"),
        "next": after_apply_next,
        "next_actions": [after_apply_next, "aw synth spec <brief.md>"],
        "data": payload,
    }


def run_config_show_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_config

    cmd = "synth config show"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        shown = synth_config.config_show(
            repo_root=repo,
            roster=getattr(args, "roster", None),
        )
        warnings: List[str] = []
        resolved = shown.get("resolved")
        if isinstance(resolved, Mapping):
            warnings.extend(str(w) for w in (resolved.get("warnings") or ()))
        present = bool(shown.get("preferences_present", False))
        nxt = "aw synth spec <brief.md>" if present else "aw synth config init --apply"
        acts = (
            ["aw synth spec <brief.md>", "aw synth research <brief.md>"]
            if present
            else ["aw synth config init --apply", "aw synth config roster set --help"]
        )
        outcome = "findings" if warnings else "ok"
        exit_code = 1 if warnings else 0
        rec: Dict[str, Any] = {
            "schema": _agent_schema.SCHEMA_VERSION,
            "kind": "result",
            "cmd": cmd,
            "outcome": outcome,
            "exit": exit_code,
            "verified": True,
            "complete": True,
            "applied": False,
            "warnings": warnings,
            "message": (
                "Loaded synth configuration."
                if present
                else "No synth preferences file present; showing defaults and project policy."
            ),
            "next": nxt,
            "next_actions": acts,
            "data": shown,
        }
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_config_init_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_config

    cmd = "synth config init"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        res = synth_config.config_init(
            repo_root=repo,
            apply=bool(getattr(args, "apply", False)),
        )
        rec = _config_action_to_record(
            cmd, res, apply_cmd="aw synth config init --apply"
        )
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_config_set_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_config

    cmd = "synth config set"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        key = str(getattr(args, "key", ""))
        value = getattr(args, "value", "")
        res = synth_config.config_set(
            key,
            value,
            repo_root=repo,
            apply=bool(getattr(args, "apply", False)),
        )
        apply_cmd = (
            f"aw synth config set {shlex.quote(key)} {shlex.quote(str(value))} --apply"
        )
        rec = _config_action_to_record(cmd, res, apply_cmd=apply_cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_config_unset_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_config

    cmd = "synth config unset"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        key = str(getattr(args, "key", ""))
        res = synth_config.config_unset(
            key,
            repo_root=repo,
            apply=bool(getattr(args, "apply", False)),
        )
        apply_cmd = f"aw synth config unset {shlex.quote(key)} --apply"
        rec = _config_action_to_record(cmd, res, apply_cmd=apply_cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_config_roster_set_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_budget, synth_config

    cmd = "synth config roster set"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        name = str(getattr(args, "roster_name", ""))
        participants = list(getattr(args, "participant", None) or ())
        roles = list(getattr(args, "roles", None) or ()) or None
        raw_budgets = list(getattr(args, "budget_flags", None) or ())
        parsed_budgets: Optional[Dict[str, Dict[str, Any]]] = None
        if raw_budgets:
            parsed_specs = [
                synth_config.parse_participant_spec(p, repo_root=repo)
                for p in participants
            ]
            parsed_budgets = synth_budget.parse_budget_flags(
                raw_budgets, [p.label for p in parsed_specs]
            )
        set_default = bool(getattr(args, "set_default", False))
        res = synth_config.config_roster_set(
            name,
            participants,
            roles=roles,
            budgets=parsed_budgets,
            set_default=set_default,
            repo_root=repo,
            apply=bool(getattr(args, "apply", False)),
        )
        parts = ["aw", "synth", "config", "roster", "set", shlex.quote(name)]
        for p in participants:
            parts.extend(["--participant", shlex.quote(str(p))])
        for r in roles or ():
            parts.extend(["--role", shlex.quote(str(r))])
        for b in raw_budgets:
            parts.extend(["--budget", shlex.quote(str(b))])
        if set_default:
            parts.append("--default")
        parts.append("--apply")
        rec = _config_action_to_record(cmd, res, apply_cmd=" ".join(parts))
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


def run_config_roster_rm_cmd(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    from agent_workflows import synth_config

    cmd = "synth config roster rm"
    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    repo = _resolve_repo_root(args)

    try:
        name = str(getattr(args, "roster_name", ""))
        res = synth_config.config_roster_rm(
            name,
            repo_root=repo,
            apply=bool(getattr(args, "apply", False)),
        )
        apply_cmd = f"aw synth config roster rm {shlex.quote(name)} --apply"
        rec = _config_action_to_record(cmd, res, apply_cmd=apply_cmd)
        return _emit_record(rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo)
    except Exception as exc:
        err_rec = _record_from_exception(cmd, exc)
        return _emit_record(
            err_rec, out_ctx=out_ctx, term=resolved_term, repo_root=repo
        )


# --------------------------------------------------------------------------------------
# Top-level dispatcher for ``aw synth``
# --------------------------------------------------------------------------------------


def _emit_family_usage_help(
    cmd: str,
    next_cmd: str,
    *,
    out_ctx: OutputContext,
    term: _term_mod.Term,
    repo_root: Path,
) -> int:
    rec = build_error_record(
        cmd,
        "missing-subcommand",
        f"no subcommand given for 'aw {cmd}'; run '{next_cmd}' to see available verbs",
        outcome="cannot-run",
        next_cmd=next_cmd,
        next_actions=[next_cmd],
    )
    return _emit_record(rec, out_ctx=out_ctx, term=term, repo_root=repo_root)


def dispatch_synth(
    args: argparse.Namespace,
    *,
    term: Optional[_term_mod.Term] = None,
    context: Optional[OutputContext] = None,
) -> int:
    """Dispatch parsed ``aw synth`` arguments to the matching leaf handler."""
    synth_cmd = getattr(args, "synth_command", None)
    if synth_cmd == "spec":
        return run_spec_cmd(args, term=term, context=context)
    if synth_cmd == "research":
        return run_research_cmd(args, term=term, context=context)
    if synth_cmd == "import":
        return run_import_cmd(args, term=term, context=context)
    if synth_cmd == "status":
        return run_status_cmd(args, term=term, context=context)
    if synth_cmd == "list":
        return run_list_cmd(args, term=term, context=context)
    if synth_cmd == "findings":
        return run_findings_cmd(args, term=term, context=context)
    if synth_cmd == "resume":
        return run_resume_cmd(args, term=term, context=context)
    if synth_cmd == "accept":
        return run_accept_cmd(args, term=term, context=context)
    if synth_cmd == "reject":
        return run_reject_cmd(args, term=term, context=context)
    if synth_cmd == "decide":
        return run_decide_cmd(args, term=term, context=context)
    if synth_cmd == "cancel":
        return run_cancel_cmd(args, term=term, context=context)
    if synth_cmd == "finalize":
        return run_finalize_cmd(args, term=term, context=context)
    if synth_cmd == "prune":
        return run_prune_cmd(args, term=term, context=context)
    if synth_cmd == "config":
        cfg_cmd = getattr(args, "synth_config_command", None)
        if cfg_cmd == "show":
            return run_config_show_cmd(args, term=term, context=context)
        if cfg_cmd == "init":
            return run_config_init_cmd(args, term=term, context=context)
        if cfg_cmd == "set":
            return run_config_set_cmd(args, term=term, context=context)
        if cfg_cmd == "unset":
            return run_config_unset_cmd(args, term=term, context=context)
        if cfg_cmd == "roster":
            roster_cmd = getattr(args, "synth_roster_command", None)
            if roster_cmd == "set":
                return run_config_roster_set_cmd(args, term=term, context=context)
            if roster_cmd == "rm":
                return run_config_roster_rm_cmd(args, term=term, context=context)
            out_ctx = _resolve_output_context(args, context)
            resolved_term = _resolve_term(args, term, out_ctx)
            return _emit_family_usage_help(
                "synth config roster",
                "aw synth config roster --help",
                out_ctx=out_ctx,
                term=resolved_term,
                repo_root=_resolve_repo_root(args),
            )
        out_ctx = _resolve_output_context(args, context)
        resolved_term = _resolve_term(args, term, out_ctx)
        return _emit_family_usage_help(
            "synth config",
            "aw synth config --help",
            out_ctx=out_ctx,
            term=resolved_term,
            repo_root=_resolve_repo_root(args),
        )

    out_ctx = _resolve_output_context(args, context)
    resolved_term = _resolve_term(args, term, out_ctx)
    return _emit_family_usage_help(
        "synth",
        "aw synth --help",
        out_ctx=out_ctx,
        term=resolved_term,
        repo_root=_resolve_repo_root(args),
    )
