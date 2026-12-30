#!/usr/bin/env python3
"""OpenAI Codex CLI queue and ad-hoc prompt driver (`agent_workflows/runners/codex.py`).

Implements IPD `17tux-bos32` on the shared `HostQueueBinding` seam using:
- the verified Codex CLI `argv` builder and fail-closed JSONL stream classifier
  (`agent_workflows/host_capability_registry.py`),
- the host capability and optional hardened OS sandbox boundary
  (`agent_workflows/host_sandbox_profile.py`),
- the host-neutral queue-driver binding (`agent_workflows/runner_shared.py::HostQueueBinding`,
  `run_queue_core`, `execute_item_core`, `run_adhoc_prompt_turn`), and
- the shared containment, redaction, and process-reaper boundaries
  (`lane_containment.py`, `host_runner.py`, `run_ledger_store.py`, `runner_shutdown.py`).
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterable, Mapping, Optional, Sequence

if TYPE_CHECKING:
    from agent_workflows.lifecycle_policy import PolicyOverride, TransitionOutcome

from agent_workflows import (
    host_capability_registry,
    host_runner,
    host_sandbox_profile,
    lane_containment,
    runner_profiles,
    runner_shared,
    runner_shutdown,
    runner_stop,
    stall_progress,
    suite_cache,
)
from agent_workflows.host_sandbox_profile import (
    HardModeUnavailableError,
    HostSandboxCapabilities,
    SandboxProfileError,
    build_sandbox_plan,
    detect_host_capabilities,
    enter_sandbox,
    select_execution_profile,
)
from agent_workflows.plan_readiness import is_plan_review_approved
from agent_workflows.render_stream import (
    Palette,
    StreamTracker,
    activity_for_item,
    completed_work_count,
    dispatchable_work_total,
    extract_stream_event_model,
    install_exit_signal_handler,
    item_statusline,
    open_or_reuse_statusline,
    render_run_summary_table,
    statusline_action_for_item,
    statusline_artifact_kind_for_item,
)
from agent_workflows.run_ledger_store import RedactionPolicy
from agent_workflows.runner_shared import (
    ACTION_CHOICES,
    CorruptRunStateError,
    DriverError,
    EmptyStatusSelection,
    HostSpawnError,
    StallTimeout,
    announce_run_order,
    append_jsonl,
    attempt_log_path,
    edge_satisfied,
    emit_shutdown_report,
    load_state,
    parse_dependency_token,
    pinned_child_env,
    render_runs_pointer,
    report_red_ci_warning,
    report_run_spec_edits,
    resolve_run_dir,
    run_order_rationale,
    run_suite_check,
    should_color,
    utc_now,
)
from agent_workflows.term import should_unicode
from agent_workflows.worktree_lease import worktrees_root

#: Canonical Codex host labels (re-exported from `runner_shared.py`).
CODEX_HOST_LABELS = runner_shared.CODEX_HOST_LABELS

DEFAULT_CODEX_EXECUTABLE = "codex"
DEFAULT_TIMEOUT = "480m"
DEFAULT_STALL_TIMEOUT = 1800.0
DEFAULT_EXECUTOR_SANDBOX = "workspace-write"
DEFAULT_VERIFIER_SANDBOX = "read-only"
DEFAULT_APPROVAL_POLICY = "never"
LANE_SCRATCH_SUBDIR = Path(".aw") / "state" / "lane-scratch"

DEFAULT_RUNBOOK_TEXT = (
    "# Codex IPD Driver Runbook\n\n"
    "Execute only the assigned approved Implementation Plan Document (IPD) inside the\n"
    "provided isolated git worktree. Follow every repository instruction, run real\n"
    "verification commands, commit only scoped changes through `aw commit`, write the\n"
    "required outcome JSON and report files, and never push or bypass lifecycle gates.\n"
)

_CODEX_TOOL_ITEM_TYPES = frozenset(
    (
        "command_execution",
        "file_change",
        "mcp_tool_call",
        "web_search",
        "collab_tool_call",
    )
)

_CODEX_SUBSTANTIVE_WORK_ITEM_TYPES = frozenset(("command_execution", "file_change"))

_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")

_MODEL_UNAVAILABLE_ERROR_NAMES = frozenset(
    {
        "model_not_found",
        "invalid_model",
        "modelnotfounderror",
        "modelunavailableerror",
        "providermodelnotfounderror",
    }
)

_MODEL_UNAVAILABLE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:model_not_found|invalid_model|ProviderModelNotFoundError|"
        r"ModelNotFoundError|ModelUnavailableError)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bmodel\b[^.\n]{0,160}\b(?:"
        r"not found|does not exist|unavailable|is not available|not available|"
        r"not supported|cannot be found|no longer available|do not have access"
        r")\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:unknown|invalid|unsupported|unavailable)\s+model\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bno\s+such\s+model\b", re.IGNORECASE),
)

_MAX_PLAIN_ERROR_LINES = 200

_DEFAULT_CODEX_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"\bcodex_access_[A-Za-z0-9_-]{6,}\b", re.IGNORECASE),
    re.compile(r"(?i)(?<=\bOPENAI_API_KEY=)[^\s\"'`,;}{]+"),
    re.compile(r"(?i)(?<=\bCODEX_ACCESS_TOKEN=)[^\s\"'`,;}{]+"),
    re.compile(r"(?i)(?<=\bOPENAI_API_KEY:\s)[^\s\"'`,;}{]+"),
    re.compile(r"(?i)(?<=\bCODEX_ACCESS_TOKEN:\s)[^\s\"'`,;}{]+"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._-]{12,}\b"),
)

_DEFAULT_CODEX_SENSITIVE_KEYS: tuple[str, ...] = (
    "openai_api_key",
    "codex_access_token",
    "api_key",
    "apikey",
    "access_token",
    "authorization",
    "bearer_token",
    "secret",
    "password",
)

# Bounded in-memory cache of stream-observed host models keyed by Codex thread_id.
_OBSERVED_STREAM_MODELS: dict[str, str | None] = {}
_MAX_OBSERVED_STREAM_MODELS = 256
HOST_MODEL_SOURCE_STREAM = "codex-stream-metadata"


# ---------------------------------------------------------------------------
# Basic helpers and shared wrappers bound to CODEX_HOST_LABELS
# ---------------------------------------------------------------------------


class StallWatchdog(runner_shared.StallWatchdog):
    """Codex stall watchdog backed by runner_shared.StallWatchdog."""


def run_checked(
    argv: Sequence[str], cwd: Path | str | None = None, env: Any = None
) -> str:
    return runner_shared.run_checked(
        list(argv), cwd=cwd, env=env, env_builder=pinned_child_env
    )


def git_head(repo: Path) -> str:
    return runner_shared.git_head(repo, run_checked=run_checked)


def git_status(repo: Path) -> str:
    return runner_shared.git_status(repo, run_checked=run_checked)


def git_common_dir(repo: Path) -> Path:
    return runner_shared.git_common_dir(repo, run_checked=run_checked)


def driver_actor(state: dict[str, Any]) -> str:
    return runner_shared.driver_actor(state, labels=CODEX_HOST_LABELS)


def set_plan_approved(
    repo: Path,
    id6: str,
    message: str = runner_shared.FULL_AUTO_APPROVAL_MESSAGE,
    *,
    policy_override: PolicyOverride | None = None,
) -> TransitionOutcome:
    return runner_shared.set_plan_approved(
        repo,
        id6,
        message,
        labels=CODEX_HOST_LABELS,
        argv_builder=runner_shared.pinned_module_argv,
        run_checked=run_checked,
        policy_override=policy_override,
    )


def driver_begin(
    repo: Path,
    id6: str,
    actor: str,
    *,
    isolated: bool = False,
    run_id: str | None = None,
) -> tuple[int, str]:
    return runner_shared.driver_begin(
        repo,
        id6,
        actor,
        env_builder=pinned_child_env,
        argv_builder=runner_shared.pinned_module_argv,
        isolated=isolated,
        run_id=run_id,
    )


def driver_finalize(
    repo: Path,
    plan_path: Path,
    id6: str,
    actor: str,
    message: str,
    *,
    run_id: str | None = None,
    evidence_out: dict[str, Any] | None = None,
    verifier_verdict: str | None = None,
    decided_by: str | None = None,
    decision: str | None = None,
) -> tuple[int, str]:
    return runner_shared.driver_finalize(
        repo,
        plan_path,
        id6,
        actor,
        message,
        labels=CODEX_HOST_LABELS,
        env_builder=pinned_child_env,
        argv_builder=runner_shared.pinned_module_argv,
        run_id=run_id,
        evidence_out=evidence_out,
        verifier_verdict=verifier_verdict,
        decided_by=decided_by,
        decision=decision,
    )


def close_backlog_item(
    repo: Path,
    item_path: Path,
    item_id6: str,
    evidence: str,
    message: str,
    *,
    gate_root: Path | None = None,
    lane_carrier_ref: str | None = None,
    lane_carrier_path: str | None = None,
) -> tuple[int, str]:
    return runner_shared.close_backlog_item(
        repo,
        item_path,
        item_id6,
        evidence,
        message,
        gate_root=gate_root,
        lane_carrier_ref=lane_carrier_ref,
        lane_carrier_path=lane_carrier_path,
        run_checked=run_checked,
    )


def commit_backlog_close(
    repo: Path,
    item_id6: str,
    message: str,
    *,
    run_id: str | None = None,
    plan_id6: str | None = None,
) -> str | None:
    return runner_shared.commit_backlog_close(
        repo,
        item_id6,
        message,
        run_id=run_id,
        plan_id6=plan_id6,
        run_checked=run_checked,
    )


def process_backlog_close(
    run_dir: Path,
    state: dict[str, Any],
    item: dict[str, Any],
    *,
    lane_repo: Path | None = None,
    lane_handle: Any = None,
) -> None:
    return runner_shared.process_backlog_close(
        run_dir,
        state,
        item,
        lane_repo=lane_repo,
        lane_handle=lane_handle,
        run_checked=run_checked,
        close_backlog_item=close_backlog_item,
        commit_backlog_close=commit_backlog_close,
        host_label=CODEX_HOST_LABELS.command,
    )


def integrate_lane_branch(
    repo: Path,
    handle: Any,
    id6: str,
    validation_runner: Any,
) -> tuple[bool, str, str]:
    return runner_shared.integrate_lane_branch(
        repo,
        handle,
        id6,
        validation_runner,
        host_label=CODEX_HOST_LABELS.command,
        run_checked=run_checked,
        action_kind=runner_shared.INTEGRATION_ACTION_EXECUTE,
    )


def integrate_review_lane_branch(
    repo: Path,
    handle: Any,
    id6: str,
) -> tuple[bool, str, str]:
    return runner_shared.integrate_lane_branch(
        repo,
        handle,
        id6,
        None,
        host_label=CODEX_HOST_LABELS.command,
        run_checked=run_checked,
        action_kind=runner_shared.INTEGRATION_ACTION_REVIEW,
    )


def retry_deferred_integrations(
    run_dir: Path,
    state: dict[str, Any],
    *,
    poll: bool = False,
    ask: bool = False,
) -> list[dict[str, Any]]:
    return runner_shared.retry_deferred_integrations(
        run_dir,
        state,
        poll=poll,
        ask=ask,
        integrate_lane_branch=integrate_lane_branch,
        integrate_review_lane_branch=integrate_review_lane_branch,
        make_validation_runner=runner_shared.make_integration_validation_runner,
        run_suite_check=run_suite_check,
        process_backlog_close=process_backlog_close,
        save_state=save_state,
    )


def _integrate_stranded_lanes(
    run_dir: Path,
    state: dict[str, Any],
) -> list[dict[str, Any]]:
    return runner_shared._integrate_stranded_lanes(
        run_dir,
        state,
        integrate=integrate_lane_branch,
        suite_check=run_suite_check,
        save_state=save_state,
        process_backlog_close=process_backlog_close,
    )


def expand_selectors(
    manifest: dict[str, Any],
    selectors: Sequence[str],
    repo: Path | None = None,
    types: Any = None,
) -> list[str]:
    return runner_shared.expand_selectors(
        manifest, selectors, repo, types, labels=CODEX_HOST_LABELS
    )


def enforce_dependency_preflight(
    repo: Path,
    plan_paths: list[Path],
    *,
    phase: str = "pre-execution",
) -> list[tuple[str, str, str]]:
    return runner_shared.enforce_dependency_preflight(
        repo,
        plan_paths,
        phase=phase,
    )


def enforce_requested_action(
    requested: str | None,
    items: list[tuple[str, str, str]],
    *,
    stale_ids: Iterable[str] = (),
    artifact_types: Mapping[str, str] | None = None,
) -> None:
    runner_shared.enforce_requested_action(
        requested,
        items,
        labels=CODEX_HOST_LABELS,
        stale_ids=stale_ids,
        artifact_types=artifact_types,
    )


def render_launch_identity(state: dict[str, Any]) -> str:
    """Render one human-readable line naming this Codex run's frozen launch identity."""
    options = state.get("options", {}) or {}
    lp = options.get("launch_profile") or {}
    provenance = lp.get("provenance") or {}

    def _field(label: str, value: Any) -> str | None:
        if not value:
            return f"{label}=(host default)" if label == "model" else None
        src = provenance.get(label)
        return f"{label}={value}" + (f" ({src})" if src else "")

    parts = [
        p
        for p in (
            _field("model", options.get("model")),
            _field("effort", options.get("effort")),
        )
        if p
    ]
    requested, applied = lp.get("requested"), lp.get("applied")
    if requested:
        parts.append(f"profile={requested} (requested)")
    elif applied:
        parts.append(f"profile={applied} (default)")

    vlp = options.get("verify_launch_profile") or {}
    if vlp:
        verify_bits = [
            f"verify-model={options.get('verify_model') or '(host default)'}"
        ]
        if options.get("verify_effort"):
            verify_bits.append(f"verify-effort={options['verify_effort']}")
        vsrc = str(provenance.get("verify_with") or "").strip()
        applied_v = vlp.get("applied")
        if applied_v:
            verify_bits.append(
                f"verify-profile={applied_v}" + (f" ({vsrc})" if vsrc else "")
            )
        parts.extend(verify_bits)

    if not lp:
        parts.append("profile=(none recorded)")
    return "; ".join(parts) if parts else "(host defaults)"


def print_launch_identity(run_dir: Path) -> None:
    """Print the run's frozen launch identity beneath the status table."""
    try:
        print(f"Launch: {render_launch_identity(load_state(run_dir))}")
    except Exception:
        pass


def write_report(run_dir: Path, state: dict[str, Any]) -> None:
    runner_shared.write_report(
        run_dir,
        state,
        labels=CODEX_HOST_LABELS,
        render_launch_identity=render_launch_identity,
    )


def save_state(run_dir: Path, state: dict[str, Any]) -> None:
    runner_shared.save_state(run_dir, state, write_report=write_report)


def build_isolation_notice(lane_root: Path | None) -> str:
    return runner_shared.build_isolation_notice(lane_root)


def route_recovery_turn(
    run_dir: Path, state: dict[str, Any], item: dict[str, Any], recovery: bool
) -> Any:
    return runner_shared.route_recovery_turn(
        run_dir, state, item, recovery, save_state=save_state
    )


def build_prompt(
    item: dict[str, Any],
    state: dict[str, Any],
    run_dir: Path,
    plan_path: Path,
    recovery: bool,
    prior_attempt: dict[str, Any] | None,
    attempt_no: int,
    lane_root: Path | None = None,
) -> str:
    return runner_shared.build_prompt(
        item,
        state,
        run_dir,
        plan_path,
        recovery,
        prior_attempt,
        attempt_no,
        lane_root=lane_root,
        labels=CODEX_HOST_LABELS,
    )


def build_verifier_prompt(
    item: dict[str, Any],
    state: dict[str, Any],
    run_dir: Path,
    plan_path: Path,
) -> str:
    return runner_shared.build_verifier_prompt(
        item, state, run_dir, plan_path, labels=CODEX_HOST_LABELS
    )


def terminate_process(process: subprocess.Popen[Any]) -> None:
    runner_shutdown.terminate_process(process)


def _detect_driver_command() -> str:
    return runner_shared.detect_driver_command(labels=CODEX_HOST_LABELS)


def render_continuation_hint(
    state: dict[str, Any],
    run_dir: Path,
    driver_cmd: str | None = None,
) -> str:
    return runner_shared.render_continuation_hint(
        state, run_dir, driver_cmd, labels=CODEX_HOST_LABELS
    )


def print_status(run_dir: Path) -> None:
    runner_shared.print_status(run_dir, driver_label="codex")


def locked_run(run_dir: Path) -> Any:
    return runner_shared.locked_run(run_dir)


def _budget_breach_recorder(
    run_dir: Path,
    item: dict[str, Any],
    request: runner_stop.StopRequest,
    checkpoint_observer: runner_stop.CheckpointObserver,
) -> Callable[[], None]:
    return runner_shared._budget_breach_recorder(
        run_dir, item, request, checkpoint_observer
    )


def _escalation_recorder(
    run_dir: Path, item: dict[str, Any]
) -> Callable[[int, int, str], None]:
    return runner_shared._escalation_recorder(run_dir, item, labels=CODEX_HOST_LABELS)


def _add_output_mode_flags(
    sub_parser: argparse.ArgumentParser,
    verbosity_default: int | None = 0,
) -> None:
    runner_shared.add_output_mode_flags(
        sub_parser,
        verbosity_default=verbosity_default,
        verbose_help=(
            "Increase live stream detail: -v also shows started events and reasoning, "
            "-vv also shows raw tool arguments. Ignored under --raw/--quiet."
        ),
    )


def extract_profile_clause(argv: Sequence[str]) -> tuple[list[str], str | None]:
    """Split a leading `as <profile>` clause off a Codex start argv."""
    return runner_shared.extract_profile_clause(
        argv, host_cmd=CODEX_HOST_LABELS.command
    )


def resolve_codex(explicit_path: str | None) -> str:
    """Resolve the `codex` executable path, preserving explicit paths verbatim."""
    if explicit_path and str(explicit_path).strip():
        return str(explicit_path).strip()
    found = shutil.which(DEFAULT_CODEX_EXECUTABLE)
    return found or DEFAULT_CODEX_EXECUTABLE


# ---------------------------------------------------------------------------
# Profile resolution (delegates to runner_profiles once `"codex"` is registered)
# ---------------------------------------------------------------------------


def _verification_flag_tristate(args: argparse.Namespace) -> Optional[bool]:
    if getattr(args, "no_verify", False):
        return False
    return getattr(args, "validate", None)


def _resolve_unregistered_codex_launch(
    args: argparse.Namespace,
) -> runner_profiles.ResolvedLaunch:
    """Resolve bare CLI flags before child `14yif-qoj11` registers `"codex"` in `RUNNER_REGISTRY`.

    Named `--profile` and `--verify-with` requests fail closed with `DriverError`.
    """
    requested_profile = getattr(args, "profile", None)
    requested_verify_with = getattr(args, "verify_with", None)
    if requested_profile:
        raise DriverError(
            f"runner profile: cannot resolve named profile {requested_profile!r} because "
            "'codex' is not registered in runner_profiles.RUNNER_REGISTRY yet."
        )
    if requested_verify_with:
        raise DriverError(
            f"runner profile: cannot resolve --verify-with {requested_verify_with!r} because "
            "'codex' is not registered in runner_profiles.RUNNER_REGISTRY yet."
        )

    raw_model = getattr(args, "model", None)
    model_val = (
        raw_model.strip() if isinstance(raw_model, str) and raw_model.strip() else None
    )
    raw_effort = getattr(args, "effort", None)
    effort_val = (
        raw_effort.strip()
        if isinstance(raw_effort, str) and raw_effort.strip()
        else None
    )
    validate_tristate = _verification_flag_tristate(args)
    validate_val = True if validate_tristate is None else bool(validate_tristate)
    raw_exec_prof = getattr(args, "execution_profile", None)
    exec_prof_val = (
        str(raw_exec_prof).strip()
        if isinstance(raw_exec_prof, str) and raw_exec_prof.strip()
        else None
    )

    provenance: dict[str, str] = {
        "runner": runner_profiles.PROVENANCE_EXPLICIT,
        "model": (
            runner_profiles.PROVENANCE_EXPLICIT
            if model_val is not None
            else runner_profiles.PROVENANCE_HOST_DEFAULT
        ),
        "effort": (
            runner_profiles.PROVENANCE_EXPLICIT
            if effort_val is not None
            else runner_profiles.PROVENANCE_HOST_DEFAULT
        ),
        "validate": (
            runner_profiles.PROVENANCE_EXPLICIT
            if validate_tristate is not None
            else runner_profiles.PROVENANCE_SHIPPED
        ),
        "verify_with": runner_profiles.PROVENANCE_SAME_AS_EXECUTOR,
    }
    if exec_prof_val is not None:
        provenance["execution_profile"] = runner_profiles.PROVENANCE_EXPLICIT

    return runner_profiles.ResolvedLaunch(
        runner="codex",
        model=model_val,
        variant=None,
        agent=None,
        validate=validate_val,
        requested_profile=None,
        applied_profile=None,
        config_source=None,
        config_present=False,
        config_digest="",
        provenance=provenance,
        verify_with=None,
        execution_profile=exec_prof_val,
        effort=effort_val,
    )


def resolve_launch_profile(args: argparse.Namespace) -> runner_profiles.ResolvedLaunch:
    """Resolve THIS run's Codex launch identity before any durable side effect.

    When `"codex"` is registered in `runner_profiles.RUNNER_REGISTRY`, delegates to a single
    `runner_profiles.load()` + `runner_profiles.resolve(cfg, runner="codex", ...)` pass.
    Before registration (child `14yif-qoj11`), resolves bare CLI flags with
    `validate_default=True` and refuses named `--profile` / `--verify-with` fail-closed.
    """
    if "codex" not in runner_profiles.RUNNER_REGISTRY:
        return _resolve_unregistered_codex_launch(args)

    validate_tristate = _verification_flag_tristate(args)
    try:
        cfg = runner_profiles.load()
        requested = getattr(
            args, "profile", None
        ) or runner_profiles.state_profile_for_action(
            cfg, "codex", getattr(args, "action", None)
        )
        return runner_profiles.resolve(
            cfg,
            runner="codex",
            profile=requested,
            model=getattr(args, "model", None),
            effort=getattr(args, "effort", None),
            validate=validate_tristate,
            verify_with=getattr(args, "verify_with", None),
        )
    except runner_profiles.RunnerProfileError as exc:
        raise DriverError(f"runner profile: {exc}") from exc


def resolve_launch_pair(
    args: argparse.Namespace,
) -> tuple[runner_profiles.ResolvedLaunch, runner_profiles.ResolvedLaunch | None]:
    """Resolve the Codex executor launch and optional verifier launch from ONE store read."""
    if "codex" not in runner_profiles.RUNNER_REGISTRY:
        return _resolve_unregistered_codex_launch(args), None

    validate_tristate = _verification_flag_tristate(args)
    try:
        cfg = runner_profiles.load()
        requested_profile = getattr(
            args, "profile", None
        ) or runner_profiles.state_profile_for_action(
            cfg, "codex", getattr(args, "action", None)
        )
        executor = runner_profiles.resolve(
            cfg,
            runner="codex",
            profile=requested_profile,
            model=getattr(args, "model", None),
            effort=getattr(args, "effort", None),
            validate=validate_tristate,
            verify_with=getattr(args, "verify_with", None),
        )
        if executor.verify_with is None:
            return executor, None
        verifier = runner_profiles.resolve(
            cfg, runner="codex", profile=executor.verify_with
        )
    except runner_profiles.RunnerProfileError as exc:
        raise DriverError(f"runner profile: {exc}") from exc

    if verifier.config_digest != executor.config_digest:
        raise DriverError(
            "runner profile: the executor and verifier launches were resolved from different "
            "configurations; refusing rather than freezing an inconsistent pair"
        )
    return executor, verifier


def launch_profile_record(
    resolved: runner_profiles.ResolvedLaunch,
) -> dict[str, Any]:
    """Build the durable frozen `options.launch_profile` provenance snapshot."""
    record: dict[str, Any] = {
        "requested": resolved.requested_profile,
        "applied": resolved.applied_profile,
        "runner": resolved.runner,
        "config_source": resolved.config_source,
        "config_present": resolved.config_present,
        "config_digest": resolved.config_digest,
        "model": resolved.model,
        "variant": resolved.variant,
        "agent": resolved.agent,
        "effort": resolved.effort,
        "validate": resolved.validate,
        "provenance": dict(resolved.provenance),
    }
    if resolved.execution_profile is not None:
        record["execution_profile"] = resolved.execution_profile
    return record


# ---------------------------------------------------------------------------
# Lane containment, cross-worktree session guard, and hardened OS sandbox
# ---------------------------------------------------------------------------


def validate_codex_resume_worktree(
    state: Mapping[str, Any],
    session_id: str,
    agent_dir: Path | str,
) -> None:
    """Refuse cross-worktree Codex `exec resume <thread_id>` reuse before subprocess launch."""
    sid = str(session_id).strip()
    if not sid:
        return
    target_dir = str(Path(agent_dir).expanduser().resolve())

    recorded = state.get("codex_session_worktrees")
    if isinstance(recorded, Mapping):
        owner = recorded.get(sid)
        if owner is not None and str(owner).strip():
            owner_resolved = str(Path(str(owner)).expanduser().resolve())
            if owner_resolved != target_dir:
                raise DriverError(
                    f"Refusing cross-worktree Codex session resume: thread {sid!r} "
                    f"belongs to worktree {owner_resolved!r}, not {target_dir!r}."
                )

    queue = state.get("queue")
    if isinstance(queue, Sequence):
        for entry in queue:
            if not isinstance(entry, Mapping):
                continue
            entry_owner_wt = entry.get("codex_session_worktree") or entry.get(
                "lane_worktree"
            )
            if (
                isinstance(entry.get("session_id"), str)
                and entry["session_id"] == sid
                and entry_owner_wt
            ):
                owner_resolved = str(Path(str(entry_owner_wt)).expanduser().resolve())
                if owner_resolved != target_dir:
                    raise DriverError(
                        f"Refusing cross-worktree Codex session resume: thread {sid!r} "
                        f"is bound to lane {owner_resolved!r}, not {target_dir!r}."
                    )
            for att in entry.get("attempts") or ():
                if not isinstance(att, Mapping):
                    continue
                att_sid = att.get("session_id")
                if not isinstance(att_sid, str) or att_sid != sid:
                    continue
                if att.get("session_invalidated_by_switch"):
                    raise DriverError(
                        f"Refusing cross-host Codex session resume: thread {sid!r} "
                        "was invalidated by a host or model switch."
                    )
                owner_wt = att.get("worktree") or entry_owner_wt
                if owner_wt:
                    owner_resolved = str(Path(str(owner_wt)).expanduser().resolve())
                    if owner_resolved != target_dir:
                        raise DriverError(
                            f"Refusing cross-worktree Codex session resume: thread {sid!r} "
                            f"is bound to lane {owner_resolved!r}, not {target_dir!r}."
                        )


def _git_common_dir_str(repo_root: Path) -> str | None:
    """Return the shared git common directory kept read-only by hardened mode."""
    try:
        raw = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--git-common-dir"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if raw.returncode != 0:
        return None
    common = raw.stdout.strip()
    if not common:
        return None
    return str((repo_root / common).resolve())


def _hardened_credential_paths() -> list[str]:
    """Host credential paths excluded from the hardened OS sandbox."""
    home = Path(os.path.expanduser("~"))
    candidates = [
        home / ".ssh",
        home / ".aws",
        home / ".gnupg",
        home / ".netrc",
        home / ".git-credentials",
        home / ".config" / "gh",
        home / ".docker" / "config.json",
        home / ".kube",
        home / ".npmrc",
        home / ".pypirc",
    ]
    return [str(p) for p in candidates if p.exists()]


def _apply_execution_profile(
    state: dict[str, Any],
    item: dict[str, Any],
    argv: list[str],
    agent_dir: str,
    work_dir: str | None,
) -> list[str]:
    """Wrap `argv` in the OS sandbox iff the hardened execution profile is requested.

    Fails closed (`HardModeUnavailableError` / `SandboxProfileError`) whenever hardened OS
    containment is unavailable, `work_dir` is unset, a clean-delta control root is active,
    or `--add-dir` / `--dangerous` is combined with hardened mode.
    """
    options = state.get("options", {}) or {}
    requested = options.get("execution_profile")
    req_norm = (str(requested) if requested is not None else "default").strip().lower()
    if req_norm in ("", "default"):
        select_execution_profile(requested, HostSandboxCapabilities())
        return argv

    try:
        capabilities = runner_shared.ensure_frozen_host_capabilities(
            state,
            "codex",
            detect_host_fn=detect_host_capabilities,
        )
    except Exception:
        capabilities = HostSandboxCapabilities()

    profile = select_execution_profile(requested, capabilities)
    if profile != "hardened":
        return argv

    if options.get("add_dirs"):
        raise SandboxProfileError(
            "the hardened execution profile cannot be combined with --add-dir: "
            "the OS sandbox isolates filesystem access to the lane worktree and "
            "cannot safely grant arbitrary external directories; refusing rather "
            "than silently dropping --add-dir."
        )

    if options.get("dangerous") or options.get("dangerously_bypass"):
        raise SandboxProfileError(
            "the hardened execution profile cannot be combined with "
            "--dangerously-bypass-approvals-and-sandbox (--dangerous): "
            "refusing to weaken containment under hardened mode."
        )

    if not work_dir:
        raise SandboxProfileError(
            "the hardened execution profile requires an isolated lane worktree, but this "
            "turn would run in the main checkout (work_dir is unset). There is no lane "
            "boundary to enforce; refusing rather than pretending to sandbox."
        )

    repo_root = Path(state["repo"]).resolve()
    from agent_workflows import ipd_lifecycle

    if ipd_lifecycle.clean_delta_control_root(repo_root) is not None:
        raise SandboxProfileError(
            "the hardened execution profile is not supported for clean-delta repositories: "
            "the sandbox plan grants no read access to <AW_HOME>/projects/<id>/{config,system,records}, "
            "so the jailed inner aw cannot resolve its project."
        )

    lane_root = Path(work_dir).resolve()
    lane_scratch = (
        lane_root / LANE_SCRATCH_SUBDIR / str(state["run_id"]) / str(item["id6"])
    )
    lane_scratch.mkdir(parents=True, exist_ok=True)

    sibling_lanes = [
        p
        for p in worktrees_root(repo_root).glob("*")
        if p.is_dir() and p.resolve() != lane_root
    ]
    plan = build_sandbox_plan(
        lane_worktree=lane_root,
        lane_scratch=lane_scratch,
        control_root=state.get("control_root") or runner_shared.state_root(repo_root),
        main_worktree=repo_root,
        sibling_lane_roots=sibling_lanes,
        git_common_dir=_git_common_dir_str(repo_root),
        credential_paths=_hardened_credential_paths(),
    )
    return enter_sandbox(
        argv,
        plan,
        capabilities,
        cwd=agent_dir,
        scratch_dir=lane_scratch,
    )


def _codex_posture_record(
    *,
    sandbox: str | None,
    approval_policy: str | None,
    approve_for_me: bool,
    dangerously_bypass: bool,
    add_dirs: Sequence[str],
    is_verifier: bool,
) -> lane_containment.HostPostureRecord:
    """Build the R4.1a host posture record for a Codex lane turn."""
    if dangerously_bypass:
        layers = [
            "Codex CLI --dangerously-bypass-approvals-and-sandbox explicitly opted in",
            *lane_containment.CONTAINMENT_LAYERS_WITHOUT_HOST_DENIAL,
        ]
        posture = lane_containment.HOST_POSTURE_NONE
        reason = (
            "operator explicitly requested --dangerously-bypass-approvals-and-sandbox"
        )
    else:
        sandbox_desc = (
            f"Codex sandbox={sandbox!r} approval_policy={approval_policy!r}"
            if not approve_for_me
            else "Codex --approve-for-me workspace-write policy"
        )
        role_label = "verifier" if is_verifier else "executor"
        layers = [
            f"R4.1 host containment: Codex {role_label} ({sandbox_desc})",
            *lane_containment.CONTAINMENT_LAYERS_WITHOUT_HOST_DENIAL,
        ]
        posture = lane_containment.HOST_POSTURE_DENIED
        reason = f"the runner configured Codex {role_label} with {sandbox_desc}"

    return lane_containment.HostPostureRecord(
        host="codex",
        posture=posture,
        reason=reason,
        layers=tuple(layers),
        requested={
            "sandbox": sandbox,
            "approval_policy": approval_policy,
            "approve_for_me": bool(approve_for_me),
            "dangerously_bypass": bool(dangerously_bypass),
            "add_dirs": list(add_dirs),
            "is_verifier": bool(is_verifier),
        },
        policy_source="codex-exec-flags",
    )


# ---------------------------------------------------------------------------
# JSONL streaming, thread_id extraction, model observation, and redaction
# ---------------------------------------------------------------------------


def _extract_codex_thread_id_from_event(event: Mapping[str, Any]) -> str | None:
    raw = event.get("thread_id")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    thread_obj = event.get("thread")
    if isinstance(thread_obj, Mapping):
        nested = thread_obj.get("id") or thread_obj.get("thread_id")
        if isinstance(nested, str) and nested.strip():
            return nested.strip()
    return None


def _extract_codex_thread_id_from_line(raw_line: str) -> str | None:
    ev, err = host_capability_registry.parse_codex_jsonl_line(raw_line)
    if err is not None or ev is None:
        return None
    return _extract_codex_thread_id_from_event(ev)


def _extract_codex_thread_id_from_log(log_path: Path) -> str | None:
    """Extract Codex `thread_id` directly from a JSONL turn log (without `runner_shared.extract_session_id`)."""
    if not log_path or not log_path.is_file():
        return None
    first_fallback: str | None = None
    try:
        with log_path.open("r", encoding="utf-8", errors="replace") as fh:
            for raw_line in fh:
                ev, err = host_capability_registry.parse_codex_jsonl_line(raw_line)
                if err is not None or ev is None:
                    continue
                tid = _extract_codex_thread_id_from_event(ev)
                if not tid:
                    continue
                if str(ev.get("type") or "").strip() == "thread.started":
                    return tid
                if first_fallback is None:
                    first_fallback = tid
    except OSError:
        return first_fallback
    return first_fallback


def _extract_codex_event_model(event: Mapping[str, Any]) -> str | None:
    for key in ("model", "model_id", "modelName"):
        val = event.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    for container_key in ("thread", "turn", "item", "metadata"):
        sub = event.get(container_key)
        if isinstance(sub, Mapping):
            for key in ("model", "model_id", "modelName"):
                val = sub.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
    return None


def _record_observed_stream_model(session_id: str, model: str | None) -> None:
    sid = session_id.strip()
    if not sid:
        return
    if (
        sid not in _OBSERVED_STREAM_MODELS
        and len(_OBSERVED_STREAM_MODELS) >= _MAX_OBSERVED_STREAM_MODELS
    ):
        oldest = next(iter(_OBSERVED_STREAM_MODELS))
        _OBSERVED_STREAM_MODELS.pop(oldest, None)
    _OBSERVED_STREAM_MODELS[sid] = (
        model.strip() if isinstance(model, str) and model.strip() else None
    )


def observe_host_model(
    session_id: str,
    *,
    options: Mapping[str, Any] | None = None,
    repo_root: Path | str | None = None,
) -> dict[str, Any] | None:
    """Bounded, never-raising observation of the Codex host model from captured turn stream metadata.

    Consumes metadata captured during `run_codex_turn` without spawning any live host
    subprocess (matching `agent_workflows/runners/agy.py::observe_host_model`).
    """
    del options, repo_root
    try:
        if not isinstance(session_id, str) or not session_id.strip():
            return None
        model = _OBSERVED_STREAM_MODELS.pop(session_id.strip(), None)
        if model and isinstance(model, str) and model.strip():
            clean = model.strip()
            provider = clean.split("/", 1)[0] if "/" in clean else ""
            return {
                "host_model": clean,
                "host_model_provider": provider,
                "host_model_source": HOST_MODEL_SOURCE_STREAM,
            }
        return None
    except Exception:
        return None


def _strip_ansi(text: str) -> str:
    return _ANSI_ESCAPE_RE.sub("", text)


def _one_line(text: str, limit: int = 300) -> str:
    collapsed = " ".join(text.split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 3] + "..."


def _has_model_unavailable_text(text: str) -> bool:
    return any(pat.search(text) is not None for pat in _MODEL_UNAVAILABLE_PATTERNS)


def classify_model_unavailable(
    log_path: Path, requested_model: str
) -> tuple[bool, str]:
    """Return `(True, reason)` when `log_path` shows a Codex launch-time model refusal.

    Inspects Codex `turn.failed`, top-level `error`, and bounded plain-text error lines
    directly (independent of `render_stream.py`). Returns `(False, "")` when no model was
    requested, when the log is missing/unreadable, once substantive work
    (`command_execution`/`file_change` or `turn.completed`) occurred, or on unrelated errors.
    """
    if not isinstance(requested_model, str) or not requested_model.strip():
        return False, ""
    if not log_path:
        return False, ""
    path = Path(log_path)
    if not path.is_file():
        return False, ""

    structured_errors: list[tuple[str, str]] = []
    plain_lines: list[str] = []

    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for raw_line in handle:
                stripped = raw_line.strip()
                if not stripped:
                    continue
                ev, err = host_capability_registry.parse_codex_jsonl_line(stripped)
                if err is None and ev is not None:
                    etype = str(ev.get("type") or "").strip()
                    if etype == "turn.completed":
                        return False, ""
                    if etype in ("item.started", "item.updated", "item.completed"):
                        item = ev.get("item")
                        if isinstance(item, Mapping):
                            itype = str(item.get("type") or "").strip()
                            if itype in _CODEX_SUBSTANTIVE_WORK_ITEM_TYPES:
                                return False, ""
                    elif etype in ("turn.failed", "error"):
                        msg = host_capability_registry._extract_codex_error_message(ev)
                        err_code = ""
                        err_obj = ev.get("error")
                        if isinstance(err_obj, Mapping):
                            raw_code = err_obj.get("code") or err_obj.get("name")
                            if isinstance(raw_code, str):
                                err_code = raw_code.strip()
                        if not err_code and isinstance(ev.get("code"), str):
                            err_code = str(ev.get("code") or "").strip()
                        structured_errors.append((err_code, msg))
                    continue

                if len(plain_lines) < _MAX_PLAIN_ERROR_LINES:
                    cleaned = _strip_ansi(stripped).strip()
                    if cleaned:
                        plain_lines.append(cleaned)
    except OSError:
        return False, ""

    for err_code, err_msg in reversed(structured_errors):
        combined = (
            f"{err_code}: {err_msg}"
            if (err_code and err_msg)
            else (err_msg or err_code)
        )
        if (
            err_code.lower() in _MODEL_UNAVAILABLE_ERROR_NAMES
            or _has_model_unavailable_text(combined)
        ):
            return True, _one_line(combined, 300)

    for plain_line in plain_lines:
        if _has_model_unavailable_text(plain_line):
            return True, _one_line(plain_line, 300)

    stderr_path = path.with_suffix(".stderr.log")
    if stderr_path.is_file():
        try:
            with stderr_path.open("r", encoding="utf-8", errors="replace") as err_fh:
                for idx, raw_line in enumerate(err_fh):
                    if idx >= _MAX_PLAIN_ERROR_LINES:
                        break
                    cleaned = _strip_ansi(raw_line).strip()
                    if cleaned and _has_model_unavailable_text(cleaned):
                        return True, _one_line(cleaned, 300)
        except OSError:
            pass

    return False, ""


def is_codex_safe_checkpoint(line: str) -> bool:
    """Return True when a Codex `exec --json` JSONL line marks a safe stop checkpoint."""
    ev, err = host_capability_registry.parse_codex_jsonl_line(line)
    if err is not None or ev is None:
        return False
    ev_type = str(ev.get("type") or "").strip()
    if ev_type == "turn.completed":
        return True
    if ev_type == "item.completed":
        item = ev.get("item")
        if isinstance(item, Mapping):
            item_type = str(item.get("type") or "").strip()
            if item_type in _CODEX_TOOL_ITEM_TYPES:
                return True
    return False


def render_codex_event(
    raw_line: str,
    pal: Palette,
    *,
    verbosity: int = 0,
    repo_root: str | Path | None = None,
    work_dir: str | Path | None = None,
    tracker: StreamTracker | None = None,
) -> str | None:
    """Render one Codex `exec --json` `ThreadEvent` line for live operator output.

    Contract (shared with `host_sandbox_profile._probe_host_event_renderer`):
    - Returns a non-empty rendered string containing the tool item type (e.g.
      `"command_execution"`) for canonical Codex tool item events.
    - Returns `None` for well-formed non-tool control events (such as `thread.started`,
      `turn.started`, or unknown structured JSON objects) so capability probes distinguish
      a real parser from a passthrough.
    - Returns a fallback string for unparseable non-empty plain-text lines.
    """
    del repo_root, work_dir
    stripped = raw_line.strip()
    if not stripped:
        return None

    ev, err = host_capability_registry.parse_codex_jsonl_line(stripped)
    if err is not None or ev is None:
        return f"  {stripped}"

    ev_type = str(ev.get("type") or "").strip()

    if ev_type in ("thread.started", "turn.started"):
        return None

    if ev_type in ("turn.failed", "error"):
        msg = host_capability_registry._extract_codex_error_message(ev)
        return pal(f"  ! codex error: {msg}", "red")

    if ev_type == "turn.completed":
        if tracker is not None:
            usage = ev.get("usage")
            if isinstance(usage, Mapping):
                try:
                    inp = int(usage.get("input_tokens") or 0)
                    out = int(usage.get("output_tokens") or 0)
                    cache = int(usage.get("cached_input_tokens") or 0)
                    tracker.update(inp=inp, out=out, cache=cache, cost=0.0)
                except (TypeError, ValueError):
                    pass
        return None

    if ev_type in ("item.started", "item.updated", "item.completed"):
        item = ev.get("item")
        if not isinstance(item, Mapping):
            return None
        item_type = str(item.get("type") or "").strip()
        is_completed = ev_type == "item.completed"

        if item_type == "command_execution":
            if not is_completed and verbosity < 1:
                return None
            cmd = str(item.get("command") or "").strip()
            exit_code = item.get("exit_code")
            status_tag = ""
            if is_completed and exit_code is not None and exit_code != 0:
                status_tag = f" [exit {exit_code}]"
            elif not is_completed:
                status_tag = " [started]"
            if cmd:
                return pal(f"  > command_execution{status_tag}: {cmd}", "cyan")
            return pal(f"  > command_execution{status_tag}", "cyan")

        if item_type == "file_change":
            changes = item.get("changes")
            paths: list[str] = []
            if isinstance(changes, list):
                for ch in changes:
                    if isinstance(ch, Mapping):
                        p = ch.get("path")
                        if isinstance(p, str) and p.strip():
                            paths.append(p.strip())
                            if tracker is not None and is_completed:
                                tracker.note_modified_file(p.strip())
            if not is_completed and verbosity < 1:
                return None
            detail = ", ".join(paths[:5])
            if len(paths) > 5:
                detail += f" (+{len(paths) - 5} more)"
            if detail:
                return pal(f"  > file_change: {detail}", "cyan")
            return pal("  > file_change", "cyan")

        if item_type == "mcp_tool_call":
            if not is_completed and verbosity < 1:
                return None
            server = str(item.get("server") or "").strip()
            tool = str(item.get("tool") or "").strip()
            label = f"{server}.{tool}" if (server and tool) else (tool or server)
            if label:
                return pal(f"  > mcp_tool_call: {label}", "cyan")
            return pal("  > mcp_tool_call", "cyan")

        if item_type == "web_search":
            if not is_completed and verbosity < 1:
                return None
            query = str(item.get("query") or "").strip()
            if query:
                return pal(f"  > web_search: {query}", "cyan")
            return pal("  > web_search", "cyan")

        if item_type == "collab_tool_call":
            if not is_completed and verbosity < 1:
                return None
            tool = str(item.get("tool") or "").strip()
            if tool:
                return pal(f"  > collab_tool_call: {tool}", "cyan")
            return pal("  > collab_tool_call", "cyan")

        if item_type == "agent_message":
            if not is_completed:
                return None
            text = str(item.get("text") or "").strip()
            return f"  {text}" if text else None

        if item_type == "error":
            if not is_completed:
                return None
            msg = str(item.get("message") or "").strip()
            return pal(f"  ! codex item error: {msg}", "yellow") if msg else None

        if item_type == "reasoning" and is_completed and verbosity >= 1:
            text = str(item.get("text") or "").strip()
            if text:
                return pal(f"  ... {_one_line(text, 200)}", "dim")
            return None

        return None

    return None


def _build_codex_redaction_policy(
    *,
    env: Mapping[str, str],
    extra_secrets: Sequence[str] = (),
) -> RedactionPolicy:
    """Build a `RedactionPolicy` redacting `OPENAI_API_KEY`, `CODEX_ACCESS_TOKEN`, and synthetic tokens."""
    patterns: list[str | re.Pattern[str]] = list(_DEFAULT_CODEX_SECRET_PATTERNS)
    for env_key in ("OPENAI_API_KEY", "CODEX_ACCESS_TOKEN"):
        val = str(env.get(env_key) or "").strip()
        if len(val) >= 4:
            patterns.append(val)
    for extra in extra_secrets:
        if isinstance(extra, str) and len(extra.strip()) >= 4:
            patterns.append(extra.strip())
    return RedactionPolicy(
        patterns=patterns,
        sensitive_keys=list(_DEFAULT_CODEX_SENSITIVE_KEYS),
        mask="[REDACTED]",
    )


def _augment_policy_with_secret_scanner(base: RedactionPolicy) -> RedactionPolicy:
    """Augment `base` with canonical secret-scanner rules when boundary redaction flags a leak."""
    patterns: list[str | re.Pattern[str]] = list(base.patterns)
    try:
        from agent_workflows import security_hardening as _sh

        scanner = _sh._load_scan_secrets()
        for rule in getattr(scanner, "RULES", ()):
            if (
                len(rule) >= 3
                and rule[1] == "secret"
                and isinstance(rule[2], re.Pattern)
            ):
                patterns.append(rule[2])
    except Exception:
        pass
    return RedactionPolicy(
        patterns=patterns,
        sensitive_keys=list(base.sensitive_keys),
        mask=base.mask,
        custom_hook=base.custom_hook,
    )


def _redact_codex_text(text: str, policy: RedactionPolicy) -> tuple[str, bool]:
    if not text:
        return "", False
    redacted, was_redacted = policy.redact({"text": text})
    return str(redacted.get("text", text)), bool(was_redacted)


def _redact_codex_jsonl_line(
    raw_line: str, policy: RedactionPolicy
) -> tuple[str, bool]:
    """Redact one JSONL line while preserving valid JSON structure when parseable."""
    stripped = raw_line.strip()
    if not stripped:
        return raw_line, False
    ev, err = host_capability_registry.parse_codex_jsonl_line(stripped)
    if err is None and ev is not None:
        redacted_ev, was_redacted = policy.redact(ev)
        if not was_redacted:
            return raw_line, False
        redacted_ev.pop("redacted", None)
        suffix = "\n" if raw_line.endswith("\n") else ""
        return json.dumps(redacted_ev) + suffix, True
    return _redact_codex_text(raw_line, policy)


def _effective_codex_return_code(
    classification: host_capability_registry.CodexStreamClassification,
) -> int:
    """Map fail-closed Codex stream classification to an unambiguous return code."""
    if classification.ok:
        return 0
    if classification.classification == host_capability_registry.CODEX_OUTCOME_TIMEOUT:
        return 124
    if (
        classification.classification
        == host_capability_registry.CODEX_OUTCOME_INTERRUPTED
    ):
        return 130
    if classification.exit_code != 0:
        return int(classification.exit_code)
    return 1


# ---------------------------------------------------------------------------
# Core Codex CLI turn execution (E-02, E-03)
# ---------------------------------------------------------------------------


def _resolve_turn_sandbox_and_approval(
    options: Mapping[str, Any],
    *,
    is_verifier: bool,
    read_only: bool,
    is_resume: bool,
) -> tuple[str | None, str | None, bool, bool]:
    """Resolve `(sandbox, approval_policy, approve_for_me, dangerously_bypass)` for one turn."""
    if is_verifier or read_only:
        return (
            DEFAULT_VERIFIER_SANDBOX,
            DEFAULT_APPROVAL_POLICY,
            False,
            False,
        )

    dangerous = bool(options.get("dangerous") or options.get("dangerously_bypass"))
    approve_for_me = bool(options.get("approve_for_me", False))
    explicit_sandbox = options.get("sandbox")
    explicit_approval = options.get("approval_policy")

    if dangerous:
        if explicit_sandbox:
            raise DriverError(
                "--dangerously-bypass-approvals-and-sandbox (--dangerous) cannot be "
                "combined with --sandbox."
            )
        if approve_for_me:
            raise DriverError(
                "--dangerously-bypass-approvals-and-sandbox (--dangerous) cannot be "
                "combined with --approve-for-me."
            )
        return None, None, False, True

    if approve_for_me:
        if is_resume:
            raise DriverError(
                "--approve-for-me is not supported on codex exec resume turns."
            )
        if explicit_sandbox:
            raise DriverError("--approve-for-me cannot be combined with --sandbox.")
        if explicit_approval:
            raise DriverError(
                "--approve-for-me cannot be combined with --approval-policy."
            )
        return None, None, True, False

    sandbox = (
        str(explicit_sandbox).strip()
        if isinstance(explicit_sandbox, str) and explicit_sandbox.strip()
        else DEFAULT_EXECUTOR_SANDBOX
    )
    approval_policy = (
        str(explicit_approval).strip()
        if isinstance(explicit_approval, str) and explicit_approval.strip()
        else DEFAULT_APPROVAL_POLICY
    )
    return sandbox, approval_policy, False, False


def run_codex_turn(
    state: dict[str, Any],
    run_dir: Path,
    item: dict[str, Any],
    prompt_path: Path,
    attempt_no: int,
    session_id: str | None = None,
    use_continue: bool = False,
    *,
    fresh_session: bool = False,
    is_verifier: bool = False,
    read_only: bool = False,
    use_verifier_launch: bool = False,
    log_suffix: str = "",
    label_suffix: str = "",
    work_dir: str | None = None,
    tracker: StreamTracker | None = None,
    telemetry_phase: str = runner_shared.TELEMETRY_PHASE_EXECUTE,
) -> tuple[int, str | None, Path, list[str]]:
    """Execute one Codex CLI `exec --json` / `exec resume --json` turn fail-closed.

    Returns the canonical 4-tuple `(returncode, session_id, log_path, argv)`.
    """
    del label_suffix
    options = state.get("options", {}) or {}
    codex_bin = resolve_codex(options.get("codex_executable") or options.get("codex"))
    prompt_text = prompt_path.read_text(encoding="utf-8")
    timeout = options.get("timeout", DEFAULT_TIMEOUT)
    agent_dir = str(Path(work_dir or state["repo"]).expanduser().resolve())
    isolated_turn = bool(work_dir)

    if is_verifier and (session_id or use_continue):
        raise DriverError(
            "Refusing to launch Codex verifier turn with an inherited session_id or "
            "continue flag (verification must always run in a fresh session)."
        )

    effective_resume_id: str | None = None
    if not fresh_session and not is_verifier and session_id:
        validate_codex_resume_worktree(state, session_id, agent_dir)
        effective_resume_id = str(session_id).strip()

    add_dirs = (
        []
        if (is_verifier or read_only)
        else runner_shared.normalize_add_dirs(options.get("add_dirs"))
    )

    is_read_only = bool(
        read_only or item.get("action") == host_sandbox_profile.ACTION_READ_ONLY
    )
    sandbox_val, approval_val, approve_for_me, dangerously_bypass = (
        _resolve_turn_sandbox_and_approval(
            options,
            is_verifier=is_verifier,
            read_only=is_read_only,
            is_resume=effective_resume_id is not None,
        )
    )

    is_review = item.get("action") == "review"
    verify_launch = (is_verifier or use_verifier_launch) and bool(
        options.get("verify_launch_profile")
    )
    if verify_launch:
        model_flag = options.get("verify_model")
        effective_effort = options.get("verify_effort")
    else:
        model_flag = options.get("explicit_model")
        if model_flag is None and "explicit_model" not in options:
            model_flag = options.get("model")
        elif model_flag is None:
            model_flag = options.get("model")
        effective_effort = (
            options.get("review_effort")
            if (is_review and options.get("review_effort"))
            else options.get("effort")
        )

    argv_prompt, indirected_prompt_path = runner_shared.bound_prompt_for_argv(
        prompt_text, agent_dir=agent_dir
    )

    output_mode = options.get("output_mode", "clean")
    verbosity = int(options.get("verbosity") or 0)
    pal = Palette(should_color(sys.stdout), use_unicode=should_unicode(sys.stdout))
    log_path = attempt_log_path(run_dir, item, attempt_no, suffix=log_suffix)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    user_config_handle: Any = None
    aw_home_handle: Any = None
    redacted_stdout_lines: list[str] = []
    stderr_chunks: list[str] = []
    any_redacted = False
    raw_rc = 1
    timed_out = False
    interrupted = False
    live_thread_id: str | None = None
    observed_stream_model: str | None = None
    started_mono = time.monotonic()

    try:
        try:
            argv = host_capability_registry.build_codex_exec_argv(
                argv_prompt,
                executable=codex_bin,
                work_dir=None if effective_resume_id else agent_dir,
                session_id=effective_resume_id,
                model=str(model_flag) if model_flag else None,
                reasoning_effort=str(effective_effort) if effective_effort else None,
                sandbox=sandbox_val,
                add_dirs=add_dirs or None,
                approval_policy=approval_val,
                approve_for_me=approve_for_me,
                dangerously_bypass=dangerously_bypass,
                skip_git_repo_check=bool(options.get("skip_git_repo_check", False)),
                ephemeral=bool(options.get("ephemeral", False)),
            )
        except ValueError as exc:
            raise DriverError(str(exc)) from exc

        argv = _apply_execution_profile(state, item, argv, agent_dir, work_dir)

        from agent_workflows import config as _config
        from agent_workflows import git_commit_helper as _gch
        from agent_workflows import ipd_lifecycle

        child_env = pinned_child_env()
        runner_shared.scrub_driver_restart_env(child_env)
        child_env.pop("PWD", None)
        child_env.pop("OLDPWD", None)
        # Preserve user HOME and CODEX_HOME for Codex CLI auth while isolating AW_* below.

        self_finalize = options.get("self_finalize", True)
        if isolated_turn and self_finalize:
            child_env[ipd_lifecycle.EXECUTION_ROLE_ENV] = ipd_lifecycle.ROLE_WORKER
        else:
            child_env.pop(ipd_lifecycle.EXECUTION_ROLE_ENV, None)

        if state.get("run_id"):
            child_env[_gch.RUN_ID_ENV] = str(state["run_id"])
        else:
            child_env.pop(_gch.RUN_ID_ENV, None)
        if item.get("id6"):
            child_env[_gch.ITEM_ID6_ENV] = str(item["id6"])
        else:
            child_env.pop(_gch.ITEM_ID6_ENV, None)

        codex_runner_trailer = getattr(
            _gch, "RUNNER_CODEX_RUN", CODEX_HOST_LABELS.command
        )
        _gch.export_agent_child_env(
            child_env,
            Path(agent_dir),
            runner=codex_runner_trailer,
            model=str(model_flag or "") or None,
        )

        user_config_handle = runner_shared.prepare_agent_user_config(
            run_dir, item, attempt_no, suffix=log_suffix
        )
        if user_config_handle is not None:
            child_env[_config.CONFIG_DIR_ENV] = str(user_config_handle.path)
        else:
            child_env.pop(_config.CONFIG_DIR_ENV, None)

        aw_home_handle = runner_shared.prepare_agent_aw_home(
            run_dir,
            item,
            attempt_no,
            suffix=log_suffix,
            repo=Path(state["repo"]),
            agent_dir=Path(agent_dir),
        )
        if aw_home_handle is not None:
            child_env[runner_shared.AW_HOME_ENV] = str(aw_home_handle.path)

        redaction_policy = _build_codex_redaction_policy(env=os.environ)

        if isolated_turn:
            lane_containment.record_host_posture(
                run_dir,
                item,
                attempt_no,
                _codex_posture_record(
                    sandbox=sandbox_val,
                    approval_policy=approval_val,
                    approve_for_me=approve_for_me,
                    dangerously_bypass=dangerously_bypass,
                    add_dirs=add_dirs,
                    is_verifier=is_verifier,
                ),
            )

        stall_timeout = options.get("stall_timeout", DEFAULT_STALL_TIMEOUT)
        queue = state.get("queue", [])
        total_items = dispatchable_work_total(queue) or 1
        current_idx = completed_work_count(item, state)
        is_tty = bool(getattr(sys.stdout, "isatty", None) and sys.stdout.isatty())
        run_start_mono = state.get("_invocation_start_mono")
        if run_start_mono is None:
            run_start_mono = time.monotonic()

        if tracker is not None:
            tracker.begin_turn()

        telemetry_identity = runner_shared.telemetry_identity(
            run_id=str(state.get("run_id") or ""),
            item=item,
            attempt_no=attempt_no,
            phase=telemetry_phase,
            host="codex",
        )

        popen_kwargs: dict[str, Any] = {
            "shell": False,
            "cwd": agent_dir,
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "bufsize": 1,
            "env": child_env,
        }
        if os.name == "posix":
            popen_kwargs["start_new_session"] = True

        with (
            runner_shared.turn_telemetry(
                run_dir,
                telemetry_identity,
                repo=state.get("repo"),
                extra_context={"model": model_flag},
            ),
            log_path.open("w", encoding="utf-8") as log,
        ):
            process = runner_shutdown.track_child(
                subprocess.Popen(argv, **popen_kwargs)
            )
            if process.stdout is None:
                terminate_process(process)
                raise DriverError("Failed to open child codex stdout stream")

            def _drain_stderr() -> None:
                if process.stderr is None:
                    return
                try:
                    for chunk in process.stderr:
                        stderr_chunks.append(chunk)
                except Exception:
                    pass

            stderr_thread = threading.Thread(
                target=_drain_stderr, name="codex-stderr-drain", daemon=True
            )
            stderr_thread.start()

            suite_observer = stall_progress.SuiteHeartbeatObserver(
                state.get("run_id"), item.get("id6")
            )
            watchdog = StallWatchdog(
                process,
                timeout=stall_timeout,
                progress_checker=suite_observer.poll,
            )
            checkpoint_observer = runner_stop.CheckpointObserver(
                detector=is_codex_safe_checkpoint
            )
            breach_watch: runner_stop.BudgetBreachWatch | None = None
            forced: dict[str, Any] = {}

            def _note_force(level: int, requester: str) -> None:
                if forced:
                    return
                forced["level"] = level
                forced["requester"] = requester
                report = runner_shutdown.clean_shutdown(process, run_dir=run_dir)
                if not report.all_satisfied:
                    print(report.render(), file=sys.stderr)

            force_watch = runner_stop.ForceStopWatch(
                run_dir,
                on_force=_note_force,
                is_alive=lambda: process.poll() is None,
            )
            escalation_watch = runner_stop.EscalationWatch(
                run_dir,
                on_escalate=_escalation_recorder(run_dir, item),
                is_alive=lambda: process.poll() is None,
            )

            def _raise_if_forced() -> None:
                if not forced:
                    return
                raise runner_stop.StopNowForce(
                    level=forced.get("level", runner_stop.LEVEL_NOW_FORCE),
                    requester=forced.get("requester", ""),
                    events_seen=checkpoint_observer.events_seen,
                    prior_completed_index=checkpoint_observer.last_checkpoint_index,
                    prior_completed_label=checkpoint_observer.last_checkpoint_label,
                )

            turn_bounds = lane_containment.TurnBoundWatch(
                reap=lane_containment.bound_expiry_reaper(process, run_dir, item),
                is_alive=lambda: process.poll() is None,
                max_turn_timeout=lane_containment.driver_bound_for_host(
                    lane_containment.parse_host_ceiling_seconds(timeout)
                ),
            )
            missing_input = lane_containment.MissingInputObserver(state["repo"])
            host_truncation = lane_containment.HostTruncationObserver()

            try:
                with (
                    open_or_reuse_statusline(
                        pal=pal,
                        stream=sys.stdout,
                        tracker=tracker,
                        interval=1.0 if is_tty and output_mode == "clean" else 0.0,
                        current_idx=current_idx,
                        total_items=total_items or 1,
                        setid=item.get("setid", ""),
                        id6=item.get("id6", ""),
                        run_start_mono=run_start_mono,
                        watchdog=watchdog,
                        action=statusline_action_for_item(item),
                        artifact_kind=statusline_artifact_kind_for_item(item),
                        activity=activity_for_item(
                            item, telemetry_phase=telemetry_phase
                        ),
                        runner="codex",
                        model=runner_shared.launch_model_for_role(
                            options, role="verify" if verify_launch else "execute"
                        )[0]
                        or None,
                        variant=effective_effort,
                        run_dir=run_dir,
                        state=state,
                    ) as statusline,
                    watchdog,
                    force_watch,
                    escalation_watch,
                    turn_bounds,
                ):
                    for raw_line in runner_shutdown.iter_process_stdout(process.stdout):
                        safe_line, line_redacted = _redact_codex_jsonl_line(
                            raw_line, redaction_policy
                        )
                        if line_redacted:
                            any_redacted = True
                        redacted_stdout_lines.append(safe_line)
                        log.write(safe_line)
                        log.flush()
                        statusline.touch("stdout")
                        watchdog.touch()

                        ev_parsed, ev_err = (
                            host_capability_registry.parse_codex_jsonl_line(safe_line)
                        )
                        if ev_err is None and ev_parsed is not None:
                            tid = _extract_codex_thread_id_from_event(ev_parsed)
                            if tid and (
                                str(ev_parsed.get("type") or "").strip()
                                == "thread.started"
                                or live_thread_id is None
                            ):
                                live_thread_id = tid
                            ev_model = _extract_codex_event_model(ev_parsed)
                            if ev_model and observed_stream_model is None:
                                observed_stream_model = ev_model
                                if not statusline.model:
                                    statusline.update_model(ev_model)
                                state["_observed_model"] = ev_model

                        if observed_stream_model is None and not statusline.model:
                            live_model = extract_stream_event_model(safe_line)
                            if live_model:
                                observed_stream_model = live_model
                                statusline.update_model(live_model)
                                state["_observed_model"] = live_model

                        level = runner_stop.poll_stop(run_dir)
                        missing_input.note_line(safe_line, run_dir, item, attempt_no)
                        host_truncation.note_line(safe_line)

                        if level is not None and level >= runner_stop.LEVEL_NOW_FORCE:
                            _note_force(
                                level,
                                (lambda r: r.requester if r is not None else "unknown")(
                                    runner_stop.read_stop_request(run_dir)
                                ),
                            )
                        _raise_if_forced()

                        if level is not None and level >= runner_stop.LEVEL_NOW:
                            if not checkpoint_observer.pending:
                                request = runner_stop.read_stop_request(run_dir)
                                checkpoint_observer.request(
                                    level,
                                    request.requester
                                    if request is not None
                                    else "unknown",
                                )
                                print(
                                    f"stop requested: level {level} "
                                    f"({runner_stop.LEVEL_NAMES.get(level, 'unknown')}); "
                                    "the current turn will stop at its next observed safe checkpoint",
                                    file=sys.stderr,
                                )
                                if request is not None:
                                    remaining = runner_stop.deadline_seconds_remaining(
                                        request
                                    )
                                    breach_watch = runner_stop.BudgetBreachWatch(
                                        deadline_monotonic=time.monotonic()
                                        + max(0.0, remaining),
                                        on_breach=_budget_breach_recorder(
                                            run_dir, item, request, checkpoint_observer
                                        ),
                                        is_alive=lambda: process.poll() is None,
                                    )
                                    breach_watch.__enter__()
                        if checkpoint_observer.observe(safe_line):
                            raise runner_stop.StopAtCheckpoint(checkpoint_observer)

                        display_repo_root = state.get("repo") or agent_dir
                        if output_mode == "raw":
                            sys.stdout.write(safe_line)
                            sys.stdout.flush()
                            if tracker is not None:
                                render_codex_event(
                                    safe_line,
                                    pal,
                                    verbosity=verbosity,
                                    repo_root=display_repo_root,
                                    work_dir=work_dir,
                                    tracker=tracker,
                                )
                        elif output_mode == "clean":
                            rendered = render_codex_event(
                                safe_line,
                                pal,
                                verbosity=verbosity,
                                repo_root=display_repo_root,
                                work_dir=work_dir,
                                tracker=tracker,
                            )
                            if rendered is not None:
                                statusline.write_event(rendered)
                        elif tracker is not None:
                            render_codex_event(
                                safe_line,
                                pal,
                                verbosity=verbosity,
                                repo_root=display_repo_root,
                                work_dir=work_dir,
                                tracker=tracker,
                            )
                    _raise_if_forced()
            except BaseException:
                interrupted = True
                if breach_watch is not None:
                    breach_watch.__exit__(None, None, None)
                report = runner_shutdown.clean_shutdown(process, run_dir=run_dir)
                if not report.all_satisfied:
                    print(report.render(), file=sys.stderr)
                stderr_thread.join(timeout=2.0)
                log.flush()
                with contextlib.suppress(OSError):
                    os.fsync(log.fileno())
                if watchdog.stalled:
                    timeout_val = int(watchdog.timeout) if watchdog.timeout else 0
                    stalled_sid = (
                        live_thread_id
                        or _extract_codex_thread_id_from_log(log_path)
                        or effective_resume_id
                    )
                    if stalled_sid and not is_verifier:
                        state.setdefault("codex_session_worktrees", {})[stalled_sid] = (
                            agent_dir
                        )
                        item["codex_session_worktree"] = agent_dir
                    raise StallTimeout(
                        f"Codex child turn stalled: no output for {timeout_val}s",
                        session_id=stalled_sid,
                    ) from None
                raise
            finally:
                if breach_watch is not None:
                    breach_watch.__exit__(None, None, None)
                if host_truncation.truncated:
                    with contextlib.suppress(Exception):
                        lane_containment.record_host_truncation(
                            run_dir, item, attempt_no, host_truncation
                        )

            if watchdog.stalled:
                stderr_thread.join(timeout=2.0)
                log.flush()
                with contextlib.suppress(OSError):
                    os.fsync(log.fileno())
                timeout_val = int(watchdog.timeout) if watchdog.timeout else 0
                stalled_sid = (
                    live_thread_id
                    or _extract_codex_thread_id_from_log(log_path)
                    or effective_resume_id
                )
                if stalled_sid and not is_verifier:
                    state.setdefault("codex_session_worktrees", {})[stalled_sid] = (
                        agent_dir
                    )
                    item["codex_session_worktree"] = agent_dir
                raise StallTimeout(
                    f"Codex child turn stalled: no output for {timeout_val}s",
                    session_id=stalled_sid,
                )

            raw_rc = process.wait()
            stderr_thread.join(timeout=2.0)
            timed_out = bool(getattr(turn_bounds, "fired", False))
            log.flush()
            with contextlib.suppress(OSError):
                os.fsync(log.fileno())
    finally:
        runner_shared.cleanup_materialized_prompt(indirected_prompt_path)
        with contextlib.suppress(Exception):
            suite_cache.remove_heartbeat_file(state.get("run_id"), item.get("id6"))
        if user_config_handle is not None:
            runner_shared.reconcile_agent_user_config(user_config_handle, run_dir, item)
        if aw_home_handle is not None:
            runner_shared.reconcile_agent_aw_home(aw_home_handle, run_dir, item)

    # Redact captured stdout and stderr through BOTH RedactionPolicy and host_runner.redact_worker_output.
    raw_stderr = "".join(stderr_chunks)
    redacted_stderr, stderr_redacted = _redact_codex_text(raw_stderr, redaction_policy)
    if stderr_redacted:
        any_redacted = True
    redacted_stdout = "".join(redacted_stdout_lines)

    duration_ms = int((time.monotonic() - started_mono) * 1000)
    raw_worker = host_runner.RawWorkerResult(
        exit_code=raw_rc,
        stdout=redacted_stdout,
        stderr=redacted_stderr,
        diff="",
        changed_files=(),
        timed_out=timed_out,
        cancelled=interrupted,
        duration_ms=duration_ms,
        truncated=False,
    )
    redacted_worker, boundary_result = host_runner.redact_worker_output(
        raw_worker,
        repo_root=Path(state["repo"]) if state.get("repo") else None,
    )
    final_stdout = redacted_worker.stdout
    final_stderr = redacted_worker.stderr

    effective_redaction_policy = redaction_policy
    if hasattr(boundary_result, "ok") and not getattr(boundary_result, "ok", True):
        any_redacted = True
        effective_redaction_policy = _augment_policy_with_secret_scanner(
            redaction_policy
        )
        scrubbed_lines: list[str] = []
        for line in final_stdout.splitlines(keepends=True):
            scrubbed_line, _ = _redact_codex_jsonl_line(
                line, effective_redaction_policy
            )
            scrubbed_lines.append(scrubbed_line)
        final_stdout = "".join(scrubbed_lines)
        final_stderr, _ = _redact_codex_text(final_stderr, effective_redaction_policy)
        log_path.write_text(final_stdout, encoding="utf-8")

    if final_stderr.strip():
        stderr_log_path = log_path.with_suffix(".stderr.log")
        stderr_log_path.write_text(final_stderr, encoding="utf-8")

    classification = host_capability_registry.classify_codex_jsonl_stream(
        final_stdout,
        raw_rc,
        stderr=final_stderr,
        timed_out=timed_out,
        interrupted=interrupted,
    )
    safe_error_msg, err_redacted = _redact_codex_text(
        classification.error_message, effective_redaction_policy
    )
    if err_redacted:
        any_redacted = True

    effective_rc = _effective_codex_return_code(classification)
    captured_session_id = (
        classification.thread_id
        or live_thread_id
        or _extract_codex_thread_id_from_log(log_path)
        or (None if (fresh_session or is_verifier) else effective_resume_id)
    )

    if captured_session_id:
        _record_observed_stream_model(captured_session_id, observed_stream_model)
        if not is_verifier:
            state.setdefault("codex_session_worktrees", {})[captured_session_id] = (
                agent_dir
            )
            item["codex_session_worktree"] = agent_dir

    model_unavail = False
    model_unavail_reason = ""
    if not classification.ok and isinstance(model_flag, str) and model_flag.strip():
        model_unavail, model_unavail_reason = classify_model_unavailable(
            log_path, model_flag
        )
        if model_unavail_reason:
            model_unavail_reason, _ = _redact_codex_text(
                model_unavail_reason, effective_redaction_policy
            )

    cls_summary: dict[str, Any] = {
        "ok": classification.ok,
        "classification": classification.classification,
        "raw_exit_code": raw_rc,
        "effective_exit_code": effective_rc,
        "session_id": captured_session_id,
        "error_message": safe_error_msg[:500],
        "event_count": classification.event_count,
        "malformed_count": len(classification.malformed_lines),
        "was_redacted": any_redacted,
        "is_verifier": is_verifier,
        "model_unavailable": model_unavail,
        "model_unavailable_reason": model_unavail_reason[:300],
    }
    item["last_codex_classification"] = cls_summary
    attempts = item.get("attempts")
    if isinstance(attempts, list) and attempts and isinstance(attempts[-1], dict):
        key_prefix = "verify_codex" if is_verifier else "codex"
        attempts[-1][f"{key_prefix}_classification"] = classification.classification
        attempts[-1][f"{key_prefix}_raw_exit_code"] = raw_rc
        attempts[-1][f"{key_prefix}_error"] = safe_error_msg[:500]
        attempts[-1][f"{key_prefix}_redacted"] = any_redacted

    with contextlib.suppress(Exception):
        append_jsonl(
            run_dir / "events.jsonl",
            {
                "at": utc_now(),
                "event": "codex-turn-classified",
                "id6": item.get("id6"),
                "attempt": attempt_no,
                "is_verifier": is_verifier,
                "ok": classification.ok,
                "classification": classification.classification,
                "raw_exit_code": raw_rc,
                "effective_exit_code": effective_rc,
                "session_id": captured_session_id,
                "error_message": safe_error_msg[:300],
                "was_redacted": any_redacted,
                "model_unavailable": model_unavail,
            },
        )

    if not classification.ok:
        detail = safe_error_msg or f"classification={classification.classification}"
        print(
            pal(
                f"  ! IPD {item.get('id6', '')} Codex turn failed "
                f"({classification.classification}, raw_exit={raw_rc}): {detail}",
                "red",
            ),
            file=sys.stderr,
            flush=True,
        )

    return effective_rc, captured_session_id, log_path, argv


# ---------------------------------------------------------------------------
# HostQueueBinding and shared queue delegation (E-01, E-03)
# ---------------------------------------------------------------------------


def _build_host_queue_binding() -> runner_shared.HostQueueBinding:
    """Build Codex's per-call HostQueueBinding with late-bound module collaborators."""

    def _spawn_executor(
        state: dict[str, Any],
        run_dir: Path,
        item: dict[str, Any],
        prompt_path: Path,
        work_dir: Path | str | None,
        tracker: Any,
        plan_path: Path,
        attempt_no: int,
        session_id: str | None,
        use_continue: bool,
    ) -> tuple[int, str | None, Path, list[str]]:
        del plan_path
        rc, captured_sid, log_path, argv = run_codex_turn(
            state,
            run_dir,
            item,
            prompt_path,
            attempt_no,
            session_id=session_id,
            use_continue=use_continue,
            fresh_session=False,
            is_verifier=False,
            log_suffix="",
            label_suffix="",
            work_dir=str(work_dir) if work_dir is not None else None,
            tracker=tracker,
            telemetry_phase=runner_shared.TELEMETRY_PHASE_EXECUTE,
        )
        cls_info = item.get("last_codex_classification") or {}
        if rc != 0 or cls_info.get("ok") is False:
            attempts = item.get("attempts")
            if (
                isinstance(attempts, list)
                and attempts
                and isinstance(attempts[-1], dict)
            ):
                attempts[-1]["log"] = str(log_path)
                attempts[-1]["argv"] = list(argv)
                if captured_sid:
                    attempts[-1]["session_id"] = captured_sid
            cls_name = cls_info.get("classification") or f"exit-{rc}"
            err_msg = cls_info.get("error_message") or f"Codex turn exited {rc}"
            raise HostSpawnError(f"Codex terminal failure ({cls_name}): {err_msg}")
        return rc, captured_sid, log_path, argv

    def _spawn_verifier(
        state: dict[str, Any],
        run_dir: Path,
        item: dict[str, Any],
        v_prompt_file: Path,
        current_plan_path: Path,
        work_dir: Path | str | None,
        tracker: Any,
        attempt_no: int,
    ) -> tuple[int, str | None, Path, list[str]]:
        del current_plan_path
        v_rc, v_sid, v_log, v_argv = run_codex_turn(
            state,
            run_dir,
            item,
            v_prompt_file,
            attempt_no,
            session_id=None,
            use_continue=False,
            fresh_session=True,
            is_verifier=True,
            read_only=True,
            use_verifier_launch=True,
            log_suffix="verify",
            label_suffix="verification",
            work_dir=str(work_dir) if work_dir is not None else None,
            tracker=tracker,
            telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
        )
        cls_info = item.get("last_codex_classification") or {}
        if v_rc != 0 or cls_info.get("ok") is False:
            attempts = item.get("attempts")
            if (
                isinstance(attempts, list)
                and attempts
                and isinstance(attempts[-1], dict)
            ):
                attempts[-1]["verify_log"] = str(v_log)
            cls_name = cls_info.get("classification") or f"exit-{v_rc}"
            err_msg = cls_info.get("error_message") or f"Codex verifier exited {v_rc}"
            raise HostSpawnError(f"Codex verifier failure ({cls_name}): {err_msg}")
        return v_rc, v_sid, v_log, v_argv

    def _spawn_followup(req: runner_shared.FollowupTurnRequest) -> Any:
        return runner_shared.resume_via_launcher(
            run_codex_turn,
            (
                req.state,
                req.run_dir,
                req.item,
                req.prompt_path,
                req.attempt_no,
            ),
            {
                "session_id": req.session_id,
                "use_continue": req.use_continue,
                "fresh_session": False,
                "is_verifier": False,
                "log_suffix": req.log_suffix,
                "label_suffix": req.label_suffix,
                "work_dir": str(req.work_dir) if req.work_dir is not None else None,
                "tracker": req.tracker,
            },
        )

    return runner_shared.HostQueueBinding(
        host_labels=CODEX_HOST_LABELS,
        host_key="codex",
        driver_label="codex",
        runner_label="codex",
        spawn_executor=_spawn_executor,
        spawn_verifier=_spawn_verifier,
        spawn_followup=_spawn_followup,
        observe_host_model=observe_host_model,
        driver_module=sys.modules[__name__],
        raw_launcher=run_codex_turn,
    )


def execute_item(
    run_dir: Path,
    state: dict[str, Any],
    item: dict[str, Any],
    recovery: bool,
    tracker: StreamTracker | None = None,
) -> None:
    """Execute one queue item through `runner_shared.execute_item_core`."""
    binding = _build_host_queue_binding()
    pal = Palette(should_color(sys.stdout))
    with item_statusline(
        run_dir,
        state,
        item,
        pal=pal,
        tracker=tracker,
        runner=binding.runner_label,
    ):
        runner_shared.execute_item_core(
            run_dir,
            state,
            item,
            recovery,
            binding=binding,
            tracker=tracker,
        )


def reconcile_interrupted(run_dir: Path, state: dict[str, Any]) -> None:
    runner_shared.reconcile_interrupted(run_dir, state, save_state=save_state)


def requeue_interrupted(run_dir: Path, state: dict[str, Any]) -> list[str]:
    return runner_shared.requeue_interrupted(run_dir, state)


def run_queue(
    run_dir: Path,
    retry_incomplete: bool = False,
    output_mode: str | None = None,
    verbosity: int | None = None,
    *,
    replace: Any = None,
    package_root: Path | str | None = None,
    invocation_start_mono: float | None = None,
    resuming: bool = False,
    resume_model_override: str | None = None,
) -> int:
    """Execute the queue through `runner_shared.run_queue_core` using Codex's HostQueueBinding."""
    return runner_shared.run_queue_core(
        run_dir,
        binding=_build_host_queue_binding(),
        retry_incomplete=retry_incomplete,
        output_mode=output_mode,
        verbosity=verbosity,
        replace=replace,
        package_root=package_root,
        invocation_start_mono=invocation_start_mono,
        resuming=resuming,
        resume_model_override=resume_model_override,
    )


# ---------------------------------------------------------------------------
# Run initialization (E-01, E-03)
# ---------------------------------------------------------------------------


def initialize_run(args: argparse.Namespace) -> Path:
    """Resolve Codex launch pair and containment options, then freeze a durable run via `initialize_run_core`."""
    runner_shared.refuse_contradictory_verification_flags(args)
    resolved_launch, resolved_verify = resolve_launch_pair(args)

    codex_bin = resolve_codex(
        getattr(args, "codex_executable", None) or getattr(args, "codex", None)
    )
    add_dirs = runner_shared.normalize_add_dirs(getattr(args, "add_dirs", None))
    dangerous = bool(
        getattr(args, "dangerous", False) or getattr(args, "dangerously_bypass", False)
    )
    approve_for_me = bool(getattr(args, "approve_for_me", False))
    explicit_sandbox = getattr(args, "sandbox", None)
    explicit_approval = getattr(args, "approval_policy", None)
    execution_profile = (
        getattr(args, "execution_profile", None) or resolved_launch.execution_profile
    )

    if (
        execution_profile is not None
        and str(execution_profile).strip().lower() == "hardened"
    ):
        if add_dirs:
            raise SandboxProfileError(
                "the hardened execution profile cannot be combined with --add-dir."
            )
        if dangerous:
            raise SandboxProfileError(
                "the hardened execution profile cannot be combined with "
                "--dangerously-bypass-approvals-and-sandbox (--dangerous)."
            )

    # Validate sandbox/approval flag combinations fail-closed before creating any run directory.
    _resolve_turn_sandbox_and_approval(
        {
            "sandbox": explicit_sandbox,
            "approval_policy": explicit_approval,
            "approve_for_me": approve_for_me,
            "dangerous": dangerous,
        },
        is_verifier=False,
        read_only=False,
        is_resume=False,
    )

    if execution_profile is not None:
        caps = detect_host_capabilities("codex")
        select_execution_profile(str(execution_profile), caps)

    validate_enabled = bool(resolved_launch.validate)
    cli_model = getattr(args, "model", None)
    resolved_model = resolved_launch.model
    raw_review_effort = getattr(args, "review_effort", None)
    timeout_val = getattr(args, "timeout", DEFAULT_TIMEOUT) or DEFAULT_TIMEOUT
    if lane_containment.parse_host_ceiling_seconds(timeout_val) is None:
        raise DriverError(
            f"Invalid --timeout duration: {timeout_val!r} (expected e.g. 480m, 120s, 300)."
        )

    host_options: dict[str, Any] = {
        "codex_executable": codex_bin,
        "model": resolved_model,
        "explicit_model": resolved_model,
        "effort": resolved_launch.effort,
        **(
            {"review_effort": raw_review_effort}
            if raw_review_effort is not None
            else {}
        ),
        **(
            {"sandbox": str(explicit_sandbox).strip()}
            if isinstance(explicit_sandbox, str) and explicit_sandbox.strip()
            else {}
        ),
        **(
            {"approval_policy": str(explicit_approval).strip()}
            if isinstance(explicit_approval, str) and explicit_approval.strip()
            else {}
        ),
        "approve_for_me": approve_for_me,
        "dangerous": dangerous,
        "skip_git_repo_check": bool(getattr(args, "skip_git_repo_check", False)),
        "ephemeral": bool(getattr(args, "ephemeral", False)),
        "timeout": timeout_val,
        "add_dirs": add_dirs,
        "validate": validate_enabled,
        "no_verify": not validate_enabled,
        "launch_profile": launch_profile_record(resolved_launch),
        **(
            {"execution_profile": str(execution_profile)}
            if execution_profile is not None
            else {}
        ),
        runner_shared.COST_ATTRIBUTION_KEY: runner_shared.cost_attribution_record(
            host="codex",
            model=resolved_model or "codex-default",
            model_source=(
                "cli-argument"
                if cli_model
                else (
                    (resolved_launch.provenance or {}).get("model")
                    or ("runner-profile" if resolved_model else "host-default")
                )
            ),
            resolve_card=False,
        ),
        **(
            {
                "verify_model": resolved_verify.model,
                "verify_effort": resolved_verify.effort,
                "verify_launch_profile": launch_profile_record(resolved_verify),
                "verify_"
                + runner_shared.COST_ATTRIBUTION_KEY: runner_shared.cost_attribution_record(
                    host="codex",
                    model=resolved_verify.model or "codex-default",
                    model_source=(resolved_verify.provenance or {}).get("model", ""),
                    resolve_card=False,
                ),
            }
            if resolved_verify is not None
            else {}
        ),
    }

    run_dir = runner_shared.initialize_run_core(
        args,
        host="codex",
        driver_path=Path(__file__),
        host_options=host_options,
        labels=CODEX_HOST_LABELS,
        turn_ceiling_seconds=lane_containment.driver_bound_for_host(
            lane_containment.parse_host_ceiling_seconds(timeout_val)
        ),
        expand_selectors_fn=expand_selectors,
        enforce_dependency_preflight_fn=enforce_dependency_preflight,
        edge_satisfied_fn=edge_satisfied,
        set_plan_approved_fn=set_plan_approved,
        announce_run_order_fn=announce_run_order,
        is_plan_review_approved_fn=is_plan_review_approved,
        run_order_rationale_fn=run_order_rationale,
        write_report_fn=write_report,
        git_common_dir_fn=git_common_dir,
        parse_dependency_token_fn=parse_dependency_token,
        default_runbook_text=DEFAULT_RUNBOOK_TEXT,
        default_stall_timeout=DEFAULT_STALL_TIMEOUT,
    )

    state = load_state(run_dir)
    state.setdefault("codex_session_worktrees", {})
    save_state(run_dir, state)
    return run_dir


# ---------------------------------------------------------------------------
# Out-of-band command handlers (integrate, audit, stop, stop triggers)
# ---------------------------------------------------------------------------


def handle_integrate_command(args: argparse.Namespace) -> int:
    return runner_shared.handle_integrate_command(
        args, integrate=integrate_lane_branch, suite_check=run_suite_check
    )


def handle_audit_command(args: argparse.Namespace) -> int:
    codex_bin = resolve_codex(
        getattr(args, "codex_executable", None) or getattr(args, "codex", None)
    )
    options: dict[str, Any] = {
        "codex_executable": codex_bin,
        "auto": True,
    }
    if getattr(args, "model", None):
        options["model"] = args.model
        options["explicit_model"] = args.model
    if getattr(args, "effort", None):
        options["effort"] = args.effort

    def _launch_audit_turn(
        state: dict[str, Any],
        run_dir: Path,
        item: dict[str, Any],
        plan_path: Path,
        prompt_path: Path,
        work_dir: str | None,
    ) -> tuple[int, str | None, Path, list[str]]:
        del plan_path
        return run_codex_turn(
            state,
            run_dir,
            item,
            prompt_path,
            1,
            session_id=None,
            use_continue=False,
            fresh_session=True,
            is_verifier=True,
            read_only=True,
            log_suffix="audit",
            label_suffix="audit",
            work_dir=work_dir,
            telemetry_phase=runner_shared.TELEMETRY_PHASE_VALIDATE,
        )

    return runner_shared.handle_audit_command(
        args,
        labels=CODEX_HOST_LABELS,
        options=options,
        launch_audit_turn=_launch_audit_turn,
        mint_run_dir=runner_shared.mint_run_dir,
        build_prompt_fn=build_verifier_prompt,
        allocate_worktree_fn=runner_shared.allocate_isolation_worktree,
    )


def handle_stop_command(args: argparse.Namespace) -> int:
    return runner_shared.handle_stop_command(
        args,
        labels=CODEX_HOST_LABELS,
        resolve_run_dir_fn=resolve_run_dir,
    )


def install_stop_triggers(run_dir: Path) -> dict[str, str]:
    return runner_shared.install_stop_triggers(run_dir, labels=CODEX_HOST_LABELS)


# ---------------------------------------------------------------------------
# CLI parsers and entry points (`main` and `main_prompt`)
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aw codex run",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Autonomous OpenAI Codex CLI driver for Implementation Plan Documents (IPDs).\n\n"
            "Executes approved plans and reviews to-review plans in isolated git worktrees\n"
            "through the shared runner engine with workspace/read-only sandboxing,\n"
            "64 KiB argv prompt bounding, and fail-closed lane containment."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=False)
    stopping_note = runner_stop.stop_run_help_note(_detect_driver_command())

    # start
    start = sub.add_parser(
        "start",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Create a run and execute its queue (default)",
        description=(
            "Create a durable queue of IPDs and execute or review them with Codex CLI.\n\n"
            + stopping_note
        ),
    )
    start.add_argument(
        "selectors",
        nargs="+",
        help="Target plan selectors: ID6, Set ID, IPD filename, 'reviews', or 'all'",
    )
    start.add_argument(
        "--repo", default=".", help="Target Git repository root (default: .)"
    )
    start.add_argument(
        "--manifest", default=None, help="Optional pre-baked manifest JSON path"
    )
    start.add_argument(
        "--runbook", default=None, help="Optional driver runbook markdown path"
    )
    start.add_argument(
        "--run-id",
        help="Explicit unique run ID (default: auto-generated timestamped ID)",
    )
    start.add_argument(
        "--codex",
        "--codex-executable",
        dest="codex_executable",
        default=None,
        help="Path to codex executable (default: codex on PATH)",
    )
    start.add_argument(
        "--model",
        default=None,
        help="Codex model identifier (passed via -m/--model)",
    )
    start.add_argument(
        "--effort",
        default=None,
        help="Reasoning effort level passed via -c model_reasoning_effort=...",
    )
    start.add_argument(
        "--review-effort",
        dest="review_effort",
        default=None,
        help="Reasoning effort level used only for review turns",
    )
    start.add_argument(
        "--verify-with",
        dest="verify_with",
        default=None,
        metavar="PROFILE",
        help="Named Codex runner profile used for Turn-2 independent verification",
    )
    start.add_argument(
        "--sandbox",
        choices=sorted(host_capability_registry.CODEX_SANDBOX_MODES),
        default=None,
        help="Codex sandbox policy for executor turns (default: workspace-write; verifiers always use read-only)",
    )
    start.add_argument(
        "--approval-policy",
        dest="approval_policy",
        default=None,
        help="Codex approval_policy override (default: never)",
    )
    start.add_argument(
        "--approve-for-me",
        dest="approve_for_me",
        action="store_true",
        default=False,
        help="Use Codex --approve-for-me on fresh executor turns (mutually exclusive with --sandbox/--dangerous)",
    )
    start.add_argument(
        "--dangerous",
        "--dangerously-bypass-approvals-and-sandbox",
        dest="dangerous",
        action="store_true",
        default=False,
        help="Opt in to Codex --dangerously-bypass-approvals-and-sandbox on executor turns (never default; refused under hardened profile)",
    )
    start.add_argument(
        "--skip-git-repo-check",
        dest="skip_git_repo_check",
        action="store_true",
        default=False,
        help="Forward --skip-git-repo-check to codex exec",
    )
    start.add_argument(
        "--ephemeral",
        dest="ephemeral",
        action="store_true",
        default=False,
        help="Forward --ephemeral to codex exec",
    )
    start.add_argument(
        "--timeout",
        default=DEFAULT_TIMEOUT,
        help=f"Timeout per turn (default: {DEFAULT_TIMEOUT})",
    )
    start.add_argument(
        "--session",
        help="Optional Codex thread ID (only valid when resuming within the exact same worktree)",
    )
    start.add_argument(
        "--no-verify",
        "--no-audit",
        dest="no_verify",
        action=runner_shared.RecordingStoreTrueAction,
        help="Skip turn-2 fresh-session verification",
    )
    start.add_argument(
        "--validate",
        dest="validate",
        action=runner_shared.RecordingBooleanOptionalAction,
        default=None,
        help="Run (or skip) turn-2 independent fresh-session verification (default: on)",
    )
    start.add_argument(
        "--no-self-finalize",
        dest="self_finalize",
        action="store_false",
        default=True,
        help="Do not self-finalize plans from the driver",
    )
    start.add_argument(
        "--no-isolate-worktree",
        dest="isolate_worktree",
        action="store_false",
        default=None,
        help="Do not isolate turns in git worktrees",
    )
    start.add_argument(
        "--prepare-only",
        action="store_true",
        help="Create and display the durable queue without launching Codex",
    )
    start.add_argument(
        "--action",
        choices=ACTION_CHOICES,
        default=None,
        help="Require a specific action for every selected item ('review', 'plan', 'execute', or 'validate')",
    )
    start.add_argument(
        "-y",
        "--yes",
        dest="yes",
        action="store_true",
        default=False,
        help="Confirm re-review of an already reviewed or approved plan",
    )
    start.add_argument(
        "--stall-timeout",
        type=float,
        default=DEFAULT_STALL_TIMEOUT,
        help=f"Seconds without stream output before stalling (default: {DEFAULT_STALL_TIMEOUT}; 0 to disable)",
    )
    runner_shared.register_run_policy_flags(start)
    runner_shared.add_add_dir_flag(start)
    from agent_workflows import selectors as _selectors

    _selectors.add_selector_args(start, include_types=False)
    runner_shared.add_run_label_flags(start)
    start.add_argument(
        "--agent",
        "--as-agent",
        dest="as_agent",
        action="store_true",
        default=False,
        help="Emit aw.agent/v1 JSONL run-start and refusal records on stdout",
    )
    start.add_argument(
        "--max-items-per-session",
        type=int,
        default=4,
        metavar="N",
        help="Maximum consecutive non-isolated turns per session (default: 4; 0 to disable)",
    )
    _add_output_mode_flags(start)

    # resume
    resume = sub.add_parser(
        "resume",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        help="Resume an existing run",
        description="Resume an interrupted Codex run or retry incomplete items.\n\n"
        + stopping_note,
    )
    resume.add_argument("run_id", help="Run ID or state directory path")
    resume.add_argument("--repo", default=".", help="Target Git repository root")
    resume.add_argument(
        "--codex",
        "--codex-executable",
        dest="codex_executable",
        default=None,
        help="Path to codex executable",
    )
    resume.add_argument("--model", default=None, help="Override Codex model")
    resume.add_argument("--effort", default=None, help="Override Codex effort level")
    resume.add_argument(
        "--review-effort",
        dest="review_effort",
        default=None,
        help="Override Codex effort level for review turns",
    )
    resume.add_argument(
        "--sandbox",
        choices=sorted(host_capability_registry.CODEX_SANDBOX_MODES),
        default=None,
    )
    resume.add_argument("--approval-policy", dest="approval_policy", default=None)
    resume.add_argument("--session", help="Optional Codex thread ID")
    resume.add_argument(
        "--retry-incomplete",
        action="store_true",
        help="Retry interrupted, partial, failed, or blocked items in recovery mode",
    )
    resume.add_argument(
        "--reconcile",
        dest="reconcile_ids",
        action="append",
        default=[],
        metavar="ID6",
        help="Acknowledge an indeterminate item by id6 so resume can requeue it",
    )
    resume.add_argument(
        "--stall-timeout",
        type=float,
        default=None,
        help="Override stall timeout in seconds",
    )
    runner_shared.register_run_policy_flags(resume, resume=True)
    resume.add_argument(
        "--agent",
        "--as-agent",
        dest="as_agent",
        action="store_true",
        default=False,
        help="Emit aw.agent/v1 JSONL refusal records on stdout",
    )
    resume.add_argument(
        "--max-items-per-session",
        type=int,
        default=None,
        metavar="N",
    )
    _add_output_mode_flags(resume, verbosity_default=None)

    # status
    status = sub.add_parser(
        "status",
        help="Show status of an existing run",
        description="Inspect queue positions, attempt counts, actions, and statuses for a run.",
    )
    status.add_argument("run_id", help="Run ID or state directory path")
    status.add_argument("--repo", default=".", help="Target Git repository root")
    status.add_argument("--json", action="store_true", help="Output status as JSON")

    # report
    report = sub.add_parser(
        "report",
        help="Regenerate and print execution report path",
        description="Rebuild execution-report.md from latest state and print its file path.",
    )
    report.add_argument("run_id", help="Run ID or state directory path")
    report.add_argument("--repo", default=".", help="Target Git repository root")

    # Shared out-of-band verbs
    runner_stop.add_stop_parser(sub, command=_detect_driver_command())
    runner_shared.add_integrate_parser(sub, command=_detect_driver_command())
    runner_shared.add_audit_parser(sub, command=_detect_driver_command())

    return parser


def main(argv: list[str] | None = None) -> int:
    script_start_mono, invocation_start_wall = runner_shared.resolve_invocation_start(
        require_restart_env=True
    )
    if argv is None:
        argv = sys.argv[1:]
    from agent_workflows import term as _term_stdio

    _term_stdio.ensure_encodable_stdio()

    subcommands = {
        "start",
        "resume",
        "status",
        "report",
        "stop",
        "integrate",
        "audit",
        "-h",
        "--help",
    }
    profile_request: str | None = None
    if argv and (argv[0] not in subcommands or argv[0] == "start"):
        try:
            argv, profile_request = extract_profile_clause(argv)
        except runner_shared.ProfileClauseError as exc:
            print(f"codex_runipd: {exc}", file=sys.stderr)
            return 2

    if argv and argv[0] not in subcommands:
        argv = ["start"] + argv
    elif not argv and profile_request is not None:
        argv = ["start"]

    parser = build_parser()
    args = parser.parse_args(argv)

    if profile_request is not None or not getattr(args, "profile", None):
        setattr(args, "profile", profile_request)

    named_profile = getattr(args, "profile", None)
    if named_profile is not None and getattr(args, "command", None) != "start":
        print(
            f"codex_runipd: a profile ('as {named_profile}') cannot be named on '{args.command}'.",
            file=sys.stderr,
        )
        return 2

    if not getattr(args, "command", None):
        parser.print_help()
        return 0

    run_dir: Path | None = None
    install_exit_signal_handler()

    from agent_workflows import tab_status as _tab_status

    _tab_stack = contextlib.ExitStack()
    if args.command in ("start", "resume") and not getattr(args, "prepare_only", False):
        _repo_arg = getattr(args, "repo", None) or Path.cwd()
        _tab_stack.enter_context(
            _tab_status.runner_status_session(
                host="codex",
                repo=Path(_repo_arg).resolve(),
                title_style=getattr(args, "title_style", None),
                agent_mode=runner_shared.is_agent_mode(args),
            )
        )

    def _mark_killed_tab_status() -> None:
        with contextlib.suppress(Exception):
            _st = (
                load_state(run_dir)
                if run_dir and (run_dir / "state.json").is_file()
                else None
            )
            _tab_status.mark_active_killed(_st, only_if_activated=True)

    try:
        if args.command == "stop":
            return handle_stop_command(args)
        if args.command == "integrate":
            return handle_integrate_command(args)
        if args.command == "audit":
            return handle_audit_command(args)
        if args.command == "start":
            with runner_shared.track_startup_timings(
                invocation_kind="start",
                start_mono=script_start_mono,
                start_wall=invocation_start_wall,
            ):
                try:
                    if runner_shared.is_agent_mode(args):
                        with contextlib.redirect_stdout(sys.stderr):
                            run_dir = initialize_run(args)
                        if args.prepare_only:
                            runner_shared.flush_startup_timings(
                                run_dir,
                                load_state=load_state,
                                save_state=save_state,
                                append_jsonl_fn=append_jsonl,
                            )
                            runner_shared.emit_agent_run_start_record(
                                run_dir, cmd="codex run", exit_code=0
                            )
                            return 0
                        with contextlib.redirect_stdout(sys.stderr):
                            install_stop_triggers(run_dir)
                            with locked_run(run_dir):
                                rc = run_queue(
                                    run_dir,
                                    retry_incomplete=False,
                                    invocation_start_mono=script_start_mono,
                                )
                        runner_shared.flush_startup_timings(
                            run_dir,
                            load_state=load_state,
                            save_state=save_state,
                            append_jsonl_fn=append_jsonl,
                        )
                        runner_shared.emit_agent_run_start_record(
                            run_dir, cmd="codex run", exit_code=rc
                        )
                        return rc

                    run_dir = initialize_run(args)
                    print(f"Run ID: {run_dir.name}")
                    print(f"State directory: {run_dir}")
                    if args.prepare_only:
                        print_status(run_dir)
                        print_launch_identity(run_dir)
                        report_red_ci_warning(run_dir)
                        return 0
                    install_stop_triggers(run_dir)
                    with locked_run(run_dir):
                        return run_queue(
                            run_dir,
                            retry_incomplete=False,
                            invocation_start_mono=script_start_mono,
                        )
                finally:
                    with contextlib.suppress(Exception):
                        runner_shared.flush_startup_timings(
                            run_dir,
                            load_state=load_state,
                            save_state=save_state,
                            append_jsonl_fn=append_jsonl,
                        )

        run_dir = resolve_run_dir(args.repo, args.run_id)
        output_mode = getattr(args, "output_mode", None)
        verbosity = getattr(args, "verbosity", None)

        if args.command == "status":
            if getattr(args, "json", False):
                state = load_state(run_dir)
                print(json.dumps(state, indent=2, sort_keys=True))
                return 0
            print_status(run_dir)
            print_launch_identity(run_dir)
            print(render_runs_pointer(load_state(run_dir)))
            return 0

        if args.command == "report":
            state = load_state(run_dir)
            write_report(run_dir, state)
            print(run_dir / "execution-report.md")
            return 0

        if args.command == "resume":
            runner_shared.refuse_frozen_flags_on_resume(args)
            runner_shared.validate_resume_model_override(args)
            with runner_shared.track_startup_timings(
                invocation_kind="resume",
                start_mono=script_start_mono,
                start_wall=invocation_start_wall,
            ):
                try:
                    state = load_state(run_dir)
                    if runner_shared.reset_driver_restart_loop_state_on_manual_resume(
                        state
                    ):
                        save_state(run_dir, state)
                    if runner_shared.apply_run_policy_flags_on_resume(state, args):
                        save_state(run_dir, state)
                    switched, switch_notice = (
                        runner_shared.apply_resume_host_and_model_switch(
                            state,
                            args,
                            target_host="codex",
                            target_labels=CODEX_HOST_LABELS,
                            driver_path=Path(__file__),
                            default_host_options={
                                "codex_executable": resolve_codex(
                                    getattr(args, "codex_executable", None)
                                ),
                                "timeout": DEFAULT_TIMEOUT,
                                "no_verify": False,
                            },
                        )
                    )
                    if switched:
                        state.setdefault("options", {})["explicit_model"] = state[
                            "options"
                        ].get("model")
                        state["codex_session_worktrees"] = {}
                        save_state(run_dir, state)
                        if switch_notice:
                            print(f"codex_runipd: {switch_notice}", file=sys.stderr)
                    elif getattr(args, "model", None) is not None:
                        state = load_state(run_dir)
                        state.setdefault("options", {})["explicit_model"] = args.model
                        save_state(run_dir, state)
                    for opt_key, attr_name in (
                        ("stall_timeout", "stall_timeout"),
                        ("effort", "effort"),
                        ("review_effort", "review_effort"),
                        ("max_items_per_session", "max_items_per_session"),
                        ("codex_executable", "codex_executable"),
                        ("sandbox", "sandbox"),
                        ("approval_policy", "approval_policy"),
                    ):
                        val = getattr(args, attr_name, None)
                        if val is not None:
                            state = load_state(run_dir)
                            state.setdefault("options", {})[opt_key] = val
                            save_state(run_dir, state)
                    if getattr(args, "session", None):
                        state = load_state(run_dir)
                        state["session_id"] = args.session
                        state.setdefault("options", {})["session"] = args.session
                        for set_name in state.get("set_sessions", {}):
                            state["set_sessions"][set_name] = args.session
                        save_state(run_dir, state)

                    state = load_state(run_dir)
                    state.setdefault("codex_session_worktrees", {})
                    save_state(run_dir, state)

                    install_stop_triggers(run_dir)
                    with locked_run(run_dir):
                        resume_state = load_state(run_dir)
                        reconcile_ids = getattr(args, "reconcile_ids", None) or []
                        if reconcile_ids:
                            reconcile_rc = runner_shared.apply_operator_reconciliation(
                                run_dir,
                                resume_state,
                                reconcile_ids=reconcile_ids,
                                save_state=save_state,
                                git_status_fn=git_status,
                            )
                            if reconcile_rc != 0:
                                return reconcile_rc
                        runner_shared.clear_stale_stop_request_on_manual_resume(
                            run_dir,
                            state=resume_state,
                            invocation_started_at=invocation_start_wall,
                        )
                        if resume_state.get("repo"):
                            from agent_workflows import (
                                turn_recording as _turn_recording,
                            )

                            _turn_recording.import_turns_for_run(
                                Path(resume_state["repo"]),
                                run_dir,
                                actor_tool=CODEX_HOST_LABELS.id,
                                skip_live_check=True,
                            )
                        return run_queue(
                            run_dir,
                            retry_incomplete=args.retry_incomplete,
                            output_mode=output_mode,
                            verbosity=verbosity,
                            invocation_start_mono=script_start_mono,
                            resuming=True,
                            resume_model_override=getattr(args, "model", None),
                        )
                finally:
                    with contextlib.suppress(Exception):
                        runner_shared.flush_startup_timings(
                            run_dir,
                            load_state=load_state,
                            save_state=save_state,
                            append_jsonl_fn=append_jsonl,
                        )

        raise DriverError(f"Unsupported command: {args.command}")
    except KeyboardInterrupt as exc:
        if run_dir:
            try:
                runner_stop.poll_stop(run_dir, timeout=1.0)
            except BaseException:
                pass
        msg = str(exc)
        is_sigterm = "SIGTERM" in msg
        exit_reason = (
            "TERMINATED (SIGTERM)" if is_sigterm else "INTERRUPTED (SIGINT / Ctrl-C)"
        )
        if run_dir and (run_dir / "state.json").is_file():
            with contextlib.suppress(Exception):
                state = load_state(run_dir)
                if not state.get("_summary_table_printed"):
                    pal = Palette(
                        should_color(sys.stdout), use_unicode=should_unicode(sys.stdout)
                    )
                    print(
                        render_run_summary_table(
                            state,
                            run_dir,
                            pal=pal,
                            exit_reason=exit_reason,
                            driver_label="codex",
                            use_unicode=should_unicode(sys.stdout),
                        )
                    )
                    report_run_spec_edits(state, partial=True)
                    print(render_continuation_hint(state, run_dir))
        emit_shutdown_report(to_stderr=True)
        print(
            runner_stop.stop_interrupt_hint(_detect_driver_command()),
            file=sys.stderr,
        )
        _mark_killed_tab_status()
        return 143 if is_sigterm else 130
    except EmptyStatusSelection:
        print("Nothing awaiting review; no run started.")
        return 0
    except CorruptRunStateError as exc:
        if runner_shared.is_agent_mode(args):
            runner_shared.emit_agent_run_refusal_record(
                exc, cmd="codex run", run_dir=run_dir
            )
        print(f"codex_runipd: {exc}", file=sys.stderr)
        _mark_killed_tab_status()
        return 2
    except (DriverError, HardModeUnavailableError, SandboxProfileError) as exc:
        if runner_shared.is_agent_mode(args):
            runner_shared.emit_agent_run_refusal_record(exc, cmd="codex run")
        print(f"codex_runipd: {exc}", file=sys.stderr)
        _mark_killed_tab_status()
        return 2
    except Exception as exc:
        _mark_killed_tab_status()
        return runner_shared.handle_unexpected_runner_failure(
            exc,
            prefix="codex_runipd",
            cmd="codex run",
            driver_label="codex",
            run_dir=run_dir,
            args=args,
            load_state_fn=load_state,
            save_state_fn=save_state,
            append_jsonl_fn=append_jsonl,
            render_summary_fn=render_run_summary_table,
            render_hint_fn=render_continuation_hint,
            report_spec_edits_fn=report_run_spec_edits,
            report_red_ci_fn=report_red_ci_warning,
        )
    finally:
        _tab_stack.close()


def build_prompt_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aw codex prompt",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Run an ad-hoc prompt turn through OpenAI Codex CLI with live streaming output, "
            "optional explicit session continuation, optional worktree isolation, repeatable "
            "--add-dir allowlisting, and shared Turn-2 prompt audit (--audit / --verify-only).\n\n"
            "Transport-only contract: aw codex prompt reports unverified transport completion "
            "only (verification_status=unavailable, never verified), performs no repository "
            "lifecycle transitions, and exits 10 on transport success rather than the "
            "run-and-verify success code 0 (exit 0 is returned only for --help)."
        ),
    )
    parser.add_argument(
        "prompt",
        nargs="?",
        default=None,
        help="Inline prompt text, or '-' to read prompt text from stdin.",
    )
    parser.add_argument(
        "--text",
        dest="text",
        default=None,
        metavar="TEXT",
        help="Literal inline prompt text (mutually exclusive with positional prompt and -f/--file).",
    )
    parser.add_argument(
        "-f",
        "--file",
        dest="file",
        default=None,
        metavar="PATH",
        help="Read prompt text from a file.",
    )
    parser.add_argument(
        "--session",
        default=None,
        metavar="THREAD_ID",
        help="Continue an existing Codex thread ID in the same directory.",
    )
    parser.add_argument(
        "-c",
        "--continue",
        dest="use_continue",
        action="store_true",
        default=False,
        help="Refused fail-closed for Codex; pass an explicit --session <THREAD_ID> instead.",
    )
    parser.add_argument(
        "--isolate-worktree",
        dest="isolate_worktree",
        action="store_true",
        default=False,
        help="Execute in a temporary isolated git worktree.",
    )
    parser.add_argument(
        "--repo",
        default=".",
        metavar="PATH",
        help="Target Git repository root (default: current directory).",
    )
    parser.add_argument(
        "--codex",
        "--codex-executable",
        dest="codex_executable",
        default=None,
        metavar="PATH",
        help="Path to codex executable (default: codex on PATH).",
    )
    parser.add_argument(
        "--model",
        default=None,
        metavar="MODEL",
        help="Codex model identifier.",
    )
    parser.add_argument(
        "--effort",
        default=None,
        metavar="EFFORT",
        help="Codex reasoning effort level.",
    )
    parser.add_argument(
        "--sandbox",
        choices=sorted(host_capability_registry.CODEX_SANDBOX_MODES),
        default=None,
        help="Codex sandbox policy (default: workspace-write).",
    )
    parser.add_argument(
        "--approval-policy",
        dest="approval_policy",
        default=None,
        help="Codex approval_policy override (default: never).",
    )
    parser.add_argument(
        "--approve-for-me",
        dest="approve_for_me",
        action="store_true",
        default=False,
        help="Use Codex --approve-for-me on fresh turns.",
    )
    parser.add_argument(
        "--dangerous",
        "--dangerously-bypass-approvals-and-sandbox",
        dest="dangerous",
        action="store_true",
        default=False,
        help="Opt in to Codex --dangerously-bypass-approvals-and-sandbox (never default).",
    )
    parser.add_argument(
        "--skip-git-repo-check",
        dest="skip_git_repo_check",
        action="store_true",
        default=False,
        help="Forward --skip-git-repo-check to codex exec.",
    )
    parser.add_argument(
        "--ephemeral",
        dest="ephemeral",
        action="store_true",
        default=False,
        help="Forward --ephemeral to codex exec.",
    )
    parser.add_argument(
        "--timeout",
        default=DEFAULT_TIMEOUT,
        metavar="DURATION",
        help=f"Per-turn timeout duration (default: {DEFAULT_TIMEOUT}).",
    )
    parser.add_argument(
        "--stall-timeout",
        dest="stall_timeout",
        type=float,
        default=DEFAULT_STALL_TIMEOUT,
        metavar="SECONDS",
        help=f"Seconds without stream output before stalling (default: {DEFAULT_STALL_TIMEOUT}).",
    )
    runner_shared.add_add_dir_flag(parser)
    runner_shared.add_adhoc_prompt_audit_flags(parser)
    _add_output_mode_flags(parser)
    return parser


def main_prompt(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    from agent_workflows import term as _term_stdio

    _term_stdio.ensure_encodable_stdio()
    parser = build_prompt_parser()
    args = parser.parse_args(argv)

    try:
        has_prompt_input = (
            args.prompt is not None or args.file is not None or args.text is not None
        )
        runner_shared.validate_adhoc_prompt_options(
            session_id=args.session,
            use_continue=bool(args.use_continue),
            isolate_worktree=bool(args.isolate_worktree),
            audit=bool(args.audit),
            audit_only=bool(args.audit_only),
            has_prompt_input=has_prompt_input,
        )
        if args.use_continue:
            raise DriverError(
                "Codex CLI requires an explicit --session <THREAD_ID> bound to the same "
                "directory; bare --continue is not supported (refusing fail-closed rather "
                "than launching an unrelated fresh session)."
            )
        if (
            args.timeout is not None
            and lane_containment.parse_host_ceiling_seconds(args.timeout) is None
        ):
            raise DriverError(
                f"Invalid --timeout duration: {args.timeout!r} (expected e.g. 480m, 120s, 300)."
            )
        add_dirs = runner_shared.normalize_add_dirs(args.add_dirs)
        _resolve_turn_sandbox_and_approval(
            {
                "sandbox": args.sandbox,
                "approval_policy": args.approval_policy,
                "approve_for_me": bool(args.approve_for_me),
                "dangerous": bool(args.dangerous),
            },
            is_verifier=False,
            read_only=False,
            is_resume=bool(args.session),
        )
        if args.audit_only:
            prompt_text = ""
        else:
            prompt_text = runner_shared.resolve_adhoc_prompt_text(
                args.prompt, args.file, text_arg=args.text
            )
        codex_bin = resolve_codex(args.codex_executable)
    except (DriverError, HardModeUnavailableError, SandboxProfileError) as exc:
        print(f"codex prompt: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130

    from agent_workflows import tab_status as _tab_status

    options: dict[str, Any] = {
        "codex_executable": codex_bin,
        "model": args.model,
        "explicit_model": args.model,
        "effort": args.effort,
        **({"sandbox": args.sandbox} if args.sandbox else {}),
        **({"approval_policy": args.approval_policy} if args.approval_policy else {}),
        "approve_for_me": bool(args.approve_for_me),
        "dangerous": bool(args.dangerous),
        "skip_git_repo_check": bool(args.skip_git_repo_check),
        "ephemeral": bool(args.ephemeral),
        "timeout": args.timeout,
        "stall_timeout": args.stall_timeout,
        "output_mode": args.output_mode,
        "verbosity": args.verbosity or 0,
        "title_style": args.title_style or _tab_status.get_title_style_override(),
        "add_dirs": add_dirs,
        "self_finalize": False,
    }

    def _spawn_turn(
        *,
        state: dict[str, Any],
        run_dir: Path,
        item: dict[str, Any],
        prompt_path: Path,
        attempt_no: int,
        session_id: str | None,
        use_continue: bool,
        work_dir: str | None,
        tracker: Any,
        suffix: str = "",
    ) -> tuple[int, str | None, Path, list[str]]:
        return run_codex_turn(
            state,
            run_dir,
            item,
            prompt_path=prompt_path,
            attempt_no=attempt_no,
            session_id=session_id,
            use_continue=use_continue,
            fresh_session=False,
            is_verifier=False,
            log_suffix=suffix,
            label_suffix=suffix or "prompt",
            work_dir=work_dir,
            tracker=tracker,
        )

    install_exit_signal_handler()
    return runner_shared.run_adhoc_prompt_turn(
        repo=Path(args.repo),
        host_labels=CODEX_HOST_LABELS,
        options=options,
        prompt_text=prompt_text,
        spawn_turn_fn=_spawn_turn,
        session_id=args.session,
        use_continue=bool(args.use_continue),
        isolate_worktree=bool(args.isolate_worktree),
        audit=bool(args.audit),
        audit_only=bool(args.audit_only),
        write_report_fn=write_report,
    )


if __name__ == "__main__":
    raise SystemExit(main())
